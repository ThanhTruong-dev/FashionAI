"""
FashionAI AI 3.5 — ML Recommendation Integration & Feature Flag Test Suite
Verifies:
1. 5 body shapes ranking behavior with realistic Vietnamese products.
2. Unknown body shape safe handling (no fake predictions).
3. Missing metadata handling (no crashes, honest reporting).
4. Empty product catalog behavior.
5. Feature flag controls (Heuristic default, ML on-demand via header, query param, or env var).
6. Visible failure when explicitly requested ML inference fails.
7. End-to-end AI 3.4 (Measurements / Image) -> AI 3.5 (Random Forest Ranking) pipeline.
"""
import io
import json
import os
import unittest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.services.recommendation_scorer import get_recommendation_scorer


def create_sample_products():
    return [
        {
            "product_id": "SP_01_DRESS_WRAP",
            "source": "external",
            "marketplace": "shopee",
            "name": "Đầm voan hoa nhí cổ chữ V vạt chéo dáng xòe A-line",
            "category": "Váy / Đầm",
            "attributes": {
                "product_type_name": "Dress",
                "colour_group_name": "Vàng kem",
                "graphical_appearance_name": "Hoa nhí",
                "detail_desc": "Thiết kế vạt chéo wrapover cổ chữ V sâu thanh thoát, có đai nơ thắt eo, chân váy xòe chữ A che bụng và đùi to cực đỉnh.",
                "styles": ["Nữ tính", "Thanh lịch"],
                "occasions": ["Đi làm", "Dạo phố"]
            },
            "price": 289000,
            "currency": "VND",
            "image_url": "https://example.com/sp01.jpg",
            "product_url": "https://shopee.vn/sp01",
            "availability": "available"
        },
        {
            "product_id": "SP_02_TOP_CROPTOP",
            "source": "sql_server",
            "marketplace": None,
            "name": "Áo croptop cổ lọ cao dệt kim ôm body",
            "category": "Áo len",
            "attributes": {
                "product_type_name": "Top",
                "colour_group_name": "Đen",
                "graphical_appearance_name": "Trơn",
                "detail_desc": "Áo dệt kim cổ lọ cao giữ nhiệt, phom ngắn croptop ôm sát body.",
                "styles": ["Trẻ trung"],
                "occasions": ["Dạo phố"]
            },
            "price": 149000,
            "currency": "VND",
            "image_url": "https://example.com/sp02.jpg",
            "product_url": "https://fashionai.com/sp02",
            "availability": "available"
        },
        {
            "product_id": "SP_03_PANTS_WIDE_LEG",
            "source": "external",
            "marketplace": "shopee",
            "name": "Quần tây ống rộng cạp cao lưng thun khóa trước",
            "category": "Quần dài",
            "attributes": {
                "product_type_name": "Trousers",
                "colour_group_name": "Đen",
                "graphical_appearance_name": "Trơn",
                "detail_desc": "Quần ống suông rộng rủ palazzo, cạp cao high waist xếp ly đôi che bụng dưới và đùi to.",
                "styles": ["Công sở"],
                "occasions": ["Đi làm"]
            },
            "price": 235000,
            "currency": "VND",
            "image_url": "https://example.com/sp03.jpg",
            "product_url": "https://shopee.vn/sp03",
            "availability": "available"
        },
        {
            "product_id": "SP_04_BLOUSE_PEPLUM",
            "source": "external",
            "marketplace": "shopee",
            "name": "Áo sơ mi peplum chiết eo phối tay bồng cổ vuông",
            "category": "Áo sơ mi",
            "attributes": {
                "product_type_name": "Shirt",
                "colour_group_name": "Trắng",
                "graphical_appearance_name": "Trơn",
                "detail_desc": "Phom áo peplum chiết eo xòe nhẹ phần hông, tay bồng phồng che bắp tay to, cổ vuông khoe xương quai xanh.",
                "styles": ["Tiểu thư"],
                "occasions": ["Đi làm", "Tiệc"]
            },
            "price": 195000,
            "currency": "VND",
            "image_url": "https://example.com/sp04.jpg",
            "product_url": "https://shopee.vn/sp04",
            "availability": "available"
        },
        {
            "product_id": "SP_05_SKINNY_JEANS",
            "source": "sql_server",
            "marketplace": None,
            "name": "Quần jeans skinny ôm sát cạp trễ",
            "category": "Quần dài",
            "attributes": {
                "product_type_name": "Trousers",
                "colour_group_name": "Xanh bò",
                "graphical_appearance_name": "Mài nhẹ",
                "detail_desc": "Quần bò skinny bó sát chân, cạp thấp ngang hông, co giãn mạnh.",
                "styles": ["Năng động"],
                "occasions": ["Dạo phố"]
            },
            "price": 270000,
            "currency": "VND",
            "image_url": "https://example.com/sp05.jpg",
            "product_url": "https://fashionai.com/sp05",
            "availability": "available"
        }
    ]


