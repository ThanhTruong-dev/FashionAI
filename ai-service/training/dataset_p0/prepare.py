"""Prepare P0 dataset versions without mutating any original dataset or model.

Run from ai-service: python -B -m training.dataset_p0.prepare --help
Stretched source images are quarantined, never guessed back into body proportions.
"""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import csv
import hashlib
import json
import shutil

import numpy as np
from PIL import Image, ImageOps

AI = Path(__file__).resolve().parents[2]
REPO = AI.parent
CLASSES = ['apple', 'pear', 'hourglass', 'rectangle', 'inverted_triangle']
AUDIT = REPO / 'artifacts/local-test/dataset-audit-20261107'


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def pixel_digest(path):
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image).convert('RGB')
        return hashlib.sha256(str(image.size).encode() + image.tobytes()).hexdigest()


def write_new(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def new_dataset(path):
    path = Path(path).resolve()
    if not path.is_relative_to((AI / 'datasets').resolve()):
        raise ValueError('Dataset output must be a new directory under ai-service/datasets')
    path.mkdir(parents=True, exist_ok=False)
    return path


def ai_relative(path):
    return Path(path).resolve().relative_to(AI).as_posix()


def letterbox_original(source, output, size=224):
    """Preserve aspect ratio. Caller must first verify source-original evidence."""
    source, output = Path(source), Path(output)
    if output.exists():
        raise FileExistsError(output)
    with Image.open(source) as image:
        image = ImageOps.exif_transpose(image).convert('RGB')
        factor = size / max(image.size)
        resized = image.resize(tuple(max(1, round(n * factor)) for n in image.size), Image.Resampling.BILINEAR)
        canvas = Image.new('RGB', (size, size), (124, 116, 104))
        canvas.paste(resized, ((size - resized.width) // 2, (size - resized.height) // 2))
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('xb') as stream:
            canvas.save(stream, format='PNG')
    return {'resize': 'uniform_scale_then_center_padding', 'scale': factor,
            'resized_wh': list(resized.size), 'output_wh': [size, size], 'source_sha256': digest(source)}


class Groups:
    def __init__(self, keys):
        self.parent = {key: key for key in keys}

    def find(self, key):
        if self.parent[key] != key:
            self.parent[key] = self.find(self.parent[key])
        return self.parent[key]

    def join(self, a, b):
        a, b = self.find(a), self.find(b)
        self.parent[max(a, b)] = min(a, b)


def prepare_body(output):
    source = AI / 'datasets/body_shape_classification'
    audit_rows = [json.loads(line) for line in (AUDIT / 'image_inventory.jsonl').read_text(encoding='utf-8').splitlines()]
    raw = [row for row in audit_rows if row['dataset'] == 'body_shape_classification' and row['variant'] == 'raw_roboflow']
    for row in raw:
        if digest(AI / row['path']) != row['sha256']:
            raise ValueError(f"Raw input changed since audit: {row['path']}")
    families = defaultdict(list)
    for row in raw:
        families[row['family']].append(row)
    groups = Groups(families)
    known = read(source / 'cleaned_v1/source_groups.json')
    for component in known['groups']:
        for family in component[1:]:
            groups.join(component[0], family)
    # Exact pixel equality and audited near-duplicate content must stay together.
    pixels = defaultdict(list)
    for row in raw:
        pixels[row['pixel_sha256']].append(row['family'])
    for members in pixels.values():
        for member in members[1:]:
            groups.join(members[0], member)
    relations = read(AUDIT / 'body_shape_relations.json')
    for pair in relations['raw_roboflow']['near_cross_split_candidates']:
        groups.join(Path(pair['a']).name.split('.rf.')[0], Path(pair['b']).name.split('.rf.')[0])
    subject_review = read(AUDIT / 'historical_subject_review_mapping.json')
    for pair in subject_review:
        if pair['historical_human_decision'] == 'confirmed_same_subject':
            groups.join(pair['test_family'], pair['nearest_train_file'].split('.rf.')[0])
    components = defaultdict(list)
    for family in families:
        components[groups.find(family)].append(family)
    group_ids = {family: 'group_' + hashlib.sha256('|'.join(sorted(members)).encode()).hexdigest()[:16]
                 for members in components.values() for family in members}
    # Allocation is a reproducible source-group PLAN, not a fresh independent test.
    assignments = {}
    for group_id in sorted(set(group_ids.values())):
        value = int(hashlib.sha256(('20261107|' + group_id).encode()).hexdigest()[:8], 16) % 100
        assignments[group_id] = 'train' if value < 70 else 'validation' if value < 85 else 'test'
    preferred = {}
    for path in sorted((source / 'enriched_v2/train_original').rglob('*.jpg')):
        preferred[path.name.split('.rf.')[0]] = path.name
    for item in read(source / 'cleaned_v1/manifest.json')['items']:
        if item.get('cleaned_path'):
            preferred.setdefault(item['family'], Path(item['cleaned_path']).name)
    old_review = read(source / 'test40_human_verified_labels.json')['decisions']
    old_records = read(AI / 'models/body_shape_baseline/test40_audit_details.json')['records']
    suggestions = {row['family']: old_review[row['id']] for row in old_records if row['id'] in old_review}
    out = new_dataset(output)
    items = []
    for index, family in enumerate(sorted(families), 1):
        members = families[family]
        selected = next((row for row in members if Path(row['path']).name == preferred.get(family)), sorted(members, key=lambda row: row['path'])[0])
        reference_label = Path(selected['path']).parent.name
        labels = sorted({Path(row['path']).parent.name for member in components[groups.find(family)] for row in families[member]})
        item_id = f'BS3_{index:04d}'
        candidate_split = assignments[group_ids[family]]
        target = out / 'reference_images' / candidate_split / f'{item_id}.jpg'
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(AI / selected['path'], target)
        item = {'id': item_id, 'family': family, 'group_id': group_ids[family], 'candidate_split': candidate_split,
                'active_split': 'quarantine', 'reference_image': target.relative_to(out).as_posix(),
                'source_path': selected['path'], 'source_sha256': selected['sha256'], 'pixel_sha256': selected['pixel_sha256'],
                'reference_label': reference_label, 'historical_review': suggestions.get(family),
                'label': None, 'label_status': 'pending_user_review', 'subject_id': None,
                'group_reference_labels': labels, 'source_variant_count': len(members),
                'geometry_status': 'blocked_source_already_stretched_640x640',
                'source_original_available': False, 'training_eligible': False,
                'blockers': ['original_aspect_ratio_unavailable', 'label_not_approved', 'identity_independence_unverified'],
                'test_status': 'historical_reference_not_independent',
                'review_fields': {'decision': 'pending', 'approved_label': None, 'reviewer': '', 'notes': '',
                                  'original_image_path': '', 'original_sha256': '', 'original_provenance': '',
                                  'source_subject_group': '', 'geometry_verified': False}}
        if len(labels) > 1:
            item['blockers'].append('source_group_has_multiple_reference_labels')
        items.append(item)
    # Explain precisely which 65 files would be removed, without deleting them.
    v2 = sorted([row for row in audit_rows if row['dataset'] == 'body_shape_classification' and row['variant'] == 'enriched_v2' and row.get('split') == 'train'], key=lambda row: (row.get('augmentation', False), row['path']))
    seen, dedupe = {}, []
    for row in v2:
        if digest(AI / row['path']) != row['sha256']:
            raise ValueError('V2 source changed since audit')
        keep = seen.setdefault(row['pixel_sha256'], row['path'])
        dedupe.append({'source_path': row['path'], 'source_sha256': row['sha256'], 'pixel_sha256': row['pixel_sha256'],
                       'decision': 'keep_reference' if keep == row['path'] else 'exclude_duplicate_from_new_version', 'canonical_path': keep})
    write_new(out / 'v2_train_dedupe_map.json', dedupe)
    write_new(out / 'v2_train_deduplicated_index.json', [
        {**row, 'training_eligible': False, 'status': 'quarantine_stretched_reference_only'}
        for row in dedupe if row['decision'] == 'keep_reference'])
    write_new(out / 'known_stretched_pixel_hashes.json', sorted({row['pixel_sha256'] for row in raw}))
    write_new(out / 'manifest.json', {'schema_version': 1, 'dataset_version': out.name, 'kind': 'body_shape_p0_quarantine',
              'classes': CLASSES, 'items': items, 'grouping_evidence': 'known_source_components+pixel+audited_near_duplicates+historical_confirmed_subject_review',
              'subject_independence_proven': False, 'active_split_counts': {'train': 0, 'validation': 0, 'test': 0},
              'candidate_split_counts': dict(Counter(item['candidate_split'] for item in items)),
              'candidate_group_counts': dict(Counter(assignments.values())), 'candidate_test_is_independent': False,
              'ready_for_training': False, 'originals_modified': False,
              'input_hashes': {ai_relative(source / 'cleaned_v1/source_groups.json'): digest(source / 'cleaned_v1/source_groups.json')}})
    write_new(out / 'review_queue.json', {'dataset_version': out.name, 'items': items})
    with (out / 'review_queue.csv').open('x', encoding='utf-8-sig', newline='') as stream:
        fields = ['id', 'family', 'group_id', 'candidate_split', 'reference_label', 'geometry_status', 'blockers', 'reference_image']
        writer = csv.DictWriter(stream, fieldnames=fields); writer.writeheader()
        writer.writerows({key: '|'.join(item[key]) if key == 'blockers' else item[key] for key in fields} for item in items)
    for split in ['train', 'validation', 'test']:
        (out / 'approved_images' / split).mkdir(parents=True)
    write_new(out / 'review_decisions.template.json', {'dataset_version': out.name, 'manifest_sha256': digest(out / 'manifest.json'),
              'warning': 'Pending entries do not authorize training. Do not use stretched references as originals.',
              'decisions': [{'id': item['id'], 'reference_sha256': item['source_sha256'], **item['review_fields']} for item in items]})
    from training.dataset_p0.review import write_review_page
    write_review_page(out)
    write_new(out / 'quality.json', verify_body(out))
    return out


def verify_body(path):
    root = Path(path); manifest = read(root / 'manifest.json'); items = manifest['items']
    checks = {}
    for key in ['family', 'group_id', 'pixel_sha256']:
        split_sets = defaultdict(set)
        for item in items:
            split_sets[item[key]].add(item['candidate_split'])
        checks[key + '_cross_candidate_splits'] = sum(len(value) > 1 for value in split_sets.values())
    checks['reference_hash_mismatches'] = [item['id'] for item in items if digest(root / item['reference_image']) != item['source_sha256']]
    checks['duplicate_reference_pixels'] = len(items) - len({pixel_digest(root / item['reference_image']) for item in items})
    dedupe = read(root / 'v2_train_dedupe_map.json')
    checks.update(reference_images=len(items), groups=len({item['group_id'] for item in items}),
                  old_v2_train_files=len(dedupe), deduplicated_v2_reference_count=sum(row['decision'] == 'keep_reference' for row in dedupe),
                  excluded_v2_pixel_duplicates=sum(row['decision'] != 'keep_reference' for row in dedupe),
                  augmentation_images_in_new_candidates=0, ready_for_training=False, pending_labels=len(items),
                  geometry_blocked=len(items), active_train_validation_test={'train': 0, 'validation': 0, 'test': 0},
                  subject_leakage_status='not_proven; source-group separation only',
                  check_passed=not checks['reference_hash_mismatches'] and not any(checks[key + '_cross_candidate_splits'] for key in ['family', 'group_id', 'pixel_sha256']))
    return checks


def prepare_recommendation(output):
    old = AI / 'datasets/recommendation_body_shape_v1'
    audit = read(AUDIT / 'recommendation_relations.json')
    reviewed_path = AI / audit['source_file']
    if digest(reviewed_path) != audit['sha256']:
        raise ValueError('Reviewed source changed since audit; re-audit before preparing')
    pairs = read(reviewed_path)['pairs']
    valid = [row for row in pairs if row['suitability_label'] is not None]
    by_product = defaultdict(list)
    for row in valid:
        by_product[row['article_id']].append(row)
    pure = sorted(article for article, rows in by_product.items() if len([row for row in rows if row['label_source'] == 'human_verified']) == 5)
    shuffled = list(np.random.RandomState(42).permutation(pure))
    test = sorted(shuffled[:8]); validation_human = sorted(shuffled[8:12]); train_human = sorted(shuffled[12:])
    remaining = sorted(set(by_product) - set(pure))
    roles = {'train': sorted(train_human + remaining[6:]), 'validation': sorted(validation_human + remaining[:6]), 'legacy_test': test, 'final_test': []}
    metadata_path = AI / 'models/recommendation_scorer_v1/metadata.json'
    if roles['legacy_test'] != read(metadata_path)['independent_test_article_ids']:
        raise ValueError('Historical test reconstruction differs from checkpoint metadata')
    catalog = {row['article_id']: row for row in csv.DictReader((AI / 'models/products.csv').open(encoding='utf-8'))}
    image_hash = {path.stem: pixel_digest(path) for path in sorted((old / 'images').glob('*.jpg'))}
    snapshots = {}
    for role, ids in roles.items():
        snapshots[role] = [{**row, 'product_code': catalog[row['article_id']]['product_code'],
                           'image_pixel_sha256': image_hash[row['article_id']], 'split_role': role,
                           'independent_final_test': False} for row in valid if row['article_id'] in ids]
    out = new_dataset(output)
    for role, rows in snapshots.items():
        write_new(out / (role + '.json'), rows)
    write_new(out / 'pending_labels.json', [row for row in pairs if row['suitability_label'] is None])
    for image in sorted((old / 'images').glob('*.jpg')):
        (out / 'images').mkdir(exist_ok=True)
        shutil.copyfile(image, out / 'images' / image.name)
    manifest = {'schema_version': 1, 'dataset_version': out.name, 'kind': 'recommendation_p0_development',
                'source_reviewed_path': ai_relative(reviewed_path), 'source_reviewed_sha256': digest(reviewed_path),
                'source_metadata_sha256': digest(metadata_path), 'catalog_sha256': digest(AI / 'models/products.csv'),
                'label_scale': [0, 1, 2], 'selection_role': 'validation', 'selection_metric': 'macro_f1_fixed_3_classes',
                'test_used_for_selection': False, 'legacy_test_status': 'previously_used_for_model_selection_not_independent',
                'final_test_status': 'blocked_requires_new_unseen_products_and_blinded_labels',
                'previously_exposed_membership': {'article_id': sorted(image_hash),
                    'product_code': sorted({catalog[article]['product_code'] for article in image_hash}),
                    'image_pixel_sha256': sorted(set(image_hash.values()))},
                'roles': {role: {'file': role + '.json', 'sha256': digest(out / (role + '.json')),
                                'products': len(ids), 'pairs': len(snapshots[role]), 'article_ids': ids,
                                'labels': dict(Counter(str(int(row['suitability_label'])) for row in snapshots[role]))}
                          for role, ids in roles.items()},
                'historical_manifest_correction': {'old_declared_pairs': {'train': 425, 'validation': 25, 'test': 50},
                                                   'reconstructed_pairs': {role: len(rows) for role, rows in snapshots.items()}},
                'ready_for_development_training': True, 'ready_for_independent_final_evaluation': False}
    write_new(out / 'splits_manifest.json', manifest)
    write_new(out / 'quality.json', verify_recommendation(out))
    return out


def verify_recommendation(path):
    root = Path(path); manifest = read(root / 'splits_manifest.json'); role_rows = {}
    checked_images = {}
    for role, spec in manifest['roles'].items():
        if digest(root / spec['file']) != spec['sha256']:
            raise ValueError('Snapshot checksum mismatch: ' + role)
        rows = read(root / spec['file'])
        if len(rows) != spec['pairs'] or sorted({row['article_id'] for row in rows}) != spec['article_ids']:
            raise ValueError('Manifest membership/count mismatch: ' + role)
        if len({row['pair_id'] for row in rows}) != len(rows) or len({(row['article_id'], row['body_shape']) for row in rows}) != len(rows):
            raise ValueError('Duplicate pairs in role: ' + role)
        if any(row['suitability_label'] not in [0, 1, 2] or row['body_shape'] not in CLASSES or row['split_role'] != role for row in rows):
            raise ValueError('Invalid label, shape or role')
        for row in rows:
            article = row['article_id']
            if article not in checked_images:
                checked_images[article] = pixel_digest(root / 'images' / (article + '.jpg'))
            if checked_images[article] != row['image_pixel_sha256']:
                raise ValueError('Image differs from frozen product snapshot: ' + article)
        role_rows[role] = rows
    overlaps = {}
    roles = list(role_rows)
    for i, a in enumerate(roles):
        for b in roles[i+1:]:
            for key in ['article_id', 'product_code', 'image_pixel_sha256']:
                shared = {row[key] for row in role_rows[a]} & {row[key] for row in role_rows[b]}
                overlaps[a + '|' + b + '|' + key] = len(shared)
                if shared:
                    raise ValueError(f'Leakage between {a} and {b}: {key}')
    if manifest['selection_role'] != 'validation' or manifest['test_used_for_selection']:
        raise ValueError('Model selection must use validation only')
    return {'check_passed': True, 'overlaps': overlaps, 'role_pairs': {k: len(v) for k,v in role_rows.items()},
            'referenced_product_images_verified': len(checked_images),
            'independent_final_test_pairs': len(role_rows['final_test']),
            'ready_for_independent_final_evaluation': bool(role_rows['final_test']),
            'remaining_blockers': ['new_unseen_final_test_required', 'validation_contains_ai_assisted_labels', 'small_neutral_class_support']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ['body', 'recommendation']:
        commands.add_parser(name).add_argument('--output', required=True)
    for name in ['verify-body', 'verify-recommendation']:
        commands.add_parser(name).add_argument('--dataset', required=True)
    args = parser.parse_args()
    if args.command == 'body':
        print(prepare_body(args.output))
    elif args.command == 'recommendation':
        print(prepare_recommendation(args.output))
    else:
        print(json.dumps((verify_body if args.command == 'verify-body' else verify_recommendation)(args.dataset), ensure_ascii=True, indent=2))


if __name__ == '__main__':
    main()
