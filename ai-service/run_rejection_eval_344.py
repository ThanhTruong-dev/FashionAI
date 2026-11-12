import csv
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import cv2
import numpy as np
from PIL import Image
import torch

from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from experiments.ai_stylist_v2.classification import reference_prediction
from experiments.body_observability_v1.checker import analyze_observability
from experiments.rgb_shape_flexible_v1.pipeline import (
    CLASSES,
    BodyMRatioPredictor,
    RGBShapePredictor,
    assess_rgb,
    decide_shape,
)
from training.body_shape_baseline.pipeline import metrics

audit_csv = ROOT / "datasets/body_shape_classification/body_shape_audit_344.csv"
with open(audit_csv, encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

print(f"Loaded {len(rows)} rows from audit CSV.")

# Initialize models
analyzer = BodyOutlineAnalyzer()
rgb_predictor = RGBShapePredictor()
ratio_predictor = BodyMRatioPredictor()

results = []
start_all = time.time()

for idx, r in enumerate(rows):
    img_id = r["id"]
    p = Path(r["duong_dan_tuyet_doi"])
    cat = r["phan_loai"]
    ref_label = r["nhan_tham_khao"]
    tap = r["tap_anh"]

    if not p.exists():
        print(f"Missing file: {p}")
        continue

    try:
        with Image.open(p) as raw_img:
            image = raw_img.convert("RGB")

        pose = analyzer.pose_detector.analyze(image)
        seg = analyzer.segmenter.segment(image)
        quality = assess_rgb(image, pose, seg)

        # Run RGB classifier if eligible
        if quality["eligible"]:
            # Letterbox and predict
            tensor = rgb_predictor.transform(image)
            with torch.no_grad():
                logits = rgb_predictor.model(tensor.unsqueeze(0))[0]
                probs = torch.softmax(logits, dim=0).cpu().numpy()
            scores = {c: float(probs[i]) for i, c in enumerate(CLASSES)}
            prediction = {"scores": scores, "logits": logits.cpu().tolist()}
        else:
            prediction = None

        final = decide_shape(quality, prediction)
        obs = analyze_observability(image, pose, seg)

        # Build mock context for reference_prediction
        previous = {
            "image_processing": {
                "status": final["status"],
                "quality": quality,
                "rgb_invoked": quality["eligible"],
                "reasons": final["reasons"],
            },
            "observability": obs,
            "body_shape": {"debug_prediction": prediction},
            "ratio_analysis": {},
        }
        ref_pred = reference_prediction(previous)

        pred_shape = ref_pred["predicted_shape"]
        rel = ref_pred["reliability_level"]
        unk_reasons = ref_pred["unknown_reasons"]
        warnings = ref_pred["warnings"]

        results.append({
            "id": img_id,
            "tap_anh": tap,
            "phan_loai": cat,
            "is_clean": cat == "RGB thật (Ứng viên sạch)",
            "ref_label": ref_label,
            "predicted_shape": pred_shape,
            "is_unknown": pred_shape == "unknown",
            "reliability": rel,
            "confidence": ref_pred["confidence"],
            "unknown_reasons": unk_reasons,
            "warning_count": len(warnings),
        })

    except Exception as exc:
        print(f"Error on {img_id}: {exc}")

elapsed = time.time() - start_all
print(f"Processed {len(results)} images in {elapsed:.2f}s ({elapsed/len(results):.3f}s/image)")

# Analysis:
clean_samples = [x for x in results if x["is_clean"]]
invalid_samples = [x for x in results if not x["is_clean"]]

print("\n" + "=" * 70)
print("1. TỶ LỆ TỪ CHỐI UNKNOWN (REJECTION RATE ANALYSIS)")
print("=" * 70)

# Valid (Clean) photos:
clean_unknown = [x for x in clean_samples if x["is_unknown"]]
clean_accepted = [x for x in clean_samples if not x["is_unknown"]]
clean_rej_rate = len(clean_unknown) / len(clean_samples) * 100

print(f"A. ẢNH HỢP LỆ (106 Ứng viên sạch):")
print(f"   - Tổng số ảnh:                  {len(clean_samples)}")
print(f"   - Được gán dáng (Accepted):    {len(clean_accepted)} ({len(clean_accepted)/len(clean_samples)*100:.2f}%)")
print(f"   - Bị từ chối unknown (Abstain): {len(clean_unknown)} ({clean_rej_rate:.2f}%)")
if clean_unknown:
    from collections import Counter
    unk_c = Counter()
    for x in clean_unknown:
        for r in x["unknown_reasons"]:
            unk_c[r] += 1
    print(f"   - Lý do từ chối trên ảnh sạch: {dict(unk_c)}")

# Invalid (Bad) photos:
invalid_unknown = [x for x in invalid_samples if x["is_unknown"]]
invalid_accepted = [x for x in invalid_samples if not x["is_unknown"]]
invalid_rej_rate = len(invalid_unknown) / len(invalid_samples) * 100
false_accept_rate = len(invalid_accepted) / len(invalid_samples) * 100

print(f"\nB. ẢNH KHÔNG HỢP LỆ (238 Ảnh rác / nhiều người / thiếu khớp / cắt cụt):")
print(f"   - Tổng số ảnh:                   {len(invalid_samples)}")
print(f"   - Bị từ chối đúng (True Reject): {len(invalid_unknown)} ({invalid_rej_rate:.2f}%) [Mục tiêu: càng cao càng tốt]")
print(f"   - Bị lọt lưới (False Accept):    {len(invalid_accepted)} ({false_accept_rate:.2f}%) [Ảnh lỗi nhưng model cố đoán]")
if invalid_unknown:
    from collections import Counter
    inv_c = Counter()
    for x in invalid_unknown:
        for r in x["unknown_reasons"]:
            inv_c[r] += 1
    print(f"   - Các lý do từ chối kích hoạt:")
    for k, v in inv_c.most_common():
        print(f"     * {k}: {v} ảnh")

# Evaluate metrics on clean accepted
class_to_idx = {c: i for i, c in enumerate(CLASSES)}
truth_clean = [class_to_idx[x["ref_label"]] for x in clean_accepted if x["ref_label"] in class_to_idx]
pred_clean = [class_to_idx[x["predicted_shape"]] for x in clean_accepted if x["ref_label"] in class_to_idx]

clean_metrics = metrics(truth_clean, pred_clean)
print("\n" + "=" * 70)
print(f"2. ĐỘ CHÍNH XÁC TRÊN CÁC ẢNH SẠCH ĐƯỢC CHẤP NHẬN (N={len(truth_clean)})")
print("=" * 70)
print(f"Overall Accuracy: {clean_metrics['accuracy']*100:.2f}%")
print(f"Macro-F1 Score:   {clean_metrics['macro_f1']:.4f}")
print("-" * 70)
for c in CLASSES:
    sc = clean_metrics["per_class"][c]
    print(f"{c:<18}: Prec={sc['precision']*100:5.1f}% | Rec={sc['recall']*100:5.1f}% | F1={sc['f1']:6.4f} | N={sc['support']}")

print("\nConfusion Matrix:")
header = " " * 8 + "  ".join(f"{c[:6]:>6}" for c in CLASSES)
print(header)
for i, c in enumerate(CLASSES):
    row_str = "  ".join(f"{clean_metrics['confusion_matrix'][i][j]:>6}" for j in range(5))
    print(f"{c[:6]:<8}{row_str}")

# Save full results
out_eval = ROOT / "experiments/audit_344_pipeline_rejection_eval.json"
with open(out_eval, "w", encoding="utf-8") as f:
    json.dump({
        "clean_rejection": {
            "total": len(clean_samples),
            "accepted": len(clean_accepted),
            "rejected_unknown": len(clean_unknown),
            "rejection_rate": clean_rej_rate,
        },
        "invalid_rejection": {
            "total": len(invalid_samples),
            "true_rejected_unknown": len(invalid_unknown),
            "false_accepted": len(invalid_accepted),
            "rejection_rate": invalid_rej_rate,
            "false_accept_rate": false_accept_rate,
        },
        "clean_accepted_metrics": clean_metrics,
    }, f, ensure_ascii=False, indent=2)

print(f"\nĐã lưu kết quả chi tiết tại: {out_eval}")

