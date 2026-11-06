"""Software fixtures only. Actual H&M catalogue is exercised by the demo CLI."""
from copy import deepcopy
import csv
import gc
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from experiments.recommendation_v1.catalog import Catalog, HERE, save_json
from experiments.recommendation_v1.engine import RecommendationEngine, SHAPES


class RecommendationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory(prefix='unit_fixture_', dir=HERE)
        cls.root = Path(cls.temp.name).resolve()
        cls.rows = []
        kinds = ['Trousers', 'Blouse', 'Top', 'T-shirt', 'Skirt']
        for i in range(1, 61):
            cls.rows.append({'article_id': f'{i:010d}', 'product_code': str((i+1)//2),
                             'prod_name': 'SYNTHETIC_SOFTWARE_FIXTURE_'+str(i),
                             'product_type_name': 'Dress' if i <= 30 else kinds[(i-31)%5],
                             'product_group_name': 'Accessories' if i == 60 else 'Garment Full body',
                             'colour_group_name': 'Black' if i%2 else 'White',
                             'graphical_appearance_name': 'Solid' if i%3 else 'Stripe',
                             'index_group_name': 'Baby/Children' if i == 59 else 'Ladieswear',
                             'detail_desc': '' if i == 5 else ('cotton wrapover with tie belt' if i%4 else 'cotton straight legs')})
        cls.csv = cls.root/'SYNTHETIC_NOT_HM.csv'
        cls.write_csv(cls.csv, cls.rows)
        cls.matrix = np.random.default_rng(42).normal(size=(60, 4)).astype(np.float32)
        cls.emb = cls.root/'SYNTHETIC_vectors.npy'
        np.save(cls.emb, cls.matrix, allow_pickle=False)
        unlocked = Catalog(cls.csv, cls.emb, lock_path=None)
        cls.lock = cls.root/'fixture.lock.json'
        save_json(cls.lock, {'identity': unlocked.identity, 'ordered_article_ids': unlocked.ids,
                             'alignment_status': 'synthetic_software_fixture_only'})
        unlocked.embeddings._mmap.close()
        cls.catalog = Catalog(cls.csv, cls.emb, lock_path=cls.lock)
        cls.rules = json.loads((HERE/'rules.json').read_text(encoding='utf-8'))
        cls.rules['shape_rules'] = {s: [{'id': 'fixture_'+s, 'product_types': ['Dress'], 'keywords': ['wrapover'],
                                        'weight': 1, 'reason_vi': 'Synthetic rule for software tests only'}] for s in SHAPES}
        cls.rule_path = cls.root/'fixture_rules.json'
        save_json(cls.rule_path, cls.rules)
        cls.engine = RecommendationEngine(cls.catalog, cls.rule_path)

    @staticmethod
    def write_csv(path, rows):
        with path.open('w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    @classmethod
    def tearDownClass(cls):
        cls.catalog.embeddings._mmap.close()
        gc.collect()
        assert cls.root.is_relative_to(HERE.resolve())
        cls.temp.cleanup()

    def request(self, **overrides):
        return dict({'body_shape': 'unknown', 'preferences': {'product_types': ['Dress'], 'colours': ['Black'], 'patterns': ['Solid']},
                     'top_k': 10}, **overrides)

    def test_top10_for_five_shapes_and_unknown(self):
        for shape in (*SHAPES, 'unknown'):
            with self.subTest(shape=shape):
                r = self.engine.recommend(self.request(body_shape=shape, body_shape_source='user_selected'))
                self.assertEqual(r['returned_count'], 10)
                self.assertEqual(r['status'], 'ok')

    def test_low_confidence_all_shapes_identical_to_unknown(self):
        baseline = self.engine.recommend(self.request())['items']
        for shape in SHAPES:
            r = self.engine.recommend(self.request(body_shape=shape, body_shape_source='predicted', body_shape_confidence=.2))
            self.assertEqual(r['items'], baseline)
            self.assertEqual(r['body_shape_policy']['effective_budget'], 0)

    def test_missing_predicted_confidence_does_not_enable_shape_rules(self):
        r = self.engine.recommend(self.request(body_shape='pear', body_shape_source='predicted'))
        self.assertEqual(r['body_shape_policy']['effective_budget'], 0)

    def test_uncertain_or_unsuitable_even_high_confidence_has_no_shape_bonus(self):
        baseline = self.engine.recommend(self.request())['items']
        for visibility in ('uncertain', 'unsuitable'):
            r = self.engine.recommend(self.request(body_shape='apple', body_shape_source='predicted', body_shape_confidence=.99,
                                                  body_observability=visibility))
            self.assertEqual(r['items'], baseline)

    def test_predicted_shape_budget_smaller_than_user_choice(self):
        r = self.engine.recommend(self.request(body_shape='pear', body_shape_source='predicted', body_shape_confidence=.9))
        self.assertGreater(r['body_shape_policy']['effective_budget'], 0)
        self.assertLess(r['body_shape_policy']['effective_budget'], self.rules['shape_budget_user_selected'])
        self.assertFalse(r['body_shape_policy']['shape_is_verified'])

    def test_explicit_preferences_dominate_shape_and_similarity(self):
        r = self.engine.recommend(self.request(body_shape='apple', body_shape_source='user_selected',
                                              preferences={'product_types': ['Trousers']}, liked_product_ids=['0000000001']))
        points = [i['score_breakdown']['preference_points'] for i in r['items']]
        self.assertEqual(points, sorted(points, reverse=True))
        self.assertEqual(r['items'][0]['attributes']['product_type_name'], 'Trousers')

    def test_hard_filters_exclusions_never_relaxed_to_fill_ten(self):
        r = self.engine.recommend(self.request(filters={'product_types': ['Skirt']}))
        self.assertLess(r['returned_count'], 10)
        self.assertEqual(r['status'], 'insufficient_matches')
        self.assertTrue(all(i['attributes']['product_type_name'] == 'Skirt' for i in r['items']))
        empty = self.engine.recommend(self.request(filters={'product_types': ['Dress'], 'exclude_product_types': ['Dress']}))
        self.assertEqual(empty['items'], [])

    def test_source_fields_preserved_no_fabricated_prices_or_images(self):
        for item in self.engine.recommend(self.request())['items']:
            i = self.catalog.lookup[item['product_id']]
            row = self.rows[i]
            self.assertEqual(i, item['catalog_row'])
            self.assertEqual(i, item['embedding_row'])
            self.assertEqual(row['prod_name'], item['name'])
            self.assertEqual(row['colour_group_name'], item['attributes']['colour_group_name'])
            self.assertFalse({'price', 'image_url', 'stock'} & set(item))
            self.assertTrue(item['reasons'])

    def test_leading_zero_ids_and_unique_product_family(self):
        r = self.engine.recommend(self.request())
        self.assertTrue(all(len(x['product_id']) == 10 and x['product_id'].startswith('0') for x in r['items']))
        self.assertEqual(len({x['product_code'] for x in r['items']}), 10)

    def test_adult_garment_scope_excludes_children_and_accessories(self):
        r = self.engine.recommend({'top_k': 100})
        ids = {p['product_id'] for p in r['items']}
        self.assertNotIn('0000000059', ids)
        self.assertNotIn('0000000060', ids)

    def test_embedding_cosine_uses_exact_locked_row(self):
        actual = self.catalog.similarities(['0000000001'])
        expected = self.matrix @ self.matrix[0]/(np.linalg.norm(self.matrix, axis=1)*np.linalg.norm(self.matrix[0]))
        np.testing.assert_allclose(actual, np.clip(expected, -1, 1), atol=2e-7)
        self.assertAlmostEqual(actual[0], 1., places=5)

    def test_liked_and_excluded_items_not_returned(self):
        r = self.engine.recommend(self.request(liked_product_ids=['0000000001'], exclude_product_ids=['0000000005']))
        self.assertFalse({'0000000001', '0000000005'} & {i['product_id'] for i in r['items']})
        self.assertGreater(r['scoring_budgets']['similarity_budget'], 0)

    def test_keyword_matching_is_phrase_based_not_substring(self):
        self.assertTrue(self.catalog.terms_mask(['cotton'])[0])
        self.assertFalse(self.catalog.terms_mask(['ton'])[0])
        self.assertTrue(self.catalog.terms_mask(['tie-belt'])[0])

    def test_empty_description_preserved_as_missing(self):
        r = self.engine.recommend(self.request())
        p = next(p for p in r['items'] if p['product_id'] == '0000000005')
        self.assertIsNone(p['attributes']['detail_desc'])

    def test_no_preferences_unknown_is_deterministic_neutral_fallback(self):
        one, two = self.engine.recommend({}), self.engine.recommend({})
        self.assertEqual(one, two)
        self.assertTrue(all(i['ranking_score'] == 0 for i in one['items']))

    def test_invalid_requests_are_explicit_errors(self):
        cases = [self.request(top_k=True), self.request(top_k=0), self.request(body_shape='triangle'),
                 self.request(body_shape_confidence=float('nan')), self.request(body_shape_confidence=1.1),
                 self.request(body_shape_confidence=True), self.request(preferences={'colours': ['made_up_colour']}),
                 self.request(preferences={'keywords': ['---']}), self.request(liked_product_ids=[1]),
                 self.request(exclude_product_ids=['9999999999']), self.request(filters={'fake': []})]
        for request in cases:
            with self.subTest(request=request), self.assertRaises(ValueError):
                self.engine.recommend(request)

    def test_source_row_reordering_is_rejected_by_lock(self):
        path = self.root/'reordered.csv'
        self.write_csv(path, list(reversed(self.rows)))
        with self.assertRaisesRegex(ValueError, 'mapping lock mismatch'):
            Catalog(path, self.emb, lock_path=self.lock)

    def test_corrupt_ordered_id_ledger_is_rejected(self):
        data = json.loads(self.lock.read_text())
        data['ordered_article_ids'] = list(reversed(data['ordered_article_ids']))
        path = self.root/'wrong_ledger.json'
        save_json(path, data)
        with self.assertRaisesRegex(ValueError, 'ledger'):
            Catalog(self.csv, self.emb, lock_path=path)

    def test_duplicate_product_ids_rejected(self):
        rows = deepcopy(self.rows)
        rows[1]['article_id'] = rows[0]['article_id']
        path = self.root/'duplicates.csv'
        self.write_csv(path, rows)
        with self.assertRaisesRegex(ValueError, 'unique'):
            Catalog(path, self.emb, lock_path=None)

    def test_bad_embeddings_rejected(self):
        zero = self.matrix.copy(); zero[0] = 0
        nan = self.matrix.copy(); nan[0, 0] = np.nan
        for name, matrix in [('zero', zero), ('nan', nan), ('short', self.matrix[:-1]), ('integer', self.matrix.astype(np.int32))]:
            path = self.root/(name+'.npy')
            np.save(path, matrix, allow_pickle=False)
            with self.subTest(name=name), self.assertRaises(ValueError):
                Catalog(self.csv, path, lock_path=None)

    def test_secondary_bonuses_cannot_be_configured_to_override_preferences(self):
        rules = deepcopy(self.rules)
        rules['similarity_budget'] = 1.
        path = self.root/'invalid_budgets.json'
        save_json(path, rules)
        with self.assertRaisesRegex(ValueError, 'override'):
            RecommendationEngine(self.catalog, path)


if __name__ == '__main__':
    unittest.main(verbosity=2)
