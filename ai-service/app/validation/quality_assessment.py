"""Human-reference collection and paired recommendation assessment.

Reuses saved-result validation, image checks, five-class metrics and catalog.
Never infers a true label, runs a model, trains, or changes the source dataset.
"""
from collections import Counter, defaultdict
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from app.validation.body_shape_rgb_evaluation import (
    CLASSES, classification_metrics, saved_result_rows, scoped_path,
)
from app.validation.outline_dataset import image_fingerprint, local_path, parse_timestamp, read_json, sha256, write_json
from app.services.pose_detector import SERVICE_ROOT as ROOT
from experiments.ai_stylist_v1.report import link
from experiments.ai_stylist_v2.diversity import _diagnostics, load_config
from experiments.recommendation_v1.catalog import Catalog, words
from experiments.recommendation_v1.engine import ATTRIBUTES

HERE = ROOT/'validation/quality_assessment_v1'
OUTPUT = ROOT/'uploads/body_shape_rgb_evaluation_v1/quality'
DIMENSIONS = ('preference_fit', 'shape_fit', 'diversity', 'explanation_quality')
TEMPLATE = HERE/'review_form.html'
TASTE_FIELDS = ('preferences', 'filters', 'liked_product_ids', 'exclude_product_ids', 'top_k')


def output_path(path):
    path = scoped_path(path)
    if not any(path.is_relative_to(base) for base in (HERE, OUTPUT)):
        raise ValueError('Use validation/quality_assessment_v1 or uploads/body_shape_rgb_evaluation_v1/quality outputs')
    return path


def save_report(path, data):
    write_json(output_path(path), data)


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _mean(values):
    return sum(values)/len(values) if values else None


def _form(folder, document, source_json):
    """Use the existing report links/style conventions; inputs start empty."""
    payload = deepcopy(document)
    payload['binding_path'] = source_json.relative_to(ROOT).as_posix()
    payload['binding_sha256'] = sha256(source_json)
    for row in payload.get('images', payload.get('cases', [])):
        row['image_url'] = link(local_path(ROOT, row['image_path']), folder)
    encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    html = TEMPLATE.read_text(encoding='utf-8').replace('__ASSESSMENT_DATA__', encoded)
    with (folder/'review.html').open('x', encoding='utf-8') as stream:
        stream.write(html)


def prepare_reference_form(images, folder):
    folder = output_path(folder)
    if folder.exists():
        raise ValueError('Use a new assessment folder; no overwrite')
    rows, seen = [], set()
    for source in images:
        source = scoped_path(source)
        fingerprint = image_fingerprint(source)
        if fingerprint['file_sha256'] in seen:
            raise ValueError('Duplicate reference image; register it only once')
        seen.add(fingerprint['file_sha256'])
        rows.append({'image_path': source.relative_to(ROOT).as_posix(), 'sha256': fingerprint['file_sha256'],
            'pixels_sha256': fingerprint['pixels_sha256'], 'domain': 'unknown', 'subject_id': '',
            'permission_confirmed': False, 'permission_reference': '', 'review_status': 'pending',
            'reviewer': '', 'reviewed_at': '', 'reference_label': None, 'reference_basis': '',
            'independent_of_model': False, 'notes': ''})
    if not rows:
        raise ValueError('Provide at least one image using --image; no images are invented')
    document = {'schema_version': 1, 'purpose': 'human_reference_collection', 'images': rows,
                'labels_prepopulated_from_model': False, 'measurement_verified': False}
    folder.mkdir(parents=True)
    source_json = folder/'reference_inputs.json'
    write_json(source_json, document)
    _form(folder, document, source_json)
    return {'images': len(rows), 'human_labels_entered': 0, 'form': str(folder/'review.html')}


