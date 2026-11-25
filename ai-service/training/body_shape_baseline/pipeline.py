"""Small reproducible ImageNet ResNet18 baseline with a sealed one-pass test.

Uses only included cleaned manifest rows. No YOLO/FashionNet changes, hidden
downloads, test-based selection, dataset writes, or anatomical claims.
"""

from collections import Counter
import gc
import hashlib
import importlib.metadata as metadata
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import random
import statistics
import time
from uuid import uuid4

import numpy as np
from PIL import Image, ImageDraw, ImageOps
import psutil
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset
import torchvision
from torchvision import transforms
from torchvision.models import resnet18

from app.data_prep.roboflow_cleaning import DEFAULT_OUTPUT as CLEANED, PURPOSE, verify_cleaned
from app.services.pose_detector import SERVICE_ROOT
from app.utils.image_utils import load_image
from app.validation.outline_dataset import dataset_root, local_path, read_json, sha256, utc_now, write_json

CONFIG = SERVICE_ROOT / "training/body_shape_baseline/config.json"
WEIGHTS = SERVICE_ROOT / "weights/resnet18-f37072fd.pth"
WEIGHTS_URL = "https://download.pytorch.org/models/resnet18-f37072fd.pth"
CLASSES = ("apple", "pear", "hourglass", "rectangle", "inverted_triangle")
ARTIFACTS = SERVICE_ROOT / "models/body_shape_baseline"
DIRECTML_METADATA = {
    "version_checked": "0.2.5.dev240914", "requires_torch": "2.4.1", "requires_torchvision": "0.19.1",
    "source": "https://pypi.org/pypi/torch-directml/0.2.5.dev240914/json",
}
PROTECTED = (
    "models/fashionnet.pt", "app/services/fashionnet_model.py", "models/products.csv", "models/product_emb.npy",
    "weights/yolov8n-pose.pt", "weights/yolov8n-seg.pt", "app/services/pose_detector.py",
    "app/services/person_segmenter.py", "app/services/body_measurement.py", "app/services/body_outline_analyzer.py",
    "app/utils/image_utils.py", "app/utils/validators.py", "app/data_prep/roboflow_cleaning.py",
)


def configuration(path=CONFIG):
    data = read_json(path)
    if data.get("classes") != list(CLASSES) or data.get("reference_labels_acknowledged") is not True:
        raise ValueError("This experiment requires the five explicit reference labels and their acknowledgement.")
    if data.get("image_size") != 224 or data.get("num_workers") != 0:
        raise ValueError("Baseline protocol uses 224px padding and Windows-safe num_workers=0.")
    for key in ("head_max_epochs", "fine_max_epochs", "patience", "head_min_epochs", "fine_min_epochs"):
        if type(data.get(key)) is not int or data[key] <= 0:
            raise ValueError(f"Invalid {key}.")
    return data


def package_versions():
    names = ("torch", "torchvision", "numpy", "Pillow", "matplotlib", "psutil", "ultralytics", "opencv-python", "torch-directml")
    versions = {}
    for name in names:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = None
    return versions


def environment():
    return {"python": platform.python_version(), "executable": str(Path(os.sys.executable).resolve()),
            "platform": platform.platform(), "versions": package_versions(),
            "physical_cpus": psutil.cpu_count(logical=False), "logical_cpus": os.cpu_count(),
            "memory_total_gib": psutil.virtual_memory().total / 1024**3,
            "memory_available_gib": psutil.virtual_memory().available / 1024**3,
            "cuda_available": torch.cuda.is_available(), "directml_metadata": DIRECTML_METADATA}


def file_snapshot(root):
    return {p.relative_to(root).as_posix(): sha256(p) for p in sorted(root.rglob("*")) if p.is_file()}


