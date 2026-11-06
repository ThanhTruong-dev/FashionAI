"""Error/input contracts and local FashionNet smoke; not accuracy labels."""
from io import BytesIO
import unittest
from unittest.mock import Mock

from fastapi.testclient import TestClient
from PIL import Image
import numpy as np

from app.main import app
from app.api.routes.vision import get_fashionnet,get_vision
from app.services.analyze_recommend_service import ROOT,ModelUnavailableError
from app.services.vision_models import FashionNetService
from app.utils.image_utils import load_image


class VisionApiTests(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(app).__enter__()

    def tearDown(self):
        app.dependency_overrides.clear()
        self.client.__exit__(None,None,None)

    def test_missing_images_all_endpoints(self):
        for endpoint in ('/v1/fashionnet/analyze','/v1/pose','/v1/segment'):
            self.assertEqual(self.client.post(endpoint).status_code,422)

    def test_invalid_mime_and_content_all_endpoints(self):
        for endpoint in ('/v1/fashionnet/analyze','/v1/pose','/v1/segment'):
            for mime,status in [('image/png',422),('text/plain',415)]:
                self.assertEqual(self.client.post(endpoint,files={'image':('bad',b'bad',mime)}).status_code,status)

    def test_model_load_failures_503(self):
        service=Mock()
        service.analyze.side_effect=ModelUnavailableError('private-path')
        app.dependency_overrides[get_fashionnet]=lambda:service
        buffer=BytesIO()
        Image.new('RGB',(8,8)).save(buffer,format='PNG')
        with self.assertLogs('app.api.routes.vision',level='ERROR'):
            response=self.client.post('/v1/fashionnet/analyze',files={'image':('test.png',buffer.getvalue(),'image/png')})
        self.assertEqual(response.status_code,503)
        self.assertNotIn('private-path',response.text)

    def test_openapi_response_types(self):
        spec=self.client.get('/openapi.json').json()
        for name in ('FashionNetResponse','PoseResponse','SegResponse','TryOnReadiness'):
            self.assertIn(name,spec['components']['schemas'])
        content=spec['paths']['/v1/virtual-try-on']['post']['responses']['200']['content']
        self.assertEqual(set(content),{'image/png'})


@unittest.skipUnless((ROOT/'models/fashionnet.pt').is_file() and (ROOT/'uploads/ao.jpg').is_file(),'Local FashionNet weights/product image required')
class RealFashionNetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service=FashionNetService()

    def test_repeat_top_labels_and_embedding_norm(self):
        with load_image(ROOT/'uploads/ao.jpg') as image:
            first=self.service.analyze(image,True)
            second=self.service.analyze(image,True)
        self.assertEqual(first,second)
        self.assertEqual(set(first['attributes']),{'type','colour','pattern'})
        self.assertEqual(len(first['embedding']),256)
        self.assertAlmostEqual(float(np.linalg.norm(first['embedding'])),1.,places=5)
        self.assertFalse(first['confidence_is_accuracy'])


if __name__=='__main__':
    unittest.main()
