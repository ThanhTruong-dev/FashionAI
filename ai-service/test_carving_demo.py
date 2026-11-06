import cv2
import numpy as np
from PIL import Image, ImageDraw
from pathlib import Path

from app.services.body_outline_analyzer import BodyOutlineAnalyzer

analyzer = BodyOutlineAnalyzer()

test_files = [
    ("apple", "test/apple/apple_29_jpg.rf.6c2638f40c1bdac00194d802e35835b5.jpg"),
    ("hourglass", "test/hourglass/hourglass_27_jpg.rf.2f63e9069eaf2e7a6d0ca9ce73dccb0f.jpg"),
    ("inverted_triangle", "test/inverted_triangle/inverted_triangle_19_jpg.rf.280c90766e1227ac98cda1bcd519a984.jpg"),
    ("pear", "test/pear/pear_16_jpg.rf.c74c1cb8ecfa7bd9f475d70848b0b6c9.jpg"),
    ("rectangle", "test/rectangle/rectangle_101_jpg.rf.1dc2f5a4c5d9d4e25ae5f5893a7b5826.jpg"),
]

root_dataset = Path("ai-service/datasets/body_shape_classification")
demo_out_dir = Path("ai-service/uploads/arm_carving_test")
demo_out_dir.mkdir(parents=True, exist_ok=True)

def point_line_segment_distance(px, py, x1, y1, x2, y2):
    """Distance from point (px, py) to segment (x1, y1)-(x2, y2)."""
    dx = x2 - x1
    dy = y2 - y1
    l2 = dx*dx + dy*dy
    if l2 == 0:
        return np.sqrt((px - x1)**2 + (py - y1)**2)
    t = max(0.0, min(1.0, ((px - x1)*dx + (py - y1)*dy) / l2))
    proj_x = x1 + t * dx
    proj_y = y1 + t * dy
    return np.sqrt((px - proj_x)**2 + (py - proj_y)**2)

print("--- TESTING ARM CARVING & DYNAMIC WAIST ON 5 DEMO IMAGES ---")

for shape_name, rel_path in test_files:
    matches = list(root_dataset.glob(f"**/{Path(rel_path).name}"))
    if not matches:
        print(f"Not found: {rel_path}")
        continue
    img_path = matches[0]

    img = Image.open(img_path).convert("RGB")
    w, h = img.size

    pose_res = analyzer.pose_detector.analyze(img)
    seg_res = analyzer.segmenter.segment(img)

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

    # Create Arm Mask by drawing thick lines between shoulder-elbow and elbow-wrist
    arm_mask = np.zeros((h, w), dtype=np.uint8)
    
    # We estimate arm radius proportional to shoulder span or torso height
    arm_radius = int(round(max(torso_h * 0.08, shoulder_span * 0.12, 10)))
    
    # Left arm (anatomical left, image right)
    if le.get("reliable") and lw.get("reliable"):
        cv2.line(arm_mask, (int(round(ls["x"])), int(round(ls["y"]))), (int(round(le["x"])), int(round(le["y"]))), 255, thickness=arm_radius*2)
        cv2.line(arm_mask, (int(round(le["x"])), int(round(le["y"]))), (int(round(lw["x"])), int(round(lw["y"]))), 255, thickness=arm_radius*2)
    # Right arm (anatomical right, image left)
    if re.get("reliable") and rw.get("reliable"):
        cv2.line(arm_mask, (int(round(rs["x"])), int(round(rs["y"]))), (int(round(re["x"])), int(round(re["y"]))), 255, thickness=arm_radius*2)
        cv2.line(arm_mask, (int(round(re["x"])), int(round(re["y"]))), (int(round(rw["x"])), int(round(rw["y"]))), 255, thickness=arm_radius*2)

    # Don't carve within torso core: protect region between left_hip and right_hip / shoulders
    # Create protected torso core mask
    core_mask = np.zeros((h, w), dtype=np.uint8)
    torso_poly = np.array([
        [int(round(rs["x"] + 0.10 * shoulder_span)), int(round(rs["y"]))],
        [int(round(ls["x"] - 0.10 * shoulder_span)), int(round(ls["y"]))],
        [int(round(lh["x"] - 0.10 * hip_span)), int(round(lh["y"]))],
        [int(round(rh["x"] + 0.10 * hip_span)), int(round(rh["y"]))]
    ], dtype=np.int32)
    cv2.fillPoly(core_mask, [torso_poly], 255)

    # Carve arms ONLY outside the protected torso core
    arm_to_remove = (arm_mask > 0) & (core_mask == 0)
    torso_only_mask = mask.copy()
    torso_only_mask[arm_to_remove] = False

    # Now find dynamic waist: search between 40% and 70% of torso height
    # for minimum width on torso_only_mask
    waist_candidates = []
    for pct in np.linspace(0.40, 0.70, 31):
        y_c = int(round(sy + pct * torso_h))
        row = torso_only_mask[y_c]
        idxs = np.where(row)[0]
        if len(idxs) > 0:
            w_c = idxs[-1] - idxs[0] + 1
            waist_candidates.append((w_c, y_c, pct, idxs[0], idxs[-1]))

    if waist_candidates:
        min_waist_w, best_wy, best_pct, wx1, wx2 = min(waist_candidates, key=lambda x: x[0])
    else:
        min_waist_w, best_wy, best_pct, wx1, wx2 = 0, int(sy + 0.6*torso_h), 0.6, 0, 0

    # Shoulder width at sy + 0.05*torso_h
    s_y = int(round(sy + 0.05 * torso_h))
    s_row = mask[s_y]
    s_idxs = np.where(s_row)[0]
    s_w = s_idxs[-1] - s_idxs[0] + 1 if len(s_idxs) > 0 else shoulder_span

    # Hip width at hy
    h_y = int(round(hy))
    h_row = mask[h_y]
    h_idxs = np.where(h_row)[0]
    h_w = h_idxs[-1] - h_idxs[0] + 1 if len(h_idxs) > 0 else hip_span

    # Ratios
    sh_new = s_w / max(h_w, 1)
    wh_new = min_waist_w / max(h_w, 1)
    ws_new = min_waist_w / max(s_w, 1)

    print(f"\n{shape_name.upper()}:")
    print(f"  Arm radius: {arm_radius}px")
    print(f"  Shoulder W: {s_w}px, Hip W: {h_w}px")
    print(f"  Dynamic Waist: {min_waist_w}px at Y={best_wy} ({best_pct*100:.1f}% torso) [X: {wx1}..{wx2}]")
    print(f"  New Ratios: S/H = {sh_new:.3f}, W/H = {wh_new:.3f}, W/S = {ws_new:.3f}")

