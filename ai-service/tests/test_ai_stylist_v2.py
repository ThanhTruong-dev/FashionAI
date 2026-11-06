"""Functional reference-shape routing; no human-photo accuracy evaluation."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

import torch

from body_outline_fixtures import outline_fixture
from experiments.ai_stylist_v1.pipeline import HERE as OLD_HERE, StylistSession
from experiments.ai_stylist_v2.classification import HERE, reference_prediction
from experiments.ai_stylist_v2.pipeline import ReferenceStylistSession
from experiments.ai_stylist_v2.recommendation import ReferenceRecommendationEngine
from experiments.recommendation_v1.catalog import ROOT, load_json
from experiments.recommendation_v1.engine import RecommendationEngine, SHAPES
from experiments.rgb_shape_flexible_v1 import pipeline as flexible
from training.body_shape_baseline.pipeline import image_transform


def previous(scores=None, status='uncertain', reasons=()):
    return {'image_processing': {'status': 'processed_unknown', 'rgb_invoked': True, 'reasons': [],
                'quality': {'eligible': True, 'warnings': [], 'unknown_reasons': []}},
            'observability': {'status': status, 'reasons': [{'code': r} for r in reasons]},
            'body_shape': {'debug_prediction': {'scores': scores or dict(zip(SHAPES, [.39, .3, .15, .1, .06]))}}}


class ClassificationTests(unittest.TestCase):
    def test_low_softmax_unique_top1_is_a_reference_not_verified(self):
        r = reference_prediction(previous())
        self.assertEqual(r['predicted_shape'], 'apple')
        self.assertEqual(r['confidence'], .39)
        self.assertEqual(r['reliability_level'], 'low')
        self.assertFalse(r['shape_verified'])
        self.assertFalse(r['model_scores_modified'])

    def test_all_five_label_indices_preserved(self):
        for label in SHAPES:
            scores = {s: .9 if s == label else .025 for s in reversed(SHAPES)}
            r = reference_prediction(previous(scores, status='suitable'))
            self.assertEqual(r['predicted_shape'], label)
            self.assertEqual(r['confidence'], .9)

    def test_high_support_is_not_actual_accuracy(self):
        r = reference_prediction(previous(dict(zip(SHAPES, [.9, .025, .025, .025, .025])), 'suitable'))
        self.assertEqual(r['reliability_level'], 'high')
        self.assertFalse(r['confidence_calibrated'])
        self.assertFalse(r['reliability_calibrated'])
        self.assertIn('softmax_is_not_real_accuracy', r['warnings'])

    def test_arm_or_pose_flags_do_not_block_rgb_reference(self):
        for code in ('arm_shared_contour', 'arm_projected_over_torso', 'arms_occlude_torso',
                     'shoulders_tilted', 'hips_tilted', 'torso_leaning', 'possible_side_view_or_twist'):
            with self.subTest(code=code):
                r = reference_prediction(previous(reasons=[code]))
                self.assertEqual(r['predicted_shape'], 'apple')
                self.assertFalse(r['ratios_used'])

    def test_uncertain_and_possible_occlusion_only_attenuate(self):
        scores = dict(zip(SHAPES, [.9, .025, .025, .025, .025]))
        self.assertEqual(reference_prediction(previous(scores))['reliability_level'], 'medium')
        self.assertEqual(reference_prediction(previous(scores, reasons=['arm_projected_over_torso']))['reliability_level'], 'low')

    def test_loose_clothes_not_automatically_approved(self):
        p = previous(reasons=['outline_extent_ambiguous'])
        r = reference_prediction(p)
        self.assertEqual(r['clothing_fit'], 'not_verified')
        self.assertEqual(r['reliability_level'], 'low')
        self.assertFalse(r['shape_verified'])
        p['image_processing']['quality']['unknown_reasons'] = ['loose_clothing_hides_shape']
        # Broad loose clothing is not evidence that ALL shape information is
        # hidden. Explicit reviewed insufficiency is tested through the pipeline.
        self.assertEqual(reference_prediction(p)['predicted_shape'], 'apple')
        self.assertEqual(reference_prediction(p)['reliability_level'], 'low')

    def test_exact_tie_or_uniform_output_unknown(self):
        for values in ([.2]*5, [.35, .35, .1, .1, .1]):
            p = previous(dict(zip(SHAPES, values)))
            r = reference_prediction(p)
            self.assertEqual(r['predicted_shape'], 'unknown')
            self.assertIn('top1_not_unique', r['unknown_reasons'])

    def test_rejected_image_does_not_use_debug_prediction(self):
        p = previous()
        p['image_processing']['quality']['eligible'] = False
        p['image_processing']['status'] = 'input_rejected'
        p['image_processing']['reasons'] = ['insufficient_lower_body_evidence']
        self.assertEqual(reference_prediction(p)['predicted_shape'], 'unknown')

    def test_malformed_scores_fail_not_silently_remapped(self):
        for scores in ({'unknown': 1.}, dict(zip(SHAPES, [float('nan'), .2, .2, .2, .2])),
                       dict(zip(SHAPES, [.5]*5))):
            with self.assertRaises(ValueError):
                reference_prediction(previous(scores))


class ReferenceIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(4)
        cls.base = RecommendationEngine()
        cls.engine = ReferenceRecommendationEngine(cls.base)
        cls.taste = load_json(HERE/'preferences.example.json')

    def request(self, shape='apple', level='medium', confidence=.8, taste=None):
        return dict(deepcopy(self.taste if taste is None else taste), body_shape=shape,
                    body_shape_source='unknown' if shape == 'unknown' else 'predicted',
                    body_shape_confidence=confidence if shape != 'unknown' else None,
                    body_observability='uncertain', reliability_level=level, top_k=10)

    def test_five_shapes_same_preferences_use_corresponding_rules(self):
        for shape in SHAPES:
            with self.subTest(shape=shape):
                r = self.engine.recommend(self.request(shape))
                self.assertEqual(r['request']['body_shape'], shape)
                self.assertEqual(r['request']['reliability_level'], 'medium')
                self.assertGreater(r['body_shape_policy']['effective_budget'], 0)
                self.assertEqual(r['returned_count'], 10)
                valid_codes = {'shape_rule_'+x['id'] for x in self.base.rules['shape_rules'][shape]}
                for p in r['items']:
                    codes = set(p['shape_influence']['matched_rules'])
                    self.assertTrue(codes <= valid_codes)
                    self.assertEqual(p['score_breakdown']['shape_points'] > 0, bool(codes))
                # No requirement that different labels force different lists.
                # Report the actual matched rules and the counterfactual ranking.
                self.assertEqual(r['shape_influence_summary']['top10_changed_order_or_membership'],
                                 [p['product_id'] for p in r['items']] != r['shape_influence_summary']['top10_without_shape'])

    def test_low_confidence_positive_budget_high_confidence_larger_budget(self):
        low = self.engine.recommend(self.request(level='low', confidence=.3))
        high = self.engine.recommend(self.request(level='high', confidence=.95))
        self.assertGreater(low['body_shape_policy']['effective_budget'], 0)
        self.assertLess(low['body_shape_policy']['effective_budget'], high['body_shape_policy']['effective_budget'])
        self.assertEqual(low['request']['body_shape_confidence'], .3)
        self.assertEqual(high['request']['body_shape_confidence'], .95)
        self.assertGreater(low['shape_influence_summary']['returned_products_with_shape_bonus'], 0)

    def test_unknown_uses_only_preferences(self):
        r = self.engine.recommend(self.request('unknown'))
        self.assertEqual(r['body_shape_policy']['effective_budget'], 0)
        self.assertFalse(r['shape_influence_summary']['top10_changed_order_or_membership'])
        self.assertTrue(all(p['score_breakdown']['shape_points'] == 0 for p in r['items']))

    def test_preferences_have_priority_over_all_secondary_bonuses(self):
        for shape in SHAPES:
            r = self.engine.recommend(self.request(shape))
            points = [p['score_breakdown']['preference_points'] for p in r['items']]
            self.assertEqual(points, sorted(points, reverse=True))
            self.assertLess(r['scoring_budgets']['similarity_budget']+r['body_shape_policy']['effective_budget'],
                            min(self.base.rules['preference_weights'].values()))

    def test_no_matching_description_does_not_invent_shape_reason(self):
        # Products that do not match any existing rule must retain zero points.
        for shape in SHAPES:
            r = self.engine.recommend(self.request(shape, taste={}))
            for p in r['items']:
                matched = any(self.base.rule_masks[x['id']][p['catalog_row']] for x in self.base.rules['shape_rules'][shape])
                self.assertEqual(bool(p['shape_influence']['matched_rules']), matched)

    def test_strict_filters_not_relaxed_and_input_object_unchanged(self):
        req = self.request(taste={'filters': {'product_types': ['T-shirt'], 'exclude_product_types': ['T-shirt']}})
        old = deepcopy(req)
        r = self.engine.recommend(req)
        self.assertEqual(r['returned_count'], 0)
        self.assertEqual(req, old)

    def test_no_supported_rule_products_keeps_same_ranking(self):
        # Rectangle rules list no T-shirt: do not invent a match or force a new list.
        r = self.engine.recommend(self.request('rectangle', taste={
            'preferences': {'colours': ['White']}, 'filters': {'product_types': ['T-shirt']}}))
        self.assertGreater(r['body_shape_policy']['effective_budget'], 0)
        self.assertEqual(r['shape_influence_summary']['returned_products_with_shape_bonus'], 0)
        self.assertFalse(r['shape_influence_summary']['top10_changed_order_or_membership'])
        self.assertEqual(r['returned_count'], 10)

    def test_no_prices_or_images_and_source_rows_match(self):
        r = self.engine.recommend(self.request())
        for p in r['items']:
            original = self.base.catalog.rows[p['catalog_row']]
            self.assertEqual(p['catalog_row'], p['embedding_row'])
            self.assertEqual(p['product_id'], original['article_id'])
            self.assertEqual(p['name'], original['prod_name'])
            self.assertFalse({'price', 'image_url', 'stock'} & p.keys())

    def test_invalid_reliability_confidence_or_reference_source_rejected(self):
        cases = [dict(self.request(), reliability_level='verified'), dict(self.request(), body_shape_confidence=float('nan')),
                 dict(self.request(), body_shape_source='user_selected'), dict(self.request(), body_observability='unsuitable')]
        for req in cases:
            with self.assertRaises(ValueError):
                self.engine.recommend(req)

    def test_exact_saved_rgb_preprocessing_is_reused(self):
        self.assertIs(flexible.image_transform, image_transform)
        mapping = load_json(ROOT/'models/body_shape_baseline/resnet18_v1/label_mapping.json')
        self.assertEqual(mapping['classes'], list(SHAPES))
        self.assertEqual(mapping['class_to_idx'], {name: i for i, name in enumerate(SHAPES)})

    def test_real_composition_routes_low_reference_and_keeps_old_v1(self):
        # Synthetic geometry checks control flow ONLY. No simulated human labels
        # or measurements are introduced into any dataset.
        image, pose, seg = outline_fixture()
        analyzer = SimpleNamespace(pose_detector=SimpleNamespace(analyze=Mock(return_value=pose)),
                                   segmenter=SimpleNamespace(segment=Mock(return_value=seg)))
        model = SimpleNamespace(predict=Mock(return_value={'scores': dict(zip(SHAPES, [.39, .3, .15, .1, .06]))}))
        rgb_factory = Mock(return_value=model)
        ratio_factory = Mock(side_effect=AssertionError('Ratios must not bypass old safety gates'))
        legacy = StylistSession(self.base, analyzer, rgb_factory, ratio_factory)
        session = ReferenceStylistSession(legacy)
        temps = [tempfile.TemporaryDirectory(dir=base, prefix='_v2_unit_') for base in (HERE, OLD_HERE, flexible.HERE)]
        try:
            target, old, rgb = (Path(t.name) for t in temps)
            source = target/'geometry.png'
            image.save(source)
            r = session.run(source, target/'result', self.taste, legacy_folder=old/'result', rgb_trace_folder=rgb/'result')
            self.assertEqual(r['predicted_shape'], 'apple')
            self.assertEqual(r['confidence'], .39)
            self.assertEqual(r['recommendations']['request']['body_shape'], 'apple')
            self.assertEqual(r['recommendations']['request']['reliability_level'], 'low')
            self.assertGreater(r['recommendations']['body_shape_policy']['effective_budget'], 0)
            self.assertGreater(r['recommendations']['shape_influence_summary']['returned_products_with_shape_bonus'], 0)
            self.assertEqual(r['legacy_v1_comparison']['shape_used'], 'unknown')
            self.assertEqual(r['legacy_v1_comparison']['image_status'], 'processed_unknown')
            self.assertEqual(r['ratio_analysis']['status'], 'skipped')
            analyzer.pose_detector.analyze.assert_called_once()
            analyzer.segmenter.segment.assert_called_once()
            ratio_factory.assert_not_called()
            saved = json.loads((target/'result/result.json').read_text(encoding='utf-8'))
            self.assertEqual(saved['predicted_shape'], 'apple')
            self.assertTrue((target/'result/index.html').is_file())
            with self.assertRaisesRegex(ValueError, 'overwrite'):
                session.run(source, target/'result', self.taste)
            with self.assertRaises(ValueError):
                session.run(source, target/'injection', {'body_shape': 'pear'})
        finally:
            for t, base in zip(temps, (HERE, OLD_HERE, flexible.HERE)):
                self.assertTrue(Path(t.name).resolve().is_relative_to(base.resolve()))
                t.cleanup()


if __name__ == '__main__':
    unittest.main()
