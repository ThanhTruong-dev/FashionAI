"""HTTP contract/privacy tests. Stub image classification, REAL H&M ranking.

This suite tests API behavior, not body-shape accuracy. Real YOLO/ResNet HTTP
smoke tests are run separately by test_analyze_recommend_http.py.
"""
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.api.routes.body_shape import get_analyze_recommend_service
from app.services.analyze_recommend_service import AnalyzeRecommendService, ROOT


def image_bytes(format='PNG'):
    out = BytesIO()
    Image.new('RGB', (40, 80), '#596679').save(out, format=format)
    return out.getvalue()


class SessionFixture:
    """Only the classifier is stubbed; product results use the real engine."""
    def __init__(self, engine):
        self.engine = engine
        self.label, self.confidence, self.level = 'rectangle', .5480589270591736, 'low'
        self.paths = []
        self.fail = False

    def run(self, source, folder, taste, *, legacy_folder, rgb_trace_folder):
        self.paths.append(source)
        for path in (folder, legacy_folder, rgb_trace_folder):
            path.mkdir()
            (path/'private_trace.json').write_text('{}', encoding='utf-8')
        if self.fail:
            raise RuntimeError('private server path C:/private/model.pt')
        known = self.label != 'unknown'
        rec = self.engine.recommend(dict(taste, body_shape=self.label, body_shape_source='predicted' if known else 'unknown',
            body_shape_confidence=self.confidence if known else None, reliability_level=self.level,
            body_observability='uncertain' if known else 'unsuitable', top_k=10))
        return {'status': 'completed', 'predicted_shape': self.label, 'confidence': self.confidence if known else None,
                'reliability_level': self.level, 'warnings': ['reference_prediction_not_verified_anatomy'],
                'classification': {'prediction_status': 'reference_prediction' if known else 'unknown',
                    'warning_messages_vi': ['Dự đoán tham khảo, chưa xác minh.'], 'unknown_reasons': [] if known else ['no_person']},
                'image_processing': {'status': 'processed_reference' if known else 'input_rejected', 'rgb_invoked': known,
                                     'reasons': ['ambiguous_rgb_softmax'] if known else ['no_person'], 'private_path': str(source)},
                'recommendation_handoff': {'mode': 'reference_shape_and_preferences' if known else 'preferences_only'},
                'recommendations': rec, 'assets': {'private': str(source)}, 'source': str(source)}


class AnalyzeRecommendAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from experiments.ai_stylist_v2.recommendation import ReferenceRecommendationEngine
        cls.engine = ReferenceRecommendationEngine()

    def setUp(self):
        (ROOT/'uploads').mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix='_api_test_', dir=ROOT/'uploads')
        self.bases = tuple(Path(self.temp.name)/str(i) for i in range(3))
        self.session = SessionFixture(self.engine)
        self.factory = Mock(return_value=self.session)
        self.service = AnalyzeRecommendService(self.factory, self.bases)
        app.dependency_overrides[get_analyze_recommend_service] = lambda: self.service
        self.client_context = TestClient(app)
        self.client = self.client_context.__enter__()
        self.taste = {'preferences': {'product_types': ['Dress', 'Blouse'], 'colours': ['White']},
                      'filters': {'audiences': ['Ladieswear', 'Divided']}}

    def tearDown(self):
        self.client_context.__exit__(None, None, None)
        app.dependency_overrides.clear()
        self.service.close()
        self.assertTrue(Path(self.temp.name).resolve().is_relative_to(ROOT/'uploads'))
        self.temp.cleanup()

    def post(self, raw=None, content=None, mime='image/png', name='image.png'):
        data = {} if raw is None else {'preferences': raw}
        return self.client.post('/analyze-and-recommend', data=data,
                                files={'image': (name, image_bytes() if content is None else content, mime)})

    def assert_clean(self):
        for base in self.bases:
            self.assertFalse(base.exists() and any(base.iterdir()))

    def test_valid_upload_returns_reference_and_real_products(self):
        response = self.post(json.dumps(self.taste))
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data['predicted_shape'], 'rectangle')
        self.assertEqual(data['recommendations']['returned_count'], 10)
        for p in data['recommendations']['items']:
            row = self.engine.base.catalog.rows[self.engine.base.catalog.lookup[p['product_id']]]
            self.assertEqual(p['name'], row['prod_name'])
        self.assert_clean()

    def test_low_confidence_reaches_engine_with_positive_shape_budget(self):
        data = self.post().json()
        self.assertEqual(data['confidence'], .5480589270591736)
        self.assertEqual(data['reliability_level'], 'low')
        self.assertEqual(data['image_processing']['reasons'], [])
        self.assertGreater(data['recommendations']['body_shape_policy']['effective_budget'], 0)
        self.assertFalse(data['confidence_is_accuracy'])
        self.assertFalse(data['shape_verified'])

    def test_unknown_still_recommends_using_preferences(self):
        self.session.label = 'unknown'
        data = self.post(json.dumps(self.taste)).json()
        self.assertEqual(data['predicted_shape'], 'unknown')
        self.assertIsNone(data['confidence'])
        self.assertEqual(data['recommendations']['returned_count'], 10)
        self.assertEqual(data['recommendations']['body_shape_policy']['effective_budget'], 0)
        self.assertEqual(data['recommendation_mode'], 'preferences_only')

    def test_preferences_can_be_missing_empty_object_or_null(self):
        for raw in (None, '', ' ', '{}', 'null'):
            with self.subTest(raw=raw):
                response = self.post(raw)
                self.assertEqual(response.status_code, 200, response.text)
        self.factory.assert_called_once()
        self.assert_clean()

    def test_invalid_image_bytes_rejected_before_session_load(self):
        r = self.post(content=b'not an image')
        self.assertEqual(r.status_code, 422)
        self.assertEqual(r.json()['detail']['code'], 'invalid_image')
        self.factory.assert_not_called()
        self.assert_clean()

    def test_empty_file_rejected(self):
        r = self.post(content=b'')
        self.assertEqual(r.status_code, 422)
        self.assertEqual(r.json()['detail']['code'], 'empty_image')
        self.assert_clean()

    def test_unsupported_mime_and_disguised_gif_rejected(self):
        self.assertEqual(self.post(mime='text/plain').status_code, 415)
        self.assertEqual(self.post(content=image_bytes('GIF')).status_code, 422)
        self.factory.assert_not_called()
        self.assert_clean()

    def test_oversized_upload_rejected_and_cleaned(self):
        r = self.post(content=b'x'*(10*1024*1024+1))
        self.assertEqual(r.status_code, 413)
        self.assertEqual(r.json()['detail']['code'], 'image_too_large')
        self.assert_clean()

    def test_animated_png_rejected(self):
        stream = BytesIO()
        Image.new('RGB', (40, 80), 'red').save(stream, format='PNG', save_all=True,
            append_images=[Image.new('RGB', (40, 80), 'blue')], duration=100, loop=0)
        self.assertEqual(self.post(content=stream.getvalue()).status_code, 422)
        self.assert_clean()

    def test_existing_pixel_limit_is_enforced(self):
        with patch('app.utils.image_utils.MAX_IMAGE_PIXELS', 100):
            self.assertEqual(self.post().status_code, 422)
        self.assert_clean()

    def test_malformed_or_nonobject_preferences_rejected(self):
        for raw in ('{', '[]', '"path"', '42'):
            with self.subTest(raw=raw):
                self.assertEqual(self.post(raw).status_code, 422)
        self.assert_clean()

    def test_preferences_cannot_spoof_shape_or_include_paths(self):
        for key in ('body_shape', 'confidence', 'reliability_level', 'image_path'):
            self.assertEqual(self.post(json.dumps({key: 'C:/private/secret.jpg'})).status_code, 422)
        self.assert_clean()

    def test_unknown_catalog_preference_returns_422_not_500(self):
        r = self.post(json.dumps({'preferences': {'colours': ['not_a_catalog_colour']}}))
        self.assertEqual(r.status_code, 422)
        self.assertEqual(r.json()['detail']['code'], 'invalid_preferences')
        self.assert_clean()

    def test_no_file_or_server_path_json_is_not_accepted(self):
        self.assertEqual(self.client.post('/analyze-and-recommend').status_code, 422)
        r = self.client.post('/analyze-and-recommend', json={'image_path': 'C:/private/secret.jpg'})
        self.assertEqual(r.status_code, 422)

    def test_filename_traversal_is_ignored(self):
        r = self.post(name='../../weights/yolov8n-pose.pt')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.session.paths[0].name, 'input.png')
        self.assertTrue(self.session.paths[0].is_relative_to(self.bases[0]))
        self.assert_clean()

    def test_checkpoint_or_catalog_load_failure_is_503_and_retryable(self):
        self.factory.side_effect = FileNotFoundError('C:/private/model.pt')
        with self.assertLogs('app.api.routes.body_shape', level='ERROR'):
            r = self.post()
        self.assertEqual(r.status_code, 503)
        self.assertNotIn('C:/private', r.text)
        self.assertIsNone(self.service._session)
        self.assert_clean()

    def test_inference_error_is_sanitized_and_all_traces_removed(self):
        self.session.fail = True
        with self.assertLogs('app.api.routes.body_shape', level='ERROR'):
            r = self.post()
        self.assertEqual(r.status_code, 500)
        self.assertNotIn('C:/private', r.text)
        self.assert_clean()

    def test_response_has_no_server_paths_prices_or_product_urls(self):
        r = self.post()
        self.assertNotIn(str(ROOT).replace('\\', '\\\\'), r.text)
        self.assertNotIn('private_trace', r.text)
        self.assertNotIn('assets', r.json())
        for p in r.json()['recommendations']['items']:
            self.assertFalse({'price', 'image_url', 'source'} & p.keys())

    def test_cached_session_survives_two_requests(self):
        self.assertEqual(self.post().status_code, 200)
        self.assertEqual(self.post().status_code, 200)
        self.factory.assert_called_once()
        self.assertEqual(len(self.session.paths), 2)
        self.assert_clean()

    def test_parallel_requests_share_one_cached_session(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.post().status_code, range(2)))
        self.assertEqual(results, [200, 200])
        self.factory.assert_called_once()
        self.assert_clean()

    def test_health_and_existing_routes_preserved(self):
        self.assertEqual(self.client.get('/health').json(), {'status': 'ok'})
        self.assertEqual(self.client.post('/analyze-body').status_code, 501)
        self.assertEqual(self.client.post('/clip-score').status_code, 501)
        self.factory.assert_not_called()

    def test_openapi_documents_multipart_and_response_fields(self):
        schema = self.client.get('/openapi.json').json()
        operation = schema['paths']['/analyze-and-recommend']['post']
        self.assertIn('multipart/form-data', operation['requestBody']['content'])
        props = schema['components']['schemas']['AnalyzeAndRecommendResponse']['properties']
        self.assertTrue({'predicted_shape', 'confidence', 'reliability_level', 'recommendations'} <= props.keys())


if __name__ == '__main__':
    unittest.main()
