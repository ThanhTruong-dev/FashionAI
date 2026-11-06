"""Optional real-model smoke tests using the official Ultralytics bus sample.

python -B -m unittest discover -s tests -p test_pose_integration.py -v
No downloads: missing local weights/sample cause explicit skips.
"""

import unittest

from PIL import Image

from app.services.pose_detector import DEFAULT_WEIGHTS, SERVICE_ROOT, PoseDetector
from app.utils.image_utils import load_image

SAMPLE = SERVICE_ROOT / "uploads" / "pose_test_inputs" / "bus.jpg"


@unittest.skipUnless(DEFAULT_WEIGHTS.is_file() and SAMPLE.is_file(), "Local YOLO weights and bus.jpg required")
class RealPoseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.detector = PoseDetector()
        cls.sample = load_image(SAMPLE)

    def test_blank_image_has_no_people(self):
        report = self.detector.analyze(Image.new("RGB", (640, 640), "white"))
        self.assertEqual(report["status"], "no_person")

    def test_bus_has_multiple_people(self):
        report = self.detector.analyze(self.sample)
        self.assertEqual(report["status"], "multiple_people")
        self.assertGreaterEqual(report["person_count"], 2)
        self.assertTrue(all(len(p["keypoints"]) == 17 for p in report["persons"]))

    def test_single_full_body_crop(self):
        # Official bus.jpg is 810 x 1080; isolate the central person.
        report = self.detector.analyze(self.sample.crop((200, 360, 360, 940)))
        self.assertEqual(report["person_count"], 1)
        self.assertEqual(report["status"], "pose_ready")

    def test_upper_body_crop_lacks_required_points(self):
        report = self.detector.analyze(self.sample.crop((200, 360, 360, 650)))
        self.assertEqual(report["person_count"], 1)
        self.assertEqual(report["status"], "insufficient_keypoints")
        self.assertTrue(report["persons"][0]["missing_required_keypoints"])


if __name__ == "__main__":
    unittest.main()
