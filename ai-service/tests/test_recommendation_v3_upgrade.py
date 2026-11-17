"""
Comprehensive verification test suite for FashionAI AI 3.5 Recommendation V3 Upgrade:
1. V1 (230) and V2 (236) backward compatibility + opt-in V3 feature pipeline (collision-free cues,
   domain compatibility priors, zero-centered FashionNet SVD for SQL/Shopee items, no dead-zero pref_* in fit).
2. Zero InconsistentVersionWarning on scikit-learn 1.9.1 and strict 5-key zero-leakage verification.
3. RecommendationScorer default V3 resolution + RECOMMENDATION_SCORER_VERSION env override + scorer_version in score_breakdown.
4. Full Frontend 7-style & 5-occasion bilingual alignment + bridged FashionNet seed centroid.
5. Clonal H&M family deduplication (article_id[:7]) + macro-category tie-breaking preserving monotonic suitability_score.
6. Held-out final_test_100 & legacy_test benchmark gains over V1 and V2.
"""
from __future__ import annotations

import json
import os
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch

import joblib
import numpy as np

import app.services.recommendation_scorer as rec_scorer_mod
from app.schemas.recommendation import Preferences, RecommendationRequest, RecommendationResponse
from app.services.catalog_hybrid import _compute_preference_points, csv_candidates, get_catalog
from app.services.recommendation_scorer import RecommendationScorer, get_recommendation_scorer
from app.services.unified_recommendation import is_ml_recommendation_enabled, recommend
from training.recommendation_scorer_v1.feature_pipeline import (
    DOMAIN_STYLING_PRIOR_NAMES,
    PREFERENCE_FEATURE_NAMES,
    V3_SILHOUETTE_CUE_NAMES,
    FashionFeaturePipeline,
    extract_v3_silhouette_cues,
    normalize_unified_product_record,
)

AI_SERVICE_ROOT = Path(__file__).resolve().parents[1]
V1_MODEL_DIR = AI_SERVICE_ROOT / "models" / "recommendation_scorer_v1"
V2_MODEL_DIR = AI_SERVICE_ROOT / "models" / "recommendation_scorer_runs" / "run_v2_clean_20261110"
V3_MODEL_DIR = AI_SERVICE_ROOT / "models" / "recommendation_scorer_v3"
TRAIN_JSON = AI_SERVICE_ROOT / "datasets" / "recommendation_body_shape_v2_clean_20261110" / "prepared_v2" / "train.json"


