#!/usr/bin/env python3
"""Fetch public BodyM measurement CSVs and prepare an honest FashionAI table.

No fake measurements, no body-shape labels, and no modifications to existing FashionAI files.
Python 3.10+, standard library only.
"""
import argparse
import csv
import json
import re
import shutil
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

BUCKET = "https://amazon-bodym.s3.us-west-2.amazonaws.com"
REQUIRED = ("chest_girth_cm", "waist_girth_cm", "hip_girth_cm", "shoulder_breadth_cm")
FIELDNAMES = [
    "dataset", "source_split", "subject_id", "height_cm", "weight_kg", "gender",
    "shoulder_breadth_cm", "chest_girth_cm", "waist_girth_cm", "hip_girth_cm",
    "whr", "image_front_path", "image_side_path", "body_shape_label",
    "label_verification", "measurement_source", "license",
]
ALIASES = {
    "subject_id": ("subject_id", "subject-id", "subjectid", "id"),
    "height_cm": ("height_cm", "height", "stature", "body_height_cm"),
    "weight_kg": ("weight_kg", "weight", "body_weight_kg"),
    "gender": ("gender", "sex"),
    "shoulder_breadth_cm": ("shoulder-breadth", "shoulder_breadth", "shoulder_breadth_cm", "shoulderbreadth"),
    "chest_girth_cm": ("chest", "chest_girth", "chest_girth_cm"),
    "waist_girth_cm": ("waist", "waist_girth", "waist_girth_cm"),
    "hip_girth_cm": ("hip", "hip_girth", "hip_girth_cm"),
}

def normalize(k):
    return re.sub(r"[^a-z0-9]", "", (k or "").lower())

def get_alias(row, name):
    mapping = {normalize(k): v for k, v in row.items()}
    for alias in ALIASES[name]:
        key = normalize(alias)
        if key in mapping and mapping[key] not in (None, ""):
            return str(mapping[key]).strip()
    return ""

def num(raw):
    if not raw:
        return ""
    try:
        number = float(raw)
        if number <= 0 or number > 1000 or number != number:
            return ""
        return f"{number:.2f}"
    except ValueError:
        return ""

def read_csv(path):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader)

