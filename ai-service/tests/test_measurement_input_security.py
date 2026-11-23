"""Regressions for untrusted measurement JSON inputs."""
from io import BytesIO
import json
import math
import os
import unittest
from unittest.mock import Mock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from app.api.routes import recommendation
from app.api.routes.body_shape import get_analyze_recommend_service
from app.services.body_measurements_classifier import classify_from_measurements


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


if __name__ == '__main__':
    unittest.main()
