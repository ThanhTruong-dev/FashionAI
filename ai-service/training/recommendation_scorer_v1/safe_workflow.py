"""Explicit, validation-only selection. Training/evaluation are separate commands.

No command may overwrite the deployed scorer or reuse the legacy test as a final test.
"""
from pathlib import Path
import argparse
import json
import sys

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, ndcg_score

AI = Path(__file__).resolve().parents[2]
if str(AI) not in sys.path:
    sys.path.insert(0, str(AI))
from training.dataset_p0.prepare import CLASSES, digest, read, verify_recommendation, write_new
from training.recommendation_scorer_v1.feature_pipeline import (
    FashionFeaturePipeline,
    compute_preference_feature_vector,
    normalize_unified_product_record,
)


def compute_row_final_ranking_components(row, p_neutral_1: float, p_flattering_2: float, body_confidence: float | None = None):
    """Compute the exact production Top-3 ranking components for a (query, candidate) row."""
    suitability_01 = float(0.5 * float(p_neutral_1) + 1.0 * float(p_flattering_2))
    body_conf = row.get('body_confidence', body_confidence)
    if body_conf is not None:
        conf = max(0.0, min(1.0, float(body_conf)))
        body_weight = round(min(1.0, max(0.30, conf / 0.75)), 4) if conf < 0.75 else 1.0
    else:
        body_weight = 1.0
    effective_suitability_01 = body_weight * suitability_01 + (1.0 - body_weight) * 0.58

    if 'preference_points' in row and row['preference_points'] is not None:
        pref_points = min(5.0, max(0.0, float(row['preference_points'])))
    elif isinstance(row.get('user_preferences'), dict) and row.get('user_preferences'):
        norm_row = normalize_unified_product_record(row)
        pref_vec = compute_preference_feature_vector(norm_row, row.get('user_preferences'))
        # Maximum 5.0 points aligned with MLRecommendationScorer._preference_alignment
        pref_points = min(
            5.0,
            round(
                1.5 * float(pref_vec[0])
                + 1.0 * float(pref_vec[1])
                + 0.75 * float(pref_vec[2])
                + 1.5 * float(pref_vec[3])
                + 1.5 * float(pref_vec[4])
                + 1.0 * float(pref_vec[5]),
                4,
            ),
        )
    else:
        pref_points = 0.0

    suit_100 = round(effective_suitability_01 * 100.0, 2)
    final_score = round(min(99.0, max(15.0, 0.85 * suit_100 + pref_points)), 4)
    return {
        'suitability_score': round(effective_suitability_01, 4),
        'raw_suitability_score': round(suitability_01, 4),
        'preference_points': round(pref_points, 4),
        'final_score': final_score,
        'p_flattering_2': round(float(p_flattering_2), 6),
        'article_id': str(row.get('article_id', '')),
    }


