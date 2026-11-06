"""Synthetic plumbing tests are NOT RGB accuracy validation or training data."""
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
from experiments.rgb_bodym_v1 import pipeline as p
from training.bodym_ratio_baseline_v1.data import letterbox_tensor


class RGBPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(4)
        cls.predictor=p.BodyMRatioPredictor()

    def setUp(self):
        root=p.SERVICE_ROOT/'experiments/rgb_bodym_v1'
        self.temporary=TemporaryDirectory(prefix='unit_fixture_',dir=root)
        self.root=Path(self.temporary.name).resolve()
        self.assertTrue(self.root.is_relative_to(root.resolve()))
        self.image,self.pose,self.seg=outline_fixture()
        self.source=self.root/'synthetic_unit_fixture_NOT_real_person.png'
        self.image.save(self.source)

    def tearDown(self):
        # Only this test's own directory is cleaned; never any dataset or run.
        self.assertTrue(self.root.is_relative_to((p.SERVICE_ROOT/'experiments/rgb_bodym_v1').resolve()))
        self.temporary.cleanup()

    def analyzer(self):
        pose,seg=Mock(),Mock()
        pose.analyze.return_value=self.pose
        seg.segment.return_value=self.seg
        return BodyOutlineAnalyzer(pose,seg)

    def run_case(self,**kw):
        return p.run_pipeline(self.source,output_root=self.root/'outputs',analyzer=self.analyzer(),compare_bodym=False,**kw)

    def test_exact_training_preprocessing_and_saved_tensor(self):
        x,info=p.prepare_silhouette(self.seg['instances'][0]['mask'],self.image.size,self.root)
        expected=letterbox_tensor(self.root/'person_mask_native.png')
        self.assertTrue(torch.equal(x,expected))
        self.assertTrue(np.array_equal(x.numpy(),np.load(self.root/'mobilenet_input_normalized.npy',allow_pickle=False)))
        self.assertEqual(info['source_size_wh'],[400,700])
        with Image.open(self.root/'person_mask_native.png') as image:
            self.assertEqual(image.size,(400,700))
            self.assertEqual(set(np.unique(image)),{0,255})
        with Image.open(self.root/'silhouette_256.png') as image:
            self.assertEqual(image.size,(256,256))
            gray=torch.tensor(np.array(image)/255,dtype=torch.float32).unsqueeze(0).repeat(3,1,1)
        normalized=(gray-torch.tensor(p.MEAN)[:,None,None])/torch.tensor(p.STD)[:,None,None]
        self.assertTrue(torch.equal(x,normalized))

    def test_bad_masks_are_rejected(self):
        for mask in [np.zeros((700,400)),np.full((700,400),np.nan),np.ones((20,20)),np.full((700,400),255),np.full((700,400),'x')]:
            with self.assertRaises(ValueError):
                p.prepare_silhouette(mask,self.image.size,self.root)

    def test_unknown_capture_does_not_silently_become_front_fitted(self):
        factory=Mock(side_effect=AssertionError('Do not invoke regressor for rejected image'))
        result,_=self.run_case(predictor_factory=factory)
        factory.assert_not_called()
        codes={r['code'] for r in result['reasons']}
        self.assertTrue({'view_unconfirmed','clothing_unconfirmed'}<=codes)
        self.assertEqual(result['status'],'cannot_estimate')
        self.assertIsNone(result['ratios'])
        self.assertIsNone(result['intervals'])
        self.assertTrue(result['silhouette_created'])
        self.assertFalse(result['silhouette_fed_to_model'])

    def test_multiple_people_never_choose_largest_person(self):
        self.pose['persons'].append(copy.deepcopy(self.pose['persons'][0]))
        self.pose.update(status='multiple_people',person_count=2)
        self.seg['instances'].append(copy.deepcopy(self.seg['instances'][0]))
        factory=Mock(side_effect=AssertionError('No selection of person'))
        result,_=self.run_case(view='front',clothing='fitted',predictor_factory=factory)
        factory.assert_not_called()
        self.assertEqual(result['status'],'cannot_estimate')
        self.assertFalse(result['silhouette_created'])

    def test_invalid_segmentation_shape_returns_rejection_artifact(self):
        self.seg['instances'][0]['mask']=np.ones((10,10),dtype=bool)
        factory=Mock(side_effect=AssertionError('Invalid mask must block inference'))
        result,folder=self.run_case(view='front',clothing='fitted',predictor_factory=factory)
        factory.assert_not_called()
        self.assertEqual(result['status'],'cannot_estimate')
        self.assertFalse(result['silhouette_created'])
        self.assertIn('segmentation_mask_invalid',{r['code'] for r in result['reasons']})
        self.assertTrue((folder/'result.json').is_file())

    def test_missing_lower_body_keypoints_blocks_regressor(self):
        self.pose['persons'][0]['keypoints'][15]['reliable']=False
        self.pose['status']='insufficient_keypoints'
        factory=Mock(side_effect=AssertionError('Missing full-body evidence'))
        result,_=self.run_case(view='front',clothing='fitted',predictor_factory=factory)
        factory.assert_not_called()
        self.assertIn('pose_not_ready',{r['code'] for r in result['reasons']})

    def test_explicit_side_and_loose_are_rejected(self):
        factory=Mock(side_effect=AssertionError('Unsupported capture'))
        result,_=self.run_case(view='side',clothing='loose',predictor_factory=factory)
        factory.assert_not_called()
        self.assertTrue({'view_not_front','loose_clothing'}<={r['code'] for r in result['reasons']})

    def test_frame_contact_cannot_be_fixed_with_padding(self):
        self.seg['instances'][0]['mask'][0,200]=True
        # Connect head to top so the MAIN person mask, not isolated noise, touches.
        self.seg['instances'][0]['mask'][:60,200]=True
        factory=Mock(side_effect=AssertionError('Do not infer after padding clipped person'))
        result,_=self.run_case(view='front',clothing='fitted',predictor_factory=factory)
        factory.assert_not_called()
        self.assertIn('frame_clipped',{r['code'] for r in result['reasons']})

    def test_checkpoint_forward_and_full_plumbing_on_unit_fixture(self):
        # Synthetic geometry proves software wiring only; no human accuracy claim.
        result,folder=self.run_case(view='front',clothing='fitted',predictor_factory=lambda:self.predictor)
        self.assertEqual(result['status'],'experimental_prediction')
        self.assertTrue(result['mobilenet_invoked'])
        self.assertEqual(set(result['ratios']),{'waist_hip','chest_hip'})
        self.assertTrue(all(np.isfinite(v) and v>0 for v in result['ratios'].values()))
        self.assertFalse(result['intervals']['coverage_guaranteed_for_rgb'])
        self.assertEqual(result['intervals']['rgb_coverage'],'unknown')
        self.assertIsNone(result['body_shape'])
        self.assertIsNone(result['body_measurements_cm'])
        for name in ['result.json','rgb_exif_corrected.png','segmentation.png','silhouette_256.png']:
            self.assertTrue((folder/name).is_file())

    def test_regressor_without_calibration_does_not_invent_intervals(self):
        with patch.object(self.predictor,'calibration',None):
            tensor,_=p.prepare_silhouette(self.seg['instances'][0]['mask'],self.image.size,self.root)
            result=self.predictor.predict(tensor)
        self.assertIsNone(result['intervals'])

    def test_wrong_checkpoint_identity_is_blocked_before_load(self):
        with patch.object(p,'digest',return_value='not-the-locked-checkpoint'):
            with self.assertRaisesRegex(ValueError,'does not match locked'):
                p.BodyMRatioPredictor()

    def test_output_cannot_escape_ai_service(self):
        with self.assertRaisesRegex(ValueError,'under ai-service'):
            p.run_pipeline(self.source,output_root=p.SERVICE_ROOT.parent)


if __name__=='__main__':
    unittest.main(verbosity=2)
