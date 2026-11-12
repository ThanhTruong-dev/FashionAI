import csv
import json
from pathlib import Path
import sys
import time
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

DEMO_DIR = ROOT / "uploads/yolo_measurements_v2_demo"
DEMO_DIR.mkdir(parents=True, exist_ok=True)

audit_csv = ROOT / "datasets/body_shape_classification/body_shape_audit_344.csv"
with open(audit_csv, encoding="utf-8-sig") as f:
    all_rows = list(csv.DictReader(f))

clean_test_rows = [
    r for r in all_rows if r["phan_loai"] == "RGB thật (Ứng viên sạch)"
]
print(f"Tổng số ảnh kiểm thử sạch (Clean Test Set): {len(clean_test_rows)}")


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

    print(f"[{name:28s}] Acc (All): {acc_all*100:.2f}%, Acc (Accpt): {acc_accepted*100:.2f}%, Macro-F1: {macro_f1:.4f}, Unk: {n_unknown} ({unk_rate*100:.1f}%)")
    return {
        "acc_all": acc_all,
        "acc_accepted": acc_accepted,
        "macro_f1": macro_f1,
        "unknown_count": n_unknown,
        "unknown_rate": unk_rate,
        "class_stats": class_stats,
    }


yolo_truth = []
pred_a = []  # ResNet18
pred_b = []  # YOLO Geometry V2 (Arm Carved + Dynamic Waist)
pred_c = []  # Hybrid V2

class_to_idx = {c: i for i, c in enumerate(CLASSES)}
rendered_classes = set()

print("\n--- Bắt đầu chạy kiểm thử 3 phương pháp trên 106 ảnh test sạch ---")
t0 = time.time()

for idx, r in enumerate(clean_test_rows):
    img_path = Path(r["duong_dan_tuyet_doi"])
    true_label = r["nhan_tham_khao"]

    if not img_path.exists() or true_label not in class_to_idx:
        continue

    true_idx = class_to_idx[true_label]
    yolo_truth.append(true_idx)

    with Image.open(img_path) as img:
        image = img.convert("RGB")

    # Run YOLO Pose & Seg
    pose = analyzer.pose_detector.analyze(image)
    seg = analyzer.segmenter.segment(image)

    # Method B: YOLO Geometry V2
    geom_res = geom_v2.analyze(image, pose, seg)
    b_shape = geom_res["predicted_shape"]
    pred_b.append(class_to_idx[b_shape] if b_shape in class_to_idx else -1)

    # Method A: ResNet18
    tensor = rgb_predictor.transform(image)
    with torch.no_grad():
        logits = rgb_predictor.model(tensor.unsqueeze(0))[0]
        probs = torch.softmax(logits, dim=0).cpu().numpy()
    a_shape = CLASSES[int(np.argmax(probs))]
    pred_a.append(class_to_idx[a_shape])

    # Method C: Hybrid V2
    c_shape, c_conf, c_reason = hybrid_predict_v2(probs, geom_res)
    pred_c.append(class_to_idx[c_shape] if c_shape in class_to_idx else -1)

    # Render diagnostic image for each shape demo
    if true_label not in rendered_classes and geom_res["measurements"]:
        demo_out = DEMO_DIR / f"demo_v2_{true_label}_{img_path.stem[:15]}.jpg"
        geom_v2.render_measurements(image, geom_res, output_path=str(demo_out))
        rendered_classes.add(true_label)

    if (idx + 1) % 25 == 0 or (idx + 1) == len(clean_test_rows):
        print(f"Processed {idx + 1}/{len(clean_test_rows)} test images... (elapsed: {time.time() - t0:.1f}s)")

print("\n================ FINAL COMPARISON ON 106 CLEAN TEST SAMPLES ================")
metrics_a = compute_metrics(yolo_truth, pred_a, "Method A: ResNet18 Baseline")
metrics_b = compute_metrics(yolo_truth, pred_b, "Method B: YOLO Geometry V2")
metrics_c = compute_metrics(yolo_truth, pred_c, "Method C: Hybrid V2")

# Detailed per-class printout
print("\n--- PER-CLASS RECALL & F1 SUMMARY ---")
for c_idx, c_name in enumerate(CLASSES):
    f1_a = metrics_a["class_stats"][c_name]["f1"]
    rec_a = metrics_a["class_stats"][c_name]["recall"]
    f1_b = metrics_b["class_stats"][c_name].get("f1", 0.0)
    rec_b = metrics_b["class_stats"][c_name].get("recall", 0.0)
    f1_c = metrics_c["class_stats"][c_name]["f1"]
    rec_c = metrics_c["class_stats"][c_name]["recall"]
    print(f"{c_name:18s} | ResNet18: F1={f1_a:.3f}, Rec={rec_a:.3f} | Geometry V2: F1={f1_b:.3f}, Rec={rec_b:.3f} | Hybrid V2: F1={f1_c:.3f}, Rec={rec_c:.3f}")

# Save full comparison report
report_data = {
    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
    "num_test_samples": len(yolo_truth),
    "classes": CLASSES,
    "method_a_resnet18": metrics_a,
    "method_b_yolo_geometry_v2": metrics_b,
    "method_c_hybrid_v2": metrics_c,
}

report_out = ROOT / "experiments/yolo_geometry_v2_comparison_report.json"
with open(report_out, "w", encoding="utf-8") as f:
    json.dump(report_data, f, indent=2, ensure_ascii=False)

print(f"\nReport written to: {report_out}")

