import unittest
from unittest.mock import patch,Mock
from fastapi import HTTPException
from app.services import local_fashn_client as client
class ClientBoundaryTests(unittest.TestCase):
    def test_invalid_job_does_not_make_request(self):
        with patch.object(client,'request_worker') as request:
            with self.assertRaises(HTTPException) as caught: client.job_request('GET','../secret')
            self.assertEqual(caught.exception.status_code,422);request.assert_not_called()
    def test_worker_error_is_preserved_without_credentials(self):
        response=Mock(status_code=429);response.json.return_value={'detail':{'code':'local_worker_busy','message':'CPU đang xử lý ảnh.'}}
        with patch.dict('os.environ',{'LOCAL_FASHN_BASE_URL':'http://127.0.0.1:18001'}),patch.object(client,'_headers',return_value={'X-Local-Fashn-Key':'test'}),patch('requests.Session') as session:
            session.return_value.__enter__.return_value.request.return_value=response
            with self.assertRaises(HTTPException) as caught: client.request_worker('POST','/jobs')
            self.assertEqual(caught.exception.status_code,429);self.assertEqual(caught.exception.detail['code'],'local_worker_busy')
    def test_worker_unreachable_returns_actionable_local_error(self):
        import requests
        with patch.dict('os.environ',{'LOCAL_FASHN_BASE_URL':'http://127.0.0.1:18001'}),patch.object(client,'_headers',return_value={}),patch('requests.Session') as session:
            session.return_value.__enter__.return_value.request.side_effect=requests.ConnectionError('private URL detail')
            with self.assertRaises(HTTPException) as caught: client.request_worker('GET','/status')
            self.assertEqual(caught.exception.detail['code'],'local_try_on_unavailable');self.assertNotIn('private URL',str(caught.exception.detail))
if __name__=='__main__':unittest.main()
