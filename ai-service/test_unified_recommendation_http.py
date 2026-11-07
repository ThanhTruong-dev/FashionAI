"""Real TCP HTTP + real unchanged inference; mock catalogs only, never labels."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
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
sys.path.insert(0, str(ROOT/'tests'))
from unified_fixtures import mock_request
from test_analyze_recommend_http import api_temp_dirs


def artifact_inventory():
    return {str(p.relative_to(ROOT)): (p.stat().st_size, p.stat().st_mtime_ns)
            for name in ('models', 'weights', 'datasets', 'data_prep', 'training')
            for p in (ROOT/name).rglob('*') if p.is_file() and '__pycache__' not in str(p)}


def main():
    folder = ROOT/'validation/recommendation_35'/f'{datetime.now(timezone.utc):%Y%m%dT%H%M%S}_{uuid4().hex[:8]}'
    folder.mkdir(parents=True, exist_ok=False)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    before, before_temp = artifact_inventory(), api_temp_dirs()
    checks, stability = [], []
    log = (folder/'uvicorn.log').open('w', encoding='utf-8')
    process = subprocess.Popen([sys.executable, '-X', 'utf8', '-B', '-m', 'uvicorn', 'app.main:app',
        '--host', '127.0.0.1', '--port', str(port), '--workers', '1'], cwd=ROOT,
        stdout=log, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    try:
        with httpx.Client(base_url=f'http://127.0.0.1:{port}', timeout=240, trust_env=False) as client:
            deadline = time.monotonic()+60
            while True:
                if process.poll() is not None:
                    raise RuntimeError('Uvicorn exited; see log')
                try:
                    if client.get('/health', timeout=2).status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                if time.monotonic() > deadline:
                    raise RuntimeError('Server startup timed out')
                time.sleep(.2)

            def check(name, response, status=200):
                assert response.status_code == status, (name, response.status_code, response.text[:500])
                data = response.json()
                assert str(ROOT).replace('\\', '\\\\') not in response.text
                checks.append({'case': name, 'http_status': status})
                print(name, status, flush=True)
                return data

            payload = mock_request()
            (folder/'mock_request.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
            response = check('mixed_catalog', client.post('/v1/recommendations', json=payload))
            assert response['returned_count'] == 3
            assert {p['source'] for p in response['items']} == {'sql_server', 'external'}
            assert len({p['product_key'] for p in response['items']}) == 3
            assert [p['score'] for p in response['items']] == sorted([p['score'] for p in response['items']], reverse=True)
            for item in response['items']:
                assert {'product_id', 'source', 'name', 'price', 'image_url', 'product_url', 'score', 'reason'} <= set(item)
            (folder/'actual_response.json').write_text(json.dumps(response, ensure_ascii=False, indent=2), encoding='utf-8')
            schema = check('openapi', client.get('/openapi.json'))
            assert '/analyze-and-recommend' in schema['paths'] and '/v1/analyze-and-recommend' in schema['paths']
            (folder/'openapi.json').write_text(json.dumps(schema, ensure_ascii=False, indent=2), encoding='utf-8')
            for shape in ('apple', 'pear', 'hourglass', 'rectangle', 'inverted_triangle'):
                request = dict(payload, body_shape=shape)
                result = check('shape_policy_'+shape, client.post('/v1/recommendations', json=request))
                assert result['body_shape'] == shape and result['body_shape_source'] == 'user_selected'
                assert result['items'][0]['score_breakdown']['shape_points'] > 0
                assert not result['shape_verified']
            check('missing_products', client.post('/v1/recommendations', json={}), 422)
            empty = check('empty_products', client.post('/v1/recommendations', json={'products': [], 'filters': {'sources': ['sql_server']}}))
            assert empty['items'] == [] and empty['status'] == 'insufficient_matches'
            failed = deepcopy(payload)
            failed['catalog_status']['external'] = 'error'
            fallback = check('external_failure_discards_stale_external', client.post('/v1/recommendations', json=failed))
            assert fallback['returned_count'] == 3 and all(p['source'] == 'sql_server' for p in fallback['items'])
            assert 'external_catalog_error' in fallback['warnings']
            failed['catalog_status']['sql_server'] = 'error'
            assert check('both_sources_failed', client.post('/v1/recommendations', json=failed))['items'] == []
            stock = deepcopy(payload)
            for p in stock['products']:
                p['availability'] = 'unavailable'
            assert check('all_out_of_stock', client.post('/v1/recommendations', json=stock))['items'] == []
            stock['products'][0]['availability'] = 'unknown'
            assert check('unknown_stock_excluded', client.post('/v1/recommendations', json=stock))['items'] == []
            check('nonfinite_price', client.post('/v1/recommendations', content=json.dumps(payload).replace('100000', 'NaN'),
                                                headers={'Content-Type': 'application/json'}), 422)
            check('too_many_products', client.post('/v1/recommendations', json=dict(payload, products=payload['products']*134)), 422)
            form = {k: json.dumps(v) for k, v in payload.items()}
            check('missing_image', client.post('/v1/analyze-and-recommend', data=form), 422)
            check('invalid_image', client.post('/v1/analyze-and-recommend', data=form,
                  files={'image': ('bad.jpg', b'bad', 'image/jpeg')}), 422)
            check('unsupported_mime', client.post('/v1/analyze-and-recommend', data=form,
                  files={'image': ('bad.txt', b'bad', 'text/plain')}), 415)
            check('oversized_image', client.post('/v1/analyze-and-recommend', data=form,
                  files={'image': ('big.jpg', b'x'*(10*1024*1024+1), 'image/jpeg')}), 413)
            check('missing_products_with_image', client.post('/v1/analyze-and-recommend',
                  files={'image': ('bad.jpg', b'bad', 'image/jpeg')}), 422)
            check('catalog_field_too_large', client.post('/v1/analyze-and-recommend',
                  data=dict(form, products=' '*(512*1024+1)),
                  files={'image': ('bad.jpg', b'bad', 'image/jpeg')}), 413)
            check('malformed_products_json', client.post('/v1/analyze-and-recommend',
                  data=dict(form, products='{'), files={'image': ('bad.jpg', b'bad', 'image/jpeg')}), 422)

            image = (ROOT/'uploads/body_test_01.jpg').read_bytes()
            files = {'image': ('body.jpg', image, 'image/jpeg')}
            def infer():
                start = time.perf_counter()
                response = client.post('/v1/analyze-and-recommend', data=form, files=files)
                return response, time.perf_counter()-start
            baseline = None
            for i in range(3):
                reply, elapsed = infer()
                result = check('real_model_repeat_'+str(i+1), reply)
                analysis = result['analysis']
                current = (analysis['predicted_shape'], analysis['confidence'], analysis['reliability_level'], result['items'])
                if baseline is None:
                    baseline = current
                else:
                    assert current == baseline, 'Repeated inference/ranking changed'
                stability.append({'case': 'repeat', 'seconds': elapsed, 'predicted_shape': analysis['predicted_shape'],
                                  'confidence': analysis['confidence'], 'reliability_level': analysis['reliability_level']})
                assert result['returned_count'] == 3 and not analysis['confidence_is_accuracy']
            (folder/'actual_analyze_response.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
            # Same worker, simultaneous inference requests and responsive health.
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(infer) for _ in range(2)]
                check('health_during_inference', client.get('/health', timeout=5))
                for i, future in enumerate(futures):
                    reply, elapsed = future.result()
                    result = check('concurrent_real_inference_'+str(i+1), reply)
                    assert result['items'] == baseline[3]
                    assert (result['analysis']['predicted_shape'], result['analysis']['confidence'], result['analysis']['reliability_level']) == baseline[:3]
                    stability.append({'case': 'concurrent', 'seconds': elapsed})
            for filename in ('no_person.png', 'upper_body.jpg', 'bus.jpg'):
                photo = (ROOT/'uploads/pose_test_inputs'/filename).read_bytes()
                mime = 'image/png' if filename.endswith('.png') else 'image/jpeg'
                start = time.perf_counter()
                result = check('real_model_'+filename, client.post('/v1/analyze-and-recommend', data=form,
                               files={'image': (filename, photo, mime)}))
                stability.append({'case': filename, 'seconds': time.perf_counter()-start, 'analysis': result['analysis']})
                if filename == 'no_person.png':
                    assert result['body_shape'] == 'unknown'
                    assert all(p['score_breakdown']['shape_points'] == 0 for p in result['items'])
            empty_form = dict(form, products='[]')
            assert check('image_with_empty_catalog', client.post('/v1/analyze-and-recommend', data=empty_form, files=files))['items'] == []
            legacy = check('legacy_real_inference', client.post('/analyze-and-recommend', files=files))
            assert legacy['recommendations']['returned_count'] == 10 and 'ranking_score' in legacy['recommendations']['items'][0]
            check('legacy_missing_image', client.post('/analyze-and-recommend'), 422)
            check('legacy_analyze_body', client.post('/analyze-body'), 501)
            check('legacy_clip_score', client.post('/clip-score'), 501)
            check('health_after', client.get('/health'))
        assert api_temp_dirs() == before_temp
        assert artifact_inventory() == before, 'Protected artifacts changed during HTTP tests'
        summary = dict(checks_passed=len(checks), cases=checks, real_model_inference=True,
                       five_shape_coverage='HTTP user-selected shape policies; not five verified image labels',
                       stability=stability, temporary_directories_cleaned=True,
                       protected_artifact_metadata_unchanged=len(before), accuracy_computed=False,
                       training_performed=False, external_api_called=False)
        (folder/'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
        print('RESULT:', folder, flush=True)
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
