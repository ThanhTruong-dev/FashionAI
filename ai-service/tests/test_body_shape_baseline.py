"""Temporary code fixtures, never body-shape accuracy evidence."""

import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageOps
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset
from torchvision.models import resnet18

from app.services.pose_detector import SERVICE_ROOT
from app.validation.outline_dataset import read_json, sha256, write_json
from training.body_shape_baseline.pipeline import (
    CLASSES, EarlyStopping, IncludedImages, Letterbox, WEIGHTS, acquire_test_lock,
    configuration, evaluate_test_once, file_snapshot, fingerprint, image_transform,
    make_model, new_output, optimizer_for, restore_model, run_epoch, save_checkpoint,
    seed_all, set_stage, metrics,
)


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(prefix="baseline_code_fixture_", dir=SERVICE_ROOT / "uploads")
        self.root = Path(self.temp.name).resolve()
        self.config = configuration()

    def tearDown(self):
        self.assertTrue(self.root.is_relative_to(SERVICE_ROOT / "uploads"))
        self.temp.cleanup()

    def sample_manifest(self):
        items = []
        for split in ("train", "valid", "test"):
            for n, label in enumerate(CLASSES):
                relative = f"{split}/{label}/fixture.jpg"
                target = self.root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                Image.new("RGB", (40 + n, 80), (20 * n, 100, 160)).save(target)
                items.append({"status": "included_reference_label", "reserved_split": split,
                              "reference_label": label, "cleaned_path": relative})
        items.append({"status": "pending_review", "reserved_split": "train", "reference_label": "apple",
                      "cleaned_path": "pending_should_never_be_opened.jpg"})
        write_json(self.root / "manifest.json", {"items": items})
        return items

    def test_letterbox_preserves_aspect_ratio_and_source(self):
        source = Image.new("RGB", (100, 200), "red")
        before = source.tobytes()
        result = Letterbox(224, (0, 0, 0))(source)
        array = np.asarray(result)
        red = np.all(array == (255, 0, 0), axis=2)
        ys, xs = np.where(red)
        self.assertEqual(result.size, (224, 224))
        self.assertEqual(xs.max() - xs.min() + 1, 112)
        self.assertEqual(ys.max() - ys.min() + 1, 224)
        self.assertEqual(xs.min(), 56)
        self.assertEqual(source.tobytes(), before)

    def test_validation_transform_deterministic(self):
        source = Image.fromarray(np.random.default_rng(1).integers(0, 256, (180, 90, 3), dtype=np.uint8))
        transform = image_transform(self.config, training=False)
        self.assertTrue(torch.equal(transform(source), transform(source)))
        self.assertEqual(tuple(transform(source).shape), (3, 224, 224))

    def test_train_flip_only_changes_train(self):
        config = copy.deepcopy(self.config)
        config["train_augmentation"] = {"horizontal_flip_probability": 1., "brightness": 0., "contrast": 0., "saturation": 0.}
        source = Image.fromarray(np.random.default_rng(2).integers(0, 256, (150, 100, 3), dtype=np.uint8))
        train = image_transform(config, training=True)(source)
        expected = image_transform(config, training=False)(ImageOps.mirror(source))
        self.assertTrue(torch.equal(train, expected))
        self.assertFalse(torch.equal(train, image_transform(config, training=False)(source)))

    def test_mapping_explicit_not_folder_alphabetical_order(self):
        self.sample_manifest()
        dataset = IncludedImages(self.root, "valid", self.config)
        mapping = {item["reference_label"]: dataset[index][1] for index, item in enumerate(dataset.items)}
        self.assertEqual(mapping, {name: i for i, name in enumerate(CLASSES)})

    def test_pending_review_files_are_not_opened(self):
        self.sample_manifest()
        dataset = IncludedImages(self.root, "train", self.config)
        self.assertEqual(len(dataset), 5)
        self.assertTrue(all(i["status"] == "included_reference_label" for i in dataset.items))

    def test_test_split_locked_before_any_image_or_manifest_read(self):
        with patch("training.body_shape_baseline.pipeline.load_image") as image_read, patch("training.body_shape_baseline.pipeline.read_json") as json_read:
            with self.assertRaisesRegex(ValueError, "locked"):
                IncludedImages(self.root, "test", self.config)
            image_read.assert_not_called()
            json_read.assert_not_called()

    def test_smoke_subset_covers_all_labels(self):
        self.sample_manifest()
        dataset = IncludedImages(self.root, "train", self.config, limit=5)
        self.assertEqual([item["reference_label"] for item in dataset.items], list(CLASSES))

    def test_metrics_known_confusion_and_zero_division(self):
        result = metrics([0, 0, 1, 1, 2, 3, 4], [0, 1, 1, 1, 2, 4, 4])
        self.assertAlmostEqual(result["accuracy"], 5 / 7)
        self.assertAlmostEqual(result["macro_f1"], ((2/3) + .8 + 1 + 0 + (2/3)) / 5)
        self.assertEqual(result["confusion_matrix"][0], [1, 1, 0, 0, 0])
        self.assertEqual(result["per_class"]["rectangle"]["f1"], 0)
        self.assertEqual(result["per_class"]["pear"]["support"], 2)
        self.assertEqual(metrics([0], [1])["macro_f1"], 0)

    def test_invalid_metrics_fail(self):
        for actual, predicted in (([], []), ([0], []), ([5], [0]), ([0], [-1])):
            with self.subTest(actual=actual), self.assertRaises(ValueError):
                metrics(actual, predicted)

    def test_early_stopping_uses_validation_improvement_and_patience(self):
        early = EarlyStopping(2, 3, .01)
        self.assertEqual(early.update(.5, 1), (True, False))
        self.assertEqual(early.update(.505, 2), (False, False))
        self.assertEqual(early.update(.49, 3), (False, True))
        self.assertAlmostEqual(early.best, .5)
        with self.assertRaises(ValueError):
            early.update(float("nan"), 4)

    def test_stage2_stopping_compares_to_restored_head(self):
        early = EarlyStopping(2, 2, .001, initial_best=.6)
        self.assertEqual(early.update(.55, 1), (False, False))
        self.assertEqual(early.update(.58, 2), (False, True))

    def test_head_update_preserves_frozen_conv_and_bn_buffers(self):
        seed_all(42)
        torch.set_num_threads(2)
        model = resnet18(weights=None)
        model.fc = nn.Linear(512, 5)
        set_stage(model, "head")
        convolution = model.conv1.weight.detach().clone()
        fc = model.fc.weight.detach().clone()
        buffers = {name: value.clone() for name, value in model.named_buffers()}
        data = TensorDataset(torch.rand(4, 3, 64, 64), torch.tensor([0, 1, 2, 3]), torch.arange(4))
        result, _ = run_epoch(model, DataLoader(data, batch_size=4), torch.device("cpu"), optimizer=optimizer_for(model, "head", self.config))
        self.assertTrue(np.isfinite(result["loss"]))
        self.assertTrue(torch.equal(convolution, model.conv1.weight))
        self.assertFalse(torch.equal(fc, model.fc.weight))
        self.assertTrue(all(torch.equal(value, buffers[name]) for name, value in model.named_buffers()))

    def test_partial_finetune_only_layer4_and_head(self):
        model = resnet18(weights=None)
        model.fc = nn.Linear(512, 5)
        set_stage(model, "layer4")
        trainable = [name for name, p in model.named_parameters() if p.requires_grad]
        self.assertTrue(any(name.startswith("layer4.") for name in trainable))
        self.assertTrue(all(name.startswith(("layer4.", "fc.")) for name in trainable))
        self.assertTrue(all(not module.training for module in model.modules() if isinstance(module, nn.BatchNorm2d)))

    def test_optimizer_lrs_differ_for_backbone_and_head(self):
        model = resnet18(weights=None)
        model.fc = nn.Linear(512, 5)
        set_stage(model, "layer4")
        optimizer = optimizer_for(model, "layer4", self.config)
        self.assertEqual([g["lr"] for g in optimizer.param_groups], [self.config["backbone_lr"], self.config["fine_head_lr"]])

    def test_official_pretrained_load_and_reference_checkpoint_roundtrip(self):
        if not WEIGHTS.exists():
            self.skipTest("Official local weights not supplied; no download in tests.")
        original_hash = sha256(WEIGHTS)
        model = make_model()
        path = self.root / "model.pt"
        save_checkpoint(path, model, self.config, stage="head", epoch=1, validation={"macro_f1": .2}, provenance={"dataset_fingerprint": "CODE_FIXTURE_ONLY"})
        restored, data = restore_model(path, torch.device("cpu"))
        self.assertEqual(restored.fc.out_features, 5)
        self.assertTrue(torch.equal(model.conv1.weight, restored.conv1.weight))
        self.assertEqual(data["classes"], list(CLASSES))
        self.assertFalse(data["measurement_verified"])
        self.assertEqual(original_hash, sha256(WEIGHTS))

    def test_test_lock_is_exclusive_even_if_first_pass_failed(self):
        lock = acquire_test_lock(self.root, "CODE_FIXTURE_ONLY")
        self.assertEqual(read_json(lock)["evaluation_count"], 1)
        with self.assertRaisesRegex(ValueError, "already started"):
            acquire_test_lock(self.root, "CODE_FIXTURE_ONLY")
        self.assertEqual(read_json(lock)["status"], "started")

    def test_test_metrics_already_present_prevents_re_evaluation(self):
        write_json(self.root / "test_metrics.json", {"fixture": True})
        with self.assertRaisesRegex(ValueError, "already exist"):
            acquire_test_lock(self.root, "CODE_FIXTURE_ONLY")

    def test_unsealed_model_cannot_read_test(self):
        (self.root / "best.pt").write_bytes(b"CODE_FIXTURE_ONLY")
        write_json(self.root / "model_selection.json", {"status": "not_sealed"})
        with patch("training.body_shape_baseline.pipeline.IncludedImages") as dataset:
            with self.assertRaisesRegex(ValueError, "sealed"):
                evaluate_test_once(self.root, self.root, self.config, {"batch_size": 4}, torch.device("cpu"))
            dataset.assert_not_called()

    def test_outputs_cannot_be_in_cleaned_or_raw_or_overwrite(self):
        from training.body_shape_baseline.pipeline import CLEANED
        for path in (CLEANED / "bad_output", CLEANED.parent / "raw_roboflow/bad_output"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                new_output(path)
        with self.assertRaises(FileExistsError):
            new_output(self.root)

    def test_snapshot_detects_byte_changes(self):
        (self.root / "fixture.txt").write_text("a", encoding="utf-8")
        old = fingerprint(file_snapshot(self.root))
        (self.root / "fixture.txt").write_text("b", encoding="utf-8")
        self.assertNotEqual(fingerprint(file_snapshot(self.root)), old)


if __name__ == "__main__":
    unittest.main()
