import csv
import json
import math
from pathlib import Path
from PIL import Image, ImageOps
import cv2
import numpy as np

from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from experiments.rgb_shape_flexible_v1.pipeline import RGBShapePredictor

analyzer = BodyOutlineAnalyzer()
rgb_predictor = RGBShapePredictor()

CLASSES = ["apple", "pear", "hourglass", "rectangle", "inverted_triangle"]
ROOT = Path("ai-service").resolve()
DATA_DIR = ROOT / "datasets/body_shape_classification/cleaned_v1"

def compute_hashes(img):
    """Compute pHash and dHash."""
    gray = img.convert("L")
    # dHash
    small_d = np.asarray(gray.resize((9, 8), Image.Resampling.LANCZOS))
    dhash = f"{sum(int(val) << i for i, val in enumerate((small_d[:, 1:] > small_d[:, :-1]).flatten())):016x}"
    # pHash
    small_p = np.asarray(gray.resize((32, 32), Image.Resampling.LANCZOS), dtype=np.float32)
    dct = cv2.dct(small_p)[:8, :8].flatten()
    med = np.median(dct[1:])
    bits = dct > med
    bits[0] = False
    phash = f"{sum(int(val) << i for i, val in enumerate(bits)):016x}"
    return dhash, phash

# Collect all files
train_files = []
for c in CLASSES:
    cdir = DATA_DIR / "train" / c
    if cdir.exists():
        for f in sorted(list(cdir.glob("*.jpg")) + list(cdir.glob("*.png"))):
            train_files.append(("train", c, f))

valid_files = []
for c in CLASSES:
    cdir = DATA_DIR / "valid" / c
    if cdir.exists():
        for f in sorted(list(cdir.glob("*.jpg")) + list(cdir.glob("*.png"))):
            valid_files.append(("valid", c, f))

test_files = []
for c in CLASSES:
    cdir = DATA_DIR / "test" / c
    if cdir.exists():
        for f in sorted(list(cdir.glob("*.jpg")) + list(cdir.glob("*.png"))):
            test_files.append(("test", c, f))

all_samples = train_files + valid_files + test_files
print(f"Total samples to audit: Train={len(train_files)}, Valid={len(valid_files)}, Test={len(test_files)}")

# 1. Compute hashes to find duplicates
all_hashes = {}
duplicate_groups = {}
for split, label, fpath in all_samples:
    try:
        with Image.open(fpath) as im:
            im = im.convert("RGB")
            dh, ph = compute_hashes(im)
            all_hashes[str(fpath)] = (dh, ph)
    except Exception as e:
        print(f"Error opening {fpath}: {e}")

# Check duplicate pairs
paths = list(all_hashes.keys())
n_paths = len(paths)
dupe_pairs = []
for i in range(n_paths):
    dh1, ph1 = all_hashes[paths[i]]
    for j in range(i + 1, n_paths):
        dh2, ph2 = all_hashes[paths[j]]
        # Hamming distance of phash
        b1 = bin(int(ph1, 16) ^ int(ph2, 16)).count('1')
        b2 = bin(int(dh1, 16) ^ int(dh2, 16)).count('1')
        if b1 <= 4 or b2 <= 2:
            dupe_pairs.append((paths[i], paths[j], b1, b2))

print(f"Found {len(dupe_pairs)} near-duplicate pairs across all splits!")

# 2. Detailed audit of Train (144) and Valid (32)
records = []
audit_summary = {
    "train": {"clean": 0, "suspicious_label": 0, "obscured_clothing": 0, "invalid_geometry": 0, "duplicate": 0},
    "valid": {"clean": 0, "suspicious_label": 0, "obscured_clothing": 0, "invalid_geometry": 0, "duplicate": 0},
}

target_samples = train_files + valid_files

