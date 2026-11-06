"""Evaluate saved RGB results only against the existing evidence-based registry.

No model execution, inferred truth labels, image collection or relabeling. Uses
the existing dataset validators; capture review is a sidecar, not a label schema.
"""
from collections import Counter, defaultdict
import math
import os
from pathlib import Path
import re

from app.data_prep.body_shape_dataset import (
    DEFAULT_DATASET, audit_splits, check_dataset, public_inventory,
)
from app.services.pose_detector import SERVICE_ROOT
from app.validation.outline_dataset import (
    local_path, parse_timestamp, read_json, sha256, utc_now, write_json,
)
from experiments.rgb_bodym_v1.batch import capture_metadata
from experiments.ai_stylist_v2.capture_review import validate_capture_review
from training.body_shape_baseline.review import RUN, read_predictions

HERE = SERVICE_ROOT/'validation/body_shape_rgb_evaluation_v1'
OUTPUT = SERVICE_ROOT/'uploads/body_shape_rgb_evaluation_v1'
CLASSES = ('apple', 'pear', 'hourglass', 'rectangle', 'inverted_triangle')
PREDICTIONS = (*CLASSES, 'unknown')


def scoped_path(path):
    path = Path(path).expanduser().resolve()
    if not path.is_relative_to(SERVICE_ROOT):
        raise ValueError('Files must stay inside ai-service')
    return path


def write_report(path, value):
    path = scoped_path(path)
    if not any(path.is_relative_to(base) for base in (HERE, OUTPUT)):
        raise ValueError('Use validation/body_shape_rgb_evaluation_v1 or uploads/body_shape_rgb_evaluation_v1 outputs')
    write_json(path, value)
    return path


def historical_reference_audit(baseline=RUN):
    """Validate saved old test arithmetic; do not run the test set again."""
    baseline = scoped_path(baseline)
    metrics_path, predictions_path = baseline/'test_metrics.json', baseline/'test_predictions.json'
    if not metrics_path.is_file() or not predictions_path.is_file():
        return {'status': 'unavailable', 'reason': 'saved_baseline_results_missing', 'new_model_inferences': 0}
    saved = read_json(metrics_path)
    if saved.get('class_order') != list(CLASSES):
        raise ValueError('Historical baseline label mapping differs from sealed five-class order')
    rows = read_predictions(read_json(predictions_path), saved, list(CLASSES))
    return {'status': 'historical_reference_labels_only',
            **{k: saved[k] for k in ('samples', 'accuracy', 'macro_f1', 'per_class', 'confusion_matrix', 'class_order')},
            'label_meaning': saved.get('label_meaning'), 'measurement_verified': saved.get('measurement_verified'),
            'high_softmax_mismatches': sum(r['high_confidence_mismatch'] for r in rows),
            'existing_test_evaluation_count': saved.get('evaluation_count'), 'new_model_inferences': 0,
            'source_sha256': {str(p.relative_to(SERVICE_ROOT)): sha256(p) for p in (metrics_path, predictions_path)},
            'warning': 'These are historical unverified reference-label results, NOT trusted anatomical RGB accuracy.'}


def audit_registry(dataset=DEFAULT_DATASET, baseline=RUN):
    inventory = check_dataset(scoped_path(dataset))
    trusted = [r for r in inventory['records'] if verified_real_record(r)] if not inventory['errors'] else []
    counts = Counter(r['item']['label']['value'] for r in trusted)
    missing = [name for name in CLASSES if not counts[name]]
    return {
        'purpose': 'independent_rgb_evaluation_preparation_not_training', 'created_at': utc_now(),
        'registry': public_inventory(inventory), 'trusted_real_label_counts': {c: counts[c] for c in CLASSES},
        'trusted_real_registered_images': len(trusted), 'missing_trusted_classes': missing,
        'trusted_accuracy': None, 'new_model_inferences': 0, 'training_performed': False,
        'historical_reference_results': historical_reference_audit(baseline),
        'existing_wrong_image_review': str(SERVICE_ROOT/'models/body_shape_baseline/review_v1/index.html'),
        'missing_prerequisites': ([
            'Register permitted real RGB images, pseudonymous subject and leakage group IDs.',
            'Approve an independently validated five-shape protocol; attach subject-bound measurements and two reviewer decisions.',
            'Review pose, image suitability and visible regions independently of model predictions.',
            'Confirm heldout subject/source independence; never optimize on the old test set.',
        ] if not trusted else []),
        'warning': 'A validator checks declared evidence completeness/integrity, not scientific truth or reviewer identity.'}


def verified_real_record(record):
    # check_dataset() already enforces rights, image/evidence hashes, the approved
    # protocol, measurement linkage and two independent agreeing reviewers.
    item = record['item']
    return (item['domain'] == 'real' and item['label']['status'] == 'verified'
            and item['label']['value'] in CLASSES
            and item['visual_review']['status'] == 'reviewed')


