"""Deterministic quality/geometry tests; not validation of human measurements."""

from contextlib import redirect_stdout
import copy
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

from app.services.body_measurement import (
    _arm_run_relationship, _central_run, _segment_row_interval, estimate_visible_outline,
)
from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from app.services.person_segmenter import PersonSegmenter
from app.services.pose_detector import SERVICE_ROOT
from app.utils.body_outline_visualization import render_outline_report
from body_outline_fixtures import outline_fixture
import test_body_outline as cli


class OutlineMeasurementTests(unittest.TestCase):
    def setUp(self):
        self.image,self.pose,self.seg = outline_fixture()

    def estimate(self,**kwargs):
        return estimate_visible_outline(self.pose,self.seg,self.image.size,
                                        view=kwargs.get("view","front"),clothing=kwargs.get("clothing","fitted"))

    def assertRejected(self,code,**kwargs):
        report = self.estimate(**kwargs)
        self.assertEqual(report["status"],"cannot_estimate")
        self.assertIsNone(report["ratios"])
        self.assertIsNone(report["widths_px"])
        self.assertIn(code,[r["code"] for r in report["reasons"]])
        json.dumps(report,allow_nan=False)

    def test_visible_ratios_only_when_all_gates_pass(self):
        report = self.estimate()
        self.assertEqual(report["status"],"estimated_visible_outline",report["reasons"])
        self.assertFalse(report["reasons"])
        self.assertIsNone(report["body_shape"])
        self.assertIsNone(report["body_measurements"])
        widths = report["widths_px"]
        self.assertEqual(report["ratios"]["waist_proxy_to_hip_proxy"],
                         widths["waist_proxy"]["median_width_px"]/widths["hip_proxy"]["median_width_px"])
        self.assertTrue(all(r["accepted"] for r in report["analysis_regions"].values()))
        json.dumps(report,allow_nan=False)

    def test_unknown_capture_conditions_fail_closed(self):
        self.assertRejected("view_unconfirmed",view="unknown",clothing="unknown")
        self.assertRejected("clothing_unconfirmed",clothing="unknown")

    def test_declared_side_back_and_loose_clothing_rejected(self):
        for view in ("side","back"):
            with self.subTest(view=view):
                self.assertRejected("view_not_front",view=view)
        self.assertRejected("loose_clothing",clothing="loose")

    def test_missing_or_multiple_people_rejected(self):
        original = copy.deepcopy(self.pose)
        for people in ([],original["persons"]*2):
            self.pose["persons"] = people
            self.assertRejected("pose_not_ready")
        self.pose = original
        for instances in ([],self.seg["instances"]*2):
            self.seg["instances"] = instances
            self.assertRejected("segmentation_person_count")

    def test_pose_not_ready_even_if_points_exist(self):
        self.pose["status"] = "insufficient_keypoints"
        self.assertRejected("pose_not_ready")

    def test_missing_mask_rejected(self):
        self.seg["instances"][0]["mask"] = None
        self.assertRejected("segmentation_mask_missing")

    def test_empty_wrong_size_nonbinary_and_nan_masks(self):
        masks = [np.zeros((700,400),bool),np.ones((100,100),bool),
                 np.full((700,400),.5),np.full((700,400),np.nan)]
        for mask in masks:
            with self.subTest(shape=mask.shape,dtype=mask.dtype):
                self.seg["instances"][0]["mask"] = mask
                self.assertRejected("segmentation_mask_invalid")

    def test_low_segmentation_detection_score(self):
        self.seg["instances"][0]["confidence"] = .4
        self.assertRejected("segmentation_low_detection_score")

    def test_mismatched_pose_and_segmentation_boxes(self):
        self.seg["instances"][0]["bbox_xyxy"] = [0,0,100,100]
        self.assertRejected("segmentation_pose_mismatch")

    def test_disconnected_mask_rejected(self):
        self.seg["instances"][0]["mask"][40:120,20:100] = True
        self.assertRejected("segmentation_fragmented")

    def test_missing_arm_visibility_rejected(self):
        self.pose["persons"][0]["keypoints"][9]["reliable"] = False
        self.assertRejected("keypoints_unreliable")

    def test_nonfinite_pose_point_cannot_pass(self):
        self.pose["persons"][0]["keypoints"][5]["x"] = float("nan")
        self.assertRejected("keypoints_unreliable")

    def test_tilted_shoulders_rejected(self):
        self.pose["persons"][0]["keypoints"][5]["y"] += 30
        self.assertRejected("shoulders_tilted")

    def test_tilted_hips_rejected(self):
        self.pose["persons"][0]["keypoints"][11]["y"] += 25
        self.assertRejected("hips_tilted")

    def test_leaning_torso_rejected(self):
        for i in (11,12):
            self.pose["persons"][0]["keypoints"][i]["x"] += 60
        self.assertRejected("torso_leaning")

    def test_narrow_projected_shoulders_flag_possible_side_view(self):
        points = self.pose["persons"][0]["keypoints"]
        points[5]["x"],points[6]["x"] = 210.,190.
        self.assertRejected("possible_side_view_or_twist")

    def test_crossed_forearm_rejected_even_with_outside_endpoints(self):
        points = self.pose["persons"][0]["keypoints"]
        points[7]["x"],points[7]["y"] = 300.,220.
        points[9]["x"],points[9]["y"] = 100.,270.
        self.assertRejected("arms_occlude_torso")

    def test_hand_at_waist_rejected(self):
        points = self.pose["persons"][0]["keypoints"]
        points[9]["x"],points[9]["y"] = 200.,236.
        self.assertRejected("arms_occlude_torso")

    def test_frame_edge_mask_rejected(self):
        # A connected foreground region reaches the edge, not detached mask noise.
        self.seg["instances"][0]["mask"][200:250,0:151] = True
        self.assertRejected("frame_clipped")

    def test_near_edge_box_is_warning_when_mask_has_background_clearance(self):
        before = self.estimate()
        for item in (self.pose["persons"][0],self.seg["instances"][0]):
            item["bbox_xyxy"][1],item["bbox_xyxy"][3] = 1.5,698.4
        report = self.estimate()
        self.assertEqual(report["status"],"estimated_visible_outline",report["reasons"])
        self.assertEqual(report["ratios"],before["ratios"])
        self.assertIn("frame_near_edge",{w["code"] for w in report["warnings"]})
        self.assertFalse(any(report["quality_diagnostics"]["frame"]["main_mask_contacts_frame"].values()))

    def crop_fixture_vertically(self,top,bottom):
        self.seg["instances"][0]["mask"] = self.seg["instances"][0]["mask"][top:bottom].copy()
        self.image = self.image.crop((0,top,self.image.width,bottom))
        for point in self.pose["persons"][0]["keypoints"]:
            point["y"] -= top
        for item in (self.pose["persons"][0],self.seg["instances"][0]):
            item["bbox_xyxy"][1] = max(0,item["bbox_xyxy"][1]-top)
            item["bbox_xyxy"][3] = min(self.image.height,item["bbox_xyxy"][3]-top)

    def test_one_pixel_head_and_foot_clearance_is_not_actual_contact(self):
        self.crop_fixture_vertically(44,626)
        report = self.estimate()
        self.assertEqual(report["status"],"estimated_visible_outline",report["reasons"])
        self.assertIn("frame_near_edge",{w["code"] for w in report["warnings"]})
        frame = report["quality_diagnostics"]["frame"]
        self.assertEqual(frame["main_mask_clearance_px"]["top"],1)
        self.assertEqual(frame["main_mask_clearance_px"]["bottom"],1)

    def test_actual_head_and_foot_frame_contact_remains_blocking(self):
        self.crop_fixture_vertically(45,625)
        self.assertRejected("frame_clipped")
        frame = self.estimate()["quality_diagnostics"]["frame"]
        self.assertTrue(frame["main_mask_contacts_frame"]["top"])
        self.assertTrue(frame["main_mask_contacts_frame"]["bottom"])

    def test_detached_border_pixel_does_not_imply_clipped_person(self):
        before = self.estimate()
        self.seg["instances"][0]["mask"][0,0] = True
        report = self.estimate()
        self.assertEqual(report["status"],"estimated_visible_outline",report["reasons"])
        self.assertEqual(report["ratios"],before["ratios"])
        self.assertIn("segmentation_border_noise",{w["code"] for w in report["warnings"]})

    def add_nearby_separate_forearm(self):
        mask = self.seg["instances"][0]["mask"]
        # A 1-pixel background gap separates this foreground arm from the core.
        # Both regions remain connected through the shoulder above the gap.
        mask[150:331,157:159] = True
        mask[150:331,159] = False
        points = self.pose["persons"][0]["keypoints"]
        points[8]["x"],points[8]["y"] = 158.,225.
        points[10]["x"],points[10]["y"] = 158.,330.

    def test_nearby_arm_separated_by_background_does_not_block_ratios(self):
        self.add_nearby_separate_forearm()
        report = self.estimate()
        self.assertEqual(report["status"],"estimated_visible_outline",report["reasons"])
        self.assertIn("arms_near_analysis_band",{w["code"] for w in report["warnings"]})
        evidence = report["analysis_regions"]["waist_proxy"]["arm_checks"]["evidence"]
        self.assertTrue(any(e["relationship"] == "separate_nearby_foreground" for e in evidence))

    def test_forearm_merged_into_central_mask_run_still_blocks(self):
        self.add_nearby_separate_forearm()
        self.seg["instances"][0]["mask"][226:248,159] = True
        self.assertRejected("arms_touch_analysis_band")

    def test_nearby_arm_without_mask_support_is_uncertain_not_accepted(self):
        self.add_nearby_separate_forearm()
        self.seg["instances"][0]["mask"][226:248,157:159] = False
        self.assertRejected("arm_mask_alignment_uncertain")

    def test_proxy_band_locations_not_shifted_to_avoid_arms(self):
        report = self.estimate()
        regions = report["analysis_regions"]
        self.assertAlmostEqual(regions["shoulder_proxy"]["center_y"],144.8)
        self.assertAlmostEqual(regions["waist_proxy"]["center_y"],236.0)
        self.assertAlmostEqual(regions["hip_proxy"]["center_y"],300.0)

    def test_mask_without_feet_rejected(self):
        self.seg["instances"][0]["mask"][590:] = False
        self.assertRejected("full_body_unconfirmed")

    def test_low_resolution_person_rejected(self):
        size = (160,280)
        original = Image.fromarray(self.seg["instances"][0]["mask"].astype(np.uint8))
        self.seg["instances"][0]["mask"] = np.asarray(original.resize(size,Image.Resampling.NEAREST)).astype(bool)
        for point in self.pose["persons"][0]["keypoints"]:
            point["x"] *= .4
            point["y"] *= .4
        for item in (self.pose["persons"][0],self.seg["instances"][0]):
            item["bbox_xyxy"] = [v*.4 for v in item["bbox_xyxy"]]
        self.image = Image.new("RGB",size)
        self.assertRejected("resolution_too_low")

    def test_mask_center_hole_rejected(self):
        self.seg["instances"][0]["mask"][226:246,195:205] = False
        self.assertRejected("mask_center_missing")

    def test_unstable_scanline_rejected(self):
        self.seg["instances"][0]["mask"][236,115:285] = True
        self.assertRejected("outline_unstable")

    def test_small_separate_noise_does_not_expand_central_width(self):
        before = self.estimate()
        self.seg["instances"][0]["mask"][232:241,330:335] = True
        after = self.estimate()
        self.assertEqual(after["status"],"estimated_visible_outline",after["reasons"])
        self.assertEqual(before["widths_px"],after["widths_px"])

    def test_width_change_changes_ratios(self):
        before = self.estimate()["ratios"]["waist_proxy_to_hip_proxy"]
        self.seg["instances"][0]["mask"][225:248,150:251] = True
        after = self.estimate()
        self.assertEqual(after["status"],"estimated_visible_outline",after["reasons"])
        self.assertGreater(after["ratios"]["waist_proxy_to_hip_proxy"],before)

    def test_translation_preserves_ratios_and_input_data(self):
        before = self.estimate()
        mask = self.seg["instances"][0]["mask"].copy()
        points = copy.deepcopy(self.pose["persons"][0]["keypoints"])
        self.estimate()
        self.assertTrue(np.array_equal(mask,self.seg["instances"][0]["mask"]))
        self.assertEqual(points,self.pose["persons"][0]["keypoints"])
        shifted = np.zeros((800,500),bool)
        shifted[30:730,20:420] = mask
        self.seg["instances"][0]["mask"] = shifted
        for point in self.pose["persons"][0]["keypoints"]:
            point["x"] += 20
            point["y"] += 30
        for box in (self.pose["persons"][0]["bbox_xyxy"],self.seg["instances"][0]["bbox_xyxy"]):
            for i in range(4):
                box[i] += 20 if i%2==0 else 30
        self.image = Image.new("RGB",(500,800))
        after = self.estimate()
        self.assertEqual(after["ratios"],before["ratios"])

    def test_uniform_scale_preserves_ratios_approximately(self):
        before = self.estimate()
        mask = Image.fromarray(self.seg["instances"][0]["mask"].astype(np.uint8))
        self.seg["instances"][0]["mask"] = np.asarray(mask.resize((800,1400),Image.Resampling.NEAREST)).astype(bool)
        for point in self.pose["persons"][0]["keypoints"]:
            point["x"] *= 2
            point["y"] *= 2
        for item in (self.pose["persons"][0],self.seg["instances"][0]):
            item["bbox_xyxy"] = [v*2 for v in item["bbox_xyxy"]]
        self.image = Image.new("RGB",(800,1400))
        after = self.estimate()
        self.assertEqual(after["status"],"estimated_visible_outline",after["reasons"])
        for name,value in before["ratios"].items():
            self.assertAlmostEqual(value,after["ratios"][name],delta=.02)

    def test_invalid_capture_value_raises(self):
        with self.assertRaises(ValueError):
            self.estimate(view="guess")


