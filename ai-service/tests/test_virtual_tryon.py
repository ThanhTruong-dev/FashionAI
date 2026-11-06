"""Only software input/error checks; no synthetic try-on outputs or metrics."""
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock,patch

from fastapi.testclient import TestClient
from PIL import Image,ImageDraw

from app.main import app
from app.api.routes.virtual_tryon import get_service
from app.services.analyze_recommend_service import ROOT,UploadInputError
from app.services.upload_images import decode_upload
from app.services.virtual_tryon import TryOnUnavailable,VirtualTryOnService,local_path,readiness,validate_mask


def png(image):
    stream=BytesIO()
    image.save(stream,format='PNG')
    return stream.getvalue()


class TryOnTests(unittest.TestCase):
    def setUp(self):
        self.person=Image.new('RGB',(40,80),'gray')
        self.mask=Image.new('RGB',(40,80),'black')
        ImageDraw.Draw(self.mask).rectangle((10,20,30,45),fill='white')
        self.client=TestClient(app).__enter__()
        self.files={name:(name+'.png',png(im),'image/png') for name,im in
                    [('person_image',self.person),('garment_image',self.person),('mask_image',self.mask)]}

    def tearDown(self):
        app.dependency_overrides.clear()
        self.client.__exit__(None,None,None)
        self.person.close()
        self.mask.close()

    def test_missing_configuration_is_explicit_blocked(self):
        state=readiness(ROOT/'models/virtual_tryon/does-not-exist.json')
        self.assertFalse(state['available'])
        self.assertIn('model_assets_not_configured',state['blockers'])

    def test_valid_request_returns_503_no_preview_when_assets_missing(self):
        response=self.client.post('/v1/virtual-try-on',files=self.files)
        self.assertEqual(response.status_code,503,response.text)
        self.assertEqual(response.json()['detail']['code'],'try_on_unavailable')
        self.assertNotIn('image/png',response.headers['content-type'])

    def test_readiness_is_available_without_loading_diffusion(self):
        response=self.client.get('/v1/virtual-try-on/readiness')
        self.assertEqual(response.status_code,200)
        self.assertFalse(response.json()['real_inference_verified'])

    def test_mask_size_blank_full_gray_rejected(self):
        for size,colour,code in [((20,20),'black','mask_size_mismatch'),((40,80),'black','invalid_garment_mask'),
                                 ((40,80),'white','invalid_garment_mask'),((40,80),'gray','invalid_garment_mask')]:
            with Image.new('RGB',size,colour) as mask:
                with self.assertRaises(UploadInputError) as ctx:
                    validate_mask(self.person,mask)
                self.assertEqual(ctx.exception.code,code)

    def test_valid_mask_is_only_structural_not_semantic_quality(self):
        self.assertGreater(validate_mask(self.person,self.mask),0)

    def test_missing_fields_and_out_of_range_options(self):
        self.assertEqual(self.client.post('/v1/virtual-try-on').status_code,422)
        for name,value in [('seed',-1),('steps',51),('steps',9)]:
            self.assertEqual(self.client.post('/v1/virtual-try-on',files=self.files,data={name:value}).status_code,422)

    def test_mime_mismatch_and_malformed_images(self):
        for raw,mime in [(png(self.person),'image/jpeg'),(b'bad','image/png')]:
            with self.assertRaises(UploadInputError) as ctx:
                decode_upload(BytesIO(raw),mime)
            self.assertEqual(ctx.exception.status,422)

    def test_oversized_upload_and_unsupported_mime(self):
        for raw,mime,status in [(b'x'*(10*1024*1024+1),'image/png',413),(b'bad','image/gif',415)]:
            with self.assertRaises(UploadInputError) as ctx:
                decode_upload(BytesIO(raw),mime)
            self.assertEqual(ctx.exception.status,status)

    def test_worker_failure_is_sanitized(self):
        service=Mock()
        service.generate.side_effect=RuntimeError('PRIVATE-PATH')
        app.dependency_overrides[get_service]=lambda:service
        with self.assertLogs('app.api.routes.virtual_tryon',level='ERROR'):
            response=self.client.post('/v1/virtual-try-on',files=self.files)
        self.assertEqual(response.status_code,500)
        self.assertNotIn('PRIVATE-PATH',response.text)

    def test_scoped_paths_and_invalid_configuration(self):
        with self.assertRaises(ValueError):
            local_path('../escape')
        with tempfile.TemporaryDirectory(dir=ROOT/'validation') as tmp:
            path=Path(tmp)/'config.json'
            path.write_text('{}',encoding='utf-8')
            self.assertIn('invalid_vto_configuration',readiness(path)['blockers'])


if __name__=='__main__':
    unittest.main()
