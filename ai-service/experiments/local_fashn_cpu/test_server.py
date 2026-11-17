"""Local API tests; no pretrained model is loaded or invoked."""
from io import BytesIO
import json
import hashlib
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image
from app.services.local_fashn_runtime import LocalFashnBusyError, LocalFashnConfig, LocalFashnRuntime
from experiments.local_fashn_cpu.server import create_app


class FakeRuntime:
    def __init__(self, folder):
        self.config = SimpleNamespace(jobs_dir=folder / 'jobs', dynamic_int8=False)
        self.active = True
        self.states, self.calls, self.busy = {}, [], False

    def readiness(self):
        return dict(configured=True, available_memory_gib=3, min_available_memory_gib=1.5,
                    memory_sufficient=True, missing_assets=['C:/private/asset'], busy=self.busy)

    def start(self, **kwargs):
        if self.busy:
            raise LocalFashnBusyError('private process detail')
        self.calls.append(kwargs)
        for key in ('person_path', 'garment_path'):
            with Image.open(kwargs[key]) as image:
                assert image.format == 'PNG' and image.mode == 'RGB'
        job_id = uuid4().hex
        self.states[job_id] = dict(job_id=job_id, status='queued', stage='starting', steps=20,
                                  category=kwargs['category'], output_path='C:/private/result.png',
                                  log_path='C:/private/log', real_inference_verified=False)
        return self.states[job_id]

    def get(self, job_id):
        return self.states[job_id]

    def is_active(self, job_id):
        return self.active and self.states[job_id]['status'] in {'queued', 'running'}

    def cancel(self, job_id):
        self.states[job_id].update(status='cancelled', stage='cancelled')
        return self.states[job_id]

    def complete(self, job_id):
        folder = self.config.jobs_dir / job_id
        folder.mkdir(parents=True)
        output = folder / 'result.png'
        Image.new('RGB', (40, 60), 'blue').save(output)
        self.states[job_id].update(status='succeeded', stage='complete', completed_steps=20,
                                  total_steps=20, inference_seconds=2.5, output_path=str(output),
                                  real_inference_verified=True, seed=42, guidance_scale=1.5,
                                  output_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                                  quantization='dynamic_int8_linear' if self.config.dynamic_int8 else 'none')


class ServerTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parent
        self.temp = tempfile.TemporaryDirectory(prefix='server-test-', dir=root)
        self.folder = Path(self.temp.name).resolve()
        self.assertTrue(self.folder.is_relative_to(root))
        self.key = 'test-key-' + 'k' * 40
        self.key_path = self.folder / 'worker.key'
        self.key_path.write_text(self.key, encoding='utf-8')
        self.runtime = FakeRuntime(self.folder)
        self.inputs = self.folder / 'inputs'
        self.client = TestClient(create_app(runtime=self.runtime, key_path=self.key_path, inputs_dir=self.inputs, cache_dir=self.folder / 'cache'))
        self.client.__enter__()
        self.headers = {'X-Local-Fashn-Key': self.key}
        raw = BytesIO()
        Image.new('RGBA', (40, 60), (200, 100, 50, 220)).save(raw, format='PNG')
        self.raw = raw.getvalue()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.temp.cleanup()

    def submit(self, *, garment_raw=None, **data):
        return self.client.post('/jobs', headers=self.headers,
                                files={'person_image': ('../../person.png', self.raw, 'image/png'),
                                       'garment_image': ('garment.png', garment_raw or self.raw, 'image/png')},
                                data={'category': 'upper', **data})

    def test_authentication_before_upload_and_private_status(self):
        for path in ('/health', '/status'):
            self.assertEqual(self.client.get(path).status_code, 401)
            self.assertEqual(self.client.get(path, headers={'X-Local-Fashn-Key': 'wrong'}).status_code, 401)
        self.assertEqual(self.client.post('/jobs').status_code, 401)
        status = self.client.get('/status', headers=self.headers)
        self.assertEqual(status.status_code, 200)
        self.assertTrue(status.json()['configured'])
        self.assertNotIn('private', status.text)
        self.assertFalse(status.json()['external_inference'])

    def test_upload_validation(self):
        response = self.client.post('/jobs', headers=self.headers,
                                    files={'person_image': ('p.svg', b'<svg/>', 'image/svg+xml'),
                                           'garment_image': ('g.png', self.raw, 'image/png')})
        self.assertEqual(response.status_code, 415)
        self.assertEqual(self.submit(category='auto').status_code, 422)
        self.assertEqual(self.client.post('/jobs', headers=self.headers,
                         files={'person_image': ('p.png', self.raw, 'image/png')}).status_code, 422)
        self.assertEqual(self.runtime.calls, [])

    def test_submit_poll_and_success_contract(self):
        response = self.submit(category='dress', garment_name='A dress')
        self.assertEqual(response.status_code, 202)
        job_id = response.json()['job_id']
        self.assertEqual(response.json()['status'], 'queued')
        self.assertEqual(self.runtime.calls[0]['steps'], 20)
        self.assertTrue(self.runtime.calls[0]['person_path'].is_relative_to(self.inputs))
        self.assertNotIn('private', response.text)
        self.runtime.complete(job_id)
        done = self.client.get('/jobs/' + job_id, headers=self.headers)
        result = done.json()['result']
        self.assertEqual(result['model_id'], 'fashn_local_v1_5')
        self.assertEqual(result['garment_extraction_mode'], 'fashn_local_v1_5')
        self.assertEqual(result['category_used'], 'dress')
        self.assertEqual(result['warped_garment_base64'], '')
        self.assertEqual((result['image_width'], result['image_height']), (40, 60))
        self.assertEqual(result['inference_ms'], 2500)
        self.assertNotIn(str(self.folder), done.text)

    def test_foreign_output_path_is_never_returned(self):
        job_id = self.submit().json()['job_id']
        self.runtime.complete(job_id)
        self.runtime.states[job_id]['output_path'] = str(self.key_path)
        response = self.client.get('/jobs/' + job_id, headers=self.headers)
        self.assertEqual(response.json()['status'], 'failed')
        self.assertNotIn('result', response.json())
        self.assertNotIn(self.key, response.text)

    def test_busy_cleanup_cancel_and_job_validation(self):
        self.runtime.busy = True
        self.assertEqual(self.submit().status_code, 429)
        self.assertEqual(list(self.inputs.iterdir()), [])
        self.runtime.busy = False
        job_id = self.submit().json()['job_id']
        cancelled = self.client.delete('/jobs/' + job_id, headers=self.headers)
        self.assertEqual(cancelled.json()['status'], 'cancelled')
        self.assertEqual(self.client.get('/jobs/' + 'a' * 32, headers=self.headers).status_code, 404)
        self.assertEqual(self.client.get('/jobs/invalid', headers=self.headers).status_code, 422)

    def test_completed_image_pair_reuses_only_verified_result(self):
        first = self.submit().json()['job_id']
        self.runtime.complete(first)
        repeated = self.submit().json()
        self.assertEqual(repeated['job_id'], first)
        self.assertEqual(repeated['status'], 'succeeded')
        self.assertEqual(len(self.runtime.calls), 1)
        self.runtime.states[first]['real_inference_verified'] = False
        self.assertNotEqual(self.submit().json()['job_id'], first)
        self.assertEqual(len(self.runtime.calls), 2)

    def test_modified_output_does_not_satisfy_cache(self):
        first = self.submit().json()['job_id']
        self.runtime.complete(first)
        Image.new('RGB', (40, 60), 'yellow').save(self.runtime.config.jobs_dir / first / 'result.png')
        self.assertNotEqual(self.submit().json()['job_id'], first)
        self.assertEqual(len(self.runtime.calls), 2)

    def test_pending_job_reuse_requires_this_runtime_ownership(self):
        first = self.submit().json()['job_id']
        self.runtime.busy = True
        self.assertEqual(self.submit().json()['job_id'], first)
        self.assertEqual(len(self.runtime.calls), 1)
        self.runtime.busy = False
        self.runtime.active = False
        self.assertNotEqual(self.submit().json()['job_id'], first)

    def test_cancelled_result_is_not_cached(self):
        first = self.submit().json()['job_id']
        self.client.delete('/jobs/' + first, headers=self.headers)
        self.assertNotEqual(self.submit().json()['job_id'], first)
        self.assertEqual(len(self.runtime.calls), 2)

    def test_garment_and_quantization_change_the_cache_key(self):
        first = self.submit().json()['job_id']
        self.runtime.complete(first)
        changed = BytesIO()
        Image.new('RGB', (40, 60), 'red').save(changed, format='PNG')
        self.assertNotEqual(self.submit(garment_raw=changed.getvalue()).json()['job_id'], first)
        self.runtime.config.dynamic_int8 = True
        self.assertNotEqual(self.submit().json()['job_id'], first)
        self.assertEqual(len(self.runtime.calls), 3)

    def test_missing_key_prevents_startup(self):
        with self.assertRaisesRegex(RuntimeError, 'key file'):
            with TestClient(create_app(runtime=self.runtime, key_path=self.folder / 'absent.key',
                                       inputs_dir=self.folder / 'unused')):
                pass
        self.assertFalse((self.folder / 'unused').exists())


class CancellationTests(unittest.TestCase):
    def test_owned_worker_is_killed_only_after_timeout(self):
        root = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='cancel-test-', dir=root) as name:
            folder = Path(name).resolve()
            self.assertTrue(folder.is_relative_to(root))
            runtime = LocalFashnRuntime(LocalFashnConfig(jobs_dir=folder))
            job_id = uuid4().hex
            job = folder / job_id
            job.mkdir()
            report = job / 'report.json'
            report.write_text(json.dumps(dict(job_id=job_id, status='running', stage='sampling', steps=20)), encoding='utf-8')
            process = Mock()
            process.poll.return_value = None
            process.wait.side_effect = [subprocess.TimeoutExpired('owned worker', 5), 0]
            runtime._processes[job_id] = process
            self.assertEqual(runtime.cancel(job_id)['status'], 'cancelled')
            process.terminate.assert_called_once_with()
            process.kill.assert_called_once_with()
            self.assertEqual(process.wait.call_args_list[0].kwargs, {'timeout': 5})
            self.assertEqual(json.loads(report.read_text())['status'], 'cancelled')
            runtime.cancel(job_id)
            process.terminate.assert_called_once_with()

    def test_persisted_pid_does_not_authorize_termination(self):
        root = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='orphan-test-', dir=root) as name:
            folder = Path(name).resolve()
            self.assertTrue(folder.is_relative_to(root))
            runtime = LocalFashnRuntime(LocalFashnConfig(jobs_dir=folder))
            job_id = uuid4().hex
            job = folder / job_id
            job.mkdir()
            (job / 'report.json').write_text(json.dumps(dict(job_id=job_id, status='running', stage='sampling', pid=12345)), encoding='utf-8')
            self.assertEqual(runtime.cancel(job_id)['status'], 'failed')
            self.assertEqual(runtime._processes, {})


if __name__ == '__main__':
    unittest.main()