def prepare(raw_root, output):
    raw_root = Path(raw_root)
    output = Path(output)
    if not raw_root.exists():
        raise ValueError(f"Không tìm thấy thư mục dữ liệu gốc: {raw_root}")
    tables = {}
    for file in raw_root.rglob("*.csv"):
        if file.name.lower() not in ("hwg_metadata.csv", "measurements.csv"):
            continue
        split = next((part for part in file.parts if part.lower() in ("train", "testa", "testb")), None)
        if split:
            tables.setdefault(split.lower(), {})[file.name.lower()] = file
    if not tables:
        raise ValueError("Chưa có CSV gốc của BodyM. Hãy chạy lệnh download trước.")
    rows, report = [], {"source": "BodyM", "splits": {}, "warnings": [], "license": "CC BY-NC 4.0"}
    seen = set()
    for split in sorted(tables):
        paths = tables[split]
        if not {"hwg_metadata.csv", "measurements.csv"}.issubset(paths):
            report["warnings"].append(f"Bỏ qua {split}: thiếu metadata hoặc measurements CSV")
            continue
        metas = read_csv(paths["hwg_metadata.csv"])
        measurements = read_csv(paths["measurements.csv"])
        lookup = {}
        for m in measurements:
            sid = get_alias(m, "subject_id")
            if sid:
                lookup[sid] = m
        added, missing = 0, 0
        for meta in metas:
            sid = get_alias(meta, "subject_id")
            if not sid or sid not in lookup:
                missing += 1
                continue
            unique = (split, sid)
            if unique in seen:
                report["warnings"].append(f"ID lặp: {split}/{sid}")
                continue
            seen.add(unique)
            m = lookup[sid]
            x = {"dataset": "BodyM", "source_split": split, "subject_id": sid,
                 "height_cm": num(get_alias(meta, "height_cm") or get_alias(m, "height_cm")),
                 "weight_kg": num(get_alias(meta, "weight_kg")),
                 "gender": get_alias(meta, "gender"),
                 "image_front_path": "", "image_side_path": "",
                 "body_shape_label": "unknown", "label_verification": "not_labeled",
                 "measurement_source": "BodyM 3D-scanned real subjects",
                 "license": "CC BY-NC 4.0"}
            for k in REQUIRED:
                x[k] = num(get_alias(m, k))
            x["whr"] = (f"{float(x['waist_girth_cm']) / float(x['hip_girth_cm']):.4f}"
                        if x["waist_girth_cm"] and x["hip_girth_cm"] else "")
            if not all(x[k] for k in REQUIRED):
                report["warnings"].append(f"Thiếu số đo bắt buộc: {split}/{sid}")
            rows.append(x)
            added += 1
        report["splits"][split] = {"matched_subjects": added, "missing_measurement_rows": missing}
    if not rows:
        raise ValueError("Không ghép được dòng nào. Kiểm tra cấu trúc CSV nguồn.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)
    report.update({"total_rows": len(rows), "output": str(output),
                   "ready_for_image_classification": False,
                   "reason": "Chưa có ảnh tương ứng và chưa có nhãn 5 dáng được kiểm chứng"})
    rpt = output.with_suffix(".report.json")
    rpt.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Đã chuẩn hóa {len(rows)} dòng từ CSV đầu vào (chỉ là số đo thật nếu CSV lấy từ BodyM chính thức): {output}")
    print(f"Báo cáo: {rpt}")
    print("Chưa đủ để train phân loại 5 dáng từ ảnh: cần ghép ảnh và xác minh nhãn.")

def list_keys():
    continuation = None
    keys = []
    while True:
        params = {"list-type": "2", "max-keys": "1000"}
        if continuation:
            params["continuation-token"] = continuation
        url = BUCKET + "/?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"User-Agent": "FashionAI-Research/1.0"})
        with urllib.request.urlopen(req, timeout=40) as r:
            root = ET.fromstring(r.read())
        ns = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}
        for entry in root.findall("s3:Contents", ns):
            key = entry.findtext("s3:Key", default="", namespaces=ns)
            if key:
                keys.append(key)
        trunc = root.findtext("s3:IsTruncated", default="false", namespaces=ns)
        if trunc != "true":
            break
        continuation = root.findtext("s3:NextContinuationToken", default=None, namespaces=ns)
        if not continuation:
            break
    return keys

def download(target, dry_run=False):
    target = Path(target)
    keys = list_keys()
    csv_keys = [k for k in keys if Path(k).name.lower() in ("hwg_metadata.csv", "measurements.csv")]
    if not csv_keys:
        raise ValueError("Kho S3 không trả hai loại CSV mong đợi. Cấu trúc có thể đã thay đổi; không tải đại.")
    print(f"Tìm thấy {len(csv_keys)} file CSV số đo/metadata:")
    for key in csv_keys:
        print(" -", key)
    if dry_run:
        return
    for key in csv_keys:
        dest = target / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists() and dest.stat().st_size:
            print("Đã tồn tại, bỏ qua:", dest)
            continue
        url = BUCKET + "/" + urllib.parse.quote(key, safe="/")
        with urllib.request.urlopen(url, timeout=90) as source, dest.open("wb") as out:
            shutil.copyfileobj(source, out)
        print("Đã tải:", dest)
    print("Tải metadata/số đo xong. Chưa tải ảnh silhouette.")

def main():
    parser = argparse.ArgumentParser(description="BodyM -> bảng số đo thực cho FashionAI")
    parser.add_argument("action", choices=("download", "prepare"))
    parser.add_argument("--raw", default="datasets/body_shape_measurements/bodym_raw")
    parser.add_argument("--out", default="datasets/body_shape_measurements/bodym_measurements_real.csv")
    parser.add_argument("--dry-run", action="store_true", help="Chỉ liệt kê file sẽ tải")
    args = parser.parse_args()
    try:
        if args.action == "download":
            download(args.raw, args.dry_run)
        else:
            prepare(args.raw, args.out)
    except Exception as exc:
        print("Lỗi:", exc, file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
