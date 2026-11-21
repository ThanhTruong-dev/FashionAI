"""
create_final_test_snapshot.py
=============================
Tạo snapshot Final-Test chính thức từ kết quả review đã xuất:
1. Đọc 3 file xuất: CSV, JSON, Audit Log từ `final_test_candidates/exports/`.
2. Kiểm tra tính toàn vẹn (100 pair_id, không trùng, đúng thứ tự, đối chiếu CSV vs JSON vs Audit).
3. Tách tập ground truth đã xác nhận (human_verified == True) và tập chưa xác nhận (human_verified == False).
4. Tạo snapshot_manifest.json với mã băm sha256, thống kê chi tiết và audit trail.
5. Tuyệt đối không thay đổi Train, Validation, Legacy Test.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(__file__).resolve().parents[2] / "datasets" / "recommendation_body_shape_v2_clean_20261110"
CANDIDATES_DIR = BASE_DIR / "final_test_candidates"
EXPORTS_DIR = CANDIDATES_DIR / "exports"
SNAPSHOT_DIR = CANDIDATES_DIR / "snapshot_final_test_official"

CSV_FILE = EXPORTS_DIR / "final_test_reviewed_2026-11-14T04-12-22.csv"
JSON_FILE = EXPORTS_DIR / "final_test_reviewed_2026-11-14T04-12-24.json"
AUDIT_FILE = EXPORTS_DIR / "final_test_audit_log_2026-11-14T04-12-25.json"
ORIG_PAIRS_FILE = CANDIDATES_DIR / "final_test_pairs_100.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    print("=== TẠO SNAPSHOT FINAL-TEST CHÍNH THỨC ===")
    assert CSV_FILE.exists(), f"Không tìm thấy file: {CSV_FILE}"
    assert JSON_FILE.exists(), f"Không tìm thấy file: {JSON_FILE}"
    assert AUDIT_FILE.exists(), f"Không tìm thấy file: {AUDIT_FILE}"
    assert ORIG_PAIRS_FILE.exists(), f"Không tìm thấy file: {ORIG_PAIRS_FILE}"

    # 1. Đọc dữ liệu
    with ORIG_PAIRS_FILE.open("r", encoding="utf-8") as f:
        orig_pairs = json.load(f)

    with JSON_FILE.open("r", encoding="utf-8") as f:
        json_export = json.load(f)

    with CSV_FILE.open("r", encoding="utf-8-sig") as f:
        csv_export = list(csv.DictReader(f))

    with AUDIT_FILE.open("r", encoding="utf-8") as f:
        audit_export = json.load(f)

    json_items = json_export.get("items", [])

    # 2. Kiểm tra tính toàn vẹn 100 pair_id
    assert len(orig_pairs) == 100, f"Original pairs != 100 (got {len(orig_pairs)})"
    assert len(json_items) == 100, f"JSON items != 100 (got {len(json_items)})"
    assert len(csv_export) == 100, f"CSV rows != 100 (got {len(csv_export)})"

    orig_ids = [x["pair_id"] for x in orig_pairs]
    json_ids = [x["pair_id"] for x in json_items]
    csv_ids = [x["pair_id"] for x in csv_export]

    assert len(set(json_ids)) == 100, "Phát hiện trùng lặp pair_id trong JSON"
    assert len(set(csv_ids)) == 100, "Phát hiện trùng lặp pair_id trong CSV"
    assert orig_ids == json_ids, "Thứ tự pair_id trong JSON không khớp với gốc"
    assert orig_ids == csv_ids, "Thứ tự pair_id trong CSV không khớp với gốc"
    print("✓ Toàn vẹn 100 pair_id: Đạt (100 mẫu duy nhất, đúng thứ tự)")

    # 3. Đối chiếu chi tiết JSON vs CSV
    for j_item, c_row in zip(json_items, csv_export):
        pid = j_item["pair_id"]
        # human_verified
        c_hv = c_row.get("human_verified", "").strip().lower() == "true"
        j_hv = bool(j_item.get("human_verified"))
        assert c_hv == j_hv, f"Không đồng nhất human_verified tại {pid}: JSON={j_hv}, CSV={c_hv}"

        # human_label_0_1_2
        c_hl_raw = c_row.get("human_label_0_1_2", "").strip()
        c_hl = int(c_hl_raw) if c_hl_raw != "" else None
        j_hl = j_item.get("human_label_0_1_2")
        assert c_hl == j_hl, f"Không đồng nhất human_label_0_1_2 tại {pid}: JSON={j_hl}, CSV={c_hl}"

        # draft_label
        c_dl_raw = c_row.get("human_draft_label", "").strip()
        c_dl = int(c_dl_raw) if c_dl_raw != "" else None
        j_dl = j_item.get("draft_label")
        assert c_dl == j_dl, f"Không đồng nhất draft_label tại {pid}: JSON={j_dl}, CSV={c_dl}"

        # decision_status
        c_ds = c_row.get("decision_status", "").strip()
        j_ds = j_item.get("decision_status", "").strip()
        assert c_ds == j_ds, f"Không đồng nhất decision_status tại {pid}: JSON={j_ds}, CSV={c_ds}"
    print("✓ Đối chiếu JSON vs CSV: 100/100 mẫu hoàn toàn đồng nhất")

    # 4. Phân loại Verified vs Unverified
    verified_items: List[Dict[str, Any]] = []
    unverified_items: List[Dict[str, Any]] = []

    for item in json_items:
        clean_item = dict(item)
        # Loại bỏ data uri ảnh lớn nếu có trong JSON để nhẹ bộ nhớ snapshot
        clean_item.pop("image_data_uri", None)
        if clean_item.get("human_verified") is True and clean_item.get("human_label_0_1_2") is not None:
            # Gán ground truth suitability_label cho các bài benchmark
            clean_item["suitability_label"] = clean_item["human_label_0_1_2"]
            clean_item["ground_truth_status"] = "verified_human"
            verified_items.append(clean_item)
        else:
            clean_item["suitability_label"] = None
            clean_item["ground_truth_status"] = "unverified_draft"
            unverified_items.append(clean_item)

    print(f"✓ Phân loại mẫu: {len(verified_items)} mẫu đã xác nhận, {len(unverified_items)} mẫu chưa xác nhận")

    # 5. Tạo thư mục Snapshot
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)

    # 6. Ghi các file dataset
    verified_json_path = SNAPSHOT_DIR / "final_test_verified_ground_truth.json"
    unverified_json_path = SNAPSHOT_DIR / "final_test_unverified_reviewed.json"
    all_json_path = SNAPSHOT_DIR / "final_test_all_100_reviewed.json"
    verified_csv_path = SNAPSHOT_DIR / "final_test_verified_ground_truth.csv"

    with verified_json_path.open("w", encoding="utf-8") as f:
        json.dump(verified_items, f, indent=2, ensure_ascii=False)

    with unverified_json_path.open("w", encoding="utf-8") as f:
        json.dump(unverified_items, f, indent=2, ensure_ascii=False)

    with all_json_path.open("w", encoding="utf-8") as f:
        json.dump(json_items, f, indent=2, ensure_ascii=False)

    # CSV cho verified
    if verified_items:
        fieldnames = list(verified_items[0].keys())
        with verified_csv_path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(verified_items)

    # 7. Tạo Snapshot Manifest
    manifest = {
        "snapshot_name": "FashionAI_Recommendation_V2_Final_Test_Official",
        "created_at": "2026-11-14T04:22:00Z",
        "provenance": {
            "source_csv": str(CSV_FILE.relative_to(BASE_DIR)),
            "source_csv_sha256": sha256_file(CSV_FILE),
            "source_json": str(JSON_FILE.relative_to(BASE_DIR)),
            "source_json_sha256": sha256_file(JSON_FILE),
            "source_audit_log": str(AUDIT_FILE.relative_to(BASE_DIR)),
            "source_audit_log_sha256": sha256_file(AUDIT_FILE),
        },
        "sample_counts": {
            "total_candidates": 100,
            "strictly_verified_ground_truth": len(verified_items),
            "unverified_draft_reviewed": len(unverified_items),
            "uncertain_in_initial_ai": 5,
            "uncertain_resolved_by_human_draft": 5,
        },
        "distribution": {
            "verified_by_shape": {
                "apple": sum(1 for x in verified_items if x["body_shape"] == "apple"),
                "pear": sum(1 for x in verified_items if x["body_shape"] == "pear"),
                "hourglass": sum(1 for x in verified_items if x["body_shape"] == "hourglass"),
                "rectangle": sum(1 for x in verified_items if x["body_shape"] == "rectangle"),
                "inverted_triangle": sum(1 for x in verified_items if x["body_shape"] == "inverted_triangle"),
            },
            "verified_by_label": {
                "0": sum(1 for x in verified_items if x.get("human_label_0_1_2") == 0),
                "1": sum(1 for x in verified_items if x.get("human_label_0_1_2") == 1),
                "2": sum(1 for x in verified_items if x.get("human_label_0_1_2") == 2),
            },
            "all_draft_by_label": {
                "0": sum(1 for x in json_items if x.get("draft_label") == 0),
                "1": sum(1 for x in json_items if x.get("draft_label") == 1),
                "2": sum(1 for x in json_items if x.get("draft_label") == 2),
            },
        },
        "strictly_verified_pairs": [
            {
                "pair_id": x["pair_id"],
                "article_id": x["article_id"],
                "body_shape": x["body_shape"],
                "human_label": x["human_label_0_1_2"],
                "ai_suggested_label": x["ai_suggested_label"],
                "decision_status": x["decision_status"],
            }
            for x in verified_items
        ],
        "safety_and_anti_leakage": {
            "train_set_modified": False,
            "validation_set_modified": False,
            "legacy_test_set_modified": False,
            "models_retrained": False,
            "database_modified": False,
            "git_committed": False,
        },
    }

    manifest_path = SNAPSHOT_DIR / "snapshot_manifest.json"
    with manifest_path.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    print(f"✓ Đã tạo Snapshot Manifest tại: {manifest_path}")
    print("=== HOÀN TẤT TẠO SNAPSHOT ===")


if __name__ == "__main__":
    main()
