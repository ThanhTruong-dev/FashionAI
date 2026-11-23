"""Shared IO and fail-closed V4 review contract. No source mutations."""
import csv
import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
REPO = BASE.parents[1]
CLASSES = ['apple', 'pear', 'hourglass', 'rectangle', 'inverted_triangle']


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def read_jsonl(path):
    with Path(path).open(encoding='utf-8-sig') as f:
        return [json.loads(line) for line in f if line.strip()]


def read_csv(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def output_path(path):
    p = Path(path).resolve()
    allowed = [BASE, Path('/kaggle/working/artifacts/body-shape-v4-preparation').resolve()]
    if not any(p.is_relative_to(root) for root in allowed):
        raise ValueError('Output must remain inside artifacts/body-shape-v4-preparation')
    return p


def new_dir(path):
    p = output_path(path)
    p.mkdir(parents=True, exist_ok=False)
    return p


def write_json(path, value):
    p = output_path(path)
    with p.open('x', encoding='utf-8') as f:
        json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)


def write_jsonl(path, rows):
    with output_path(path).open('x', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, allow_nan=False) + '\n')


def write_csv(path, rows, fields=None):
    rows = list(rows)
    fields = fields or (list(rows[0]) if rows else [])
    with output_path(path).open('x', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def image_path(root, row):
    root = Path(root).resolve()
    p = (root / row['image_path']).resolve()
    if not p.is_relative_to(root):
        raise ValueError('Image escapes data root')
    return p


def review_errors(row):
    errors = []
    if row.get('label') not in CLASSES or row.get('label_status') != 'independently_verified':
        errors.append('label_not_independently_verified')
    reviews = row.get('reviews', [])
    if len(reviews) != 2 or len({r.get('reviewer_id') for r in reviews}) != 2:
        errors.append('requires_two_distinct_reviewers')
    for r in reviews:
        if (r.get('decision') != 'approve' or not r.get('reviewer_id') or r.get('label') != row.get('label') or
                r.get('blind_to_prior_labels') is not True or not r.get('evidence') or
                not r.get('reviewed_at') or r.get('reviewed_file_sha256') != row.get('file_sha256')):
            errors.append('incomplete_or_disagreeing_review')
        if not row.get('protocol_version') or r.get('protocol_version') != row.get('protocol_version'):
            errors.append('review_protocol_mismatch')
    for key in ['identity_verified', 'geometry_verified', 'view_verified', 'quality_verified',
                'measurement_protocol_verified', 'license_verified']:
        if row.get(key) is not True:
            errors.append(key)
    for key in ['subject_id', 'identity_evidence', 'geometry_evidence', 'view_evidence',
                'quality_evidence', 'measurement_evidence', 'license_evidence', 'protocol_version',
                'duplicate_review_evidence']:
        if not row.get(key):
            errors.append(key)
    if row.get('hard_holds'):
        errors.append('unresolved_hard_holds')
    if row.get('domain') not in ['silhouette', 'real_clothed']:
        errors.append('unsupported_domain')
    if row.get('view') != 'front':
        errors.append('single_front_image_model_requires_front_view')
    return sorted(set(errors))