def protected_snapshot():
    return {relative: sha256(SERVICE_ROOT / relative) for relative in PROTECTED}


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def preflight(root=CLEANED, config=None):
    config = configuration() if config is None else config
    root = dataset_root(root)
    check = verify_cleaned(root)
    if check["errors"]:
        raise ValueError("Dataset verification failed: " + "; ".join(check["errors"]))
    manifest = read_json(root / "manifest.json")
    if manifest.get("purpose") != PURPOSE:
        raise ValueError("Only the separately curated reference-label dataset is accepted.")
    included = [item for item in manifest["items"] if item["status"] == "included_reference_label"]
    counts = {s: sum(i["reserved_split"] == s for i in included) for s in ("train", "valid", "test")}
    if counts != config["expected_counts"]:
        raise ValueError(f"Counts changed from the frozen experiment: {counts}.")
    groups = {}
    for item in included:
        group, split = item["source_group_id"], item["reserved_split"]
        if group in groups and groups[group] != split:
            raise ValueError("Source-group leakage.")
        groups[group] = split
        if item["reference_label"] not in CLASSES or item.get("label_verified_by_measurement") is not False:
            raise ValueError("Unexpected label metadata.")
    snapshot = file_snapshot(root)
    return {"dataset": str(root), "counts": counts, "included_source_groups": len(groups),
            "class_to_idx": {label: i for i, label in enumerate(CLASSES)},
            "dataset_fingerprint": fingerprint(snapshot), "dataset_files": snapshot,
            "protected_files": protected_snapshot(), "environment": environment(),
            "config_fingerprint": fingerprint(config), "training_code_sha256": sha256(Path(__file__)),
            "reference_labels_only": True, "independent_people_verified": False,
            "note": "Preflight hashes test files for integrity only. No test predictions or model-based metrics are computed."}


def new_output(path):
    path = dataset_root(path)
    if path.is_relative_to(CLEANED) or CLEANED.is_relative_to(path) or path.is_relative_to(CLEANED.parent / "raw_roboflow"):
        raise ValueError("Training outputs must be separate from raw and cleaned datasets.")
    path.mkdir(parents=True, exist_ok=False)
    return path


class Letterbox:
    def __init__(self, size=224, fill=(124, 116, 104)):
        self.size, self.fill = size, tuple(fill)

    def __call__(self, image):
        image = image.convert("RGB")
        ratio = self.size / max(image.size)
        size = (max(1, round(image.width * ratio)), max(1, round(image.height * ratio)))
        resized = image.resize(size, Image.Resampling.BILINEAR)
        canvas = Image.new("RGB", (self.size, self.size), self.fill)
        canvas.paste(resized, ((self.size - size[0]) // 2, (self.size - size[1]) // 2))
        return canvas


def image_transform(config, training=False):
    steps = []
    if training:
        augment = config["train_augmentation"]
        steps.extend([transforms.RandomHorizontalFlip(augment["horizontal_flip_probability"]),
                      transforms.ColorJitter(brightness=augment["brightness"], contrast=augment["contrast"],
                                             saturation=augment["saturation"])])
    steps.extend([Letterbox(config["image_size"], config["padding_rgb"]), transforms.ToTensor(),
                  transforms.Normalize(config["mean"], config["std"])])
    return transforms.Compose(steps)


class IncludedImages(Dataset):
    def __init__(self, root, split, config, *, allow_test=False, limit=None):
        if split not in {"train", "valid", "test"} or (split == "test" and not allow_test):
            raise ValueError("Test images are locked until model selection is sealed.")
        self.root, self.split = dataset_root(root), split
        manifest = read_json(self.root / "manifest.json")
        self.items = sorted((i for i in manifest["items"] if i["status"] == "included_reference_label"
                             and i["reserved_split"] == split), key=lambda i: i["cleaned_path"])
        if limit is not None:
            buckets = {name: [i for i in self.items if i["reference_label"] == name] for name in CLASSES}
            selected = []
            while len(selected) < min(limit, len(self.items)):
                for name in CLASSES:
                    if buckets[name] and len(selected) < limit:
                        selected.append(buckets[name].pop(0))
            self.items = selected
        if not self.items:
            raise ValueError(f"Empty split: {split}.")
        # Cache only this permitted split's decoded source images (small dataset).
        self.images = [load_image(local_path(self.root, i["cleaned_path"])) for i in self.items]
        self.transform = image_transform(config, training=split == "train")

    def __len__(self):
        return len(self.items)

    def __getitem__(self, index):
        item = self.items[index]
        return self.transform(self.images[index]), CLASSES.index(item["reference_label"]), index


def seed_all(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True, warn_only=True)


def make_model(weights=WEIGHTS):
    if not weights.is_file() or not sha256(weights).startswith("f37072fd"):
        raise ValueError("Missing/invalid official ResNet18 ImageNet weights; no automatic download.")
    model = resnet18(weights=None)
    model.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True), strict=True)
    model.fc = nn.Linear(model.fc.in_features, len(CLASSES))
    return model


