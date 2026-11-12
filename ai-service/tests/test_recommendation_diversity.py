"""Functional diversification tests, not product relevance/accuracy labels.

Synthetic vectors below are tiny unit fixtures only; no dataset is created.
Integration assertions use the existing read-only H&M catalog.
"""
from copy import deepcopy
from types import SimpleNamespace
import unittest

import numpy as np

from experiments.ai_stylist_v2.diversity import diversify, load_config
from experiments.ai_stylist_v2.recommendation import ReferenceRecommendationEngine
from experiments.recommendation_v1.catalog import load_json
from experiments.ai_stylist_v2.classification import HERE


def fixture(names=('Alpha', 'ALPHA', 'Beta'), preferences=(3., 3., 3.), families=None):
    ids = [f'{i+1:010d}' for i in range(len(names))]
    vectors = np.eye(len(names), dtype=np.float32)
    if len(names) >= 2:
        vectors[1] = vectors[0]
    items = []
    for i, name in enumerate(names):
        items.append({'rank': i+1, 'product_id': ids[i], 'product_code': (families or ids)[i],
            'name': name, 'catalog_row': i, 'embedding_row': i,
            'attributes': {'product_type_name': 'Dress' if i < 2 else 'Blouse'},
            'ranking_score': 100.-i, 'score_breakdown': {'preference_points': preferences[i],
              'similarity_points': 0., 'shape_points': .01 if i < 2 else 0.}, 'reasons': []})
    ranked = {'items': items, 'requested_count': 100, 'returned_count': len(items),
              'eligible_products': len(items), 'status': 'insufficient_matches',
              'warnings': [f'Chỉ có {len(items)} sản phẩm sau bộ lọc/loại trùng nhóm; không tự nới bộ lọc để đủ 100.']}
    catalog = SimpleNamespace(lookup=dict(zip(ids, range(len(ids)))), embeddings=vectors)
    return ranked, catalog


class DiversityUnitTests(unittest.TestCase):
    def setUp(self):
        self.config = load_config()

    def test_near_vectors_and_same_names_softly_rerank_without_changing_raw_scores(self):
        source, catalog = fixture()
        old = deepcopy(source)
        result = diversify(source, catalog, 2, self.config)
        self.assertEqual([p['product_id'] for p in result['items']], ['0000000001', '0000000003'])
        self.assertEqual(result['diversity_summary']['before']['max_pair_cosine'], 1.)
        self.assertEqual(result['diversity_summary']['after']['max_pair_cosine'], 0.)
        self.assertEqual(result['diversity_summary']['before']['exact_normalized_name_repeats'], 1)
        self.assertEqual(result['diversity_summary']['after']['exact_normalized_name_repeats'], 0)
        self.assertEqual(source, old)
        self.assertEqual(result['items'][1]['ranking_score'], old['items'][2]['ranking_score'])
        self.assertEqual(result['items'][1]['score_breakdown'], old['items'][2]['score_breakdown'])

    def test_name_penalty_works_without_embedding_similarity(self):
        source, catalog = fixture()
        catalog.embeddings = np.eye(3, dtype=np.float32)
        result = diversify(source, catalog, 2, self.config)
        self.assertEqual(result['items'][1]['name'], 'Beta')

    def test_lower_preference_tier_never_overrides_higher_tier_for_diversity(self):
        source, catalog = fixture(preferences=(3., 3., 2.))
        result = diversify(source, catalog, 2, self.config)
        self.assertEqual([p['catalog_row'] for p in result['items']], [0, 1])
        self.assertGreater(result['items'][1]['diversity']['penalty'], 0)

    def test_similar_candidates_not_hard_deleted_when_pool_has_no_alternative(self):
        source, catalog = fixture(names=('Alpha', 'Alpha'))
        result = diversify(source, catalog, 2, self.config)
        self.assertEqual(result['returned_count'], 2)
        self.assertEqual(result['diversity_summary']['after']['max_pair_cosine'], 1.)
        self.assertFalse(result['diversity_summary']['suspected_similarity_hard_deleted'])
        self.assertFalse(result['diversity_summary']['heuristic_validated'])

    def test_product_family_uniqueness_is_still_enforced(self):
        source, catalog = fixture(families=('same', 'same', 'other'))
        result = diversify(source, catalog, 3, self.config)
        self.assertEqual(result['returned_count'], 2)
        self.assertEqual(result['status'], 'insufficient_matches')
        self.assertEqual(len({p['product_code'] for p in result['items']}), 2)

    def test_deterministic_repeat_and_correct_returned_count(self):
        source, catalog = fixture()
        first = diversify(source, catalog, 2, self.config)
        second = diversify(source, catalog, 2, self.config)
        self.assertEqual(first, second)
        self.assertEqual(first['requested_count'], 2)
        self.assertEqual(first['returned_count'], 2)
        self.assertEqual(first['status'], 'ok')
        self.assertFalse(any('đủ 100' in w for w in first['warnings']))

    def test_bounded_pool_and_shortages_are_honest(self):
        source, catalog = fixture()
        source.update(requested_count=3, eligible_products=20)
        result = diversify(source, catalog, 2, self.config)
        self.assertTrue(result['diversity_summary']['candidate_pool_may_be_bounded'])
        short = diversify(source, catalog, 5, self.config)
        self.assertEqual(short['returned_count'], 3)
        self.assertEqual(short['status'], 'insufficient_matches')
        self.assertTrue(any('đủ 5' in w for w in short['warnings']))

    def test_empty_pool_keeps_zero_products_and_null_cosine(self):
        source, catalog = fixture(names=())
        result = diversify(source, catalog, 10, self.config)
        self.assertEqual(result['returned_count'], 0)
        self.assertIsNone(result['diversity_summary']['after']['max_pair_cosine'])

    def test_source_row_identity_is_checked(self):
        source, catalog = fixture()
        source['items'][1]['embedding_row'] = 0
        with self.assertRaises(ValueError):
            diversify(source, catalog, 2, self.config)


class DiversityIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = ReferenceRecommendationEngine()
        cls.taste = load_json(HERE/'preferences.example.json')

    def request(self, shape='inverted_triangle', confidence=.8, level='medium', taste=None):
        return dict(deepcopy(self.taste if taste is None else taste), body_shape=shape,
                    body_shape_source='unknown' if shape == 'unknown' else 'predicted',
                    body_shape_confidence=None if shape == 'unknown' else confidence,
                    reliability_level=level, body_observability='uncertain', top_k=10)

    def test_real_products_match_source_and_preference_tiers(self):
        result = self.engine.recommend(self.request())
        self.assertEqual(result['returned_count'], 10)
        points = [p['score_breakdown']['preference_points'] for p in result['items']]
        self.assertEqual(points, sorted(points, reverse=True))
        self.assertEqual(len({p['product_code'] for p in result['items']}), 10)
        for p in result['items']:
            i = self.engine.base.catalog.lookup[p['product_id']]
            original = self.engine.base.catalog.rows[i]
            self.assertEqual(p['name'], original['prod_name'])
            self.assertEqual(i, p['catalog_row'])
            self.assertEqual(i, p['embedding_row'])
            self.assertFalse({'price', 'image_url', 'stock'} & p.keys())
            self.assertAlmostEqual(p['selection_score'], sum(p['score_breakdown'][k] for k in
                ('preference_points', 'similarity_points', 'shape_points'))-p['diversity']['penalty'])

    def test_counterfactual_uses_same_diversity_policy(self):
        known = self.engine.recommend(self.request())
        unknown = self.engine.recommend(self.request('unknown'))
        self.assertEqual(known['shape_influence_summary']['top10_without_shape'], [p['product_id'] for p in unknown['items']])
        self.assertEqual(known['shape_influence_summary']['diversity_without_shape'], unknown['diversity_summary'])
        self.assertTrue(known['shape_influence_summary']['same_diversity_policy_for_counterfactual'])

    def test_unknown_has_zero_shape_bonus_but_can_be_diversified(self):
        r = self.engine.recommend(self.request('unknown'))
        self.assertEqual(r['returned_count'], 10)
        self.assertEqual(r['body_shape_policy']['effective_budget'], 0)
        self.assertTrue(all(p['score_breakdown']['shape_points'] == 0 for p in r['items']))
        self.assertFalse(r['shape_influence_summary']['top10_changed_order_or_membership'])

    def test_low_reference_keeps_positive_but_attenuated_shape_weight(self):
        low = self.engine.recommend(self.request(confidence=.3, level='low'))
        high = self.engine.recommend(self.request(confidence=.95, level='high'))
        self.assertGreater(low['body_shape_policy']['effective_budget'], 0)
        self.assertLess(low['body_shape_policy']['effective_budget'], high['body_shape_policy']['effective_budget'])
        self.assertEqual(low['request']['body_shape_confidence'], .3)

    def test_missing_preferences_and_hard_empty_filters(self):
        r = self.engine.recommend(self.request(taste={}))
        self.assertEqual(r['returned_count'], 10)
        self.assertTrue(all(p['score_breakdown']['preference_points'] == 0 for p in r['items']))
        empty = {'filters': {'product_types': ['T-shirt'], 'exclude_product_types': ['T-shirt']}}
        r = self.engine.recommend(self.request(taste=empty))
        self.assertEqual(r['returned_count'], 0)
        self.assertEqual(r['status'], 'insufficient_matches')

    def test_zero_matching_shape_rule_does_not_force_ranking_difference(self):
        taste = {'preferences': {'colours': ['White']}, 'filters': {'product_types': ['T-shirt']}}
        r = self.engine.recommend(self.request('rectangle', taste=taste))
        self.assertEqual(r['shape_influence_summary']['returned_products_with_shape_bonus'], 0)
        self.assertFalse(r['shape_influence_summary']['top10_changed_order_or_membership'])


if __name__ == '__main__':
    unittest.main()
