import csv
import io
import json
from pathlib import Path
import sys
from PIL import Image
import requests

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data_prep.bodym_full_v1 import rules

DEST_DIR = ROOT / "datasets/unidata_pilot_v1"
DEST_DIR.mkdir(parents=True, exist_ok=True)

# Fetch CSV
csv_url = "https://huggingface.co/datasets/ud-biometrics/body-measurements-image-dataset/raw/main/Body%20Measurements%20Image%20Dataset.csv"
resp = requests.get(csv_url, timeout=15)
reader = csv.DictReader(io.StringIO(resp.text))
rows = list(reader)

pilot_records = []

for r in rows:
    set_id = r["set_id"]
    gender = r["gender"]
    # Clean possible suffixes like '_tbr'
    try:
        c = float(r["chest_circumference_cm"].split("_")[0])
        w = float(r["waist_circumference_cm"].split("_")[0])
        h = float(r["hips_circumference_cm"].split("_")[0])
        height = float(r["height"].split("_")[0])
        weight = float(r["weight"].split("_")[0])
    except Exception as exc:
        print(f"Error parsing measurements for set {set_id}: {exc}")
        continue

    # Apply mathematical rules
    rule_res = rules.evaluate(c, w, h, female_population=(gender == "female"))
    shape_label = rule_res["experimental_label"]

    # Download front image
    img_url = f"https://huggingface.co/datasets/ud-biometrics/body-measurements-image-dataset/resolve/main/{set_id}/front_img.jpg"
    img_resp = requests.get(img_url, timeout=20)
    local_img_name = f"unidata_set_{set_id}_{gender}.jpg"
    local_img_path = DEST_DIR / local_img_name

    if img_resp.status_code == 200:
        with open(local_img_path, "wb") as f:
            f.write(img_resp.content)
        img_exists = True
        with Image.open(local_img_path) as im:
            dims = f"{im.width}x{im.height}"
    else:
        img_exists = False
        dims = "download_failed"

    pilot_records.append({
        "id": f"UD_{set_id}",
        "set_id": set_id,
        "gender": gender,
        "image_name": local_img_name,
        "image_path": str(local_img_path.resolve()),
        "image_dimensions": dims,
        "chest_cm": c,
        "waist_cm": w,
        "hips_cm": h,
        "height_cm": height,
        "weight_kg": weight,
        "ground_truth_shape": shape_label,
        "matching_rules": "|".join(rule_res["matching_rules"]),
        "unknown_reasons": "|".join(rule_res["unknown_reasons"]),
        "status": "ready" if img_exists else "failed",
    })

# Save to local CSV
out_csv = DEST_DIR / "unidata_sample_6_manifest.csv"
with open(out_csv, "w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(pilot_records[0].keys()))
    writer.writeheader()
    writer.writerows(pilot_records)

print(f"Saved {len(pilot_records)} records to {out_csv}")
for rec in pilot_records:
    print(f"Set {rec['set_id']} ({rec['gender']}) -> Shape: {rec['ground_truth_shape']} (Dims: {rec['image_dimensions']}) - Reasons: {rec['unknown_reasons']}")

