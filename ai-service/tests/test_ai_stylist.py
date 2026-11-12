"""Integration contracts, using synthetic geometry ONLY as unit fixtures.

Recommendation assertions use the existing read-only H&M catalog. No human
classification accuracy or silhouette regression accuracy is measured here.
"""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from experiments.ai_stylist_v1.pipeline import (
    HERE, StylistSession, preference_request, recommendation_handoff,
)
from experiments.ai_stylist_v1.report import write_batch_report
from experiments.recommendation_v1.catalog import ROOT
from experiments.recommendation_v1.engine import RecommendationEngine, SHAPES
from experiments.rgb_shape_flexible_v1 import pipeline as flexible
from body_outline_fixtures import outline_fixture


class StylistTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = RecommendationEngine()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=HERE, prefix='_unit_')
        self.old_temp = tempfile.TemporaryDirectory(dir=flexible.HERE, prefix='_stylist_unit_')
        self.base, self.old_base = Path(self.temp.name), Path(self.old_temp.name)
        self.image, self.pose, self.seg = outline_fixture()
        self.source = self.base/'input.png'
        self.image.save(self.source)
        self.analyzer = SimpleNamespace(pose_detector=SimpleNamespace(analyze=Mock(return_value=self.pose)),
                                        segmenter=SimpleNamespace(segment=Mock(return_value=self.seg)))
        self.rgb_predict = Mock(return_value={'scores': dict(zip(SHAPES, [.8, .05, .05, .05, .05])),
                                             'model': {'fixture': True}})
        self.rgb_factory = Mock(return_value=SimpleNamespace(predict=self.rgb_predict))
        self.ratio_factory = Mock(side_effect=AssertionError('Do not bypass the original ratio gate'))
        self.session = StylistSession(self.engine, self.analyzer, self.rgb_factory, self.ratio_factory)
        self.taste = {'preferences': {'product_types': ['T-shirt'], 'colours': ['White'], 'patterns': ['Solid']},
                      'filters': {'audiences': ['Ladieswear', 'Divided']}}

    def tearDown(self):
        for temp, allowed in [(self.temp, HERE), (self.old_temp, flexible.HERE)]:
            self.assertTrue(Path(temp.name).resolve().is_relative_to(allowed.resolve()))
            temp.cleanup()

    def run_case(self, taste=None, name='out'):
        return self.session.run(self.source, self.base/name, taste, legacy_folder=self.old_base/name)

    def assert_fallback(self, result):
        self.assertEqual(result['recommendation_handoff']['effective_shape'], 'unknown')
        self.assertEqual(result['recommendation_handoff']['mode'], 'preferences_only')
        self.assertEqual(result['recommendations']['returned_count'], 10)
        self.assertEqual(result['recommendations']['body_shape_policy']['effective_budget'], 0)
        for p in result['recommendations']['items']:
            self.assertEqual(p['score_breakdown']['shape_points'], 0)
            self.assertFalse(any(r['code'].startswith('shape_rule_') for r in p['reasons']))

    def test_full_body_reuses_existing_models_and_real_catalog(self):
        r = self.run_case(self.taste)
        self.assertEqual(r['image_processing']['status'], 'research_rgb_candidate')
        self.assertEqual(r['body_shape']['research_candidate'], 'apple')
        self.assert_fallback(r)
        self.analyzer.pose_detector.analyze.assert_called_once()
        self.analyzer.segmenter.segment.assert_called_once()
        self.rgb_predict.assert_called_once()
        self.ratio_factory.assert_not_called()
        self.assertTrue((self.base/'out/index.html').is_file())
        self.assertTrue((self.old_base/'out/result.json').is_file())
        self.assertFalse(r['testA_testB_used'])

    def test_no_person_still_recommends_from_tastes(self):
        self.pose['persons'] = []
        self.pose['person_count'] = 0
        self.seg['instances'] = []
        r = self.run_case(self.taste)
        self.assertEqual(r['image_processing']['status'], 'input_rejected')
        self.assert_fallback(r)
        self.rgb_factory.assert_not_called()

    def test_multiple_people_do_not_choose_a_primary_subject(self):
        self.pose['persons'].append(deepcopy(self.pose['persons'][0]))
        self.pose['person_count'] = 2
        self.seg['instances'].append(deepcopy(self.seg['instances'][0]))
        r = self.run_case(self.taste)
        self.assertEqual(r['image_processing']['status'], 'input_rejected')
        self.assert_fallback(r)
        self.rgb_factory.assert_not_called()

    def test_ambiguous_prediction_never_uses_tentative_top_class(self):
        self.rgb_predict.return_value['scores'] = dict(zip(SHAPES, [.3, .25, .2, .15, .1]))
        r = self.run_case(self.taste)
        self.assertEqual(r['image_processing']['status'], 'processed_unknown')
        self.assertEqual(r['body_shape']['legacy_final']['tentative_rgb_top_class'], 'apple')
        self.assertIsNone(r['body_shape']['research_candidate'])
        self.assert_fallback(r)

    def test_high_softmax_and_suitable_is_still_unverified(self):
        check = {'status': 'suitable', 'reasons': [], 'regions': {}}
        with patch('experiments.ai_stylist_v1.pipeline.analyze_observability', return_value=check):
            r = self.run_case(self.taste)
        self.assertEqual(r['body_shape']['publication']['research_candidate'], 'apple')
        self.assertFalse(r['body_shape']['trusted'])
        self.assert_fallback(r)

    def test_uncertain_observability_keeps_rgb_debug_only(self):
        check = {'status': 'uncertain', 'reasons': [{'code': 'arm_shared_contour'}], 'regions': {}}
        with patch('experiments.ai_stylist_v1.pipeline.analyze_observability', return_value=check):
            r = self.run_case(self.taste)
        self.assertEqual(r['body_shape']['research_candidate'], 'apple')
        self.assertIsNone(r['body_shape']['publication']['research_candidate'])
        self.assert_fallback(r)

    def test_no_preferences_returns_neutral_top10_without_shape_bonus(self):
        r = self.run_case()
        self.assert_fallback(r)
        self.assertTrue(all(p['ranking_score'] == 0 for p in r['recommendations']['items']))

    def test_invalid_image_reports_input_error_without_loading_yolo(self):
        self.source.write_bytes(b'not an image')
        r = self.run_case(self.taste)
        self.assertEqual(r['image_processing']['status'], 'input_error')
        self.assert_fallback(r)
        self.analyzer.pose_detector.analyze.assert_not_called()

    def test_missing_image_still_returns_preferences(self):
        r = self.session.run(self.base/'missing.jpg', self.base/'out', self.taste)
        self.assertEqual(r['image_processing']['status'], 'input_error')
        self.assertIsNone(r['source_sha256'])
        self.assert_fallback(r)

    def test_model_failure_is_not_disguised_as_bad_input(self):
        self.rgb_predict.side_effect = RuntimeError('unit fixture model failure')
        with self.assertRaisesRegex(RuntimeError, 'model failure'):
            self.run_case(self.taste)
        self.assertFalse((self.base/'out/result.json').exists())

    def test_preferences_cannot_override_shape_or_trust(self):
        for key in ('body_shape', 'body_shape_source', 'body_shape_confidence', 'body_observability', 'trusted', 'top_k'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                preference_request(dict(self.taste, **{key: 'pear'}))
        self.assertFalse((self.base/'out').exists())

    def test_invalid_nested_preference_fails_before_inference(self):
        with self.assertRaises(ValueError):
            self.run_case({'preferences': {'colours': ['not_a_catalog_colour']}})
        self.analyzer.pose_detector.analyze.assert_not_called()
        self.assertFalse((self.base/'out').exists())

    def test_strict_filters_are_not_relaxed_to_fill_ten(self):
        taste = {'filters': {'product_types': ['T-shirt'], 'exclude_product_types': ['T-shirt']}}
        r = self.run_case(taste)
        self.assertEqual(r['recommendations']['returned_count'], 0)
        self.assertEqual(r['status'], 'completed_with_insufficient_matches')

    def test_outputs_do_not_overwrite_existing_files(self):
        folder = self.base/'out'
        folder.mkdir()
        (folder/'marker.txt').write_text('keep', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'overwrite'):
            self.run_case(self.taste)
        self.assertEqual((folder/'marker.txt').read_text(), 'keep')
        self.analyzer.pose_detector.analyze.assert_not_called()

    def test_original_datasets_are_never_used(self):
        with self.assertRaisesRegex(ValueError, 'heldouts'):
            self.session.run(ROOT/'datasets/testA.jpg', self.base/'out', self.taste)
        self.analyzer.pose_detector.analyze.assert_not_called()

    def test_products_match_csv_and_embedding_rows_without_invented_assets(self):
        r = self.run_case(self.taste)
        for p in r['recommendations']['items']:
            i = self.engine.catalog.lookup[p['product_id']]
            original = self.engine.catalog.rows[i]
            self.assertEqual(p['catalog_row'], i)
            self.assertEqual(p['embedding_row'], i)
            self.assertEqual(p['name'], original['prod_name'])
            self.assertFalse({'price', 'image_url', 'stock'} & p.keys())

    def test_saves_serializable_html_and_batch_summary(self):
        self.rgb_predict.return_value['model']['note'] = '<script>unsafe</script>'
        r = self.run_case(self.taste)
        html = (self.base/'out/index.html').read_text(encoding='utf-8')
        self.assertIn('&lt;script&gt;unsafe&lt;/script&gt;', html)
        self.assertNotIn('<script>unsafe</script>', html)
        summary = write_batch_report([{'name': 'fixture', 'folder': str(self.base/'out'), 'result': r}], self.base)
        self.assertEqual(summary['recommendations'], 10)
        data = json.loads((self.base/'results.json').read_text(encoding='utf-8'))
        self.assertFalse(data['summary']['accuracy_computed'])

    def test_models_are_cached_across_inputs(self):
        self.run_case(self.taste, 'a')
        self.run_case(self.taste, 'b')
        self.rgb_factory.assert_called_once()
        self.assertEqual(self.analyzer.pose_detector.analyze.call_count, 2)
        self.assertEqual(self.analyzer.segmenter.segment.call_count, 2)

    def test_handoff_contract_supports_only_consistent_trusted_publication(self):
        # Simulated future validated publication, never generated by today's models.
        for label in SHAPES:
            final = {'status': 'research_rgb_candidate', 'label': label, 'uncalibrated_softmax': .8}
            public = {'label': label, 'trusted': True}
            bridge = recommendation_handoff(final, public, {'status': 'suitable'})
            self.assertEqual(bridge['effective_shape'], label)
            self.assertEqual(bridge['request_fields']['body_shape_source'], 'predicted')
            self.assertTrue(bridge['shape_rules_enabled'])
            public['trusted'] = False
            self.assertEqual(recommendation_handoff(final, public, {'status': 'suitable'})['effective_shape'], 'unknown')
        final['label'] = 'apple'
        self.assertFalse(recommendation_handoff(final, {'label': 'pear', 'trusted': True},
                                               {'status': 'suitable'})['shape_rules_enabled'])


if __name__ == '__main__':
    unittest.main()