def set_stage(model, stage):
    if stage not in {"head", "layer4"}:
        raise ValueError("Unknown training stage.")
    for name, parameter in model.named_parameters():
        parameter.requires_grad = name.startswith("fc.") or (stage == "layer4" and name.startswith("layer4."))
    # Tiny batches: retain pretrained BN buffers even in the unfrozen final block.
    model.eval()
    model.fc.train()


def optimizer_for(model, stage, config):
    if stage == "head":
        groups = [{"params": list(model.fc.parameters()), "lr": config["head_lr"]}]
    else:
        groups = [{"params": list(model.layer4.parameters()), "lr": config["backbone_lr"]},
                  {"params": list(model.fc.parameters()), "lr": config["fine_head_lr"]}]
    return torch.optim.AdamW(groups, weight_decay=config["weight_decay"], foreach=False)


def device_from_name(name):
    if name == "cpu":
        return torch.device("cpu")
    if name == "directml":
        import torch_directml
        return torch_directml.device()
    raise ValueError("Only cpu or directml are supported by this baseline.")


def metrics(truth, predictions):
    matrix = np.zeros((len(CLASSES), len(CLASSES)), dtype=np.int64)
    if len(truth) != len(predictions) or not truth:
        raise ValueError("Non-empty equally-sized truth and prediction arrays required.")
    for actual, predicted in zip(truth, predictions):
        if not 0 <= actual < len(CLASSES) or not 0 <= predicted < len(CLASSES):
            raise ValueError("Class index outside the frozen mapping.")
        matrix[actual, predicted] += 1
    scores = {}
    for i, name in enumerate(CLASSES):
        tp, actual, predicted = int(matrix[i, i]), int(matrix[i].sum()), int(matrix[:, i].sum())
        precision, recall = (tp / predicted if predicted else 0.), (tp / actual if actual else 0.)
        scores[name] = {"precision": precision, "recall": recall,
                        "f1": 2 * tp / (actual + predicted) if actual + predicted else 0., "support": actual}
    return {"accuracy": float(np.trace(matrix) / len(truth)),
            "macro_f1": float(np.mean([s["f1"] for s in scores.values()])),
            "per_class": scores, "confusion_matrix": matrix.tolist(), "class_order": list(CLASSES),
            "samples": len(truth), "label_meaning": "unverified_original_reference_labels"}


def run_epoch(model, loader, device, *, optimizer=None):
    if optimizer is None:
        model.eval()
    truth, predictions, details = [], [], []
    loss_total, total = 0., 0
    criterion = nn.CrossEntropyLoss()
    for images, targets, indices in loader:
        images, targets = images.to(device), targets.to(device)
        with torch.set_grad_enabled(optimizer is not None):
            if optimizer is not None:
                optimizer.zero_grad(set_to_none=True)
            logits = model(images)
            loss = criterion(logits, targets)
            if not bool(torch.isfinite(loss).item()):
                raise ValueError("Non-finite loss; stop before any test evaluation.")
            if optimizer is not None:
                loss.backward()
                if any(p.grad is not None and not bool(torch.isfinite(p.grad).all().item()) for p in model.parameters() if p.requires_grad):
                    raise ValueError("Non-finite gradient.")
                optimizer.step()
        probabilities = torch.softmax(logits.detach(), dim=1).cpu()
        predicted = probabilities.argmax(dim=1)
        truth.extend(targets.detach().cpu().tolist())
        predictions.extend(predicted.tolist())
        details.extend({"index": int(i), "predicted_index": int(p), "probabilities": row.tolist()}
                       for i, p, row in zip(indices, predicted, probabilities))
        loss_total += float(loss.detach().cpu().item()) * len(targets)
        total += len(targets)
    result = metrics(truth, predictions)
    result["loss"] = loss_total / total
    return result, details


def loader(data, batch_size, seed=42, training=False):
    return DataLoader(data, batch_size=batch_size, shuffle=training, num_workers=0,
                      generator=torch.Generator().manual_seed(seed), drop_last=False)


