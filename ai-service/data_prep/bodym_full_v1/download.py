"""Download remaining official BodyM PNGs, reuse pilot, retain exact source bytes."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import http.client
import io
import json
import re
import shutil
import threading
import time

from common import *

LOCAL = threading.local()


def now():
    return datetime.now(timezone.utc).isoformat()


def request(method, key, limit=0):
    safe_image_key(key)
    last = None
    for attempt in range(3):
        try:
            if not getattr(LOCAL, 'connection', None):
                LOCAL.connection = http.client.HTTPSConnection(HOST, timeout=40)
            connection = LOCAL.connection
            connection.request(method, '/'+key, headers={'User-Agent': 'FashionAI-BodyM-research-catalog/1.0'})
            response = connection.getresponse()
            headers = dict(response.getheaders())
            body = response.read(limit+1) if method == 'GET' else response.read()
            require(response.status == 200, f'HTTP {response.status}: {key}')
            return headers, body
        except Exception as error:
            last = error
            if getattr(LOCAL, 'connection', None):
                LOCAL.connection.close()
                LOCAL.connection = None
            if attempt < 2:
                time.sleep(.3*(attempt+1))
    raise RuntimeError(f'{key}: {last}')


def prepare():
    require(not OUTPUT.exists(), 'Full dataset folder already exists; do not overwrite')
    inventory = read_json(SOURCE/'silhouette_inventory.json')
    objects = [dict(obj) for prefix in inventory['prefixes'] for obj in prefix['objects']]
    subjects, owners = sources()
    for obj in objects:
        key = safe_image_key(obj['key'])
        split, variant, filename = key.split('/')
        owner = owners[(split, filename[:-4])]
        obj.update({'subject_key': owner, 'source_split': split, 'photo_id': filename[:-4],
                    'source_variant': variant, 'url': BUCKET+'/'+key, 'local_path': 'images/'+key})
    require(len({r['key'] for r in objects}) == len(objects) == 17956, 'Unexpected inventory size')
    require(len(subjects) == 2505 and len(owners) == 8978, 'Source membership changed since pilot')
    pilot_receipts = read_json(PILOT/'download_manifest.json')['files']
    pilot_keys = {r['key'] for r in pilot_receipts}
    remaining = [r for r in objects if r['key'] not in pilot_keys]
    OUTPUT.mkdir()
    save_json(OUTPUT/'before_snapshot.json', {'created_at': now(), 'files': protected_snapshot()})
    plan = {'created_at': now(), 'official_bucket': BUCKET, 'objects': objects,
            'source_subject_records': len(subjects), 'source_photo_ids': len(owners),
            'png_objects': len(objects), 'total_png_bytes': sum(r['bytes'] for r in objects),
            'reuse_pilot_pngs': len(pilot_keys), 'reuse_pilot_bytes': sum(r['bytes'] for r in pilot_receipts),
            'remaining_get_pngs': len(remaining), 'remaining_get_bytes': sum(r['bytes'] for r in remaining),
            'free_disk_bytes': shutil.disk_usage(OUTPUT).free,
            'inventory_reused': str((SOURCE/'silhouette_inventory.json').relative_to(BASE)),
            'pilot_validation_reused': str((PILOT/'verification.json').relative_to(BASE)),
            'license_scope': 'noncommercial_research_only_pending_license_clarification',
            'training_performed': False}
    require(plan['free_disk_bytes'] > 700*1024**2, 'Need at least 700 MiB free for data/manifests')
    save_json(OUTPUT/'download_plan.json', plan)
    print(json.dumps({k: v for k, v in plan.items() if k != 'objects'}, indent=2), flush=True)


def access():
    plan = read_json(OUTPUT/'download_plan.json')
    checked = []
    for split in SPLITS:
        for variant in ('mask', 'mask_left'):
            item = next(r for r in plan['objects'] if r['source_split'] == split and r['source_variant'] == variant)
            headers, _ = request('HEAD', item['key'])
            length = int(headers.get('Content-Length', headers.get('content-length', -1)))
            require(length == item['bytes'], 'Current AWS object size differs from inventory; stop')
            checked.append({'key': item['key'], 'status': 200, 'content_length': length,
                            'etag': headers.get('ETag', headers.get('etag'))})
    save_json(OUTPUT/'access_check.json', {'checked_at': now(), 'samples': checked,
                                         'estimated_total_png_bytes_from_verified_inventory': plan['total_png_bytes'],
                                         'full_inventory_relisted': False, 'images_downloaded_during_check': 0})
    print('AWS anonymous HEAD: 6/6 prefixes accessible; sample lengths match existing inventory.', flush=True)


def inspect_png(data):
    from PIL import Image
    require(data.startswith(b'\x89PNG\r\n\x1a\n'), 'Downloaded object is not PNG')
    with Image.open(io.BytesIO(data)) as image:
        image.verify()
    with Image.open(io.BytesIO(data)) as image:
        image.load()
        pixels = image.tobytes()
        box = image.getbbox() if image.mode == 'L' else None
        edges = []
        if box:
            for condition, edge in ((box[0] == 0, 'left'), (box[1] == 0, 'top'),
                                    (box[2] == image.width, 'right'), (box[3] == image.height, 'bottom')):
                if condition:
                    edges.append(edge)
        pixel_hash = hashlib.sha256(f'{image.mode}:{image.size}:'.encode()+pixels).hexdigest()
        return {'width': image.width, 'height': image.height, 'mode': image.mode,
                'decoded_pixels_sha256': pixel_hash, 'foreground_touches_edges': edges,
                'empty_mask': image.mode == 'L' and box is None, 'decoded_successfully': True}


def fetch_one(item, pilot_by_key, pilot_quality):
    path = OUTPUT/item['local_path']
    if item['key'] in pilot_by_key:
        old = pilot_by_key[item['key']]
        data = (PILOT/old['local_path']).read_bytes()
        require(hashlib.sha256(data).hexdigest() == old['sha256'] and len(data) == item['bytes'], 'Pilot copy checksum mismatch')
        q = pilot_quality[item['key']]
        receipt = {**item, 'sha256': old['sha256'], 'etag': old['etag'], 'last_modified': old['last_modified'],
                   'http_status': old['http_status'], 'downloaded_at': old['downloaded_at'],
                   'transfer_action': 'copied_verified_pilot_no_new_GET', 'decoded_successfully': True,
                   **{k: q[k] for k in ('width', 'height', 'mode', 'decoded_pixels_sha256', 'foreground_touches_edges')},
                   'empty_mask': False, 'pilot_validation_reused': True}
    else:
        headers, data = request('GET', item['key'], item['bytes'])
        header = {key.lower(): value for key, value in headers.items()}
        require(len(data) == item['bytes'] == int(header['content-length']), 'Object byte length changed')
        etag = header.get('etag', '').strip('"')
        etag_md5_verified = False
        if re.fullmatch('[0-9a-fA-F]{32}', etag):
            require(hashlib.md5(data).hexdigest() == etag.lower(), 'S3 ETag/content MD5 mismatch')
            etag_md5_verified = True
        receipt = {**item, 'sha256': hashlib.sha256(data).hexdigest(), 'etag': header.get('etag'),
                   'last_modified': header.get('last-modified'), 'http_status': 200, 'downloaded_at': now(),
                   'transfer_action': 'official_AWS_GET', 's3_etag_md5_verified': etag_md5_verified,
                   **inspect_png(data)}
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        require(path.read_bytes() == data, 'Unreceipted existing PNG differs; refusing overwrite')
    else:
        with path.open('xb') as stream:
            stream.write(data)
    return receipt


def download(workers):
    plan = read_json(OUTPUT/'download_plan.json')
    require((OUTPUT/'access_check.json').is_file(), 'Run access check before downloading')
    require(not (OUTPUT/'download_complete.json').exists(), 'Completed; use catalog, no re-download')
    log = OUTPUT/'downloads.jsonl'
    existing = read_jsonl(log) if log.exists() else []
    done = {r['key'] for r in existing}
    require(len(done) == len(existing), 'Duplicate download receipts')
    pilot_by_key = {r['key']: r for r in read_json(PILOT/'download_manifest.json')['files']}
    pilot_quality = {r['key']: r for r in read_json(PILOT/'image_quality_review.json')['records']}
    pending = [r for r in plan['objects'] if r['key'] not in done]
    failures = []
    started = time.monotonic()
    print(f"Full BodyM: {len(pending)} remaining objects; {workers} connections; no model execution.", flush=True)
    with log.open('a', encoding='utf-8', newline='\n') as stream, ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(fetch_one, item, pilot_by_key, pilot_quality): item['key'] for item in pending}
        completed = len(done)
        for future in as_completed(futures):
            try:
                receipt = future.result()
                stream.write(json.dumps(receipt, ensure_ascii=False)+'\n')
                stream.flush()
                completed += 1
                if completed % 500 == 0 or completed == plan['png_objects']:
                    print(f"{completed}/{plan['png_objects']} PNGs; elapsed {time.monotonic()-started:.1f}s", flush=True)
            except Exception as error:
                failures.append({'key': futures[future], 'error': str(error)})
                print(f"FAILED {futures[future]}: {error}", flush=True)
    if failures:
        fail_path = OUTPUT/f"download_failures_{int(time.time())}.json"
        save_json(fail_path, failures)
        raise RuntimeError(f'{len(failures)} objects failed; original data preserved, download can resume')
    receipts = read_jsonl(log)
    require(len(receipts) == plan['png_objects'], 'Incomplete download')
    save_json(OUTPUT/'download_complete.json', {'completed_at': now(), 'png_objects': len(receipts),
              'png_bytes': sum(r['bytes'] for r in receipts), 'unique_photo_ids': len({r['photo_id'] for r in receipts}),
              'transfer_actions': dict(Counter(r['transfer_action'] for r in receipts)),
              'elapsed_seconds_this_run': round(time.monotonic()-started, 2),
              'download_manifest_sha256': digest(log), 'training_performed': False})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'access', 'download'))
    parser.add_argument('--workers', type=int, default=24)
    args = parser.parse_args()
    require(1 <= args.workers <= 32, 'Worker count must be 1..32')
    if args.command == 'prepare': prepare()
    elif args.command == 'access': access()
    else: download(args.workers)
