"""
sync_final_test_and_benchmark.py
================================
1. Xác minh bằng chứng audit log cho 95 mẫu accepted và 5 mẫu corrected.
2. Đồng bộ human_label_0_1_2 và human_verified=True cho đúng 100 mẫu.
3. Tạo snapshot Final-Test chính thức V2 (không ghi đè snapshot V1).
4. Thực thi benchmark chính thức cùng điều kiện cho:
   - RandomForest V1 Production
   - LogisticRegression V2 Balanced
   - GradientBoosting V2 Weighted
5. Tính đầy đủ Accuracy, Balanced Accuracy, Macro-F1, Precision/Recall/F1 từng lớp,
   NDCG@3 (tổng thể & theo 5 dáng người), Confusion Matrix và Inference Latency.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import joblib
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)
from sklearn.utils.class_weight import compute_sample_weight

AI_ROOT = Path(__file__).resolve().parents[2]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))
SCORER_ROOT = Path(__file__).resolve().parent
if str(SCORER_ROOT) not in sys.path:
    sys.path.insert(0, str(SCORER_ROOT))

from training.recommendation_scorer_v1.prepare_and_train_v2 import resolve_sample_weight
from training.recommendation_scorer_v1.safe_workflow import (
    CLASSES,
    compute_top_k_final_ndcg,
)

CANDIDATES_DIR = AI_ROOT / "datasets" / "recommendation_body_shape_v2_clean_20261110" / "final_test_candidates"
EXPORTS_DIR = CANDIDATES_DIR / "exports"
SNAPSHOT_V2_DIR = CANDIDATES_DIR / "snapshot_final_test_official_v2"

AUDIT_FILE = EXPORTS_DIR / "final_test_audit_log_2026-11-14T04-12-25.json"
JSON_FILE = EXPORTS_DIR / "final_test_reviewed_2026-11-14T04-12-24.json"
CSV_FILE = EXPORTS_DIR / "final_test_reviewed_2026-11-14T04-12-22.csv"

V1_MODEL_PATH = AI_ROOT / "models" / "recommendation_scorer_v1" / "model.joblib"
V1_PREP_PATH = AI_ROOT / "models" / "recommendation_scorer_v1" / "preprocessor.joblib"

V2_MODEL_PATH = AI_ROOT / "models" / "recommendation_scorer_runs" / "run_v2_clean_20261110" / "model.joblib"
V2_PREP_PATH = AI_ROOT / "models" / "recommendation_scorer_runs" / "run_v2_clean_20261110" / "preprocessor.joblib"

TRAIN_DATA_PATH = AI_ROOT / "datasets" / "recommendation_body_shape_v2_clean_20261110" / "prepared_v2" / "train.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()


def measure_latency_ms(model: Any, X: np.ndarray, n_runs: int = 100) -> float:
    # Warmup
    _ = model.predict_proba(X[:1])
    start = time.perf_counter()
    for _ in range(n_runs):
        _ = model.predict_proba(X)
    elapsed = time.perf_counter() - start
    return round((elapsed / (n_runs * len(X))) * 1000.0, 4)


def evaluate_model(
    y_true: List[int],
    y_pred: List[int],
    y_prob: np.ndarray,
    rows: List[Dict[str, Any]],
    latency_ms: float,
    model_name: str,
) -> Dict[str, Any]:
    acc = float(accuracy_score(y_true, y_pred))
    bal_acc = float(balanced_accuracy_score(y_true, y_pred))
    macro_f1 = float(f1_score(y_true, y_pred, average="macro", labels=[0, 1, 2], zero_division=0))
    prec, rec, f1, support = precision_recall_fscore_support(
        y_true, y_pred, labels=[0, 1, 2], zero_division=0
    )
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1, 2]).tolist()

    p_neutral_1 = y_prob[:, 1]
    p_flattering_2 = y_prob[:, 2]
    ndcg_res = compute_top_k_final_ndcg(
        truth=y_true,
        rows=rows,
        p_neutral_1=p_neutral_1,
        p_flattering_2=p_flattering_2,
        k=3,
    )

    return {
        "model_name": model_name,
        "sample_count": len(y_true),
        "accuracy": round(acc, 4),
        "balanced_accuracy": round(bal_acc, 4),
        "macro_f1": round(macro_f1, 4),
        "per_class": {
            "0_not_recommended": {
                "precision": round(float(prec[0]), 4),
                "recall": round(float(rec[0]), 4),
                "f1": round(float(f1[0]), 4),
                "support": int(support[0]),
            },
            "1_neutral": {
                "precision": round(float(prec[1]), 4),
                "recall": round(float(rec[1]), 4),
                "f1": round(float(f1[1]), 4),
                "support": int(support[1]),
            },
            "2_flattering": {
                "precision": round(float(prec[2]), 4),
                "recall": round(float(rec[2]), 4),
                "f1": round(float(f1[2]), 4),
                "support": int(support[2]),
            },
        },
        "confusion_matrix": cm,
        "ndcg_at_3": ndcg_res.get("ndcg_at_3"),
        "ndcg_at_3_by_shape": ndcg_res.get("ndcg_at_3_by_shape"),
        "top3_mean_relevance": ndcg_res.get("top3_mean_relevance"),
        "top3_mean_relevance_by_shape": ndcg_res.get("top3_mean_relevance_by_shape"),
        "top3_articles_by_shape": ndcg_res.get("top3_articles_by_shape"),
        "ranking_queries_not_evaluated": ndcg_res.get("ranking_queries_not_evaluated"),
        "latency_ms_per_sample": latency_ms,
    }


def main() -> None:
    print("=== BƯỚC 1: KIỂM TRA BẰNG CHỨNG AUDIT LOG ===")
    assert AUDIT_FILE.exists(), f"Không tìm thấy audit log: {AUDIT_FILE}"
    assert JSON_FILE.exists(), f"Không tìm thấy JSON xuất: {JSON_FILE}"

    with AUDIT_FILE.open("r", encoding="utf-8") as f:
        audit_data = json.load(f)
    with JSON_FILE.open("r", encoding="utf-8") as f:
        reviewed_data = json.load(f)

    audit_entries = audit_data["entries"]
    items = reviewed_data["items"]

    # Ánh xạ sự kiện theo pair_id
    audit_by_id: Dict[str, List[Dict[str, Any]]] = {}
    for entry in audit_entries:
        pid = entry.get("pair_id")
        if pid:
            audit_by_id.setdefault(pid, []).append(entry)

    accepted_items = [x for x in items if x.get("decision_status") == "accepted"]
    corrected_items = [x for x in items if x.get("decision_status") == "corrected"]

    assert len(items) == 100, f"Tổng số mẫu != 100 (nhận {len(items)})"
    assert len(accepted_items) == 95, f"Số mẫu accepted != 95 (nhận {len(accepted_items)})"
    assert len(corrected_items) == 5, f"Số mẫu corrected != 5 (nhận {len(corrected_items)})"

    # Kiểm tra bằng chứng cho 95 mẫu accepted
    missing_accepted_evidence: List[str] = []
    audit_evidence_trail: List[Dict[str, Any]] = []

    for item in accepted_items:
        pid = item["pair_id"]
        actions = [e["action"] for e in audit_by_id.get(pid, [])]
        if "human_accepted_ai" not in actions:
            missing_accepted_evidence.append(pid)
        else:
            audit_evidence_trail.append({
                "pair_id": pid,
                "decision_status": "accepted",
                "verified_action": "human_accepted_ai",
                "ai_suggested_label": item["ai_suggested_label"],
                "final_human_label": item["ai_suggested_label"],
            })

    if missing_accepted_evidence:
        print(f"LỖI: Phát hiện {len(missing_accepted_evidence)} mẫu accepted thiếu bằng chứng thao tác người dùng:")
        for m in missing_accepted_evidence:
            print(" -", m)
        sys.exit(1)

    print(f"✓ Xác minh 95/95 mẫu accepted có bằng chứng thao tác 'human_accepted_ai' đầy đủ.")

    # Kiểm tra bằng chứng cho 5 mẫu corrected
    missing_corrected_evidence: List[str] = []
    for item in corrected_items:
        pid = item["pair_id"]
        actions = [e["action"] for e in audit_by_id.get(pid, [])]
        if "human_corrected_ai" not in actions:
            missing_corrected_evidence.append(pid)
        else:
            audit_evidence_trail.append({
                "pair_id": pid,
                "decision_status": "corrected",
                "verified_action": "human_corrected_ai",
                "ai_suggested_label": item["ai_suggested_label"],
                "final_human_label": item["draft_label"],
            })

    if missing_corrected_evidence:
        print(f"LỖI: Phát hiện {len(missing_corrected_evidence)} mẫu corrected thiếu bằng chứng thao tác người dùng:")
        for m in missing_corrected_evidence:
            print(" -", m)
        sys.exit(1)

    print(f"✓ Xác minh 5/5 mẫu corrected có bằng chứng thao tác 'human_corrected_ai' đầy đủ.")

    print("\n=== BƯỚC 2 & 3: ĐỒNG BỘ TRẠNG THÁI XÁC NHẬN CHO 100 MẪU ===")
    synced_items: List[Dict[str, Any]] = []
    now_iso = "2026-11-14T04:40:00Z"

    for item in items:
        new_item = dict(item)
        new_item.pop("image_data_uri", None)
        pid = new_item["pair_id"]
        status = new_item.get("decision_status")

        if status == "accepted":
            target_label = int(new_item["ai_suggested_label"])
            new_item["human_label_0_1_2"] = target_label
            new_item["suitability_label"] = target_label
            new_item["human_verified"] = True
            new_item["confirmed_at"] = now_iso
            new_item["confirmation_source"] = "human_accepted_ai_verified"
        elif status == "corrected":
            target_label = int(new_item["draft_label"])
            new_item["human_label_0_1_2"] = target_label
            new_item["suitability_label"] = target_label
            new_item["human_verified"] = True
            new_item["confirmed_at"] = now_iso
            new_item["confirmation_source"] = "human_corrected_ai_verified"
        else:
            raise ValueError(f"Mẫu {pid} có decision_status không hợp lệ: {status}")

        synced_items.append(new_item)

    print("\n=== BƯỚC 5: KIỂM TRA ĐỦ 100/100 MẪU VÀ ĐỘ PHỦ 5 DÁNG NGƯỜI ===")
    assert len(synced_items) == 100, f"Tổng số mẫu sau đồng bộ != 100 (nhận {len(synced_items)})"
    assert all(x["human_verified"] is True for x in synced_items), "Tồn tại mẫu chưa human_verified"
    assert all(x["human_label_0_1_2"] in [0, 1, 2] for x in synced_items), "Tồn tại nhãn con người không thuộc [0, 1, 2]"
    assert all(x["suitability_label"] in [0, 1, 2] for x in synced_items), "Tồn tại suitability_label không thuộc [0, 1, 2]"
    
    unique_ids = set(x["pair_id"] for x in synced_items)
    assert len(unique_ids) == 100, "Phát hiện trùng lặp pair_id"

    # Kiểm tra phân bổ 5 dáng người
    shape_counts = {shape: sum(1 for x in synced_items if x["body_shape"] == shape) for shape in CLASSES}
    print("Phân bổ mẫu theo dáng người:", shape_counts)
    for shape, cnt in shape_counts.items():
        assert cnt == 20, f"Dáng {shape} không đủ 20 mẫu (có {cnt})"
    print("✓ Toàn bộ 5 dáng người đạt đúng 20 mẫu/dáng người (tổng 100 mẫu).")

    label_counts = {lbl: sum(1 for x in synced_items if x["suitability_label"] == lbl) for lbl in [0, 1, 2]}
    print("Phân bổ nhãn Ground Truth [0, 1, 2]:", label_counts)

    print("\n=== BƯỚC 6: TẠO SNAPSHOT FINAL-TEST V2 CHÍNH THỨC ===")
    SNAPSHOT_V2_DIR.mkdir(parents=True, exist_ok=True)
    json_out_path = SNAPSHOT_V2_DIR / "final_test_100_verified_ground_truth.json"
    csv_out_path = SNAPSHOT_V2_DIR / "final_test_100_verified_ground_truth.csv"
    manifest_out_path = SNAPSHOT_V2_DIR / "snapshot_manifest_v2.json"
    audit_trail_out_path = SNAPSHOT_V2_DIR / "audit_verification_evidence.json"

    with json_out_path.open("w", encoding="utf-8") as f:
        json.dump(synced_items, f, indent=2, ensure_ascii=False)

    fieldnames = list(synced_items[0].keys())
    with csv_out_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(synced_items)

    with audit_trail_out_path.open("w", encoding="utf-8") as f:
        json.dump({"verified_samples_count": len(audit_evidence_trail), "evidence_entries": audit_evidence_trail}, f, indent=2, ensure_ascii=False)

    manifest_v2 = {
        "snapshot_name": "FashionAI_Recommendation_V2_Final_Test_100_Verified",
        "created_at": now_iso,
        "sample_count": 100,
        "body_shape_coverage": shape_counts,
        "label_distribution": label_counts,
        "provenance": {
            "source_audit_log": str(AUDIT_FILE.relative_to(AI_ROOT)),
            "source_audit_log_sha256": sha256_file(AUDIT_FILE),
            "source_json_export": str(JSON_FILE.relative_to(AI_ROOT)),
            "source_json_export_sha256": sha256_file(JSON_FILE),
            "source_csv_export": str(CSV_FILE.relative_to(AI_ROOT)),
            "source_csv_export_sha256": sha256_file(CSV_FILE),
        },
        "nature_of_test": "Human-verified assisted with AI pre-suggestions (Not a blind test)",
        "safety_audit": {
            "train_set_modified": False,
            "validation_set_modified": False,
            "legacy_test_set_modified": False,
            "production_v1_overwritten": False,
            "checkpoints_modified": False,
        },
    }
    with manifest_out_path.open("w", encoding="utf-8") as f:
        json.dump(manifest_v2, f, indent=2, ensure_ascii=False)

    print(f"✓ Đã lưu snapshot V2 tại: {SNAPSHOT_V2_DIR}")

    print("\n=== BƯỚC 7: THỰC THI BENCHMARK CHÍNH THỨC 3 MÔ HÌNH ===")
    y_true = [int(x["suitability_label"]) for x in synced_items]

    # --- MODEL 1: RandomForest V1 Production ---
    print("\n[1/3] Đang đánh giá RandomForest V1 Production...")
    m_v1 = joblib.load(V1_MODEL_PATH)
    p_v1 = joblib.load(V1_PREP_PATH)
    X1 = p_v1.transform(synced_items)
    y_prob1 = m_v1.predict_proba(X1)
    y_pred1 = m_v1.predict(X1).tolist()
    lat1 = measure_latency_ms(m_v1, X1, n_runs=100)
    res_v1 = evaluate_model(y_true, y_pred1, y_prob1, synced_items, lat1, "RandomForest_V1_Production")
    print(f"  Accuracy: {res_v1['accuracy']:.4f} | Balanced Acc: {res_v1['balanced_accuracy']:.4f} | Macro-F1: {res_v1['macro_f1']:.4f} | NDCG@3: {res_v1['ndcg_at_3']:.4f} | Latency: {lat1} ms/sample")

    # --- MODEL 2: LogisticRegression V2 Balanced ---
    print("\n[2/3] Đang đánh giá LogisticRegression V2 Balanced...")
    m_v2 = joblib.load(V2_MODEL_PATH)
    p_v2 = joblib.load(V2_PREP_PATH)
    X2 = p_v2.transform(synced_items)
    y_prob2 = m_v2.predict_proba(X2)
    y_pred2 = m_v2.predict(X2).tolist()
    lat2 = measure_latency_ms(m_v2, X2, n_runs=100)
    res_v2 = evaluate_model(y_true, y_pred2, y_prob2, synced_items, lat2, "LogisticRegression_V2_Balanced")
    print(f"  Accuracy: {res_v2['accuracy']:.4f} | Balanced Acc: {res_v2['balanced_accuracy']:.4f} | Macro-F1: {res_v2['macro_f1']:.4f} | NDCG@3: {res_v2['ndcg_at_3']:.4f} | Latency: {lat2} ms/sample")

    # --- MODEL 3: GradientBoosting V2 Weighted ---
    print("\n[3/3] Đang đánh giá GradientBoosting V2 Weighted...")
    # Khởi tạo mô hình xác định từ thông số huấn luyện V2
    train_rows = json.loads(TRAIN_DATA_PATH.read_text(encoding="utf-8"))
    X_train = p_v2.transform(train_rows)
    y_train = [int(r["suitability_label"]) for r in train_rows]
    base_sw = [resolve_sample_weight(r) for r in train_rows]
    cls_sw = compute_sample_weight("balanced", y_train)
    combined_sw = [b * c for b, c in zip(base_sw, cls_sw)]

    gb = GradientBoostingClassifier(
        n_estimators=100,
        learning_rate=0.05,
        max_depth=3,
        subsample=0.85,
        random_state=42,
    )
    gb.fit(X_train, y_train, sample_weight=combined_sw)
    y_prob3 = gb.predict_proba(X2)
    y_pred3 = gb.predict(X2).tolist()
    lat3 = measure_latency_ms(gb, X2, n_runs=100)
    res_gb = evaluate_model(y_true, y_pred3, y_prob3, synced_items, lat3, "GradientBoosting_V2_Weighted")
    print(f"  Accuracy: {res_gb['accuracy']:.4f} | Balanced Acc: {res_gb['balanced_accuracy']:.4f} | Macro-F1: {res_gb['macro_f1']:.4f} | NDCG@3: {res_gb['ndcg_at_3']:.4f} | Latency: {lat3} ms/sample")

    # Lưu kết quả Benchmark
    benchmark_report_json = {
        "benchmark_timestamp": now_iso,
        "dataset": "FashionAI Final-Test 100 Verified Samples (Human Reviewed with AI Pre-suggestions)",
        "models": {
            "RandomForest_V1_Production": res_v1,
            "LogisticRegression_V2_Balanced": res_v2,
            "GradientBoosting_V2_Weighted": res_gb,
        },
    }
    benchmark_json_path = SNAPSHOT_V2_DIR / "final_benchmark_results.json"
    with benchmark_json_path.open("w", encoding="utf-8") as f:
        json.dump(benchmark_report_json, f, indent=2, ensure_ascii=False)

    print(f"\n✓ Đã lưu toàn bộ kết quả benchmark tại: {benchmark_json_path}")
    print("=== HOÀN TẤT THỰC THI BENCHMARK ===")


if __name__ == "__main__":
    main()
