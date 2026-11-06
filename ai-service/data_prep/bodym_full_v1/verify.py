"""Verify the NEW full manifest/copies; reuse accepted pilot conclusions."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from html.parser import HTMLParser
import hashlib
import json
import re
import shutil
import subprocess
import urllib.parse

from common import *


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.images, self.scripts = [], [], []
        self.inscript = False
        self.articles = 0
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'img':
            self.images.append(attrs['src'])
        elif tag == 'a' and 'href' in attrs:
            self.links.append(attrs['href'])
        elif tag == 'article':
            self.articles += 1
        elif tag == 'script':
            self.inscript = True
    def handle_endtag(self, tag):
        if tag == 'script':
            self.inscript = False
    def handle_data(self, data):
        if self.inscript:
            self.scripts.append(data)


def verify():
    plan = read_json(OUTPUT/'download_plan.json')
    summary = read_json(OUTPUT/'summary.json')
    downloads = read_jsonl(OUTPUT/'downloads.jsonl')
    subjects = {r['subject_key']: r for r in read_jsonl(OUTPUT/'subject_manifest.jsonl')}
    images = read_jsonl(OUTPUT/'image_manifest.jsonl')
    original, owners = sources()
    checks = []
    def check(condition, name):
        require(condition, name)
        checks.append(name)
    expected = {r['key']: r for r in plan['objects']}
    check(len(images) == len(downloads) == len(expected) == 17956 and
          {r['key'] for r in images} == {r['key'] for r in downloads} == set(expected), 'full_inventory_covered_exactly_once')
    check(len(subjects) == len(original) == 2505 and set(subjects) == set(original), 'all_source_subject_records_present')
    receipts = {r['key']: r for r in downloads}
    for index, image in enumerate(images, 1):
        key = image['key']
        receipt, item = receipts[key], expected[key]
        require(image['subject_key'] == owners[(image['source_split'], image['photo_id'])], f'Incorrect photo join: {key}')
        require(image['source_split'] == key.split('/')[0] and image['source_variant'] == key.split('/')[1], 'Source split changed')
        require(image['local_path'] == 'images/'+safe_image_key(key) and image['url'] == BUCKET+'/'+key, 'Incorrect path/URL')
        path = OUTPUT/image['local_path']
        data = path.read_bytes()
        require(len(data) == item['bytes'] == receipt['bytes'] == image['bytes'], 'File length mismatch')
        require(hashlib.sha256(data).hexdigest() == image['sha256'] == receipt['sha256'], f'File hash mismatch: {key}')
        require(image['decoded_pixels_sha256'] == receipt['decoded_pixels_sha256'] and receipt['decoded_successfully'], 'Missing decode receipt')
        if receipt['transfer_action'] == 'official_AWS_GET':
            etag = receipt['etag'].strip('"')
            if re.fullmatch('[0-9a-fA-F]{32}', etag):
                require(hashlib.md5(data).hexdigest() == etag.lower(), 'ETag checksum mismatch')
        owner = subjects[image['subject_key']]
        m = original[image['subject_key']]['measurements_original_cm']
        require(image['measurements_original_cm'] == {name: m[name] for name in ('shoulder-breadth', 'chest', 'waist', 'hip')},
                'Original measurement value/precision lost')
        require(image['experimental_label'] == owner['experimental_label'] and image['label_status'] == owner['label_status'], 'Image/subject trial status mismatch')
        require(image['approved_label'] is None and not image['eligible_for_training'], 'Unapproved image used for training')
        require(image['official_view'] == 'unknown' and not image['session_pairs_verified'], 'Unverified view inferred')
        if index % 5000 == 0:
            print(f'New catalog file/hash/join checks: {index}/17956', flush=True)
    checks.extend(['new_PNG_lengths_and_SHA256_match_receipts', 'new_AWS_ETag_MD5_checks_match',
                   'all_image_keys_join_correct_source_subjects', 'all_target_measurement_strings_preserved',
                   'all_source_splits_preserved', 'no_image_labels_approved_or_training_enabled',
                   'no_camera_views_or_session_pairs_invented'])
    for key, row in subjects.items():
        require(row['metadata_original'] == original[key]['metadata_original'] and
                row['measurements_original_cm'] == original[key]['measurements_original_cm'], 'Original 14 measurements or metadata changed')
        require(row['approved_label'] is None and not row['eligible_for_training'], 'Subject auto-approved')
        require(row['source_split'] == original[key]['source_split'], 'Subject split changed')
    checks.append('all_14_measurements_and_metadata_preserved')
    candidates = [r for r in subjects.values() if r['label_review_candidate']]
    grouped = defaultdict(set)
    for r in candidates:
        grouped[r['subject_id']].add(r['source_split'])
    check(all(len(splits) == 1 for splits in grouped.values()), 'no_known_cross_split_subject_ID_in_candidate_pool')
    leaks = read_json(OUTPUT/'identity_review_groups.json')['groups']
    check(all(all(subjects[key]['catalog_partition'] == 'quarantine' for key in group['subject_keys']) for group in leaks),
          'all_cross_subject_exact_content_groups_quarantined')
    check(sum(r['statistical_screen_only'] for r in candidates) == summary['statistical_screened_records_retained_as_review_candidates'] > 0,
          'statistical_flags_do_not_automatically_exclude_subjects')
    trial = read_json(OUTPUT/'rule_trial_40.json')['examples']
    evaluated = [r for r in subjects.values() if r['rule_trial'] is not None]
    check(len(trial) == len(evaluated) == 40 and all(r['source_split'] == 'train' for r in evaluated), 'rules_evaluated_only_40_train_subjects')
    check(all(r['experimental_label'] == 'unknown' and r['label_status'] == 'not_evaluated_not_approved'
              for r in subjects.values() if r['rule_trial'] is None), 'other_2465_subjects_not_bulk_labeled')
    check(all(r['approved_label'] is None and not r['eligible_for_training'] for r in subjects.values()), 'zero_approved_training_subjects')
    spec = read_json(OUTPUT/'rule_hypotheses.json')
    check(not spec['enabled_for_bulk_labeling'] and not spec['scientifically_validated'], 'rules_explicitly_unvalidated_and_bulk_mode_disabled')
    for split in SPLITS:
        split_data = read_json(OUTPUT/'source_splits'/f'{split}.json')
        require(set(split_data['all_original_subject_keys']) == {key for key, r in original.items() if r['source_split'] == split}, 'Split membership changed')
        require(not split_data['training_enabled'] and not split_data['approved_training_subject_keys'], 'Training split enabled without approval')
    checks.append('original_split_membership_and_quarantine_preserved')
    page = Page()
    page.feed((OUTPUT/'index.html').read_text(encoding='utf-8'))
    check(page.articles == 40 and len(page.images) == 80, 'HTML_has_40_examples_and_80_source_PNG_links')
    for link in page.links+page.images:
        if not urllib.parse.urlsplit(link).scheme:
            require((OUTPUT/link).is_file(), f'Broken local review link: {link}')
    checks.append('all_HTML_local_links_resolve')
    node = shutil.which('node')
    js_status = 'not_available'
    if node:
        process = subprocess.run([node, '--check', '-'], input='\n'.join(page.scripts), encoding='utf-8', capture_output=True)
        check(process.returncode == 0, f'HTML_JavaScript_syntax_valid: {process.stderr}')
        js_status = 'passed'
    _, csv_rows = read_csv(OUTPUT/'image_manifest.csv')
    check(len(csv_rows) == 17956 and {r['key'] for r in csv_rows} == set(expected), 'CSV_manifest_key_coverage_matches_JSONL')
    for r in csv_rows:
        image = receipts[r['key']]
        require(r['local_path'] == image['local_path'] and r['sha256'] == image['sha256'], 'CSV link/checksum mismatch')
    snapshot = read_json(OUTPUT/'before_snapshot.json')['files']
    changed = [name for name, sha in snapshot.items() if not (PROJECT/name).is_file() or digest(PROJECT/name) != sha]
    check(not changed, f'all_preexisting_project_files_unchanged: {changed[:5]}')
    result = {'verified_at': datetime.now(timezone.utc).isoformat(), 'passed_checks': checks,
              'passed_check_count': len(checks), 'PNG_files_checked': len(images),
              'preexisting_project_files_checked': len(snapshot), 'changed_preexisting_files': changed,
              'image_modes': dict(Counter(r['mode'] for r in images)),
              'image_dimensions': dict(Counter(f"{r['width']}x{r['height']}" for r in images)),
              'HTML_static_links_checked': True, 'HTML_JS_syntax': js_status, 'browser_render_checked': False,
              'pilot_audit_tests_rerun': False, 'pilot_model_inference_rerun': False,
              'network_calls_in_verification': 0, 'training_performed': False}
    if not (OUTPUT/'validation.json').exists():
        save_json(OUTPUT/'validation.json', result)
        artifacts = [p for p in OUTPUT.rglob('*') if p.is_file() and not p.is_relative_to(OUTPUT/'images')]
        save_json(OUTPUT/'artifact_checksums.json', {p.relative_to(OUTPUT).as_posix(): digest(p) for p in artifacts})
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    verify()
