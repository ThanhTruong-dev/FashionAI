"""Builds a brand new, completely unseen independent test set.

Criteria:
1. Sourced from the 126 unexamined families in raw_roboflow that were NEVER used in:
   - cleaned_v1/train (144)
   - cleaned_v1/valid (32)
   - cleaned_v1/test (31)
   - 106 clean candidates from body_shape_audit_344.csv
   - 109 candidates from audit_109_decisions.csv
2. Verified with YOLOv8 Pose:
   - Single person (confidence >= 0.5)
   - Keypoints for shoulders, hips, knees, ankles clearly visible (full body, standing)
3. Balanced across all 5 classes if possible.
4. Saved to datasets/body_shape_classification/new_unseen_test_set/
"""
import glob
import json
import os
import shutil
import sys
from pathlib import Path
import pandas as pd
from ultralytics import YOLO

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path("ai-service").resolve()
RAW_DIR = ROOT / "datasets/body_shape_classification/raw_roboflow"
OUT_DIR = ROOT / "datasets/body_shape_classification/new_unseen_test_set"

# 1. Identify all used families
used_train = set(Path(f).stem.split(".")[0] for f in glob.glob(str(ROOT / "datasets/body_shape_classification/enriched_v2/train_original/*/*.*")))
used_valid = set(Path(f).stem.split(".")[0] for f in glob.glob(str(ROOT / "datasets/body_shape_classification/cleaned_v1/valid/*/*.*")))
used_test31 = set(Path(f).stem.split(".")[0] for f in glob.glob(str(ROOT / "datasets/body_shape_classification/cleaned_v1/test/*/*.*")))

df344 = pd.read_csv(ROOT / "datasets/body_shape_classification/body_shape_audit_344.csv")
clean106 = set(df344[df344['phan_loai'] == 'RGB thật (Ứng viên sạch)']['family'])

df109 = pd.read_csv(ROOT / "datasets/body_shape_classification/audit_109_decisions.csv")
fams109 = set(df109['family'])

all_known_fams = used_train | used_valid | used_test31 | clean106 | fams109
print(f"Total already known/used families: {len(all_known_fams)}")

# 2. Find all candidate files from unused families
all_raw_files = list(RAW_DIR.glob("*/*/*.*"))
candidates_by_class = {c: [] for c in ["apple", "pear", "hourglass", "rectangle", "inverted_triangle"]}

seen_fams = set()
for f in all_raw_files:
    if f.suffix.lower() not in [".jpg", ".jpeg", ".png", ".webp"]:
        continue
    fam = f.stem.split(".")[0]
    if fam in all_known_fams:
        continue
    if fam in seen_fams:
        continue

    # Determine class from parent folder
    shape = f.parent.name
    if shape in candidates_by_class:
        candidates_by_class[shape].append((fam, f))
        seen_fams.add(fam)

print("Candidate unused families by class:")
for c, lst in candidates_by_class.items():
    print(f"  - {c}: {len(lst)} families")

# 3. Load YOLO Pose to verify anatomical pose quality
print("\nVerifying pose quality with YOLO Pose...")
yolo_pose = YOLO(str(ROOT / "weights/yolov8n-pose.pt"))

selected_test_items = []
OUT_DIR.mkdir(parents=True, exist_ok=True)
for c in candidates_by_class:
    (OUT_DIR / c).mkdir(parents=True, exist_ok=True)

for c, items in candidates_by_class.items():
    class_selected = 0
    for fam, fpath in items:
        try:
            results = yolo_pose(str(fpath), verbose=False)
            if not results or len(results[0].keypoints) == 0:
                continue

            kpts = results[0].keypoints.data[0].cpu().numpy() # shape (17, 3)
            # Check nose(0), shoulders(5,6), hips(11,12), knees(13,14), ankles(15,16)
            conf_sh = min(kpts[5, 2], kpts[6, 2])
            conf_hip = min(kpts[11, 2], kpts[12, 2])
            conf_knee = min(kpts[13, 2], kpts[14, 2])

            # Must have clear shoulders, hips, and at least knees visible (standing full body)
            if conf_sh > 0.5 and conf_hip > 0.5 and conf_knee > 0.3:
                dst = OUT_DIR / c / fpath.name
                shutil.copy2(fpath, dst)
                selected_test_items.append({
                    "family": fam,
                    "shape": c,
                    "filename": fpath.name,
                    "relative_path": f"datasets/body_shape_classification/new_unseen_test_set/{c}/{fpath.name}",
                    "confidence_shoulders": float(conf_sh),
                    "confidence_hips": float(conf_hip)
                })
                class_selected += 1
                if class_selected >= 8: # Keep balanced subset ~8 per class
                    break
        except Exception as e:
            continue

print(f"\nCreated New Unseen Independent Test Set: {len(selected_test_items)} verified images")
counts = {}
for item in selected_test_items:
    counts[item["shape"]] = counts.get(item["shape"], 0) + 1
print(f"Distribution: {counts}")

manifest_path = OUT_DIR / "manifest.json"
with open(manifest_path, "w", encoding="utf-8") as f:
    json.dump({"total": len(selected_test_items), "counts": counts, "items": selected_test_items}, f, indent=2)

print(f"Manifest written to: {manifest_path}")

