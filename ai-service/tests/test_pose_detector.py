"""Offline unit tests: python -B -m unittest discover -s tests -p test_pose_detector.py -v"""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image
import torch

from app.services.pose_detector import SERVICE_ROOT, PoseDetector, build_pose_report
from app.utils.image_utils import draw_pose, load_image
from app.utils.validators import KEYPOINT_NAMES
import test_pose as cli


def fake_result(count=1, points=True, confidence=0.9):
    boxes = SimpleNamespace(
        xyxy=torch.tensor([[5., 5., 90., 190.]] * count).reshape(count, 4),
        conf=torch.tensor([confidence] * count), cls=torch.zeros(count),
    )
    # SimpleNamespace has no len; mimic the public Boxes protocol.
    class Boxes:
        def __len__(self):
            return count
    wrapped = Boxes()
    wrapped.__dict__.update(boxes.__dict__)
    data = torch.tensor([[[20.+i, 30.+i*7, .9] for i in range(17)]] * count).reshape(count, 17, 3)
    return SimpleNamespace(boxes=wrapped, keypoints=SimpleNamespace(data=data) if points else None)


class PoseQualityTests(unittest.TestCase):
    def test_no_person(self):
        report = build_pose_report(fake_result(0), (100, 200))
        self.assertEqual(report["status"], "no_person")
        self.assertEqual(report["persons"], [])

    def test_multiple_people_not_silently_selected(self):
        report = build_pose_report(fake_result(2), (100, 200))
        self.assertEqual(report["status"], "multiple_people")
        self.assertEqual(report["person_count"], 2)

    def test_ready_has_17_named_points_and_no_measurements(self):
        report = build_pose_report(fake_result(), (100, 200))
        self.assertEqual(report["status"], "pose_ready")
        self.assertEqual([p["name"] for p in report["persons"][0]["keypoints"]], list(KEYPOINT_NAMES))
        self.assertIsNone(report["body_shape"])
        self.assertIsNone(report["body_measurements"])

    def test_low_confidence_ankle_is_rejected(self):
        result = fake_result()
        result.keypoints.data[0, 15, 2] = .2
        report = build_pose_report(result, (100, 200))
        self.assertEqual(report["status"], "insufficient_keypoints")
        self.assertEqual(report["persons"][0]["missing_required_keypoints"], ["left_ankle"])

    def test_missing_keypoints_are_explicit(self):
        report = build_pose_report(fake_result(points=False), (100, 200))
        self.assertEqual(report["status"], "insufficient_keypoints")
        self.assertEqual(len(report["persons"][0]["missing_required_keypoints"]), 8)

    def test_zero_and_outside_coordinates_are_rejected(self):
        for xy in [(0, 0), (-1, 20), (100, 20), (20, 200)]:
            with self.subTest(xy=xy):
                result = fake_result()
                result.keypoints.data[0, 5, :2] = torch.tensor(xy)
                self.assertEqual(build_pose_report(result, (100, 200))["status"], "insufficient_keypoints")

    def test_nonfinite_keypoint_is_json_safe_and_not_reliable(self):
        result = fake_result()
        result.keypoints.data[0, 11, 0] = float("nan")
        report = build_pose_report(result, (100, 200))
        self.assertEqual(report["status"], "insufficient_keypoints")
        self.assertIsNone(report["persons"][0]["keypoints"][11]["x"])
        json.dumps(report, allow_nan=False)

    def test_person_threshold_filters_weak_detection(self):
        self.assertEqual(build_pose_report(fake_result(confidence=.1), (100, 200))["status"], "no_person")

    def test_thresholds_must_be_valid(self):
        for value in [0, -1, 1.1, float("nan")]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                build_pose_report(fake_result(), (100, 200), keypoint_threshold=value)

    def test_wrong_keypoint_layout_fails_clearly(self):
        result = fake_result()
        result.keypoints.data = torch.zeros((1, 16, 3))
        with self.assertRaisesRegex(ValueError, "17 COCO"):
            build_pose_report(result, (100, 200))

    def test_missing_weights_never_trigger_download(self):
        with self.assertRaisesRegex(ValueError, "Missing local weights"):
            PoseDetector(SERVICE_ROOT / "weights" / "does-not-exist.pt")


class ImageAndCliTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory(prefix="pose_unit_", dir=SERVICE_ROOT / "uploads")
        self.root = Path(self.temporary.name)

    def tearDown(self):
        self.temporary.cleanup()

    def save_image(self, name="input.png", mode="RGB"):
        path = self.root / name
        Image.new(mode, (100, 200), "white").save(path)
        return path

    def test_missing_and_corrupt_image(self):
        for path in [self.root / "missing.png", self.root / "broken.jpg"]:
            if path.name == "broken.jpg":
                path.write_bytes(b"not an image")
            with self.subTest(path=path), self.assertRaises(ValueError):
                load_image(path)

    def test_exif_rotation(self):
        path = self.root / "rotated.jpg"
        exif = Image.Exif()
        exif[274] = 6
        Image.new("RGB", (100, 200), "white").save(path, exif=exif)
        self.assertEqual(load_image(path).size, (200, 100))

    def test_transparency_is_composited_on_white(self):
        path = self.root / "transparent.png"
        Image.new("RGBA", (10, 10), (0, 0, 0, 0)).save(path)
        image = load_image(path)
        self.assertEqual(image.mode, "RGB")
        self.assertEqual(image.getpixel((0, 0)), (255, 255, 255))

    def test_size_limit(self):
        path = self.save_image()
        with patch("app.utils.image_utils.MAX_UPLOAD_BYTES", 1), self.assertRaisesRegex(ValueError, "10 MB"):
            load_image(path)
        with patch("app.utils.image_utils.MAX_IMAGE_PIXELS", 1), self.assertRaisesRegex(ValueError, "20 million"):
            load_image(path)

    def test_unsupported_and_animated_images(self):
        path = self.save_image("input.bmp")
        with self.assertRaisesRegex(ValueError, "JPEG, PNG"):
            load_image(path)
        path = self.root / "animated.png"
        frames = [Image.new("RGB", (10, 10), color) for color in ("red", "blue")]
        frames[0].save(path, save_all=True, append_images=frames[1:], duration=100)
        with self.assertRaisesRegex(ValueError, "Animated"):
            load_image(path)

    def test_render_does_not_mutate_source(self):
        image = Image.new("RGB", (100, 200), "white")
        original = image.tobytes()
        canvas = draw_pose(image, build_pose_report(fake_result(), image.size))
        self.assertEqual(image.tobytes(), original)
        self.assertNotEqual(canvas.tobytes(), original)
        self.assertEqual(canvas.size, image.size)

    def test_cli_writes_outputs_and_preserves_input(self):
        path = self.save_image()
        original = path.read_bytes()
        for count, exit_code, status in [(1, 0, "pose_ready"), (0, 2, "no_person"), (2, 2, "multiple_people")]:
            report = build_pose_report(fake_result(count), (100, 200))
            with self.subTest(status=status), patch.object(cli, "PoseDetector") as detector, redirect_stdout(io.StringIO()):
                detector.return_value.analyze.return_value = report
                self.assertEqual(cli.main([str(path), "--output-dir", str(self.root / status)]), exit_code)
                output = list((self.root / status).glob("*/result.json"))
                self.assertEqual(len(output), 1)
                saved = json.loads(output[0].read_text(encoding="utf-8"))
                self.assertEqual(saved["status"], status)
                with Image.open(saved["outputs"]["annotated_image"]) as annotated:
                    self.assertEqual(annotated.size, (100, 200))
        self.assertEqual(path.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
