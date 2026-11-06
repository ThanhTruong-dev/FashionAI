import csv
import json
from pathlib import Path
import sys
import time
import numpy as np
from PIL import Image
import torch

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from experiments.yolo_geometry_v1.yolo_body_geometry import CLASSES, GeometricThresholds, YOLOBodyGeometryAnalyzer
from experiments.rgb_shape_flexible_v1.pipeline import RGBShapePredictor
from training.body_shape_baseline.pipeline import metrics

# Initialize analyzers
analyzer = BodyOutlineAnalyzer()
rgb_predictor = RGBShapePredictor()
geometry_analyzer = YOLOBodyGeometryAnalyzer()

DEMO_DIR = ROOT / "uploads/yolo_measurements_demo"
DEMO_DIR.mkdir(parents=True, exist_ok=True)

# 1. Load test samples from body_shape_audit_344.csv (106 clean candidate images)
audit_csv = ROOT / "datasets/body_shape_classification/body_shape_audit_344.csv"
with open(audit_csv, encoding="utf-8-sig") as f:
    all_rows = list(csv.DictReader(f))

clean_test_rows = [
    r for r in all_rows if r["phan_loai"] == "RGB thật (Ứng viên sạch)"
]
print(f"Tổng số ảnh kiểm thử sạch (Clean Test Set): {len(clean_test_rows)}")


def predict_method_c(resnet_probs, geom_result):
    """Hybrid decision fusion: ResNet18 Softmax + YOLO Geometric Ratios."""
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

    # Rule 1: Clear Apple midsection bulge overrides Inverted Triangle
    if wh >= 1.04 and ws >= 1.02:
        return "apple", 0.85, "geometric_apple_override"

    # Rule 2: Strong pear ratio overrides inverted triangle
    if sh <= 0.88 and wh <= 0.85:
        return "pear", 0.85, "geometric_pear_override"

    # Rule 3: Strong inverted triangle overrides pear
    if sh >= 1.15 and ws <= 0.82:
        return "inverted_triangle", 0.85, "geometric_inverted_override"

    # Rule 4: Ambiguous ResNet top2 (Hourglass vs Rectangle) disambiguated by waist ratio
    if {res_top1, res_top2} == {"hourglass", "rectangle"} and res_gap < 0.15:
        if wh <= 0.79:
            return "hourglass", 0.80, "waist_ratio_hourglass"
        else:
            return "rectangle", 0.80, "waist_ratio_rectangle"

    # Rule 5: If YOLO geometry has a clear valid prediction and ResNet is low confidence (<0.50)
    if res_conf < 0.45 and geom_shape != "unknown":
        return geom_shape, 0.75, "geom_low_conf_fallback"

    # Rule 6: Default to ResNet18 top-1
    return res_top1, res_conf, "resnet_top1"


# Run evaluation
yolo_truth = []
pred_a = []  # ResNet18
pred_b = []  # YOLO Geometry
pred_c = []  # Hybrid

unknown_count_a = 0
unknown_count_b = 0
unknown_count_c = 0

class_to_idx = {c: i for i, c in enumerate(CLASSES)}
rendered_classes = set()

print("\n--- Bắt đầu chạy kiểm thử 3 phương pháp trên 106 ảnh test ---")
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

    # Method B: YOLO Geometry
    geom_res = geometry_analyzer.analyze(image, pose, seg)
    b_shape = geom_res["predicted_shape"]
    if b_shape in class_to_idx:
        pred_b.append(class_to_idx[b_shape])
    else:
        pred_b.append(-1)
        unknown_count_b += 1

    # Method A: ResNet18
    tensor = rgb_predictor.transform(image)
    with torch.no_grad():
        logits = rgb_predictor.model(tensor.unsqueeze(0))[0]
        probs = torch.softmax(logits, dim=0).cpu().numpy()
    a_shape = CLASSES[int(np.argmax(probs))]
    pred_a.append(class_to_idx[a_shape])

    # Method C: Hybrid
    c_shape, c_conf, c_reason = predict_method_c(probs, geom_res)
    if c_shape in class_to_idx:
        pred_c.append(class_to_idx[c_shape])
    else:
        pred_c.append(-1)
        unknown_count_c += 1

    # Render diagnostic image for each shape demo
    if true_label not in rendered_classes and geom_res["measurements"]:
        demo_out = DEMO_DIR / f"demo_yolo_measurement_{true_label}_{img_path.stem[:15]}.jpg"
        geometry_analyzer.render_measurements(image, geom_res, output_path=demo_out)
        rendered_classes.add(true_label)
        print(f"-> Đã xuất ảnh minh họa đo chiều ngang: {demo_out.name}")

elapsed = time.time() - t0
print(f"Hoàn thành suy luận 106 ảnh trong {elapsed:.2f}s ({elapsed/len(clean_test_rows):.3f}s/ảnh)")

