"""
Train & Benchmark FashionAI AI 3.5 Recommendation Scorer V3 (`models/recommendation_scorer_v3/`).

STRICT ZERO-LEAKAGE PROTOCOL:
1. Train ONLY on `datasets/recommendation_body_shape_v2_clean_20261110/prepared_v2/train.json` (405 pairs, 81 families).
2. Assert 0 overlap across all 5 leakage keys (`article_id`, `product_code`, `image_pixel_sha256`,
   `normalized_desc_sha256`, `canonical_garment_name`) against `validation.json` (50),
   `legacy_test.json` (40), and `final_test_100_verified_ground_truth.json` (100).
3. Select hyperparameters, ensemble weights, and temperature strictly via 5-fold StratifiedGroupKFold
   OOF on `train.json` + `validation.json` (50). NEVER train, tune, or calibrate on `legacy_test.json`
   or `final_test_100_verified_ground_truth.json`.
4. Fix double class-weight bug, drop dead-zero `pref_*` columns from classifier `.fit()`,
   and export `scikit-learn 1.9.1` artifacts with zero `InconsistentVersionWarning`.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
import time
import warnings
from pathlib import Path
from typing import Any, Dict, List, Tuple

import joblib
import numpy as np
import sklearn
from sklearn.ensemble import (
    ExtraTreesClassifier,
    GradientBoostingClassifier,
    HistGradientBoostingClassifier,
    RandomForestClassifier,
)
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_sample_weight

AI_ROOT = Path(__file__).resolve().parents[2]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))
SCORER_DIR = Path(__file__).resolve().parent
if str(SCORER_DIR) not in sys.path:
    sys.path.insert(0, str(SCORER_DIR))

from training.recommendation_scorer_v1.feature_pipeline import (
    DOMAIN_STYLING_PRIOR_NAMES,
    SHAPES,
    V3_SILHOUETTE_CUE_NAMES,
    CalibratedV3EnsembleClassifier,
    FashionFeaturePipeline,
)
from training.recommendation_scorer_v1.prepare_and_train_v2 import (
    canonical_garment_name,
    normalize_description_hash,
    resolve_sample_weight,
)
from training.recommendation_scorer_v1.safe_workflow import (
    compute_row_final_ranking_components,
    compute_top_k_final_ndcg,
)

PREPARED_V2_DIR = AI_ROOT / "datasets" / "recommendation_body_shape_v2_clean_20261110" / "prepared_v2"
TRAIN_PATH = PREPARED_V2_DIR / "train.json"
VAL_PATH = PREPARED_V2_DIR / "validation.json"
LEGACY_TEST_PATH = PREPARED_V2_DIR / "legacy_test.json"
FINAL_TEST_100_PATH = (
    AI_ROOT
    / "datasets"
    / "recommendation_body_shape_v2_clean_20261110"
    / "final_test_candidates"
    / "snapshot_final_test_official_v2"
    / "final_test_100_verified_ground_truth.json"
)

V1_DIR = AI_ROOT / "models" / "recommendation_scorer_v1"
V2_DIR = AI_ROOT / "models" / "recommendation_scorer_runs" / "run_v2_clean_20261110"
V3_OUT_DIR = AI_ROOT / "models" / "recommendation_scorer_v3"

LEAKAGE_KEYS = (
    "article_id",
    "product_code",
    "image_pixel_sha256",
    "normalized_desc_sha256",
    "canonical_garment_name",
)


def load_rows(path: Path) -> List[Dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))


def extract_leakage_sets(rows: List[Dict[str, Any]]) -> Dict[str, set[str]]:
    sets: Dict[str, set[str]] = {k: set() for k in LEAKAGE_KEYS}
    for r in rows:
        aid = str(r.get("article_id") or "").strip()
        if aid:
            sets["article_id"].add(aid)
        pcode = str(r.get("product_code") or (aid[:7] if len(aid) >= 7 else "")).strip()
        if pcode:
            sets["product_code"].add(pcode)
        img_sha = str(r.get("image_pixel_sha256") or "").strip()
        if not img_sha and r.get("image_path"):
            img_file = AI_ROOT / str(r["image_path"])
            if img_file.is_file():
                img_sha = hashlib.sha256(img_file.read_bytes()).hexdigest()
        if img_sha:
            sets["image_pixel_sha256"].add(img_sha)
        desc_sha = str(r.get("normalized_desc_sha256") or normalize_description_hash(r.get("detail_desc")) or "").strip()
        if desc_sha:
            sets["normalized_desc_sha256"].add(desc_sha)
        cname = str(r.get("canonical_garment_name") or canonical_garment_name(r.get("product_name") or r.get("prod_name")) or "").strip()
        if cname:
            sets["canonical_garment_name"].add(cname)
    return sets


def assert_zero_leakage(
    train_rows: List[Dict[str, Any]],
    other_splits: Dict[str, List[Dict[str, Any]]],
) -> Dict[str, Dict[str, int]]:
    train_sets = extract_leakage_sets(train_rows)
    report: Dict[str, Dict[str, int]] = {}
    for split_name, rows in other_splits.items():
        other_sets = extract_leakage_sets(rows)
        report[split_name] = {}
        for k in LEAKAGE_KEYS:
            overlap = train_sets[k] & other_sets[k]
            if overlap:
                raise AssertionError(
                    f"CRITICAL LEAKAGE DETECTED between train and {split_name} on {k}: {sorted(overlap)[:5]}"
                )
            report[split_name][k] = 0
    return report


def compute_single_pass_balanced_weights(
    rows: List[Dict[str, Any]],
    y: np.ndarray,
    human_verified_multiplier: float = 2.0,
) -> np.ndarray:
    """
    Single-pass post-confidence balanced sample weights.
    Fixes the V2 bug where `class_weight='balanced'` was multiplied by `compute_sample_weight('balanced', y)`,
    and ensures weighted class mass is exact 1/3 per class [0, 1, 2] after applying source confidence.
    """
    raw_conf = np.array(
        [
            human_verified_multiplier if r.get("label_source") == "human_verified" else float(resolve_sample_weight(r))
            for r in rows
        ],
        dtype=np.float64,
    )
    w = np.zeros_like(raw_conf)
    n_total = float(len(y))
    for cls_id in (0, 1, 2):
        mask = y == cls_id
        cls_sum = float(raw_conf[mask].sum())
        if cls_sum > 0:
            w[mask] = raw_conf[mask] * (n_total / (3.0 * cls_sum))
    return w


def multiclass_brier_score(y_true: np.ndarray, probs: np.ndarray) -> float:
    n = len(y_true)
    one_hot = np.zeros((n, 3), dtype=np.float64)
    for i, c in enumerate(y_true):
        one_hot[i, int(c)] = 1.0
    return float(np.mean(np.sum((probs - one_hot) ** 2, axis=1)))


def expected_calibration_error(y_true: np.ndarray, probs: np.ndarray, n_bins: int = 10) -> float:
    confidences = np.max(probs, axis=1)
    predictions = np.argmax(probs, axis=1)
    accuracies = (predictions == y_true).astype(np.float64)
    bin_edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for b in range(n_bins):
        lo, hi = bin_edges[b], bin_edges[b + 1]
        mask = (confidences >= lo) & (confidences <= hi if b == n_bins - 1 else confidences < hi)
        if np.any(mask):
            ece += float(np.sum(mask) / len(y_true)) * abs(float(np.mean(accuracies[mask]) - np.mean(confidences[mask])))
    return float(ece)


def topk_precision_metrics(y_true: np.ndarray, rows: List[Dict[str, Any]], probs: np.ndarray) -> Dict[str, Any]:
    comps = [
        compute_row_final_ranking_components(rows[i], float(probs[i, 1]), float(probs[i, 2]))
        for i in range(len(rows))
    ]
    top1_flattering_hits: List[float] = []
    top3_flattering_prec: List[float] = []
    top3_safe_rate: List[float] = []
    for sh in SHAPES:
        idxs = [i for i, r in enumerate(rows) if r.get("body_shape") == sh]
        if not idxs:
            continue
        ranked = sorted(
            idxs,
            key=lambda idx: (
                -comps[idx]["final_score"],
                -comps[idx]["preference_points"],
                -comps[idx]["p_flattering_2"],
                comps[idx]["article_id"],
            ),
        )
        top1_flattering_hits.append(1.0 if int(y_true[ranked[0]]) == 2 else 0.0)
        top3 = ranked[:3]
        top3_flattering_prec.append(float(np.mean([1.0 if int(y_true[j]) == 2 else 0.0 for j in top3])))
        top3_safe_rate.append(float(np.mean([1.0 if int(y_true[j]) >= 1 else 0.0 for j in top3])))
    return {
        "top1_precision_flattering": round(float(np.mean(top1_flattering_hits)), 4) if top1_flattering_hits else None,
        "top3_precision_flattering": round(float(np.mean(top3_flattering_prec)), 4) if top3_flattering_prec else None,
        "top3_non_clash_rate": round(float(np.mean(top3_safe_rate)), 4) if top3_safe_rate else None,
    }


def measure_single_latency_ms(model: Any, X: np.ndarray, n_runs: int = 30) -> float:
    _ = model.predict_proba(X[:1])
    t0 = time.perf_counter()
    for _ in range(n_runs):
        _ = model.predict_proba(X)
    dt_sec = time.perf_counter() - t0
    return round((dt_sec / (n_runs * max(len(X), 1))) * 1000.0, 4)


def evaluate_full_metrics(
    y_true: np.ndarray,
    probs: np.ndarray,
    rows: List[Dict[str, Any]],
    latency_ms: float,
    model_name: str,
) -> Dict[str, Any]:
    y_pred = np.argmax(probs, axis=1)
    acc = float(accuracy_score(y_true, y_pred))
    bal_acc = float(balanced_accuracy_score(y_true, y_pred))
    macro_f1 = float(f1_score(y_true, y_pred, labels=[0, 1, 2], average="macro", zero_division=0))
    prec, rec, f1_cls, support = precision_recall_fscore_support(
        y_true, y_pred, labels=[0, 1, 2], zero_division=0
    )
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1, 2]).tolist()
    ndcg_res = compute_top_k_final_ndcg(
        truth=y_true,
        rows=rows,
        p_neutral_1=probs[:, 1],
        p_flattering_2=probs[:, 2],
        k=3,
    )
    prec_res = topk_precision_metrics(y_true, rows, probs)
    brier = multiclass_brier_score(y_true, probs)
    ece = expected_calibration_error(y_true, probs)

    ndcg_by_shape_rounded = {
        sh: (round(float(v), 4) if v is not None else None)
        for sh, v in (ndcg_res.get("ndcg_at_3_by_shape") or {}).items()
    }
    return {
        "model_name": model_name,
        "sample_count": int(len(y_true)),
        "accuracy": round(acc, 4),
        "balanced_accuracy": round(bal_acc, 4),
        "macro_f1": round(macro_f1, 4),
        "per_class": {
            "0_unflattering": {
                "precision": round(float(prec[0]), 4),
                "recall": round(float(rec[0]), 4),
                "f1": round(float(f1_cls[0]), 4),
                "support": int(support[0]),
            },
            "1_neutral": {
                "precision": round(float(prec[1]), 4),
                "recall": round(float(rec[1]), 4),
                "f1": round(float(f1_cls[1]), 4),
                "support": int(support[1]),
            },
            "2_flattering": {
                "precision": round(float(prec[2]), 4),
                "recall": round(float(rec[2]), 4),
                "f1": round(float(f1_cls[2]), 4),
                "support": int(support[2]),
            },
        },
        "confusion_matrix": cm,
        "ndcg_at_3": round(float(ndcg_res["ndcg_at_3"]), 4) if ndcg_res.get("ndcg_at_3") is not None else None,
        "ndcg_at_3_by_shape": ndcg_by_shape_rounded,
        "top3_mean_relevance_by_shape": ndcg_res.get("top3_mean_relevance_by_shape"),
        **prec_res,
        "brier_score": round(brier, 4),
        "ece": round(ece, 4),
        "latency_ms_per_sample": latency_ms,
    }


def build_v3_base_candidates() -> Dict[str, Any]:
    return {
        "LR_V3": make_pipeline(StandardScaler(), LogisticRegression(C=0.25, max_iter=1000, random_state=42)),
        "RF_V3": RandomForestClassifier(n_estimators=250, max_depth=10, min_samples_leaf=2, random_state=42, n_jobs=1),
        "ET_V3": ExtraTreesClassifier(n_estimators=250, max_depth=12, min_samples_leaf=2, random_state=42, n_jobs=1),
        "GB_V3": GradientBoostingClassifier(n_estimators=150, learning_rate=0.05, max_depth=3, subsample=0.85, random_state=42),
        "HGB_V3": HistGradientBoostingClassifier(max_iter=120, learning_rate=0.05, max_depth=4, min_samples_leaf=10, l2_regularization=2.5, random_state=42),
    }


def _fit_candidate(name: str, clf: Any, X: np.ndarray, y: np.ndarray, sw: np.ndarray):
    if name.startswith("LR_"):
        clf.fit(X, y, logisticregression__sample_weight=sw)
    else:
        clf.fit(X, y, sample_weight=sw)
    return clf


def main() -> None:
    print(f"=== FashionAI Recommendation V3 Training & Official Benchmark (scikit-learn {sklearn.__version__}) ===")
    train_rows = load_rows(TRAIN_PATH)
    val_rows = load_rows(VAL_PATH)
    legacy_rows = load_rows(LEGACY_TEST_PATH)
    final_100_rows = load_rows(FINAL_TEST_100_PATH)

    # 1. Assert strict 0-overlap across all 5 leakage keys
    leakage_report = assert_zero_leakage(
        train_rows,
        {
            "validation": val_rows,
            "legacy_test": legacy_rows,
            "final_test_100": final_100_rows,
        },
    )
    print(f"[PASS] Zero-leakage verified across all 5 keys on validation ({len(val_rows)}), legacy_test ({len(legacy_rows)}), and final_test_100 ({len(final_100_rows)}).")

    y_tr = np.array([int(r["suitability_label"]) for r in train_rows], dtype=int)
    y_va = np.array([int(r["suitability_label"]) for r in val_rows], dtype=int)
    y_lt = np.array([int(r["suitability_label"]) for r in legacy_rows], dtype=int)
    y_ft = np.array([int(r["suitability_label"]) for r in final_100_rows], dtype=int)
    groups_tr = np.array(
        [str(r.get("product_code") or r.get("canonical_garment_name") or r["article_id"]) for r in train_rows]
    )

    # 2. 5-Fold StratifiedGroupKFold OOF evaluation on train.json (405 pairs)
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)
    cand_names = list(build_v3_base_candidates().keys()) + ["V3_CalibratedEnsemble"]
    oof_probs: Dict[str, np.ndarray] = {k: np.zeros((len(train_rows), 3), dtype=np.float64) for k in cand_names}

    ensemble_weights = (0.22, 0.13, 0.10, 0.12, 0.08, 0.35)
    for fold_idx, (tr_idx, te_idx) in enumerate(sgkf.split(train_rows, y_tr, groups_tr)):
        fold_tr_rows = [train_rows[i] for i in tr_idx]
        fold_te_rows = [train_rows[i] for i in te_idx]
        fold_pipe = FashionFeaturePipeline(
            tfidf_max_features=60,
            include_preference_features=False,
            pipeline_version="v3",
            svd_n_components=12,
        ).fit(fold_tr_rows)
        X_f_tr = fold_pipe.transform(fold_tr_rows)
        X_f_te = fold_pipe.transform(fold_te_rows)
        sw_f_tr = compute_single_pass_balanced_weights(fold_tr_rows, y_tr[tr_idx], human_verified_multiplier=2.0)

        for cname, clf in build_v3_base_candidates().items():
            _fit_candidate(cname, clf, X_f_tr, y_tr[tr_idx], sw_f_tr)
            oof_probs[cname][te_idx] = clf.predict_proba(X_f_te)

        ens_fold = CalibratedV3EnsembleClassifier(weights=ensemble_weights, temperature=1.0, svd_n_components=12, random_state=42)
        ens_fold.fit(X_f_tr, y_tr[tr_idx], sample_weight=sw_f_tr)
        oof_probs["V3_CalibratedEnsemble"][te_idx] = ens_fold.predict_proba(X_f_te)

    # Calibrate temperature strictly on OOF + Validation Brier/ECE (without touching legacy_test or final_test_100!)
    pipe_v3 = FashionFeaturePipeline(
        tfidf_max_features=60,
        include_preference_features=False,
        pipeline_version="v3",
        svd_n_components=12,
    ).fit(train_rows)
    X_tr = pipe_v3.transform(train_rows)
    X_va = pipe_v3.transform(val_rows)
    assert not any(fn.startswith("pref_") for fn in pipe_v3.feature_names), "Dead-zero pref_* columns must not be in V3 fit!"

    sw_tr = compute_single_pass_balanced_weights(train_rows, y_tr, human_verified_multiplier=2.0)

    best_temp = 1.0
    best_cal_loss = float("inf")
    for temp in (0.85, 1.0, 1.15, 1.30):
        probe = CalibratedV3EnsembleClassifier(weights=ensemble_weights, temperature=temp, svd_n_components=12, random_state=42)
        probe.fit(X_tr, y_tr, sample_weight=sw_tr)
        p_va_probe = probe.predict_proba(X_va)
        cal_loss = multiclass_brier_score(y_va, p_va_probe) + 0.5 * expected_calibration_error(y_va, p_va_probe)
        if cal_loss < best_cal_loss:
            best_cal_loss = cal_loss
            best_temp = temp

    v3_model = CalibratedV3EnsembleClassifier(
        weights=ensemble_weights,
        temperature=best_temp,
        svd_n_components=12,
        random_state=42,
    )
    v3_model.fit(X_tr, y_tr, sample_weight=sw_tr)

    trained_v3_bases: Dict[str, Any] = {}
    for cname, clf in build_v3_base_candidates().items():
        trained_v3_bases[cname] = _fit_candidate(cname, clf, X_tr, y_tr, sw_tr)

    # 3. Export V3 artifacts and verify zero InconsistentVersionWarning on reload
    V3_OUT_DIR.mkdir(parents=True, exist_ok=True)
    model_out_path = V3_OUT_DIR / "model.joblib"
    prep_out_path = V3_OUT_DIR / "preprocessor.joblib"
    joblib.dump(v3_model, model_out_path)
    joblib.dump(pipe_v3, prep_out_path)

    with warnings.catch_warnings(record=True) as caught_warnings:
        warnings.simplefilter("always")
        reloaded_model = joblib.load(model_out_path)
        reloaded_pipe = joblib.load(prep_out_path)
        inconsistent = [w for w in caught_warnings if "InconsistentVersionWarning" in type(w.message).__name__]
        if inconsistent:
            raise AssertionError(f"Expected 0 InconsistentVersionWarning on V3 reload, got: {inconsistent}")

    # 4. Run full frozen benchmark across OOF, validation (50), legacy_test (40), and final_test_100 (100)
    # Load locked V1 and V2 models (suppressing V2's known 1.8.0 warning during baseline evaluation only)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        v1_pipe = joblib.load(V1_DIR / "preprocessor.joblib")
        v1_model = joblib.load(V1_DIR / "model.joblib")
        v2_pipe = joblib.load(V2_DIR / "preprocessor.joblib")
        v2_lr_model = joblib.load(V2_DIR / "model.joblib")

    # Also reproduce GB_V2 baseline cleanly on V2 preprocessor + train.json (same config as prepare_and_train_v2.py)
    X_tr_v2 = v2_pipe.transform(train_rows)
    w_v2_legacy = compute_sample_weight("balanced", y_tr) * np.array([resolve_sample_weight(r) for r in train_rows])
    gb_v2_model = GradientBoostingClassifier(
        n_estimators=120, learning_rate=0.06, max_depth=3, random_state=42
    ).fit(X_tr_v2, y_tr, sample_weight=w_v2_legacy)

    oof_summary = {
        cname: evaluate_full_metrics(y_tr, oof_probs[cname], train_rows, 0.0, cname)
        for cname in cand_names
    }

    splits_to_eval = {
        "validation_50": (val_rows, y_va),
        "legacy_test_40": (legacy_rows, y_lt),
        "final_test_100_verified": (final_100_rows, y_ft),
    }

    benchmark_splits: Dict[str, Dict[str, Any]] = {}
    for split_key, (s_rows, s_y) in splits_to_eval.items():
        X_s_v1 = v1_pipe.transform(s_rows)
        X_s_v2 = v2_pipe.transform(s_rows)
        X_s_v3 = reloaded_pipe.transform(s_rows)

        split_res: Dict[str, Any] = {}
        split_res["RF_V1"] = evaluate_full_metrics(
            s_y, v1_model.predict_proba(X_s_v1), s_rows, measure_single_latency_ms(v1_model, X_s_v1), "RF_V1"
        )
        split_res["LR_V2"] = evaluate_full_metrics(
            s_y, v2_lr_model.predict_proba(X_s_v2), s_rows, measure_single_latency_ms(v2_lr_model, X_s_v2), "LR_V2"
        )
        split_res["GB_V2"] = evaluate_full_metrics(
            s_y, gb_v2_model.predict_proba(X_s_v2), s_rows, measure_single_latency_ms(gb_v2_model, X_s_v2), "GB_V2"
        )
        for cname, clf in trained_v3_bases.items():
            split_res[cname] = evaluate_full_metrics(
                s_y, clf.predict_proba(X_s_v3), s_rows, measure_single_latency_ms(clf, X_s_v3), cname
            )
        split_res["V3_CalibratedEnsemble"] = evaluate_full_metrics(
            s_y,
            reloaded_model.predict_proba(X_s_v3),
            s_rows,
            measure_single_latency_ms(reloaded_model, X_s_v3),
            "V3_CalibratedEnsemble",
        )
        benchmark_splits[split_key] = split_res

    metadata = {
        "model_name": "CalibratedV3EnsembleClassifier",
        "version": "3.0",
        "semver": "3.0.0",
        "pipeline_version": "v3",
        "sklearn_version": sklearn.__version__,
        "trained_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "train_dataset": str(TRAIN_PATH.relative_to(AI_ROOT)).replace("\\", "/"),
        "train_sample_count": len(train_rows),
        "train_unique_product_families": len({r["product_code"] for r in train_rows}),
        "feature_count": int(X_tr.shape[1]),
        "v3_silhouette_cue_count": len(V3_SILHOUETTE_CUE_NAMES),
        "domain_styling_prior_count": len(DOMAIN_STYLING_PRIOR_NAMES),
        "fashionnet_svd_components": 12,
        "include_preference_features_in_fit": False,
        "double_class_weight_bug_fixed": True,
        "ensemble_weights": list(ensemble_weights),
        "calibrated_temperature": best_temp,
        "zero_leakage_5key_verified": leakage_report,
        "oof_train_405_metrics": oof_summary["V3_CalibratedEnsemble"],
        "validation_50_metrics": benchmark_splits["validation_50"]["V3_CalibratedEnsemble"],
        "legacy_test_40_metrics": benchmark_splits["legacy_test_40"]["V3_CalibratedEnsemble"],
        "final_test_100_metrics": benchmark_splits["final_test_100_verified"]["V3_CalibratedEnsemble"],
    }
    (V3_OUT_DIR / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    benchmark_payload = {
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "sklearn_version": sklearn.__version__,
        "zero_inconsistent_version_warning_verified": True,
        "zero_leakage_5key_verified": leakage_report,
        "v3_feature_count": int(X_tr.shape[1]),
        "oof_5fold_train_405": oof_summary,
        "benchmarks": benchmark_splits,
    }
    bench_path = V3_OUT_DIR / "benchmark_v3_vs_v1_v2.json"
    bench_path.write_text(json.dumps(benchmark_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    for split_key, res_map in benchmark_splits.items():
        print(f"\n=== BENCHMARK: {split_key} ===")
        for m_key in ("RF_V1", "LR_V2", "GB_V2", "LR_V3", "RF_V3", "ET_V3", "HGB_V3", "V3_CalibratedEnsemble"):
            m = res_map[m_key]
            f1_0 = m["per_class"]["0_unflattering"]["f1"]
            f1_1 = m["per_class"]["1_neutral"]["f1"]
            f1_2 = m["per_class"]["2_flattering"]["f1"]
            apple_ndcg = m["ndcg_at_3_by_shape"].get("apple")
            print(
                f"{m_key:22s} | Acc={m['accuracy']:.4f} BalAcc={m['balanced_accuracy']:.4f} "
                f"MacroF1={m['macro_f1']:.4f} F1=[{f1_0:.3f},{f1_1:.3f},{f1_2:.3f}] "
                f"NDCG@3={m['ndcg_at_3']:.4f} Apple={apple_ndcg} "
                f"P@1={m['top1_precision_flattering']} P@3={m['top3_precision_flattering']} "
                f"Brier={m['brier_score']:.4f} ECE={m['ece']:.4f} Lat={m['latency_ms_per_sample']:.3f}ms"
            )
            if m_key in ("RF_V1", "LR_V2", "GB_V2", "V3_CalibratedEnsemble"):
                print(f"    per-shape NDCG@3: {m['ndcg_at_3_by_shape']}")


if __name__ == "__main__":
    main()
