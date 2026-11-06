"""Review/report tests use temporary fixtures; no classifier inference."""
import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app.services.pose_detector import SERVICE_ROOT
from app.validation.outline_dataset import write_json
from training.body_shape_baseline.review import (
    observations, prepare_output, queue_priority, read_predictions, table_rows,
)


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(prefix="review_fixture_", dir=SERVICE_ROOT/"uploads")
        self.root = Path(self.temp.name).resolve()
        self.classes = ["apple", "pear", "hourglass", "rectangle", "inverted_triangle"]
        self.predictions = [{"image": "test/apple/fixture.jpg", "reference_label": "apple",
             "predicted_reference_label": "pear", "probabilities": dict(zip(self.classes, [.02,.95,.01,.01,.01]))},
            {"image": "test/pear/fixture.jpg", "reference_label": "pear",
             "predicted_reference_label": "pear", "probabilities": dict(zip(self.classes, [.42,.55,.01,.01,.01]))}]
        self.saved = {"samples": 2, "class_order": self.classes, "confusion_matrix": [[0,1,0,0,0],[0,1,0,0,0],[0]*5,[0]*5,[0]*5], "accuracy": .5, "macro_f1": (2/3)/5}

    def tearDown(self):
        self.assertTrue(self.root.is_relative_to(SERVICE_ROOT/"uploads"))
        self.temp.cleanup()

    def test_saved_prediction_analysis_does_not_mutate_inputs(self):
        original = copy.deepcopy(self.predictions)
        rows = read_predictions(self.predictions, self.saved, self.classes)
        self.assertEqual(original, self.predictions)
        self.assertFalse(rows[0]["correct"])
        self.assertTrue(rows[0]["high_confidence_mismatch"])
        self.assertAlmostEqual(rows[0]["margin"], .93)
        self.assertTrue(rows[1]["correct"])
        self.assertEqual(rows[0]["reference_probability"], .02)

    def test_duplicate_saved_prediction_rejected(self):
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            read_predictions([self.predictions[0]]*2, self.saved, self.classes)

    def test_probability_label_disagreement_rejected(self):
        self.predictions[0]["predicted_reference_label"] = "apple"
        with self.assertRaisesRegex(ValueError,"inconsistent"):
            read_predictions(self.predictions, self.saved, self.classes)

    def test_nonfinite_negative_or_unnormalized_probabilities_rejected(self):
        for value in (float("nan"), -1., 2., .1):
            fixture = copy.deepcopy(self.predictions)
            fixture[0]["probabilities"]["apple"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                read_predictions(fixture, self.saved, self.classes)

    def test_confusion_or_accuracy_tampering_rejected(self):
        for key,value in (("accuracy",.9),("macro_f1",.9),("samples",3),("confusion_matrix",[[0]*5]*5)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                read_predictions(self.predictions, {**self.saved,key:value}, self.classes)

    def test_queue_priority_preserves_conflicts_and_does_not_label(self):
        self.assertEqual(queue_priority(["frame_contact_possible"])[0],"P4")
        self.assertEqual(queue_priority(["confirmed_content_label_conflict","pose_multiple_people"])[0],"P0")
        self.assertEqual(queue_priority(["suspected_shared_source","pose_multiple_people"])[0],"P1")
        self.assertEqual(queue_priority(["pose_multiple_people"])[0],"P2")
        self.assertEqual(queue_priority(["pose_insufficient_keypoints"])[0],"P3")

    def test_outputs_cannot_touch_frozen_roots_or_overwrite(self):
        frozen = self.root/"dataset"
        for target in (frozen,frozen/"report",self.root):
            with self.subTest(target=target), self.assertRaises(ValueError):
                prepare_output(target, [frozen])
        existing=self.root/"exists";existing.mkdir()
        with self.assertRaises(FileExistsError):
            prepare_output(existing, [frozen])
        self.assertTrue(prepare_output(self.root/"new_report", [frozen]).is_dir())

    def observation_fixture(self):
        path=self.root/"observations.json"
        data={"purpose":"assistant_visual_triage_only_not_ground_truth","observations":[{"family":"fixture","bindings":{"train/apple/a.jpg":"ABC"},"label_change":None,"measurement_verified":False,"note":"quality only","flags":[]}]}
        manifest=[{"family":"fixture","raw_path":"train/apple/a.jpg","raw_sha256":"ABC"}]
        return path,data,manifest

    def test_visual_notes_require_matching_image_hash(self):
        path,data,manifest=self.observation_fixture()
        write_json(path,data)
        self.assertIn("fixture",observations(path,manifest)[1])
        manifest[0]["raw_sha256"]="CHANGED"
        with self.assertRaisesRegex(ValueError,"stale"):
            observations(path,manifest)

    def test_visual_notes_cannot_relabel_or_claim_measurement(self):
        for key,value in (("label_change","pear"),("measurement_verified",True)):
            path,data,manifest=self.observation_fixture()
            data["observations"][0][key]=value
            write_json(path,data,overwrite=True)
            with self.subTest(key=key), self.assertRaisesRegex(ValueError,"relabel"):
                observations(path,manifest)

    def test_html_escapes_notes_and_keeps_missing_queue_confidence(self):
        row={"id":"Q001","family":"a<script>","image_url":"../a%20b.jpg","correct":None,
             "confidence":None,"margin":None,"reference_label":"apple","predicted_reference_label":None,
             "source_group_id":"source","reserved_split":"train","priority":"P4","raw_path":"a.jpg",
             "raw_sha256":"ABC","evidence":[],"visual_note":"<script>alert(1)</script>","visual_flags":[],
             "recommendation":"review only","reason_text":[],"reason_details":[]}
        result=table_rows([row])
        self.assertNotIn("<script>",result)
        self.assertIn("&lt;script&gt;",result)
        self.assertIn("Chưa chạy",result)
        self.assertIn("Confidence: <b>—</b>",result)


if __name__ == "__main__":
    unittest.main()