def saved_result_rows(path):
    path = scoped_path(path)
    document = read_json(path)
    if not isinstance(document, dict) or not isinstance(document.get('cases'), list):
        raise ValueError('Expected existing v2 results.json with cases list')
    rows = []
    for index, case in enumerate(document['cases']):
        result = case.get('result', {})
        if result.get('experiment') != 'ai_stylist_v2' or result.get('predicted_shape') not in PREDICTIONS:
            raise ValueError('Expected ai_stylist_v2 predictions; no remapping of unknown or debug labels')
        source = scoped_path(result['source'])
        digest = result.get('source_sha256', '')
        if not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest) or not source.is_file() or sha256(source) != digest:
            raise ValueError('Saved result/source image hash mismatch or missing source image')
        confidence = result.get('confidence')
        if confidence is not None and (type(confidence) not in (int, float) or not math.isfinite(confidence) or not 0 <= confidence <= 1):
            raise ValueError('Invalid saved RGB confidence')
        rows.append({'index': index, 'result': result, 'source': source, 'sha256': digest})
    return path, document, rows


def prepare_review(results, output):
    path, _, rows = saved_result_rows(results)
    output = scoped_path(output)
    unique = {r['source']: r for r in rows}
    document = {'schema_version': 1, 'purpose': 'rgb_capture_review_not_shape_labels',
                'source_results_path': os.path.relpath(path, output.parent).replace('\\', '/'),
                'source_results_sha256': sha256(path), 'created_at': utc_now(), 'images': []}
    for source, row in sorted(unique.items(), key=lambda pair: str(pair[0])):
        document['images'].append({
            'image_path': os.path.relpath(source, output.parent).replace('\\', '/'),
            'sha256': row['sha256'], 'review_status': 'pending', 'reviewer': '', 'reviewed_at': '',
            'view': 'unknown', 'clothing': 'unknown', 'occlusion': 'unknown',
            'shape_visibility': 'unknown', 'pose_detail': 'unknown', 'notes': '',
            'registry_image_id': '', 'subject_id': '', 'independence_review_status': 'pending',
        })
    write_report(output, document)
    return document


def classification_metrics(pairs):
    """5 real truth rows x 6 predicted columns; abstention is never dropped."""
    matrix = [[0]*len(PREDICTIONS) for _ in CLASSES]
    for truth, predicted in pairs:
        if truth not in CLASSES or predicted not in PREDICTIONS:
            raise ValueError('Invalid truth/prediction label')
        matrix[CLASSES.index(truth)][PREDICTIONS.index(predicted)] += 1
    total = len(pairs)
    abstentions = sum(r[-1] for r in matrix)
    correct = sum(matrix[i][i] for i in range(len(CLASSES)))
    per_class = {}
    for i, label in enumerate(CLASSES):
        support, predicted, tp = sum(matrix[i]), sum(r[i] for r in matrix), matrix[i][i]
        per_class[label] = {'support': support, 'abstentions': matrix[i][-1],
            'status': 'evaluated' if support else 'not_evaluated',
            'precision': tp/predicted if support and predicted else (0. if support else None),
            'recall': tp/support if support else None,
            'f1': 2*tp/(support+predicted) if support else None}
    present = [v['f1'] for v in per_class.values() if v['support']]
    return {'status': 'evaluated_trusted_real_labels' if total else 'insufficient_trusted_data',
            'samples': total, 'accuracy': correct/total if total else None,
            'coverage': (total-abstentions)/total if total else None, 'abstentions': abstentions,
            'selective_accuracy_accepted_only': correct/(total-abstentions) if total > abstentions else None,
            'macro_f1_all_five_classes': sum(present)/len(CLASSES) if len(present) == len(CLASSES) else None,
            'macro_f1_evaluated_classes_only': sum(present)/len(present) if present else None,
            'missing_classes': [c for c in CLASSES if not per_class[c]['support']],
            'per_class': per_class, 'confusion_matrix': matrix,
            'truth_order': list(CLASSES), 'prediction_order': list(PREDICTIONS)}


