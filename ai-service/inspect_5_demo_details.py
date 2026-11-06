import json
from pathlib import Path
from PIL import Image
import numpy as np

from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from experiments.yolo_geometry_v1.yolo_body_geometry import YOLOBodyGeometryAnalyzer

analyzer = BodyOutlineAnalyzer()
geometry_analyzer = YOLOBodyGeometryAnalyzer()

test_files = [
    ("apple", "test/apple/apple_29_jpg.rf.6c2638f40c1bdac00194d802e35835b5.jpg"),
    ("hourglass", "test/hourglass/hourglass_27_jpg.rf.2f63e9069eaf2e7a6d0ca9ce73dccb0f.jpg"),
    ("inverted_triangle", "test/inverted_triangle/inverted_triangle_19_jpg.rf.280c90766e1227ac98cda1bcd519a984.jpg"),
    ("pear", "test/pear/pear_16_jpg.rf.c74c1cb8ecfa7bd9f475d70848b0b6c9.jpg"),
    ("rectangle", "test/rectangle/rectangle_101_jpg.rf.1dc2f5a4c5d9d4e25ae5f5893a7b5826.jpg"),
]

root_dataset = Path("ai-service/datasets/body_shape_classification/raw_roboflow")
if not (root_dataset / test_files[0][1]).exists():
    root_dataset = Path("ai-service/datasets/body_shape_classification")

print("=" * 80)
print("INSPECTION OF 5 DEMO IMAGES: POSE KEYPOINTS, MASK SLICES, AND ARM LOCATIONS")
print("=" * 80)

for shape_name, rel_path in test_files:
    img_path = root_dataset / rel_path
    if not img_path.exists():
        # Search anywhere
        matches = list(Path("ai-service/datasets").glob(f"**/{Path(rel_path).name}"))
        if matches:
            img_path = matches[0]
        else:
            print(f"File not found: {rel_path}")
            continue

    img = Image.open(img_path).convert("RGB")
    w, h = img.size

    pose_res = analyzer.pose_detector.analyze(img)
    seg_res = analyzer.segmenter.segment(img)
    geom_res = geometry_analyzer.analyze(img, pose_res, seg_res)

    person = pose_res["persons"][0]
    pts = {p["name"]: p for p in person["keypoints"]}
    mask = np.asarray(seg_res["instances"][0]["mask"], dtype=bool)

    ls, rs = pts["left_shoulder"], pts["right_shoulder"]
    lh, rh = pts["left_hip"], pts["right_hip"]
    le, re = pts.get("left_elbow", {}), pts.get("right_elbow", {})
    lw, rw = pts.get("left_wrist", {}), pts.get("right_wrist", {})

    sy = (ls["y"] + rs["y"]) / 2.0
    hy = (lh["y"] + rh["y"]) / 2.0
    sx = (ls["x"] + rs["x"]) / 2.0
    hx = (lh["x"] + rh["x"]) / 2.0
    torso_h = hy - sy
    shoulder_span = abs(ls["x"] - rs["x"])
    hip_span = abs(lh["x"] - rh["x"])

    print(f"\n--- {shape_name.upper()} ({img_path.name[:35]}...) ---")
    print(f"Image dimensions: {w} x {h}")
    print(f"Torso height: {torso_h:.1f}px (Shoulders Y={sy:.1f}, Hips Y={hy:.1f})")
    print(f"Joint spans: Shoulder span={shoulder_span:.1f}px, Hip span={hip_span:.1f}px (Ratio: {shoulder_span/hip_span:.2f})")
    print(f"Left Shoulder: ({ls['x']:.1f}, {ls['y']:.1f}), Right Shoulder: ({rs['x']:.1f}, {rs['y']:.1f})")
    print(f"Left Hip: ({lh['x']:.1f}, {lh['y']:.1f}), Right Hip: ({rh['x']:.1f}, {rh['y']:.1f})")
    print(f"Left Elbow: ({le.get('x', 0):.1f}, {le.get('y', 0):.1f}), Right Elbow: ({re.get('x', 0):.1f}, {re.get('y', 0):.1f})")
    print(f"Left Wrist: ({lw.get('x', 0):.1f}, {lw.get('y', 0):.1f}), Right Wrist: ({rw.get('x', 0):.1f}, {rw.get('y', 0):.1f})")

    # Current geometry measurements
    widths = geom_res.get("widths", {})
    ratios = geom_res.get("ratios", {})
    meas = geom_res.get("measurements", {})
    print(f"Current Measured Widths (px): Shoulder={widths.get('shoulder')}, Waist={widths.get('waist')}, Hip={widths.get('hip')}")
    print(f"Ratios: S/H={ratios.get('shoulder_to_hip_ratio'):.3f}, W/H={ratios.get('waist_to_hip_ratio'):.3f}, W/S={ratios.get('waist_to_shoulder_ratio'):.3f}")
    print(f"Predicted Shape: {geom_res.get('predicted_shape')} (Reasons: {geom_res.get('rejection_reasons')})")

    # Scan waist slice
    w_meas = meas.get("waist", {})
    wy = w_meas.get("y", int(round(sy + 0.60 * torso_h)))
    x1, x2 = w_meas.get("x1", 0), w_meas.get("x2", 0)
    print(f"Waist Slice at Y={wy} (60% torso): X-range = [{x1}, {x2}], Total Width = {x2 - x1 + 1}px")

    # Check where elbows/wrists are relative to waist slice
    # Note: COCO 'left_elbow' is the person's anatomical left, which appears on the RIGHT side of the image (x > center)
    # COCO 'right_elbow' is on the LEFT side of the image (x < center)
    right_side_arm_x = le.get("x", 0) # person left arm -> image right side
    left_side_arm_x = re.get("x", 0)  # person right arm -> image left side
    print(f"Image-left arm (right elbow/wrist) X: elbow={re.get('x', 0):.1f}, wrist={rw.get('x', 0):.1f} vs waist x1={x1}")
    print(f"Image-right arm (left elbow/wrist) X: elbow={le.get('x', 0):.1f}, wrist={lw.get('x', 0):.1f} vs waist x2={x2}")

    # Inspect width profile along torso height (30% to 85%)
    print("Torso Width Profile across different Y percentages:")
    profile = []
    for pct in [0.30, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80]:
        y_curr = int(round(sy + pct * torso_h))
        cx_curr = sx + pct * (hx - sx)
        row = mask[y_curr]
        # find runs
        indices = np.where(row)[0]
        if len(indices) > 0:
            total_fg = len(indices)
            min_x, max_x = int(indices[0]), int(indices[-1])
            span_w = max_x - min_x + 1
            # Check if there are gaps (disconnected components)
            diffs = np.diff(indices)
            num_gaps = np.sum(diffs > 1)
            profile.append((pct, y_curr, total_fg, span_w, min_x, max_x, num_gaps))
        else:
            profile.append((pct, y_curr, 0, 0, 0, 0, 0))

    for p in profile:
        pct, y_curr, total_fg, span_w, min_x, max_x, num_gaps = p
        gap_info = f"({num_gaps} gaps in row)" if num_gaps > 0 else "(SOLID - no gap between arm and body)"
        print(f"  {pct*100:.0f}% torso (Y={y_curr}): span={span_w}px [{min_x}..{max_x}], FG pixels={total_fg} {gap_info}")
