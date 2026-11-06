"""Tool tests use disposable generated fixtures, NEVER human validation evidence."""

from contextlib import redirect_stdout
import copy
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock,patch

import numpy as np
from PIL import Image

from app.services.pose_detector import SERVICE_ROOT
from app.validation.outline_dataset import (
    ANCHORS,TEMPLATES,add_item,check_dataset,image_fingerprint,initialize,
    load_manifest,local_path,manual_levels,read_json,sha256,validate_annotation,write_json,
)
from app.validation.outline_evaluation import (
    build_summary,compare_reference,report_dataset,run_dataset,verify_outline_result,wilson_interval,
)
import manage_body_outline_dataset as cli


class DatasetToolTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(prefix="validation_unit_only_",dir=SERVICE_ROOT/"uploads")
        self.root = initialize(Path(self.temp.name))

    def tearDown(self):
        self.temp.cleanup()

    def register_fixture(self,image_id="test_001",filename=None,subject="unit_subject",split="development"):
        # Simulate operator declarations for code tests only. Files are removed
        # by tearDown, never placed in datasets/model_2_2_validation or reports.
        filename = filename or image_id+".png"
        image = Image.fromarray(np.random.default_rng(18).integers(0,256,(180,120,3),dtype=np.uint8))
        image.save(self.root/"images"/filename)
        add_item(self.root,image_id,"images/"+filename)
        manifest = load_manifest(self.root)
        item = manifest["items"][-1]
        item.update(image_kind="real_photo",subject_id=subject,split=split,duplicate_review="distinct",
                    notes="UNIT TEST generated fixture, not human validation evidence")
        item["source"].update(kind="own_photo",reference="unit-test-simulation",rights_status="confirmed",usage_note="temporary code fixture only")
        item["capture"].update(view="front",pose="standing_neutral",full_body="yes",occlusion="none",arms="clear",clothing_fit="fitted",clothing_type="test placeholder")
        item["manual_review"].update(status="reviewed",reviewer_id="unit_reviewer",reviewed_at="2026-01-01T00:00:00Z",
                                      expected="reject",reason_notes="simulated code-test outcome")
        write_json(self.root/"manifest.json",manifest,overwrite=True)
        return item

    def test_init_empty_is_idempotent_and_no_performance_claim(self):
        before = (self.root/"manifest.json").read_bytes()
        initialize(self.root)
        self.assertEqual(before,(self.root/"manifest.json").read_bytes())
        summary = report_dataset(self.root)
        self.assertEqual(summary["inventory"]["valid_real_images"],0)
        self.assertEqual(summary["model_status_counts"],{})
        self.assertEqual(summary["pilot_acceptance"],"not_ready")
        self.assertIsNone(summary["holdout"]["eligible_success_rate"])
        self.assertFalse(summary["ready_to_train_body_shape_classifier"])

    def test_pending_registration_never_confirms_rights_or_real_photo(self):
        Image.new("RGB",(80,120),"white").save(self.root/"images"/"pending.png")
        item = add_item(self.root,"pending","images/pending.png")
        self.assertEqual(item["image_kind"],"unknown")
        self.assertEqual(item["source"]["rights_status"],"pending")
        inventory = check_dataset(self.root)
        self.assertTrue(inventory["errors"])
        self.assertEqual(inventory["valid_real_images"],0)

    def test_path_escape_and_duplicate_id_are_rejected(self):
        with self.assertRaises(ValueError):
            local_path(self.root,"../outside.png")
        self.register_fixture()
        with self.assertRaisesRegex(ValueError,"already exists"):
            add_item(self.root,"test_001","images/test_001.png")

    def test_corrupt_image_is_not_counted_as_valid_real(self):
        self.register_fixture()
        (self.root/"images"/"test_001.png").write_bytes(b"broken")
        inventory = check_dataset(self.root)
        self.assertTrue(inventory["errors"])
        self.assertEqual(inventory["valid_real_images"],0)

    def test_exact_duplicates(self):
        self.register_fixture()
        self.register_fixture("test_002",subject="unit_subject_2")
        inventory = check_dataset(self.root)
        self.assertEqual(len(inventory["duplicates"]),1)
        self.assertEqual(inventory["duplicates"][0]["kind"],"identical_file")
        self.assertTrue(inventory["errors"])

    def test_same_decoded_pixels_different_compression(self):
        self.register_fixture()
        self.register_fixture("test_002",subject="unit_subject_2")
        source = self.root/"images"/"test_002.png"
        with Image.open(source) as image:
            image.save(self.root/"images"/"different_encoding.png",compress_level=0)
        manifest = load_manifest(self.root)
        manifest["items"][1]["image_path"] = "images/different_encoding.png"
        write_json(self.root/"manifest.json",manifest,overwrite=True)
        inventory = check_dataset(self.root)
        self.assertEqual(inventory["duplicates"][0]["kind"],"identical_decoded_pixels")

    def test_near_duplicates_are_candidates_not_auto_deletions(self):
        self.register_fixture()
        self.register_fixture("test_002",subject="unit_subject_2")
        path = self.root/"images"/"test_002.png"
        with Image.open(path) as image:
            pixels = np.asarray(image).copy()
        pixels[0,0,0] ^= 1
        Image.fromarray(pixels).save(path)
        manifest = load_manifest(self.root)
        for item in manifest["items"]:
            item["duplicate_review"]="pending"
        write_json(self.root/"manifest.json",manifest,overwrite=True)
        inventory = check_dataset(self.root)
        self.assertFalse(inventory["duplicates"])
        self.assertTrue(inventory["near_duplicates"])
        self.assertFalse(inventory["near_duplicates"][0]["human_marked_distinct"])
        self.assertTrue(path.is_file())

    def test_subject_leakage_across_splits(self):
        self.register_fixture()
        self.register_fixture("test_002",split="holdout")
        inventory = check_dataset(self.root)
        self.assertTrue(any("Subjects overlap" in error for error in inventory["errors"]))

    def test_excluded_item_does_not_enter_sample_or_duplicate_count(self):
        self.register_fixture()
        self.register_fixture("test_002",subject="unit_subject_2")
        manifest = load_manifest(self.root)
        manifest["items"][1]["include"]=False
        write_json(self.root/"manifest.json",manifest,overwrite=True)
        inventory = check_dataset(self.root)
        self.assertEqual(inventory["active_images"],1)
        self.assertFalse(inventory["duplicates"])

    def test_synthetic_declaration_is_rejected(self):
        self.register_fixture()
        manifest = load_manifest(self.root)
        manifest["items"][0]["image_kind"]="synthetic"
        write_json(self.root/"manifest.json",manifest,overwrite=True)
        inventory = check_dataset(self.root)
        self.assertTrue(inventory["errors"])
        self.assertEqual(inventory["valid_real_images"],0)

    def test_empty_run_does_not_load_model(self):
        factory = Mock()
        with self.assertRaisesRegex(ValueError,"No registered"):
            run_dataset(self.root,analyzer_factory=factory)
        factory.assert_not_called()
        self.assertEqual(list((self.root/"runs").iterdir()),[])

    def test_inference_error_is_not_cannot_estimate(self):
        self.register_fixture()
        analyzer = Mock()
        analyzer.analyze.side_effect=RuntimeError("simulated inference failure")
        with patch("app.validation.outline_evaluation.model_fingerprints",return_value={}):
            folder = run_dataset(self.root,analyzer_factory=lambda:analyzer)
            summary = report_dataset(self.root,folder)
        self.assertEqual(summary["model_status_counts"],{"error":1})
        self.assertEqual(summary["holdout"]["false_rejections"],0)

    def test_normal_run_writes_outputs_and_stats_with_stub_model_only(self):
        from body_outline_fixtures import outline_fixture
        from app.services.body_measurement import estimate_visible_outline
        # This exercise is explicitly a temporary software fixture, not a real
        # validation run. The production dataset remains empty.
        for view,expected in [("front","estimated_visible_outline"),("unknown","cannot_estimate")]:
            with self.subTest(status=expected):
                root = initialize(self.root/view)
                self.root_before = self.root
                self.root = root
                self.register_fixture()
                image,pose,seg = outline_fixture()
                image.save(root/"images"/"test_001.png")
                if view=="unknown":
                    pose["persons"][0]["keypoints"][9].update(x=200.,y=236.)
                result = estimate_visible_outline(pose,seg,image.size,view="front",clothing="fitted")
                result["pose"] = pose
                analyzer = Mock()
                analyzer.analyze.return_value=result,seg["instances"][0]["mask"]
                with patch("app.validation.outline_evaluation.model_fingerprints",return_value={}):
                    folder = run_dataset(root,analyzer_factory=lambda:analyzer)
                    summary = report_dataset(root,folder)
                self.assertEqual(summary["model_status_counts"],{expected:1})
                index = read_json(folder/"index.json")
                output = read_json(local_path(folder,index["records"][0]["result_path"]))
                self.assertTrue(Path(output["outputs"]["annotated_image"]).is_file())
                self.assertTrue(Path(output["outputs"]["person_mask"]).is_file())
                self.assertIsNone(output["body_shape"])
                self.assertFalse(summary["ready_to_train_body_shape_classifier"])
                self.root = self.root_before

    def test_changed_manifest_is_not_scored_against_stale_results(self):
        self.register_fixture()
        analyzer = Mock()
        analyzer.analyze.side_effect=RuntimeError("unit fixture")
        with patch("app.validation.outline_evaluation.model_fingerprints",return_value={}):
            folder = run_dataset(self.root,analyzer_factory=lambda:analyzer)
            manifest = load_manifest(self.root)
            manifest["items"][0]["manual_review"]["expected"]="estimate"
            write_json(self.root/"manifest.json",manifest,overwrite=True)
            with self.assertRaisesRegex(ValueError,"Manifest changed"):
                report_dataset(self.root,folder)

    def test_image_hash_change_is_detected(self):
        self.register_fixture()
        analyzer = Mock()
        analyzer.analyze.side_effect=RuntimeError("unit fixture")
        with patch("app.validation.outline_evaluation.model_fingerprints",return_value={}):
            folder = run_dataset(self.root,analyzer_factory=lambda:analyzer)
            Image.new("RGB",(120,180),"red").save(self.root/"images"/"test_001.png")
            summary = report_dataset(self.root,folder)
        self.assertEqual(summary["model_status_counts"],{})
        self.assertTrue(any("Stale run/image hash" in e for e in summary["inventory"]["errors"]))

    def test_cli_empty_check_is_read_only(self):
        before = sha256(self.root/"manifest.json")
        with redirect_stdout(io.StringIO()) as output:
            result = cli.main(["--dataset",str(self.root),"check"])
        self.assertEqual(result,0)
        self.assertIn("Ảnh đăng ký: 0",output.getvalue())
        self.assertEqual(before,sha256(self.root/"manifest.json"))

    def test_annotation_image_hash_and_derived_levels_checked(self):
        item = self.register_fixture()
        info = image_fingerprint(self.root/"images"/"test_001.png")
        annotation = reference_fixture()
        annotation.update(image_id=item["image_id"],file_sha256=info["file_sha256"],image_size={"width":120,"height":180})
        write_json(self.root/item["annotation_path"],annotation)
        self.assertEqual(validate_annotation(self.root,item,info)["boundary_quality"],"clear")
        annotation["sections"]["waist_proxy"]["y"]+=10
        write_json(self.root/item["annotation_path"],annotation,overwrite=True)
        with self.assertRaisesRegex(ValueError,"proxy level"):
            validate_annotation(self.root,item,info)


