"""Integration checks against the dedicated onboarding stack, never the main DB.

Creates QA accounts/products through real APIs; uploads real H&M photo bytes as
explicitly labelled Merchant fixtures. Does not train models or change datasets.
Run with ai-service/.venv/Scripts/python.exe -B scripts/verify_recommendation_docker.py.
"""
import base64
import csv
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import time

import httpx
from PIL import Image
from io import BytesIO

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'artifacts/local-test/recommendation-final'
BASE = 'http://localhost:15001/api/v1'
AI = 'http://localhost:18000'
COMPOSE = ['docker', 'compose', '--env-file', str(ROOT / '.env.onboarding'),
           '-p', 'fashionai-onboarding', '-f', str(ROOT / 'docker-compose.onboarding.yml')]


def check_isolated_target():
    def inspect_service(service):
        cid = subprocess.check_output(COMPOSE + ['ps', '-q', service], text=True).strip()
        assert cid, f'Missing onboarding {service}'
        obj = json.loads(subprocess.check_output(['docker', 'inspect', cid], text=True))[0]
        assert obj['Config']['Labels']['com.docker.compose.project'] == 'fashionai-onboarding'
        return obj
    backend = inspect_service('backend')
    environment = dict(s.split('=', 1) for s in backend['Config']['Env'] if '=' in s)
    connection = environment['ConnectionStrings__DefaultConnection']
    assert connection.startswith('Server=onboarding-sql,1433;Database=fashionai_db;')
    assert backend['NetworkSettings']['Ports']['8080/tcp'][0]['HostPort'] == '15000'
    sql = inspect_service('onboarding-sql')
    assert any(m.get('Name') == 'fashionai-onboarding_onboarding_sql' for m in sql['Mounts'])
    return backend, sql


def run_sql(sql_id, database, statement):
    # SQL SA password stays in the container environment, never in command/log output.
    return subprocess.check_output(['docker', 'exec', '-i', sql_id, 'sh', '-c',
        'SQLCMDPASSWORD="$MSSQL_SA_PASSWORD" /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -C -b -d "$1"',
        'sh', database], input=statement, text=True)


def start_test_backend(backend, env, name, port):
    env_file = OUTPUT / (name + '.env')
    env_file.write_text('\n'.join(k + '=' + v for k, v in env.items()) + '\n', encoding='utf-8')
    try:
        cid = subprocess.check_output(['docker', 'run', '-d', '--rm', '--name', name,
            '--label', 'com.docker.compose.project=fashionai-onboarding',
            '--network', 'fashionai-onboarding_default', '-p', f'127.0.0.1:{port}:8080',
            '--env-file', str(env_file), '-v', name + '-uploads:/app/uploads', backend['Image']], text=True).strip()
    finally:
        env_file.unlink(missing_ok=True)
    for _ in range(60):
        try:
            if httpx.get(f'http://localhost:{port}/api/v1/health', timeout=2, trust_env=False).status_code == 200:
                return cid
        except httpx.HTTPError:
            pass
        time.sleep(1)
    subprocess.run(['docker', 'stop', cid], check=True, capture_output=True)
    raise RuntimeError('Isolated verification backend did not become healthy.')


def api(response, expected=200):
    assert response.status_code == expected, (response.status_code, response.text[:1000])
    body = response.json()
    assert body['success'], body.get('message')
    return body['data']


def account(client, role='Customer'):
    suffix = secrets.token_hex(6)
    password = secrets.token_urlsafe(22) + 'Aa1'
    email = f'contract_{suffix}@example.test'
    api(client.post(BASE + '/auth/register', json={
        'displayName': 'Contract QA fixture', 'username': 'contract_' + suffix,
        'email': email, 'password': password, 'confirmPassword': password,
        'role': role, 'acceptTerms': True,
    }), 201)
    login = api(client.post(BASE + '/auth/login', json={'email': email, 'password': password}))
    return {'Authorization': 'Bearer ' + login['accessToken']}, {'email': email, 'password': password}


