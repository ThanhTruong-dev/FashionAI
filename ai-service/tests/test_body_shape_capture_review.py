"""Review propagation and decision semantics, NOT human-shape accuracy.

Synthetic geometry is used only to exercise the REAL v2->v1->RGB orchestration.
The saved models/dataset are never modified or trained.
"""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from body_outline_fixtures import outline_fixture
from experiments.ai_stylist_v1.pipeline import HERE as OLD_HERE, StylistSession
from experiments.ai_stylist_v2.capture_review import validate_capture_review
from experiments.ai_stylist_v2.classification import HERE, POLICY, reference_prediction
from experiments.ai_stylist_v2.pipeline import ReferenceStylistSession
from experiments.recommendation_v1.engine import RecommendationEngine, SHAPES
from experiments.rgb_bodym_v1.pipeline import digest
from experiments.rgb_shape_flexible_v1 import pipeline as flexible


class CaptureFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = RecommendationEngine()

    def setUp(self):
        self.temps = [tempfile.TemporaryDirectory(dir=p, prefix='_capture_unit_')
                      for p in (HERE, OLD_HERE, flexible.HERE)]
        self.base, self.old, self.rgb = (Path(t.name) for t in self.temps)
        image, self.pose, self.seg = outline_fixture()
        self.source = self.base/'input.png'
        image.save(self.source)
        self.predict = Mock(return_value={'scores': dict(zip(SHAPES, [.9, .025, .025, .025, .025]))})
        self.rgb_factory = Mock(return_value=SimpleNamespace(predict=self.predict))
        self.ratio_factory = Mock(return_value=SimpleNamespace(predict=Mock(return_value={'unit_fixture_only': True})))
        self.analyzer = SimpleNamespace(pose_detector=SimpleNamespace(analyze=Mock(return_value=self.pose)),
                                        segmenter=SimpleNamespace(segment=Mock(return_value=self.seg)))
        self.legacy = StylistSession(self.engine, self.analyzer, self.rgb_factory, self.ratio_factory)
        self.session = ReferenceStylistSession(self.legacy)
        self.review = {'sha256': digest(self.source), 'review_status': 'reviewed', 'reviewer': 'unit_test_observer',
                       'view': 'front', 'clothing': 'fitted', 'occlusion': 'none_or_minor',
                       'shape_visibility': 'visible', 'notes': 'Synthetic control-flow fixture, not a human label.'}

    def tearDown(self):
        for temp, allowed in zip(self.temps, (HERE, OLD_HERE, flexible.HERE)):
            self.assertTrue(Path(temp.name).resolve().is_relative_to(allowed.resolve()))
            temp.cleanup()

    def run_case(self, review=None):
        return self.session.run(self.source, self.base/'result', {}, legacy_folder=self.old/'result',
                                rgb_trace_folder=self.rgb/'result', capture_review=review)

    def test_default_call_keeps_unknown_capture_and_original_scores(self):
        r = self.run_case()
        self.assertIsNone(r['capture_review'])
        self.assertEqual(r['predicted_shape'], 'apple')
        self.assertEqual(r['confidence'], .9)
        trace = json.loads((self.rgb/'result/result.json').read_text(encoding='utf-8'))
        self.assertEqual(trace['declarations']['view'], 'unknown')
        self.assertEqual(trace['declarations']['clothing'], 'unknown')
        self.assertEqual(r['quality_distinction']['shape_information']['visibility'], 'unknown')
        self.assertFalse(r['classification']['shape_verified'])

    def test_review_is_passed_through_real_v2_v1_flexible_flow(self):
        r = self.run_case(self.review)
        trace = json.loads((self.rgb/'result/result.json').read_text(encoding='utf-8'))
        self.assertEqual(trace['declarations']['view'], 'front')
        self.assertEqual(trace['declarations']['clothing'], 'fitted')
        self.assertEqual(trace['declarations']['occlusion'], 'none_or_minor')
        old = json.loads((self.old/'result/result.json').read_text(encoding='utf-8'))
        self.assertEqual(old['capture_review']['sha256'], digest(self.source))
        self.assertEqual(r['capture_review']['reviewer'], 'unit_test_observer')
        self.assertEqual(r['classification']['shape_information']['visibility'], 'visible')
        self.assertFalse(r['classification']['shape_information']['anatomical_shape_verified'])
        self.analyzer.pose_detector.analyze.assert_called_once()
        self.analyzer.segmenter.segment.assert_called_once()

    def test_evaluation_template_provenance_is_accepted_without_affecting_prediction(self):
        review = dict(self.review, pose_detail='hands_on_hips', registry_image_id='',
                      subject_id='', independence_review_status='pending')
        r = self.run_case(review)
        self.assertEqual(r['predicted_shape'], 'apple')
        self.assertEqual(r['confidence'], .9)
        self.assertEqual(r['capture_review']['pose_detail'], 'hands_on_hips')
        self.assertFalse(r['classification']['shape_verified'])

    def test_broad_loose_declaration_does_not_mean_insufficient_rgb_information(self):
        review = dict(self.review, clothing='loose', shape_visibility='unknown')
        r = self.run_case(review)
        self.assertEqual(r['predicted_shape'], 'apple')
        self.assertEqual(r['reliability_level'], 'low')
        self.assertEqual(r['image_processing']['reasons'], [])
        self.assertTrue(r['quality_distinction']['rgb_processing_eligible'])
        self.assertEqual(r['classification']['shape_information']['visibility'], 'unknown')
        self.assertIn('reviewed_loose_clothing_not_proof_of_hidden_shape', r['warnings'])
        self.assertIn('loose_clothing', r['ratio_analysis']['skip_reasons'])
        self.ratio_factory.assert_not_called()
        self.assertGreater(r['recommendations']['body_shape_policy']['effective_budget'], 0)

    def test_reviewed_insufficient_visibility_keeps_debug_but_recommends_unknown(self):
        r = self.run_case(dict(self.review, clothing='loose', shape_visibility='insufficient'))
        self.assertEqual(r['predicted_shape'], 'unknown')
        self.assertEqual(r['image_processing']['status'], 'processed_unknown')
        self.assertEqual(r['image_processing']['reasons'], ['reviewed_shape_information_insufficient'])
        self.assertTrue(r['image_processing']['rgb_invoked'])
        self.assertEqual(r['classification']['top1_debug'], 'apple')
        self.assertEqual(r['confidence'], .9)
        self.assertEqual(r['recommendations']['body_shape_policy']['effective_budget'], 0)
        self.assertEqual(r['recommendation_handoff']['mode'], 'preferences_only')
        self.ratio_factory.assert_not_called()

    def test_partial_visibility_warns_and_caps_without_hiding_prediction(self):
        r = self.run_case(dict(self.review, shape_visibility='partial'))
        self.assertEqual(r['predicted_shape'], 'apple')
        self.assertEqual(r['reliability_level'], 'low')
        self.assertIn('reviewed_shape_visibility_partial', r['warnings'])

    def test_reviewed_severe_occlusion_uses_existing_rgb_rejection_gate(self):
        r = self.run_case(dict(self.review, occlusion='severe', shape_visibility='insufficient'))
        self.assertEqual(r['predicted_shape'], 'unknown')
        self.assertEqual(r['image_processing']['status'], 'input_rejected')
        self.assertIn('declared_severe_occlusion', r['image_processing']['reasons'])
        self.assertFalse(r['image_processing']['rgb_invoked'])
        self.rgb_factory.assert_not_called()
        self.ratio_factory.assert_not_called()

    def test_bad_sha_or_anonymous_review_cannot_reach_models(self):
        for review in (dict(self.review, sha256='0'*64), dict(self.review, reviewer=' '),
                       dict(self.review, review_status='pending')):
            with self.subTest(review=review), self.assertRaises(ValueError):
                self.run_case(review)
        self.analyzer.pose_detector.analyze.assert_not_called()
        self.assertFalse((self.base/'result').exists())

    def test_v1_direct_call_also_validates_review(self):
        with self.assertRaises(ValueError):
            self.legacy.run(self.source, self.old/'result', {}, legacy_folder=self.rgb/'result',
                            capture_review=dict(self.review, sha256='0'*64))
        self.analyzer.pose_detector.analyze.assert_not_called()

    def test_reviews_cannot_contain_shape_labels_or_score_overrides(self):
        for field in ('body_shape', 'predicted_shape', 'confidence', 'reliability_level'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_capture_review(self.source, dict(self.review, **{field: 'pear'}))

    def test_visibility_decision_needs_notes_and_valid_enum(self):
        for review in (dict(self.review, notes=''), dict(self.review, shape_visibility='guessed'),
                       dict(self.review, shape_visibility='unknown', occlusion='severe', notes='')):
            with self.subTest(review=review), self.assertRaises(ValueError):
                validate_capture_review(self.source, review)

    def test_final_reasons_are_distinct_from_old_softmax_debug_flags(self):
        self.predict.return_value['scores'] = dict(zip(SHAPES, [.39, .3, .15, .1, .06]))
        r = self.run_case()
        self.assertEqual(r['image_processing']['status'], 'processed_reference')
        self.assertEqual(r['image_processing']['reasons'], [])
        self.assertIn('ambiguous_rgb_softmax', r['legacy_v1_comparison']['image_reasons_for_debug_only'])


class ReliabilityCapTests(unittest.TestCase):
    def previous(self, status='uncertain', code=None):
        return {'image_processing': {'status': 'research_rgb_candidate', 'rgb_invoked': True, 'reasons': [],
                    'quality': {'eligible': True, 'warnings': [], 'unknown_reasons': []}},
                'observability': {'status': status, 'reasons': [{'code': code}] if code else []},
                'body_shape': {'debug_prediction': {'scores': dict(zip(SHAPES, [.9, .025, .025, .025, .025]))}}}

    def test_uncertain_cap_setting_is_actually_read(self):
        with patch.dict(POLICY, {'uncertain_observability_maximum_level': 'low'}):
            self.assertEqual(reference_prediction(self.previous())['reliability_level'], 'low')

    def test_possible_occlusion_cap_setting_is_actually_read(self):
        with patch.dict(POLICY, {'possible_occlusion_maximum_level': 'medium'}):
            self.assertEqual(reference_prediction(self.previous('suitable', 'arms_occlude_torso'))['reliability_level'], 'medium')

    def test_caps_never_increase_a_weak_prediction(self):
        p = self.previous()
        p['body_shape']['debug_prediction']['scores'] = dict(zip(SHAPES, [.39, .3, .15, .1, .06]))
        with patch.dict(POLICY, {'uncertain_observability_maximum_level': 'high'}):
            self.assertEqual(reference_prediction(p)['reliability_level'], 'low')

    def test_invalid_caps_fail_explicitly(self):
        for field in ('uncertain_observability_maximum_level', 'possible_occlusion_maximum_level'):
            with patch.dict(POLICY, {field: 'verified'}), self.assertRaises(ValueError):
                reference_prediction(self.previous())


if __name__ == '__main__':
    unittest.main()
