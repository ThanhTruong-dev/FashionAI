"""Temporary code fixtures only, never human/model accuracy evidence."""

import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from app.data_prep.body_shape_dataset import SHAPES
from app.data_prep.roboflow_cleaning import (
    PURPOSE, Union, assert_raw_unchanged, assign_components, audit_raw, build_cleaned,
    curation_plan, effective_audit, load_audit, pose_reasons, quality_scan, raw_snapshot,
    roots, source_family, validate_review, verify_cleaned,
)
from app.services.pose_detector import SERVICE_ROOT
from app.validation.outline_dataset import image_fingerprint, read_json, sha256, write_json


def silent(*args, **kwargs):
    pass


class CleaningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model_hash = sha256(SERVICE_ROOT / "weights/yolov8n-pose.pt")

    def setUp(self):
        self.temp = TemporaryDirectory(prefix="cleaning_code_fixture_", dir=SERVICE_ROOT / "uploads")
        self.base = Path(self.temp.name).resolve()
        self.raw, self.output = self.base / "raw", self.base / "cleaned"
        self.raw.mkdir()
        self.records = []
        self.review = {"schema_version": 1, "purpose": "image_content_review_only_not_body_shape_ground_truth",
                       "reviewer": "unit_test_simulation", "relations": [], "flags": []}
        for label in SHAPES:
            for number in range(3):
                self.add_image(label, f"{label}_{number}")
        (self.raw / "README.dataset.txt").write_text("UNIT CODE FIXTURE, not human evidence", encoding="utf-8")

    def tearDown(self):
        self.assertTrue(self.base.is_relative_to(SERVICE_ROOT / "uploads"))
        self.temp.cleanup()

    def add_image(self, label, family, *, split="train", variant=0):
        relative = f"{split}/{label}/{family}.rf.{variant:032x}.jpg"
        path = self.raw / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(np.random.default_rng(len(self.records) + 1).integers(0, 256, (120, 80, 3), dtype=np.uint8)).save(path)
        record = {"path": relative, "old_split": split, "reference_label": label,
                  "family": family, "file_sha256": sha256(path), "fingerprint": image_fingerprint(path)}
        self.records.append(record)
        return record

    def fixture(self, relations=None, flags=None):
        representatives = {}
        for record in self.records:
            representatives.setdefault(record["family"], record["path"])
        audit = {"schema_version": 1, "purpose": PURPOSE, "raw_root": str(self.raw),
                 "raw_snapshot": raw_snapshot(self.raw), "records": self.records, "review": copy.deepcopy(self.review),
                 "representatives": representatives, "relations": relations or [], "review_sha256": "code_fixture"}
        quality = {"schema_version": 1, "purpose": "quality_triage_only_not_body_shape_labels",
                   "model_sha256": self.model_hash, "code_sha256": sha256(SERVICE_ROOT / "app/services/pose_detector.py"),
                   "items": {f: {"raw_path": p, "file_sha256": audit["raw_snapshot"][p], "flags": (flags or {}).get(f, [])}
                             for f, p in representatives.items()}}
        return audit, quality

    def write_fixture(self, audit, quality):
        self.output.mkdir(exist_ok=True)
        write_json(self.output / "audit.json", audit)
        quality["audit_sha256"] = sha256(self.output / "audit.json")
        write_json(self.output / "quality.json", quality)

    def test_roots_reject_raw_writes_or_parent_output(self):
        for output in (self.raw, self.raw / "cleaned", self.base):
            with self.subTest(output=output), self.assertRaises(ValueError):
                roots(self.raw, output)
        with self.assertRaises(ValueError):
            roots(self.raw, SERVICE_ROOT.parent / "outside")

    def test_family_extraction_and_transitive_union(self):
        self.assertEqual(source_family("x/pear_57_jpg.rf.abcdef.jpg"), "pear_57_jpg")
        groups = Union(["a", "b", "c", "d"])
        groups.join("a", "b")
        groups.join("b", "c")
        self.assertEqual(groups.groups(), [["a", "b", "c"], ["d"]])

    def test_one_existing_variant_not_new_augmentation(self):
        self.add_image("pear", "pear_0", variant=1)
        self.add_image("pear", "pear_0", variant=2)
        audit, quality = self.fixture()
        plan = curation_plan(audit, quality)
        family = [i for i in plan["items"] if i["family"] == "pear_0"]
        self.assertEqual(sum(i["status"] == "included_reference_label" for i in family), 1)
        self.assertEqual(sum(i["status"] == "excluded_existing_augmentation_variant" for i in family), 2)
        self.assertTrue(all(i["inherited_augmentation_possible"] for i in family))

    def test_only_confirmed_duplicate_is_deduplicated(self):
        relation = {"a": "pear_0", "b": "pear_1", "type": "confirmed_duplicate", "preferred_keep": "pear_1"}
        audit, quality = self.fixture([relation])
        plan = curation_plan(audit, quality)
        self.assertEqual(plan["duplicate_families_removed"], {"pear_0": "pear_1"})
        self.assertEqual(next(i for i in plan["items"] if i["family"] == "pear_0")["status"], "excluded_confirmed_duplicate")

    def test_near_only_is_pending_and_not_deleted_or_relabelled(self):
        relation = {"a": "pear_0", "b": "apple_0", "type": "suspected_shared_source", "method": "perceptual_hash",
                    "paths": [self.records[0]["path"], self.records[3]["path"]]}
        audit, quality = self.fixture([relation])
        plan = curation_plan(audit, quality)
        self.assertEqual(plan["duplicate_families_removed"], {})
        pending = [i for i in plan["items"] if i["family"] in {"pear_0", "apple_0"}]
        self.assertTrue(all(i["status"] == "pending_review" for i in pending))
        self.assertEqual({i["reference_label"] for i in pending}, {"pear", "apple"})
        self.assertTrue(all(not i["label_verified_by_measurement"] for i in pending))

    def test_conflicting_duplicate_labels_all_wait_for_review(self):
        relation = {"a": "pear_0", "b": "apple_0", "type": "confirmed_duplicate", "preferred_keep": None}
        audit, quality = self.fixture([relation])
        plan = curation_plan(audit, quality)
        self.assertEqual(plan["duplicate_families_removed"], {})
        self.assertEqual(len(plan["label_conflicts"]), 1)
        for item in plan["items"]:
            if item["family"] in {"pear_0", "apple_0"}:
                self.assertEqual(item["status"], "pending_review")
                self.assertIn("confirmed_content_label_conflict", [r["code"] for r in item["reasons"]])

    def test_linked_source_with_different_photos_is_grouped_without_shape_inference(self):
        edges = [{"a": "pear_0", "b": "apple_0", "type": "shared_scene"},
                 {"a": "apple_0", "b": "rectangle_0", "type": "partial_overlap"}]
        audit, quality = self.fixture(edges)
        plan = curation_plan(audit, quality)
        assign_components(plan)
        linked = [i for i in plan["items"] if i["family"] in {"pear_0", "apple_0", "rectangle_0"}]
        self.assertEqual(len({i["source_group_id"] for i in linked}), 1)
        self.assertEqual(len({i["reserved_split"] for i in linked}), 1)
        self.assertTrue(all(i["status"] == "included_reference_label" for i in linked))

    def test_review_hash_bindings_cannot_silently_reuse_changed_images(self):
        a, b = self.records[0], self.records[1]
        self.review["relations"] = [{"a": a["family"], "b": b["family"], "type": "shared_scene",
                                      "note": "TEST ONLY", "bindings": {a["path"]: a["file_sha256"], b["path"]: "stale"}}]
        with self.assertRaisesRegex(ValueError, "bindings"):
            validate_review(self.review, self.records, raw_snapshot(self.raw))

    def test_missing_quality_never_passes_by_default(self):
        audit, quality = self.fixture()
        quality["items"].pop("pear_0")
        with self.assertRaisesRegex(ValueError, "quality"):
            curation_plan(audit, quality)

    def test_detector_flags_only_create_review_candidates(self):
        report = {"status": "pose_ready", "person_count": 1,
                  "persons": [{"bbox_xyxy": [0, 8, 78, 118], "keypoints": [{"reliable": False}] * 17}]}
        flags = pose_reasons(report, (80, 120))
        self.assertEqual({f["code"] for f in flags}, {"head_visibility_uncertain", "frame_contact_possible"})
        audit, quality = self.fixture(flags={"pear_0": flags})
        item = next(i for i in curation_plan(audit, quality)["items"] if i["family"] == "pear_0")
        self.assertEqual(item["status"], "pending_review")
        self.assertFalse(item["label_verified_by_measurement"])

    def test_pose_missing_people_or_keypoints_are_explicit(self):
        for status in ("no_person", "multiple_people", "insufficient_keypoints"):
            flags = pose_reasons({"status": status, "person_count": 0}, (80, 120))
            self.assertEqual(flags[0]["code"], "pose_" + status)

    def test_split_reproducible_and_ignores_old_split(self):
        audit, quality = self.fixture()
        a, b = curation_plan(audit, quality), curation_plan(audit, quality)
        self.assertEqual(assign_components(a, seed=99), assign_components(b, seed=99))
        self.assertEqual({i["old_split"] for i in a["items"]}, {"train"})
        self.assertEqual({i["reserved_split"] for i in a["items"]}, {"train", "valid", "test"})

    def test_bad_ratio_and_insufficient_groups_are_rejected(self):
        audit, quality = self.fixture()
        plan = curation_plan(audit, quality)
        with self.assertRaises(ValueError):
            assign_components(plan, ratios=(1, 0, 0))
        plan["items"] = plan["items"][:2]
        with self.assertRaises(ValueError):
            assign_components(plan)

    def test_build_copies_independent_bytes_preserves_raw_and_no_truth_claim(self):
        audit, quality = self.fixture()
        self.write_fixture(audit, quality)
        summary = build_cleaned(self.output)
        self.assertEqual(summary["included_images"], 15)
        self.assertFalse(summary["official_finetuning_ready"])
        self.assertFalse(summary["labels_measurement_verified"])
        self.assertFalse(summary["independent_people_verified"])
        self.assertEqual(raw_snapshot(self.raw), audit["raw_snapshot"])
        self.assertEqual(verify_cleaned(self.output)["errors"], [])
        self.assertTrue((self.output / "review/index.html").is_file())

    def test_build_never_overwrites_existing_version(self):
        audit, quality = self.fixture()
        self.write_fixture(audit, quality)
        build_cleaned(self.output)
        before = sha256(self.output / "manifest.json")
        with self.assertRaisesRegex(ValueError, "already exist"):
            build_cleaned(self.output)
        self.assertEqual(sha256(self.output / "manifest.json"), before)

    def test_pending_images_have_no_training_copy(self):
        audit, quality = self.fixture(flags={"pear_0": [{"code": "manual_collage"}]})
        self.write_fixture(audit, quality)
        summary = build_cleaned(self.output)
        self.assertEqual(summary["pending_review_representatives"], 1)
        manifest = read_json(self.output / "manifest.json")
        self.assertIsNone(next(i for i in manifest["items"] if i["family"] == "pear_0")["cleaned_path"])

    def test_raw_changed_or_added_file_blocks_stale_build(self):
        audit, quality = self.fixture()
        self.write_fixture(audit, quality)
        (self.raw / "new.txt").write_text("TEST", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Raw files changed"):
            load_audit(self.output)
        with self.assertRaises(ValueError):
            assert_raw_unchanged(self.raw, audit)

    def test_corrupted_cleaned_copy_detected(self):
        audit, quality = self.fixture()
        self.write_fixture(audit, quality)
        build_cleaned(self.output)
        path = next((self.output / "train").rglob("*.jpg"))
        path.write_bytes(b"corrupt fixture copy")
        self.assertTrue(verify_cleaned(self.output)["errors"])

    def test_altered_folder_label_or_shape_truth_detected(self):
        audit, quality = self.fixture()
        self.write_fixture(audit, quality)
        build_cleaned(self.output)
        path = self.output / "manifest.json"
        manifest = read_json(path)
        manifest["items"][0]["label_verified_by_measurement"] = True
        write_json(path, manifest, overwrite=True)
        self.assertIn("Curation metadata altered", " ".join(verify_cleaned(self.output)["errors"]))

    def test_manually_edited_split_is_detected(self):
        audit, quality = self.fixture()
        self.write_fixture(audit, quality)
        build_cleaned(self.output)
        path = self.output / "manifest.json"
        manifest = read_json(path)
        manifest["items"][0]["reserved_split"] = "wrong"
        write_json(path, manifest, overwrite=True)
        self.assertTrue(verify_cleaned(self.output)["errors"])

    def test_quality_cannot_be_reused_after_audit_change(self):
        audit, quality = self.fixture()
        self.write_fixture(audit, quality)
        audit["note"] = "changed"
        write_json(self.output / "audit.json", audit, overwrite=True)
        with self.assertRaisesRegex(ValueError, "stale"):
            build_cleaned(self.output)

    def test_additional_visual_flags_do_not_rewrite_inference_history(self):
        audit, quality = self.fixture()
        self.write_fixture(audit, quality)
        record = self.records[0]
        additions = copy.deepcopy(self.review)
        additions["flags"] = [{"family": record["family"], "reason": "back_view", "note": "TEST ONLY",
                                "bindings": {record["path"]: record["file_sha256"]}}]
        write_json(self.output / "review_additions.json", additions)
        old_quality = sha256(self.output / "quality.json")
        effective, digest = effective_audit(audit, self.output)
        self.assertTrue(digest)
        self.assertFalse(audit["review"]["flags"])
        self.assertTrue(effective["review"]["flags"])
        summary = build_cleaned(self.output)
        self.assertEqual(summary["pending_review_representatives"], 1)
        self.assertEqual(sha256(self.output / "quality.json"), old_quality)

    def test_audit_bad_image_reported_and_raw_preserved(self):
        review_path = self.base / "review.json"
        write_json(review_path, self.review)
        record = self.records[0]
        (self.raw / record["path"]).write_bytes(b"bad image fixture")
        before = raw_snapshot(self.raw)
        with patch("app.data_prep.roboflow_cleaning._sift_candidates", return_value=[]):
            result = audit_raw(self.raw, self.output, review_path, progress=silent)
        self.assertEqual(len(result["decode_errors"]), 1)
        self.assertEqual(before, raw_snapshot(self.raw))
        with self.assertRaisesRegex(ValueError, "new/empty"):
            audit_raw(self.raw, self.output, review_path, progress=silent)

    def test_pose_scan_with_stub_only_does_not_create_shape_labels(self):
        audit, _ = self.fixture()
        self.output.mkdir()
        write_json(self.output / "audit.json", audit)
        class Stub:
            weights = SERVICE_ROOT / "weights/yolov8n-pose.pt"
            def analyze(self, image):
                return {"status": "pose_ready", "person_count": 1, "body_shape": None,
                        "persons": [{"bbox_xyxy": [5, 5, 75, 115], "keypoints": [{"reliable": True}] * 17}]}
        result = quality_scan(self.output, detector=Stub(), progress=silent)
        self.assertEqual(len(result["items"]), 15)
        self.assertTrue(all(i["report"]["body_shape"] is None for i in result["items"].values()))
        self.assertEqual(raw_snapshot(self.raw), audit["raw_snapshot"])


if __name__ == "__main__":
    unittest.main()
