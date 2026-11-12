"""Fine-tunes ResNet18 V2 on the clean, augmented enriched_v2 dataset.

Key Principles:
1. Training data: enriched_v2/train (1,000 images, exactly 200 per class, vetted & augmented).
2. Validation data: enriched_v2/valid (32 independent images from cleaned_v1/valid).
3. Zero test leakage: test set is never seen during training or checkpoint selection.
4. Checkpoint output: models/body_shape_baseline/resnet18_v2/best.pt (independent, does NOT overwrite v1).
5. Validation selection: best checkpoint selected strictly by highest Validation Macro-F1.
"""
import copy
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Dataset
import torchvision.transforms as transforms
from torchvision.models import resnet18

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DATASET_DIR = ROOT / "datasets/body_shape_classification/enriched_v2"
TRAIN_DIR = DATASET_DIR / "train"
VALID_DIR = DATASET_DIR / "valid"
WEIGHTS_PATH = ROOT / "weights/resnet18-f37072fd.pth"
OUTPUT_DIR = ROOT / "models/body_shape_baseline/resnet18_v2"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

CLASSES = ["apple", "pear", "hourglass", "rectangle", "inverted_triangle"]
CLASS_TO_IDX = {c: i for i, c in enumerate(CLASSES)}


class Letterbox:
    """Resizes and pads image to target square maintaining aspect ratio."""
    def __init__(self, size=224, fill=(124, 116, 104)):
        self.size = size
        self.fill = tuple(fill)

    def __call__(self, img):
        w, h = img.size
        scale = self.size / max(w, h)
        new_w, new_h = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
        resized = img.resize((new_w, new_h), Image.Resampling.BILINEAR)
        canvas = Image.new("RGB", (self.size, self.size), self.fill)
        canvas.paste(resized, ((self.size - new_w) // 2, (self.size - new_h) // 2))
        return canvas


class ShapeFolderDataset(Dataset):
    def __init__(self, folder: Path, transform=None):
        self.samples = []
        for c in CLASSES:
            c_dir = folder / c
            if c_dir.exists():
                for f in sorted(c_dir.glob("*.*")):
                    if f.suffix.lower() in [".jpg", ".jpeg", ".png", ".webp"]:
                        self.samples.append((str(f), CLASS_TO_IDX[c]))
        self.transform = transform

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        path, label = self.samples[idx]
        with Image.open(path) as img:
            img = img.convert("RGB")
            if self.transform:
                img = self.transform(img)
        return img, label, path


def compute_metrics(y_true, y_pred):
    classes_count = len(CLASSES)
    cm = np.zeros((classes_count, classes_count), dtype=int)
    for t, p in zip(y_true, y_pred):
        cm[t, p] += 1

    total = len(y_true)
    accuracy = float(np.trace(cm) / total) if total > 0 else 0.0

    f1s = []
    per_class = {}
    for i, c in enumerate(CLASSES):
        tp = cm[i, i]
        fp = cm[:, i].sum() - tp
        fn = cm[i, :].sum() - tp
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec) / (prec + rec) if (prec + rec) > 0 else 0.0
        f1s.append(f1)
        per_class[c] = {"precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4), "support": int(cm[i, :].sum())}

    macro_f1 = float(np.mean(f1s))
    return {
        "accuracy": round(accuracy, 4),
        "macro_f1": round(macro_f1, 4),
        "per_class": per_class,
        "confusion_matrix": cm.tolist()
    }


def run_epoch(model, dataloader, criterion, optimizer=None, device="cpu"):
    is_train = optimizer is not None
    model.train() if is_train else model.eval()

    running_loss = 0.0
    all_preds = []
    all_targets = []

    with torch.set_grad_enabled(is_train):
        for images, targets, _ in dataloader:
            images = images.to(device)
            targets = targets.to(device)

            if is_train:
                optimizer.zero_grad(set_to_none=True)

            outputs = model(images)
            loss = criterion(outputs, targets)

            if is_train:
                loss.backward()
                optimizer.step()

            running_loss += loss.item() * images.size(0)
            preds = outputs.argmax(dim=1).cpu().numpy()
            all_preds.extend(preds)
            all_targets.extend(targets.cpu().numpy())

    epoch_loss = running_loss / len(dataloader.dataset)
    metrics_res = compute_metrics(all_targets, all_preds)
    metrics_res["loss"] = round(epoch_loss, 4)
    return metrics_res


def train_resnet18_v2():
    print("=" * 70)
    print("FashionAI · Huấn Luyện ResNet18 V2 (Dữ Liệu Sạch enriched_v2)")
    print("=" * 70)

    # 1. Device and Threads
    threads = min(8, os.cpu_count() or 4)
    torch.set_num_threads(threads)
    device = torch.device("cpu")
    print(f"Device: {device} | Threads: {threads}")

    # 2. Data Transforms
    normalize = transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    
    train_transform = transforms.Compose([
        Letterbox(224, (124, 116, 104)),
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.ToTensor(),
        normalize
    ])

    valid_transform = transforms.Compose([
        Letterbox(224, (124, 116, 104)),
        transforms.ToTensor(),
        normalize
    ])

    train_dataset = ShapeFolderDataset(TRAIN_DIR, transform=train_transform)
    valid_dataset = ShapeFolderDataset(VALID_DIR, transform=valid_transform)

    batch_size = 32
    train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True, num_workers=0)
    valid_loader = DataLoader(valid_dataset, batch_size=batch_size, shuffle=False, num_workers=0)

    print(f"Dataset Loaded:")
    print(f"  - Train: {len(train_dataset)} ảnh (200 ảnh / dáng)")
    print(f"  - Valid: {len(valid_dataset)} ảnh")

    # 3. Model Architecture
    model = resnet18(weights=None)
    if WEIGHTS_PATH.exists():
        print(f"Loading pretrained ImageNet weights from: {WEIGHTS_PATH.name}")
        state = torch.load(WEIGHTS_PATH, map_location="cpu", weights_only=True)
        model.load_state_dict(state, strict=False)
    else:
        print("[!] Pretrained weights file not found, initializing randomly.")

    model.fc = nn.Linear(model.fc.in_features, len(CLASSES))
    model.to(device)

    criterion = nn.CrossEntropyLoss()

    history = []
    best_val_macro_f1 = -1.0
    best_epoch = 0
    best_val_metrics = None
    best_model_weights = None

    # Configuration for Reproducibility
    config = {
        "architecture": "resnet18",
        "version": "v2_enriched_augmented",
        "classes": CLASSES,
        "image_size": 224,
        "padding_rgb": [124, 116, 104],
        "mean": [0.485, 0.456, 0.406],
        "std": [0.229, 0.224, 0.225],
        "train_samples": len(train_dataset),
        "valid_samples": len(valid_dataset),
        "batch_size": batch_size,
        "seed": 42
    }

    # -------------------------------------------------------------
    # STAGE 1: Head Only Training (Freeze Backbone)
    # -------------------------------------------------------------
    print("\n--- [Giai Đoạn 1] Freeze Backbone & Train Classification Head (8 epochs) ---")
    for param in model.parameters():
        param.requires_grad = False
    for param in model.fc.parameters():
        param.requires_grad = True

    opt_head = torch.optim.AdamW(model.fc.parameters(), lr=1e-3, weight_decay=1e-4)

    for epoch in range(1, 9):
        t0 = time.time()
        train_res = run_epoch(model, train_loader, criterion, optimizer=opt_head, device=device)
        val_res = run_epoch(model, valid_loader, criterion, optimizer=None, device=device)
        elapsed = time.time() - t0

        log_item = {
            "epoch": epoch,
            "stage": "head",
            "train": train_res,
            "valid": val_res,
            "elapsed_seconds": round(elapsed, 2)
        }
        history.append(log_item)

        print(f"Epoch {epoch:02d} [Head] | Train Loss: {train_res['loss']:.4f} Acc: {train_res['accuracy']*100:.1f}% | "
              f"Val Loss: {val_res['loss']:.4f} Acc: {val_res['accuracy']*100:.1f}% Macro-F1: {val_res['macro_f1']:.4f} ({elapsed:.1f}s)")

        if val_res["macro_f1"] > best_val_macro_f1:
            best_val_macro_f1 = val_res["macro_f1"]
            best_epoch = epoch
            best_val_metrics = val_res
            best_model_weights = copy.deepcopy(model.state_dict())
            print(f"  >>> New Best Val Macro-F1: {best_val_macro_f1:.4f} (Epoch {epoch})")

    # -------------------------------------------------------------
    # STAGE 2: Fine-tuning Layer4 + Head
    # -------------------------------------------------------------
    print("\n--- [Giai Đoạn 2] Unfreeze Layer4 + Head Fine-tuning (10 epochs) ---")
    # Restore best head weights before starting fine-tuning
    if best_model_weights is not None:
        model.load_state_dict(best_model_weights)

    for name, param in model.named_parameters():
        if "layer4" in name or "fc" in name:
            param.requires_grad = True
        else:
            param.requires_grad = False

    opt_fine = torch.optim.AdamW([
        {"params": model.layer4.parameters(), "lr": 1e-4},
        {"params": model.fc.parameters(), "lr": 3e-4}
    ], weight_decay=1e-4)

    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(opt_fine, T_max=10, eta_min=1e-5)

    patience = 4
    bad_epochs = 0

    for stage_epoch in range(1, 11):
        epoch = len(history) + 1
        t0 = time.time()
        train_res = run_epoch(model, train_loader, criterion, optimizer=opt_fine, device=device)
        val_res = run_epoch(model, valid_loader, criterion, optimizer=None, device=device)
        scheduler.step()
        elapsed = time.time() - t0

        log_item = {
            "epoch": epoch,
            "stage": "fine_layer4",
            "train": train_res,
            "valid": val_res,
            "elapsed_seconds": round(elapsed, 2)
        }
        history.append(log_item)

        print(f"Epoch {epoch:02d} [Fine] | Train Loss: {train_res['loss']:.4f} Acc: {train_res['accuracy']*100:.1f}% | "
              f"Val Loss: {val_res['loss']:.4f} Acc: {val_res['accuracy']*100:.1f}% Macro-F1: {val_res['macro_f1']:.4f} ({elapsed:.1f}s)")

        if val_res["macro_f1"] > best_val_macro_f1:
            best_val_macro_f1 = val_res["macro_f1"]
            best_epoch = epoch
            best_val_metrics = val_res
            best_model_weights = copy.deepcopy(model.state_dict())
            bad_epochs = 0
            print(f"  >>> New Best Val Macro-F1: {best_val_macro_f1:.4f} (Epoch {epoch})")
        else:
            bad_epochs += 1
            if bad_epochs >= patience and stage_epoch >= 5:
                print(f"  [Early Stopping] No Macro-F1 improvement for {patience} epochs. Stopping.")
                break

    # 4. Save Best Checkpoint
    checkpoint_path = OUTPUT_DIR / "best.pt"
    checkpoint_data = {
        "format_version": 1,
        "architecture": "resnet18",
        "model_version": "v2_enriched_augmented",
        "model_state_dict": best_model_weights,
        "classes": CLASSES,
        "class_to_idx": CLASS_TO_IDX,
        "config": config,
        "best_epoch": best_epoch,
        "validation": best_val_metrics,
        "measurement_verified": False,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    }
    torch.save(checkpoint_data, checkpoint_path)
    print(f"\n[OK] Best Checkpoint saved to: {checkpoint_path}")
    print(f"     Best Epoch: {best_epoch} | Val Accuracy: {best_val_metrics['accuracy']*100:.1f}% | Val Macro-F1: {best_val_macro_f1:.4f}")

    # 5. Save metadata files
    with open(OUTPUT_DIR / "config.json", "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)
    with open(OUTPUT_DIR / "label_mapping.json", "w", encoding="utf-8") as f:
        json.dump({"classes": CLASSES, "class_to_idx": CLASS_TO_IDX}, f, indent=2)
    with open(OUTPUT_DIR / "history.json", "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)
    with open(OUTPUT_DIR / "summary.json", "w", encoding="utf-8") as f:
        json.dump({
            "best_epoch": best_epoch,
            "best_validation": best_val_metrics,
            "total_epochs": len(history)
        }, f, indent=2)

    print(f"Training history and summary written to: {OUTPUT_DIR}")
    return checkpoint_path

if __name__ == "__main__":
    train_resnet18_v2()

