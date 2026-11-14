"""Merge two independent reviewer exports with a separate technical QC sheet.

Never infers a label, resolves a disagreement or clears holds automatically.
QC is keyed by item_id; reviewed labels are keyed by BodyM subject_key or BS3 ID.
"""
import argparse
from common import (CLASSES, new_dir, read_jsonl, review_errors, sha256,
                    write_json, write_jsonl)

QC_FIELDS = ['subject_id', 'identity_group', 'view', 'domain', 'hard_holds',
             'identity_verified', 'geometry_verified', 'view_verified', 'quality_verified',
             'measurement_protocol_verified', 'license_verified', 'identity_evidence',
             'geometry_evidence', 'view_evidence', 'quality_evidence', 'measurement_evidence',
             'license_evidence', 'duplicate_review_evidence', 'protocol_version',
             'role', 'clothing_group', 'capture_group']


def unique(rows, key):
    result = {}
    for r in rows:
        if not r.get(key) or r[key] in result:
            raise ValueError('Blank/duplicate '+key)
        result[r[key]] = r
    return result


def merge(candidate, a, b, qc):
    r = dict(candidate)
    if qc:
        r.update({k: qc[k] for k in QC_FIELDS if k in qc})
    reasons = []
    if not a or not b or not qc:
        return r, ['missing_two_reviews_or_technical_qc']
    if a.get('decision') != 'approve' or b.get('decision') != 'approve':
        reasons.append('pending_rejected_or_uncertain_review')
    if a.get('label') not in CLASSES or a.get('label') != b.get('label'):
        reasons.append('labels_missing_or_disagree')
    for review in [a, b]:
        if review.get('image_sha256', {}).get(r['image_path']) != r.get('file_sha256'):
            reasons.append('review_not_bound_to_exact_image')
    if reasons:
        return r, reasons
    r.update(label=a['label'], label_status='independently_verified', reviews=[
        {k: v for k, v in rev.items() if k not in ['image_paths', 'image_sha256']} |
        {'reviewed_file_sha256': r['file_sha256']} for rev in [a, b]])
    reasons = review_errors(r)
    return r, reasons


def main():
    p = argparse.ArgumentParser()
    for arg in ['candidates', 'reviewer-a', 'reviewer-b', 'qc', 'output']:
        p.add_argument('--'+arg, required=True)
    args = p.parse_args()
    candidates = read_jsonl(args.candidates)
    a, b = [unique(read_jsonl(f), 'review_key') for f in [args.reviewer_a, args.reviewer_b]]
    qc = unique(read_jsonl(args.qc), 'item_id')
    approved, pending = [], []
    for candidate in candidates:
        key = ('BodyM:'+candidate['source_split']+':'+candidate['subject_id']
               if candidate['dataset'] == 'BodyM' else candidate['item_id'])
        r, errors = merge(candidate, a.get(key), b.get(key), qc.get(candidate['item_id']))
        if errors:
            pending.append({'item_id': r['item_id'], 'reasons': errors})
        else:
            approved.append(r)
    out = new_dir(args.output)
    write_jsonl(out/'approved.jsonl', approved)
    write_jsonl(out/'pending.jsonl', pending)
    write_json(out/'summary.json', {'approved_images': len(approved), 'pending_images': len(pending),
                                   'training_performed': False, 'inputs': {
        name: sha256(getattr(args, name)) for name in ['candidates', 'reviewer_a', 'reviewer_b', 'qc']}})


if __name__ == '__main__':
    main()