def benchmark(root, output, config):
    output = new_output(output)
    pre = preflight(root, config)
    write_json(output / "preflight.json", pre)
    sample = IncludedImages(root, "train", config, limit=max(config["benchmark_batch_sizes"]))
    seed_all(config["seed"])
    trials = []
    names = ["cpu"]
    dml = {"available": False, "benchmarked": False, "metadata": DIRECTML_METADATA}
    if importlib.util.find_spec("torch_directml") is None:
        dml["reason"] = (f"torch-directml is absent. Available package pins torch==2.4.1 and torchvision==0.19.1; "
                         f"current environment has torch={torch.__version__}, torchvision={torchvision.__version__}. "
                         "No package installation/downgrade was performed in the FashionNet/YOLO environment.")
    else:
        try:
            device_from_name("directml")
            names.append("directml")
            dml["available"] = True
        except Exception as exc:
            dml["reason"] = repr(exc)
    for name in names:
        threads_options = config["benchmark_threads"] if name == "cpu" else [min(4, os.cpu_count() or 1)]
        for threads in threads_options:
            for batch_size in config["benchmark_batch_sizes"]:
                trial = {"device": name, "threads": threads, "batch_size": batch_size, "stable": False}
                model = optimizer = None
                try:
                    torch.set_num_threads(threads)
                    seed_all(config["seed"])
                    device = device_from_name(name)
                    model = make_model().to(device)
                    set_stage(model, "layer4")
                    optimizer = optimizer_for(model, "layer4", config)
                    images, targets, _ = next(iter(loader(sample, batch_size)))
                    images, targets = images.to(device), targets.to(device)
                    times = []
                    for step in range(config["benchmark_warmup_steps"] + config["benchmark_measured_steps"]):
                        start = time.perf_counter()
                        optimizer.zero_grad(set_to_none=True)
                        loss = nn.functional.cross_entropy(model(images), targets)
                        loss.backward()
                        optimizer.step()
                        value = float(loss.detach().cpu().item())
                        _ = float(model.fc.weight.detach().sum().cpu().item())  # Synchronize device work.
                        if not math.isfinite(value):
                            raise ValueError("Non-finite benchmark loss.")
                        if step >= config["benchmark_warmup_steps"]:
                            times.append(time.perf_counter() - start)
                    median = statistics.median(times)
                    trial.update(stable=True, measured_step_seconds=times, median_step_seconds=median,
                                 images_per_second=batch_size / median,
                                 process_rss_mib=psutil.Process().memory_info().rss / 1024**2)
                    if name == "directml":
                        dml["benchmarked"] = True
                except Exception as exc:
                    trial["error"] = repr(exc)
                finally:
                    del optimizer, model
                    gc.collect()
                trials.append(trial)
                print(f"Benchmark {name} threads={threads} batch={batch_size}: {trial.get('images_per_second', trial.get('error'))}", flush=True)
    usable = [t for t in trials if t["stable"]]
    if not usable:
        raise ValueError("No stable benchmark configuration.")
    selected = max(usable, key=lambda t: t["images_per_second"])
    result = {"created_at": utc_now(), "dataset_fingerprint": pre["dataset_fingerprint"],
              "config_fingerprint": fingerprint(config), "versions": package_versions(), "pretrained_sha256": sha256(WEIGHTS),
              "training_code_sha256": sha256(Path(__file__)), "directml": dml, "trials": trials,
              "selected": selected, "test_evaluated": False,
              "method": "same real train batch; ImageNet ResNet18; layer4+head forward/backward/AdamW; one warmup, median measured steps; no test"}
    write_json(output / "benchmark.json", result)
    return output / "benchmark.json"


def load_benchmark(path, root, config):
    result = read_json(path)
    pre = preflight(root, config)
    if (result["dataset_fingerprint"] != pre["dataset_fingerprint"] or result["config_fingerprint"] != fingerprint(config)
            or result["versions"] != package_versions() or result["pretrained_sha256"] != sha256(WEIGHTS)
            or result.get("training_code_sha256") != sha256(Path(__file__))):
        raise ValueError("Benchmark is stale; do not reuse a different dataset/config/environment.")
    if not result["selected"].get("stable"):
        raise ValueError("Unstable benchmark configuration.")
    return result, pre