for idx, (split, label, fpath) in enumerate(target_samples):
    img = Image.open(fpath).convert("RGB")
    w, h = img.size

    # Check duplicates
    is_dupe = any(str(fpath) == p1 or str(fpath) == p2 for p1, p2, _, _ in dupe_pairs)

    # Pose and Seg
    pose_res = analyzer.pose_detector.analyze(img)
    seg_res = analyzer.segmenter.segment(img)

    persons = pose_res.get("persons", [])
    num_persons = len(persons)
    instances = seg_res.get("instances", [])
    num_instances = len(instances)

    issues = []
    category = "clean"

    # Person check
    if num_persons == 0:
        issues.append("no_person_detected")
        category = "invalid_geometry"
    elif num_persons > 1:
        issues.append("multi_person_detected")
        category = "invalid_geometry"
    else:
        pts = {p["name"]: p for p in persons[0]["keypoints"]}
        essential = ["left_shoulder", "right_shoulder", "left_hip", "right_hip"]
        missing_joints = [k for k in essential if k not in pts or not pts[k].get("reliable")]
        if missing_joints:
            issues.append(f"missing_joints_{'_'.join(missing_joints)}")
            category = "invalid_geometry"
        else:
            ls, rs = pts["left_shoulder"], pts["right_shoulder"]
            lh, rh = pts["left_hip"], pts["right_hip"]
            sy = (ls["y"] + rs["y"]) / 2.0
            hy = (lh["y"] + rh["y"]) / 2.0
            sx = (ls["x"] + rs["x"]) / 2.0
            hx = (lh["x"] + rh["x"]) / 2.0
            torso_h = hy - sy
            s_span = abs(ls["x"] - rs["x"])
            h_span = abs(lh["x"] - rh["x"])

            # Check tilt and lean
            s_tilt = math.degrees(math.atan2(abs(ls["y"] - rs["y"]), max(s_span, 1)))
            lean = math.degrees(math.atan2(abs(sx - hx), max(torso_h, 1)))
            if s_tilt > 15.0:
                issues.append(f"excessive_shoulder_tilt_{s_tilt:.1f}deg")
                category = "invalid_geometry"
            if lean > 15.0:
                issues.append(f"excessive_torso_lean_{lean:.1f}deg")
                category = "invalid_geometry"

            # Check arm occlusion
            for arm_pt in ["left_wrist", "right_wrist"]:
                if arm_pt in pts and pts[arm_pt].get("reliable"):
                    pt = pts[arm_pt]
                    rel_y = (pt["y"] - sy) / max(torso_h, 1)
                    rel_x = abs(pt["x"] - (sx + (hx - sx) * rel_y))
                    if 0.35 <= rel_y <= 0.70 and rel_x < 0.20 * s_span:
                        issues.append("arm_occludes_waist")
                        if category == "clean":
                            category = "obscured_clothing"

    # ResNet18 prediction comparison
    import torch
    tensor = rgb_predictor.transform(img)
    with torch.no_grad():
        logits = rgb_predictor.model(tensor.unsqueeze(0))[0]
        probs = torch.softmax(logits, dim=0).cpu().numpy()
    pred_class = CLASSES[int(np.argmax(probs))]
    conf = float(np.max(probs))

    if category == "clean" and is_dupe:
        category = "duplicate"
        issues.append("cross_or_intra_split_duplicate")

    # If predicted class conflicts with ground truth with high confidence (>0.75)
    if category == "clean" and pred_class != label and conf > 0.75:
        category = "suspicious_label"
        issues.append(f"conflicting_high_conf_ai_{pred_class}_{conf:.2f}")

    # Map category to Vietnamese description
    cat_names = {
        "clean": "Nhãn rõ ràng (Hợp lệ)",
        "suspicious_label": "Nhãn nghi ngờ (Xung đột lớn)",
        "obscured_clothing": "Trang phục che dáng / Tay che eo",
        "invalid_geometry": "Không hợp lệ (Thiếu khớp / Nghiêng / Nhiều người)",
        "duplicate": "Ảnh trùng / Cận trùng"
    }

    audit_summary[split][category] += 1

    records.append({
        "id": f"{split}_{idx+1:03d}",
        "split": split,
        "filename": fpath.name,
        "ground_truth": label,
        "resnet_pred": pred_class,
        "resnet_conf": round(conf, 4),
        "category": category,
        "category_vi": cat_names[category],
        "issues": "; ".join(issues) if issues else "none",
        "num_persons": num_persons,
        "relative_path": str(fpath.relative_to(ROOT)),
        "absolute_path": str(fpath),
    })

print("\n--- AUDIT SUMMARY ---")
for split in ["train", "valid"]:
    print(f"\nSplit: {split.upper()} (Total: {sum(audit_summary[split].values())})")
    for cat, count in audit_summary[split].items():
        print(f"  {cat:20s}: {count:3d} ({count/sum(audit_summary[split].values())*100:5.1f}%)")

# Save CSV
out_csv = ROOT / "datasets/body_shape_classification/train_valid_audit_176.csv"
with open(out_csv, "w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(records[0].keys()))
    writer.writeheader()
    writer.writerows(records)

print(f"\nAudit CSV saved to: {out_csv}")

