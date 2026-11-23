"""Additional source checks and scoped near-duplicate findings from the physical audit."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
from common import REPO, new_dir, read_json, read_jsonl, read_csv, sha256, write_json, write_jsonl
from audit_data import near_groups


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--audit', required=True)
    p.add_argument('--output', required=True)
    args = p.parse_args()
    audit = Path(args.audit)
    out = new_dir(args.output)
    records = read_jsonl(audit/'image_inventory.jsonl')
    ds = REPO/'ai-service/datasets'
    bm = ds/'bodym_full_v1'
    provenance = read_json(bm/'provenance.json')
    raw = ds/'body_shape_measurements/bodym_raw'
    raw_integrity = [{ 'key': r['key'], 'matches_download_receipt': sha256(raw/r['key']) == r['sha256']}
                     for r in provenance['original_csv_files_and_checksums']]
    raw_measure = {}
    for split in ['train', 'testA', 'testB']:
        for row in read_csv(raw/split/'measurements.csv'):
            raw_measure[(split.lower(), row['subject_id'])] = row
    prepared = read_csv(ds/'body_shape_measurements/bodym_measurements_real.csv')
    mismatches = []
    for r in prepared:
        m = raw_measure.get((r['source_split'], r['subject_id']))
        fields = {'shoulder_breadth_cm': 'shoulder-breadth', 'chest_girth_cm': 'chest',
                  'waist_girth_cm': 'waist', 'hip_girth_cm': 'hip'}
        if m is None or any(abs(float(r[k])-float(m[v])) > .005001 for k, v in fields.items()):
            mismatches.append({'split': r['source_split'], 'subject_id': r['subject_id']})
    subject_rows = read_jsonl(bm/'subject_manifest.jsonl')
    recomputed_height_holds = [s['subject_key'] for s in subject_rows if
        abs(float(s['metadata_original']['height_cm'])-float(s['measurements_original_cm']['height'])) > 5]
    indexed = {(bm/r['local_path']).relative_to(REPO).as_posix() for r in read_jsonl(bm/'image_manifest.jsonl')}
    physical = {f.relative_to(REPO).as_posix() for f in (bm/'images').rglob('*.png')}
    # Separate historical photos, where dHash is less degenerate than binary masks.
    unique = {}
    for r in records:
        if r.get('pixel_sha256') and r.get('domain') != 'silhouette':
            unique.setdefault(r['pixel_sha256'], r)
    pairs, total = near_groups(list(unique.values()), limit=100000)
    write_jsonl(out/'historical_near_duplicate_candidates.jsonl', pairs)
    v3 = read_json(ds/'body_shape_p0_v3_20261107/manifest.json')
    hist = Counter()
    for r in v3['items']:
        if r['historical_review']:
            hist[r['historical_review'].get('action', 'unknown')] += 1
    # Exact duplicates across different historical directories are expected copies,
    # not extra independent subjects. Report cross splits only inside each branch.
    groups = defaultdict(list)
    for r in records:
        if r.get('pixel_sha256'):
            groups[r['pixel_sha256']].append(r)
    cross = Counter()
    for rs in groups.values():
        branch_splits = defaultdict(set)
        for r in rs:
            parts = r['image_path'].split('/')
            if 'body_shape_classification' in parts:
                i = parts.index('body_shape_classification')
                if len(parts) > i+2:
                    branch_splits[parts[i+1]].add(parts[i+2])
        for branch, splits in branch_splits.items():
            # train_original is an archival source, not an evaluation split.
            if len(splits & {'train', 'test', 'valid', 'validation'}) > 1:
                cross[branch] += 1
    write_json(out/'evidence_summary.json', {
        'bodym_raw_csv_receipts': raw_integrity,
        'bodym_prepared_rows': len(prepared), 'prepared_measurement_rounding_mismatches': mismatches,
        'bodym_physical_png_count': len(physical), 'unindexed_png': sorted(physical-indexed),
        'indexed_missing_png': sorted(indexed-physical),
        'height_difference_gt5cm_recomputed_count': len(recomputed_height_holds),
        'v3_groups_not_verified_subjects': len({r['group_id'] for r in v3['items']}),
        'v3_historical_review_actions': dict(hist),
        'historical_unique_pixels': len(unique), 'historical_near_pairs': total,
        'historical_near_pairs_truncated': total > len(pairs),
        'exact_cross_split_groups_within_historical_branch': dict(cross),
        'training_performed': False})


if __name__ == '__main__':
    main()
