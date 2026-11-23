"""Read-only physical audit, source reconciliation and unlabelled V4 staging.

Run: python -B audit_data.py --output <new directory under this folder>
No rules or model predictions are used as labels. All images are decoded.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import math
from pathlib import Path

from PIL import Image, ImageOps
from common import (REPO, new_dir, read_json, read_jsonl, read_csv, sha256,
                    write_json, write_jsonl, write_csv)


def pixel_digest(im):
    # Canonical hash: dimensions + RGB decoded bytes; independent of file encoding.
    im = im.convert('RGB')
    return hashlib.sha256(f'{im.width}x{im.height}:RGB:'.encode() + im.tobytes()).hexdigest()


def dhash(im):
    thumb = im.convert('L').resize((9, 8), Image.Resampling.LANCZOS)
    a = list(thumb.get_flattened_data() if hasattr(thumb, 'get_flattened_data') else thumb.getdata())
    n = 0
    for y in range(8):
        for x in range(8):
            n = (n << 1) | (a[y*9+x] > a[y*9+x+1])
    return n


def near_groups(records, limit=20000):
    # BK tree of unique hashes. Distance <=2 is only a review heuristic.
    tree = None
    pairs, total = [], 0
    for row in records:
        if 'dhash' not in row:
            continue
        h = int(row['dhash'], 16)
        stack = [tree] if tree else []
        while stack:
            node = stack.pop()
            d = (h ^ node[0]).bit_count()
            if d <= 2:
                for other in node[1]:
                    if other['pixel_sha256'] != row['pixel_sha256']:
                        total += 1
                        if len(pairs) < limit:
                            pairs.append({'a': other['image_path'], 'b': row['image_path'],
                                          'distance': d, 'status': 'unverified_candidate'})
            stack.extend(child for k, child in node[2].items() if d-2 <= k <= d+2)
        if tree is None:
            tree = [h, [row], {}]
        else:
            node = tree
            while True:
                d = (h ^ node[0]).bit_count()
                if d == 0:
                    node[1].append(row)
                    break
                if d not in node[2]:
                    node[2][d] = [h, [row], {}]
                    break
                node = node[2][d]
    return pairs, total


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output', required=True)
    args = p.parse_args()
    out = new_dir(args.output)
    ds = REPO / 'ai-service/datasets'
    v3root = ds / 'body_shape_p0_v3_20261107'
    bm = ds / 'bodym_full_v1'
    raw = ds / 'body_shape_measurements/bodym_raw'
    v3 = read_json(v3root / 'manifest.json')
    subjects = read_jsonl(bm / 'subject_manifest.jsonl')
    indexed_images = read_jsonl(bm / 'image_manifest.jsonl')
    image_by_path = {(bm/r['local_path']).resolve(): r for r in indexed_images}
    v3_by_path = {(v3root/r['reference_image']).resolve(): r for r in v3['items']}
    paths = set(image_by_path) | set(v3_by_path)
    # All historical classification branches; no Recommendation data is read.
    for f in (ds / 'body_shape_classification').rglob('*'):
        if f.is_file() and f.suffix.lower() in ['.jpg', '.jpeg', '.png', '.webp', '.bmp']:
            paths.add(f.resolve())
    records, failures = [], []
    catalog_changes = []
    inventory = Counter()
    for i, f in enumerate(sorted(paths), 1):
        rel = f.relative_to(REPO).as_posix()
        r = {'image_path': rel, 'file_sha256': None}
        try:
            before = f.stat()
            r['file_sha256'] = sha256(f)
            with Image.open(f) as src:
                src.load()
                im = ImageOps.exif_transpose(src)
                r.update(width=im.width, height=im.height, mode=im.mode,
                         pixel_sha256=pixel_digest(im), dhash=f'{dhash(im):016x}')
            after = f.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise ValueError('Source changed during read; rerun audit')
            old = image_by_path.get(f)
            if old and old['sha256'] != r['file_sha256']:
                catalog_changes.append(rel)
            oldv = v3_by_path.get(f)
            if oldv and oldv['source_sha256'] != r['file_sha256']:
                catalog_changes.append(rel)
            r['domain'] = 'silhouette' if old else 'historical_unverified'
            r['subject_id'] = old.get('subject_key', '') if old else ''
            r['source_split'] = old.get('source_split', '') if old else ''
            inventory[str(f.parent.relative_to(ds)).replace('\\', '/')] += 1
        except Exception as e:
            failures.append({'image_path': rel, 'error': str(e)})
        records.append(r)
        if i % 3000 == 0:
            print(f'Decoded {i}/{len(paths)}', flush=True)
    write_jsonl(out / 'image_inventory.jsonl', records)
    write_json(out / 'decode_errors.json', failures)
    write_json(out / 'directory_counts.json', dict(sorted(inventory.items())))
    exact = defaultdict(list)
    for r in records:
        if r.get('pixel_sha256'):
            exact[r['pixel_sha256']].append(r)
    groups = [{'pixel_sha256': h, 'members': rs} for h, rs in exact.items() if len(rs) > 1]
    write_jsonl(out / 'exact_duplicates.jsonl', groups)
    # BodyM already has many repeated captures; scan every unique decoded content.
    unique = [rs[0] for rs in exact.values()]
    pairs, near_total = near_groups(unique)
    write_jsonl(out / 'near_duplicate_candidates.jsonl', pairs)
    by_path = {r['image_path']: r for r in records}
    raw_subjects, maps, raw_stats, reconciliation = {}, {}, {}, []
    ids = defaultdict(list)
    input_files = [v3root/'manifest.json', bm/'subject_manifest.jsonl', bm/'image_manifest.jsonl']
    for split in ['train', 'testA', 'testB']:
        files = [raw/split/name for name in ['measurements.csv', 'hwg_metadata.csv', 'subject_to_photo_map.csv']]
        input_files.extend(files)
        ms, meta, mapping = [read_csv(f) for f in files]
        md = {r['subject_id']: r for r in meta}
        measures = {r['subject_id']: r for r in ms}
        if len(md) != len(meta) or len(measures) != len(ms) or set(md) != set(measures):
            reconciliation.append({'split': split, 'error': 'nonunique_or_mismatched_subject_keys'})
        photo = defaultdict(list)
        for r in mapping:
            maps.setdefault((split, r['photo_id']), []).append(r['subject_id'])
            photo[r['subject_id']].append(r['photo_id'])
        invalid = Counter()
        for r in ms:
            sid = r['subject_id']
            ids[sid].append(split)
            raw_subjects[(split, sid)] = (r, md.get(sid, {}), photo[sid])
            for k, v in r.items():
                if k != 'subject_id':
                    try:
                        if not math.isfinite(float(v)) or float(v) <= 0:
                            invalid[k] += 1
                    except (ValueError, TypeError):
                        invalid[k] += 1
        raw_stats[split] = {'subjects': len(ms), 'metadata': len(meta), 'mapping_rows': len(mapping),
                            'gender': dict(Counter(r['gender'] for r in meta)),
                            'columns': list(ms[0]), 'invalid_or_missing_positive_measurements': dict(invalid)}
    for r in indexed_images:
        sid = r['subject_key'].split(':', 2)[2]
        if maps.get((r['source_split'], r['photo_id'])) != [sid]:
            reconciliation.append({'image': r['key'], 'error': 'photo_subject_join_mismatch'})
    staging, reviews, measurements = [], [], []
    for s in subjects:
        split, sid = s['source_split'], s['subject_id']
        source = raw_subjects.get((split, sid))
        if source is None or source[0] != s['measurements_original_cm'] or source[1] != s['metadata_original'] or set(source[2]) != set(s['photo_ids']):
            reconciliation.append({'subject_key': s['subject_key'], 'error': 'source_subject_manifest_mismatch'})
        if source is None:
            continue
        m, meta, _ = source
        measurements.append({'subject_key': s['subject_key'], 'gender': meta['gender'],
                             'shoulder_breadth_cm': m['shoulder-breadth'], 'chest_girth_cm': m['chest'],
                             'waist_girth_cm': m['waist'], 'hip_girth_cm': m['hip'],
                             'chest_hip_ratio': float(m['chest'])/float(m['hip']),
                             'waist_hip_ratio': float(m['waist'])/float(m['hip']),
                             'waist_chest_ratio': float(m['waist'])/float(m['chest']),
                             'label': '', 'status': 'measurement_evidence_only'})
        refs = []
        for key in s['image_keys']:
            path = (bm/'images'/key).relative_to(REPO).as_posix()
            refs.append(path)
            r = by_path.get(path, {})
            staging.append(candidate(s['subject_key']+'/'+key, path, sid, 'BodyM', split,
                                     'silhouette', r, s['hard_holds']))
        reviews.append(review_template(s['subject_key'], refs, 'silhouette', by_path))
    for s in v3['items']:
        path = (v3root/s['reference_image']).relative_to(REPO).as_posix()
        staging.append(candidate(s['id'], path, '', 'historical_v3', s['candidate_split'],
                                 'real_clothed', by_path.get(path, {}), s['blockers']))
        reviews.append(review_template(s['id'], [path], 'unverified_image_type', by_path))
    # Reviewer sheets intentionally omit prior labels and all rule outputs.
    write_jsonl(out/'candidates_unapproved.jsonl', staging)
    write_jsonl(out/'reviewer_A.template.jsonl', reviews)
    write_jsonl(out/'reviewer_B.template.jsonl', reviews)
    write_csv(out/'measurement_evidence.csv', measurements)
    write_json(out/'reconciliation_errors.json', reconciliation)
    write_json(out/'input_checksums.json', {f.relative_to(REPO).as_posix(): sha256(f) for f in input_files})
    body_records = [r for r in records if r.get('domain') == 'silhouette']
    body_groups = [rs for rs in exact.values() if any(r.get('domain') == 'silhouette' for r in rs)]
    report = {'audited_at_utc': datetime.now(timezone.utc).isoformat(),
              'image_files': len(records), 'decode_errors': len(failures),
              'changed_since_catalog': catalog_changes, 'reconciliation_errors': len(reconciliation),
              'exact_duplicate_groups_all_branches': len(groups),
              'near_duplicate_candidate_pairs': near_total, 'near_pairs_written': len(pairs),
              'near_pairs_truncated': near_total > len(pairs),
              'near_method': '64bit_dhash_hamming_le_2_unique_decoded_images; not identity proof',
              'bodym': {'images': len(body_records), 'raw_splits': raw_stats,
                        'subject_records': len(subjects), 'unique_ids': len(ids),
                        'cross_split_subject_ids': {sid: sp for sid, sp in ids.items() if len(sp)>1},
                        'exact_duplicate_groups': sum(len(rs)>1 for rs in body_groups),
                        'unique_decoded_images': len(body_groups),
                        'hard_hold_records': sum(bool(s['hard_holds']) for s in subjects),
                        'hard_hold_reasons': dict(Counter(h for s in subjects for h in s['hard_holds'])),
                        'existing_approved_labels': sum(s.get('approved_label') is not None for s in subjects)},
              'v3_522': {'items': len(v3['items']),
                         'reference_labels_not_verified': dict(Counter(s['reference_label'] for s in v3['items'])),
                         'geometry_status': dict(Counter(s['geometry_status'] for s in v3['items'])),
                         'subject_id_missing': sum(not s['subject_id'] for s in v3['items']),
                         'historical_review_present': sum(bool(s['historical_review']) for s in v3['items']),
                         'approved': sum(s.get('training_eligible') is True for s in v3['items'])},
              'v4_approved': 0, 'training_performed': False,
              'ready_for_training': False}
    write_json(out/'audit_summary.json', report)
    print('Completed:', out, flush=True)


def candidate(item, path, sid, dataset, split, domain, physical, holds):
    return {'item_id': item, 'image_path': path, 'subject_id': sid, 'dataset': dataset,
            'source_split': split, 'domain': domain, 'view': 'unknown',
            'file_sha256': physical.get('file_sha256'), 'pixel_sha256': physical.get('pixel_sha256'),
            'label': None, 'label_status': 'unreviewed', 'reviews': [], 'protocol_version': '',
            'hard_holds': holds, 'identity_verified': False, 'geometry_verified': False,
            'view_verified': False, 'quality_verified': False, 'measurement_protocol_verified': False,
            'license_verified': False, 'identity_evidence': '', 'geometry_evidence': '',
            'view_evidence': '', 'quality_evidence': '', 'measurement_evidence': '',
            'license_evidence': '', 'duplicate_review_evidence': ''}


def review_template(key, refs, domain, by_path):
    return {'review_key': key, 'image_paths': refs, 'domain': domain, 'reviewer_id': '',
            'protocol_version': '',
            'image_sha256': {path: by_path.get(path, {}).get('file_sha256') for path in refs},
            'label': None, 'decision': 'pending', 'blind_to_prior_labels': True,
            'reviewed_at': '', 'evidence': '', 'notes': ''}


if __name__ == '__main__':
    main()