def read_references(path):
    path = scoped_path(path)
    doc = read_json(path)
    if doc.get('schema_version') != 1 or doc.get('purpose') != 'human_reference_collection' or not isinstance(doc.get('images'), list):
        raise ValueError('Expected a human-reference document, not AI predictions')
    if doc.get('binding_path'):
        binding = local_path(ROOT, doc['binding_path'])
        if sha256(binding) != doc.get('binding_sha256'):
            raise ValueError('Reference input binding changed')
        original = read_json(binding)
        expected = {(r['image_path'], r['sha256'], r['pixels_sha256']) for r in original['images']}
        actual = {(r['image_path'], r['sha256'], r['pixels_sha256']) for r in doc['images']}
        if expected != actual or len(actual) != len(doc['images']):
            raise ValueError('Reference image set differs from the original form')
    accepted, excluded, seen, pixel_groups = {}, [], set(), defaultdict(list)
    for row in doc['images']:
        source = local_path(ROOT, row['image_path'])
        info = image_fingerprint(source)
        if info['file_sha256'] != row.get('sha256') or info['pixels_sha256'] != row.get('pixels_sha256'):
            raise ValueError('Reference image/hash mismatch')
        key = row['sha256']
        if key in seen:
            raise ValueError('Repeated reference image')
        seen.add(key)
        label = row.get('reference_label')
        if label not in (None, '', 'unknown', *CLASSES):
            raise ValueError('Invalid human reference label')
        reason = None
        if row.get('review_status') != 'reviewed':
            reason = 'reference_pending'
        elif row.get('domain') != 'real':
            reason = 'not_declared_real_RGB'
        elif row.get('permission_confirmed') is not True or not _text(row.get('permission_reference')):
            reason = 'usage_permission_unconfirmed'
        elif not _text(row.get('subject_id')) or not _text(row.get('reviewer')):
            reason = 'subject_or_reviewer_missing'
        elif row.get('independent_of_model') is not True:
            reason = 'reference_not_independent_of_model'
        elif label not in CLASSES:
            reason = 'no_five_shape_reference_label'
        elif not _text(row.get('reference_basis')) or not _text(row.get('notes')):
            reason = 'reference_basis_or_notes_missing'
        else:
            parse_timestamp(row.get('reviewed_at'))
        if reason:
            excluded.append({'image_sha256': key, 'reason': reason})
        else:
            accepted[key] = row
            pixel_groups[info['pixels_sha256']].append(key)
    conflicted = {k for keys in pixel_groups.values() if len(keys) > 1 for k in keys}
    by_subject = defaultdict(list)
    for key, row in accepted.items():
        by_subject[row['subject_id']].append(key)
    for keys in by_subject.values():
        if len({accepted[k]['reference_label'] for k in keys}) > 1:
            conflicted.update(keys)
    for key in conflicted:
        del accepted[key]
        excluded.append({'image_sha256': key, 'reason': 'duplicate_pixels_or_conflicting_subject_references'})
    return doc, accepted, excluded


def score_human_references(results, references):
    _, _, rows = saved_result_rows(results)
    _, refs, excluded = read_references(references)
    hashes = [row['sha256'] for row in rows]
    if len(set(hashes)) != len(hashes):
        raise ValueError('Repeated test image; choose one frozen result per photo')
    paired = [(refs[r['sha256']]['reference_label'], r['result']['predicted_shape']) for r in rows if r['sha256'] in refs]
    metrics = classification_metrics(paired)
    metrics['status'] = 'human_reference_agreement' if paired else 'no_valid_human_references'
    metrics['reference_agreement'] = metrics.pop('accuracy')
    metrics['accepted_only_agreement'] = metrics.pop('selective_accuracy_accepted_only')
    for i, name in enumerate(CLASSES):
        values = metrics['per_class'][name]
        values['correct'] = metrics['confusion_matrix'][i][i]
        values['unknown'] = values['abstentions']
        values['wrong'] = values['support']-values['correct']-values['unknown']
    return {'purpose': 'agreement_with_human_supplied_unverified_references',
        'results_sha256': sha256(results), 'references_sha256': sha256(references),
        'manual_reference_metrics': metrics, 'trusted_anatomical_accuracy': None,
        'reference_labels_measurement_verified': False,
        'subjects': len({refs[r['sha256']]['subject_id'] for r in rows if r['sha256'] in refs}),
        'excluded_references': excluded,
        'valid_references_not_in_results': sorted(set(refs)-set(hashes)),
        'limitations': ['Human declarations are not automatically verified measurements or scientific ground truth.',
                        'Use the existing registry-based score command for independently verified labels.',
                        'Repeated poses of one person are correlated; no independent-person confidence interval is inferred.']}


