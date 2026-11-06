"""Human-judged pairwise linear ranking; no heuristic-generated labels.

CLI: python -m training.recommendation_v1.pipeline preflight|train|evaluate ...
No downloads, SQL access, automatic negatives or automatic deployment.
"""
from datetime import datetime, timezone
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from app.schemas.recommendation import RecommendationRequest
from app.services.unified_recommendation import WEIGHTS, FIELDS, contains, normalized
from experiments.recommendation_v1.product_sources import UnifiedProduct

ROOT = Path(__file__).resolve().parents[2]
FEATURES = tuple(WEIGHTS)
VERSION = 'human_pairwise_linear_v1'


def scoped(path):
    path = Path(path).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError('Files must remain inside ai-service')
    return path


def digest(path):
    return hashlib.sha256(scoped(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(scoped(path).read_text(encoding='utf-8'))


def write_new(path, data):
    path = scoped(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError('Timestamp must be an ISO-8601 string')
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if parsed.tzinfo is None:
        raise ValueError('Timestamp needs a timezone')
    return parsed


def evidence(base, entry):
    if not isinstance(entry.get('evidence_path'), str) or not entry['evidence_path'].strip():
        raise ValueError('Nonblank evidence path required')
    path = scoped(base / entry['evidence_path'])
    if not path.is_relative_to(base) or not path.is_file() or path.stat().st_size == 0 or digest(path) != entry['evidence_sha256']:
        raise ValueError('Missing or changed evidence within dataset directory')


def product_key(product):
    return UnifiedProduct(**product.model_dump(mode='json')).namespaced_id


def features(product, preferences):
    """Same six preference-match signals as deployed 3.5, no source/ID feature."""
    attrs = product.attributes.model_dump()
    result = []
    for dimension in FEATURES:
        desired = getattr(preferences, dimension)
        actual = attrs.get(FIELDS.get(dimension, 'detail_desc'))
        if dimension == 'keywords':
            hit = any(contains(actual, x) for x in desired)
        else:
            values = actual if isinstance(actual, list) else [actual]
            hit = bool({normalized(v) for v in desired} & {normalized(v) for v in values if v})
        result.append(float(hit))
    return np.asarray(result, dtype=np.float64)


def metrics(grades, order, k=10):
    grades = np.asarray(grades)
    if len(order) != len(grades) or sorted(order) != list(range(len(grades))):
        raise ValueError('Ranking must be a permutation of judged candidates')
    def dcg(indices):
        return sum((2.**int(grades[i])-1)/math.log2(rank+2) for rank, i in enumerate(indices[:k]))
    ideal = dcg(sorted(range(len(grades)), key=lambda i: -grades[i]))
    positive = int((grades > 0).sum())
    return {'ndcg_at_10': dcg(order)/ideal if ideal else 0.,
            'recall_at_10': sum(grades[i] > 0 for i in order[:k])/positive if positive else 0.,
            'mrr_at_10': next((1/(rank+1) for rank, i in enumerate(order[:k]) if grades[i] > 0), 0.)}


def preflight(manifest):
    manifest = scoped(manifest)
    data, base = read(manifest), manifest.parent
    errors = []
    queries, snapshots, labels = {}, {}, {}
    if data.get('schema_version') != 1:
        errors.append('unsupported_schema')
    if data.get('software_test_fixture') or data.get('purpose') != 'human_recommendation_supervision':
        errors.append('not_a_real_supervision_dataset')
    protocol = data.get('protocol', {})
    try:
        if protocol.get('status') != 'approved' or not protocol.get('approved_by') or not protocol.get('rubric'):
            raise ValueError('Protocol needs independent approval and a relevance rubric')
        timestamp(protocol['approved_at'])
        evidence(base, protocol)
    except (ValueError, KeyError, TypeError) as exc:
        errors.append('protocol_not_approved: '+str(exc))
    for snapshot in data.get('product_snapshots', []):
        try:
            sid = snapshot['snapshot_id']
            if not isinstance(sid, str) or not sid or sid in snapshots:
                raise ValueError('Snapshot IDs must be unique strings')
            captured = timestamp(snapshot['captured_at'])
            if snapshot.get('rights_confirmed') is not True:
                raise ValueError('Confirm product snapshot usage rights')
            evidence(base, snapshot)
            products = RecommendationRequest.model_validate({'products': snapshot['products']}).products
            by_key = {product_key(p): p for p in products}
            if len(by_key) != len(products):
                raise ValueError('Duplicate snapshot product keys')
            snapshots[sid] = (captured, by_key)
        except (ValueError, KeyError, TypeError) as exc:
            errors.append('invalid_snapshot: '+str(exc))
    for query in data.get('queries', []):
        try:
            qid = query['query_id']
            if not isinstance(qid, str) or not qid or qid in queries:
                raise ValueError('Query IDs must be unique strings')
            if not isinstance(query.get('user_id'), str) or not query['user_id'].strip():
                raise ValueError('Missing pseudonymous user_id')
            if query.get('consent_confirmed') is not True:
                raise ValueError('Missing user data consent evidence')
            evidence(base, query)
            when = timestamp(query['occurred_at'])
            captured, snapshot = snapshots[query['snapshot_id']]
            if captured > when:
                raise ValueError('Snapshot must not come from the query future')
            keys = query['candidate_keys']
            if not isinstance(keys, list) or len(keys) < 2 or len(set(keys)) != len(keys):
                raise ValueError('Need at least two distinct exposed candidate keys')
            products = [snapshot[key] for key in keys]
            if any(p.availability != 'available' for p in products):
                raise ValueError('Only actually available exposed candidates are eligible')
            request = RecommendationRequest.model_validate({'products': [p.model_dump(mode='json') for p in products],
                                                            'preferences': query['preferences']})
            queries[qid] = dict(query, when=when, keys=keys, products=products, preferences_model=request.preferences)
        except (ValueError, KeyError, TypeError) as exc:
            errors.append('invalid_query: '+str(exc))
    for label in data.get('labels', []):
        try:
            qid, key = label['query_id'], label['product_key']
            query = queries[qid]
            if key not in query['keys'] or (qid, key) in labels:
                raise ValueError('Label is unexposed or duplicated; resolve reviewer disagreements first')
            if label.get('origin') != 'human_review' or label.get('status') != 'reviewed':
                raise ValueError('Only reviewed human judgments; no heuristic/model/implicit negatives')
            if not isinstance(label.get('reviewer_id'), str) or not label['reviewer_id'].strip():
                raise ValueError('Missing reviewer identity')
            if type(label.get('relevance')) is not int or not 0 <= label['relevance'] <= 3:
                raise ValueError('Relevance must be an explicit integer 0..3')
            if timestamp(label['reviewed_at']) < query['when']:
                raise ValueError('Label review predates query')
            evidence(base, label)
            labels[qid, key] = label['relevance']
        except (ValueError, KeyError, TypeError) as exc:
            errors.append('invalid_label: '+str(exc))
    splits, users, times = data.get('splits', {}), {}, {}
    memberships = []
    for split in ('train', 'validation', 'test'):
        ids = splits.get(split, [])
        if not isinstance(ids, list) or not ids:
            errors.append('missing_split_'+split)
            continue
        memberships.extend(ids)
        users[split], times[split] = set(), []
        for qid in ids:
            if qid not in queries:
                errors.append('unknown_split_query_'+str(qid))
                continue
            query = queries[qid]
            users[split].add(query['user_id'])
            times[split].append(query['when'])
    if len(memberships) != len(set(memberships)) or set(memberships) != set(queries):
        errors.append('split_membership_not_unique_and_complete')
    for a, b in (('train', 'validation'), ('validation', 'test'), ('train', 'test')):
        if users.get(a, set()) & users.get(b, set()):
            errors.append('user_leakage_'+a+'_'+b)
        if times.get(a) and times.get(b) and max(times[a]) >= min(times[b]):
            errors.append('time_leakage_'+a+'_'+b)
    for qid, query in queries.items():
        grades = [labels.get((qid, key)) for key in query['keys']]
        if any(g is None for g in grades) or len(set(grades)) < 2:
            errors.append('query_needs_complete_independent_differing_judgments_'+qid)
    if not queries:
        errors.append('no_queries_or_trusted_labels')
    report = dict(status='ready_for_authorized_experiment' if not errors else 'blocked', errors=errors,
                  manifest_sha256=digest(manifest), queries=len(queries), reviewed_labels=len(labels),
                  split_counts={s: len(splits.get(s, [])) for s in ('train', 'validation', 'test')},
                  training_performed=False, quality_claim=False,
                  limitation='Evidence hashes and declared approvals do not verify the honesty of the evidence; independent human review remains required.')
    return report, (data, queries, labels)


def groups(dataset, split):
    data, queries, labels = dataset
    output = []
    for qid in data['splits'][split]:
        q = queries[qid]
        x = np.asarray([features(p, q['preferences_model']) for p in q['products']])
        y = np.asarray([labels[qid, key] for key in q['keys']])
        ties = [(p.product_id, key) for p, key in zip(q['products'], q['keys'])]
        output.append((x, y, ties))
    return output


def evaluate_weights(weights, dataset_groups):
    rows = []
    for x, y, ties in dataset_groups:
        scores = x @ np.asarray(weights)
        order = sorted(range(len(y)), key=lambda i: (-scores[i], *ties[i]))
        rows.append(metrics(y, order))
    if not rows:
        raise ValueError('No judged query groups')
    return {key: float(np.mean([r[key] for r in rows])) for key in rows[0]}


def pairwise_gradient(weights, differences, l2=.01):
    margin = differences @ weights
    loss = float(np.logaddexp(0, -margin).mean() + .5*l2*(weights @ weights))
    slope = -1/(1+np.exp(np.clip(margin, -60, 60)))
    return loss, differences.T @ slope / len(differences) + l2*weights


def code_fingerprint():
    return {str(p.relative_to(ROOT)).replace('\\', '/'): digest(p) for p in
            (Path(__file__), ROOT/'app/services/unified_recommendation.py', ROOT/'experiments/recommendation_v1/rules.json')}


def train(manifest, approval, output):
    report, dataset = preflight(manifest)
    if report['errors']:
        raise ValueError('Training blocked: '+'; '.join(report['errors']))
    approval_path = scoped(approval)
    auth = read(approval_path)
    if auth.get('status') != 'approved' or auth.get('manifest_sha256') != report['manifest_sha256'] or not auth.get('reviewed_by'):
        raise ValueError('Independent training approval bound to this exact manifest is required')
    if auth['reviewed_by'] in {r['reviewer_id'] for r in dataset[0]['labels']}:
        raise ValueError('Training sign-off must be independent from relevance-label reviewers')
    timestamp(auth['reviewed_at'])
    evidence(approval_path.parent, auth)
    output = scoped(output)
    if not output.is_relative_to(ROOT/'models/recommendation_v1') or output.exists():
        raise ValueError('Use a new run directory under models/recommendation_v1; never overwrite')
    train_groups, validation = groups(dataset, 'train'), groups(dataset, 'validation')
    if sum(len(y)*(len(y)-1)//2 for _, y, _ in train_groups) > 1_000_000:
        raise ValueError('Too many candidate pairs for this small CPU baseline; use a reviewed sampling protocol')
    pairs = [x[i]-x[j] for x, y, _ in train_groups for i in range(len(y)) for j in range(len(y)) if y[i] > y[j]]
    if not pairs:
        raise ValueError('No valid pairs or too many pairs for this small CPU baseline')
    differences = np.asarray(pairs)
    if not np.any(differences):
        raise ValueError('Feature signals cannot distinguish judged preferences; collect richer features')
    baseline = np.asarray([WEIGHTS[k] for k in FEATURES], dtype=np.float64)
    weights, best = baseline/baseline.sum(), None
    history, stale = [], 0
    for epoch in range(1, 201):
        loss, gradient = pairwise_gradient(weights, differences)
        weights -= .1*gradient
        valid = evaluate_weights(weights, validation)
        history.append(dict(epoch=epoch, train_pairwise_loss=loss, validation=valid))
        if best is None or valid['ndcg_at_10'] > best[0] + 1e-9:
            best, stale = (valid['ndcg_at_10'], epoch, weights.copy()), 0
        else:
            stale += 1
        if stale >= 20:
            break
    # Test split has never entered the optimizer, selection or stopping decision.
    output.mkdir(parents=True, exist_ok=False)
    model = dict(version=VERSION, feature_names=FEATURES, weights=best[2].tolist(), selected_epoch=best[1],
                 manifest_sha256=report['manifest_sha256'], approval_sha256=digest(approval_path),
                 code_sha256=code_fingerprint(), shape_used=False, training_source='reviewed_human_labels',
                 deployment_status='offline_candidate_not_deployed')
    write_new(output/'model.json', model)
    write_new(output/'training_report.json', dict(preflight=report, history=history,
              validation_baseline=evaluate_weights(baseline, validation), training_performed=True,
              test_evaluated=False, warning='Structural readiness is not proof of adequate sample size or generalization.'))
    return model


def evaluate(manifest, run):
    report, dataset = preflight(manifest)
    if report['errors']:
        raise ValueError('Evaluation blocked: '+'; '.join(report['errors']))
    run = scoped(run)
    if not run.is_relative_to(ROOT/'models/recommendation_v1'):
        raise ValueError('Run must remain under models/recommendation_v1')
    model = read(run/'model.json')
    if model.get('manifest_sha256') != report['manifest_sha256'] or model.get('version') != VERSION or model.get('feature_names') != list(FEATURES) or model.get('code_sha256') != code_fingerprint():
        raise ValueError('Dataset, code or feature schema changed since model selection')
    weights = np.asarray(model['weights'])
    if weights.shape != (len(FEATURES),) or not np.isfinite(weights).all():
        raise ValueError('Invalid learned weights')
    # Exclusive lock prevents repeated test-based model selection on this run.
    write_new(run/'test.lock.json', {'locked_at': datetime.now(timezone.utc).isoformat(), 'model_sha256': digest(run/'model.json')})
    test = groups(dataset, 'test')
    new, baseline = evaluate_weights(weights, test), evaluate_weights([WEIGHTS[k] for k in FEATURES], test)
    result = dict(model=new, baseline=baseline, delta={k: new[k]-baseline[k] for k in new},
                  test_queries=len(test), same_judged_candidates=True, test_evaluation_count=1,
                  body_shape='unknown_for_both', significance_tested=False, auto_deployed=False,
                  warning='Macro means over fully judged exposed candidates; no population-quality or causal claim.')
    write_new(run/'test_comparison.json', result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('preflight', 'train', 'evaluate'):
        command = sub.add_parser(name)
        command.add_argument('--manifest', type=Path, required=True)
        if name in ('preflight', 'train'):
            command.add_argument('--output', type=Path, required=True)
        if name == 'train':
            command.add_argument('--approval', type=Path, required=True)
        if name == 'evaluate':
            command.add_argument('--run', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'preflight':
            report, _ = preflight(args.manifest)
            output = scoped(args.output)
            if not output.is_relative_to(ROOT/'validation/recommendation_training'):
                raise ValueError('Preflight reports belong under validation/recommendation_training')
            write_new(output, report)
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0 if not report['errors'] else 2
        result = train(args.manifest, args.approval, args.output) if args.command == 'train' else evaluate(args.manifest, args.run)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print('BLOCKED:', str(exc))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
