"""Shared paths/helpers for an additive BodyM catalog; no model imports."""
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parents[2]
PROJECT = BASE.parent
OUTPUT = BASE / 'datasets/bodym_full_v1'
SOURCE = BASE / 'datasets/body_shape_measurements'
PILOT = BASE / 'datasets/bodym_linkage_pilot_v1'
CODE = Path(__file__).resolve().parent
BUCKET = 'https://amazon-bodym.s3.us-west-2.amazonaws.com'
HOST = 'amazon-bodym.s3.us-west-2.amazonaws.com'
SPLITS = ('train', 'testA', 'testB')
sys.path.insert(0, str(BASE / 'data_prep/bodym'))
from audit_bodym import digest, read_csv, read_json, require_unique


def require(condition, message):
    if not condition:
        raise ValueError(message)


def save_json(path, value):
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def write_jsonl(path, values):
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        for value in values:
            stream.write(json.dumps(value, ensure_ascii=False, allow_nan=False)+'\n')


def read_jsonl(path):
    with Path(path).open(encoding='utf-8') as stream:
        return [json.loads(line) for line in stream if line.strip()]


def protected_snapshot():
    ignored = {'.git', '.venv', 'venv', 'node_modules', '__pycache__', '.pytest_cache',
               'bin', 'obj', '.next', 'dist', '.aws', '.codex'}
    result = {}
    for parent, dirs, files in os.walk(PROJECT):
        dirs[:] = [d for d in dirs if d not in ignored and
                   not (Path(parent)/d).resolve().is_relative_to(OUTPUT) and
                   not (Path(parent)/d).resolve().is_relative_to(CODE)]
        for name in files:
            path = Path(parent)/name
            if not path.is_symlink():
                result[path.relative_to(PROJECT).as_posix()] = digest(path)
    return result


def sources():
    """Read the already verified originals, without rerunning the pilot audit."""
    subjects, photo_owner = {}, {}
    for split in SPLITS:
        root = SOURCE/'bodym_raw'/split
        _, meta = read_csv(root/'hwg_metadata.csv')
        _, measures = read_csv(root/'measurements.csv')
        _, mapping = read_csv(root/'subject_to_photo_map.csv')
        by_meta = require_unique(meta, 'subject_id', f'{split} metadata join')
        by_measure = require_unique(measures, 'subject_id', f'{split} measurement join')
        require(set(by_meta) == set(by_measure), 'Ambiguous source join')
        for subject_id in by_meta:
            key = f'BodyM:{split}:{subject_id}'
            subjects[key] = {'subject_key': key, 'source_split': split, 'subject_id': subject_id,
                             'metadata_original': by_meta[subject_id],
                             'measurements_original_cm': by_measure[subject_id], 'photo_ids': []}
        for row in mapping:
            photo_key = (split, row['photo_id'])
            require(photo_key not in photo_owner, 'Duplicate photo key in join')
            key = f"BodyM:{split}:{row['subject_id']}"
            require(key in subjects, 'Orphan photo ID')
            photo_owner[photo_key] = key
            subjects[key]['photo_ids'].append(row['photo_id'])
    return subjects, photo_owner


def safe_image_key(key):
    parts = key.split('/')
    require(len(parts) == 3 and parts[0] in SPLITS and parts[1] in ('mask', 'mask_left'), 'Unexpected source prefix')
    require(parts[2].endswith('.png') and all(c.isalnum() or c in '_-' for c in parts[2][:-4]), 'Unsafe image key')
    return key


def subject_flags():
    old_review = read_json(PILOT/'review_queue.json')
    flags = {f"BodyM:{r['source_split']}:{r['subject_id']}": r['review_reasons'] for r in old_review['records']}
    return flags, old_review