def compute_top_k_final_ndcg(truth, rows, p_neutral_1=None, p_flattering_2=None, fallback_scores=None, k: int = 3):
    """Compute exact Top-k NDCG according to the final deterministic Top-3 ranking order.

    Formula:
      - Gain: g(rel) = 2^rel - 1 for rel in {0, 1, 2} -> {0, 1, 3}
      - Discount: 1 / log2(rank + 1) for rank = 1..k
      - Ranking order per query: (-final_score, -preference_points, -p_flattering_2, article_id)
    """
    truth_arr = np.asarray(truth, dtype=float)
    n = len(truth_arr)
    if p_flattering_2 is None:
        p2_arr = np.asarray(fallback_scores if fallback_scores is not None else np.zeros(n), dtype=float)
    else:
        p2_arr = np.asarray(p_flattering_2, dtype=float)
    if p_neutral_1 is None:
        p1_arr = np.zeros(n, dtype=float)
    else:
        p1_arr = np.asarray(p_neutral_1, dtype=float)

    components = [
        compute_row_final_ranking_components(rows[i], p1_arr[i], p2_arr[i])
        for i in range(n)
    ]

    ndcg_by_shape = {}
    top_k_mean_rel_by_shape = {}
    top_k_articles_by_shape = {}
    uninformative = []

    for shape in CLASSES:
        indices = [i for i, row in enumerate(rows) if row.get('body_shape') == shape]
        if len(indices) < 2:
            ndcg_by_shape[shape] = None
            uninformative.append(shape)
            continue
        rels = [int(truth_arr[i]) for i in indices]
        if len(set(rels)) < 2 or max(rels) <= 0:
            ndcg_by_shape[shape] = None
            uninformative.append(shape)
            continue

        ranked_indices = sorted(
            indices,
            key=lambda idx: (
                -components[idx]['final_score'],
                -components[idx]['preference_points'],
                -components[idx]['p_flattering_2'],
                components[idx]['article_id'],
            ),
        )
        top_ranked = ranked_indices[:k]
        dcg = sum(
            ((2.0 ** float(truth_arr[idx])) - 1.0) / np.log2(rank_pos + 2.0)
            for rank_pos, idx in enumerate(top_ranked)
        )
        ideal_rels = sorted(rels, reverse=True)[:k]
        idcg = sum(
            ((2.0 ** float(rel)) - 1.0) / np.log2(rank_pos + 2.0)
            for rank_pos, rel in enumerate(ideal_rels)
        )
        ndcg_by_shape[shape] = float(dcg / idcg) if idcg > 0 else None
        top_k_mean_rel_by_shape[shape] = float(np.mean([truth_arr[idx] for idx in top_ranked]))
        top_k_articles_by_shape[shape] = [components[idx]['article_id'] for idx in top_ranked]

    measured = [val for val in ndcg_by_shape.values() if val is not None]
    mean_rels = [val for val in top_k_mean_rel_by_shape.values() if val is not None]
    return {
        f'ndcg_at_{k}': float(np.mean(measured)) if measured else None,
        f'ndcg_at_{k}_by_shape': ndcg_by_shape,
        f'top{k}_mean_relevance': float(np.mean(mean_rels)) if mean_rels else None,
        f'top{k}_mean_relevance_by_shape': top_k_mean_rel_by_shape,
        f'top{k}_articles_by_shape': top_k_articles_by_shape,
        'ranking_queries_not_evaluated': uninformative,
    }


def classification_metrics(truth, predictions, scores=None, rows=None, p_neutral_1=None, p_flattering_2=None):
    result = {'samples': len(truth), 'accuracy': float(accuracy_score(truth, predictions)),
              'macro_f1': float(f1_score(truth, predictions, labels=[0, 1, 2], average='macro', zero_division=0)),
              'per_class_f1': f1_score(truth, predictions, labels=[0, 1, 2], average=None, zero_division=0).tolist(),
              'confusion_matrix': confusion_matrix(truth, predictions, labels=[0, 1, 2]).tolist()}
    if rows is not None:
        result['products'] = len({row['article_id'] for row in rows})
        result['product_families'] = len({row['product_code'] for row in rows})
        result['effective_sampling_unit'] = 'product_family_not_product_shape_pair'
    if (scores is not None or p_flattering_2 is not None) and rows is not None:
        top3_info = compute_top_k_final_ndcg(
            truth=truth,
            rows=rows,
            p_neutral_1=p_neutral_1,
            p_flattering_2=p_flattering_2,
            fallback_scores=scores,
            k=3,
        )
        top5_info = compute_top_k_final_ndcg(
            truth=truth,
            rows=rows,
            p_neutral_1=p_neutral_1,
            p_flattering_2=p_flattering_2,
            fallback_scores=scores,
            k=5,
        )
        result.update(
            ndcg_at_3=top3_info['ndcg_at_3'],
            ndcg_at_3_by_shape=top3_info['ndcg_at_3_by_shape'],
            top3_mean_relevance=top3_info['top3_mean_relevance'],
            top3_mean_relevance_by_shape=top3_info['top3_mean_relevance_by_shape'],
            top3_articles_by_shape=top3_info['top3_articles_by_shape'],
            ndcg_at_5=top5_info['ndcg_at_5'],
            ndcg_by_shape=top3_info['ndcg_at_3_by_shape'],
            ranking_queries_not_evaluated=top3_info['ranking_queries_not_evaluated'],
        )
    return result


