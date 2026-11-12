"""Start a real local Uvicorn server, exercise HTTP with unchanged models, stop it.

Writes JSON/log evidence only. Uploaded images and pipeline traces are temporary.
No training or accuracy calculation. Requires existing local weights/catalog.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import socket
import subprocess
import sys
import time
from uuid import uuid4

import httpx

ROOT = Path(__file__).resolve().parent
BASES = tuple(ROOT/'uploads'/name for name in ('ai_stylist_v2', 'ai_stylist_v1', 'rgb_shape_flexible_v1'))


def api_temp_dirs():
    return {str(p.resolve()) for base in BASES for p in base.glob('_api_*')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8011)
    args = parser.parse_args()
    # Refuse an occupied port, rather than accidentally testing someone else's app.
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', args.port))
    folder = ROOT/'validation/api_analyze_and_recommend_v1'/f'{datetime.now(timezone.utc):%Y%m%dT%H%M%S}_{uuid4().hex[:8]}'
    folder.mkdir(parents=True, exist_ok=False)
    before = api_temp_dirs()
    results = []
    tastes = json.loads((ROOT/'experiments/ai_stylist_v2/preferences.example.json').read_text(encoding='utf-8'))
    log = (folder/'uvicorn.log').open('w', encoding='utf-8')
    process = subprocess.Popen([sys.executable, '-X', 'utf8', '-B', '-m', 'uvicorn', 'app.main:app',
                               '--host', '127.0.0.1', '--port', str(args.port), '--workers', '1'],
                               cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                               creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    try:
        with httpx.Client(base_url=f'http://127.0.0.1:{args.port}', timeout=180, trust_env=False) as client:
            deadline = time.monotonic()+60
            while True:
                if process.poll() is not None:
                    raise RuntimeError('Uvicorn exited; inspect '+str(folder/'uvicorn.log'))
                try:
                    response = client.get('/health', timeout=2)
                    if response.status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                if time.monotonic() >= deadline:
                    raise RuntimeError('Timed out waiting for local API')
                time.sleep(.2)

            def check(name, response, status):
                assert response.status_code == status, (name, response.status_code, response.text[:300])
                payload = response.json()
                assert str(ROOT).replace('\\', '\\\\') not in response.text
                results.append({'case': name, 'http_status': response.status_code})
                print(name, response.status_code, flush=True)
                return payload

            check('health_before_inference', response, 200)
            image = (ROOT/'uploads/body_test_01.jpg').read_bytes()
            response = client.post('/analyze-and-recommend', files={'image': ('body.jpg', image, 'image/jpeg')},
                                   data={'preferences': json.dumps(tastes)})
            real = check('real_rgb_low_confidence_with_preferences', response, 200)
            assert real['predicted_shape'] == 'rectangle' and real['reliability_level'] == 'low'
            assert real['recommendations']['returned_count'] == 10
            assert real['recommendations']['body_shape_policy']['effective_budget'] > 0
            assert not real['shape_verified'] and not real['confidence_is_accuracy']
            with (folder/'actual_response.json').open('x', encoding='utf-8') as f:
                json.dump(real, f, ensure_ascii=False, indent=2)

            no_person = (ROOT/'uploads/pose_test_inputs/no_person.png').read_bytes()
            unknown = check('real_no_person_unknown_preferences_fallback', client.post('/analyze-and-recommend',
                files={'image': ('none.png', no_person, 'image/png')}, data={'preferences': json.dumps(tastes)}), 200)
            assert unknown['predicted_shape'] == 'unknown' and unknown['recommendations']['returned_count'] == 10
            assert unknown['recommendations']['body_shape_policy']['effective_budget'] == 0

            empty = check('real_rgb_without_preferences', client.post('/analyze-and-recommend',
                files={'image': ('body.jpg', image, 'image/jpeg')}), 200)
            assert empty['recommendations']['returned_count'] == 10
            check('invalid_image_bytes', client.post('/analyze-and-recommend', files={'image': ('bad.jpg', b'bad', 'image/jpeg')}), 422)
            check('unsupported_mime', client.post('/analyze-and-recommend', files={'image': ('bad.txt', b'bad', 'text/plain')}), 415)
            check('invalid_preferences_json', client.post('/analyze-and-recommend', files={'image': ('body.jpg', image, 'image/jpeg')}, data={'preferences': '{'}), 422)
            check('oversized_file', client.post('/analyze-and-recommend', files={'image': ('large.jpg', b'x'*(10*1024*1024+1), 'image/jpeg')}), 413)
            check('server_path_not_accepted', client.post('/analyze-and-recommend', json={'image_path': 'C:/private/photo.jpg'}), 422)
            check('legacy_analyze_body_preserved', client.post('/analyze-body'), 501)
            check('legacy_clip_score_preserved', client.post('/clip-score'), 501)
            check('health_after_inference', client.get('/health'), 200)
        assert api_temp_dirs() == before, 'API request directories were not cleaned'
        with (folder/'summary.json').open('x', encoding='utf-8') as f:
            json.dump({'checks_passed': len(results), 'cases': results, 'api_temporary_directories_cleaned': True,
                       'server': f'http://127.0.0.1:{args.port}', 'real_model_inference': True,
                       'accuracy_computed': False, 'response': str(folder/'actual_response.json')}, f, ensure_ascii=False, indent=2)
        print('Result folder:', folder)
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
        log.close()


if __name__ == '__main__':
    main()
