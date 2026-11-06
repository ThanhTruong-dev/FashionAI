import csv
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from PIL import Image
import cv2
import numpy as np

from app.services.body_outline_analyzer import BodyOutlineAnalyzer

analyzer = BodyOutlineAnalyzer()
ROOT = Path("ai-service").resolve()

def get_family(p):
    return re.sub(r'\.rf\.[^.]+$', '', Path(p).stem)

def compute_hashes(img):
    gray = img.convert("L")
    small_d = np.asarray(gray.resize((9, 8), Image.Resampling.LANCZOS))
    dhash = f"{sum(int(val) << i for i, val in enumerate((small_d[:, 1:] > small_d[:, :-1]).flatten())):016x}"
    small_p = np.asarray(gray.resize((32, 32), Image.Resampling.LANCZOS), dtype=np.float32)
    dct = cv2.dct(small_p)[:8, :8].flatten()
    med = np.median(dct[1:])
    bits = dct > med
    bits[0] = False
    phash = f"{sum(int(val) << i for i, val in enumerate(bits)):016x}"
    return dhash, phash

# 1. Existing splits hashes to prevent any leakage
valid_files = list(Path("ai-service/datasets/body_shape_classification/cleaned_v1/valid").glob("*/*.*"))
test_files = list(Path("ai-service/datasets/body_shape_classification/cleaned_v1/test").glob("*/*.*"))

audit_csv = Path("ai-service/datasets/body_shape_classification/body_shape_audit_344.csv")
with open(audit_csv, encoding="utf-8-sig") as f:
    audit_rows = list(csv.DictReader(f))
clean_106_files = [Path(r["duong_dan_tuyet_doi"]) for r in audit_rows if r["phan_loai"] == "RGB thật (Ứng viên sạch)"]

leak_check_files = set(valid_files + test_files + clean_106_files)
leak_hashes = {}
for f in leak_check_files:
    if f.exists():
        try:
            with Image.open(f) as im:
                leak_hashes[str(f)] = compute_hashes(im.convert("RGB"))
        except Exception:
            pass

print(f"Loaded {len(leak_hashes)} reference validation/test hashes for leakage prevention.")

# 2. Collect unused families in raw_roboflow/train
cleaned_train_fams = set(get_family(f) for f in Path("ai-service/datasets/body_shape_classification/cleaned_v1/train").glob("*/*.*"))
cleaned_valid_fams = set(get_family(f) for f in valid_files)
cleaned_test_fams = set(get_family(f) for f in test_files)
clean_106_fams = set(get_family(f) for f in clean_106_files)

all_used_fams = cleaned_train_fams | cleaned_valid_fams | cleaned_test_fams | clean_106_fams

raw_train_dir = Path("ai-service/datasets/body_shape_classification/raw_roboflow/train")
raw_files = list(raw_train_dir.glob("*/*.*"))

fam_to_files = defaultdict(list)
for f in raw_files:
    fam = get_family(f)
    if fam not in all_used_fams:
        fam_to_files[fam].append(f)

print(f"Total unique unused candidate families in raw_train: {len(fam_to_files)}")

# 3. Audit each candidate family
audit_records = []
category_counts = Counter()
valid_candidate_count_by_class = Counter()