def predict_metrics(model, features, rows):
    truth = [int(row['suitability_label']) for row in rows]
    predictions = model.predict(features)
    probabilities = model.predict_proba(features)
    classes = list(model.classes_)
    p_neutral_1 = probabilities[:, classes.index(1)] if 1 in classes else np.zeros(len(rows))
    p_flattering_2 = probabilities[:, classes.index(2)] if 2 in classes else np.zeros(len(rows))
    scores = 0.5 * p_neutral_1 + 1.0 * p_flattering_2
    return classification_metrics(
        truth,
        predictions,
        scores=scores,
        rows=rows,
        p_neutral_1=p_neutral_1,
        p_flattering_2=p_flattering_2,
    )


def select_on_validation(train_rows, validation_rows, pipeline, candidates):
    """Only two roles accepted. No final/legacy test is accepted or opened here."""
    if not train_rows or not validation_rows:
        raise ValueError('Nonempty train and validation required')
    if any(row['split_role'] != 'train' for row in train_rows) or any(row['split_role'] != 'validation' for row in validation_rows):
        raise ValueError('Selection accepts train and validation roles only')
    for key in ['article_id', 'product_code', 'image_pixel_sha256']:
        if {row[key] for row in train_rows} & {row[key] for row in validation_rows}:
            raise ValueError('Train/validation leakage: ' + key)
    pipeline.fit(train_rows)
    features = pipeline.transform(train_rows)
    validation_features = pipeline.transform(validation_rows)
    truth = np.asarray([int(row['suitability_label']) for row in train_rows])
    if set(truth) != {0, 1, 2}:
        raise ValueError('Training needs all three suitability classes')
    selected, best, comparisons = None, -1.0, {}
    for name, model in candidates.items():
        model.fit(features, truth)
        measured = predict_metrics(model, validation_features, validation_rows)
        comparisons[name] = measured
        if measured['macro_f1'] > best:
            selected, best = name, measured['macro_f1']
    if selected is None:
        raise ValueError('No candidate models')
    return selected, candidates[selected], comparisons


def run_directory(path):
    output = Path(path).resolve()
    if not output.is_relative_to((AI / 'models/recommendation_scorer_runs').resolve()):
        raise ValueError('Use a NEW directory under ai-service/models/recommendation_scorer_runs')
    if output.exists():
        raise FileExistsError('Refusing to overwrite a run/checkpoint')
    return output


def preflight(dataset):
    root = Path(dataset).resolve()
    result = verify_recommendation(root)
    manifest = read(root / 'splits_manifest.json')
    result.update(selection_role=manifest['selection_role'], training_executed=False,
                  train_ready=bool(manifest['roles']['train']['pairs'] and manifest['roles']['validation']['pairs']),
                  old_test_can_be_used_for_selection=False)
    return result


def train(dataset, output, authorized=False):
    if not authorized:
        raise PermissionError('Training requires explicit --authorize-training; preflight never trains')
    root = Path(dataset).resolve(); preflight(root)
    out = run_directory(output)
    # Snapshot train/validation only; do NOT transform or evaluate any test role.
    train_rows = read(root / 'train.json'); validation_rows = read(root / 'validation.json')
    manifest = read(root / 'splits_manifest.json')
    from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    candidates = {
        'LogisticRegression': LogisticRegression(C=.8, max_iter=1000, class_weight='balanced', random_state=42),
        'RandomForest': RandomForestClassifier(n_estimators=120, max_depth=5, min_samples_split=4,
                                               min_samples_leaf=2, class_weight='balanced', random_state=42),
        'GradientBoosting': GradientBoostingClassifier(n_estimators=80, learning_rate=.06, max_depth=3,
                                                       subsample=.85, random_state=42),
    }
    pipeline = FashionFeaturePipeline(tfidf_max_features=60)
    selected, model, comparison = select_on_validation(train_rows, validation_rows, pipeline, candidates)
    # Exclusive directory reservation prevents stale or deployed artifacts being replaced.
    out.mkdir(parents=True, exist_ok=False)
    joblib.dump(model, out / 'model.joblib'); joblib.dump(pipeline, out / 'preprocessor.joblib')
    seal = {'selection_role': 'validation', 'selection_metric': 'macro_f1_fixed_3_classes', 'selected_model': selected,
            'validation_comparison': comparison, 'test_metrics': None, 'final_test_evaluated': False,
            'train_manifest_sha256': digest(root / 'splits_manifest.json'),
            'train_snapshot_sha256': digest(root / 'train.json'), 'validation_snapshot_sha256': digest(root / 'validation.json'),
            'model_sha256': digest(out / 'model.joblib'), 'preprocessor_sha256': digest(out / 'preprocessor.joblib'),
            'feature_names': pipeline.feature_names,
            'development_membership': {key: sorted({row[key] for row in train_rows + validation_rows})
                                       for key in ['article_id', 'product_code', 'image_pixel_sha256']},
            'previously_exposed_membership': manifest['previously_exposed_membership'],
            'final_evaluation_status': 'blocked_until_new_blind_final_test_is_frozen'}
    write_new(out / 'selection_seal.json', seal)
    return seal