class TestRecommendationMLIntegration(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app).__enter__()
        self.products = create_sample_products()

    def tearDown(self):
        app.dependency_overrides.clear()
        self.client.__exit__(None, None, None)

    def test_default_feature_flag_is_heuristic(self):
        """By default without env var or headers, response must be from Heuristic engine."""
        payload = {
            "products": self.products,
            "body_shape": "apple",
            "catalog_status": {"sql_server": "ok", "external": "ok"}
        }
        res = self.client.post("/v1/recommendations", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["engine_version"], "recommendation_3.5_unified_v1")
        self.assertFalse(data["score_is_probability"])
        self.assertIn("heuristic_score_not_probability", data["warnings"])

    def test_feature_flag_enabled_via_query_param(self):
        """When ?engine=ml is supplied, response must be from AI 3.5 Random Forest."""
        payload = {
            "products": self.products,
            "body_shape": "apple",
            "catalog_status": {"sql_server": "ok", "external": "ok"}
        }
        res = self.client.post("/v1/recommendations?engine=ml", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["engine_version"], "recommendation_3.5_ml_rf_v1")
        self.assertFalse(data["score_is_probability"])
        self.assertIn("ml_model_random_forest_v1_active", data["warnings"])
        self.assertIn("no_matching_embeddings_for_sql_products", data["warnings"])

    def test_feature_flag_enabled_via_header(self):
        """When X-Recommendation-Engine: ml header is passed, response must use AI 3.5 ML."""
        payload = {
            "products": self.products,
            "body_shape": "pear",
            "catalog_status": {"sql_server": "ok", "external": "ok"}
        }
        headers = {"X-Recommendation-Engine": "ml"}
        res = self.client.post("/v1/recommendations", json=payload, headers=headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["engine_version"], "recommendation_3.5_ml_rf_v1")

    def test_feature_flag_enabled_via_environment_variable(self):
        """When FEATURE_RECOMMENDATION_ML=true is set in env, ML is used by default."""
        with patch.dict(os.environ, {"FEATURE_RECOMMENDATION_ML": "true"}):
            payload = {
                "products": self.products,
                "body_shape": "hourglass",
                "catalog_status": {"sql_server": "ok", "external": "ok"}
            }
            res = self.client.post("/v1/recommendations", json=payload)
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["engine_version"], "recommendation_3.5_ml_rf_v1")

    def test_ranking_across_all_five_shapes(self):
        """Tests that all 5 body shapes are scored, ranked, and return appropriate styling reasons."""
        shapes = ["apple", "pear", "hourglass", "rectangle", "inverted_triangle"]
        for shape in shapes:
            payload = {
                "products": self.products,
                "body_shape": shape,
                "catalog_status": {"sql_server": "ok", "external": "ok"}
            }
            res = self.client.post("/v1/recommendations?engine=ml", json=payload)
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["body_shape"], shape)
            items = data["items"]
            self.assertGreater(len(items), 0)

            # Check that items are strictly sorted descending by suitability_score
            scores = [it["suitability_score"] for it in items]
            self.assertEqual(scores, sorted(scores, reverse=True))

            # Check contract properties are preserved
            for it in items:
                self.assertIn("product_id", it)
                self.assertIn("name", it)
                self.assertIn("price", it)
                self.assertIn("source", it)
                self.assertIn("reason", it)
                self.assertIn("suitability_score", it)
                self.assertIn("score_breakdown", it)
                self.assertIn("ml_suitability_score", it["score_breakdown"])

        # Specific styling check for Inverted Triangle:
        # Puffy shoulder peplum blouse (SP_04) should be ranked below wide-leg pants (SP_03)
        res_inv = self.client.post("/v1/recommendations?engine=ml", json={
            "products": self.products,
            "body_shape": "inverted_triangle",
            "catalog_status": {"sql_server": "ok", "external": "ok"}
        }).json()
        item_ids = [it["product_id"] for it in res_inv["items"]]
        self.assertIn("SP_03_PANTS_WIDE_LEG", item_ids)
        self.assertLess(item_ids.index("SP_03_PANTS_WIDE_LEG"), item_ids.index("SP_04_BLOUSE_PEPLUM") if "SP_04_BLOUSE_PEPLUM" in item_ids else 3)

        # Specific styling check for Pear:
        # Wide-leg pants (SP_03) should be ranked above low-waist skinny jeans (SP_05)
        res_pear = self.client.post("/v1/recommendations?engine=ml", json={
            "products": self.products,
            "body_shape": "pear",
            "catalog_status": {"sql_server": "ok", "external": "ok"}
        }).json()
        pear_ids = [it["product_id"] for it in res_pear["items"]]
        self.assertIn("SP_03_PANTS_WIDE_LEG", pear_ids)
        self.assertLess(pear_ids.index("SP_03_PANTS_WIDE_LEG"), pear_ids.index("SP_05_SKINNY_JEANS") if "SP_05_SKINNY_JEANS" in pear_ids else 3)

    def test_unknown_body_shape_safe_handling(self):
        """When body_shape is unknown, ML should not fabricate an hourglass or fake label."""
        payload = {
            "products": self.products,
            "body_shape": "unknown",
            "catalog_status": {"sql_server": "ok", "external": "ok"}
        }
        res = self.client.post("/v1/recommendations?engine=ml", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["body_shape"], "unknown")
        self.assertIn("body_shape_unknown_neutral_scoring_applied", data["warnings"])
        for it in data["items"]:
            self.assertEqual(it["suitability_score"], 0.5)
            self.assertIn("Chưa xác định dáng người", it["reason"])

    def test_missing_metadata_safety(self):
        """Products with missing category, description, or color must be scored safely without crash."""
        sparse_product = {
            "product_id": "SP_SPARSE_01",
            "source": "sql_server",
            "marketplace": None,
            "name": "Đầm suông cổ chữ V",
            "category": None,
            "attributes": {
                "product_type_name": None,
                "colour_group_name": None,
                "graphical_appearance_name": None,
                "detail_desc": ""
            },
            "price": 199000,
            "currency": "VND",
            "availability": "available"
        }
        payload = {
            "products": [sparse_product],
            "body_shape": "apple",
            "catalog_status": {"sql_server": "ok", "external": "not_requested"}
        }
        res = self.client.post("/v1/recommendations?engine=ml", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["returned_count"], 1)
        item = data["items"][0]
        self.assertIsNotNone(item["suitability_score"])
        self.assertIn("hạn chế", item["reason"])

    def test_empty_catalog(self):
        """When empty products array is sent, API handles cleanly."""
        payload = {
            "products": [],
            "filters": {"sources": ["sql_server"]},
            "body_shape": "apple",
            "catalog_status": {"sql_server": "ok", "external": "ok"}
        }
        res = self.client.post("/v1/recommendations?engine=ml", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["returned_count"], 0)
        self.assertEqual(data["status"], "insufficient_matches")

    def test_no_silent_fallback_on_ml_failure(self):
        """Explicit ML inference failures must be visible; never substitute mock/heuristic results."""
        payload = {
            "products": self.products,
            "body_shape": "apple",
            "catalog_status": {"sql_server": "ok", "external": "ok"}
        }
        with patch("app.services.recommendation_scorer.RecommendationScorer.score_single_product", side_effect=RuntimeError("Simulated GPU failure")):
            with self.assertRaisesRegex(RuntimeError, "no heuristic fallback"):
                self.client.post("/v1/recommendations?engine=ml", json=payload)

    def test_analyze_and_recommend_pipeline_with_measurements_and_ml(self):
        """Tests the full pipeline: Measurements (AI 3.4) -> ML Recommendation (AI 3.5)."""
        # Bust 96, Waist 66, Hip 98 -> Hourglass shape in AI 3.4
        measurements = json.dumps({"bust": 96.0, "waist": 66.0, "hip": 98.0})
        products_json = json.dumps(self.products)

        res = self.client.post(
            "/v1/analyze-and-recommend?engine=ml",
            data={
                "products": products_json,
                "measurements": measurements,
                "preferences": "{}",
                "filters": "{}",
                "catalog_status": "{}"
            }
        )
        self.assertEqual(res.status_code, 200, res.text)
        data = res.json()
        self.assertEqual(data["body_shape"], "hourglass")
        self.assertEqual(data["engine_version"], "recommendation_3.5_ml_rf_v1")
        self.assertFalse(data["score_is_probability"])
        self.assertEqual(len(data["items"]), 3)

    def test_hm_image_endpoint_and_adult_only_csv_fallback(self):
        """Verifies real H&M image serving, 404 for missing images, and adult-only CSV fallback with real image_url."""
        audit_res = self.client.get("/v1/hm-images-audit")
        self.assertEqual(audit_res.status_code, 200)
        audit = audit_res.json()
        self.assertEqual(audit["total_csv_products"], 105100)
        self.assertEqual(audit["local_images_available"], 100)
        self.assertEqual(audit["missing_local_images"], 105000)
        self.assertGreater(audit["baby_children_excluded"], 30000)

        # Missing H&M article image must return 404, never fake data
        missing_res = self.client.get("/v1/hm-images/0108775015.jpg")
        self.assertEqual(missing_res.status_code, 404)

        # Empty SQL products -> falls back to CSV adult candidates with real images
        res = self.client.post("/v1/recommendations?engine=ml", json={
            "products": [],
            "body_shape": "pear",
            "catalog_status": {"sql_server": "ok", "external": "ok"}
        })
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["requested_count"], 3)
        self.assertEqual(data["returned_count"], 3)
        from app.services.catalog_hybrid import get_catalog
        catalog = get_catalog()
        for item in data["items"]:
            self.assertIsNotNone(item["image_url"])
            self.assertIn("/v1/hm-images/", item["image_url"])
            row = catalog.rows[catalog.lookup[item["product_id"]]]
            self.assertNotEqual(row.get("index_group_name"), "Baby/Children")
            # Fetch the served image from TestClient to verify HTTP 200 and JPEG bytes
            rel_path = "/v1/hm-images/" + item["image_url"].split("/v1/hm-images/")[1]
            img_res = self.client.get(rel_path)
            self.assertEqual(img_res.status_code, 200)
            self.assertEqual(img_res.headers["content-type"], "image/jpeg")
            self.assertGreater(len(img_res.content), 1000)

    def test_baby_children_excluded_and_low_confidence_attenuated(self):
        """Verifies Baby/Children items are excluded and low body-shape confidence attenuates shape weight."""
        baby_product = {
            "product_id": "BABY_01",
            "source": "sql_server",
            "marketplace": None,
            "name": "Đầm công chúa cho bé gái sơ sinh Baby/Children",
            "category": "Baby/Children",
            "attributes": {
                "product_type_name": "Dress",
                "colour_group_name": "Hồng",
                "graphical_appearance_name": "Trơn",
                "detail_desc": "Váy xòe chữ A cho trẻ em sơ sinh",
                "styles": ["Dễ thương"],
                "occasions": ["Dạo phố"]
            },
            "price": 150000,
            "currency": "VND",
            "image_url": "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f",
            "product_url": "https://fashionai.local/baby01",
            "availability": "available"
        }
        from app.api.routes.body_shape import get_analyze_recommend_service
        mock_svc = MagicMock()
        mock_svc.analyze.return_value = {
            "predicted_shape": "pear",
            "confidence": 0.42,
            "reliability_level": "low",
            "prediction_kind": "reference_prediction",
            "shape_verified": False,
            "confidence_is_accuracy": False,
            "image_processing": {"status": "processed_reference", "rgb_invoked": True, "reasons": []},
            "warnings": ["Dự đoán tham khảo độ tin cậy thấp."],
            "warning_codes": ["low_confidence"],
            "unknown_reasons": [],
        }
        app.dependency_overrides[get_analyze_recommend_service] = lambda: mock_svc
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (32, 64), "white").save(buf, format="JPEG")
        res = self.client.post(
            "/v1/analyze-and-recommend?engine=ml",
            files={"image": ("test.jpg", buf.getvalue(), "image/jpeg")},
            data={
                "products": json.dumps([baby_product] + self.products),
                "preferences": json.dumps({"styles": ["Công sở"]}),
                "filters": "{}",
                "catalog_status": json.dumps({"sql_server": "ok", "external": "ok"}),
            },
        )
        self.assertEqual(res.status_code, 200, res.text)
        data = res.json()
        self.assertEqual(data["requested_count"], 3)
        self.assertEqual(data["returned_count"], 3)
        self.assertIn("baby_children_products_excluded", data["warnings"])
        self.assertIn("low_body_shape_confidence_attenuated_weighting", data["warnings"])
        returned_ids = [it["product_id"] for it in data["items"]]
        self.assertNotIn("BABY_01", returned_ids)
        for it in data["items"]:
            self.assertLess(it["score_breakdown"]["shape_weight_factor"], 1.0)


if __name__ == "__main__":
    unittest.main()
