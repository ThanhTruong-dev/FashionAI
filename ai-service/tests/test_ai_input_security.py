"""Regressions for untrusted measurement JSON and garment URL inputs."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import math
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from app.api.routes import recommendation, tryon_3d
from app.api.routes.body_shape import get_analyze_recommend_service
from app.services.analyze_recommend_service import UploadInputError
from app.services.body_measurements_classifier import classify_from_measurements
from app.services.tryon_3d_service import load_garment_image_from_url


class MeasurementInputSecurityTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {'FEATURE_RECOMMENDATION_ML': 'false'})
        self.env.start()
        app = FastAPI()
        app.include_router(recommendation.router)
        self.service = Mock()
        app.dependency_overrides[get_analyze_recommend_service] = lambda: self.service
        self.client = TestClient(app)
        image = BytesIO()
        Image.new('RGB', (10, 10)).save(image, format='PNG')
        self.image = {'image': ('person.png', image.getvalue(), 'image/png')}

    def tearDown(self):
        self.client.close()
        self.env.stop()

    def assert_rejected_before_inference(self, raw):
        response = self.client.post('/v1/analyze-and-recommend', files=self.image,
                                    data={'products': '[]', 'measurements': raw})
        self.assertEqual(response.status_code, 422, response.text)
        self.assertIn(response.json()['detail']['code'], ('invalid_measurements', 'invalid_json'))
        self.service.analyze.assert_not_called()
        self.service.analyze_shape_only.assert_not_called()

    def test_non_object_measurement_json_returns_422_instead_of_500(self):
        for raw in ('[]', '[90, 65, 92]', 'null', 'true', 'false', '90', '0', '"90"'):
            with self.subTest(raw=raw):
                self.assert_rejected_before_inference(raw)

    def test_empty_measurements_keep_the_existing_missing_input_response(self):
        for raw in ('', '{}'):
            response = self.client.post('/v1/analyze-and-recommend',
                                        data={'products': '[]', 'measurements': raw})
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json()['detail']['code'], 'missing_input')

    def test_invalid_values_in_any_measurement_return_422_before_image_inference(self):
        for name in ('bust', 'waist', 'hip'):
            for value in (True, False, [], {}, 'abc', '', 'NaN', 'Infinity', '-Infinity', '1e999', 10 ** 400):
                with self.subTest(field=name, value=str(value)[:32]):
                    values = {'bust': 90, 'waist': 65, 'hip': 92}
                    values[name] = value
                    self.assert_rejected_before_inference(json.dumps(values))

    def test_unquoted_nonfinite_and_overflow_numbers_return_422(self):
        for value in ('NaN', 'Infinity', '-Infinity', '1e999', '-1e999'):
            with self.subTest(value=value):
                self.assert_rejected_before_inference('{"bust":' + value + ',"waist":65,"hip":92}')

    def test_valid_numbers_and_numeric_strings_produce_finite_response(self):
        for values in ({'bust': 90, 'waist': 65, 'hip': 92},
                       {'bust': '90.0', 'waist': '65', 'hip': '92'}):
            response = self.client.post('/v1/analyze-and-recommend',
                                        data={'products': '[]', 'measurements': json.dumps(values)})
            self.assertEqual(response.status_code, 200, response.text)
            ratios = response.json()['analysis']['measurement_ratios']
            self.assertTrue(ratios)
            self.assertTrue(all(isinstance(v, (int, float)) and math.isfinite(v) for v in ratios.values()))

    def test_classifier_never_returns_nonfinite_ratios_for_invalid_direct_calls(self):
        for name in ('bust', 'waist', 'hip'):
            for value in (float('nan'), float('inf'), float('-inf'), 'NaN', '1e999', True, False, 10 ** 400):
                with self.subTest(field=name, value=str(value)[:32]):
                    values = {'bust': 90, 'waist': 65, 'hip': 92}
                    values[name] = value
                    result = classify_from_measurements(**values)
                    self.assertEqual(result.status, 'invalid_number')
                    self.assertEqual(result.predicted_shape, 'unknown')
                    self.assertIsNone(result.confidence)
                    self.assertEqual(result.ratios, {})
                    self.assertEqual(result.differences_cm, {})


class GarmentUrlSecurityTests(unittest.TestCase):
    def test_exact_catalog_paths_resolve_from_disk_without_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / '0823939001.jpg'
            Image.new('RGB', (8, 10), (120, 80, 40)).save(path)
            with patch('app.services.tryon_3d_service.resolve_hm_image_path', return_value=path) as resolve, \
                    patch('requests.sessions.Session.request', side_effect=AssertionError('Network forbidden')) as request:
                for url in ('/v1/hm-images/0823939001.jpg', 'v1/hm-images/0823939001.jpg',
                            'http://ai-service:8000/v1/hm-images/0823939001.jpg',
                            'https://catalog.example/v1/hm-images/0823939001.jpg'):
                    with self.subTest(url=url), load_garment_image_from_url(url) as image:
                        self.assertEqual(image.size, (8, 10))
                        self.assertEqual(image.mode, 'RGB')
                        resolve.assert_called_with('0823939001')
                request.assert_not_called()

    def test_arbitrary_urls_and_ambiguous_catalog_paths_are_rejected_without_network(self):
        urls = ('http://127.0.0.1/private.png', 'http://169.254.169.254/latest/meta-data/',
                'http://host.docker.internal:18765/garment.png', 'https://example.com/dress.jpg',
                'file:///etc/passwd', 'ftp://example.com/v1/hm-images/0823939001.jpg',
                '/private/v1/hm-images/0823939001.jpg', '/v1/hm-images/../../secret.jpg',
                '/v1/hm-images/0823939001.jpg/extra', '/v1/hm-images/0823939001.jpg?url=http://127.0.0.1',
                '/v1/hm-images/0823939001.jpg#fragment',
                'http://user:password@example.com/v1/hm-images/0823939001.jpg',
                '//example.com/v1/hm-images/0823939001.jpg', 'http://[malformed/v1/hm-images/0823939001.jpg',
                'http://example.com:invalid/v1/hm-images/0823939001.jpg')
        with patch('requests.sessions.Session.request', side_effect=AssertionError('Network forbidden')) as request, \
                patch('app.services.tryon_3d_service.resolve_hm_image_path') as resolve:
            for url in urls:
                with self.subTest(url=url), self.assertRaises(UploadInputError) as error:
                    load_garment_image_from_url(url)
                self.assertEqual(error.exception.status, 422)
                self.assertEqual(error.exception.code, 'invalid_garment_url')
            request.assert_not_called()
            resolve.assert_not_called()

    def test_missing_catalog_image_never_falls_back_to_http(self):
        with patch('app.services.tryon_3d_service.resolve_hm_image_path', return_value=None), \
                patch('requests.sessions.Session.request', side_effect=AssertionError('Network forbidden')) as request:
            with self.assertRaises(UploadInputError) as error:
                load_garment_image_from_url('http://127.0.0.1/v1/hm-images/0823939001.jpg')
            self.assertEqual(error.exception.code, 'catalog_garment_not_found')
            self.assertEqual(error.exception.status, 422)
            request.assert_not_called()

    def test_private_listener_and_redirect_receive_no_requests_from_3d_api(self):
        # A real private listener catches a reintroduced requests.get/redirect path.
        hits = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                hits.append(self.path)
                self.send_response(302)
                self.send_header('Location', f'http://127.0.0.1:{self.server.server_port}/private')
                self.end_headers()

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        worker = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': 0.05}, daemon=True)
        worker.start()
        app = FastAPI()
        service = Mock()
        app.state.tryon_3d_service = service
        app.include_router(tryon_3d.router)
        try:
            with TestClient(app) as client:
                for path in ('/garment.png', '/redirect'):
                    response = client.post('/v1/try-on-3d', data={
                        'garment_image_url': f'http://127.0.0.1:{server.server_port}{path}'})
                    self.assertEqual(response.status_code, 422, response.text)
                    self.assertEqual(response.json()['detail']['code'], 'invalid_garment_url')
            self.assertEqual(hits, [])
            service.generate.assert_not_called()
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=1)


if __name__ == '__main__':
    unittest.main()
