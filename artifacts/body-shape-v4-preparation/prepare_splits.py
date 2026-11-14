"""Validate independently reviewed records, then split people, never images.

No review is auto-approved. No pseudo-ID is assigned to unknown subjects.
BodyM testA/testB remain test. BodyM train is split train/validation only.
Other verified subjects are stratified by label/domain, 70/15/15.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import random
from pathlib import Path
from PIL import Image, ImageOps
from audit_data import pixel_digest

from common import (CLASSES, image_path, new_dir, read_jsonl, review_errors,
                    sha256, write_json, write_jsonl)


def person_key(row):
    # Identity namespace must be global within a dataset, never include split.
    # Cross-dataset same people require the same identity_group (reviewed registry).
    return row.get('identity_group') or row['dataset'] + ':' + row['subject_id']


def validate(rows, root, require_split=False):
    errors, item_ids = [], set()
    people, hashes, pixels = defaultdict(list), defaultdict(list), defaultdict(list)
    for r in rows:
        item = r.get('item_id', '<missing>')
        reasons = review_errors(r)
        if item in item_ids:
            reasons.append('duplicate_item_id')
        item_ids.add(item)
        if not r.get('file_sha256') or not r.get('pixel_sha256'):
            reasons.append('missing_hash')
        # Fail closed on review metadata before spending time decoding rejected files.
        if not reasons:
            try:
                path = image_path(root, r)
                if sha256(path) != r.get('file_sha256'):
                    reasons.append('file_hash_mismatch')
                with Image.open(path) as im:
                    im.load()
                    if pixel_digest(ImageOps.exif_transpose(im)) != r.get('pixel_sha256'):
                        reasons.append('decoded_pixel_hash_mismatch')
            except (OSError, KeyError, ValueError) as e:
                reasons.append('image_error:' + str(e))
        if require_split and r.get('split') not in ['train', 'validation', 'test']:
            reasons.append('invalid_split')
        if r.get('dataset') == 'BodyM':
            if r.get('source_split') not in ['train', 'testA', 'testB']:
                reasons.append('unknown_official_split')
            if require_split and r['source_split'] in ['testA', 'testB'] and r.get('split') != 'test':
                reasons.append('official_test_promoted_to_development')
            if require_split and r['source_split'] == 'train' and r.get('split') == 'test':
                reasons.append('official_train_reassigned_to_test')
        if r.get('subject_id') and r.get('dataset'):
            people[person_key(r)].append(r)
        else:
            reasons.append('missing_person_or_dataset')
        hashes[r.get('file_sha256')].append(r)
        pixels[r.get('pixel_sha256')].append(r)
        if reasons:
            errors.append({'item_id': item, 'reasons': sorted(set(reasons))})
    for who, rs in people.items():
        if len({r.get('label') for r in rs}) > 1:
            errors.append({'person': who, 'reason': 'conflicting_person_labels'})
        if len({r['source_split'] for r in rs if r['dataset'] == 'BodyM'}) > 1:
            errors.append({'person': who, 'reason': 'unresolved_cross_official_split_identity'})
        if require_split and len({r.get('split') for r in rs}) > 1:
            errors.append({'person': who, 'reason': 'subject_leakage'})
    for method, groups in [('file', hashes), ('pixel', pixels)]:
        for h, rs in groups.items():
            if h and len(rs) > 1:
                # Require one representative per decoded content in final release.
                errors.append({'reason': 'duplicate_'+method, 'items': [r['item_id'] for r in rs]})
    if not rows:
        errors.append({'reason': 'empty_manifest'})
    return errors


def split_subjects(rows, seed):
    people = defaultdict(list)
    for r in rows:
        people[person_key(r)].append(r)
    strata = defaultdict(list)
    assigned = {}
    for who, rs in sorted(people.items()):
        official_test = any(r['dataset'] == 'BodyM' and r['source_split'] in ['testA', 'testB'] for r in rs)
        if official_test or any(r.get('role') == 'external_real_test' for r in rs):
            assigned[who] = 'test'
        else:
            bm_train = any(r['dataset'] == 'BodyM' for r in rs)
            strata[(rs[0]['label'], tuple(sorted({r['domain'] for r in rs})), bm_train)].append(who)
    rng = random.Random(seed)
    for (_, _, bm_train), keys in sorted(strata.items()):
        rng.shuffle(keys)
        n = len(keys)
        nv = max(1, round(n * .15)) if n >= 3 else 0
        nt = 0 if bm_train else (max(1, round(n * .15)) if n >= 3 else 0)
        for i, who in enumerate(keys):
            assigned[who] = 'test' if i < nt else ('validation' if i < nt+nv else 'train')
    return [{**r, 'split': assigned[person_key(r)]} for r in rows]


def coverage(rows):
    result = {}
    for split in ['train', 'validation', 'test']:
        selected = [r for r in rows if r.get('split') == split]
        result[split] = {'images': len(selected), 'subjects_per_class': {
            c: len({person_key(r) for r in selected if r['label'] == c}) for c in CLASSES},
            'domains': dict(Counter(r['domain'] for r in selected))}
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--manifest', required=True)
    p.add_argument('--data-root', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--seed', type=int, default=20261107)
    p.add_argument('--validate-only', action='store_true')
    args = p.parse_args()
    rows = read_jsonl(args.manifest)
    errors = validate(rows, args.data_root, args.validate_only)
    out = new_dir(args.output)
    write_json(out/'validation_errors.json', errors)
    if errors:
        write_json(out/'status.json', {'ready': False, 'errors': len(errors), 'training_performed': False})
        print(f'BLOCKED: {len(errors)} invalid records/groups; see {out}')
        return 2
    result = rows if args.validate_only else split_subjects(rows, args.seed)
    errors = validate(result, args.data_root, True)
    if errors:
        write_json(out/'post_split_errors.json', errors)
        return 2
    write_jsonl(out/'manifest.jsonl', result)
    write_json(out/'coverage.json', coverage(result))
    write_json(out/'provenance.json', {'input_sha256': sha256(args.manifest), 'seed': args.seed,
                                      'method': 'subject_stratified_official_test_preserved',
                                      'training_performed': False})
    print('Validated split saved:', out)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