class OutlineWorkflowTests(unittest.TestCase):
    def test_analyzer_reuses_pose_and_keeps_mask_out_of_json(self):
        image,pose,seg = outline_fixture()
        detector,segmenter = Mock(),Mock()
        detector.analyze.return_value,segmenter.segment.return_value = pose,seg
        report,mask = BodyOutlineAnalyzer(detector,segmenter).analyze(image,view="front",clothing="fitted")
        self.assertEqual(report["status"],"estimated_visible_outline")
        self.assertIs(mask,seg["instances"][0]["mask"])
        detector.analyze.assert_called_once_with(image)
        segmenter.segment.assert_called_once_with(image)
        json.dumps(report,allow_nan=False)

    def test_visualization_preserves_input_and_records_padding(self):
        image,pose,seg = outline_fixture()
        report,mask = BodyOutlineAnalyzer(Mock(analyze=Mock(return_value=pose)),
                                        Mock(segment=Mock(return_value=seg))).analyze(image,view="front",clothing="fitted")
        original = image.tobytes()
        preview,layout = render_outline_report(image,report,mask)
        self.assertEqual(image.tobytes(),original)
        self.assertGreater(preview.height,image.height)
        self.assertGreaterEqual(preview.width,640)
        self.assertEqual(layout["source_origin_xy"],[120,76])

    def test_missing_segmentation_weights_never_download(self):
        with self.assertRaisesRegex(ValueError,"Missing local segmentation"):
            PersonSegmenter(SERVICE_ROOT/"weights"/"missing-seg.pt")

    def test_cli_success_and_refusal_both_save_evidence(self):
        image,pose,seg = outline_fixture()
        with TemporaryDirectory(prefix="outline_unit_",dir=SERVICE_ROOT/"uploads") as temp:
            root = Path(temp)
            source = root/"input.png"
            image.save(source)
            original = source.read_bytes()
            for view,expected in [("front",0),("unknown",2)]:
                report,mask = BodyOutlineAnalyzer(Mock(analyze=Mock(return_value=pose)),
                    Mock(segment=Mock(return_value=seg))).analyze(image,view=view,clothing="fitted")
                with patch.object(cli,"PoseDetector"),patch.object(cli,"PersonSegmenter"),\
                     patch.object(cli,"BodyOutlineAnalyzer") as analyzer,redirect_stdout(io.StringIO()):
                    analyzer.return_value.analyze.return_value = report,mask
                    exit_code = cli.main([str(source),"--view",view,"--clothing","fitted", "--output-dir",str(root/view)])
                self.assertEqual(exit_code,expected)
                result = next((root/view).glob("*/result.json"))
                saved = json.loads(result.read_text(encoding="utf-8"))
                self.assertEqual(saved["status"],report["status"])
                self.assertTrue(Path(saved["outputs"]["annotated_image"]).is_file())
                with Image.open(saved["outputs"]["person_mask"]) as mask_image:
                    self.assertEqual(mask_image.size,image.size)
            self.assertEqual(source.read_bytes(),original)


