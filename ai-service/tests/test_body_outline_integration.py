"""Real pretrained-model smoke tests; no downloads and no anthropometric claims."""

import unittest

import numpy as np
from PIL import Image

from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from app.services.person_segmenter import DEFAULT_SEGMENTATION_WEIGHTS
from app.services.pose_detector import DEFAULT_WEIGHTS, SERVICE_ROOT
from app.utils.image_utils import load_image

SAMPLE = SERVICE_ROOT/"uploads"/"pose_test_inputs"/"bus.jpg"


@unittest.skipUnless(DEFAULT_WEIGHTS.is_file() and DEFAULT_SEGMENTATION_WEIGHTS.is_file() and SAMPLE.is_file(),
                     "Local pose/segmentation weights and official bus.jpg required")
class RealOutlineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.analyzer = BodyOutlineAnalyzer()
        cls.sample = load_image(SAMPLE)

    def assertBlocked(self,report):
        self.assertEqual(report["status"],"cannot_estimate")
        self.assertIsNone(report["ratios"])
        self.assertIsNone(report["body_shape"])
        self.assertIsNone(report["body_measurements"])

    def test_empty_image(self):
        report,mask = self.analyzer.analyze(Image.new("RGB",(640,640),"white"))
        self.assertBlocked(report)
        self.assertEqual(report["pose"]["person_count"],0)
        self.assertEqual(report["segmentation"]["person_count"],0)
        self.assertIsNone(mask)

    def test_multiple_people(self):
        report,_ = self.analyzer.analyze(self.sample)
        self.assertBlocked(report)
        self.assertGreaterEqual(report["pose"]["person_count"],2)
        self.assertGreaterEqual(report["segmentation"]["person_count"],2)

    def test_one_person_mask_aligned_but_capture_not_confirmed(self):
        image = self.sample.crop((200,360,360,940))
        report,mask = self.analyzer.analyze(image)
        self.assertBlocked(report)
        self.assertEqual(report["segmentation"]["person_count"],1)
        self.assertEqual(mask.shape,(image.height,image.width))
        self.assertEqual(mask.dtype,np.dtype(bool))
        self.assertGreater(int(mask.sum()),0)
        codes = {r["code"] for r in report["reasons"]}
        self.assertIn("view_unconfirmed",codes)
        self.assertIn("clothing_unconfirmed",codes)

    def test_crossed_arm_still_rejected_if_operator_claims_fitted_front(self):
        # Deliberately optimistic declarations must not bypass observed arm occlusion.
        image = self.sample.crop((200,360,360,940))
        report,_ = self.analyzer.analyze(image,view="front",clothing="fitted")
        self.assertBlocked(report)
        self.assertIn("arms_occlude_torso",{r["code"] for r in report["reasons"]})

    def test_upper_body_crop(self):
        image = self.sample.crop((200,360,360,650))
        report,_ = self.analyzer.analyze(image,view="front",clothing="fitted")
        self.assertBlocked(report)
        self.assertIn("pose_not_ready",{r["code"] for r in report["reasons"]})


if __name__ == "__main__":
    unittest.main()