# Evaluate Metrics
# Filter out unknown (-1) for calculating accuracy on accepted samples, or count -1 as incorrect
def compute_scores(truth, preds, total_samples):
    # Standard classification accuracy where unknown is counted as incorrect
    correct = sum(1 for t, p in zip(truth, preds) if t == p)
    acc_overall = correct / total_samples

    # On accepted subset
    valid_pairs = [(t, p) for t, p in zip(truth, preds) if p >= 0]
    if valid_pairs:
        t_sub, p_sub = zip(*valid_pairs)
        sub_metrics = metrics(list(t_sub), list(p_sub))
    else:
        sub_metrics = {"accuracy": 0, "macro_f1": 0, "per_class": {}, "confusion_matrix": []}

    return {
        "total_samples": total_samples,
        "accepted_samples": len(valid_pairs),
        "unknown_samples": total_samples - len(valid_pairs),
        "unknown_rate": (total_samples - len(valid_pairs)) / total_samples,
        "overall_accuracy_with_rejection": acc_overall,
        "accepted_accuracy": sub_metrics.get("accuracy", 0),
        "macro_f1": sub_metrics.get("macro_f1", 0),
        "per_class": sub_metrics.get("per_class", {}),
        "confusion_matrix": sub_metrics.get("confusion_matrix", []),
    }

N = len(yolo_truth)
metrics_a = compute_scores(yolo_truth, pred_a, N)
metrics_b = compute_scores(yolo_truth, pred_b, N)
metrics_c = compute_scores(yolo_truth, pred_c, N)


def print_comparison_table():
    print("\n" + "=" * 80)
    print("      BẢNG SO SÁNH 3 PHƯƠNG PHÁP TRÊN CÙNG TẬP TEST 106 ẢNH SẠCH")
    print("=" * 80)
    print(
        f"{'Chỉ số đánh giá':<35} | {'Phương pháp A (ResNet18)':<22} | {'Phương pháp B (YOLO Width)':<24} | {'Phương pháp C (Hybrid)':<22}"
    )
    print("-" * 115)
    print(
        f"{'Số mẫu kiểm thử (Total)':<35} | {metrics_a['total_samples']:<22} | {metrics_b['total_samples']:<24} | {metrics_c['total_samples']:<22}"
    )
    print(
        f"{'Số mẫu Unknown (Bị từ chối)':<35} | {metrics_a['unknown_samples']:<22} | {metrics_b['unknown_samples']:<24} | {metrics_c['unknown_samples']:<22}"
    )
    print(
        f"{'Tỷ lệ Unknown (Rejection Rate)':<35} | {metrics_a['unknown_rate']*100:>20.2f}% | {metrics_b['unknown_rate']*100:>22.2f}% | {metrics_c['unknown_rate']*100:>20.2f}%"
    )
    print(
        f"{'Accuracy (Trên ảnh được gán)':<35} | {metrics_a['accepted_accuracy']*100:>20.2f}% | {metrics_b['accepted_accuracy']*100:>22.2f}% | {metrics_c['accepted_accuracy']*100:>20.2f}%"
    )
    print(
        f"{'Accuracy Toàn Bộ (Đã tính Unknown)':<35} | {metrics_a['overall_accuracy_with_rejection']*100:>20.2f}% | {metrics_b['overall_accuracy_with_rejection']*100:>22.2f}% | {metrics_c['overall_accuracy_with_rejection']*100:>20.2f}%"
    )
    print(
        f"{'Macro-F1 Score':<35} | {metrics_a['macro_f1']:>20.4f}  | {metrics_b['macro_f1']:>22.4f}  | {metrics_c['macro_f1']:>20.4f} "
    )
    print("=" * 115)

    print("\nCHI TIẾT F1-SCORE TỪNG DÁNG NGƯỜI:")
    print(f"{'Dáng người':<18} | {'Method A (ResNet18)':<20} | {'Method B (YOLO Width)':<22} | {'Method C (Hybrid)':<20}")
    print("-" * 88)
    for c in CLASSES:
        f1_a = metrics_a["per_class"].get(c, {}).get("f1", 0)
        f1_b = metrics_b["per_class"].get(c, {}).get("f1", 0)
        f1_c = metrics_c["per_class"].get(c, {}).get("f1", 0)
        print(f"{c:<18} | {f1_a:>18.4f}  | {f1_b:>20.4f}  | {f1_c:>18.4f} ")
    print("=" * 88)

    print("\nMA TRẬN NHẦM LẪN METHOD C (HYBRID):")
    hdr = " " * 8 + "  ".join(f"{c[:6]:>6}" for c in CLASSES)
    print(hdr)
    for i, c in enumerate(CLASSES):
        row_str = "  ".join(f"{metrics_c['confusion_matrix'][i][j]:>6}" for j in range(5))
        print(f"{c[:6]:<8}{row_str}")


print_comparison_table()

# Save JSON Report
out_report = ROOT / "experiments/yolo_geometry_comparison_report.json"
with open(out_report, "w", encoding="utf-8") as f:
    json.dump({
        "dataset_notes": "Nhãn kiểm thử là nhãn tham khảo Roboflow, chưa được thẩm định bằng số đo nhân trắc.",
        "test_samples": N,
        "method_a_resnet18": metrics_a,
        "method_b_yolo_width_geometry": metrics_b,
        "method_c_hybrid_fusion": metrics_c,
    }, f, ensure_ascii=False, indent=2)

print(f"\nĐã lưu toàn bộ báo cáo đối sánh tại: {out_report}")