def top_three(client, data, expected_images=None):
    assert data['engine_version'] == 'recommendation_3.5_ml_rf_v1', data['engine_version']
    assert data['returned_count'] == 3 and len(data['items']) == 3, data
    assert [item['rank'] for item in data['items']] == [1, 2, 3]
    assert len({item['product_key'] for item in data['items']}) == 3
    assert len({item['image_url'] for item in data['items']}) == 3
    checks = []
    for item in data['items']:
        assert item['attributes'].get('index_group_name') != 'Baby/Children'
        image = client.get(item['image_url'])
        assert image.status_code == 200, (item['image_url'], image.status_code)
        with Image.open(BytesIO(image.content)) as im:
            im.verify()
        digest = hashlib.sha256(image.content).hexdigest()
        if item['source'] == 'csv':
            path = ROOT / 'ai-service/datasets/recommendation_body_shape_v1/images' / (item['product_id'] + '.jpg')
            assert digest == hashlib.sha256(path.read_bytes()).hexdigest()
        elif expected_images is not None:
            assert digest == expected_images[item['product_id']]
            assert item['attributes'].get('index_group_name') is None
        checks.append({'product_key': item['product_key'], 'source': item['source'],
                       'image_url': item['image_url'], 'image_http': image.status_code, 'sha256': digest,
                       'index_group_name': item['attributes'].get('index_group_name')})
    assert len({item['sha256'] for item in checks}) == 3, 'Top 3 must have distinct real photo bytes.'
    return checks


