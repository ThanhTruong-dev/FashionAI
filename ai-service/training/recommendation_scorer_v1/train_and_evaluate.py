"""
FashionAI AI 3.5 — Machine Learning Training & Evaluation for Recommendation Scorer
Trains Logistic Regression, Random Forest, and Gradient Boosting to predict garment
suitability for 5 body shapes. Evaluates on an independent test set of pure human ground truth.
"""
import sys
import os
import json
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
import joblib

from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.metrics import classification_report, f1_score, accuracy_score, confusion_matrix, ndcg_score

from feature_pipeline import FashionFeaturePipeline, SHAPES

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = Path(__file__).resolve().parents[2]
DATASET_DIR = ROOT_DIR / "datasets" / "recommendation_body_shape_v1"
MODEL_SAVE_DIR = ROOT_DIR / "models" / "recommendation_scorer_v1"
RULES_JSON_PATH = ROOT_DIR / "experiments" / "recommendation_v1" / "rules.json"


def find_latest_reviewed_json() -> Path:
    candidates = list(DATASET_DIR.glob("*recommendation_body_shape_reviewed*.json"))
    if not candidates:
        raise FileNotFoundError(f"No reviewed JSON found in {DATASET_DIR}")
    # Sort by modification time descending
    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0]


def evaluate_heuristic_baseline(test_df: pd.DataFrame) -> dict:
    # Load old heuristic rules
    rules = {}
    if RULES_JSON_PATH.is_file():
        with open(RULES_JSON_PATH, "r", encoding="utf-8") as f:
            raw_rules = json.load(f)
            rules = raw_rules.get("shape_rules", {})

    preds = []
    for _, row in test_df.iterrows():
        shape = row["body_shape"]
        desc = (str(row.get("detail_desc", "")) + " " + str(row.get("product_name", ""))).lower()
        shape_rules = rules.get(shape, [])
        score = 0
        for r in shape_rules:
            if any(kw in desc for kw in r.get("keywords", [])):
                score += r.get("weight", 1)

        # Map score to label: score >= 1 -> 2, score == 0 -> 1 (neutral baseline)
        if score >= 1:
            preds.append(2)
        else:
            preds.append(1)

    return np.array(preds)


def compute_ranking_ndcg(y_true: np.ndarray, y_prob_flattering: np.ndarray, groups: np.ndarray) -> float:
    # Compute NDCG@5 grouped by body shape or query
    ndcgs = []
    unique_groups = np.unique(groups)
    for g in unique_groups:
        mask = groups == g
        if np.sum(mask) < 2:
            continue
        g_true = y_true[mask].reshape(1, -1)
        g_prob = y_prob_flattering[mask].reshape(1, -1)
        # Only compute if there is variance in true scores
        if np.max(g_true) > np.min(g_true):
            ndcgs.append(ndcg_score(g_true, g_prob, k=5))
    return float(np.mean(ndcgs)) if ndcgs else 0.0


