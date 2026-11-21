"""Regression tests for Recommendation V2 ranking fairness, 236-feature schema, and preference propagation."""
import os
from pathlib import Path
import unittest

import numpy as np

import app.services.recommendation_scorer as rec_scorer_mod
from app.schemas.recommendation import RecommendationRequest
from app.services.recommendation_scorer import RecommendationScorer
from app.services.unified_recommendation import recommend
from training.recommendation_scorer_v1.feature_pipeline import (
    PREFERENCE_FEATURE_NAMES,
    compute_preference_feature_vector,
    normalize_unified_product_record,
)

AI_SERVICE_ROOT = Path(__file__).resolve().parents[1]
V1_MODEL_DIR = AI_SERVICE_ROOT / "models" / "recommendation_scorer_v1"
V2_RUN_DIR = AI_SERVICE_ROOT / "models" / "recommendation_scorer_runs" / "run_v2_clean_20261110"


class RecommendationV2RemediationTests(unittest.TestCase):
    def tearDown(self):
        rec_scorer_mod.reset_recommendation_scorer()

    def test_v1_230_and_v2_236_feature_schema_order_and_compatibility(self):
        scorer_v1 = RecommendationScorer(model_dir=V1_MODEL_DIR)
        self.assertEqual(len(scorer_v1.pipeline.feature_names), 230)
        self.assertFalse(getattr(scorer_v1.pipeline, "include_preference_features", False))

        if V2_RUN_DIR.exists():
            scorer_v2 = RecommendationScorer(model_dir=V2_RUN_DIR)
            f_names = list(scorer_v2.pipeline.feature_names)
            self.assertEqual(len(f_names), 236)
            self.assertTrue(getattr(scorer_v2.pipeline, "include_preference_features", False))
            self.assertEqual(f_names[:5], [
                "shape_apple",
                "shape_pear",
                "shape_hourglass",
                "shape_rectangle",
                "shape_inverted_triangle",
            ])
            self.assertEqual(f_names[-6:], list(PREFERENCE_FEATURE_NAMES))

    def test_score_single_product_propagates_preferences_bilingually(self):
        prefs = {
            "product_types": ["Dress"],
            "colours": ["Red", "Black"],
            "patterns": ["Solid"],
            "styles": ["Elegant"],
            "occasions": ["Party", "Office"],
            "keywords": ["v-neck", "a-line"],
        }
        hm_product = {
            "product_id": "0783707168",
            "source": "csv",
            "name": "A-line Wrap Dress",
            "category": "Dress",
            "attributes": {
                "product_type_name": "Dress",
                "colour_group_name": "Black",
                "graphical_appearance_name": "Solid",
                "detail_desc": "Wrap dress in woven fabric with a V-neck, defined waist and gently flared A-line skirt.",
                "styles": ["Elegant"],
                "occasions": ["Party"],
            },
        }
        merchant_product_vi = {
            "product_id": "MERCH-WRAP-DRESS-01",
            "source": "sql_server",
            "name": "Đầm Midi Cổ Chữ V Vạt Chéo Tôn Dáng",
            "category": "Dress",
            "attributes": {
                "product_type_name": "Dress",
                "colour_group_name": "Đỏ",
                "graphical_appearance_name": "Trơn",
                "detail_desc": "Đầm midi cổ chữ V vạt chéo chiết eo xòe chữ A tôn dáng quả lê.",
                "styles": ["Thanh lịch"],
                "occasions": ["Dự tiệc"],
            },
        }

        scorer_v1 = RecommendationScorer(model_dir=V1_MODEL_DIR)
        res_hm_no_pref = scorer_v1.score_single_product(hm_product, "pear", preferences=None)
        res_hm_pref = scorer_v1.score_single_product(hm_product, "pear", preferences=prefs)
        res_merch_pref = scorer_v1.score_single_product(merchant_product_vi, "pear", preferences=prefs)

        self.assertEqual(res_hm_no_pref["preference_match_count"], 0)
        self.assertEqual(res_hm_pref["preference_match_count"], 6)
        self.assertEqual(res_merch_pref["preference_match_count"], 6)
        self.assertEqual(res_hm_pref["feature_count"], 230)

        if V2_RUN_DIR.exists():
            scorer_v2 = RecommendationScorer(model_dir=V2_RUN_DIR)
            v2_hm = scorer_v2.score_single_product(hm_product, "pear", preferences=prefs)
            v2_merch = scorer_v2.score_single_product(merchant_product_vi, "pear", preferences=prefs)
            self.assertEqual(v2_hm["feature_count"], 236)
            self.assertEqual(v2_merch["feature_count"], 236)
            self.assertEqual(v2_hm["preference_match_count"], 6)
            self.assertEqual(v2_merch["preference_match_count"], 6)

            std_merch = scorer_v2._normalize_product_dict(merchant_product_vi, "pear", preferences=prefs)
            X_merch = scorer_v2.pipeline.transform([std_merch])
            self.assertEqual(X_merch.shape, (1, 236))
            np.testing.assert_allclose(X_merch[0, -6:], np.ones(6, dtype=np.float32))

    def test_cross_source_ranking_removes_092_cap_and_filters_invalid_items(self):
        payload_with_prefs = {
            "body_shape": "pear",
            "preferences": {
                "product_types": ["Dress", "Blazer", "Trousers"],
                "colours": ["Red", "Black", "Beige"],
                "styles": ["Elegant", "Minimalist"],
                "occasions": ["Party", "Office"],
                "keywords": ["v-neck", "a-line"],
            },
            "filters": {"max_price": 150.0},
            "catalog_status": {"sql_server": "ok", "external": "not_requested"},
            "products": [
                {
                    "product_id": "MERCH-WRAP-DRESS-01",
                    "source": "sql_server",
                    "name": "Đầm Midi Cổ Chữ V Vạt Chéo Tôn Dáng",
                    "category": "Dress",
                    "price": 45.0,
                    "availability": "available",
                    "image_url": "https://images.unsplash.com/photo-1595777457583-95e059d581b8?w=600",
                    "attributes": {
                        "product_type_name": "Dress",
                        "colour_group_name": "Red",
                        "detail_desc": "Đầm midi cổ chữ V vạt chéo chiết eo xòe chữ A tôn dáng quả lê.",
                        "styles": ["Elegant"],
                        "occasions": ["Party"],
                    },
                },
                {
                    "product_id": "BAD-BABY-01",
                    "source": "sql_server",
                    "name": "Bộ Body Sơ Sinh Cotton Cho Bé",
                    "category": "Baby/Children",
                    "price": 15.0,
                    "availability": "available",
                    "image_url": "https://images.unsplash.com/photo-1522771739844-6a9f6d5f14af?w=600",
                    "attributes": {
                        "index_group_name": "Baby/Children",
                        "product_type_name": "Romper",
                        "detail_desc": "Soft cotton romper for newborn baby.",
                    },
                },
                {
                    "product_id": "BAD-PLACEHOLDER-02",
                    "source": "sql_server",
                    "name": "Đầm Không Ảnh",
                    "category": "Dress",
                    "price": 25.0,
                    "availability": "available",
                    "image_url": "https://example.com/fake-dress.jpg",
                    "attributes": {
                        "product_type_name": "Dress",
                        "detail_desc": "A-line midi dress.",
                    },
                },
            ],
        }
        payload_no_prefs = dict(payload_with_prefs, preferences={})

        scorers = [("RF_v1", RecommendationScorer(model_dir=V1_MODEL_DIR))]
        if V2_RUN_DIR.exists():
            scorers.append(("LR_v2", RecommendationScorer(model_dir=V2_RUN_DIR)))

        for label, scorer in scorers:
            with self.subTest(scorer=label):
                rec_scorer_mod._GLOBAL_SCORER = scorer
                res_pref = recommend(
                    RecommendationRequest.model_validate(payload_with_prefs),
                    engine_override="ml",
                    include_hm_catalog=True,
                )
                res_no_pref = recommend(
                    RecommendationRequest.model_validate(payload_no_prefs),
                    engine_override="ml",
                    include_hm_catalog=True,
                )

                self.assertEqual(res_pref["returned_count"], 3)
                self.assertIn("baby_children_products_excluded", res_pref["warnings"])
                self.assertIn("invalid_or_missing_image_products_excluded", res_pref["warnings"])

                top_ids = [it["product_id"] for it in res_pref["items"]]
                self.assertNotIn("BAD-BABY-01", top_ids)
                self.assertNotIn("BAD-PLACEHOLDER-02", top_ids)
                self.assertIn("MERCH-WRAP-DRESS-01", top_ids)

                merch_pref_item = next(it for it in res_pref["items"] if it["product_id"] == "MERCH-WRAP-DRESS-01")
                merch_no_pref_item = next(it for it in res_no_pref["items"] if it["product_id"] == "MERCH-WRAP-DRESS-01")
                self.assertGreater(merch_pref_item["score"], merch_no_pref_item["score"])
                self.assertTrue(merch_pref_item["reason"].startswith("AI 3.5 đánh giá:"))
                self.assertIn("Khớp sở thích keywords.", merch_pref_item["reason"])

                if label == "LR_v2":
                    # Verify the asymmetric 0.92 cap is gone (suitability_score > 0.92)
                    self.assertGreater(merch_pref_item["suitability_score"], 0.98)

    def test_hm_only_and_merchant_only_with_and_without_preferences(self):
        prefs = {
            "product_types": ["Dress", "Trousers"],
            "colours": ["Red", "Black"],
            "styles": ["Elegant"],
            "occasions": ["Party", "Office"],
            "keywords": ["v-neck", "a-line"],
        }
        hm_req_pref = RecommendationRequest.model_validate({
            "body_shape": "pear",
            "preferences": prefs,
            "products": [],
        })
        hm_req_no_pref = RecommendationRequest.model_validate({
            "body_shape": "pear",
            "preferences": {},
            "products": [],
        })

        merch_products = [
            {
                "product_id": "MERCH-WRAP-DRESS-01",
                "source": "sql_server",
                "name": "Đầm Midi Cổ Chữ V Vạt Chéo Tôn Dáng",
                "category": "Dress",
                "price": 45.0,
                "availability": "available",
                "image_url": "https://images.unsplash.com/photo-1595777457583-95e059d581b8?w=600",
                "attributes": {
                    "product_type_name": "Dress",
                    "colour_group_name": "Red",
                    "detail_desc": "Đầm midi cổ chữ V vạt chéo chiết eo xòe chữ A tôn dáng quả lê.",
                    "styles": ["Elegant"],
                    "occasions": ["Party"],
                },
            },
            {
                "product_id": "MERCH-TROUSERS-02",
                "source": "sql_server",
                "name": "Quần Tây Cạp Cao Ống Suông Công Sở",
                "category": "Trousers",
                "price": 52.0,
                "availability": "available",
                "image_url": "https://images.unsplash.com/photo-1594633312681-425c7b97ccd1?w=600",
                "attributes": {
                    "product_type_name": "Trousers",
                    "colour_group_name": "Black",
                    "detail_desc": "Quần tây cạp cao ống rộng suông thẳng giúp kéo dài chân.",
                    "styles": ["Elegant"],
                    "occasions": ["Office"],
                },
            },
            {
                "product_id": "MERCH-BLAZER-03",
                "source": "sql_server",
                "name": "Áo Khoác Blazer Linen Dáng Suông",
                "category": "Blazer",
                "price": 59.0,
                "availability": "available",
                "image_url": "https://images.unsplash.com/photo-1591047139829-d91aecb6caea?w=600",
                "attributes": {
                    "product_type_name": "Blazer",
                    "colour_group_name": "Beige",
                    "detail_desc": "Áo khoác blazer cổ chữ V vai cấu trúc.",
                    "styles": ["Minimalist"],
                    "occasions": ["Office"],
                },
            },
        ]
        merch_req_pref = RecommendationRequest.model_validate({
            "body_shape": "pear",
            "preferences": prefs,
            "filters": {"sources": ["sql_server"]},
            "products": merch_products,
        })
        merch_req_no_pref = RecommendationRequest.model_validate({
            "body_shape": "pear",
            "preferences": {},
            "filters": {"sources": ["sql_server"]},
            "products": merch_products,
        })

        hm_res_pref = recommend(hm_req_pref, engine_override="ml", include_hm_catalog=True)
        hm_res_no_pref = recommend(hm_req_no_pref, engine_override="ml", include_hm_catalog=True)
        self.assertEqual(hm_res_pref["returned_count"], 3)
        self.assertTrue(all(it["source"] == "csv" for it in hm_res_pref["items"]))
        self.assertGreater(hm_res_pref["items"][0]["score"], hm_res_no_pref["items"][0]["score"])

        merch_res_pref = recommend(merch_req_pref, engine_override="ml", include_hm_catalog=False)
        merch_res_no_pref = recommend(merch_req_no_pref, engine_override="ml", include_hm_catalog=False)
        self.assertEqual(merch_res_pref["returned_count"], 3)
        self.assertTrue(all(it["source"] == "sql_server" for it in merch_res_pref["items"]))
        self.assertGreater(merch_res_pref["items"][0]["score"], merch_res_no_pref["items"][0]["score"])


if __name__ == "__main__":
    unittest.main()