def _context(result):
    request = result['recommendations']['request']
    return {key: request.get(key, 10 if key == 'top_k' else {} if key in {'preferences', 'filters'} else []) for key in TASTE_FIELDS}


def _capture_context(result):
    review = result.get('capture_review') or {}
    return {key: review.get(key, 'unknown') for key in ('view', 'clothing', 'occlusion', 'shape_visibility')}


def _validated_products(result, catalog):
    rec = result['recommendations']
    if rec.get('catalog_identity') != catalog.identity:
        raise ValueError('Comparison catalog differs from the locked source catalog')
    seen, families = set(), set()
    for item in rec['items']:
        index = catalog.lookup.get(item['product_id'])
        if index is None or item['product_id'] in seen or item['product_code'] in families:
            raise ValueError('Invalid/duplicate comparison product or family')
        source = catalog.rows[index]
        if (item['name'] != source['prod_name'] or item['product_code'] != source['product_code']
                or item['catalog_row'] != index or item['embedding_row'] != index
                or item['attributes'] != {key: source.get(key) or None for key in ATTRIBUTES}
                or {'price', 'image_url'} & item.keys()):
            raise ValueError('Comparison product does not match the source catalog row')
        seen.add(item['product_id']); families.add(item['product_code'])
    if len(rec['items']) != rec['returned_count']:
        raise ValueError('Comparison returned_count differs from its product list')


def _objective(rec, catalog):
    items = rec['items']
    rows = [catalog.lookup[p['product_id']] for p in items]
    vectors = np.asarray(catalog.embeddings[rows], dtype=float)
    if rows:
        vectors = vectors/np.linalg.norm(vectors, axis=1)[:, None]
        cosine = np.clip(vectors@vectors.T, -1, 1)
    else:
        cosine = np.empty((0, 0))
    diag = _diagnostics(list(range(len(items))), items, [words(p['name']) for p in items], cosine,
                        load_config()['embedding_similarity_floor'])
    maximum = items[0]['score_breakdown']['preference_max_points'] if items else 0
    return {'catalog_products_validated': len(items), 'diversity_proxy': diag,
            'mean_weighted_preference_match': _mean([p['score_breakdown']['preference_points']/maximum for p in items]) if maximum else None,
            'meaning': 'Description/embedding checks only, NOT human preference, shape suitability or recommendation quality.'}


def paired_results(before, after, catalog):
    left_path, _, left_rows = saved_result_rows(before)
    right_path, _, right_rows = saved_result_rows(after)
    left = {r['sha256']: r for r in left_rows}; right = {r['sha256']: r for r in right_rows}
    if len(left) != len(left_rows) or len(right) != len(right_rows):
        raise ValueError('Duplicate image results cannot form an independent comparison')
    if set(left) != set(right):
        raise ValueError('Before/after must contain exactly the same image hashes; no silent intersection')
    pairs = []
    for key in sorted(left):
        a, b = left[key]['result'], right[key]['result']
        if _context(a) != _context(b):
            raise ValueError('Before/after preferences or filters differ for image '+key)
        if _capture_context(a) != _capture_context(b):
            raise ValueError('Before/after capture/review inputs differ; comparison would be confounded')
        _validated_products(a, catalog); _validated_products(b, catalog)
        pairs.append((key, a, b))
    return left_path, right_path, pairs