for fam, flist in sorted(fam_to_files.items()):
    # Pick the representative file (preferably without extreme augmentation artifacts)
    rep_file = flist[0]
    label = rep_file.parent.name

    try:
        with Image.open(rep_file) as im:
            img = im.convert("RGB")
            w, h = img.size
            dh, ph = compute_hashes(img)
    except Exception as e:
        audit_records.append({
            "family": fam, "label": label, "file": rep_file.name,
            "status": "corrupt_file", "reason": str(e),
            "leak_risk": "none", "path": str(rep_file)
        })
        category_counts["corrupt_file"] += 1
        continue

    # Check leakage against valid/test
    is_leaking = False
    leak_file = None
    for l_path, (l_dh, l_ph) in leak_hashes.items():
        b1 = bin(int(ph, 16) ^ int(l_ph, 16)).count('1')
        b2 = bin(int(dh, 16) ^ int(l_dh, 16)).count('1')
        if b1 <= 3 or b2 <= 2:
            is_leaking = True
            leak_file = l_path
            break

    if is_leaking:
        audit_records.append({
            "family": fam, "label": label, "file": rep_file.name,
            "status": "rejected_leak_risk", "reason": f"near_duplicate_of_{Path(leak_file).name}",
            "leak_risk": "high", "path": str(rep_file)
        })
        category_counts["rejected_leak_risk"] += 1
        continue

    # Pose and Seg audit
    pose_res = analyzer.pose_detector.analyze(img)
    seg_res = analyzer.segmenter.segment(img)

    persons = pose_res.get("persons", [])
    instances = seg_res.get("instances", [])

    if len(persons) == 0:
        audit_records.append({
            "family": fam, "label": label, "file": rep_file.name,
            "status": "rejected_no_person", "reason": "no_coco_person",
            "leak_risk": "none", "path": str(rep_file)
        })
        category_counts["rejected_no_person"] += 1
        continue

    if len(persons) > 1:
        audit_records.append({
            "family": fam, "label": label, "file": rep_file.name,
            "status": "rejected_multi_person", "reason": f"found_{len(persons)}_people",
            "leak_risk": "none", "path": str(rep_file)
        })
        category_counts["rejected_multi_person"] += 1
        continue

    pts = {p["name"]: p for p in persons[0]["keypoints"]}
    essential = ["left_shoulder", "right_shoulder", "left_hip", "right_hip"]
    missing = [k for k in essential if k not in pts or not pts[k].get("reliable")]
    if missing:
        audit_records.append({
            "family": fam, "label": label, "file": rep_file.name,
            "status": "rejected_missing_joints", "reason": f"missing_{'_'.join(missing)}",
            "leak_risk": "none", "path": str(rep_file)
        })
        category_counts["rejected_missing_joints"] += 1
        continue

    ls, rs = pts["left_shoulder"], pts["right_shoulder"]
    lh, rh = pts["left_hip"], pts["right_hip"]
    sy = (ls["y"] + rs["y"]) / 2.0
    hy = (lh["y"] + rh["y"]) / 2.0
    sx = (ls["x"] + rs["x"]) / 2.0
    hx = (lh["x"] + rh["x"]) / 2.0
    torso_h = hy - sy
    s_span = abs(ls["x"] - rs["x"])

    s_tilt = math.degrees(math.atan2(abs(ls["y"] - rs["y"]), max(s_span, 1)))
    lean = math.degrees(math.atan2(abs(sx - hx), max(torso_h, 1)))

    if torso_h < 50 or s_tilt > 18.0 or lean > 18.0:
        audit_records.append({
            "family": fam, "label": label, "file": rep_file.name,
            "status": "rejected_extreme_tilt_or_small", "reason": f"torso_h={torso_h:.1f},tilt={s_tilt:.1f}",
            "leak_risk": "none", "path": str(rep_file)
        })
        category_counts["rejected_extreme_tilt_or_small"] += 1
        continue

    # Clean candidate accepted!
    audit_records.append({
        "family": fam, "label": label, "file": rep_file.name,
        "status": "accepted_clean_candidate", "reason": "single_person_complete_torso_no_leak",
        "leak_risk": "none", "path": str(rep_file)
    })
    category_counts["accepted_clean_candidate"] += 1
    valid_candidate_count_by_class[label] += 1

print("\n--- UNUSED CANDIDATE AUDIT RESULTS ---")
print(f"Total families audited: {len(fam_to_files)}")
for st, cnt in category_counts.most_common():
    print(f"  {st:32s}: {cnt:3d} ({cnt/len(fam_to_files)*100:5.1f}%)")

print("\nAccepted Clean Training Candidates by Body Shape:")
for cls in ["apple", "pear", "hourglass", "rectangle", "inverted_triangle"]:
    print(f"  {cls:18s}: {valid_candidate_count_by_class[cls]:3d} clean original photos")

# Save CSV
out_csv = ROOT / "datasets/body_shape_classification/unused_raw_candidates_audit.csv"
with open(out_csv, "w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(audit_records[0].keys()))
    writer.writeheader()
    writer.writerows(audit_records)

print(f"\nAudit details saved to: {out_csv}")

