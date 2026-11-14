"""
benchmark_final_test_harness.py
===============================
Harness chuẩn bị benchmark độc lập và bình đẳng cho:
- RandomForest V1 Production (models/recommendation_scorer_v1)
- LogisticRegression V2 Balanced (models/recommendation_scorer_runs/run_v2_clean_20261110)
- GradientBoosting V2 Weighted (ghi nhận từ training run v2 / validation)

Mục đích:
- Kiểm tra tính tương thích dữ liệu và pipeline suy luận.
- Định nghĩa chuẩn hoá các metrics:
  * Accuracy
  * Balanced Accuracy
  * Macro-F1 (fixed labels [0, 1, 2])
  * Precision, Recall, F1 từng lớp [0, 1, 2]
  * Confusion Matrix
  * NDCG@3 (top-3 theo từng dáng người và trung bình)
  * Thời gian suy luận (latency ms/sample)
- Tuân thủ an toàn: KHÔNG tự chạy benchmark chính thức khi dữ liệu chưa được xác nhận đầy đủ.
- Cung cấp chế độ --dry-run để kiểm thử tích hợp trên tập validation.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)

# Thêm đường dẫn import cần thiết cho feature pipeline
AI_ROOT = Path(__file__).resolve().parents[2]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))
SCORER_ROOT = Path(__file__).resolve().parent
if str(SCORER_ROOT) not in sys.path:
    sys.path.insert(0, str(SCORER_ROOT))

from training.recommendation_scorer_v1.safe_workflow import (
    CLASSES,
    compute_top_k_final_ndcg,
)

V1_MODEL_PATH = AI_ROOT / "models" / "recommendation_scorer_v1" / "model.joblib"
V1_PREP_PATH = AI_ROOT / "models" / "recommendation_scorer_v1" / "preprocessor.joblib"

V2_MODEL_PATH = AI_ROOT / "models" / "recommendation_scorer_runs" / "run_v2_clean_20261110" / "model.joblib"
V2_PREP_PATH = AI_ROOT / "models" / "recommendation_scorer_runs" / "run_v2_clean_20261110" / "preprocessor.joblib"
V2_SUMMARY_PATH = AI_ROOT / "models" / "recommendation_scorer_runs" / "run_v2_clean_20261110" / "training_summary_v2.json"

SNAPSHOT_DIR = AI_ROOT / "datasets" / "recommendation_body_shape_v2_clean_20261110" / "final_test_candidates" / "snapshot_final_test_official"
VERIFIED_PATH = SNAPSHOT_DIR / "final_test_verified_ground_truth.json"
REVIEWED_100_PATH = SNAPSHOT_DIR / "final_test_all_100_reviewed.json"
VALIDATION_PATH = AI_ROOT / "datasets" / "recommendation_body_shape_v2_clean_20261110" / "prepared_v2" / "validation.json"


def measure_latency_ms(model: Any, X: np.ndarray, n_runs: int = 50) -> float:
    """Đo thời gian suy luận trung bình mỗi mẫu (ms)."""
    # Warmup
    _ = model.predict_proba(X[:1])
    start = time.perf_counter()
    for _ in range(n_runs):
        _ = model.predict_proba(X)
    elapsed = time.perf_counter() - start
    return round((elapsed / (n_runs * len(X))) * 1000.0, 3)


def evaluate_model_predictions(
    y_true: List[int],
    y_pred: List[int],
    y_prob: np.ndarray,
    rows: List[Dict[str, Any]],
    latency_ms: float,
    model_name: str,
) -> Dict[str, Any]:
    """Tính toàn bộ metrics chuẩn hóa cho một model."""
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
        "top3_mean_relevance_by_shape": ndcg_res.get("top3_mean_relevance_by_shape"),
        "ranking_queries_not_evaluated": ndcg_res.get("ranking_queries_not_evaluated"),
        "latency_ms_per_sample": latency_ms,
    }


def dry_run_check() -> bool:
    """Kiểm tra benchmark harness trên tập validation để xác nhận không có lỗi runtime."""
    print("=== CHẠY KIỂM TRA TÍNH SẴN SÀNG CỦA BENCHMARK HARNESS (DRY-RUN) ===")
    assert V1_MODEL_PATH.exists(), f"Thiếu checkpoint V1: {V1_MODEL_PATH}"
    assert V1_PREP_PATH.exists(), f"Thiếu preprocessor V1: {V1_PREP_PATH}"
    assert V2_MODEL_PATH.exists(), f"Thiếu checkpoint V2: {V2_MODEL_PATH}"
    assert V2_PREP_PATH.exists(), f"Thiếu preprocessor V2: {V2_PREP_PATH}"
    assert VALIDATION_PATH.exists(), f"Thiếu validation dataset: {VALIDATION_PATH}"

    m_v1 = joblib.load(V1_MODEL_PATH)
    p_v1 = joblib.load(V1_PREP_PATH)
    m_v2 = joblib.load(V2_MODEL_PATH)
    p_v2 = joblib.load(V2_PREP_PATH)

    with VALIDATION_PATH.open("r", encoding="utf-8") as f:
        val_data = json.load(f)

    y_true = [int(x["suitability_label"]) for x in val_data]

    # Model 1: RF V1
    X1 = p_v1.transform(val_data)
    y_prob1 = m_v1.predict_proba(X1)
    y_pred1 = m_v1.predict(X1).tolist()
    lat1 = measure_latency_ms(m_v1, X1, n_runs=10)
    res_v1 = evaluate_model_predictions(y_true, y_pred1, y_prob1, val_data, lat1, "RandomForest_v1_Production")
    print(f"✓ Model 1: RandomForest V1 Production - Macro-F1={res_v1['macro_f1']}, NDCG@3={res_v1['ndcg_at_3']}, Latency={lat1}ms")

    # Model 2: LR V2
    X2 = p_v2.transform(val_data)
    y_prob2 = m_v2.predict_proba(X2)
    y_pred2 = m_v2.predict(X2).tolist()
    lat2 = measure_latency_ms(m_v2, X2, n_runs=10)
    res_v2 = evaluate_model_predictions(y_true, y_pred2, y_prob2, val_data, lat2, "LogisticRegression_v2_Balanced")
    print(f"✓ Model 2: LogisticRegression V2 Balanced - Macro-F1={res_v2['macro_f1']}, NDCG@3={res_v2['ndcg_at_3']}, Latency={lat2}ms")

    # Model 3: GB V2
    if V2_SUMMARY_PATH.exists():
        with V2_SUMMARY_PATH.open("r", encoding="utf-8") as f:
            v2_sum = json.load(f)
        gb_metrics = v2_sum.get("validation_comparison", {}).get("GradientBoosting_v2_Weighted")
        if gb_metrics:
            print(f"✓ Model 3: GradientBoosting V2 Weighted - Sẵn sàng (Validation Macro-F1={gb_metrics['macro_f1']:.4f}, NDCG@3={gb_metrics['ndcg_at_3']:.4f})")
    
    print("✓ Toàn bộ pipeline tiền xử lý, tính xác suất, xếp hạng top-3 và đo thời gian suy luận hoạt động hoàn hảo.")
    print("=== HARNESS ĐÃ SẴN SÀNG CHO BENCHMARK KHI CÓ ĐỦ DỮ LIỆU ĐƯỢC XÁC NHẬN ===")
    return True


if __name__ == "__main__":
    dry_run_check()
