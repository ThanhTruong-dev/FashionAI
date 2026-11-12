"""Synthetic evidence tests; not measured people, training data or RGB accuracy."""
import copy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

import numpy as np
from PIL import Image,ImageDraw
import torch

from body_outline_fixtures import outline_fixture
from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from app.services.body_measurement import estimate_visible_outline,_central_run
from experiments.rgb_arm_separation_v1.evidence import observed_gap_proposal,arm_evidence,RULES,runs
from experiments.rgb_arm_separation_v1.pipeline import EvidenceArmAnalyzer
from experiments.rgb_bodym_v1.pipeline import run_pipeline,SERVICE_ROOT,BodyMRatioPredictor


def cached_analyzer(pose,seg):
    detector,segmenter=Mock(),Mock()
    detector.analyze.return_value=pose;segmenter.segment.return_value=seg
    return EvidenceArmAnalyzer(detector,segmenter)


class ArmSeparationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(4)
        cls.real_predictor=BodyMRatioPredictor()

    def setUp(self):
        self.image,self.pose,self.seg=outline_fixture()

    def report(self):
        return estimate_visible_outline(self.pose,self.seg,self.image.size,view='front',clothing='fitted')

    def fill_segmentation_bridge(self,side='left',y=236):
        # RGB has a visible gap; only the synthetic segmentation is corrupted.
        mask=self.seg['instances'][0]['mask']
        point=self.pose['persons'][0]['keypoints'][9 if side=='left' else 10]
        center=200;torso=_central_run(mask[y],center)
        # Forearm x interpolated from the fixture's elbow/wrist.
        x=290+(y-230)/10 if side=='left' else 110-(y-230)/10
        limb=_central_run(mask[y],x)
        if x>center:mask[y,torso[1]+1:limb[0]]=True
        else:mask[y,limb[1]+1:torso[0]]=True

    def test_separate_arms_keep_original_full_person_mask(self):
        analyzer=cached_analyzer(self.pose,self.seg)
        report,mask=analyzer.analyze(self.image,view='front',clothing='fitted')
        self.assertEqual(report['status'],'estimated_visible_outline')
        self.assertTrue(np.array_equal(mask,self.seg['instances'][0]['mask']))
        self.assertEqual(report['arm_separation_experiment']['committed_changed_pixels'],0)
        self.assertGreater(analyzer.state['separated_after'].sum(),0)
        self.assertFalse(report['arm_separation_experiment']['distribution_match_to_BodyM_verified'])

    def test_visible_RGB_gap_can_repair_a_small_mask_bridge(self):
        correct=self.seg['instances'][0]['mask'].copy()
        self.fill_segmentation_bridge()
        self.assertIn('arms_touch_analysis_band',{r['code'] for r in self.report()['reasons']})
        analyzer=cached_analyzer(self.pose,self.seg)
        report,processed=analyzer.analyze(self.image,view='front',clothing='fitted')
        self.assertEqual(report['status'],'estimated_visible_outline',report['arm_separation_experiment'])
        self.assertTrue(report['arm_separation_experiment']['committed'])
        self.assertTrue(np.array_equal(processed,correct))
        self.assertFalse(np.any(processed & ~self.seg['instances'][0]['mask']))
        self.assertTrue(report['arm_separation_experiment']['postcheck']['every_critical_arm_row_has_observed_gap'])

    def test_arms_down_merged_with_torso_no_visible_border_are_not_erased(self):
        points=self.pose['persons'][0]['keypoints']
        for index,x,y in [(7,260,230),(8,140,230),(9,260,330),(10,140,330)]:
            points[index].update(x=float(x),y=float(y))
        mask=self.seg['instances'][0]['mask']
        mask[210:326,128:165]=True;mask[210:326,235:273]=True
        self.image=Image.fromarray(np.where(mask[:,:,None],np.array([89,102,121]),np.array([231,237,245])).astype(np.uint8))
        original=mask.copy();analyzer=cached_analyzer(self.pose,self.seg)
        report,processed=analyzer.analyze(self.image,view='front',clothing='fitted')
        self.assertEqual(report['status'],'cannot_estimate')
        self.assertTrue(np.array_equal(processed,original))
        self.assertIn('arm_body_boundary_unobserved_or_ambiguous',{r['code'] for r in report['reasons']})

    def test_hands_on_hips_are_rejected_without_completion(self):
        points=self.pose['persons'][0]['keypoints']
        points[9].update(x=235.,y=300.);points[10].update(x=165.,y=300.)
        analyzer=cached_analyzer(self.pose,self.seg)
        report,mask=analyzer.analyze(self.image,view='front',clothing='fitted')
        self.assertIn('arms_occlude_torso',{r['code'] for r in report['reasons']})
        self.assertIn('arm_occludes_torso_no_hidden_contour_completion',{r['code'] for r in report['reasons']})
        self.assertFalse(report['arm_separation_experiment']['committed'])
        self.assertTrue(np.array_equal(mask,self.seg['instances'][0]['mask']))

    def test_forearm_covering_waist_is_never_removed(self):
        self.pose['persons'][0]['keypoints'][9].update(x=170.,y=236.)
        analyzer=cached_analyzer(self.pose,self.seg)
        report,processed=analyzer.analyze(self.image,view='front',clothing='fitted')
        self.assertEqual(report['status'],'cannot_estimate')
        self.assertIn('arms_occlude_torso',{r['code'] for r in report['reasons']})
        self.assertEqual(report['arm_separation_experiment']['committed_changed_pixels'],0)

    def test_background_like_clothing_is_ambiguous_not_a_gap(self):
        self.fill_segmentation_bridge()
        # Same background/torso colors: contrast evidence is absent.
        self.image=Image.new('RGB',self.image.size,(231,237,245))
        original=self.seg['instances'][0]['mask'].copy()
        analyzer=cached_analyzer(self.pose,self.seg)
        report,processed=analyzer.analyze(self.image,view='front',clothing='fitted')
        self.assertEqual(report['status'],'cannot_estimate')
        self.assertTrue(np.array_equal(original,processed))

    def test_one_fixed_bridge_does_not_allow_other_unresolved_arm(self):
        self.fill_segmentation_bridge('left')
        self.fill_segmentation_bridge('right')
        # Left RGB gap remains clear; right is ambiguous/same foreground color.
        rgb=np.asarray(self.image).copy()
        rgb[205:331,120:162]=[89,102,121]
        self.image=Image.fromarray(rgb)
        original=self.seg['instances'][0]['mask'].copy()
        report,processed=cached_analyzer(self.pose,self.seg).analyze(self.image,view='front',clothing='fitted')
        self.assertEqual(report['status'],'cannot_estimate')
        self.assertTrue(np.array_equal(original,processed))
        self.assertFalse(report['arm_separation_experiment']['committed'])

    def test_missing_wrist_does_not_trigger_guessed_arm_cut(self):
        self.pose['persons'][0]['keypoints'][9]['reliable']=False
        original=self.seg['instances'][0]['mask'].copy()
        report,processed=cached_analyzer(self.pose,self.seg).analyze(self.image,view='front',clothing='fitted')
        self.assertEqual(report['status'],'cannot_estimate')
        self.assertTrue(np.array_equal(original,processed))

    def test_gap_repair_cannot_bypass_frame_clipping_gate(self):
        self.fill_segmentation_bridge()
        self.seg['instances'][0]['mask'][:60,200]=True
        original=self.seg['instances'][0]['mask'].copy()
        report,processed=cached_analyzer(self.pose,self.seg).analyze(self.image,view='front',clothing='fitted')
        self.assertIn('frame_clipped',{r['code'] for r in report['reasons']})
        self.assertEqual(report['status'],'cannot_estimate')
        self.assertFalse(report['arm_separation_experiment']['committed'])
        self.assertTrue(np.array_equal(original,processed))

    def test_large_edit_is_held_by_fixed_area_cap(self):
        for y in range(220,315):
            self.fill_segmentation_bridge('left',y)
        original=self.seg['instances'][0]['mask'].copy()
        report,processed=cached_analyzer(self.pose,self.seg).analyze(self.image,view='front',clothing='fitted')
        self.assertEqual(report['status'],'cannot_estimate')
        self.assertEqual(report['arm_separation_experiment']['reason'],'background_repair_area_exceeds_fixed_cap')
        self.assertTrue(np.array_equal(original,processed))

    def test_unknown_capture_remains_rejected_after_valid_gap_repair(self):
        self.fill_segmentation_bridge()
        report,_=cached_analyzer(self.pose,self.seg).analyze(self.image)
        self.assertTrue({'view_unconfirmed','clothing_unconfirmed'}<={r['code'] for r in report['reasons']})
        self.assertEqual(report['status'],'cannot_estimate')

    def test_successful_pipeline_feeds_full_person_not_debug_torso(self):
        self.fill_segmentation_bridge();analyzer=cached_analyzer(self.pose,self.seg)
        parent=SERVICE_ROOT/'experiments/rgb_arm_separation_v1'
        with TemporaryDirectory(dir=parent,prefix='synthetic_unit_only_') as tmp:
            root=Path(tmp).resolve();self.assertTrue(root.is_relative_to(parent))
            source=root/'synthetic_NOT_real_person.png';self.image.save(source)
            predictor=Mock();predictor.predict=Mock(wraps=self.real_predictor.predict)
            result,folder=run_pipeline(source,output_root=root/'results',view='front',clothing='fitted',analyzer=analyzer,
                                       predictor_factory=lambda:predictor,compare_bodym=False)
            self.assertEqual(result['status'],'experimental_prediction')
            self.assertTrue(all(np.isfinite(v) and v>0 for v in result['ratios'].values()))
            self.assertFalse(result['intervals']['coverage_guaranteed_for_rgb'])
            actual=np.asarray(Image.open(folder/'person_mask_native.png'))>0
            self.assertTrue(np.array_equal(actual,analyzer.state['processed']))
            self.assertFalse(np.array_equal(actual,analyzer.state['torso_debug']))
            predictor.predict.assert_called_once()


if __name__=='__main__':
    torch.set_num_threads(4)
    unittest.main(verbosity=2)
