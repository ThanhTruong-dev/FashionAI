"""Synthetic control-flow/geometry tests; not human observability ground truth."""
import copy
import inspect
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image
import torch

from body_outline_fixtures import outline_fixture
from app.services.body_measurement import OutlineRules
from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from experiments.body_observability_v1.checker import HERE, analyze_observability, publication
from experiments.body_observability_v1 import runner


class ObservabilityTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(4)
        self.image, self.pose, self.seg = outline_fixture()

    def check(self):
        return analyze_observability(self.image, self.pose, self.seg)

    def near_arm(self):
        mask = self.seg['instances'][0]['mask']
        mask[150:331, 157:159] = True
        mask[150:331, 159] = False  # Observed background separates torso and arm.
        points = self.pose['persons'][0]['keypoints']
        points[8].update(x=158., y=225.)
        points[10].update(x=158., y=330.)

    def test_clear_contour_is_provisionally_suitable_not_verified_anatomy(self):
        r = self.check()
        self.assertEqual(r['status'], 'suitable', r['reasons'])
        self.assertEqual(len(r['regions']), 3)
        self.assertEqual(r['clothing_fit'], 'not_inferred')
        self.assertFalse(r['trusted_body_shape'])

    def test_near_arm_with_observed_background_gap_is_not_invalid(self):
        self.near_arm()
        r = self.check()
        self.assertEqual(r['status'], 'suitable', r['reasons'])
        self.assertEqual(r['regions']['waist_proxy']['arm_relationship'], 'near_or_down_with_observed_background_gap')

    def test_shared_arm_contour_is_uncertain_not_loose_or_unsuitable(self):
        self.near_arm()
        self.seg['instances'][0]['mask'][226:248, 159] = True
        r = self.check()
        self.assertEqual(r['status'], 'uncertain')
        self.assertIn('arm_shared_contour', r['regions']['waist_proxy']['reasons'])
        self.assertEqual(r['clothing_fit'], 'not_inferred')

    def test_forearm_across_waist_is_flagged_without_reconstructing_contour(self):
        points = self.pose['persons'][0]['keypoints']
        points[8].update(x=120., y=230.)
        points[10].update(x=230., y=245.)
        r = self.check()
        self.assertEqual(r['status'], 'uncertain')
        self.assertTrue(any(e['code'] == 'arm_projected_over_torso' for e in r['reasons']))
        self.assertFalse(r['hidden_contour_reconstructed'])

    def test_occlusion_between_bands_is_not_missed(self):
        # A forearm crosses the chest BETWEEN the shoulder and waist proxy bands.
        # Reuse the existing full-torso occlusion evidence; do not tune a new band.
        points = self.pose['persons'][0]['keypoints']
        points[8].update(x=110., y=180.)
        points[10].update(x=230., y=210.)
        r = self.check()
        self.assertEqual(r['status'], 'uncertain')
        self.assertTrue(any(x['code'] == 'arms_occlude_torso' for x in r['reasons']))

    def test_broad_envelope_is_ambiguous_not_a_loose_clothing_label(self):
        self.seg['instances'][0]['mask'][225:248, 65:335] = True
        r = self.check()
        self.assertEqual(r['status'], 'uncertain')
        self.assertIn('outline_extent_ambiguous', r['regions']['waist_proxy']['reasons'])
        self.assertEqual(r['clothing_fit'], 'not_inferred')

    def test_no_required_hourglass_indentation_or_outfit_type_input(self):
        self.assertEqual(list(inspect.signature(analyze_observability).parameters), ['image', 'pose', 'segmentation'])
        self.assertEqual(self.check()['status'], 'suitable')

    def test_missing_wrist_makes_uncertain_not_unoccluded(self):
        self.pose['persons'][0]['keypoints'][9]['reliable'] = False
        r = self.check()
        self.assertEqual(r['status'], 'uncertain')
        self.assertTrue(any(e['code'] == 'arm_visibility_unconfirmed' for e in r['reasons']))

    def test_missing_mask_is_uncertain(self):
        self.seg['instances'][0]['mask'] = None
        self.assertEqual(self.check()['status'], 'uncertain')

    def test_bad_mask_shape_is_uncertain(self):
        self.seg['instances'][0]['mask'] = np.ones((10, 10), dtype=bool)
        self.assertEqual(self.check()['status'], 'uncertain')

    def test_no_person_and_multiple_people_are_unsuitable(self):
        original = copy.deepcopy(self.pose['persons'][0])
        for count in (0, 2):
            with self.subTest(count=count):
                self.pose.update(persons=[copy.deepcopy(original) for _ in range(count)], person_count=count)
                self.assertEqual(self.check()['status'], 'unsuitable')

    def test_missing_lower_body_is_unsuitable(self):
        for i in (13, 14, 15, 16):
            self.pose['persons'][0]['keypoints'][i]['reliable'] = False
        self.assertEqual(self.check()['status'], 'unsuitable')

    def test_visual_detail_missing_is_unsuitable(self):
        self.image = Image.new('RGB', self.image.size, 'gray')
        self.assertEqual(self.check()['status'], 'unsuitable')

    def test_mask_hole_does_not_get_suitable(self):
        self.seg['instances'][0]['mask'][225:248, 195:205] = False
        r = self.check()
        self.assertEqual(r['status'], 'uncertain')
        self.assertIn('mask_center_missing', r['regions']['waist_proxy']['reasons'])

    def test_no_mutation_of_mask_or_keypoints(self):
        a = self.seg['instances'][0]['mask'].copy()
        p = copy.deepcopy(self.pose)
        self.check()
        self.assertTrue(np.array_equal(a, self.seg['instances'][0]['mask']))
        self.assertEqual(p, self.pose)

    def test_uncertain_or_unsuitable_never_publishes_even_high_rgb_score(self):
        for state in ('unsuitable', 'uncertain'):
            for score in (.61, .99999):
                debug = {'previous_final': {'status': 'research_rgb_candidate', 'label': 'apple', 'uncalibrated_softmax': score}}
                result = publication({'status': state}, debug)
                self.assertEqual(result['label'], 'unknown')
                self.assertIsNone(result['research_candidate'])
                self.assertFalse(result['trusted'])

    def test_suitable_still_does_not_claim_trusted_shape_or_sixth_class(self):
        debug = {'previous_final': {'status': 'research_rgb_candidate', 'label': 'rectangle'}}
        result = publication({'status': 'suitable'}, debug)
        self.assertEqual(result['research_candidate'], 'rectangle')
        self.assertEqual(result['label'], 'unknown')
        self.assertFalse(result['trusted'])

    def test_existing_numeric_rules_are_reused(self):
        r = self.check()
        self.assertEqual(r['numeric_rules']['waist_torso_fraction'], OutlineRules().waist_torso_fraction)
        self.assertEqual(r['numeric_rules']['maximum_outline_to_shoulder_joint_span'], OutlineRules().maximum_outline_to_shoulder_joint_span)
        json.dumps(r, allow_nan=False)

    def test_batch_plumbing_saves_mask_debug_and_never_loads_classifier_by_default(self):
        temporary = TemporaryDirectory(prefix='unit_fixture_', dir=HERE)
        root = Path(temporary.name).resolve()
        try:
            source = root/'SYNTHETIC_SOFTWARE_TEST_ONLY.png'
            self.image.save(source)
            analyzer = BodyOutlineAnalyzer(Mock(analyze=Mock(return_value=self.pose)), Mock(segment=Mock(return_value=self.seg)))
            with patch.object(runner, 'saved_debug_index', return_value={}), patch.object(runner, 'RGBShapePredictor', side_effect=AssertionError('No model needed for checker')):
                summary, folder = runner.run_batch([source], analyzer=analyzer, output_root=root)
            self.assertEqual(summary['observability_counts']['suitable'], 1)
            self.assertEqual(summary['mobilenet_invoked'], 0)
            r = json.loads((folder/'results.json').read_text(encoding='utf-8'))[0]
            self.assertIsNone(r['debug_rgb'])
            self.assertEqual(r['shape_result']['label'], 'unknown')
            self.assertTrue((Path(r['output_folder'])/'mask_debug.png').is_file())
            analyzer.pose_detector.analyze.assert_called_once()
            analyzer.segmenter.segment.assert_called_once()
        finally:
            self.assertTrue(root.is_relative_to(HERE.resolve()))
            temporary.cleanup()

    def test_outputs_cannot_touch_original_dataset_or_old_experiment(self):
        for path in ('datasets/bodym_full_v1', 'experiments/rgb_shape_flexible_v1', 'models'):
            with self.assertRaises(ValueError):
                runner.run_batch([], output_root=runner.SERVICE_ROOT/path)


if __name__ == '__main__':
    unittest.main(verbosity=2)
