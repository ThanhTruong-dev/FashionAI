"""Prepare two blind review sheets and a technical QC sheet from audited candidates."""
import argparse
from collections import defaultdict
from common import new_dir, read_jsonl, write_json, write_jsonl
from assemble_reviews import QC_FIELDS


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--candidates', required=True)
    p.add_argument('--output', required=True)
    args = p.parse_args()
    groups = defaultdict(list)
    rows = read_jsonl(args.candidates)
    for r in rows:
        key = ('BodyM:'+r['source_split']+':'+r['subject_id'] if r['dataset'] == 'BodyM' else r['item_id'])
        groups[key].append(r)
    sheets = []
    for key, rs in groups.items():
        sheets.append({'review_key': key, 'image_paths': [r['image_path'] for r in rs],
                       'image_sha256': {r['image_path']: r['file_sha256'] for r in rs},
                       'reviewer_id': '', 'label': None, 'decision': 'pending',
                       'protocol_version': '',
                       'blind_to_prior_labels': True, 'reviewed_at': '', 'evidence': '', 'notes': ''})
    out = new_dir(args.output)
    write_jsonl(out/'reviewer_A.template.jsonl', sheets)
    write_jsonl(out/'reviewer_B.template.jsonl', sheets)
    write_jsonl(out/'technical_qc.template.jsonl', [
        {'item_id': r['item_id'], **{k: r[k] for k in QC_FIELDS if k in r}} for r in rows])
    write_json(out/'summary.json', {'review_units': len(sheets), 'image_candidates': len(rows),
                                   'approved_labels': 0, 'training_performed': False})


if __name__ == '__main__':
    main()