def smoke(root, output, config, benchmark_path):
    result, pre = load_benchmark(benchmark_path, root, config)
    output = new_output(output)
    selected = result["selected"]
    torch.set_num_threads(selected["threads"])
    seed_all(config["seed"])
    device = device_from_name(selected["device"])
    train = IncludedImages(root, "train", config, limit=16)
    valid = IncludedImages(root, "valid", config, limit=8)
    model = make_model().to(device)
    original_bn = {n: b.detach().cpu().clone() for n, b in model.named_buffers()}
    original_conv = model.conv1.weight.detach().cpu().clone()
    original_fc = model.fc.weight.detach().cpu().clone()
    rows = []
    for stage in ("head", "layer4"):
        set_stage(model, stage)
        optimizer = optimizer_for(model, stage, config)
        train_result, _ = run_epoch(model, loader(train, selected["batch_size"], training=True), device, optimizer=optimizer)
        val_result, _ = run_epoch(model, loader(valid, selected["batch_size"]), device)
        rows.append({"stage": stage, "train": train_result, "valid_subset": val_result})
    checks = {"finite_losses": all(math.isfinite(r["train"]["loss"]) and math.isfinite(r["valid_subset"]["loss"]) for r in rows),
              "head_weights_changed": not torch.equal(original_fc, model.fc.weight.detach().cpu()),
              "early_backbone_unchanged": torch.equal(original_conv, model.conv1.weight.detach().cpu()),
              "batchnorm_buffers_unchanged": all(torch.equal(original_bn[n], b.detach().cpu()) for n, b in model.named_buffers())}
    report = {"passed": all(checks.values()), "checks": checks, "stages": rows, "test_evaluated": False,
              "dataset_fingerprint": pre["dataset_fingerprint"], "config_fingerprint": fingerprint(config),
              "benchmark_sha256": sha256(benchmark_path), "training_code_sha256": sha256(Path(__file__)),
              "note": "Train/valid subset numerical smoke only; this is not the final model or test estimate."}
    write_json(output / "smoke.json", report)
    preview = Image.new("RGB", (224 * 4, 250 * 2), "white")
    draw = ImageDraw.Draw(preview)
    for row, data in enumerate((train, valid)):
        for col in range(4):
            tensor, label, _ = data[col]
            array = tensor * torch.tensor(config["std"])[:, None, None] + torch.tensor(config["mean"])[:, None, None]
            image = Image.fromarray((array.clamp(0, 1).permute(1, 2, 0).numpy() * 255).astype(np.uint8))
            preview.paste(image, (col * 224, row * 250))
            draw.text((col * 224 + 3, row * 250 + 226), f"{data.split}: {CLASSES[label]}", fill="black")
    preview.save(output / "preprocessing_preview.jpg", quality=90)
    if not report["passed"]:
        raise ValueError("Smoke checks failed; do not train.")
    return output / "smoke.json"


class EarlyStopping:
    def __init__(self, patience, minimum_epochs, delta, initial_best=-math.inf):
        self.patience, self.minimum_epochs, self.delta = patience, minimum_epochs, delta
        self.best, self.bad_epochs = initial_best, 0

    def update(self, score, epoch):
        if not math.isfinite(score):
            raise ValueError("Non-finite validation Macro-F1.")
        improved = score > self.best + self.delta
        if improved:
            self.best, self.bad_epochs = score, 0
        else:
            self.bad_epochs += 1
        return improved, epoch >= self.minimum_epochs and self.bad_epochs >= self.patience


def save_checkpoint(path, model, config, *, stage, epoch, validation, provenance):
    temporary = path.with_name(path.name + "." + uuid4().hex + ".tmp")
    torch.save({"format_version": 1, "architecture": "resnet18", "model_state_dict": {k: v.detach().cpu() for k, v in model.state_dict().items()},
                "classes": list(CLASSES), "class_to_idx": {c: i for i, c in enumerate(CLASSES)},
                "config": config, "stage": stage, "epoch": epoch, "validation": validation,
                "pretrained": {"name": "ResNet18_Weights.IMAGENET1K_V1", "url": WEIGHTS_URL, "sha256": sha256(WEIGHTS)},
                "dataset_fingerprint": provenance["dataset_fingerprint"], "reference_labels_only": True,
                "measurement_verified": False, "torch_version": str(torch.__version__),
                "torchvision_version": str(torchvision.__version__)}, temporary)
    temporary.replace(path)  # Only a checkpoint owned by this newly created run.


def restore_model(checkpoint, device):
    data = torch.load(checkpoint, map_location="cpu", weights_only=True)
    if data.get("architecture") != "resnet18" or data.get("classes") != list(CLASSES) or data.get("measurement_verified") is not False:
        raise ValueError("Checkpoint architecture/mapping/reference-label metadata mismatch.")
    model = resnet18(weights=None)
    model.fc = nn.Linear(model.fc.in_features, len(CLASSES))
    model.load_state_dict(data["model_state_dict"], strict=True)
    return model.to(device), data


