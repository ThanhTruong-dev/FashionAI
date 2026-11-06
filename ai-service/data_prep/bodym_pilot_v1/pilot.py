"""Small, provenance-preserving BodyM linkage experiment; no labels or training.

Writes only a NEW pilot directory. Reuses the existing read-only BodyM audit
helpers. Never interprets directory names as camera views or modifies inputs.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import csv
from html import escape
import io
import json
import math
import os
from pathlib import Path
import random
import sys
import urllib.parse
import urllib.request

BASE = Path(__file__).resolve().parents[2]
PROJECT = BASE.parent
SOURCE = BASE / "datasets/body_shape_measurements"
DEFAULT_OUTPUT = BASE / "datasets/bodym_linkage_pilot_v1"
BUCKET = "https://amazon-bodym.s3.us-west-2.amazonaws.com"
SPLITS = ("train", "testA", "testB")
sys.path.insert(0, str(BASE / "data_prep/bodym"))
from audit_bodym import digest, numeric_audit, read_csv, read_json, require_unique


def now():
    return datetime.now(timezone.utc).isoformat()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def save_json(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def output_path(value):
    path = Path(value).resolve()
    require(path.parent == BASE / "datasets" and path.name.startswith("bodym_linkage_pilot_"),
            "Output must be a separate ai-service/datasets/bodym_linkage_pilot_* directory.")
    return path


def protected_files(output):
    """Include existing project data/models/code; skip dependency/cache trees."""
    ignored = {".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache",
               "bin", "obj", ".next", "dist", ".aws", ".codex"}
    files = {}
    for parent, dirs, names in os.walk(PROJECT):
        dirs[:] = [d for d in dirs if d not in ignored and
                   not (Path(parent) / d).resolve().is_relative_to(output) and
                   (Path(parent) / d).resolve() != Path(__file__).resolve().parent]
        for name in sorted(names):
            path = Path(parent) / name
            if not path.is_symlink() and not path.resolve().is_relative_to(output):
                files[path.relative_to(PROJECT).as_posix()] = digest(path)
    return files


def load_source():
    manifest = read_json(SOURCE / "source_manifest.json")
    for item in manifest["files"]:
        require(digest(SOURCE / "bodym_raw" / item["key"]) == item["sha256"],
                f"Original source checksum mismatch: {item['key']}")
    subjects, maps, raw_rows = {}, {}, []
    for split in SPLITS:
        root = SOURCE / "bodym_raw" / split
        meta_columns, meta_rows = read_csv(root / "hwg_metadata.csv")
        measure_columns, measure_rows = read_csv(root / "measurements.csv")
        map_columns, photo_rows = read_csv(root / "subject_to_photo_map.csv")
        require(meta_columns == ["subject_id", "gender", "height_cm", "weight_kg"], "Metadata schema changed")
        require(map_columns == ["subject_id", "photo_id"], "Mapping schema changed")
        require(len(measure_columns) == 15, "Expected subject_id plus 14 measurements")
        metadata = require_unique(meta_rows, "subject_id", f"{split} metadata")
        measures = require_unique(measure_rows, "subject_id", f"{split} measurements")
        require(set(metadata) == set(measures), "Measurement/metadata ID mismatch")
        require_unique(photo_rows, "photo_id", f"{split} mapping")
        grouped = defaultdict(list)
        for row in photo_rows:
            require(row["subject_id"] in metadata, "Orphan mapping subject")
            require(all(c.isalnum() or c in "_-" for c in row["photo_id"]), "Unsafe photo ID")
            grouped[row["subject_id"]].append(row["photo_id"])
        require(set(grouped) == set(metadata), "Some subjects lack photo mapping")
        for subject_id, meta in metadata.items():
            record = {"source_split": split, "subject_id": subject_id,
                      "metadata_original": meta, "measurements_original_cm": measures[subject_id],
                      "photo_ids": sorted(grouped[subject_id])}
            subjects[(split, subject_id)] = record
            raw_rows.append({**measures[subject_id], "source_split": split})
        maps[split] = photo_rows
    all_photos = [r["photo_id"] for rows in maps.values() for r in rows]
    require(len(all_photos) == len(set(all_photos)), "Photo ID repeated across splits")
    _, prepared = read_csv(SOURCE / "bodym_measurements_real.csv")
    require(len(prepared) == len(subjects), "Prepared row count mismatch")
    require(all(r["body_shape_label"] == "unknown" and r["label_verification"] == "not_labeled"
                for r in prepared), "Existing labels changed: review before using this pilot")
    require(all(not r["image_front_path"] and not r["image_side_path"] for r in prepared),
            "Existing image paths changed: review before using this pilot")
    inventory = read_json(SOURCE / "silhouette_inventory.json")
    objects = {obj["key"]: obj["bytes"] for prefix in inventory["prefixes"] for obj in prefix["objects"]}
    for split, rows in maps.items():
        for row in rows:
            for variant in ("mask", "mask_left"):
                require(f"{split}/{variant}/{row['photo_id']}.png" in objects, "Missing official object key")
    return subjects, maps, raw_rows, prepared, objects, manifest


def triage(subjects, raw_rows, prepared):
    prepared_columns = ("height_cm", "weight_kg", "shoulder_breadth_cm", "chest_girth_cm",
                        "waist_girth_cm", "hip_girth_cm", "whr")
    raw_columns = [c for c in raw_rows[0] if c not in ("subject_id", "source_split")]
    _, prep_flags = numeric_audit(prepared, prepared_columns)
    _, raw_flags = numeric_audit(raw_rows, raw_columns)
    pending = defaultdict(list)
    canonical = {s.lower(): s for s in SPLITS}
    for kind, flags in (("prepared_numeric_screen", prep_flags), ("raw_14_numeric_screen", raw_flags)):
        for flag in flags:
            key = (canonical[flag["source_split"].lower()], flag["subject_id"])
            pending[key].append({"kind": kind, **flag})
    height_flags = []
    by_id = defaultdict(list)
    for key, record in subjects.items():
        by_id[key[1]].append(key)
        meta_height = float(record["metadata_original"]["height_cm"])
        mesh_height = float(record["measurements_original_cm"]["height"])
        require(math.isfinite(meta_height) and math.isfinite(mesh_height), "Invalid height")
        if abs(meta_height - mesh_height) > 5:
            flag = {"kind": "height_difference_over_5cm", "source_split": key[0], "subject_id": key[1],
                    "metadata_height_cm": record["metadata_original"]["height_cm"],
                    "mesh_height_cm": record["measurements_original_cm"]["height"],
                    "absolute_difference_cm": abs(meta_height-mesh_height)}
            height_flags.append(flag)
            pending[key].append(flag)
    duplicate_ids = []
    for subject_id, keys in by_id.items():
        if len(keys) > 1:
            duplicate_ids.append({"subject_id": subject_id, "records": [subjects[k] for k in keys],
                                  "status": "pending_source_identity_verification"})
            for key in keys:
                pending[key].append({"kind": "cross_split_subject_id", "splits": [k[0] for k in keys]})
    records = [{**subjects[key], "review_reasons": reasons,
                "review_status": "pending_not_a_confirmed_error", "body_shape_label": "unknown"}
               for key, reasons in sorted(pending.items())]
    return {
        "created_at": now(), "original_rows": len(subjects),
        "unique_subject_ids": len(by_id), "cross_split_duplicate_id_count": len(duplicate_ids),
        "cross_split_affected_records": sum(len(r["records"]) for r in duplicate_ids),
        "duplicate_details": duplicate_ids, "height_difference_over_5cm_records": len(height_flags),
        "max_height_difference_cm": max((r["absolute_difference_cm"] for r in height_flags), default=0),
        "height_details": height_flags,
        "prepared_statistical_flag_cells": len(prep_flags),
        "prepared_statistical_flag_records": len({(r['source_split'], r['subject_id']) for r in prep_flags}),
        "raw_14_statistical_flag_cells": len(raw_flags),
        "raw_14_statistical_flag_records": len({(r['source_split'], r['subject_id']) for r in raw_flags}),
        "pending_records_union": len(records),
        "pending_unique_subject_ids": len({r["subject_id"] for r in records}),
        "confirmed_error_count": None,
        "interpretation": "Statistical tails are not errors. No record corrected, deleted or relabeled.",
        "records": records,
    }, set(pending)


def choose_subjects(subjects, excluded, seed=42):
    rng = random.Random(seed)
    selected = []
    for gender in ("female", "male"):
        eligible = sorted(k for k, r in subjects.items() if k[0] == "train" and k not in excluded
                          and r["metadata_original"]["gender"] == gender and len(r["photo_ids"]) >= 2)
        require(len(eligible) >= 10, f"Insufficient eligible {gender} subjects")
        for key in rng.sample(eligible, 10):
            record = subjects[key]
            selected.append({**record, "selected_photo_ids": sorted(rng.sample(record["photo_ids"], 2)),
                             "body_shape_label": "unknown", "label_verification": "not_labeled",
                             "view_status": "not_verified", "front_photo_id": None, "side_photo_id": None,
                             "session_pair_verified": False})
    return selected


def plan(output):
    require(not output.exists(), "Use a NEW pilot output directory; no overwrite is permitted")
    subjects, maps, raw_rows, prepared, objects, source_manifest = load_source()
    review, excluded = triage(subjects, raw_rows, prepared)
    selected = choose_subjects(subjects, excluded)
    files = []
    for record in selected:
        for photo_id in record["selected_photo_ids"]:
            for variant in ("mask", "mask_left"):
                key = f"{record['source_split']}/{variant}/{photo_id}.png"
                files.append({"source_split": record["source_split"], "subject_id": record["subject_id"],
                              "photo_id": photo_id, "source_variant": variant, "key": key,
                              "url": f"{BUCKET}/{key}", "expected_bytes": objects[key],
                              "local_path": f"images/{key}", "official_view": "unknown"})
    result = {"created_at": now(), "seed": 42, "source_rows": len(subjects),
              "selection": "20 train subjects, 10 female + 10 male; 2 source photo IDs each, both directory variants",
              "selection_limit": "Only technical linkage; excludes review flags for this pilot, not an unbiased training sample",
              "subjects": selected, "files": files, "planned_subjects": len(selected),
              "planned_unique_photo_ids": len({f["photo_id"] for f in files}), "planned_png_files": len(files),
              "planned_png_bytes": sum(f["expected_bytes"] for f in files),
              "all_available_png_objects": len(objects), "all_available_png_bytes": sum(objects.values()),
              "source_csv_sha256": {f["key"]: f["sha256"] for f in source_manifest["files"]},
              "source_inventory_sha256": digest(SOURCE / "silhouette_inventory.json"),
              "images_downloaded_at_plan_time": 0, "orientation_verified": False,
              "join_definition": "Official (split, subject_id) -> photo_id mapping, then exact PNG object key; not biometric verification",
              "training_performed": False, "automatic_labels_assigned": 0}
    output.mkdir()
    save_json(output / "before_snapshot.json", {"created_at": now(), "files": protected_files(output)})
    save_json(output / "plan.json", result)
    save_json(output / "review_queue.json", review)
    write_review_csv(output, review)
    print(json.dumps({k: result[k] for k in ("planned_subjects", "planned_unique_photo_ids", "planned_png_files",
                                           "planned_png_bytes", "all_available_png_bytes")}, indent=2))
    print(f"Review records (union, not all proven errors): {review['pending_records_union']}")
    print("No image GET performed. Review this size/ID plan before running download.")


def write_review_csv(output, review):
    fields = ["source_split", "subject_id", "gender", "metadata_height_cm", "mesh_height_cm",
              "shoulder_breadth_cm", "chest_girth_cm", "waist_girth_cm", "hip_girth_cm", "reasons", "status"]
    with (output / "review_queue.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for record in review["records"]:
            m, meta = record["measurements_original_cm"], record["metadata_original"]
            writer.writerow({"source_split": record["source_split"], "subject_id": record["subject_id"],
                             "gender": meta["gender"], "metadata_height_cm": meta["height_cm"],
                             "mesh_height_cm": m["height"], "shoulder_breadth_cm": m["shoulder-breadth"],
                             "chest_girth_cm": m["chest"], "waist_girth_cm": m["waist"], "hip_girth_cm": m["hip"],
                             "reasons": "; ".join(sorted({r["kind"] for r in record["review_reasons"]})),
                             "status": record["review_status"]})


def validate_plan(output):
    data = read_json(output / "plan.json")
    subjects, maps, _, _, objects, _ = load_source()
    require(len(data["subjects"]) == 20 and len(data["files"]) == 80, "Pilot size must remain bounded")
    selected = {(r["source_split"], r["subject_id"]): r for r in data["subjects"]}
    require(len(selected) == 20 and all(k[0] == "train" for k in selected), "Only 20 distinct train subjects")
    expected = set()
    for key, record in selected.items():
        require(record["metadata_original"] == subjects[key]["metadata_original"], "Metadata changed")
        require(record["measurements_original_cm"] == subjects[key]["measurements_original_cm"], "Measurements changed")
        require(len(record["selected_photo_ids"]) == 2 and len(set(record["selected_photo_ids"])) == 2,
                "Must select two distinct source photo IDs")
        require(set(record["selected_photo_ids"]) <= set(subjects[key]["photo_ids"]), "Mapping is not source-authorized")
        require(record["body_shape_label"] == "unknown" and not record["session_pair_verified"], "Do not invent labels/pairs")
        require(record["front_photo_id"] is None and record["side_photo_id"] is None, "Do not infer views")
        for photo_id in record["selected_photo_ids"]:
            for variant in ("mask", "mask_left"):
                expected.add((key[0], key[1], photo_id, variant))
    seen = set()
    for item in data["files"]:
        identity = (item["source_split"], item["subject_id"], item["photo_id"], item["source_variant"])
        require(identity in expected and identity not in seen, "Unexpected/duplicate planned image")
        seen.add(identity)
        key = f"{identity[0]}/{identity[3]}/{identity[2]}.png"
        require(item["key"] == key and key in objects, "Unknown official object")
        require(item["url"] == f"{BUCKET}/{key}", "Only official anonymous AWS image GET permitted")
        require(item["local_path"] == f"images/{key}", "Unsafe output image path")
        require(item["expected_bytes"] == objects[key], "Image inventory size mismatch")
        require(item["official_view"] == "unknown", "Unverified view must remain unknown")
    require(seen == expected, "Incomplete plan")
    require(data["planned_png_bytes"] == sum(f["expected_bytes"] for f in data["files"]), "Incorrect byte total")
    return data


def image_info(data):
    from PIL import Image
    require(data.startswith(b"\x89PNG\r\n\x1a\n"), "Not a PNG file")
    with Image.open(io.BytesIO(data)) as image:
        image.verify()
    with Image.open(io.BytesIO(data)) as image:
        image.load()
        require(image.width > 0 and image.height > 0, "Empty decoded image")
        colors = image.getcolors(maxcolors=16)
        return {"width": image.width, "height": image.height, "mode": image.mode,
                "pixel_extrema": image.getextrema(),
                "colors_if_at_most_16": colors, "decoded_successfully": True}


def download_one(output, item):
    path = output / item["local_path"]
    receipt_path = output / "receipts" / f"{item['source_split']}_{item['source_variant']}_{item['photo_id']}.json"
    if receipt_path.exists():
        receipt = read_json(receipt_path)
        require(path.is_file() and digest(path) == receipt["sha256"], "Existing pilot image changed")
        require(receipt["key"] == item["key"] and receipt["bytes"] == item["expected_bytes"], "Receipt/plan mismatch")
        return receipt
    require(not path.exists(), "Unreceipted file already exists; do not overwrite")
    request = urllib.request.Request(item["url"], headers={"User-Agent": "FashionAI-BodyM-research-pilot/1.0"})
    with urllib.request.urlopen(request, timeout=45) as response:
        require(response.status == 200 and response.url == item["url"], "Unexpected HTTP status/redirect")
        data = response.read(item["expected_bytes"] + 1)
        require(len(data) == item["expected_bytes"], "GET length disagrees with official inventory")
        require(int(response.headers["Content-Length"]) == len(data), "HTTP length mismatch")
        info = image_info(data)
        receipt = {**item, "downloaded_at": now(), "http_status": response.status,
                   "etag": response.headers.get("ETag"), "last_modified": response.headers.get("Last-Modified"),
                   "bytes": len(data), **info}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
    receipt["sha256"] = digest(path)
    save_json(receipt_path, receipt)
    return receipt


def download(output):
    data = validate_plan(output)
    require(not (output / "download_manifest.json").exists(), "Completed download manifest exists; run verify instead")
    (output / "receipts").mkdir(exist_ok=True)
    print(f"Official AWS pilot only: {len(data['files'])} PNGs, {data['planned_png_bytes']} bytes", flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        receipts = list(pool.map(lambda item: download_one(output, item), data["files"]))
    save_json(output / "download_manifest.json", {"created_at": now(), "files": receipts,
                                                 "bytes": sum(r["bytes"] for r in receipts)})
    print(f"Downloaded and decoded {len(receipts)} original PNGs. No labels or views inferred.")


def variant_comparison(output, files):
    from PIL import Image, ImageChops, ImageOps
    grouped = defaultdict(dict)
    for item in files:
        grouped[(item["source_split"], item["photo_id"])][item["source_variant"]] = item
    result = []
    for (split, photo_id), variants in grouped.items():
        with Image.open(output / variants["mask"]["local_path"]) as first, \
             Image.open(output / variants["mask_left"]["local_path"]) as second:
            a, b = first.convert("RGB"), second.convert("RGB")
            same_size = a.size == b.size
            result.append({"source_split": split, "photo_id": photo_id, "same_size": same_size,
                           "identical_decoded_pixels": same_size and ImageChops.difference(a, b).getbbox() is None,
                           "exact_horizontal_mirror": same_size and
                           ImageChops.difference(ImageOps.mirror(a), b).getbbox() is None,
                           "view_conclusion": "unknown; pixel comparison does not establish view semantics"})
    return result


def measurements_text(record):
    m, meta = record["measurements_original_cm"], record["metadata_original"]
    values = [("Vai (bề ngang)", m["shoulder-breadth"]), ("Ngực (chu vi)", m["chest"]),
              ("Eo (chu vi)", m["waist"]), ("Hông (chu vi)", m["hip"])]
    numbers = "".join(f'<div><span>{label}</span><strong title="{escape(raw)}">{float(raw):.2f} cm</strong></div>'
                      for label, raw in values)
    return f'''<div class="measures">{numbers}</div><p>Chiều cao metadata: {float(meta['height_cm']):.2f} cm ·
      từ mesh: {float(m['height']):.2f} cm · chênh: {abs(float(meta['height_cm'])-float(m['height'])):.2f} cm.
      Gender từ metadata: {escape(meta['gender'])}. Số hiển thị làm tròn; JSON giữ nguyên chuỗi số gốc.</p>'''


def render_html(output, plan_data, manifest, review):
    by_subject = defaultdict(list)
    for item in manifest["files"]:
        by_subject[(item["source_split"], item["subject_id"])].append(item)
    cards = []
    for index, record in enumerate(plan_data["subjects"], 1):
        tiles = []
        for item in by_subject[(record["source_split"], record["subject_id"])]:
            tiles.append(f'''<figure><a href="{escape(item['local_path'])}" target="_blank" rel="noopener">
              <img src="{escape(item['local_path'])}" alt="Silhouette nguồn {escape(item['photo_id'])}, {item['source_variant']}"></a>
              <figcaption><b>{item['source_variant']} · hướng chưa xác minh</b><br>
              photo_id: <code>{escape(item['photo_id'])}</code><br>{item['width']} × {item['height']} px ·
              {item['bytes']} byte · <a href="{escape(item['url'])}">AWS gốc</a></figcaption></figure>''')
        cards.append(f'''<article data-search="{escape(record['subject_id'])} {escape(record['metadata_original']['gender'])}">
          <h2>{index:02d} · train · {escape(record['metadata_original']['gender'])}</h2>
          <p>ID nguồn: <code>{escape(record['subject_id'])}</code></p>{measurements_text(record)}
          <p class="badge">Ghép đúng khóa nguồn · nhãn unknown · chưa xác minh hướng/phiên chụp</p>
          <div class="images">{''.join(tiles)}</div></article>''')
    review_rows = []
    for record in review["records"]:
        m, meta = record["measurements_original_cm"], record["metadata_original"]
        reasons = ", ".join(sorted({r["kind"] for r in record["review_reasons"]}))
        review_rows.append(f'''<tr><td>{record['source_split']}</td><td><code>{escape(record['subject_id'])}</code></td>
          <td>{float(meta['height_cm']):.2f}</td><td>{float(m['height']):.2f}</td><td>{escape(reasons)}</td></tr>''')
    html = '''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
      <title>FashionAI · BodyM · Kiểm tra ghép ảnh–số đo</title><style>
      *{box-sizing:border-box}body{font:16px/1.55 system-ui,sans-serif;background:#f0f4f7;color:#142b40;margin:0}
      main{max-width:1400px;margin:auto;padding:28px}h1{font-size:30px;line-height:1.2}h2{font-size:20px}
      article,header,section{background:white;border:1px solid #ccd9e3;border-radius:12px;padding:22px;margin-bottom:22px}
      .notice{background:#fff2cd;border-left:5px solid #a46900;padding:14px}.badge{color:#805900;font-weight:650}
      .measures{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}.measures div{background:#eaf2f8;padding:12px;border-radius:8px}
      .measures span,.measures strong{display:block}.measures strong{font-size:23px}.images{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
      figure{margin:0;min-width:0;background:#f7f9fb;border:1px solid #d5dfe8;padding:10px;border-radius:8px}
      img{width:100%;height:320px;object-fit:contain;background:#ddd}figcaption{font-size:13px;overflow-wrap:anywhere}
      code{font-size:13px;overflow-wrap:anywhere}a{color:#075ba4}input{padding:12px;width:100%;max-width:500px;font:inherit}
      table{border-collapse:collapse;width:100%;font-size:13px}td,th{text-align:left;padding:8px;border-bottom:1px solid #ddd}
      .scroll{overflow:auto}[hidden]{display:none!important}@media(max-width:850px){.images,.measures{grid-template-columns:repeat(2,1fr)}}
      @media(max-width:450px){.images{grid-template-columns:1fr}main{padding:10px}}
      </style><main><header><h1>BodyM: kiểm tra ghép silhouette với số đo nguồn</h1>
      <p>20 subject train · 40 photo_id nguồn · 80 file PNG (hai thư mục mỗi photo_id). 10 female + 10 male theo metadata.</p>
      <p class="notice">Đây là silhouette từ ảnh người thật, không phải ảnh RGB và không phải ảnh AI sinh.
      <b>Chưa xác minh mask/mask_left là trước/nghiêng.</b> Hai photo_id mỗi người không được coi là một cặp chụp.
      Ghép đúng ID do nhà phát hành cung cấp không chứng minh độc lập danh tính hay số đo chính xác tuyệt đối.</p>
      <p>Vai là bề ngang; ngực/eo/hông là chu vi. Không so sánh trực tiếp bề ngang vai với chu vi hông để gán dáng.
      Không có nhãn 5 dáng được gán, không train. Mọi nhãn giữ <b>unknown</b>.</p>
      <p><a href="plan.json">Kế hoạch + số gốc</a> · <a href="download_manifest.json">URL / SHA256 ảnh</a> ·
      <a href="review_queue.csv">CSV cần rà soát</a> · <a href="REPORT_VI.md">Báo cáo</a> ·
      <a href="../../data_prep/bodym_pilot_v1/PROTOCOL_VI.md">Nguồn, giấy phép và giả thuyết nhãn</a></p>
      <label>Lọc theo subject_id hoặc gender: <input id="search" type="search" placeholder="ID, female, male..."></label>
      <p id="visible-count" aria-live="polite">Đang hiển thị 20 / 20 subject.</p></header>'''
    html += "".join(cards)
    html += f'''<section><h2>Hàng chờ xác minh toàn bộ 2.505 dòng</h2>
      <p>{review['pending_records_union']} bản ghi trong hợp các cờ, không cộng trùng. Đây là danh sách rà soát,
      <b>không phải số lỗi đã xác nhận</b>. Không tự sửa số đo hoặc xóa người có giá trị cực trị.</p>
      <p>{review['cross_split_duplicate_id_count']} ID ở nhiều tập ({review['cross_split_affected_records']} bản ghi);
      {review['height_difference_over_5cm_records']} bản ghi chênh chiều cao &gt;5 cm;
      {review['prepared_statistical_flag_records']} bản ghi có cờ 7 cột đã chuẩn hóa;
      {review['raw_14_statistical_flag_records']} bản ghi có cờ 14 số đo gốc (có giao nhau).</p>
      <div class="scroll"><table><thead><tr><th>Tập</th><th>Subject ID</th><th>Cao metadata (cm)</th>
      <th>Cao mesh (cm)</th><th>Cờ cần xem</th></tr></thead><tbody>{''.join(review_rows)}</tbody></table></div></section>'''
    html += '''<footer><p>Nguồn: <a href="https://registry.opendata.aws/bodym/">BodyM / Amazon / AWS Open Data</a>, truy cập 21/10/2026.
      Nataniel Ruiz và cộng sự, Human Body Measurement Estimation with Adversarial Augmentation, 3DV 2022.
      Khai báo giấy phép: CC BY-NC 4.0; URL license trên nguồn có mâu thuẫn BY/NC, cần xác nhận trước sử dụng thương mại.
      Ảnh gốc giữ nguyên byte; trang này chỉ thu nhỏ khi hiển thị.</p></footer></main><script>
      const search=document.getElementById('search');
      search.addEventListener('input',()=>{let visible=0;
        document.querySelectorAll('article[data-search]').forEach(card=>{
          const query=search.value.trim().toLowerCase();
          const text=card.dataset.search.toLowerCase();
          card.hidden=query==='male'||query==='female' ? text.split(' ').pop()!==query : !text.includes(query);
          if(!card.hidden) visible++;
        });
        document.getElementById('visible-count').textContent=`Đang hiển thị ${visible} / 20 subject.`;
      });</script></html>'''
    with (output / "index.html").open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(html)


def contact_sheet(output, plan_data, files):
    from PIL import Image, ImageDraw
    lookup = {(r["source_split"], r["subject_id"], r["photo_id"], r["source_variant"]): r for r in files}
    # Inspection derivative only; downloaded PNGs are never resized or overwritten.
    sheet = Image.new("RGB", (1000, len(plan_data["subjects"]) * 210), "#edf2f7")
    draw = ImageDraw.Draw(sheet)
    for index, record in enumerate(plan_data["subjects"]):
        for position, (photo_id, variant) in enumerate((p, v) for p in record["selected_photo_ids"] for v in ("mask", "mask_left")):
            item = lookup[(record["source_split"], record["subject_id"], photo_id, variant)]
            with Image.open(output / item["local_path"]) as image:
                thumb = image.convert("RGB")
                thumb.thumbnail((235, 165))
                sheet.paste(thumb, (position * 250 + (250-thumb.width)//2, index*210+25))
            draw.text((position*250+6, index*210+5), f"#{index+1:02d} {variant} | {photo_id[:10]}", fill="black")
    sheet.save(output / "contact_sheet.jpg", quality=90)


def build(output):
    data = validate_plan(output)
    manifest = read_json(output / "download_manifest.json")
    require(len(manifest["files"]) == len(data["files"]), "Incomplete image download")
    review = read_json(output / "review_queue.json")
    require(not (output / "index.html").exists(), "HTML already exists; no overwrite")
    comparisons = variant_comparison(output, manifest["files"])
    save_json(output / "variant_comparison.json", comparisons)
    fields = ["source_split", "subject_id", "photo_id", "source_variant", "local_path", "sha256",
              "shoulder_breadth_cm", "chest_girth_cm", "waist_girth_cm", "hip_girth_cm",
              "official_view", "body_shape_label", "label_verification"]
    records = {(r["source_split"], r["subject_id"]): r for r in data["subjects"]}
    with (output / "linked_images.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for item in manifest["files"]:
            m = records[(item["source_split"], item["subject_id"])]["measurements_original_cm"]
            writer.writerow({**{k: item[k] for k in fields[:6]}, "shoulder_breadth_cm": m["shoulder-breadth"],
                             "chest_girth_cm": m["chest"], "waist_girth_cm": m["waist"], "hip_girth_cm": m["hip"],
                             "official_view": "unknown", "body_shape_label": "unknown", "label_verification": "not_labeled"})
    render_html(output, data, manifest, review)
    require(not (output / "contact_sheet.jpg").exists(), "Inspection sheet already exists")
    contact_sheet(output, data, manifest["files"])
    report = f'''# BodyM: thử nghiệm nối ảnh–số đo

## Kết quả đã thực hiện

- 20 subject train (10 female, 10 male theo metadata), 40 photo_id nguồn, 80 file PNG;
  {manifest['bytes']:,} byte ảnh, không tải toàn bộ ảnh.
- Nối bằng (source_split, subject_id) trong 3 CSV nguồn, photo_id và object key chính xác.
  80 file decode được; provenance HTTP/ETag/Last-Modified/SHA256 trong download_manifest.json.
- Đây là xác minh phép nối khóa do nguồn cung cấp, không phải xác minh sinh trắc độc lập.
- Hướng chụp chính thức và cặp phiên chụp: **chưa xác minh**. Không suy mask=front,
  mask_left=side, không ghép hai dòng cạnh nhau, không điền cột trước/nghiêng của dataset cũ.
- So sánh pixel hai thư mục: {sum(r['identical_decoded_pixels'] for r in comparisons)}/40 giống hệt;
  {sum(r['exact_horizontal_mirror'] for r in comparisons)}/40 là lật ngang chính xác.
  Dù khác nhau cũng không tự chứng minh ý nghĩa hướng chụp; xem variant_comparison.json.
- Mọi nhãn unknown/not_labeled; không áp dụng giả thuyết gán nhãn và không train.
- Chọn mẫu thuận tiện không có cờ nhằm kiểm tra kỹ thuật, không đại diện toàn quần thể,
  không phải dữ liệu đã được con người phê duyệt, không dùng thống kê mẫu để tuyên bố độ chính xác.

## Vấn đề còn chờ xác minh trên toàn bộ dữ liệu

- {review['cross_split_duplicate_id_count']} ID trùng testA/testB, {review['cross_split_affected_records']} hồ sơ khác nhau.
  Cách ly cả hai khi tạo tập đánh giá sau này, không tự gộp hoặc chọn một bản ghi đúng.
- {review['height_difference_over_5cm_records']} hồ sơ có chiều cao metadata khác mesh >5 cm;
  lớn nhất {review['max_height_difference_cm']:.2f} cm. Ngưỡng 5 cm chỉ để rà soát, không phải chuẩn sai số đã xác thực.
- {review['prepared_statistical_flag_records']} hồ sơ có cờ ở 7 cột chuẩn hóa và
  {review['raw_14_statistical_flag_records']} hồ sơ có cờ ở 14 số đo gốc.
  Cờ 1,5 IQR là phần đuôi phân bố; không phải bằng chứng số đo sai.
- Hợp các cờ: **{review['pending_records_union']} hồ sơ / {review['pending_unique_subject_ids']} ID**, có giao nhau giữa loại cờ;
  chưa xác định được bao nhiêu lỗi thực sự. Từng trường hợp và số gốc trong review_queue.json / CSV / HTML.

## Dung lượng, dữ liệu và hướng tiếp theo

Inventory chính thức có {data['all_available_png_objects']:,} object PNG cho 8.978 photo_id,
{data['all_available_png_bytes']:,} byte ({data['all_available_png_bytes']/1e6:.2f} MB thập phân;
{data['all_available_png_bytes']/1024**2:.2f} MiB), chưa tính CSV/HTML/overhead filesystem.
Không coi hai thư mục là 17.956 lần chụp độc lập. Kích thước có thể đổi nếu nguồn cập nhật.

Có thể tiếp tục xây catalog ảnh–số đo bằng ID. Chưa đủ để train classifier 5 nhãn đáng tin:
cần xác nhận hướng/phiên chụp và định nghĩa phép đo với nhà phát hành, rà hồ sơ mâu thuẫn,
thẩm định protocol nhãn và chia theo subject (cách ly ID mơ hồ). Xem PROTOCOL_VI.md của công cụ.
Ảnh public là silhouette; RGB gốc không phát hành theo bài báo. Mục tiêu website vẫn chỉ
nhận ảnh: số đo nguồn chỉ dùng để phát triển/kiểm chứng mục tiêu, không bắt người dùng nhập
chiều cao/cân nặng, không đưa metadata nhãn vào đầu vào classifier. Cần đánh giá độc lập
sự khác biệt giữa silhouette A-pose và ảnh RGB mặc quần áo đời thường.

## Nguồn, giấy phép

- [AWS BodyM](https://registry.opendata.aws/bodym/) (truy cập 21/10/2026).
- [Trang tác giả](https://adversarialbodysim.github.io/).
- [Bài báo gốc](https://adversarialbodysim.github.io/files/paper.pdf), mục 4, bảng 1.
- [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).

Ghi công BodyM/Amazon và Nataniel Ruiz cùng các đồng tác giả; kèm nguồn, giấy phép, ngày
truy cập và ghi rõ biến đổi (chỉ tạo bảng nối/trang hiển thị, giữ nguyên byte ảnh tải).
Nguồn ghi Non Commercial nhưng URL legalcode lại là BY 4.0: chưa giải quyết mâu thuẫn.
Dùng hạn chế NC cho thử nghiệm nghiên cứu phi thương mại; cần nhà phát hành xác nhận
quyền trước dùng thương mại, kể cả triển khai sản phẩm/model từ dữ liệu. Giấy phép không
tự giải quyết mọi quyền riêng tư/hình ảnh. Không công bố danh tính thật, không suy thông tin sức khỏe.

Không chỉnh sửa bất kỳ file cũ nào. Xem verification.json cho đối chiếu checksum toàn bộ
file dự án sẵn có (bỏ qua dependency/cache); không thay model, API hoặc CSDL.
'''
    with (output / "REPORT_VI.md").open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(report)
    print(f"Offline HTML: {output / 'index.html'}")


def verify(output):
    from html.parser import HTMLParser
    data = validate_plan(output)
    manifest = read_json(output / "download_manifest.json")
    expected = {r["key"]: r for r in data["files"]}
    require(len(manifest["files"]) == 80, "Missing downloads")
    require({r["key"] for r in manifest["files"]} == set(expected), "Image manifest key mismatch")
    for item in manifest["files"]:
        require(all(item[k] == expected[item["key"]][k] for k in expected[item["key"]]), "Provenance mismatch")
        path = output / item["local_path"]
        require(digest(path) == item["sha256"], "Downloaded PNG checksum mismatch")
        require(path.stat().st_size == item["expected_bytes"], "PNG size mismatch")
        info = image_info(path.read_bytes())
        require(info["width"] == item["width"] and info["height"] == item["height"], "Decoded size mismatch")
    _, joined = read_csv(output / "linked_images.csv")
    require(len(joined) == 80, "Incorrect linked table size")
    records = {(r["source_split"], r["subject_id"]): r for r in data["subjects"]}
    require(len({(r['source_split'], r['subject_id'], r['photo_id'], r['source_variant']) for r in joined}) == 80,
            "Duplicate linked rows")
    for row in joined:
        record = records[(row["source_split"], row["subject_id"])]
        require(row["photo_id"] in record["selected_photo_ids"], "Incorrect subject/photo link")
        require(row["source_variant"] in ("mask", "mask_left"), "Unknown directory variant")
        item = expected[f"{row['source_split']}/{row['source_variant']}/{row['photo_id']}.png"]
        require(row["local_path"] == item["local_path"], "Incorrect linked image path")
        for column, raw_name in (("shoulder_breadth_cm", "shoulder-breadth"), ("chest_girth_cm", "chest"),
                                 ("waist_girth_cm", "waist"), ("hip_girth_cm", "hip")):
            require(row[column] == record["measurements_original_cm"][raw_name], "Measurement precision/link changed")
        require(row["body_shape_label"] == "unknown" and row["label_verification"] == "not_labeled", "Unexpected shape label")
        require(row["official_view"] == "unknown", "Unverified view assigned")
        require(row["sha256"] == digest(output / row["local_path"]), "Linked image hash mismatch")
    class Links(HTMLParser):
        def __init__(self):
            super().__init__()
            self.links, self.images, self.articles = [], [], 0
        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "a" and "href" in attrs:
                self.links.append(attrs["href"])
            if tag == "img":
                self.images.append(attrs.get("src", ""))
            if tag == "article":
                self.articles += 1
    parsed = Links()
    parsed.feed((output / "index.html").read_text(encoding="utf-8"))
    require(len(parsed.images) == 80 and parsed.articles == 20, "Incomplete HTML gallery")
    require(len(set(parsed.images)) == 80, "Duplicate/missing HTML images")
    for link in parsed.links + parsed.images:
        if not urllib.parse.urlsplit(link).scheme:
            require((output / link).is_file(), f"Broken local HTML link: {link}")
    snapshot = read_json(output / "before_snapshot.json")["files"]
    changed = [name for name, sha in snapshot.items() if not (PROJECT / name).is_file() or digest(PROJECT / name) != sha]
    require(not changed, f"Existing project files changed: {changed[:10]}")
    report = {"verified_at": now(), "matched_subjects": 20, "matched_source_photo_ids": 40,
              "matched_original_png_files": len(joined), "official_view_verified": False,
              "session_pair_verified": False, "all_png_hash_size_and_decode_checks_passed": True,
              "all_linked_measurement_strings_match_raw_sources_exactly": True,
              "html_local_links_ok": True, "html_image_count": len(parsed.images),
              "protected_existing_files_checked": len(snapshot), "changed_existing_files": changed,
              "labels_assigned": 0, "training_performed": False, "network_access_during_verification": False}
    # Read-only on repeated verification; never overwrite the recorded verification.
    if not (output / "verification.json").exists():
        save_json(output / "verification.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("plan", "download", "build", "verify"))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    args = parser.parse_args()
    {"plan": plan, "download": download, "build": build, "verify": verify}[args.command](output_path(args.output))


if __name__ == "__main__":
    main()