def prepare_comparison(before, after, folder, references=None, catalog=None):
    folder = output_path(folder)
    if folder.exists():
        raise ValueError('Use a new assessment folder')
    catalog = catalog if catalog is not None else Catalog()
    left_path, right_path, pairs = paired_results(before, after, catalog)
    refs = read_references(references)[1] if references else {}
    cases = []
    for key, a, b in pairs:
        order = ('before', 'after') if int(key[-1], 16) % 2 else ('after', 'before')
        variants = {'before': a['recommendations'], 'after': b['recommendations']}
        source = scoped_path(a['source'])
        cases.append({'case_id': key, 'image_path': source.relative_to(ROOT).as_posix(), 'sha256': key,
            'preferences': _context(a), 'human_reference_shape': refs.get(key, {}).get('reference_label'),
            'human_reference_is_verified': False,
            'variant_origin': dict(zip(('A', 'B'), order)),
            'variants': {label: variants[origin] for label, origin in zip(('A', 'B'), order)},
            'objective_before': _objective(a['recommendations'], catalog),
            'objective_after': _objective(b['recommendations'], catalog)})
    document = {'schema_version': 1, 'purpose': 'paired_recommendation_human_assessment', 'cases': cases,
        'before_results_path': left_path.relative_to(ROOT).as_posix(), 'before_results_sha256': sha256(left_path),
        'after_results_path': right_path.relative_to(ROOT).as_posix(), 'after_results_sha256': sha256(right_path),
        'references_path': scoped_path(references).relative_to(ROOT).as_posix() if references else None,
        'references_sha256': sha256(references) if references else None,
        'ratings_generated': False, 'labels_prepopulated_from_model': False}
    folder.mkdir(parents=True)
    source_json = folder/'comparison.json'
    write_json(source_json, document)
    ratings = {'schema_version': 1, 'purpose': 'human_recommendation_ratings',
        'comparison_path': source_json.relative_to(ROOT).as_posix(), 'comparison_sha256': sha256(source_json),
        'reviewer': '', 'cases': [{'case_id': c['case_id'], 'status': 'pending', 'reviewed_at': '', 'notes': '',
            'scores': {v: {d: None for d in DIMENSIONS} for v in ('A', 'B')}} for c in cases]}
    write_json(folder/'ratings.template.json', ratings)
    _form(folder, document, source_json)
    return {'paired_images': len(cases), 'human_ratings_entered': 0, 'form': str(folder/'review.html')}


