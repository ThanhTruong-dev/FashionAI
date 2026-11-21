"""Regression for H&M audience metadata across the strict recommendation contract."""
from copy import deepcopy
import unittest

from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import app
from app.schemas.recommendation import Attributes, RecommendationRequest, RecommendationResponse
from app.services.catalog_hybrid import get_catalog, csv_candidates
from app.services.unified_recommendation import recommend


class AttributeContractTests(unittest.TestCase):
    def test_merchant_without_hm_audience_remains_valid(self):
        self.assertIsNone(Attributes.model_validate({}).index_group_name)
        self.assertIsNone(Attributes.model_validate({'index_group_name': None}).index_group_name)

    def test_hm_audience_is_preserved(self):
        for audience in ('Ladieswear', 'Menswear', 'Divided', 'Baby/Children'):
            attrs = Attributes.model_validate({'index_group_name': audience})
            self.assertEqual(attrs.model_dump()['index_group_name'], audience)

    def test_contract_stays_strict(self):
        for attrs in ({'index_group_name': 123}, {'index_group_name': ''},
                      {'index_group_name': 'x' * 201}, {'unrecognized_attribute': 'value'}):
            with self.subTest(attrs=attrs), self.assertRaises(ValidationError):
                Attributes.model_validate(attrs)

    def test_child_audience_is_filtered_without_rewriting_metadata(self):
        payload = {'products': [{
            'product_id': 'SOFTWARE_CHILD_AUDIENCE_FIXTURE', 'source': 'sql_server',
            'name': 'Garment fixture', 'availability': 'available',
            'attributes': {'index_group_name': 'Baby/Children'},
            'image_url': 'https://example.com/unit-test.jpg',
        }], 'filters': {'sources': ['sql_server']}}
        before = deepcopy(payload)
        result = recommend(RecommendationRequest.model_validate(payload), engine_override='heuristic')
        self.assertEqual(result['returned_count'], 0)
        self.assertIn('baby_children_products_excluded', result['warnings'])
        self.assertEqual(payload, before)


class RealHmResponseContractTests(unittest.TestCase):
    def test_raw_ranking_matches_serialized_top_three_with_real_images(self):
        payload = {'products': [], 'body_shape': 'rectangle'}
        request = RecommendationRequest.model_validate(payload)
        catalog = get_catalog()
        candidates, _ = csv_candidates(request.preferences)
        self.assertGreaterEqual(len(candidates), 3)
        with TestClient(app) as client:
            for engine in ('heuristic', 'ml'):
                with self.subTest(engine=engine):
                    raw = recommend(request, engine_override=engine, include_hm_catalog=True)
                    expected = RecommendationResponse.model_validate(raw).model_dump(mode='json')
                    response = client.post('/v1/recommendations', params={'engine': engine},
                                           headers={'X-Include-Hm-Catalog': 'true'}, json=payload)
                    self.assertEqual(response.status_code, 200, response.text)
                    result = response.json()
                    self.assertEqual(result, expected)
                    self.assertEqual(result['returned_count'], 3)
                    self.assertEqual([p['rank'] for p in result['items']], [1, 2, 3])
                    for item in result['items']:
                        row = catalog.rows[catalog.lookup[item['product_id']]]
                        self.assertEqual(item['attributes']['index_group_name'], row['index_group_name'])
                        self.assertNotEqual(row['index_group_name'], 'Baby/Children')
                        self.assertIsNone(item['price'])
                        image = client.get('/v1/hm-images/' + item['product_id'] + '.jpg')
                        self.assertEqual(image.status_code, 200)
                        self.assertEqual(image.headers['content-type'], 'image/jpeg')
                        self.assertGreater(len(image.content), 1000)


class MetadataExplanationTests(unittest.TestCase):
    def test_translated_title_fallback_still_has_limited_metadata(self):
        from app.services.recommendation_scorer import get_recommendation_scorer
        title = 'Đầm suông cổ chữ V'
        product = {'product_name': title, 'detail_desc': title,
                   'attributes': {'detail_desc': '', 'product_type_name': None}}
        result = get_recommendation_scorer().score_single_product(product, 'apple')
        self.assertTrue(result['is_metadata_limited'])
        self.assertIsNotNone(result['suitability_score'])

    def test_explicit_description_is_not_marked_as_title_fallback(self):
        from app.services.recommendation_scorer import get_recommendation_scorer
        product = {'product_name': 'QA wrap dress', 'attributes': {
            'product_type_name': 'Dress',
            'detail_desc': 'Wrap dress with V-neck, tie waist and flared midi skirt.'}}
        result = get_recommendation_scorer().score_single_product(product, 'apple')
        self.assertFalse(result['is_metadata_limited'])


if __name__ == '__main__':
    unittest.main()