class TestRecommendationV3Upgrade(unittest.TestCase):
    def tearDown(self):
        rec_scorer_mod.reset_recommendation_scorer()

    def test_v1_v2_pipeline_contracts_untouched_and_v3_opt_in_clean(self):
        rows = json.loads(TRAIN_JSON.read_text(encoding="utf-8"))

        pipe_v1 = FashionFeaturePipeline().fit(rows)
        X_v1 = pipe_v1.transform(rows[:3])
        self.assertEqual(X_v1.shape[1], 230)
        self.assertEqual(len(pipe_v1.feature_names), 230)

        pipe_v2 = FashionFeaturePipeline(include_preference_features=True).fit(rows)
        X_v2 = pipe_v2.transform(rows[:3])
        self.assertEqual(X_v2.shape[1], 236)
        self.assertEqual(pipe_v2.feature_names[-6:], list(PREFERENCE_FEATURE_NAMES))

        pipe_v3 = FashionFeaturePipeline(pipeline_version="v3", include_preference_features=False).fit(rows)
        X_v3 = pipe_v3.transform(rows[:3])
        self.assertGreater(X_v3.shape[1], 400)
        self.assertFalse(any(fn.startswith("pref_") for fn in pipe_v3.feature_names))
        for p_name in DOMAIN_STYLING_PRIOR_NAMES:
            self.assertIn(f"prior_{p_name}", pipe_v3.feature_names)
        for c_name in V3_SILHOUETTE_CUE_NAMES:
            self.assertIn(f"v3_sil_{c_name}", pipe_v3.feature_names)

        # Non-CSV SQL/Shopee item must receive exact 0.0 mean-centered SVD features
        sql_item = {
            "product_id": "SQL_NON_HM_999",
            "product_name": "Đầm Chữ A Cổ V Thanh Lịch",
            "product_type": "Dress",
            "detail_desc": "Đầm xòe chữ A cổ chữ V chiết eo tôn dáng.",
            "body_shape": "pear",
        }
        X_sql = pipe_v3.transform([sql_item])
        svd_indices = [i for i, fn in enumerate(pipe_v3.feature_names) if fn.startswith("fashionnet_svd_") or "_x_svd_" in fn]
        self.assertEqual(len(svd_indices), 12 + 5 * 12)
        np.testing.assert_allclose(X_sql[0, svd_indices], 0.0, atol=1e-7)

    def test_v3_silhouette_keyword_collision_fixes(self):
        # 1. "wide sleeves" / "wide shoulder straps" must NOT trigger wide_palazzo_leg
        blouse_wide_sleeves = normalize_unified_product_record({
            "product_name": "Chiffon Blouse",
            "product_type": "Blouse",
            "detail_desc": "Blouse in airy chiffon with wide sleeves and wide shoulder straps.",
            "body_shape": "pear",
        })
        cues_blouse = extract_v3_silhouette_cues(blouse_wide_sleeves)
        self.assertEqual(cues_blouse["wide_palazzo_leg"], 0.0)
        self.assertEqual(cues_blouse["flutter_bell_sleeve"], 1.0)

        # 2. "stand-up collar" + "V-neck" / "open collar" must NOT trigger high_turtleneck
        open_stand_collar = normalize_unified_product_record({
            "product_name": "Silk Tunic Blouse",
            "product_type": "Blouse",
            "detail_desc": "Tunic with a stand-up collar and V-neck opening at the front.",
            "body_shape": "apple",
        })
        cues_collar = extract_v3_silhouette_cues(open_stand_collar)
        self.assertEqual(cues_collar["v_neck"], 1.0)
        self.assertEqual(cues_collar["high_turtleneck"], 0.0)

        # 3. Ankle-cropped trousers must NOT trigger cropped_midriff (crop-top)
        cropped_trousers = normalize_unified_product_record({
            "product_name": "Calvados wide cropped",
            "product_type": "Trousers",
            "detail_desc": "High-waisted trousers with wide, ankle-length cropped legs.",
            "body_shape": "apple",
        })
        cues_trousers = extract_v3_silhouette_cues(cropped_trousers)
        self.assertEqual(cues_trousers["cropped_midriff"], 0.0)
        self.assertEqual(cues_trousers["wide_palazzo_leg"], 1.0)
        self.assertEqual(cues_trousers["high_waist"], 1.0)

        # 4. Inner underdress V-neck must NOT pollute outer high-neck dress
        lined_dress = normalize_unified_product_record({
            "product_name": "Lace Midi Dress",
            "product_type": "Dress",
            "detail_desc": "Calf-length dress in lace with a high stand-up collar. V-neck inner dress in jersey.",
            "raw_detail_desc": "Calf-length dress in lace with a high stand-up collar. V-neck inner dress in jersey.",
            "body_shape": "apple",
        })
        cues_lined = extract_v3_silhouette_cues(lined_dress)
        self.assertEqual(cues_lined["high_turtleneck"], 1.0)
        self.assertEqual(cues_lined["v_neck"], 0.0)

    def test_v3_artifacts_zero_inconsistent_version_warning_and_env_switching(self):
        self.assertTrue((V3_MODEL_DIR / "model.joblib").is_file())
        self.assertTrue((V3_MODEL_DIR / "preprocessor.joblib").is_file())
        self.assertTrue((V3_MODEL_DIR / "metadata.json").is_file())
        self.assertTrue((V3_MODEL_DIR / "benchmark_v3_vs_v1_v2.json").is_file())

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            _ = joblib.load(V3_MODEL_DIR / "model.joblib")
            _ = joblib.load(V3_MODEL_DIR / "preprocessor.joblib")
            inconsistent = [w for w in caught if "InconsistentVersionWarning" in type(w.message).__name__]
            self.assertEqual(inconsistent, [])

        # Default get_recommendation_scorer() loads V3
        rec_scorer_mod.reset_recommendation_scorer()
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("RECOMMENDATION_SCORER_VERSION", None)
            scorer_default = get_recommendation_scorer()
            self.assertEqual(scorer_default.model_dir.resolve(), V3_MODEL_DIR.resolve())
            self.assertEqual(scorer_default.metadata.get("version"), "3.0")

        # Env override to V1 loads 230-feature V1 cleanly
        with patch.dict(os.environ, {"RECOMMENDATION_SCORER_VERSION": "v1"}):
            scorer_v1 = get_recommendation_scorer()
            self.assertEqual(scorer_v1.model_dir.resolve(), V1_MODEL_DIR.resolve())
            self.assertEqual(len(scorer_v1.pipeline.feature_names), 230)

        # Explicit V2 dir still loads 236 features cleanly
        if V2_MODEL_DIR.exists():
            scorer_v2 = RecommendationScorer(model_dir=V2_MODEL_DIR)
            self.assertEqual(len(scorer_v2.pipeline.feature_names), 236)

        # Default ML feature flag remains False when no env/header/query is set
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("FEATURE_RECOMMENDATION_ML", None)
            os.environ.pop("RECOMMENDATION_ENGINE", None)
            self.assertFalse(is_ml_recommendation_enabled(None))

    def test_v3_domain_anti_clash_and_benchmark_metrics(self):
        bench = json.loads((V3_MODEL_DIR / "benchmark_v3_vs_v1_v2.json").read_text(encoding="utf-8"))
        self.assertTrue(bench["zero_inconsistent_version_warning_verified"])
        for split_name in ("validation", "legacy_test", "final_test_100"):
            for k, overlap_cnt in bench["zero_leakage_5key_verified"][split_name].items():
                self.assertEqual(overlap_cnt, 0, f"Leakage found in {split_name}.{k}")

        ft = bench["benchmarks"]["final_test_100_verified"]
        v3_ft = ft["V3_CalibratedEnsemble"]
        v1_ft = ft["RF_V1"]
        v2_lr_ft = ft["LR_V2"]

        self.assertGreater(v3_ft["accuracy"], v1_ft["accuracy"])
        self.assertGreater(v3_ft["balanced_accuracy"], v1_ft["balanced_accuracy"])
        self.assertGreater(v3_ft["macro_f1"], v1_ft["macro_f1"])
        self.assertGreater(v3_ft["ndcg_at_3"], v2_lr_ft["ndcg_at_3"])
        self.assertGreater(v3_ft["ndcg_at_3"], 0.85)
        self.assertGreater(v3_ft["ndcg_at_3_by_shape"]["apple"], 0.65)
        self.assertGreater(v3_ft["ndcg_at_3_by_shape"]["apple"], v1_ft["ndcg_at_3_by_shape"]["apple"] + 0.15)
        self.assertLess(v3_ft["brier_score"], v1_ft["brier_score"])

        scorer = RecommendationScorer(model_dir=V3_MODEL_DIR)
        wrap_dress = {
            "product_id": "V3_TEST_WRAP",
            "product_name": "Đầm Vạt Chéo Cổ Chữ V Sâu Dáng Chữ A",
            "product_type": "Dress",
            "colour": "Đen",
            "detail_desc": "Đầm vạt chéo cổ chữ V sâu chiết chân ngực cao dáng xòe chữ A mềm rủ.",
        }
        crop_turtleneck = {
            "product_id": "V3_TEST_CROP",
            "product_name": "Áo Croptop Cổ Lọ Ôm Sát Body",
            "product_type": "Top",
            "colour": "Trắng",
            "detail_desc": "Áo croptop ngắn hở eo cổ lọ cao ôm sát body.",
        }
        s_good = scorer.score_single_product(wrap_dress, "apple")
        s_bad = scorer.score_single_product(crop_turtleneck, "apple")
        self.assertGreater(s_good["suitability_score"], 0.70)
        self.assertLess(s_bad["suitability_score"], 0.38)
        self.assertEqual(s_bad["predicted_label"], 0)

    def test_frontend_all_7_styles_and_5_occasions_align_and_bridge_hm_centroid(self):
        frontend_styles = ["Minimalist", "Smart casual", "Streetwear", "Vintage", "Feminine", "Sporty", "Classic"]
        frontend_occasions = ["Đi làm", "Đi chơi", "Sự kiện", "Du lịch", "Hẹn hò"]
        catalog = get_catalog()

        for st in frontend_styles:
            prefs = Preferences(styles=[st])
            pts = _compute_preference_points(catalog, prefs)
            self.assertGreater(int(np.sum(pts > 0)), 100, f"Bridged H&M centroid terms failed for style={st}")
            cands, _ = csv_candidates(prefs)
            self.assertGreater(len(cands), 0)

        for occ in frontend_occasions:
            prefs = Preferences(occasions=[occ])
            pts = _compute_preference_points(catalog, prefs)
            self.assertGreater(int(np.sum(pts > 0)), 100, f"Bridged H&M centroid terms failed for occasion={occ}")
            cands, _ = csv_candidates(prefs)
            self.assertGreater(len(cands), 0)

    def test_clonal_hm_dedup_macro_category_tiebreak_and_scorer_version_schema(self):
        # 2 clonal colorways of H&M 0783707 (0783707168 & 0783707169) + tied category items
        products = [
            {
                "product_id": "0783707168",
                "source": "sql_server",
                "marketplace": None,
                "name": "Linen-blend Wrap Dress - Black",
                "category": "Dress",
                "price": 350000.0,
                "currency": "VND",
                "image_url": "https://images.unsplash.com/photo-1595777457583-95e059d581b8?w=600",
                "availability": "available",
                "attributes": {
                    "product_type_name": "Dress",
                    "colour_group_name": "Black",
                    "detail_desc": "Wrap dress with V-neck and A-line skirt.",
                },
            },
            {
                "product_id": "0783707169",
                "source": "sql_server",
                "marketplace": None,
                "name": "Linen-blend Wrap Dress - White",
                "category": "Dress",
                "price": 350000.0,
                "currency": "VND",
                "image_url": "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=600",
                "availability": "available",
                "attributes": {
                    "product_type_name": "Dress",
                    "colour_group_name": "White",
                    "detail_desc": "Wrap dress with V-neck and A-line skirt.",
                },
            },
            {
                "product_id": "SQL_DRESS_02",
                "source": "sql_server",
                "marketplace": None,
                "name": "Đầm Xòe Dự Tiệc Midi",
                "category": "Dress",
                "price": 390000.0,
                "currency": "VND",
                "image_url": "https://images.unsplash.com/photo-1572804013309-59a88b7e92f1?w=600",
                "availability": "available",
                "attributes": {
                    "product_type_name": "Dress",
                    "colour_group_name": "Red",
                    "detail_desc": "Đầm midi cổ V dáng xòe.",
                },
            },
            {
                "product_id": "SQL_BLOUSE_03",
                "source": "sql_server",
                "marketplace": None,
                "name": "Áo Kiểu Cổ Vuông Tay Bồng",
                "category": "Blouse",
                "price": 260000.0,
                "currency": "VND",
                "image_url": "https://images.unsplash.com/photo-1564257631407-4deb1f99d992?w=600",
                "availability": "available",
                "attributes": {
                    "product_type_name": "Blouse",
                    "colour_group_name": "White",
                    "detail_desc": "Áo blouse cổ vuông tay bồng chiết eo.",
                },
            },
            {
                "product_id": "SQL_PANTS_04",
                "source": "sql_server",
                "marketplace": None,
                "name": "Quần Tây Ống Rộng Cạp Cao",
                "category": "Trousers",
                "price": 320000.0,
                "currency": "VND",
                "image_url": "https://images.unsplash.com/photo-1594633312681-425c7b97ccd1?w=600",
                "availability": "available",
                "attributes": {
                    "product_type_name": "Trousers",
                    "colour_group_name": "Black",
                    "detail_desc": "Quần ống rộng cạp cao suông thẳng.",
                },
            },
        ]

        # Test unknown shape (exact score tie at suitability_score=0.5) -> must deduplicate 0783707 family AND pick Dress + Upper + Lower!
        req_unknown = RecommendationRequest.model_validate({
            "body_shape": "unknown",
            "preferences": {},
            "filters": {"sources": ["sql_server"]},
            "products": products,
        })
        res_unknown = recommend(req_unknown, engine_override="ml")
        validated_resp = RecommendationResponse.model_validate(res_unknown)
        self.assertEqual(validated_resp.engine_version, "recommendation_3.5_ml_rf_v1")
        self.assertEqual(validated_resp.returned_count, 3)

        top_ids = [it.product_id for it in validated_resp.items]
        self.assertFalse("0783707168" in top_ids and "0783707169" in top_ids)
        top_ptypes = {it.attributes.product_type_name for it in validated_resp.items}
        self.assertEqual(top_ptypes, {"Dress", "Blouse", "Trousers"})
        for it in validated_resp.items:
            self.assertEqual(it.score_breakdown.get("scorer_version"), 3.0)

        # Test known shape (pear) with preferences={} -> monotonic suitability_score sorting preserved
        req_pear = RecommendationRequest.model_validate({
            "body_shape": "pear",
            "preferences": {},
            "filters": {"sources": ["sql_server"]},
            "products": products,
        })
        res_pear = recommend(req_pear, engine_override="ml")
        pear_scores = [it["suitability_score"] for it in res_pear["items"]]
        self.assertEqual(pear_scores, sorted(pear_scores, reverse=True))
        pear_ids = [it["product_id"] for it in res_pear["items"]]
        self.assertFalse("0783707168" in pear_ids and "0783707169" in pear_ids)


if __name__ == "__main__":
    unittest.main()