def score_recommendations(comparison, ratings_files):
    comparison = scoped_path(comparison)
    doc = read_json(comparison)
    if doc.get('schema_version') != 1 or doc.get('purpose') != 'paired_recommendation_human_assessment':
        raise ValueError('Expected paired recommendation comparison')
    for key in ('before', 'after'):
        if sha256(local_path(ROOT, doc[key+'_results_path'])) != doc[key+'_results_sha256']:
            raise ValueError('Compared results changed since the form was created')
    if doc.get('references_path') and sha256(local_path(ROOT, doc['references_path'])) != doc['references_sha256']:
        raise ValueError('Human references changed since comparison preparation')
    cases = {row['case_id']: row for row in doc['cases']}
    if len(cases) != len(doc['cases']):
        raise ValueError('Duplicate comparison image')
    for row in cases.values():
        if sha256(local_path(ROOT, row['image_path'])) != row['sha256']:
            raise ValueError('Compared image changed')
        if row['case_id'] != row['sha256'] or set(row['variant_origin']) != {'A', 'B'} or set(row['variant_origin'].values()) != {'before', 'after'}:
            raise ValueError('Invalid A/B case assignment')
    observations, seen, pending = [], set(), 0
    for path in ratings_files:
        rating = read_json(scoped_path(path))
        if (rating.get('schema_version') != 1 or rating.get('purpose') != 'human_recommendation_ratings'
                or rating.get('comparison_sha256') != sha256(comparison)):
            raise ValueError('Ratings belong to a different or changed comparison')
        for row in rating['cases']:
            if row['case_id'] not in cases:
                raise ValueError('Rating references an unknown image/list')
            if row.get('status') != 'reviewed':
                pending += 1
                continue
            reviewer = rating.get('reviewer')
            if not _text(reviewer):
                raise ValueError('A named reviewer is required for submitted ratings')
            key = (row['case_id'], reviewer.strip())
            if key in seen:
                raise ValueError('Duplicate reviewer/case; choose one frozen rating version')
            seen.add(key); parse_timestamp(row.get('reviewed_at'))
            case = cases[row['case_id']]
            if set(row.get('scores', {})) != {'A', 'B'}:
                raise ValueError('Both A/B rating groups are required')
            for variant, scores in row['scores'].items():
                if set(scores) != set(DIMENSIONS):
                    raise ValueError('Expected four assessment dimensions')
                for dimension, score in scores.items():
                    if score is not None and (type(score) is not int or not 1 <= score <= 5):
                        raise ValueError('Ratings must be integer 1..5 or null for not assessable')
                    if dimension == 'shape_fit' and score is not None and case['human_reference_shape'] not in CLASSES:
                        raise ValueError('Shape suitability cannot be rated using the AI-predicted label as truth')
                    if dimension == 'preference_fit' and score is not None and not any(case['preferences']['preferences'].values()) and not case['preferences']['liked_product_ids']:
                        raise ValueError('No user preferences exist to rate preference suitability')
            observations.append({'case_id': row['case_id'], 'reviewer': reviewer.strip(),
                'by_origin': {case['variant_origin'][v]: scores for v, scores in row['scores'].items()}})
    dimensions = {}
    for dimension in DIMENSIONS:
        pairs = [(r['by_origin']['before'][dimension], r['by_origin']['after'][dimension]) for r in observations
                 if r['by_origin']['before'][dimension] is not None and r['by_origin']['after'][dimension] is not None]
        dimensions[dimension] = {'rated_pairs': len(pairs), 'mean_before': _mean([x for x, _ in pairs]),
            'mean_after': _mean([y for _, y in pairs]), 'mean_difference_after_minus_before': _mean([y-x for x, y in pairs]),
            'not_assessable_or_unpaired': len(observations)-len(pairs)}
    has_pairs = any(d['rated_pairs'] for d in dimensions.values())
    status = ('human_ratings_available' if has_pairs else
              'not_evaluated_no_paired_scores' if observations else 'not_evaluated_no_human_ratings')
    return {'purpose': 'paired_human_recommendation_ratings_not_automatic_quality_score',
        'compared_images': len(cases), 'rated_image_reviewer_pairs': len(observations),
        'unique_reviewed_images': len({r['case_id'] for r in observations}),
        'reviewers': len({r['reviewer'] for r in observations}), 'pending_entries': pending,
        'dimensions': dimensions, 'status': status,
        'objective_proxy_by_image': [{'case_id': c['case_id'], 'before': c['objective_before'], 'after': c['objective_after']} for c in cases.values()],
        'limitations': ['A/B labels conceal version names in the form, not from someone inspecting source files.',
            'Only matched before/after ratings from the same reviewer/image enter each mean difference.',
            'Shape suitability uses human reference labels when available, never the model prediction.',
            'Embedding similarity/attribute matches are proxies, not human satisfaction or anatomical correctness.',
            'No statistical significance or population-level quality improvement is inferred.']}


def compare_human_references(before, after, references, catalog=None):
    catalog = catalog if catalog is not None else Catalog()
    _, _, pairs = paired_results(before, after, catalog)
    a = score_human_references(before, references)
    b = score_human_references(after, references)
    left = a['manual_reference_metrics']['reference_agreement']
    right = b['manual_reference_metrics']['reference_agreement']
    return {'paired_images': len(pairs), 'before': a, 'after': b,
            'agreement_difference_after_minus_before': right-left if left is not None and right is not None else None,
            'trusted_anatomical_accuracy': None, 'same_images_preferences_and_capture_context': True,
            'warning': 'Human-reference agreement is not verified anatomical Accuracy; no references means no measured change.'}
