"""Audit official BodyM CSVs and the supplied converter's output, without edits.

No generated measurements, labels, image joins, inference, or training. Uses the
standard library; all data findings come from downloaded source records.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics

BASE = Path(__file__).resolve().parents[2]
DEFAULT_ROOT = BASE / "datasets/body_shape_measurements"
MEASURES = {"shoulder_breadth_cm": "shoulder-breadth", "chest_girth_cm": "chest",
            "waist_girth_cm": "waist", "hip_girth_cm": "hip"}
NUMERIC = ("height_cm", "weight_kg", *MEASURES, "whr")
SPLITS = {"train": "train", "testa": "testA", "testb": "testB"}


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b""):
            value.update(chunk)
    return value.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
        return reader.fieldnames, rows


def number(raw):
    try:
        value = float(raw)
        return value if math.isfinite(value) else None
    except (ValueError, TypeError):
        return None


def quantile(values, proportion):
    index = (len(values)-1)*proportion
    low = math.floor(index)
    high = math.ceil(index)
    return values[low] + (values[high]-values[low])*(index-low)


def numeric_audit(rows, columns, *, identity=("source_split", "subject_id")):
    stats, flags = {}, []
    for column in columns:
        values = sorted(number(row[column]) for row in rows if number(row[column]) is not None)
        missing = sum(row[column] in (None, "") for row in rows)
        invalid = sum(row[column] not in (None, "") and number(row[column]) is None for row in rows)
        nonpositive = sum(value <= 0 for value in values)
        item = {"missing": missing, "non_numeric_or_nonfinite": invalid, "nonpositive": nonpositive}
        if values:
            q1, q3 = quantile(values, .25), quantile(values, .75)
            low, high = q1-1.5*(q3-q1), q3+1.5*(q3-q1)
            item.update({"min": values[0], "max": values[-1], "median": statistics.median(values),
                         "q1": q1, "q3": q3, "iqr_screen_lower": low, "iqr_screen_upper": high})
            outliers = 0
            for row in rows:
                value = number(row[column])
                reasons = []
                if value is not None and value <= 0:
                    reasons.append("nonpositive")
                if value is not None and (value < low or value > high):
                    reasons.append("outside_1_5_IQR_not_a_proven_error")
                    outliers += 1
                if value is None:
                    reasons.append("missing_or_invalid")
                if reasons:
                    flags.append({**{k: row[k] for k in identity}, "column": column,
                                  "original_value": row[column], "reasons": reasons})
            item["statistical_tail_values"] = outliers
        stats[column] = item
    return stats, flags


def require_unique(rows, column, name):
    counts = Counter(row[column] for row in rows)
    duplicates = {key: n for key, n in counts.items() if n > 1 or not key}
    if duplicates:
        raise ValueError(f"Ambiguous/blank keys in {name}: {duplicates}")
    return {row[column]: row for row in rows}


def audit(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    if not root.is_relative_to(BASE) or not output.is_relative_to(root) or output.is_relative_to(root/"bodym_raw"):
        raise ValueError("Read/write paths must stay in the dedicated ai-service dataset, outside bodym_raw.")
    if output.exists():
        raise ValueError("Audit output already exists; choose a new directory.")
    source = read_json(root/"source_manifest.json")
    before = read_json(root/"before_snapshot.json")["files"]
    changed = [p for p, expected in before.items() if digest(BASE/p) != expected]
    if changed:
        raise ValueError(f"Protected inputs changed: {changed}")
    for entry in source["files"]:
        if digest(root/"bodym_raw"/entry["key"]) != entry["sha256"]:
            raise ValueError(f"Raw CSV changed since official GET: {entry['key']}")
    prepared_path = root/"bodym_measurements_real.csv"
    fields, prepared = read_csv(prepared_path)
    require_unique([{**row, "key": row["source_split"]+"/"+row["subject_id"]} for row in prepared], "key", "prepared split/subject")
    stats, flags = numeric_audit(prepared, NUMERIC)
    raw_rows, splits, mismatch, height_differences = [], {}, [], []
    subject_splits, photos = defaultdict(list), defaultdict(list)
    all_mapping = []
    for row in prepared:
        subject_splits[row["subject_id"]].append(row)
        if row["body_shape_label"] != "unknown" or row["label_verification"] != "not_labeled" or row["image_front_path"] or row["image_side_path"]:
            raise ValueError("Unexpected label/image assignment in prepared output.")
    raw_fields = None
    for split, folder in SPLITS.items():
        meta_fields, meta = read_csv(root/"bodym_raw"/folder/"hwg_metadata.csv")
        measurement_fields, measurements = read_csv(root/"bodym_raw"/folder/"measurements.csv")
        mapping_fields, mapping = read_csv(root/"bodym_raw"/folder/"subject_to_photo_map.csv")
        metas = require_unique(meta, "subject_id", folder+" metadata")
        measures = require_unique(measurements, "subject_id", folder+" measurements")
        require_unique(mapping, "photo_id", folder+" photo map")
        raw_fields = [key for key in measurement_fields if key != "subject_id"]
        if set(metas) != set(measures):
            raise ValueError("Metadata/measurement IDs are not one-to-one in "+folder)
        current = [r for r in prepared if r["source_split"] == split]
        if {r["subject_id"] for r in current} != set(metas):
            raise ValueError("Converter dropped or added subjects in "+folder)
        for row in current:
            sid = row["subject_id"]
            for target, column in {"height_cm": "height_cm", "weight_kg": "weight_kg", **MEASURES}.items():
                raw_value = metas[sid][column] if target in ("height_cm", "weight_kg") else measures[sid][column]
                if number(raw_value) is None or number(row[target]) is None or abs(float(raw_value)-float(row[target])) > .005001:
                    mismatch.append({"source_split": split, "subject_id": sid, "column": target, "raw": raw_value, "prepared": row[target]})
            if row["gender"] != metas[sid]["gender"]:
                mismatch.append({"source_split": split, "subject_id": sid, "column": "gender"})
            ratio = float(row["waist_girth_cm"])/float(row["hip_girth_cm"])
            if abs(ratio-float(row["whr"])) > .000050001:
                mismatch.append({"source_split": split, "subject_id": sid, "column": "whr"})
            delta = abs(float(metas[sid]["height_cm"])-float(measures[sid]["height"]))
            height_differences.append({"source_split": split, "subject_id": sid, "metadata_height_cm": metas[sid]["height_cm"],
                                       "mesh_height_cm": measures[sid]["height"], "absolute_difference_cm": delta})
        raw_rows.extend({**row, "source_split": split} for row in measurements)
        mapped_subjects = {m["subject_id"] for m in mapping}
        if mapped_subjects != set(metas):
            raise ValueError("Photo map subject keys do not fully match metadata: "+folder)
        for m in mapping:
            photos[m["photo_id"]].append({"source_split": split, "subject_id": m["subject_id"]})
            all_mapping.append({**m, "source_folder": folder})
        counts = Counter(m["subject_id"] for m in mapping)
        splits[split] = {"metadata_rows": len(meta), "measurement_rows": len(measurements), "prepared_rows": len(current),
                         "metadata_columns": meta_fields, "measurement_columns": measurement_fields, "map_columns": mapping_fields,
                         "mapping_rows": len(mapping), "mapping_unique_subjects": len(mapped_subjects),
                         "photos_per_subject_min": min(counts.values()), "photos_per_subject_max": max(counts.values()),
                         "gender_counts": dict(Counter(r["gender"] for r in current)),
                         "missing_prepared_numeric": {column: sum(not r[column] for r in current) for column in NUMERIC}}
    if mismatch:
        raise ValueError("Prepared/source reconciliation mismatch: "+json.dumps(mismatch[:5]))
    raw_stats, raw_flags = numeric_audit(raw_rows, raw_fields)
    cross_subjects = [{"subject_id": sid, "rows": rows, "action": "quarantine_before_person_independent_evaluation_no_merge_no_delete"}
                      for sid, rows in subject_splits.items() if len(rows) > 1]
    repeated_photos = {photo_id: entries for photo_id, entries in photos.items() if len(entries) > 1}
    inventory = read_json(root/"silhouette_inventory.json")
    indexed = {entry["prefix"]: {Path(obj["key"]).stem: obj for obj in entry["objects"]} for entry in inventory["prefixes"]}
    resolved, unresolved = [], []
    for folder in ("train", "testA", "testB"):
        expected = {r["photo_id"] for r in all_mapping if r["source_folder"] == folder}
        for subfolder in ("mask", "mask_left"):
            prefix = folder+"/"+subfolder+"/"
            found = indexed[prefix]
            absent = sorted(expected-set(found))
            extra = sorted(set(found)-expected)
            resolved.append({"prefix": prefix, "mapped_photo_ids": len(expected), "objects": len(found),
                             "exact_stem_matches": len(expected & set(found)), "missing": len(absent), "extra": len(extra),
                             "bytes": sum(i["bytes"] for i in found.values())})
            unresolved.extend({"prefix": prefix, "photo_id": photo_id} for photo_id in absent)
    summary = {"created_at": datetime.now(timezone.utc).isoformat(), "source": source["bucket"],
               "raw_csv_count": len(source["files"]), "raw_csvs_exactly_match_official_download_manifest": True,
               "prepared_rows": len(prepared), "unique_subject_ids": len(subject_splits), "unique_split_subject_keys": len(prepared),
               "source_to_output_value_mismatches": len(mismatch), "output_columns": fields, "splits": splits,
               "gender_counts": dict(Counter(r["gender"] for r in prepared)), "numeric_statistics": stats,
               "raw_14_measurement_statistics": raw_stats,
               "missing_output_numeric_cells": sum(v["missing"] for v in stats.values()),
               "invalid_output_numeric_cells": sum(v["non_numeric_or_nonfinite"]+v["nonpositive"] for v in stats.values()),
               "statistical_flag_cells": len(flags), "statistical_flag_rows": len({(r["source_split"],r["subject_id"]) for r in flags}),
               "statistical_flag_method": "1.5 IQR pooled across source population; triage only, not a physiological validity rule or an exclusion decision",
               "cross_split_subject_ids": cross_subjects, "cross_split_subject_id_count": len(cross_subjects),
               "metadata_mesh_height_comparison": {"median_absolute_difference_cm": statistics.median(r["absolute_difference_cm"] for r in height_differences),
                    "max_absolute_difference_cm": max(r["absolute_difference_cm"] for r in height_differences),
                    "over_5cm_rows": sum(r["absolute_difference_cm"]>5 for r in height_differences),
                    "interpretation": "metadata and mesh-derived height disagree; large gaps may indicate protocol or source data problems and need publisher review; never overwrite either"},
               "mapping": {"rows": len(all_mapping), "globally_unique_photo_ids": len(photos), "cross_split_repeated_photo_ids": repeated_photos,
                    "subject_photo_relation": "one_subject_to_many_photos; not an ordered front_side_pair",
                    "object_key_resolution": resolved, "unresolved_photo_ids": unresolved,
                    "view_column_available": False, "front_side_assignment_verified": False, "images_downloaded": 0,
                    "prepared_image_columns_filled": 0, "warning": "Do not treat mask and mask_left as front and side, or neighboring photo rows as paired views without publisher documentation."},
               "body_shape_label_counts": dict(Counter(r["body_shape_label"] for r in prepared)),
               "label_verification_counts": dict(Counter(r["label_verification"] for r in prepared)),
               "protected_model_run_and_user_kit_unchanged": True, "training_performed": False,
               "ready_for_five_shape_image_training": False, "license_declared": source["license_declared"],
               "license_link_mismatch_note": source["license_link_mismatch_note"], "prepared_csv_sha256": digest(prepared_path)}
    output.mkdir(parents=True)
    for name, data in (("analysis.json", summary), ("measurement_flags.json", {"prepared": flags, "raw_14_measurements": raw_flags,
                        "height_disagreements_over_5cm": [r for r in height_differences if r["absolute_difference_cm"]>5],
                        "note": "Screening candidates only, no records edited, dropped, imputed, or relabeled."})):
        with (output/name).open("x", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
    lines = ["# BodyM — kiểm tra dữ liệu số đo người thật", "",
             f"Đã chạy bộ công cụ gốc: download --dry-run, download, prepare. Kết quả {len(prepared)} dòng, {len(subject_splits)} subject_id khác nhau.",
             "Nguồn gốc: tải trực tiếp, không xác thực tài khoản, từ bucket amazon-bodym trên AWS; 6 CSV gốc được so lại byte với GET chính thức, thêm 3 CSV mapping nguyên gốc. Xem ../source_manifest.json để kiểm tra URL, HTTP, thời điểm, ETag và SHA256.",
             "Theo tác giả, số đo được tính từ mesh khớp bản quét 3D của người thật, không phải số đo bịa, nhãn dự đoán hoặc cơ thể AI sinh. Đây không phải xác nhận rằng mọi số đo đều không có sai số.", "",
             "| Phân tập | Metadata | Số đo | Dòng chuẩn hóa | Mapping ảnh |", "|---|---:|---:|---:|---:|"]
    lines += [f"| {key} | {v['metadata_rows']} | {v['measurement_rows']} | {v['prepared_rows']} | {v['mapping_rows']} |" for key,v in splits.items()]
    lines += ["", "## Các cột trong bảng chuẩn hóa", "",
              "- dataset, source_split, subject_id: nguồn, phân tập gốc và ID (phải dùng khóa ghép split + subject_id).",
              "- height_cm, weight_kg, gender: thông tin metadata gốc; không suy từ ảnh.",
              "- shoulder_breadth_cm: bề ngang vai; chest_girth_cm, waist_girth_cm, hip_girth_cm: chu vi ngực/eo/hông, đơn vị cm.",
              "- whr: eo/hông tính từ hai giá trị đã làm tròn, không phải số đo mới hoặc nhãn dáng người.",
              "- image_front_path, image_side_path: để trống; body_shape_label=unknown, label_verification=not_labeled cho mọi dòng.",
              "- measurement_source, license: thông tin nguồn và giấy phép khai báo.",
              "Bảng chuẩn hóa giữ 4 số đo mục tiêu, chiều cao/cân nặng; 14 số đo đầy đủ và độ chính xác ban đầu vẫn giữ trong measurements.csv. Chỉ làm tròn số đo chuẩn hóa đến 2 chữ số, WHR 4 chữ số, không bù thiếu hoặc suy số đo mới.", "",
              "## Số đo thiếu và giá trị cần rà soát", "",
              f"Ô số thiếu trong 7 cột số chuẩn hóa: {summary['missing_output_numeric_cells']}; không hữu hạn/không phải số/không dương: {summary['invalid_output_numeric_cells']}. Sai khác khi đối chiếu nguồn trong mức làm tròn: {len(mismatch)}.",
              "| Cột | Nhỏ nhất | Lớn nhất | Số ô ngoài 1,5 IQR |", "|---|---:|---:|---:|"]
    lines += [f"| {key} | {v['min']:.4f} | {v['max']:.4f} | {v['statistical_tail_values']} |" for key,v in stats.items()]
    lines += ["", f"Có {len(flags)} ô trên {summary['statistical_flag_rows']} dòng nằm trong danh sách rà soát thống kê. 1,5 IQR chỉ tìm giá trị đuôi phân bố, không chứng minh số đo sai; không loại ai hoặc sửa số đo. Xem measurement_flags.json.",
              f"Toàn bộ 14 số đo gốc: thiếu {sum(v['missing'] for v in raw_stats.values())} ô; không phải số/không hữu hạn {sum(v['non_numeric_or_nonfinite'] for v in raw_stats.values())}; không dương {sum(v['nonpositive'] for v in raw_stats.values())}.",
              f"Có {summary['metadata_mesh_height_comparison']['over_5cm_rows']} dòng chênh >5 cm giữa chiều cao metadata và chiều cao từ mesh; lớn nhất {summary['metadata_mesh_height_comparison']['max_absolute_difference_cm']:.2f} cm. Chênh lệch lớn cần rà phương pháp và hồ sơ nguồn, không mặc định là khác biệt bình thường. Không tự chọn giá trị đúng hoặc ghi đè; measurement_flags.json liệt kê từng trường hợp.", "",
              "## ID trùng giữa các tập", "",
              f"Có {len(cross_subjects)} subject_id xuất hiện ở nhiều phân tập với bản ghi khác nhau. Không khẳng định đây là cùng người hay lỗi ID nếu chưa có tài liệu nguồn. Tiếp tục giữ nguyên dữ liệu, cách ly nhóm trước khi tuyên bố đánh giá độc lập theo người."]
    lines += ["- "+entry["subject_id"]+": "+", ".join(r["source_split"] for r in entry["rows"])+"; số đo khác nhau, chi tiết trong analysis.json." for entry in cross_subjects]
    lines += ["", "## Mapping và silhouette", "",
              "Ba subject_to_photo_map.csv có đúng hai cột subject_id, photo_id. Khóa trong từng split khớp metadata/số đo, photo_id duy nhất trong từng split; cùng người có nhiều ảnh. Không ghép theo số thứ tự hoặc giả sử hai dòng cạnh nhau là trước/nghiêng.",
              "Đã đối chiếu photo_id với tên object trong các prefix sau chỉ bằng ListObjectsV2 (không tải ảnh):", "",
              "| Prefix | Photo ID khớp đúng stem | Object | Thiếu | Dung lượng byte |", "|---|---:|---:|---:|---:|"]
    lines += [f"| {r['prefix']} | {r['exact_stem_matches']} | {r['objects']} | {r['missing']} | {r['bytes']} |" for r in resolved]
    lines += ["", "**Chưa xác nhận hướng chụp hoặc cặp ảnh trước/nghiêng.** Không được suy mask=front, mask_left=side từ tên thư mục. Chưa tải ảnh, chưa điền hai cột đường dẫn, chưa tạo bảng ghép ảnh–số đo.",
              "Cách tải về sau: dùng object key chính xác đã liệt kê (s3://amazon-bodym/<split>/<prefix>/<photo_id>.png hoặc HTTPS object URL), kiểm tra checksum/kích thước/decode; không dùng URL đoán. CLI chính thức: aws s3 cp <S3_URI_đã_xác_minh> <file_local> --no-sign-request. Không chạy tải ảnh trong bước này.",
              "Bước ghép sau: (1) xác minh tài liệu hướng chụp với nhà phát hành, (2) khóa split/subject/photo/session và cách ly ID mâu thuẫn, (3) tải số ảnh nhỏ có danh sách key/checksum cụ thể, (4) rà hướng chụp/chất lượng độc lập, (5) chỉ nối bằng mapping đã xác minh và lưu provenance. Không ghép BodyM với ảnh Roboflow.", "",
              "## Giấy phép và giới hạn trước khi gán nhãn", "",
              "Registry AWS và trang tác giả ghi Attribution-Non Commercial 4.0, nhưng URL lại trỏ /licenses/by/4.0/legalcode. Bảng giữ khai báo CC BY-NC 4.0 theo bộ công cụ; áp dụng hạn chế phi thương mại thận trọng và cần nhà phát hành làm rõ trước khi dùng rộng hơn. Không coi URL CC BY là bằng chứng được phép thương mại.",
              "Nguồn thật không tự tạo ra nhãn 5 dáng thật. Chưa có protocol gán nhãn được thẩm định. Bề ngang vai và chu vi hông là hai loại phép đo; không dùng tỷ lệ chúng như thể cùng loại đại lượng để suy nhãn.",
              "Silhouette và mesh có nguồn từ người thật, nhưng việc chuyển sang một ảnh RGB người dùng tải lên vẫn cần đánh giá riêng. Không train lúc này; model/weights/backend/frontend/CSDL không thay đổi.", "",
              "## Nguồn", "",
              "- https://registry.opendata.aws/bodym/", "- https://adversarialbodysim.github.io/",
              "- ../source_manifest.json (URL/checksum từng CSV tải thật)", "- ../silhouette_inventory.json (tên object/dung lượng, không phải ảnh đã tải)", ""]
    with (output/"REPORT_VI.md").open("x", encoding="utf-8") as stream:
        stream.write("\n".join(lines))
    return {"report": str(output/"REPORT_VI.md"), **{key: summary[key] for key in
            ("prepared_rows", "unique_subject_ids", "missing_output_numeric_cells", "invalid_output_numeric_cells",
             "statistical_flag_cells", "statistical_flag_rows", "cross_split_subject_id_count")}}


def main():
    parser = argparse.ArgumentParser(description="Read-only BodyM data audit, separate reports only")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = audit(args.root, args.output or args.root/"audit_v1")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