def score_saved_results(results, review, dataset=DEFAULT_DATASET, splits=None):
    results_path, _, rows = saved_result_rows(results)
    review_path = scoped_path(review)
    reviewed_doc = read_json(review_path)
    if reviewed_doc.get('source_results_sha256') != sha256(results_path):
        raise ValueError('Review belongs to a different or changed results file')
    captures = capture_metadata(review_path, [r['source'] for r in rows])
    inventory = check_dataset(scoped_path(dataset))
    if splits is not None:
        split_result = audit_splits(scoped_path(dataset), read_json(scoped_path(splits)), inventory=inventory)
        if split_result['errors']:
            raise ValueError('Registry subject split audit failed: '+'; '.join(split_result['errors']))
        assignments = read_json(scoped_path(splits))['assignments']
    else:
        assignments = None
    records = {r['item']['image_id']: r for r in inventory['records']}
    duplicate_hashes = {h for h, n in Counter(r['sha256'] for r in rows).items() if n > 1}
    pairs, accepted, excluded, expected_abstentions = [], [], [], []
    for row in rows:
        r = row['result']
        capture = captures.get(row['source'], {})
        reason = None
        registry_record = records.get(capture.get('registry_image_id'))
        reviewed = capture.get('review_status') == 'reviewed' and bool(capture.get('reviewer', '').strip())
        visibility = 'unknown'
        if reviewed and row['sha256'] not in duplicate_hashes:
            # Quality-review agreement is independent of anatomical truth. It
            # still needs an image-bound, named, dated observation with notes.
            capture = validate_capture_review(row['source'], capture)
            parse_timestamp(capture.get('reviewed_at'))
            visibility = capture['shape_visibility']
        if row['sha256'] in duplicate_hashes:
            reason = 'duplicate_evaluation_image_select_one_frozen_result'
        elif not reviewed:
            reason = 'capture_review_pending'
        elif visibility == 'insufficient':
            # No body-shape label is necessary to check whether an image that
            # a reviewer judged uninformative received an unknown decision.
            # This NEVER contributes to trusted anatomical Accuracy/F1.
            expected_abstentions.append({'index': row['index'], 'abstained': r['predicted_shape'] == 'unknown'})
            reason = 'reviewed_insufficient_shape_information_separate_abstention_task'
        elif inventory['errors']:
            reason = 'registry_validation_errors'
        elif registry_record is None or not verified_real_record(registry_record):
            reason = 'no_verified_real_registry_label'
        elif capture.get('subject_id') != registry_record['item']['subject_id'] or row['sha256'] != registry_record['fingerprint']['file_sha256']:
            reason = 'registry_subject_or_image_hash_mismatch'
        elif capture.get('independence_review_status') != 'confirmed':
            reason = 'subject_source_holdout_independence_not_confirmed'
        elif assignments is not None and assignments.get(registry_record['item']['image_id']) != 'test':
            reason = 'not_in_frozen_registry_test_split'
        else:
            if registry_record['item']['visual_review']['observability'] == 'unusable':
                expected_abstentions.append({'index': row['index'], 'abstained': r['predicted_shape'] == 'unknown'})
                reason = 'reviewed_insufficient_shape_information_separate_abstention_task'
            elif visibility == 'unknown':
                reason = 'shape_visibility_not_reviewed'
        if reason:
            excluded.append({'index': row['index'], 'reason': reason})
            continue
        item = registry_record['item']
        pairs.append((item['label']['value'], r['predicted_shape']))
        accepted.append({'index': row['index'], 'image_id': item['image_id'], 'subject_id': item['subject_id'],
            'truth': item['label']['value'], 'predicted': r['predicted_shape'],
            'pose_detail': capture.get('pose_detail', 'unknown'), 'clothing': capture.get('clothing', 'unknown'),
            'occlusion': capture.get('occlusion', 'unknown')})
    strata = {}
    for field in ('pose_detail', 'clothing', 'occlusion'):
        groups = defaultdict(list)
        for row in accepted:
            groups[row[field]].append((row['truth'], row['predicted']))
        strata[field] = {key: classification_metrics(group) for key, group in groups.items()}
    return {'purpose': 'saved_RGB_evaluation_no_new_inference',
            'results_sha256': sha256(results_path), 'review_sha256': sha256(review_path),
            'registry_manifest_sha256': inventory['manifest_sha256'], 'registry_errors': inventory['errors'],
            'functional_counts_not_accuracy': {'runs': len(rows),
                'reference_predictions': sum(r['result']['predicted_shape'] != 'unknown' for r in rows),
                'unknown': sum(r['result']['predicted_shape'] == 'unknown' for r in rows)},
            'trusted_real_metrics': classification_metrics(pairs),
            'trusted_subjects': len({r['subject_id'] for r in accepted}), 'scored_records': accepted,
            'excluded_records': excluded, 'exclusion_counts': dict(Counter(r['reason'] for r in excluded)),
            'reviewed_metadata_strata': strata, 'expected_abstention_cases': expected_abstentions,
            'reviewed_insufficient_information_check': {
                'cases': len(expected_abstentions),
                'unknown_returned': sum(r['abstained'] for r in expected_abstentions),
                'abstention_fraction': (sum(r['abstained'] for r in expected_abstentions)/len(expected_abstentions)
                                        if expected_abstentions else None),
                'meaning': 'Agreement with image-information review, NOT anatomical shape Accuracy/F1. No trusted body label is needed for this separate task.',
            },
            'new_model_inferences': 0, 'training_performed': False,
            'limitations': [
                'Truth labels only come from the existing validated registry, never image names/model/YOLO.',
                'Registry validation checks declared evidence, not scientific validity or actual reviewer independence.',
                'Independent holdout identity review is a human declaration; file hashes cannot prove people differ.',
                'Repeated photos of one subject are correlated; image-level metrics are not independent-person confidence intervals.',
                'Use the old review HTML for historical errors; do not optimize on its already-seen test examples.',
            ]}