def assert_frozen_inputs(root, pre):
    if file_snapshot(dataset_root(root)) != pre["dataset_files"]:
        raise ValueError("Cleaned dataset changed during the experiment.")
    if protected_snapshot() != pre["protected_files"]:
        raise ValueError("A protected existing model/data/code file changed.")
    if package_versions() != pre["environment"]["versions"]:
        raise ValueError("Runtime packages changed during the experiment.")
    check = verify_cleaned(dataset_root(root))
    if check["errors"]:
        raise ValueError("Raw/cleaned verification failed after training.")


def plot_history(history, output, selection):
    os.environ["MPLCONFIGDIR"] = str(output / ".matplotlib")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))
    x = [r["epoch"] for r in history]
    boundaries = [r["epoch"] - .5 for r in history if r["stage"] == "layer4" and r["stage_epoch"] == 1]
    for ax, key, title in zip(axes, ("loss", "accuracy", "macro_f1"), ("Cross entropy", "Accuracy", "Macro-F1")):
        ax.plot(x, [r["train"][key] for r in history], label="Train (augmentation)")
        ax.plot(x, [r["valid"][key] for r in history], label="Validation")
        for boundary in boundaries:
            ax.axvline(boundary, linestyle="--", color="gray", alpha=.7)
        ax.axvline(selection["epoch"], color="green", linestyle=":", alpha=.6, label="Selected epoch")
        ax.set(xlabel="Epoch", ylabel=title, title=title)
        if key != "loss":
            ax.set_ylim(0, 1.03)
        ax.grid(alpha=.2)
        ax.legend(fontsize=8)
    fig.suptitle("ResNet18 baseline — unverified reference labels")
    fig.tight_layout()
    fig.savefig(output / "training_curves.png", dpi=160)
    plt.close(fig)


def plot_confusion(result, output):
    os.environ["MPLCONFIGDIR"] = str(output / ".matplotlib")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    matrix = np.asarray(result["confusion_matrix"])
    fig, ax = plt.subplots(figsize=(8, 6.5))
    ax.imshow(matrix, cmap="Blues", vmin=0)
    labels = [c.replace("_", "\n") for c in CLASSES]
    ax.set(xticks=range(5), yticks=range(5), xticklabels=labels, yticklabels=labels,
           xlabel="Predicted reference label", ylabel="Dataset reference label", title="Test confusion matrix (one evaluation)")
    for i in range(5):
        for j in range(5):
            ax.text(j, i, str(matrix[i, j]), ha="center", va="center", color="white" if matrix[i, j] > matrix.max() / 2 else "black")
    fig.tight_layout()
    fig.savefig(output / "confusion_matrix.png", dpi=160)
    plt.close(fig)


def acquire_test_lock(output, checkpoint_hash):
    if (output / "test_metrics.json").exists():
        raise ValueError("Test metrics already exist. Re-evaluation is prohibited.")
    lock = output / "test_evaluation_once.json"
    try:
        with lock.open("x", encoding="utf-8") as stream:
            json.dump({"status": "started", "started_at": utc_now(), "evaluation_count": 1,
                       "checkpoint_sha256": checkpoint_hash, "automatic_retry_allowed": False}, stream, indent=2)
    except FileExistsError as exc:
        raise ValueError("Test evaluation was already started; never retry it automatically.") from exc
    return lock


def evaluate_test_once(root, output, config, selected, device):
    seal = read_json(output / "model_selection.json")
    checkpoint = output / "best.pt"
    if seal.get("status") != "sealed_before_test" or seal["checkpoint_sha256"] != sha256(checkpoint):
        raise ValueError("Model selection must be sealed before reading test images.")
    if seal["config_fingerprint"] != fingerprint(config):
        raise ValueError("Training config changed after selection.")
    lock = acquire_test_lock(output, seal["checkpoint_sha256"])
    start = time.perf_counter()
    # This is the first and only model-based read of test images in the run.
    test = IncludedImages(root, "test", config, allow_test=True)
    model, checkpoint_info = restore_model(checkpoint, device)
    result, predictions = run_epoch(model, loader(test, selected["batch_size"]), device)
    result.update(checkpoint_sha256=seal["checkpoint_sha256"], evaluation_count=1,
                  selected_stage=checkpoint_info["stage"], selected_epoch=checkpoint_info["epoch"],
                  elapsed_seconds=time.perf_counter() - start, measurement_verified=False)
    output_predictions = []
    for row in predictions:
        item = test.items[row["index"]]
        output_predictions.append({"image": item["cleaned_path"], "source_group_id": item["source_group_id"],
                                   "reference_label": item["reference_label"], "predicted_reference_label": CLASSES[row["predicted_index"]],
                                   "probabilities": dict(zip(CLASSES, row["probabilities"]))})
    write_json(output / "test_metrics.json", result)
    write_json(output / "test_predictions.json", output_predictions)
    write_json(lock, {**read_json(lock), "status": "completed", "completed_at": utc_now()}, overwrite=True)
    plot_confusion(result, output)
    return result


