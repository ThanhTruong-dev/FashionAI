from copy import deepcopy
import io
import json
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.api.routes.body_shape import get_analyze_recommend_service
from app.schemas.recommendation import RecommendationRequest
from app.services.analyze_recommend_service import ModelUnavailableError
from app.services.unified_recommendation import recommend, RULES
from unified_fixtures import mock_request


class UnifiedRankingTests(unittest.TestCase):
    def rank(self, payload):
        return recommend(RecommendationRequest.model_validate(payload))

    def test_mixed_sources_same_score_and_collision_safe(self):
        result = self.rank(mock_request())
        self.assertEqual(len(result['items']), 3)
        self.assertEqual(len({p['product_key'] for p in result['items']}), 3)
        self.assertEqual(len({p['score'] for p in result['items']}), 1)
        self.assertEqual({p['source'] for p in result['items']}, {'sql_server', 'external'})

    def test_all_five_shapes_add_only_evidenced_bounded_bonus(self):
        for shape in RULES['shape_rules']:
            payload = mock_request()
            payload['body_shape'] = shape
            result = self.rank(payload)
            self.assertGreater(result['items'][0]['score_breakdown']['shape_points'], 0)
            self.assertTrue(all(p['score_breakdown']['shape_points'] <= .1 for p in result['items']))

    def test_preferences_override_shape_and_source(self):
        payload = mock_request()
        payload.update(body_shape='apple', preferences={'product_types': ['Trousers']})
        result = self.rank(payload)
        self.assertTrue(all(p['attributes']['product_type_name'] == 'Trousers' for p in result['items'][:3]))

    def test_missing_attributes_no_fabricated_shape_reason(self):
        payload = mock_request()
        payload['body_shape'] = 'apple'
        for p in payload['products']:
            p['attributes'] = {}
        result = self.rank(payload)
        self.assertTrue(all(p['score'] == 0 for p in result['items']))

    def test_stock_and_failed_source_are_hard_filters(self):
        payload = mock_request()
        payload['catalog_status']['external'] = 'error'
        payload['products'][0]['availability'] = 'unavailable'
        payload['products'][1]['availability'] = 'unknown'
        result = self.rank(payload)
        self.assertEqual(result['returned_count'], 3)
        self.assertTrue(all(p['source'] == 'sql_server' for p in result['items']))

    def test_price_missing_price_exclusions_and_category(self):
        payload = mock_request()
        payload['products'][2]['price'] = None
        payload['filters'] = dict(min_price=120000, max_price=130000, categories=['CLOTHING'],
                                  sources=['sql_server'], exclude_product_keys=['sql_server:003'])
        self.assertEqual(self.rank(payload)['returned_count'], 0)

    def test_repeat_order_duplicate_first_wins_no_input_mutation(self):
        payload = mock_request()
        payload['products'].append(deepcopy(payload['products'][0]))
        before = deepcopy(payload)
        self.assertEqual(self.rank(payload), self.rank(payload))
        self.assertEqual(before, payload)
        self.assertIn('duplicate_product_keys_first_wins', self.rank(payload)['warnings'])

    def test_excluding_recent_top_three_rotates_to_next_ranked_products(self):
        payload = mock_request()
        first = self.rank(payload)
        payload.setdefault('filters', {})['exclude_product_keys'] = [item['product_key'] for item in first['items']]

        next_result = self.rank(payload)

        self.assertEqual(next_result['returned_count'], 3)
        self.assertTrue(set(item['product_key'] for item in first['items']).isdisjoint(
            item['product_key'] for item in next_result['items']))

    def test_top_n_is_honored_by_ml_and_heuristic_and_defaults_to_three(self):
        default_payload = mock_request()
        default_result = recommend(RecommendationRequest.model_validate(default_payload), engine_override='heuristic')
        self.assertEqual(default_result['requested_count'], 3)
        self.assertEqual(default_result['returned_count'], 3)

        payload = mock_request()
        payload['top_n'] = 5
        request = RecommendationRequest.model_validate(payload)
        for engine in ('heuristic', 'ml'):
            with self.subTest(engine=engine):
                result = recommend(request, engine_override=engine)
                self.assertEqual(result['requested_count'], 5)
                self.assertEqual(result['returned_count'], 5)
                self.assertEqual([item['rank'] for item in result['items']], [1, 2, 3, 4, 5])


class UnifiedApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app).__enter__()
        stream = io.BytesIO()
        Image.new('RGB', (10, 10)).save(stream, format='PNG')
        self.files = {'image': ('test.png', stream.getvalue(), 'image/png')}

    def tearDown(self):
        app.dependency_overrides.clear()
        self.client.__exit__(None, None, None)

    def test_invalid_contract(self):
        for key, value in [('price', -1), ('price', True), ('price', '123'), ('product_id', 1),
                           ('marketplace', None), ('product_url', 'file:///secret'), ('currency', 'USD')]:
            payload = mock_request()
            payload['products'][5][key] = value
            with self.subTest(key=key, value=value):
                self.assertEqual(self.client.post('/v1/recommendations', json=payload).status_code, 422)

    def test_empty_catalog_and_missing_catalog_are_distinct(self):
        self.assertEqual(self.client.post('/v1/recommendations', json={}).status_code, 422)
        result = self.client.post('/v1/recommendations', json={'products': [], 'filters': {'sources': ['sql_server']}}).json()
        self.assertEqual(result['returned_count'], 0)
        self.assertEqual(result['status'], 'insufficient_matches')

    def test_top_n_contract_and_multipart_route(self):
        for top_n in (0, 6):
            payload = mock_request()
            payload['top_n'] = top_n
            with self.subTest(top_n=top_n):
                self.assertEqual(self.client.post('/v1/recommendations', json=payload).status_code, 422)

        service = Mock()
        service.analyze.return_value = dict(predicted_shape='unknown', confidence=None, reliability_level='low',
            prediction_kind='unknown', shape_verified=False, confidence_is_accuracy=False,
            image_processing={'status': 'processed', 'rgb_invoked': True, 'reasons': []},
            warnings=[], warning_codes=[], unknown_reasons=[], reasons=[])
        app.dependency_overrides[get_analyze_recommend_service] = lambda: service
        response = self.client.post('/v1/analyze-and-recommend', files=self.files,
            data={'products': json.dumps(mock_request()['products']), 'top_n': '4'})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['requested_count'], 4)
        self.assertEqual(response.json()['returned_count'], 4)

    def test_invalid_multipart_before_inference(self):
        for field, value in [('products', '{'), ('products', '{}'), ('preferences', '[]'),
                             ('filters', '{"min_price":2,"max_price":1}')]:
            data = {'products': json.dumps(mock_request()['products'])}
            data[field] = value
            self.assertEqual(self.client.post('/v1/analyze-and-recommend', files=self.files, data=data).status_code, 422)

    def test_five_predicted_shapes_propagate_without_becoming_verified(self):
        for shape in RULES['shape_rules']:
            result = dict(predicted_shape=shape, confidence=.8, reliability_level='medium',
                          prediction_kind='reference_prediction', shape_verified=False, confidence_is_accuracy=False,
                          image_processing={'status': 'processed', 'rgb_invoked': True, 'reasons': []},
                          warnings=[], warning_codes=[], unknown_reasons=[])
            service = Mock()
            service.analyze.return_value = result
            app.dependency_overrides[get_analyze_recommend_service] = lambda: service
            response = self.client.post('/v1/analyze-and-recommend', files=self.files,
                data={'products': json.dumps(mock_request()['products'])})
            self.assertEqual(response.status_code, 200, response.text)
            body = response.json()
            self.assertEqual(body['body_shape'], shape)
            self.assertEqual(body['body_shape_source'], 'predicted')
            self.assertFalse(body['shape_verified'])
            self.assertLessEqual(body['items'][0]['score_breakdown']['shape_points'], .05 * .6 * .8)

    def test_rejected_non_person_image_returns_422_without_recommending(self):
        service = Mock()
        service.analyze.return_value = dict(
            predicted_shape='unknown',
            confidence=None,
            reliability_level='low',
            prediction_kind='unknown',
            shape_verified=False,
            confidence_is_accuracy=False,
            image_processing={'status': 'input_rejected', 'rgb_invoked': False, 'reasons': ['no_person']},
            warnings=['Không phát hiện được người trong ảnh.'],
            warning_codes=['no_person'],
            unknown_reasons=['no_person'],
        )
        app.dependency_overrides[get_analyze_recommend_service] = lambda: service
        response = self.client.post(
            '/v1/analyze-and-recommend',
            files=self.files,
            data={'products': json.dumps(mock_request()['products'])},
        )
        self.assertEqual(response.status_code, 422, response.text)
        detail = response.json()['detail']
        self.assertEqual(detail['code'], 'no_person')
        self.assertIn('Không phát hiện được người trong ảnh', detail['message'])

    def test_crouched_image_returns_422_before_ranking(self):
        service = Mock()
        service.analyze.return_value = {
            "image_processing": {"status": "input_rejected", "reasons": ["non_standing_pose"]},
            "unknown_reasons": ["non_standing_pose"],
        }
        app.dependency_overrides[get_analyze_recommend_service] = lambda: service
        with patch("app.api.routes.recommendation.recommend") as rank:
            response = self.client.post(
                "/v1/analyze-and-recommend",
                files=self.files,
                data={"products": json.dumps(mock_request()["products"])},
            )
        self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(response.json()["detail"]["code"], "non_standing_pose")
        self.assertIn("đứng thẳng", response.json()["detail"]["message"])
        rank.assert_not_called()

    def test_model_errors(self):
        for exception, status in [(ModelUnavailableError('test'), 503), (RuntimeError('private-path'), 500)]:
            service = Mock()
            service.analyze.side_effect = exception
            app.dependency_overrides[get_analyze_recommend_service] = lambda: service
            response = self.client.post('/v1/analyze-and-recommend', files=self.files,
                                       data={'products': '[]'})
            self.assertEqual(response.status_code, status)
            self.assertNotIn('private-path', response.text)


if __name__ == '__main__':
    unittest.main()
