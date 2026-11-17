import unittest
from unittest.mock import patch
from io import BytesIO
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from app.api.routes import tryon_2d

class LocalJobTransportTests(unittest.TestCase):
    def setUp(self):
        self.app=FastAPI();self.app.include_router(tryon_2d.router);self.client=TestClient(self.app)
        b=BytesIO();Image.new('RGB',(50,80),'gray').save(b,format='PNG');self.image=b.getvalue()
    def test_job_uses_validated_local_images_and_resolved_category(self):
        with patch.object(tryon_2d.local_fashn_client,'create_job',return_value={'job_id':'a'*32,'status':'queued'}) as submit:
            response=self.client.post('/v1/try-on-2d/jobs',files={'person_image':('p.png',self.image,'image/png'),'garment_image':('g.png',self.image,'image/png')},data={'category':'auto','garment_name':'Malta dress'})
            self.assertEqual(response.status_code,202);self.assertEqual(submit.call_args.args[2],'dress')
    def test_invalid_upload_not_sent_to_worker(self):
        with patch.object(tryon_2d.local_fashn_client,'create_job') as submit:
            response=self.client.post('/v1/try-on-2d/jobs',files={'person_image':('p.png',b'bad','image/png'),'garment_image':('g.png',self.image,'image/png')})
            self.assertEqual(response.status_code,422);submit.assert_not_called()
    def test_poll_cancel_preserve_job_identity(self):
        with patch.object(tryon_2d.local_fashn_client,'job_request',return_value={'job_id':'a'*32,'status':'running'}) as forward:
            self.assertEqual(self.client.get('/v1/try-on-2d/jobs/'+'a'*32).status_code,200)
            self.assertEqual(forward.call_args.args,('GET','a'*32))
            self.assertEqual(self.client.delete('/v1/try-on-2d/jobs/'+'a'*32).status_code,200)
            self.assertEqual(forward.call_args.args,('DELETE','a'*32))
if __name__=='__main__':unittest.main()
