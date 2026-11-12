"""Standalone recommendation demo or JSON request. No API, training or source writes."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import time
from uuid import uuid4

from experiments.recommendation_v1.catalog import HERE, ROOT, load_json, save_json, sha
from experiments.recommendation_v1.engine import ATTRIBUTES, RecommendationEngine, SHAPES
from experiments.recommendation_v1.report import write_report

DEFAULT_OUTPUT = ROOT/'uploads/recommendation_v1'


def demo_requests(engine):
    common = {'preferences': {'product_types': ['Dress', 'Blouse', 'Trousers', 'Skirt'],
                              'colours': ['Black', 'Dark Blue', 'White'], 'patterns': ['Solid', 'Stripe']},
              'filters': {'audiences': ['Ladieswear', 'Divided']}, 'top_k': 10}
    scenarios = [(shape, dict(deepcopy(common), body_shape=shape, body_shape_source='user_selected')) for shape in SHAPES]
    unknown = dict(deepcopy(common), body_shape='unknown', body_shape_source='unknown')
    scenarios.append(('unknown', unknown))
    scenarios.append(('low_confidence', dict(deepcopy(common), body_shape='pear', body_shape_source='predicted', body_shape_confidence=.3)))
    scenarios.append(('uncertain_observability', dict(deepcopy(common), body_shape='apple', body_shape_source='predicted',
                                                     body_shape_confidence=.99, body_observability='uncertain')))
    seed = engine.recommend(unknown)['items'][0]['product_id']
    scenarios.append(('liked_product_embedding', dict(deepcopy(unknown), liked_product_ids=[seed])))
    return scenarios


def verify_results(engine, scenarios, *, demo=False):
    for scenario in scenarios:
        result = scenario['result']
        items = result['items']
        assert len({p['product_id'] for p in items}) == len(items)
        assert all(a['ranking_score'] >= b['ranking_score'] for a, b in zip(items, items[1:]))
        if engine.rules['one_result_per_product_code']:
            assert len({p['product_code'] for p in items}) == len(items)
        for item in items:
            i = engine.catalog.lookup[item['product_id']]
            original = engine.catalog.rows[i]
            assert i == item['catalog_row'] == item['embedding_row']
            assert original['prod_name'] == item['name'] and original['product_code'] == item['product_code']
            assert item['attributes'] == {k: original.get(k) or None for k in ATTRIBUTES}
            assert item['reasons'] and 0 <= item['ranking_score'] <= 100.000001
            assert not {'price', 'image_url', 'stock'} & set(item)
            if result['body_shape_policy']['effective_budget'] == 0:
                assert item['score_breakdown']['shape_points'] == 0
                assert not any(r['code'].startswith('shape_rule_') for r in item['reasons'])
    checks = {'source_product_and_embedding_row_checks': 'passed', 'unique_product_families': 'passed',
              'no_fabricated_prices_or_images': 'passed', 'scores_sorted_and_finite': 'passed'}
    if demo:
        assert all(s['result']['returned_count'] == 10 for s in scenarios)
        result_map = {s['scenario']: s['result'] for s in scenarios}
        baseline = [(p['product_id'], p['ranking_score']) for p in result_map['unknown']['items']]
        for name in ('low_confidence', 'uncertain_observability'):
            assert baseline == [(p['product_id'], p['ranking_score']) for p in result_map[name]['items']]
        liked = result_map['liked_product_embedding']
        assert liked['scoring_budgets']['similarity_budget'] > 0
        assert not set(liked['request']['liked_product_ids']) & {i['product_id'] for i in liked['items']}
        checks.update(all_demo_scenarios_top10='passed', low_confidence_equals_unknown='passed',
                      uncertain_observability_equals_unknown='passed', real_embedding_retrieval='passed')
    return checks


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--demo', action='store_true', help='Five shapes, unknown and three fallback/similarity cases (default)')
    group.add_argument('--request', type=Path, help='Request JSON with preferences/filters/body-shape evidence')
    parser.add_argument('--rules', type=Path, default=HERE/'rules.json')
    args = parser.parse_args(argv)
    start = time.perf_counter()
    try:
        engine = RecommendationEngine(rules_path=args.rules)
        requests = [(args.request.stem, load_json(args.request))] if args.request else demo_requests(engine)
        folder = DEFAULT_OUTPUT/f'{datetime.now(timezone.utc):%Y%m%dT%H%M%S}_{uuid4().hex[:8]}'
        folder.mkdir(parents=True, exist_ok=False)
        paths = [HERE/'catalog.py', HERE/'engine.py', HERE/'report.py', HERE/'catalog.lock.json', HERE/'catalog_audit.json',
                 ROOT/'test_recommendation.py', args.rules.resolve(), engine.catalog.csv_path, engine.catalog.embedding_path]
        if args.request:
            paths.append(args.request.resolve())
        frozen = {str(p.resolve()): sha(p) for p in paths}
        save_json(folder/'run_config.json', {'created_at_utc': datetime.now(timezone.utc).isoformat(),
                                           'rules': engine.rules, 'frozen_source_hashes': frozen,
                                           'catalog_identity': engine.catalog.identity,
                                           'default_scope_products': int(engine.scope.sum()),
                                           'training': False, 'model_inference': False, 'retrieval_uses_saved_embeddings': True})
        save_json(folder/'vocabulary.json', engine.catalog.vocabularies)
        results = []
        for name, request in requests:
            result = engine.recommend(request)
            results.append({'scenario': name, 'result': result})
            print(name+': '+str(result['returned_count'])+' products', flush=True)
        checks = verify_results(engine, results, demo=args.request is None)
        summary = write_report(results, folder, checks, engine.catalog)
        changed = [p for p, checksum in frozen.items() if sha(p) != checksum]
        if changed:
            raise ValueError('Source files changed during the run: '+str(changed))
        save_json(folder/'integrity.json', {'changed_source_files': changed, 'checked_files': len(frozen),
                                          'elapsed_seconds': time.perf_counter()-start})
    except (ValueError, OSError, KeyError, TypeError, AssertionError) as exc:
        parser.exit(1, f'Error: {exc}\n')
    print('Catalog:', summary['catalog_products'], 'products; default adult clothing scope:', int(engine.scope.sum()))
    print('Checks:', checks)
    print('HTML:', folder/'index.html')
    print('JSON:', folder/'results.json')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