def validate_final_test(rows, seal):
    if not rows:
        raise ValueError('Independent final test is empty; legacy test cannot replace it')
    for row in rows:
        if (row.get('split_role') != 'final_test' or row.get('independent_final_test') is not True or
                row.get('label_source') != 'human_verified' or row.get('review_status') != 'reviewed' or
                row.get('review_blinded_to_model') is not True or row.get('previously_used_for_training_or_tuning') is not False or
                not row.get('source_provenance') or not row.get('reviewer') or
                row.get('suitability_label') not in [0, 1, 2]):
            raise ValueError('Final test requires blinded human labels and unseen provenance')
    if {row['body_shape'] for row in rows} != set(CLASSES) or {row['suitability_label'] for row in rows} != {0, 1, 2}:
        raise ValueError('Final test must cover all five shape queries and all suitability classes')
    if len({(row['article_id'], row['body_shape']) for row in rows}) != len(rows):
        raise ValueError('Duplicate final-test product/shape pairs')
    for key, previous in seal['development_membership'].items():
        if {row[key] for row in rows} & set(previous):
            raise ValueError('Final test overlaps development membership: ' + key)
    for key, previous in seal.get('previously_exposed_membership', {}).items():
        if {row[key] for row in rows} & set(previous):
            raise ValueError('Final test reuses previously exposed data: ' + key)


def evaluate_final(dataset, run, authorized=False):
    if not authorized:
        raise PermissionError('Final evaluation requires --authorize-final-evaluation')
    root, run = Path(dataset).resolve(), Path(run).resolve()
    verify_recommendation(root)
    seal = read(run / 'selection_seal.json')
    if digest(run / 'model.joblib') != seal['model_sha256'] or digest(run / 'preprocessor.joblib') != seal['preprocessor_sha256']:
        raise ValueError('Frozen model or preprocessing changed')
    rows = read(root / 'final_test.json')
    validate_final_test(rows, seal)
    # Reserve before evaluation: no silent retries after inspecting the heldout.
    write_new(run / 'final_evaluation_started.json', {'dataset_manifest_sha256': digest(root / 'splits_manifest.json'),
                                                     'final_snapshot_sha256': digest(root / 'final_test.json')})
    model = joblib.load(run / 'model.joblib'); pipeline = joblib.load(run / 'preprocessor.joblib')
    result = predict_metrics(model, pipeline.transform(rows), rows)
    result['scope'] = 'frozen_model_once_on_prospective_blinded_final_test'
    write_new(run / 'final_metrics.json', result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    check = commands.add_parser('preflight'); check.add_argument('--dataset', required=True)
    training = commands.add_parser('train'); training.add_argument('--dataset', required=True)
    training.add_argument('--output', required=True); training.add_argument('--authorize-training', action='store_true')
    evaluation = commands.add_parser('evaluate-final'); evaluation.add_argument('--dataset', required=True)
    evaluation.add_argument('--run', required=True); evaluation.add_argument('--authorize-final-evaluation', action='store_true')
    args = parser.parse_args(argv)
    if args.command == 'preflight': result = preflight(args.dataset)
    elif args.command == 'train': result = train(args.dataset, args.output, args.authorize_training)
    else: result = evaluate_final(args.dataset, args.run, args.authorize_final_evaluation)
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == '__main__':
    main()