def verify_apis(results, sql_id, database, backend, environment, containers):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=120, trust_env=False) as client:
        shopper, _ = account(client)
        query = {'body_shape': 'rectangle', 'source': 'all', 'limit': 1000}
        # Exclude only QA Merchant keys from previous runs, so the first case stays H&M-only.
        page = api(client.get(BASE + '/recommendation-products', params={'source': 'sql_server', 'page_size': 2000}))
        assert page['total_count'] == 0, 'Fresh test catalog must really be empty.'
        existing = ['sql_server:' + p['product_id'] for p in page['products']]
        query['filters'] = {'exclude_product_keys': existing}
        response = client.post(BASE + '/recommendations/', headers=shopper, json=query)
        hm = api(response)
        assert hm['body_shape'] == 'rectangle'
        assert all(item['source'] == 'csv' for item in hm['items'])
        results['hm_only'] = top_three(client, hm)
        save_results(results)

        merchant, _ = account(client, 'Merchant')
        categories = api(client.get(BASE + '/master-data/ProductCategory', headers=merchant))
        styles = api(client.get(BASE + '/master-data/StyleTag', headers=merchant))
        category_name = next(p['displayName'] for p in categories if p['code'] == 'top')
        style_name = next(p['displayName'] for p in styles if p['code'] == 'smart-casual')
        keyword = 'contractqa' + secrets.token_hex(5)
        with (ROOT / 'ai-service/models/products.csv').open(encoding='utf-8-sig', newline='') as f:
            rows = {row['article_id']: row for row in csv.DictReader(f)}
        created, image_hashes = [], {}
        hm_ids = {item['product_id'] for item in hm['items']}
        image_dir = ROOT / 'ai-service/datasets/recommendation_body_shape_v1/images'
        # Do not make the QA Merchant offer a copy of an H&M item already in the
        # empty-catalog Top 3. Keep fixture products/photos distinct in that query.
        samples = [rows[p.stem] for p in sorted(image_dir.glob('*.jpg'))
                   if p.stem in rows and p.stem not in hm_ids
                   and rows[p.stem]['index_group_name'] != 'Baby/Children'
                   and rows[p.stem]['product_group_name'] in
                   ('Garment Upper body', 'Garment Lower body', 'Garment Full body')][:3]
        assert len(samples) == 3
        results['merchant_fixture_article_ids'] = [row['article_id'] for row in samples]
        for row in samples:
            image_path = image_dir / (row['article_id'] + '.jpg')
            photo = image_path.read_bytes()
            payload = {
                'name': '[QA fixture] ' + row['prod_name'], 'sku': keyword + '-' + row['article_id'],
                'price': 250000, 'category': category_name, 'garmentType': row['product_type_name'],
                'color': row['colour_group_name'], 'pattern': row['graphical_appearance_name'],
                'style': style_name, 'occasions': ['Casual'],
                'description': row['detail_desc'] + ' QA fixture ' + keyword,
                'imageUrl': 'data:image/jpeg;base64,' + base64.b64encode(photo).decode('ascii'),
                'status': 'active',
            }
            product = api(client.post(BASE + '/merchants/products', headers=merchant, json=payload), 201)
            assert product['imageUrl'].startswith('http://localhost:15001/uploads/products/')
            pid = str(product['id'])
            created.append(pid)
            image_hashes[pid] = hashlib.sha256(photo).hexdigest()

        page = api(client.get(BASE + '/recommendation-products', params={'source': 'sql_server', 'page_size': 2000}))
        assert set(created).issubset({p['product_id'] for p in page['products']})
        merchant_query = {**query, 'source': 'sql_server', 'filters': {'sources': ['sql_server'], 'exclude_product_keys': existing}}
        sql_result = api(client.post(BASE + '/recommendations/', headers=merchant, json=merchant_query))
        assert sql_result['body_shape'] == 'rectangle'
        assert {p['product_id'] for p in sql_result['items']} == set(created)
        results['merchant_only'] = top_three(client, sql_result, image_hashes)
        save_results(results)

        mixed_query = {**query, 'preferences': {'keywords': [keyword]},
                       'filters': {'exclude_product_keys': existing + ['sql_server:' + p for p in created[1:]]}}
        mixed_response = client.post(BASE + '/recommendations/', headers=shopper, json=mixed_query)
        mixed = api(mixed_response)
        assert mixed['body_shape'] == 'rectangle'
        assert {p['source'] for p in mixed['items']} == {'csv', 'sql_server'}
        results['automatic_hm_sql_merge'] = top_three(client, mixed, image_hashes)
        request_id = mixed_response.headers.get('x-analysis-request-id')
        assert request_id, 'Recommendation history was not persisted'
        detail = api(client.get(BASE + '/recommendations/history/' + request_id, headers=shopper))
        assert len(detail['items']) == 3
        results['history_items'] = len(detail['items'])
        save_results(results)

        for shape in ('apple', 'pear', 'hourglass', 'rectangle', 'inverted_triangle', 'unknown'):
            direct = client.post(AI + '/v1/recommendations', headers={'X-Include-Hm-Catalog': 'true'},
                                 json={'products': page['products'], 'body_shape': shape})
            assert direct.status_code == 200, direct.text
            results['direct_ai_' + shape] = top_three(client, direct.json(), image_hashes)

        fields = {'bust': '90', 'waist': '70', 'hip': '100', 'source': 'all', 'limit': '1000',
                  'preferences': '{}', 'filters': '{}'}
        analysis_result = api(client.post(BASE + '/recommendations/analyze', headers=merchant,
            files={k: (None, v) for k, v in fields.items()}))
        results['measurements_multipart'] = top_three(client, analysis_result, image_hashes)
        save_results(results)

        # Real SQL permission failure limited to products. Authentication and session
        # tables stay readable, so the request reaches the catalog fallback branch.
        suffix = secrets.token_hex(5)
        login = 'contract_reader_' + suffix
        password = secrets.token_hex(24) + 'Aa1!'
        run_sql(sql_id, 'master', f"CREATE LOGIN [{login}] WITH PASSWORD=N'{password}';")
        run_sql(sql_id, database, f"CREATE USER [{login}] FOR LOGIN [{login}]; ALTER ROLE db_datareader ADD MEMBER [{login}]; ALTER ROLE db_datawriter ADD MEMBER [{login}]; DENY SELECT ON dbo.products TO [{login}];")
        fault_env = environment.copy()
        fault_env['ConnectionStrings__DefaultConnection'] = f'Server=onboarding-sql,1433;Database={database};User Id={login};Password={password};Encrypt=True;TrustServerCertificate=True;'
        fault_name = 'fashionai-onboarding-fault-' + suffix
        fault_cid = start_test_backend(backend, fault_env, fault_name, 15002)
        containers.append(fault_cid)
        fault_user, _ = account(client)
        failed_sql = api(client.post('http://localhost:15002/api/v1/recommendations/', headers=fault_user,
                                    json={'body_shape': 'rectangle', 'source': 'all', 'limit': 1000}))
        assert failed_sql['body_shape'] == 'rectangle'
        assert failed_sql['catalog_status']['sql_server'] == 'error'
        assert 'sql_server_catalog_error' in failed_sql['warnings']
        assert all(p['source'] == 'csv' for p in failed_sql['items'])
        results['sql_failure_hm_fallback'] = top_three(client, failed_sql)
        results['sql_failure_warnings'] = failed_sql['warnings']
        logs = subprocess.run(['docker', 'logs', fault_cid], capture_output=True, text=True)
        assert 'Continuing with H&M Catalog fallback' in (logs.stdout + logs.stderr)
        results['sql_failure_logged'] = True
        save_results(results)
        frontend_user, _ = account(client)
        preflight = client.options(BASE + '/recommendations', headers={
            'Origin': 'http://localhost:13000', 'Access-Control-Request-Method': 'POST',
            'Access-Control-Request-Headers': 'authorization,content-type'})
        assert preflight.headers.get('access-control-allow-origin') == 'http://localhost:13000'
        assert client.get('http://localhost:13000').status_code == 200
        frontend_env = os.environ.copy()
        frontend_env.update({'FASHIONAI_TEST_API': BASE,
            'FASHIONAI_TEST_SESSION': json.dumps({'accessToken': frontend_user['Authorization'].removeprefix('Bearer ')}),
            'HTTP_PROXY': '', 'HTTPS_PROXY': '', 'ALL_PROXY': '', 'NO_PROXY': 'localhost,127.0.0.1'})
        frontend = subprocess.run(['node', str(ROOT / 'scripts/verify_recommendation_frontend.mjs')],
                                  env=frontend_env, capture_output=True, text=True, cwd=ROOT)
        assert frontend.returncode == 0, frontend.stdout + frontend.stderr
        results['react_api_service'] = json.loads(next(line for line in frontend.stdout.splitlines() if line.startswith('{')))
        save_results(results)
    return results