class ArmMaskRelationshipTests(unittest.TestCase):
    def test_two_pixel_proximity_with_visible_gap_is_separate(self):
        row = np.zeros(20,bool)
        row[6:13],row[3:5] = True,True
        run = _central_run(row,10)
        event = _arm_run_relationship(row,run,(4.,4.))
        self.assertEqual(event["relationship"],"separate_nearby_foreground")
        self.assertEqual(event["distance_to_run_px"],2)

    def test_foreground_bridge_makes_arm_part_of_measured_run(self):
        row = np.zeros(20,bool)
        row[3:13] = True
        event = _arm_run_relationship(row,_central_run(row,10),(4.,4.))
        self.assertEqual(event["relationship"],"central_run_overlap")

    def test_pose_near_outline_without_foreground_is_not_proof_of_separation(self):
        row = np.zeros(20,bool)
        row[6:13] = True
        event = _arm_run_relationship(row,_central_run(row,10),(4.,4.))
        self.assertEqual(event["relationship"],"nearby_mask_unsupported")

    def test_long_forearm_cannot_skip_narrow_band_due_to_sample_spacing(self):
        interval = _segment_row_interval({"x":4.,"y":0.},{"x":4.,"y":1000.},357)
        self.assertEqual(interval,(4.,4.))

    def test_horizontal_forearm_checks_entire_crossing(self):
        interval = _segment_row_interval({"x":0.,"y":357.},{"x":19.,"y":357.},357)
        self.assertEqual(interval,(0.,19.))
        row = np.zeros(20,bool)
        row[6:13] = True
        event = _arm_run_relationship(row,_central_run(row,10),interval)
        self.assertEqual(event["relationship"],"central_run_overlap")


if __name__ == "__main__":
    unittest.main()
