"""Regressions for untrusted garment URL inputs to 3D Try-On."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from app.api.routes import tryon_3d
from app.services.analyze_recommend_service import UploadInputError
from app.services.tryon_3d_service import load_garment_image_from_url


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