def save_results(results):
    (OUTPUT / 'docker-results.json').write_text(json.dumps(results, indent=2), encoding='utf-8')


def main():
    backend, sql = check_isolated_target()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    environment = dict(s.split('=', 1) for s in backend['Config']['Env'] if '=' in s)
    sql_environment = dict(s.split('=', 1) for s in sql['Config']['Env'] if '=' in s)
    database = 'fashionai_contract_test_' + secrets.token_hex(6)
    env = os.environ.copy()
    env['DOTNET_ENVIRONMENT'] = 'Development'
    env['ConnectionStrings__DefaultConnection'] = f'Server=127.0.0.1,11433;Database={database};User Id=sa;Password={sql_environment["MSSQL_SA_PASSWORD"]};Encrypt=True;TrustServerCertificate=True;Connect Timeout=10;'
    project = ROOT / 'scripts/RecommendationTestDatabase/RecommendationTestDatabase.csproj'
    setup = subprocess.run(['dotnet', 'run', '--project', str(project), '--no-build', '--no-restore'], env=env, capture_output=True, text=True)
    assert setup.returncode == 0, setup.stdout + setup.stderr
    summary = json.loads(next(line for line in setup.stdout.splitlines() if line.startswith('{')))
    assert summary['Products'] == 0 and summary['ExternalProducts'] == 0 and summary['AppliedMigrations'] == 6
    environment['ConnectionStrings__DefaultConnection'] = env['ConnectionStrings__DefaultConnection'].replace('127.0.0.1,11433', 'onboarding-sql,1433')
    environment['BACKEND_PUBLIC_BASE_URL'] = 'http://localhost:15001'
    environment['Frontend__Origin'] = 'http://localhost:13000'
    containers = []
    results = {'target': 'fashionai-onboarding', 'fresh_database': summary, 'pass': False}
    save_results(results)
    try:
        cid = start_test_backend(backend, environment, 'fashionai-onboarding-verify-' + secrets.token_hex(5), 15001)
        containers.append(cid)
        results = verify_apis(results, sql['Id'], database, backend, environment, containers)
        results['pass'] = True
        save_results(results)
    finally:
        for cid in reversed(containers):
            subprocess.run(['docker', 'stop', cid], check=True, capture_output=True)
        # Test DB, logins and uploaded-photo volumes are retained for inspection.
    print(json.dumps({'status': 'PASS', 'cases': list(results), 'output': str(OUTPUT / 'docker-results.json')}, indent=2))


if __name__ == '__main__':
    main()
