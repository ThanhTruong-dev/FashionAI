import csv
from pathlib import Path
import sys
from PIL import Image
import torch

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from experiments.ai_stylist_v2.classification import reference_prediction
from experiments.body_observability_v1.checker import analyze_observability
from experiments.rgb_shape_flexible_v1.pipeline import (
    CLASSES,
    RGBShapePredictor,
    assess_rgb,
    decide_shape,
)

analyzer = BodyOutlineAnalyzer()
rgb_predictor = RGBShapePredictor()

manifest_path = ROOT / "datasets/unidata_pilot_v1/unidata_sample_6_manifest.csv"
with open(manifest_path, encoding="utf-8-sig") as f:
    records = list(csv.DictReader(f))

print("=== KẾT QUẢ CHẠY PIPELINE THỰC TẾ TRÊN 6 ẢNH UNIDATA ===\n")
for r in records:
    p = Path(r["image_path"])
    with Image.open(p) as img:
        img_rgb = img.convert("RGB")

    pose = analyzer.pose_detector.analyze(img_rgb)
    seg = analyzer.segmenter.segment(img_rgb)
    quality = assess_rgb(img_rgb, pose, seg)

    if quality["eligible"]:
        tensor = rgb_predictor.transform(img_rgb)
        with torch.no_grad():
            logits = rgb_predictor.model(tensor.unsqueeze(0))[0]
            probs = torch.softmax(logits, dim=0).cpu().numpy()
        scores = {c: float(probs[i]) for i, c in enumerate(CLASSES)}
        pred = {"scores": scores, "logits": logits.cpu().tolist()}
    else:
        pred = None

    final = decide_shape(quality, pred)
    obs = analyze_observability(img_rgb, pose, seg)
    prev = {
        "image_processing": {
            "status": final["status"],
            "quality": quality,
            "rgb_invoked": quality["eligible"],
            "reasons": final["reasons"],
        },
        "observability": obs,
        "body_shape": {"debug_prediction": pred},
        "ratio_analysis": {},
    }
    res = reference_prediction(prev)

    conf_str = f"{res['confidence']:.4f}" if res["confidence"] else "None"
    print(
        f"{r['id']} ({r['gender']} | C={r['chest_cm']} W={r['waist_cm']} H={r['hips_cm']})"
    )
    print(
        f"   Ground Truth (tính từ số đo): {r['ground_truth_shape']} (Lý do: {r['unknown_reasons']})"
    )
    print(
        f"   Quality Eligible: {quality['eligible']} (Rejections: {quality['rejection_reasons']})"
    )
    print(f"   Model Predicted Shape: {res['predicted_shape']} (Conf: {conf_str})")
    print(f"   Reliability Level: {res['reliability_level']}")
    print("-" * 60)