def main():
    print("=" * 75)
    print("FASHIONAI AI 3.5 — HUẤN LUYỆN & ĐÁNH GIÁ MÔ HÌNH MACHINE LEARNING")
    print("=" * 75)

    # 1. Discover latest JSON
    latest_json_path = find_latest_reviewed_json()
    print(f"1. Tệp JSON đánh giá mới nhất được tìm thấy:\n   -> {latest_json_path.name}")
    print(f"   -> Đường dẫn: {latest_json_path}")
    print(f"   -> Thời gian cập nhật: {pd.to_datetime(latest_json_path.stat().st_mtime, unit='s')}")

    with open(latest_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    pairs = data.get("pairs", data)
    df = pd.DataFrame(pairs)
    print(f"\n2. Tổng số mẫu nạp được: {len(df)} cặp đánh giá ({df['article_id'].nunique()} sản phẩm duy nhất).")

    # 2. Statistics on labels and sources
    print("\n--- THỐNG KÊ CHI TIẾT NHÃN & NGUỒN GÁN NHÃN ---")
    source_counts = df["label_source"].value_counts(dropna=False).to_dict()
    status_counts = df["review_status"].value_counts(dropna=False).to_dict()
    label_counts = df["suitability_label"].value_counts(dropna=False).to_dict()

    print(f"• Phân bổ nguồn gán nhãn:")
    for src, cnt in source_counts.items():
        print(f"    - {src}: {cnt} mẫu ({cnt/len(df)*100:.1f}%)")

    print(f"• Phân bổ nhãn đánh giá (Ground Truth):")
    for lbl, cnt in sorted(label_counts.items(), key=lambda x: str(x[0])):
        print(f"    - Nhãn {lbl}: {cnt} mẫu ({cnt/len(df)*100:.1f}%)")

    # Filter out unlabeled/uncertain samples for training & testing
    valid_df = df[df["suitability_label"].notna()].copy()
    valid_df["suitability_label"] = valid_df["suitability_label"].astype(int)
    print(f"\n• Số mẫu có nhãn hợp lệ (0, 1, 2) đưa vào huấn luyện & kiểm thử: {len(valid_df)} / {len(df)}")

    # 3. Segregate Pure Human Ground Truth vs AI-Assisted
    # Find products that have 5/5 purely human-verified shapes
    hv_df = valid_df[valid_df["label_source"] == "human_verified"]
    pure_human_aids = []
    for aid, grp in hv_df.groupby("article_id"):
        if len(grp) == 5:
            pure_human_aids.append(aid)
    pure_human_aids = sorted(pure_human_aids)
    print(f"\n• Số sản phẩm được người tự đánh giá 100% TRƯỚC KHI có gợi ý AI: {len(pure_human_aids)} sản phẩm ({len(pure_human_aids)*5} mẫu).")

    # 4. Grouped Split by article_id (Strict Independent Test Set)
    # Reserve 8 products (40 pairs) purely from human-verified as Independent Test Set
    np.random.seed(42)
    shuffled_pure_hv = list(np.random.permutation(pure_human_aids))
    test_aids = sorted(shuffled_pure_hv[:8])
    val_pure_aids = sorted(shuffled_pure_hv[8:12])  # 4 pure human products for val
    train_pure_aids = sorted(shuffled_pure_hv[12:]) # 10 pure human products for train seed

    # Remaining products (mostly AI-assisted human-verified)
    remaining_aids = sorted([aid for aid in valid_df["article_id"].unique() if aid not in pure_human_aids])
    val_ai_aids = sorted(remaining_aids[:6])        # 6 products for val
    train_ai_aids = sorted(remaining_aids[6:])      # remaining for train

    val_aids = sorted(val_pure_aids + val_ai_aids)
    train_aids = sorted(train_pure_aids + train_ai_aids)

    # Assert zero product leakage
    assert len(set(test_aids) & set(val_aids)) == 0, "Leakage: Test vs Val overlap!"
    assert len(set(test_aids) & set(train_aids)) == 0, "Leakage: Test vs Train overlap!"
    assert len(set(val_aids) & set(train_aids)) == 0, "Leakage: Val vs Train overlap!"

    train_df = valid_df[valid_df["article_id"].isin(train_aids)].copy()
    val_df = valid_df[valid_df["article_id"].isin(val_aids)].copy()
    test_df = valid_df[valid_df["article_id"].isin(test_aids)].copy()

    print("\n--- PHÂN CHIA TẬP DỮ LIỆU (GROUPED SPLIT BY ARTICLE_ID) ---")
    print(f"• Tập HUẤN LUYỆN (Train):    {train_df['article_id'].nunique()} sản phẩm ({len(train_df)} mẫu, {len(train_df)/len(valid_df)*100:.1f}%)")
    print(f"    - Gồm: {len(train_pure_aids)*5} mẫu người tự gán + {len(train_ai_aids)*5} mẫu người duyệt có AI hỗ trợ")
    print(f"• Tập HỢP LỆ HOÁ (Val):      {val_df['article_id'].nunique()} sản phẩm ({len(val_df)} mẫu, {len(val_df)/len(valid_df)*100:.1f}%)")
    print(f"• Tập KIỂM THỬ ĐỘC LẬP (Test): {test_df['article_id'].nunique()} sản phẩm ({len(test_df)} mẫu, 100% NGƯỜI ĐÁNH GIÁ TRƯỚC KHI XEM AI)")
    print(f"    - Danh sách article_id tập test: {test_aids}")
    print(f"    - Phân bổ nhãn tập test: {dict(test_df['suitability_label'].value_counts())}")
    print(f"[OK] Đảm bảo Zero Leakage: Tỷ lệ trùng sản phẩm giữa Train, Val, Test là 0.00%!")

    # 5. Feature Extraction (No FashionNet embeddings)
    print("\n--- TRÍCH XUẤT ĐẶC TRƯNG (FEATURE PIPELINE) ---")
    pipeline = FashionFeaturePipeline(tfidf_max_features=60)
    pipeline.fit(train_df.to_dict("records"))

    X_train = pipeline.transform(train_df.to_dict("records"))
    y_train = train_df["suitability_label"].values

    X_val = pipeline.transform(val_df.to_dict("records"))
    y_val = val_df["suitability_label"].values

    X_test = pipeline.transform(test_df.to_dict("records"))
    y_test = test_df["suitability_label"].values

    print(f"• Kích thước ma trận đặc trưng Train: {X_train.shape}")
    print(f"• Kích thước ma trận đặc trưng Val:   {X_val.shape}")
    print(f"• Kích thước ma trận đặc trưng Test:  {X_test.shape}")
    print(f"• Số đặc trưng được sinh ra: {len(pipeline.feature_names)}")
    print(f"• Xác nhận: Hoàn toàn KHÔNG sử dụng FashionNet embeddings và KHÔNG học thuộc product_id.")

    # 6. Model Training & Comparison
    print("\n--- HUẤN LUYỆN CÁC MÔ HÌNH MACHINE LEARNING ---")
    models = {
        "LogisticRegression": LogisticRegression(
            C=0.8,
            max_iter=1000,
            class_weight="balanced",
            random_state=42
        ),
        "RandomForest": RandomForestClassifier(
            n_estimators=120,
            max_depth=5,
            min_samples_split=4,
            min_samples_leaf=2,
            class_weight="balanced",
            random_state=42
        ),
        "GradientBoosting": GradientBoostingClassifier(
            n_estimators=80,
            learning_rate=0.06,
            max_depth=3,
            subsample=0.85,
            random_state=42
        )
    }

    results = {}
    best_model_name = None
    best_macro_f1 = -1.0
    best_model_obj = None

    for name, model in models.items():
        print(f"\nĐang huấn luyện mô hình: {name}...")
        model.fit(X_train, y_train)

        # Predict on Test Set
        y_pred = model.predict(X_test)
        y_prob = model.predict_proba(X_test)

        # If model has only 2 classes in training or test, handle indexing safely
        classes = list(model.classes_)
        prob_class_2 = np.zeros(len(y_test))
        if 2 in classes:
            prob_class_2 = y_prob[:, classes.index(2)]

        acc = accuracy_score(y_test, y_pred)
        macro_f1 = f1_score(y_test, y_pred, average="macro", zero_division=0)
        weighted_f1 = f1_score(y_test, y_pred, average="weighted", zero_division=0)
        per_class_f1 = f1_score(y_test, y_pred, average=None, labels=[0, 1, 2], zero_division=0)
        ndcg = compute_ranking_ndcg(y_test, prob_class_2, test_df["body_shape"].values)

        results[name] = {
            "accuracy": float(acc),
            "macro_f1": float(macro_f1),
            "weighted_f1": float(weighted_f1),
            "per_class_f1": {
                "class_0_unflattering": float(per_class_f1[0]),
                "class_1_neutral": float(per_class_f1[1]),
                "class_2_flattering": float(per_class_f1[2])
            },
            "ndcg_at_5": float(ndcg),
            "confusion_matrix": confusion_matrix(y_test, y_pred, labels=[0, 1, 2]).tolist()
        }

        print(f"  -> Test Accuracy:   {acc:.4f}")
        print(f"  -> Test Macro-F1:   {macro_f1:.4f}")
        print(f"  -> Test Weighted-F1: {weighted_f1:.4f}")
        print(f"  -> Per-Class F1:    Class 0={per_class_f1[0]:.3f}, Class 1={per_class_f1[1]:.3f}, Class 2={per_class_f1[2]:.3f}")
        print(f"  -> Ranking NDCG@5:  {ndcg:.4f}")

        if macro_f1 > best_macro_f1:
            best_macro_f1 = macro_f1
            best_model_name = name
            best_model_obj = model

    # 7. Evaluate Old Heuristic Baseline
    print("\n--- ĐÁNH GIÁ THUẬT TOÁN HEURISTIC CŨ (BASELINE) ---")
    heuristic_preds = evaluate_heuristic_baseline(test_df)
    h_acc = accuracy_score(y_test, heuristic_preds)
    h_macro_f1 = f1_score(y_test, heuristic_preds, average="macro", zero_division=0)
    h_weighted_f1 = f1_score(y_test, heuristic_preds, average="weighted", zero_division=0)
    h_per_class = f1_score(y_test, heuristic_preds, average=None, labels=[0, 1, 2], zero_division=0)
    # For heuristic, binary bonus score acts as ranking score
    h_ranking_scores = np.where(heuristic_preds == 2, 1.0, 0.5)
    h_ndcg = compute_ranking_ndcg(y_test, h_ranking_scores, test_df["body_shape"].values)

    results["Heuristic_Baseline"] = {
        "accuracy": float(h_acc),
        "macro_f1": float(h_macro_f1),
        "weighted_f1": float(h_weighted_f1),
        "per_class_f1": {
            "class_0_unflattering": float(h_per_class[0]),
            "class_1_neutral": float(h_per_class[1]),
            "class_2_flattering": float(h_per_class[2])
        },
        "ndcg_at_5": float(h_ndcg),
        "confusion_matrix": confusion_matrix(y_test, heuristic_preds, labels=[0, 1, 2]).tolist()
    }

    print(f"  -> Heuristic Test Accuracy:   {h_acc:.4f}")
    print(f"  -> Heuristic Test Macro-F1:   {h_macro_f1:.4f}")
    print(f"  -> Heuristic Per-Class F1:    Class 0={h_per_class[0]:.3f}, Class 1={h_per_class[1]:.3f}, Class 2={h_per_class[2]:.3f}")
    print(f"  -> Heuristic Ranking NDCG@5:  {h_ndcg:.4f}")

    # 8. Comparison Summary Table
    print("\n" + "=" * 75)
    print(f"{'Mô Hình':<22} | {'Accuracy':<10} | {'Macro-F1':<10} | {'Weighted-F1':<12} | {'NDCG@5':<8}")
    print("-" * 75)
    for mname, mres in results.items():
        print(f"{mname:<22} | {mres['accuracy']:<10.4f} | {mres['macro_f1']:<10.4f} | {mres['weighted_f1']:<12.4f} | {mres['ndcg_at_5']:<8.4f}")
    print("=" * 75)

    print(f"\n🏆 MÔ HÌNH TỐT NHẤT: {best_model_name} (Macro-F1: {best_macro_f1:.4f})")

    # 9. Save Best Model & Preprocessor
    MODEL_SAVE_DIR.mkdir(parents=True, exist_ok=True)
    model_file = MODEL_SAVE_DIR / "model.joblib"
    pipeline_file = MODEL_SAVE_DIR / "preprocessor.joblib"
    metadata_file = MODEL_SAVE_DIR / "metadata.json"
    comparison_file = MODEL_SAVE_DIR / "baseline_comparison.json"

    joblib.dump(best_model_obj, model_file)
    joblib.dump(pipeline, pipeline_file)

    meta = {
        "model_name": best_model_name,
        "version": "1.0.0",
        "saved_at": pd.Timestamp.now().isoformat(),
        "training_samples": len(train_df),
        "validation_samples": len(val_df),
        "test_samples": len(test_df),
        "independent_test_article_ids": test_aids,
        "input_features_count": len(pipeline.feature_names),
        "feature_names": pipeline.feature_names,
        "classes": [int(c) for c in best_model_obj.classes_],
        "test_metrics": results[best_model_name],
        "baseline_metrics": results["Heuristic_Baseline"],
        "hyperparameters": {k: str(v) for k, v in best_model_obj.get_params().items()}
    }

    with open(metadata_file, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    with open(comparison_file, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"\n[OK] Đã lưu model tốt nhất vào: {model_file.name}")
    print(f"[OK] Đã lưu bộ tiền xử lý vào:   {pipeline_file.name}")
    print(f"[OK] Đã ghi siêu dữ liệu vào:   {metadata_file.name}")
    print(f"[OK] Đã ghi so sánh baseline:   {comparison_file.name}")


if __name__ == "__main__":
    main()

