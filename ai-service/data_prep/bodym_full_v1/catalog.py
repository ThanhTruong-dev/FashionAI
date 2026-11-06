"""Build a complete catalog, quarantine unresolved identities, trial <=40 subjects.

No bulk classification: evaluate() is called only inside bounded_rule_trial().
All approved labels stay null and training is disabled for every record.
"""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import csv
import hashlib
import json
import os

from common import *
import rules


def relative(path):
    return os.path.relpath(path, OUTPUT).replace('\\', '/')


def bounded_rule_trial(subjects):
    pilot = read_json(PILOT/'plan.json')['subjects']
    keys = [f"BodyM:{r['source_split']}:{r['subject_id']}" for r in pilot]
    extras = [key for key, row in subjects.items() if row['source_split'] == 'train' and key not in keys
              and row['metadata_original']['gender'] == 'female' and not row['hard_holds']]
    extras.sort(key=lambda key: hashlib.sha256(('bodym-rule-preview-2026-v1:'+key).encode()).hexdigest())
    keys.extend(extras[:20])
    require(len(keys) == len(set(keys)) == 40, 'Rule trial must be exactly 40 distinct subjects')
    examples = []
    for key in keys:
        row = subjects[key]
        require(row['source_split'] == 'train', 'Never use testA/testB to choose labeling thresholds')
        m = row['measurements_original_cm']
        trial = rules.evaluate(m['chest'], m['waist'], m['hip'],
                               female_population=row['metadata_original']['gender'] == 'female',
                               hard_holds=row['hard_holds'])
        row['rule_trial'] = trial
        row['experimental_label'] = trial['experimental_label']
        row['label_status'] = 'experimental_unreviewed_sample_only'
        examples.append({'subject_key': key, 'source_split': row['source_split'], 'subject_id': row['subject_id'],
                         'gender_from_metadata': row['metadata_original']['gender'],
                         'shoulder_breadth_cm': m['shoulder-breadth'], 'chest_girth_cm': m['chest'],
                         'waist_girth_cm': m['waist'], 'hip_girth_cm': m['hip'],
                         'hard_holds': row['hard_holds'], 'statistical_screen_only': row['statistical_screen_only'],
                         'image_keys': row['image_keys'], **trial})
    return examples


