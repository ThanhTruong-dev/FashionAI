import csv
import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image
import torch

ROOT = Path("ai-service").resolve()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from experiments.rgb_shape_flexible_v1.pipeline import RGBShapePredictor
from experiments.yolo_geometry_v2.yolo_body_geometry_v2 import (
    CLASSES,
    GeometricThresholdsV2,
    YOLOBodyGeometryAnalyzerV2,
)

analyzer = BodyOutlineAnalyzer()
rgb_predictor = RGBShapePredictor()
geom_v2 = YOLOBodyGeometryAnalyzerV2()

valid_dir = ROOT / "datasets/body_shape_classification/cleaned_v1/valid"
class_to_idx = {c: i for i, c in enumerate(CLASSES)}

valid_samples = []
for c in CLASSES:
    cdir = valid_dir / c
    if cdir.exists():
        for f in sorted(list(cdir.glob("*.jpg")) + list(cdir.glob("*.png"))):
            valid_samples.append((str(f), c))

print(f"Total validation samples: {len(valid_samples)}")


def hybrid_predict_v2(resnet_probs, geom_result):
    scores = {CLASSES[i]: float(resnet_probs[i]) for i in range(len(CLASSES))}
    ordered = sorted(scores, key=scores.get, reverse=True)
    res_top1 = ordered[0]
    res_top2 = ordered[1]
    res_gap = scores[res_top1] - scores[res_top2]
    res_conf = scores[res_top1]

    geom_shape = geom_result.get("predicted_shape", "unknown")
    ratios = geom_result.get("ratios") or {}
    sh = ratios.get("shoulder_to_hip_ratio", 1.0)
    wh = ratios.get("waist_to_hip_ratio", 1.0)
    ws = ratios.get("waist_to_shoulder_ratio", 1.0)
    joint_sh = ratios.get("joint_shoulder_to_hip_ratio", 1.0)

    # 1. Clear Apple bulge
    if wh >= 1.02 and ws >= 1.00:
        return "apple", 0.85, "geom_apple_override"

    # 2. Strong Pear
    if sh <= 0.86 and wh <= 0.84:
        return "pear", 0.85, "geom_pear_override"

    # 3. Strong Inverted Triangle
    if sh >= 1.18 and ws <= 0.75:
        return "inverted_triangle", 0.85, "geom_inverted_override"

    # 4. Disambiguate Hourglass vs Rectangle
    if {res_top1, res_top2} == {"hourglass", "rectangle"} and res_gap < 0.20:
        if wh <= 0.78:
            return "hourglass", 0.80, "waist_ratio_hourglass"
        elif wh >= 0.82:
            return "rectangle", 0.80, "waist_ratio_rectangle"

    # 5. Low confidence ResNet
    if res_conf < 0.45 and geom_shape != "unknown":
        return geom_shape, 0.75, "geom_low_conf_fallback"

    return res_top1, res_conf, "resnet_top1"


def compute_metrics(y_true, y_pred, name=""):
    n = len(y_true)
    accepted_mask = [p != -1 for p in y_pred]
    n_accepted = sum(accepted_mask)
    n_unknown = n - n_accepted
    unk_rate = n_unknown / max(n, 1)

    correct_all = sum(1 for yt, yp in zip(y_true, y_pred) if yt == yp)
    acc_all = correct_all / max(n, 1)

    correct_acc = sum(1 for yt, yp, m in zip(y_true, y_pred, accepted_mask) if m and yt == yp)
    acc_accepted = correct_acc / max(n_accepted, 1) if n_accepted > 0 else 0.0

    if n_accepted > 0:
        y_t_acc = [yt for yt, m in zip(y_true, accepted_mask) if m]
        y_p_acc = [yp for yp, m in zip(y_pred, accepted_mask) if m]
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

    print(f"[{name:25s}] Acc (All): {acc_all*100:.2f}%, Acc (Accpt): {acc_accepted*100:.2f}%, Macro-F1: {macro_f1:.4f}, Unk: {n_unknown} ({unk_rate*100:.1f}%)")
    return {
        "acc_all": acc_all,
        "acc_accepted": acc_accepted,
        "macro_f1": macro_f1,
        "unknown_count": n_unknown,
        "unknown_rate": unk_rate,
        "class_stats": class_stats,
    }


y_true = []
y_pred_resnet = []
y_pred_geom_v2 = []
y_pred_hybrid_v2 = []

for idx, (fpath, label) in enumerate(valid_samples):
    y_true.append(class_to_idx[label])
    img = Image.open(fpath).convert("RGB")

    # ResNet18
    tensor = rgb_predictor.transform(img)
    with torch.no_grad():
        logits = rgb_predictor.model(tensor.unsqueeze(0))[0]
        probs = torch.softmax(logits, dim=0).cpu().numpy()
    res_c = int(np.argmax(probs))
    y_pred_resnet.append(res_c)

    # YOLO V2
    p = analyzer.pose_detector.analyze(img)
    s = analyzer.segmenter.segment(img)
    geom_res = geom_v2.analyze(img, p, s)
    g_shape = geom_res["predicted_shape"]
    y_pred_geom_v2.append(class_to_idx[g_shape] if g_shape in class_to_idx else -1)

    # Hybrid V2
    h_shape, h_conf, h_reason = hybrid_predict_v2(probs, geom_res)
    y_pred_hybrid_v2.append(class_to_idx[h_shape] if h_shape in class_to_idx else -1)

print("\n--- VALIDATION SET EVALUATION (32 IMAGES) ---")
m_res = compute_metrics(y_true, y_pred_resnet, "Method A: ResNet18")
m_geo = compute_metrics(y_true, y_pred_geom_v2, "Method B: Geometry V2")
m_hyb = compute_metrics(y_true, y_pred_hybrid_v2, "Method C: Hybrid V2")