def reference_fixture():
    anchors = dict(zip(ANCHORS,[[30.,40.],[90.,40.],[40.,100.],[80.,100.]]))
    levels,_ = manual_levels(anchors)
    annotation = read_json(TEMPLATES/"annotation.template.json")
    annotation.update(reviewer_id="unit_reviewer",reviewed_at="2026-01-01T00:00:00Z",boundary_quality="clear",anchors=anchors)
    annotation["sections"] = {name:{"y":y,"left_x":30.,"right_x":89.} for name,y in levels.items()}
    return annotation


class EvaluationArithmeticTests(unittest.TestCase):
    def test_inconsistent_ratio_output_is_not_counted_as_a_valid_estimate(self):
        from body_outline_fixtures import outline_fixture
        from app.services.body_measurement import estimate_visible_outline
        image,pose,seg = outline_fixture()
        result = estimate_visible_outline(pose,seg,image.size,view="front",clothing="fitted")
        result["ratios"]["waist_proxy_to_hip_proxy"] = 999.
        with self.assertRaisesRegex(ValueError,"inconsistent"):
            verify_outline_result(result,image.size,{"view":"front","clothing_fit":"fitted"})

    def test_changed_capture_declaration_cannot_reuse_an_old_result(self):
        from body_outline_fixtures import outline_fixture
        from app.services.body_measurement import estimate_visible_outline
        image,pose,seg = outline_fixture()
        result = estimate_visible_outline(pose,seg,image.size,view="front",clothing="fitted")
        with self.assertRaisesRegex(ValueError,"capture declarations"):
            verify_outline_result(result,image.size,{"view":"side","clothing_fit":"fitted"})

    def test_manual_reference_comparison_detects_width_and_level_errors(self):
        annotation = reference_fixture()
        result = {"status":"estimated_visible_outline","widths_px":{name:{"median_width_px":60.} for name in annotation["sections"]},
                  "ratios":{"shoulder_proxy_to_hip_proxy":1.,"waist_proxy_to_hip_proxy":1.,"waist_proxy_to_shoulder_proxy":1.},
                  "analysis_regions":{name:{"center_y":section["y"]} for name,section in annotation["sections"].items()}}
        zero = compare_reference(result,annotation)
        self.assertTrue(all(v==0 for v in zero["ratio_relative_errors"].values()))
        result["widths_px"]["waist_proxy"]["median_width_px"] = 66.
        result["ratios"]["waist_proxy_to_hip_proxy"] = 1.1
        result["ratios"]["waist_proxy_to_shoulder_proxy"] = 1.1
        result["analysis_regions"]["waist_proxy"]["center_y"] += 6
        measured = compare_reference(result,annotation)
        self.assertAlmostEqual(measured["width_relative_errors"]["waist_proxy"],.1)
        self.assertAlmostEqual(measured["level_errors_torso_fraction"]["waist_proxy"],.1)

    def test_uncertain_manual_reference_never_counts_as_measured_accuracy(self):
        annotation = reference_fixture()
        annotation["boundary_quality"]="uncertain"
        self.assertIsNone(compare_reference({"status":"estimated_visible_outline"},annotation))

    def test_subset_of_accepted_images_cannot_hide_missing_references(self):
        criteria = read_json(TEMPLATES/"acceptance_criteria.json")
        inventory = {"active_images":2,"valid_real_images":2,"subjects":2,"errors":[],"warnings":[],"near_duplicates":[],"records":[]}
        comparison = {"ratio_relative_errors":{"a":0.},"level_errors_torso_fraction":{"a":0.}}
        observations = [{"image_id":str(i),"status":"estimated_visible_outline","group":"eligible","split":"holdout",
                         "reviewed":True,"expected":"estimate","comparison":comparison if i==0 else None,"reasons":[]} for i in range(2)]
        summary = build_summary(inventory,observations,criteria)
        gate = next(g for g in summary["gates"] if g["name"]=="all_accepted_holdout_referenced")
        self.assertFalse(gate["passed"])

    def test_small_zero_error_sample_still_has_nonzero_upper_bound(self):
        interval = wilson_interval(0,4)
        self.assertIsNone(wilson_interval(0,0))
        self.assertGreater(interval[1],.4)
        self.assertAlmostEqual(interval[0],0.)

    def test_success_count_is_not_accuracy_and_false_accept_is_visible(self):
        criteria = read_json(TEMPLATES/"acceptance_criteria.json")
        inventory = {"active_images":2,"valid_real_images":2,"subjects":2,"errors":[],"warnings":[],"near_duplicates":[],"records":[]}
        observations = [
            {"image_id":"eligible","status":"cannot_estimate","group":"eligible","split":"holdout","reviewed":True,"expected":"estimate","comparison":None,"reasons":["arms_touch_analysis_band"]},
            {"image_id":"negative","status":"estimated_visible_outline","group":"arms_occluded","split":"holdout","reviewed":True,"expected":"reject","comparison":None,"reasons":[]},
        ]
        summary = build_summary(inventory,observations,criteria)
        self.assertEqual(summary["holdout"]["false_rejections"],1)
        self.assertEqual(summary["holdout"]["unsafe_accepts"],1)
        self.assertEqual(summary["pilot_acceptance"],"not_ready")
        self.assertFalse(summary["ready_to_train_body_shape_classifier"])


if __name__=="__main__":
    unittest.main()
