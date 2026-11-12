"""Synthetic routing checks, NOT evidence of accuracy on real people/poses."""
import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image
import torch

from body_outline_fixtures import outline_fixture
from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from experiments.rgb_shape_flexible_v1 import pipeline as p
from experiments.rgb_shape_flexible_v1.policy import assess_rgb, decide_shape
from experiments.rgb_shape_flexible_v1.report import write_report
from training.body_shape_baseline.pipeline import image_transform


def prediction():
    return {'scores': {'apple': .8, 'pear': .05, 'hourglass': .05, 'rectangle': .05, 'inverted_triangle': .05}}


class FlexibleRGBTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(4)
        self.image, self.pose, self.seg = outline_fixture()
        self.temp = TemporaryDirectory(prefix='unit_fixture_', dir=p.HERE)
        self.root = Path(self.temp.name).resolve()
        self.source = self.root/'SYNTHETIC_NOT_real_human.png'
        self.image.save(self.source)

    def tearDown(self):
        self.assertTrue(self.root.is_relative_to(p.HERE.resolve()))
        self.temp.cleanup()

    def analyzer(self):
        return BodyOutlineAnalyzer(Mock(analyze=Mock(return_value=self.pose)), Mock(segment=Mock(return_value=self.seg)))

    def run_case(self, **kw):
        rgb = Mock(predict=Mock(return_value=prediction()))
        ratio = Mock(predict=Mock(return_value={'ratios': {'waist_hip': .8, 'chest_hip': .95}, 'intervals': None}))
        r = p.run_image(self.source, self.root/'result', analyzer=self.analyzer(),
                        rgb_factory=lambda: rgb, ratio_factory=lambda: ratio, **kw)
        return r, rgb, ratio

    def test_hands_down_close_hands_on_hips_lean_crossed_legs_do_not_gate_rgb(self):
        # Deliberately synthetic keypoint changes. Tests admission only, not human pose recognition.
        cases = {
            'hands_down': {7: (260, 240), 9: (260, 360), 8: (140, 240), 10: (140, 360)},
            'arms_close': {7: (250, 240), 9: (245, 350), 8: (150, 240), 10: (155, 350)},
            'hands_on_hips': {7: (300, 230), 9: (235, 290), 8: (100, 230), 10: (165, 290)},
            'forearms_across_waist': {7: (280, 230), 9: (170, 245), 8: (120, 230), 10: (230, 245)},
            'slight_lean': {5: (265, 145), 6: (165, 135), 11: (235, 305), 12: (165, 295)},
            'crossed_legs': {13: (185, 440), 14: (215, 440), 15: (170, 590), 16: (230, 590)},
        }
        for name, positions in cases.items():
            with self.subTest(pose=name):
                pose = copy.deepcopy(self.pose)
                for i, (x, y) in positions.items():
                    pose['persons'][0]['keypoints'][i].update(x=x, y=y)
                quality = assess_rgb(self.image, pose, self.seg)
                self.assertTrue(quality['eligible'], quality)

    def test_arm_touch_failure_skips_ratio_but_runs_rgb(self):
        # Replicate the existing core regression fixture: arm joined to central run.
        points = self.pose['persons'][0]['keypoints']
        points[8].update(x=157., y=226.)
        points[10].update(x=157., y=248.)
        self.seg['instances'][0]['mask'][226:249, 155:160] = True
        r, rgb, ratio = self.run_case(view='front', clothing='fitted')
        self.assertTrue(r['rgb_invoked'])
        rgb.predict.assert_called_once()
        ratio.predict.assert_not_called()
        self.assertIn('arms_touch_analysis_band', r['ratio_analysis']['skip_reasons'])
        self.assertFalse(r['old_pipeline_comparison']['would_run_mobilenet'])
        self.assertEqual(r['final']['status'], 'research_rgb_candidate')

    def test_unknown_view_clothing_do_not_block_rgb_or_force_ratio(self):
        r, rgb, ratio = self.run_case()
        rgb.predict.assert_called_once()
        ratio.predict.assert_not_called()
        self.assertIn('view_unconfirmed', r['ratio_analysis']['skip_reasons'])
        self.assertEqual(r['declarations']['view'], 'unknown')

    def test_trusted_outline_runs_both_without_score_fusion(self):
        r, rgb, ratio = self.run_case(view='front', clothing='fitted')
        self.assertTrue(r['ratio_analysis']['silhouette_fed_to_model'])
        rgb.predict.assert_called_once()
        ratio.predict.assert_called_once()
        self.assertEqual(r['final'], decide_shape(r['rgb_quality'], prediction()))
        self.assertFalse(r['final']['ratios_used_to_decide'])
        self.assertFalse(r['score_fusion'])

    def test_low_softmax_is_unknown(self):
        quality = assess_rgb(self.image, self.pose, self.seg)
        rgb = {'scores': {'apple': .3, 'pear': .25, 'hourglass': .2, 'rectangle': .15, 'inverted_triangle': .1}}
        f = decide_shape(quality, rgb)
        self.assertEqual(f['label'], 'unknown')
        self.assertIn('ambiguous_rgb_softmax', f['reasons'])

    def test_loose_clothes_high_confidence_stays_unknown_but_rgb_runs(self):
        r, rgb, ratio = self.run_case(clothing='loose')
        rgb.predict.assert_called_once()
        ratio.predict.assert_not_called()
        self.assertEqual(r['final']['label'], 'unknown')
        self.assertIn('loose_clothing_hides_shape', r['final']['reasons'])
        self.assertGreater(r['final']['uncalibrated_softmax'], .6)

    def test_missing_feet_or_wrists_not_rgb_rejection(self):
        for i in (9, 10, 15, 16):
            self.pose['persons'][0]['keypoints'][i]['reliable'] = False
        self.pose['status'] = 'insufficient_keypoints'
        r, rgb, ratio = self.run_case(view='front', clothing='fitted')
        rgb.predict.assert_called_once()
        ratio.predict.assert_not_called()
        self.assertIn('pose_not_ready', r['ratio_analysis']['skip_reasons'])

    def test_no_person_and_multiple_people_reject_whole_image(self):
        for count in (0, 2):
            with self.subTest(count=count):
                pose = copy.deepcopy(self.pose)
                pose['persons'] = [copy.deepcopy(self.pose['persons'][0]) for _ in range(count)]
                pose['person_count'] = count
                q = assess_rgb(self.image, pose, self.seg)
                self.assertFalse(q['eligible'])
                self.assertEqual(decide_shape(q, None)['status'], 'input_rejected')

    def test_multiple_segmentation_people_also_reject(self):
        self.seg['instances'].append(copy.deepcopy(self.seg['instances'][0]))
        self.assertFalse(assess_rgb(self.image, self.pose, self.seg)['eligible'])

    def test_upper_body_only_rejects(self):
        for i in (13, 14, 15, 16):
            self.pose['persons'][0]['keypoints'][i]['reliable'] = False
        r, rgb, ratio = self.run_case()
        rgb.predict.assert_not_called()
        ratio.predict.assert_not_called()
        self.assertIn('insufficient_lower_body_evidence', r['final']['reasons'])

    def test_severe_declared_occlusion_rejects(self):
        r, rgb, ratio = self.run_case(occlusion='severe')
        self.assertEqual(r['final']['status'], 'input_rejected')
        rgb.predict.assert_not_called()
        ratio.predict.assert_not_called()

    def test_unconfirmed_partial_torso_runs_but_abstains(self):
        self.pose['persons'][0]['keypoints'][5]['reliable'] = False
        q = assess_rgb(self.image, self.pose, self.seg)
        self.assertTrue(q['eligible'])
        self.assertEqual(decide_shape(q, prediction())['label'], 'unknown')

    def test_unusable_visual_quality_rejects(self):
        q = assess_rgb(Image.new('RGB', self.image.size, 'black'), self.pose, self.seg)
        self.assertFalse(q['eligible'])
        self.assertIn('severe_blur_or_no_visual_detail', q['rejection_reasons'])

    def test_missing_segmentation_does_not_block_rgb(self):
        self.seg['instances'] = []
        r, rgb, ratio = self.run_case()
        rgb.predict.assert_called_once()
        ratio.predict.assert_not_called()
        self.assertFalse(r['ratio_analysis']['silhouette_created'])

    def test_invalid_mask_does_not_block_rgb_or_invoke_ratios(self):
        self.seg['instances'][0]['mask'] = np.ones((10, 10), dtype=bool)
        r, rgb, ratio = self.run_case(view='front', clothing='fitted')
        rgb.predict.assert_called_once()
        ratio.predict.assert_not_called()
        self.assertFalse(r['ratio_analysis']['silhouette_created'])
        self.assertIn('segmentation_mask_invalid', r['ratio_analysis']['skip_reasons'])

    def test_real_both_models_on_fixture_is_plumbing_only(self):
        # Actual checkpoints, synthetic image: confirms execution only, no accuracy claim.
        r = p.run_image(self.source, self.root/'real_models', analyzer=self.analyzer(),
                        view='front', clothing='fitted')
        self.assertTrue(r['rgb_invoked'])
        self.assertTrue(r['ratio_analysis']['silhouette_fed_to_model'])
        self.assertEqual(set(r['ratio_analysis']['prediction']['ratios']), {'waist_hip', 'chest_hip'})
        self.assertFalse(r['ratio_analysis']['prediction']['intervals']['coverage_guaranteed_for_rgb'])
        self.assertEqual(r['final'], decide_shape(r['rgb_quality'], r['rgb_prediction']))

    def test_pose_and_segmentation_called_only_once_each(self):
        analyzer = self.analyzer()
        p.run_image(self.source, self.root/'result', analyzer=analyzer,
                    rgb_factory=lambda: Mock(predict=Mock(return_value=prediction())))
        analyzer.pose_detector.analyze.assert_called_once()
        analyzer.segmenter.segment.assert_called_once()

    def test_report_marks_candidate_only_silhouette_not_fed(self):
        r, _, _ = self.run_case()
        summary = write_report([r], self.root)
        self.assertEqual(summary['rgb_processed'], 1)
        self.assertEqual(summary['additional_rgb_processed_when_old_ratio_rejected'], 1)
        self.assertEqual(summary['mobilenet_processed'], 0)
        html = (self.root/'index.html').read_text(encoding='utf-8')
        self.assertIn('chỉ xem, chưa đưa vào model', html)
        self.assertIn('Softmax RGB chưa hiệu chỉnh', html)
        self.assertIn('không phải độ chính xác', html)

    def test_outputs_cannot_escape_ai_service_and_never_overwrite(self):
        with self.assertRaisesRegex(ValueError, 'under ai-service'):
            p.run_image(self.source, p.SERVICE_ROOT.parent/'must_not_create')
        with self.assertRaisesRegex(ValueError, 'no overwrite'):
            p.run_image(self.source, self.root)
        for relative in ('datasets/bodym_full_v1', 'models/body_shape_baseline', 'experiments/rgb_bodym_v1'):
            with self.assertRaisesRegex(ValueError, 'only this experiment'):
                p.new_run(p.SERVICE_ROOT/relative)

    def test_real_rgb_checkpoint_exact_transform_and_forward(self):
        predictor = p.RGBShapePredictor()
        expected = image_transform(predictor.config, training=False)(self.image)
        self.assertTrue(torch.equal(predictor.transform(self.image), expected))
        result = predictor.predict(self.image, self.root)
        self.assertEqual(list(result['scores']), list(p.CLASSES))
        self.assertAlmostEqual(sum(result['scores'].values()), 1, places=5)
        self.assertFalse(result['model']['confidence_calibrated'])
        self.assertTrue(all(not v.requires_grad for v in predictor.model.parameters()))

    def test_wrong_checkpoint_identity_is_fatal(self):
        with patch.object(p, 'digest', return_value='changed-checkpoint'):
            with self.assertRaisesRegex(ValueError, 'sealed model'):
                p.RGBShapePredictor()

    def test_invalid_softmax_does_not_make_label(self):
        q = assess_rgb(self.image, self.pose, self.seg)
        rgb = prediction()
        rgb['scores']['apple'] = float('nan')
        with self.assertRaises(ValueError):
            decide_shape(q, rgb)


if __name__ == '__main__':
    unittest.main(verbosity=2)