def train(root, output, config, benchmark_path, smoke_path):
    bench, pre = load_benchmark(benchmark_path, root, config)
    smoke_result = read_json(smoke_path)
    if (not smoke_result.get("passed") or smoke_result.get("test_evaluated") is not False
            or smoke_result["dataset_fingerprint"] != pre["dataset_fingerprint"]
            or smoke_result["config_fingerprint"] != fingerprint(config)
            or smoke_result["benchmark_sha256"] != sha256(benchmark_path)
            or smoke_result.get("training_code_sha256") != sha256(Path(__file__))):
        raise ValueError("A passing current smoke test without test-set evaluation is required.")
    output = new_output(output)
    selected = bench["selected"]
    torch.set_num_threads(selected["threads"])
    seed_all(config["seed"])
    device = device_from_name(selected["device"])
    write_json(output / "config.json", {**config, "selected_device": selected["device"], "batch_size": selected["batch_size"], "threads": selected["threads"]})
    write_json(output / "label_mapping.json", {"classes": list(CLASSES), "class_to_idx": pre["class_to_idx"],
                                               "label_status": "unverified_original_reference_labels"})
    write_json(output / "provenance.json", {**pre, "benchmark_path": str(Path(benchmark_path).resolve()),
                                            "benchmark_sha256": sha256(benchmark_path), "smoke_path": str(Path(smoke_path).resolve()),
                                            "smoke_sha256": sha256(smoke_path), "pretrained_sha256": sha256(WEIGHTS)})
    write_json(output / "run_status.json", {"status": "training", "created_at": utc_now(), "test_evaluated": False})
    train_data, valid_data = IncludedImages(root, "train", config), IncludedImages(root, "valid", config)
    train_loader = loader(train_data, selected["batch_size"], config["seed"], training=True)
    valid_loader = loader(valid_data, selected["batch_size"])
    majority = max(range(len(CLASSES)), key=lambda index: sum(i["reference_label"] == CLASSES[index] for i in train_data.items))
    majority_valid = metrics([CLASSES.index(i["reference_label"]) for i in valid_data.items], [majority] * len(valid_data))
    write_json(output / "validation_majority_baseline.json", majority_valid)
    model = make_model().to(device)
    best_score, best_info, history = -math.inf, None, []
    phase_info = []
    start = time.perf_counter()

    def phase(stage, maximum, minimum, initial_best=-math.inf):
        nonlocal model, best_score, best_info
        set_stage(model, stage)
        optimizer = optimizer_for(model, stage, config)
        stopping = EarlyStopping(config["patience"], minimum, config["min_macro_f1_improvement"], initial_best)
        stopped = False
        for stage_epoch in range(1, maximum + 1):
            epoch_start = time.perf_counter()
            set_stage(model, stage)
            train_result, _ = run_epoch(model, train_loader, device, optimizer=optimizer)
            valid_result, _ = run_epoch(model, valid_loader, device)
            epoch = len(history) + 1
            row = {"epoch": epoch, "stage": stage, "stage_epoch": stage_epoch,
                   "train": train_result, "valid": valid_result, "seconds": time.perf_counter() - epoch_start}
            history.append(row)
            _, stopped = stopping.update(valid_result["macro_f1"], stage_epoch)
            # min_delta controls patience only. Checkpoint selection always uses
            # the actual highest Macro-F1, including small strict improvements.
            if valid_result["macro_f1"] > best_score + 1e-12:
                best_score = valid_result["macro_f1"]
                best_info = {"stage": stage, "epoch": epoch, "stage_epoch": stage_epoch, "validation": valid_result}
                save_checkpoint(output / "best.pt", model, config, stage=stage, epoch=epoch, validation=valid_result, provenance=pre)
                if stage == "head":
                    save_checkpoint(output / "best_head.pt", model, config, stage=stage, epoch=epoch, validation=valid_result, provenance=pre)
            write_json(output / "history.json", history, overwrite=True)
            print(f"Epoch {epoch:02d} [{stage} {stage_epoch:02d}] loss={train_result['loss']:.4f}/{valid_result['loss']:.4f} "
                  f"acc={train_result['accuracy']:.3f}/{valid_result['accuracy']:.3f} "
                  f"val_macro_f1={valid_result['macro_f1']:.4f} ({row['seconds']:.1f}s)", flush=True)
            if stopped:
                break
        phase_info.append({"stage": stage, "epochs": stage_epoch, "early_stopped": stopped,
                           "best_macro_f1": stopping.best, "trainable_parameters": sum(p.numel() for p in model.parameters() if p.requires_grad)})

    phase("head", config["head_max_epochs"], config["head_min_epochs"])
    model, head = restore_model(output / "best_head.pt", device)
    permit = (head["validation"]["macro_f1"] >= majority_valid["macro_f1"] + config["fine_tune_margin_over_majority_macro_f1"]
              and math.isfinite(head["validation"]["loss"]))
    gate = {"allowed": permit, "head_best_macro_f1": head["validation"]["macro_f1"],
            "majority_validation_macro_f1": majority_valid["macro_f1"],
            "required_margin": config["fine_tune_margin_over_majority_macro_f1"], "test_used": False}
    write_json(output / "stage2_validation_gate.json", gate)
    if permit:
        phase("layer4", config["fine_max_epochs"], config["fine_min_epochs"], head["validation"]["macro_f1"])
    train_seconds = time.perf_counter() - start
    assert_frozen_inputs(root, pre)
    write_json(output / "model_selection.json", {"status": "sealed_before_test", "sealed_at": utc_now(),
                                                "selection_metric": "validation_macro_f1", "tie_policy": "keep_first",
                                                "checkpoint_sha256": sha256(output / "best.pt"),
                                                "config_fingerprint": fingerprint(config), **best_info})
    plot_history(history, output, best_info)
    test_result = evaluate_test_once(root, output, config, selected, device)
    assert_frozen_inputs(root, pre)
    summary = {"run": str(output), "device": selected, "epochs": len(history), "stages": phase_info,
               "training_seconds": train_seconds, "selection": best_info, "stage2_gate": gate,
               "test": test_result, "test_evaluation_count": 1, "dataset_unchanged": True,
               "protected_files_unchanged": True, "environment_packages_unchanged": True,
               "reference_labels_only": True, "measurement_verified": False,
               "limitations": ["207 images / 202 source groups, not verified independent people.",
                               "Original labels lack measurement evidence; inherited augmentation/stretch/clothing/background bias remains.",
                               "Only 31 test images; estimates are uncertain and are not anatomical classification accuracy.",
                               "Hyperparameters/checkpoint selection used validation only; no tuning after this test pass."]}
    write_json(output / "summary.json", summary)
    lines = ["# ResNet18 — baseline nhãn tham khảo", "", f"Thiết bị: {selected['device']}; batch {selected['batch_size']}; luồng {selected['threads']}.",
             f"Epoch: {len(history)}; checkpoint: {best_info['stage']} / epoch {best_info['epoch']}.",
             f"Validation Macro-F1 tốt nhất: {best_info['validation']['macro_f1']:.4f}.",
             f"Test một lần, n={test_result['samples']}: Accuracy {test_result['accuracy']:.4f}, Macro-F1 {test_result['macro_f1']:.4f}.",
             "", "| Lớp tham khảo | Precision | Recall | F1 | Số ảnh test |", "|---|---:|---:|---:|---:|"]
    lines += [f"| {name} | {s['precision']:.4f} | {s['recall']:.4f} | {s['f1']:.4f} | {s['support']} |" for name, s in test_result["per_class"].items()]
    lines += ["", "Các chỉ số chỉ so với nhãn dataset chưa được xác minh bằng số đo; không xác nhận dáng người thật.",
              "Dataset, FashionNet, YOLO và các package môi trường giữ nguyên. Test chỉ được suy luận một lần sau khi khóa model."]
    (output / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    write_json(output / "run_status.json", {"status": "completed", "completed_at": utc_now(), "test_evaluated": True, "evaluation_count": 1}, overwrite=True)
    return summary
