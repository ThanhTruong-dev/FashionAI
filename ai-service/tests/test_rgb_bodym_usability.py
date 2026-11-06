"""Debug/batch regression tests. Synthetic fixtures are not real-person evidence."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image
import torch

from body_outline_fixtures import outline_fixture
from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from experiments.rgb_bodym_v1.pipeline import SERVICE_ROOT, read_json, write_json, digest, BodyMRatioPredictor
from experiments.rgb_bodym_v1.debug import arm_events
from experiments.rgb_bodym_v1.batch import run_batch, statistics, discover_images, capture_metadata, cache_index


class UsabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(4)
        cls.predictor=BodyMRatioPredictor()

    def setUp(self):
        self.parent=SERVICE_ROOT/'experiments/rgb_bodym_v1'
        self.tmp=TemporaryDirectory(prefix='batch_unit_fixture_',dir=self.parent)
        self.root=Path(self.tmp.name).resolve()
        self.assertTrue(self.root.is_relative_to(self.parent))
        self.inputs=self.root/'inputs';self.inputs.mkdir()

    def tearDown(self):
        self.assertTrue(self.root.is_relative_to(self.parent))
        self.tmp.cleanup()

    def fixture_inputs(self,n):
        image,pose,seg=outline_fixture()
        paths=[]
        for i in range(n):
            im=image.copy();im.putpixel((0,0),(i,2,3))
            path=self.inputs/f'synthetic_unit_only_{i}_#&.png';im.save(path);paths.append(path)
        detector,segmenter=Mock(),Mock()
        detector.analyze.return_value=pose;segmenter.segment.return_value=seg
        return paths,BodyOutlineAnalyzer(detector,segmenter)

    def review(self,paths,**changes):
        rows=[{'image_path':str(p),'sha256':digest(p),'view':'front','clothing':'fitted',
               'review_status':'reviewed','reviewer':'synthetic unit fixture, not human photo',**changes} for p in paths]
        path=self.root/'review.json';write_json(path,{'schema_version':1,'images':rows})
        return path

    def test_actual_body_replay_explains_exact_row_counts(self):
        folder=SERVICE_ROOT/'uploads/rgb_bodym_results/body_20261021T135955_2efc5ae8'
        report=read_json(folder/'result.json')
        with Image.open(folder/'person_mask_native.png') as im:
            mask=np.asarray(im)>0
        result=arm_events(report['quality'],mask)
        self.assertTrue(result['counts_match_saved'])
        self.assertEqual(result['total_overlaps'],44)
        self.assertEqual(result['regions']['shoulder_proxy']['counts'],{})
        self.assertEqual(result['regions']['waist_proxy']['counts']['central_run_overlap'],30)
        self.assertEqual(result['regions']['hip_proxy']['counts']['central_run_overlap'],14)
        self.assertEqual(result['regions']['hip_proxy']['overlap_by_limb'],{'left_forearm':11,'right_forearm':3})

    def test_debug_does_not_mark_separate_arm_as_overlap(self):
        # Existing gate distinguishes a foreground arm separated by background.
        from app.services.body_measurement import _central_run,_arm_run_relationship
        row=np.zeros(20,dtype=bool);row[5:15]=True;row[2:4]=True
        run=_central_run(row,10)
        separate=_arm_run_relationship(row,run,(3.,3.),near_distance=2)
        self.assertEqual(separate['relationship'],'separate_nearby_foreground')
        row[4]=True
        merged=_arm_run_relationship(row,_central_run(row,10),(3.,3.),near_distance=2)
        self.assertEqual(merged['relationship'],'central_run_overlap')

    def test_unknown_capture_never_invokes_predictor(self):
        _,analyzer=self.fixture_inputs(1)
        factory=Mock(side_effect=AssertionError('Do not predict unknown capture'))
        stats,out=run_batch([self.inputs],output_root=self.root/'out',analyzer_factory=lambda:analyzer,predictor_factory=factory)
        self.assertEqual((stats['accepted'],stats['rejected']),(0,1))
        self.assertEqual(stats['only_missing_capture_declarations'],1)
        self.assertEqual(stats['content_gate_rejections_excluding_unknown_declarations'],0)
        factory.assert_not_called()
        self.assertFalse(read_json(out/'results.json')[0]['model_invoked'])

    def test_reviewed_success_uses_existing_model_once_and_exports_ratios(self):
        paths,analyzer=self.fixture_inputs(2)
        review=self.review(paths);factory=Mock(return_value=self.predictor)
        stats,out=run_batch([self.inputs],output_root=self.root/'out',review_file=review,analyzer_factory=lambda:analyzer,predictor_factory=factory)
        self.assertEqual((stats['accepted'],stats['rejected']),(2,0))
        factory.assert_called_once()
        entries=read_json(out/'results.json')
        self.assertTrue(all(e['model_invoked'] for e in entries))
        self.assertTrue(all(set(e['ratios'])=={'waist_hip','chest_hip'} for e in entries))
        self.assertTrue(all(not e['intervals']['coverage_guaranteed_for_rgb'] for e in entries))
        self.assertFalse(stats['MAE_computed'])
        self.assertTrue((out/'inspection.html').is_file())
        self.assertIn('%23%26',(out/'inspection.html').read_text(encoding='utf-8'))
        self.assertEqual(read_json(out/'integrity.json')['changed'],[])

    def test_corrupt_image_is_an_input_error_not_quality_rejection(self):
        bad=self.inputs/'invalid.jpg';bad.write_bytes(b'not a JPEG')
        factory=Mock(side_effect=AssertionError('No YOLO for undecodable image'))
        stats,_=run_batch([self.inputs],output_root=self.root/'out',analyzer_factory=factory)
        self.assertEqual((stats['accepted'],stats['rejected'],stats['input_errors']),(0,0,1))
        self.assertIsNone(stats['accepted_fraction_of_processed'])
        factory.assert_not_called()

    def test_review_cannot_apply_to_a_changed_image(self):
        paths,_=self.fixture_inputs(1);review=self.review(paths)
        paths[0].write_bytes(b'changed after review')
        with self.assertRaisesRegex(ValueError,'checksum mismatch'):
            capture_metadata(review,paths)

    def test_capture_declarations_need_explicit_review(self):
        paths,_=self.fixture_inputs(1);review=self.review(paths,review_status='unreviewed',reviewer='')
        with self.assertRaisesRegex(ValueError,'reviewed status'):
            capture_metadata(review,paths)

    def test_scan_is_nonrecursive_and_original_datasets_are_excluded(self):
        self.fixture_inputs(1)
        nested=self.inputs/'nested';nested.mkdir();(nested/'ignored.jpg').write_bytes(b'x')
        self.assertEqual(len(discover_images([self.inputs,self.inputs])),1)
        with self.assertRaisesRegex(ValueError,'original datasets'):
            discover_images([SERVICE_ROOT/'datasets/bodym_full_v1'])

    def test_historical_cache_reuses_body_only_with_same_capture(self):
        from experiments.rgb_bodym_v1.batch import CACHE_PROVENANCE,ENGINE_FILES
        known=read_json(CACHE_PROVENANCE)
        # Test the matching-version branch independently from the current source
        # revision. Production cache_index must still reject changed code.
        core={str((SERVICE_ROOT/name).resolve()):known[name] for name in ENGINE_FILES}
        def matching_version(path):
            key=str(Path(path).resolve())
            return core[key] if key in core else digest(path)
        with patch('experiments.rgb_bodym_v1.batch.digest',side_effect=matching_version):
            cached,policy=cache_index()
        sha=digest(SERVICE_ROOT/'uploads/body.jpg')
        self.assertIn((sha,'unknown','unknown'),cached)
        self.assertNotIn((sha,'front','fitted'),cached)
        self.assertIn('rejections',policy)

    def test_historical_cache_rejects_any_changed_engine_version(self):
        with patch('experiments.rgb_bodym_v1.batch.digest',return_value='CHANGED_CODE_SOFTWARE_TEST'):
            cached,policy=cache_index()
        self.assertEqual(cached,{})
        self.assertEqual(policy,'core_or_weights_differ_from_historical_results')

    def test_summary_counts_overlapping_reasons_per_image(self):
        entries=[{'status':'cannot_estimate','sha256':'one','image_path':'a','reason_codes':['x','x','y']},
                 {'status':'input_error','sha256':'two','image_path':'b','reason_codes':[]},
                 {'status':'experimental_prediction','sha256':'three','image_path':'c','reason_codes':[]}]
        result=statistics(entries)
        self.assertEqual(result['reason_image_counts'],{'x':1,'y':1})
        self.assertEqual(result['accepted_fraction_of_processed'],.5)
        self.assertEqual(result['accepted_fraction_of_all_files'],1/3)


if __name__=='__main__':
    unittest.main(verbosity=2)