def build():
    require((OUTPUT/'download_complete.json').is_file(), 'Complete image download first')
    require(not (OUTPUT/'subject_manifest.jsonl').exists(), 'Catalog already exists; no overwrite')
    receipts = read_jsonl(OUTPUT/'downloads.jsonl')
    subjects, owners = sources()
    source_manifest = read_json(SOURCE/'source_manifest.json')
    flags, old_review = subject_flags()
    duplicates = defaultdict(list)
    by_subject = defaultdict(list)
    for item in receipts:
        expected = owners[(item['source_split'], item['photo_id'])]
        require(item['subject_key'] == expected, 'Receipt subject differs from official mapping')
        require(item['key'] == safe_image_key(item['key']), 'Invalid source object key')
        duplicates[item['decoded_pixels_sha256']].append(item)
        by_subject[expected].append(item)
    require(len(receipts) == 17956 and len(by_subject) == 2505, 'Incomplete source coverage')
    duplicate_groups = []
    leakage_groups = []
    canonical_by_key = {}
    image_identity_holds = defaultdict(set)
    for pixel_hash, members in duplicates.items():
        canonical = min(item['key'] for item in members)
        for item in members:
            canonical_by_key[item['key']] = canonical
        if len(members) <= 1:
            continue
        keys = sorted({item['subject_key'] for item in members})
        splits = sorted({item['source_split'] for item in members})
        group = {'decoded_pixels_sha256': pixel_hash, 'image_keys': sorted(item['key'] for item in members),
                 'subject_keys': keys, 'source_splits': splits, 'canonical_content_key': canonical,
                 'status': 'exact_content_duplicate_originals_retained',
                 'not_proof_of_same_person': True}
        duplicate_groups.append(group)
        if len(keys) > 1:
            leakage_groups.append(group)
            for key in keys:
                image_identity_holds[key].add('cross_split_exact_pixel_content' if len(splits) > 1
                                              else 'cross_subject_exact_pixel_content')
    for key, row in subjects.items():
        reasons = flags.get(key, [])
        kinds = {r['kind'] for r in reasons}
        holds = set(image_identity_holds[key])
        if 'cross_split_subject_id' in kinds:
            holds.add('cross_split_subject_id_unresolved')
        if 'height_difference_over_5cm' in kinds:
            holds.add('metadata_mesh_height_discrepancy')
        identity_hold = any('cross_' in value for value in holds)
        image_rows = sorted(by_subject[key], key=lambda item: item['key'])
        quality_keys = [r['key'] for r in image_rows if r['empty_mask'] or r['foreground_touches_edges']]
        original_meta = SOURCE/'bodym_raw'/row['source_split']/'hwg_metadata.csv'
        original_measure = SOURCE/'bodym_raw'/row['source_split']/'measurements.csv'
        original_map = SOURCE/'bodym_raw'/row['source_split']/'subject_to_photo_map.csv'
        row.update({'image_keys': [r['key'] for r in image_rows], 'source_image_count': len(image_rows),
                    'unique_decoded_contents_within_subject': len({r['decoded_pixels_sha256'] for r in image_rows}),
                    'technical_join_status': 'source_keys_linked_all_images_available',
                    'hard_holds': sorted(holds), 'source_review_flags': reasons,
                    'statistical_screen_only': bool(kinds & {'prepared_numeric_screen', 'raw_14_numeric_screen'}),
                    'statistical_flags_are_automatic_exclusion': False,
                    'identity_status': 'quarantined_pending_source_review' if identity_hold else 'no_known_identity_conflict',
                    'catalog_partition': 'quarantine' if identity_hold else row['source_split'],
                    'metadata_height_cm': row['metadata_original']['height_cm'],
                    'mesh_height_cm': row['measurements_original_cm']['height'],
                    'height_difference_cm': abs(float(row['metadata_original']['height_cm'])-
                                                float(row['measurements_original_cm']['height'])),
                    'image_quality_flag_keys': quality_keys, 'image_quality_review_status': 'pending_human_review',
                    'official_view': 'unknown', 'session_pairs_verified': False,
                    'manual_review_status': 'pending_human_review', 'approved_label': None,
                    'experimental_label': 'unknown', 'label_status': 'not_evaluated_not_approved', 'rule_trial': None,
                    'eligible_for_training': False, 'label_review_candidate': not holds,
                    'source_files': {'metadata': relative(original_meta), 'measurements': relative(original_measure),
                                     'subject_to_photo_map': relative(original_map)},
                    'measurement_unit': 'cm', 'license_scope': 'noncommercial_research_only_pending_clarification'})
    # This is the only application of the rules; all other source records remain unevaluated.
    trial = bounded_rule_trial(subjects)
    save_json(OUTPUT/'rule_hypotheses.json', rules.specification())
    save_json(OUTPUT/'rule_trial_40.json', {'sample_size': len(trial), 'sampling': '20 existing pilot subjects + 20 deterministic female train subjects',
              'population_estimate': False, 'heldout_splits_evaluated': [], 'examples': trial,
              'experimental_distribution': {label: sum(r['experimental_label'] == label for r in trial) for label in rules.LABELS},
              'female_only_experimental_distribution': {label: sum(r['experimental_label'] == label and r['gender_from_metadata'] == 'female'
                                                                    for r in trial) for label in rules.LABELS},
              'approved_label_count': 0})
    write_jsonl(OUTPUT/'subject_manifest.jsonl', [subjects[key] for key in sorted(subjects)])
    write_jsonl(OUTPUT/'quarantined_subjects.jsonl', [r for r in subjects.values() if r['catalog_partition'] == 'quarantine'])
    write_jsonl(OUTPUT/'duplicate_content_groups.jsonl', duplicate_groups)
    save_json(OUTPUT/'identity_review_groups.json', {'groups': leakage_groups,
              'source_duplicate_ids_reused_from_pilot': old_review['duplicate_details'],
              'near_duplicates_scanned': False,
              'identity_independence_guaranteed': False, 'interpretation': 'Exact pixel similarity is a review signal, not a biometric identity claim'})
    image_rows = []
    for item in sorted(receipts, key=lambda row: row['key']):
        subject = subjects[item['subject_key']]
        m = subject['measurements_original_cm']
        image_rows.append({**item, 'official_view': 'unknown', 'session_pairs_verified': False,
              'measurements_original_cm': {name: m[name] for name in ('shoulder-breadth', 'chest', 'waist', 'hip')},
              'measurement_unit': 'cm', 'metadata_height_cm': subject['metadata_height_cm'],
              'mesh_height_cm': subject['mesh_height_cm'], 'catalog_partition': subject['catalog_partition'],
              'identity_status': subject['identity_status'], 'subject_hard_holds': subject['hard_holds'],
              'subject_statistical_screen_only': subject['statistical_screen_only'],
              'manual_review_status': subject['manual_review_status'],
              'canonical_content_key': canonical_by_key[item['key']],
              'repeated_content': len(duplicates[item['decoded_pixels_sha256']]) > 1,
              'experimental_label': subject['experimental_label'], 'label_status': subject['label_status'],
              'approved_label': None, 'eligible_for_training': False,
              'source_measurements_file': subject['source_files']['measurements'],
              'license_scope': subject['license_scope']})
    write_jsonl(OUTPUT/'image_manifest.jsonl', image_rows)
    write_flat_csv(image_rows)
    split_root = OUTPUT/'source_splits'
    split_root.mkdir()
    for split in SPLITS:
        members = [r for r in subjects.values() if r['source_split'] == split]
        save_json(split_root/f'{split}.json', {'source_split': split, 'all_original_subject_keys': sorted(r['subject_key'] for r in members),
                  'label_review_candidate_keys': sorted(r['subject_key'] for r in members if r['label_review_candidate']),
                  'quarantined_subject_keys': sorted(r['subject_key'] for r in members if r['catalog_partition'] == 'quarantine'),
                  'training_enabled': False, 'approved_training_subject_keys': []})
    review_rows = [r for r in subjects.values() if r['source_review_flags'] or r['hard_holds'] or r['image_quality_flag_keys']]
    write_jsonl(OUTPUT/'review_queue.jsonl', review_rows)
    write_subject_review_csv(review_rows)
    summary = make_summary(subjects, image_rows, duplicate_groups, leakage_groups, trial, old_review)
    save_json(OUTPUT/'summary.json', summary)
    save_json(OUTPUT/'provenance.json', {'created_at': datetime.now(timezone.utc).isoformat(),
              'registry_url': 'https://registry.opendata.aws/bodym/', 'official_bucket': BUCKET,
              'original_csv_manifest': relative(SOURCE/'source_manifest.json'),
              'original_csv_files_and_checksums': source_manifest['files'],
              'accepted_pilot_validation': relative(PILOT/'verification.json'),
              'accepted_pilot_mapping_source_check': relative(PILOT/'mapping_source_check.json'),
              'accepted_pilot_review_queue': relative(PILOT/'review_queue.json'),
              'source_download_log': 'downloads.jsonl', 'original_bytes_preserved': True,
              'license_declared': 'CC BY-NC 4.0',
              'license_url_mismatch': 'Official text is NonCommercial but linked URL is CC BY 4.0; unresolved',
              'use_scope': 'noncommercial_research_only_pending_publisher_clarification',
              'attribution': 'BodyM / Amazon; Nataniel Ruiz et al., Human Body Measurement Estimation with Adversarial Augmentation, 3DV 2022',
              'changes': 'Catalog joins, checksums, quarantine flags, bounded unapproved rule trial; source PNGs unchanged',
              'all_image_paths_relative_to': 'this catalog directory', 'source_split_unchanged': True,
              'models_loaded_or_trained': False})
    from report import write_reports
    write_reports(subjects, image_rows, trial, summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def write_flat_csv(rows):
    fields = ['source_split', 'subject_key', 'photo_id', 'source_variant', 'key', 'local_path', 'url', 'sha256',
              'decoded_pixels_sha256', 'bytes', 'width', 'height', 'official_view',
              'shoulder_breadth_cm', 'chest_girth_cm', 'waist_girth_cm', 'hip_girth_cm',
              'catalog_partition', 'identity_status', 'hard_holds', 'statistical_screen_only',
              'foreground_touches_edges', 'canonical_content_key', 'repeated_content',
              'manual_review_status', 'experimental_label', 'label_status', 'approved_label',
              'eligible_for_training', 'license_scope']
    with (OUTPUT/'image_manifest.csv').open('x', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            m = row['measurements_original_cm']
            flat = {field: row.get(field, '') for field in fields}
            flat.update({'shoulder_breadth_cm': m['shoulder-breadth'], 'chest_girth_cm': m['chest'],
                         'waist_girth_cm': m['waist'], 'hip_girth_cm': m['hip'],
                         'hard_holds': json.dumps(row['subject_hard_holds']),
                         'statistical_screen_only': row['subject_statistical_screen_only'],
                         'foreground_touches_edges': json.dumps(row['foreground_touches_edges'])})
            writer.writerow(flat)


def write_subject_review_csv(rows):
    fields = ['subject_key', 'source_split', 'subject_id', 'metadata_height_cm', 'mesh_height_cm',
              'height_difference_cm', 'catalog_partition', 'hard_holds', 'statistical_screen_only',
              'image_quality_flag_count', 'manual_review_status', 'experimental_label', 'approved_label']
    with (OUTPUT/'review_queue.csv').open('x', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({**{field: row.get(field, '') for field in fields},
                             'hard_holds': json.dumps(row['hard_holds']),
                             'image_quality_flag_count': len(row['image_quality_flag_keys'])})


def make_summary(subjects, images, duplicate_groups, leakage_groups, trial, old_review):
    rows = list(subjects.values())
    hard = [r for r in rows if r['hard_holds']]
    return {'created_at': datetime.now(timezone.utc).isoformat(),
        'png_objects': len(images), 'png_bytes': sum(r['bytes'] for r in images),
        'unique_source_photo_ids': len({r['photo_id'] for r in images}),
        'source_subject_records': len(rows), 'globally_unique_subject_ids': len({r['subject_id'] for r in rows}),
        'all_original_split_counts': {split: {'subject_records': sum(r['source_split'] == split for r in rows),
                                             'png_objects': sum(r['source_split'] == split for r in images)} for split in SPLITS},
        'unique_decoded_contents': len({r['decoded_pixels_sha256'] for r in images}),
        'exact_content_duplicate_groups': len(duplicate_groups),
        'redundant_png_content_copies': len(images)-len({r['decoded_pixels_sha256'] for r in images}),
        'cross_subject_content_groups': len(leakage_groups),
        'cross_split_content_groups': sum(len(r['source_splits']) > 1 for r in leakage_groups),
        'identity_quarantined_subject_records': sum(r['catalog_partition'] == 'quarantine' for r in rows),
        'identity_quarantined_unique_ids': len({r['subject_id'] for r in rows if r['catalog_partition'] == 'quarantine'}),
        'height_discrepancy_subject_records': sum('metadata_mesh_height_discrepancy' in r['hard_holds'] for r in rows),
        'hard_hold_union_subject_records': len(hard),
        'candidate_subject_records_for_label_review': sum(r['label_review_candidate'] for r in rows),
        'original_measurement_identity_review_records': old_review['pending_records_union'],
        'statistical_screened_records_retained_as_review_candidates': sum(r['statistical_screen_only'] and r['label_review_candidate'] for r in rows),
        'image_foreground_touches_frame_files': sum(bool(r['foreground_touches_edges']) for r in images),
        'empty_mask_files': sum(r['empty_mask'] for r in images),
        'review_queue_union_subject_records': sum(bool(r['source_review_flags'] or r['hard_holds'] or r['image_quality_flag_keys']) for r in rows),
        'rule_trial_subject_records': len(trial), 'rule_trial_source_splits': sorted({r['source_split'] for r in trial}),
        'rule_trial_distribution_not_population_estimate': {label: sum(r['experimental_label'] == label for r in trial) for label in rules.LABELS},
        'subjects_not_rule_evaluated': sum(r['rule_trial'] is None for r in rows),
        'approved_subject_labels': 0, 'approved_training_subjects': 0,
        'official_view_semantics_verified': False, 'session_pairs_verified': False,
        'training_performed': False, 'ready_for_trusted_five_shape_training': False,
        'license_scope': 'noncommercial_research_only_pending_clarification'}


if __name__ == '__main__':
    build()
