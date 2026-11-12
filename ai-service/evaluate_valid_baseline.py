import csv
import json
from pathlib import Path
import numpy as np
from PIL import Image
import torch

from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from experiments.rgb_shape_flexible_v1.pipeline import RGBShapePredictor
from training.body_shape_baseline.pipeline import metrics

analyzer = BodyOutlineAnalyzer()
rgb_predictor = RGBShapePredictor()

valid_dir = Path("ai-service/datasets/body_shape_classification/cleaned_v1/valid")
CLASSES = ["apple", "pear", "hourglass", "rectangle", "inverted_triangle"]
class_to_idx = {c: i for i, c in enumerate(CLASSES)}

# Collect all valid samples
valid_samples = []
for c in CLASSES:
    cdir = valid_dir / c
    if cdir.exists():
        for f in sorted(list(cdir.glob("*.jpg")) + list(cdir.glob("*.png"))):
            valid_samples.append((str(f), c))

print(f"Total validation samples: {len(valid_samples)}")

def compute_metrics_safe(y_true, y_pred, name=""):
    """Compute accuracy, macro F1, and per-class stats."""
    n = len(y_true)
    accepted_mask = [p != -1 for p in y_pred]
    n_accepted = sum(accepted_mask)
    n_unknown = n - n_accepted
    unk_rate = n_unknown / max(n, 1)

    # Full set accuracy (unknown counted as wrong)
    correct_all = sum(1 for yt, yp in zip(y_true, y_pred) if yt == yp)
    acc_all = correct_all / max(n, 1)

    # Accepted accuracy
    correct_acc = sum(1 for yt, yp, m in zip(y_true, y_pred, accepted_mask) if m and yt == yp)
    acc_accepted = correct_acc / max(n_accepted, 1) if n_accepted > 0 else 0.0

    # Macro F1 on accepted
    if n_accepted > 0:
        y_t_acc = [yt for yt, m in zip(y_true, accepted_mask) if m]
        y_p_acc = [yp for yp, m in zip(y_pred, accepted_mask) if m]
        
        # Per class precision and recall
        f1s = []
        class_stats = {}
        for c_idx, c_name in enumerate(CLASSES):
            tp = sum(1 for t, p in zip(y_t_acc, y_p_acc) if t == c_idx and p == c_idx)
            fp = sum(1 for t, p in zip(y_t_acc, y_p_acc) if t != c_idx and p == c_idx)
            fn = sum(1 for t, p in zip(y_t_acc, y_p_acc) if t == c_idx and p != c_idx)
            
            p = tp / max(tp + fp, 1) if (tp + fp) > 0 else 0.0
            r = tp / max(tp + fn, 1) if (tp + fn) > 0 else 0.0
            f1 = 2 * p * r / max(p + r, 1e-8) if (p + r) > 0 else 0.0
            f1s.append(f1)
            class_stats[c_name] = {"tp": tp, "fp": fp, "fn": fn, "precision": p, "recall": r, "f1": f1}
        macro_f1 = float(np.mean(f1s))
    else:
        macro_f1 = 0.0
        class_stats = {c: {} for c in CLASSES}

    print(f"[{name}] Total: {n}, Unknown: {n_unknown} ({unk_rate*100:.1f}%), Acc (All): {acc_all*100:.2f}%, Acc (Accepted): {acc_accepted*100:.2f}%, Macro-F1: {macro_f1:.4f}")
    return {
        "acc_all": acc_all,
        "acc_accepted": acc_accepted,
        "macro_f1": macro_f1,
        "unknown_count": n_unknown,
        "unknown_rate": unk_rate,
        "class_stats": class_stats
    }

# 1. Baseline ResNet18 on Validation
y_true = []
y_pred_resnet = []

for fpath, label in valid_samples:
    y_true.append(class_to_idx[label])
    img = Image.open(fpath).convert("RGB")
    tensor = rgb_predictor.transform(img)
    with torch.no_grad():
        logits = rgb_predictor.model(tensor.unsqueeze(0))[0]
        probs = torch.softmax(logits, dim=0).cpu().numpy()
    pred_c = int(np.argmax(probs))
    y_pred_resnet.append(pred_c)

print("\n--- RESNET18 BASELINE ON VALIDATION SET (32 images) ---")
res_metrics = compute_metrics_safe(y_true, y_pred_resnet, "ResNet18 Valid")

