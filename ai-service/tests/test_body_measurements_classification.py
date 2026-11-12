"""Comprehensive Test Suite for Anthropometric Body Measurements Classifier (AI 3.4).

Covers:
1. Standard 5 body shapes (Hourglass, Pear, Inverted Triangle, Rectangle, Apple).
2. Borderline / boundary cases (WHR near 0.75, Bust-Hip diff near 5cm, WHR near 0.85).
3. Out-of-range & unrealistic anatomical values (negative, zero, extreme values).
4. Missing & invalid data (None, missing one or two measurements, non-numeric strings).
5. Cross-modal fusion behavior (agreement, conflict, image-only, measurement-only, neither).
"""
import sys
import unittest
from pathlib import Path

# Ensure ai-service root is in sys.path
AI_SERVICE_DIR = Path(__file__).resolve().parent.parent
if str(AI_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_DIR))

from app.services.body_measurements_classifier import (
    classify_from_measurements,
    fuse_image_and_measurements,
    MeasurementResult,
)


class TestStandardBodyShapes(unittest.TestCase):
    """Tests standard textbook anthropometric measurements for each of the 5 shapes."""

    def test_hourglass_standard(self):
        # Bust and Hip balanced, narrow waist: B=90, W=64, H=92
        res = classify_from_measurements(bust=90.0, waist=64.0, hip=92.0)
        self.assertEqual(res.status, "success")
        self.assertEqual(res.predicted_shape, "hourglass")
        self.assertIsNotNone(res.confidence)
        self.assertGreater(res.confidence, 0.80)
        self.assertLess(res.ratios["waist_to_hip_ratio"], 0.75)

    def test_pear_standard(self):
        # Hip significantly larger than bust, defined waist: B=84, W=66, H=96
        res = classify_from_measurements(bust=84.0, waist=66.0, hip=96.0)
        self.assertEqual(res.status, "success")
        self.assertEqual(res.predicted_shape, "pear")
        self.assertLessEqual(res.differences_cm["bust_minus_hip"], -5.0)

    def test_inverted_triangle_standard(self):
        # Bust significantly larger than hip: B=96, W=68, H=86
        res = classify_from_measurements(bust=96.0, waist=68.0, hip=86.0)
        self.assertEqual(res.status, "success")
        self.assertEqual(res.predicted_shape, "inverted_triangle")
        self.assertGreaterEqual(res.differences_cm["bust_minus_hip"], 5.0)

    def test_rectangle_standard(self):
        # Bust and Hip balanced, waist moderately straight: B=86, W=72, H=86
        res = classify_from_measurements(bust=86.0, waist=72.0, hip=86.0)
        self.assertEqual(res.status, "success")
        self.assertEqual(res.predicted_shape, "rectangle")
        self.assertLess(abs(res.differences_cm["bust_minus_hip"]), 5.0)

    def test_rectangle_with_slight_hip_prominence(self):
        # Typical female sizing: B=86, W=74, H=88 (WHR=0.841, WBR=0.860)
        # In fashion sizing, hips are naturally 2cm larger than bust, waist is not thick enough for Apple.
        res = classify_from_measurements(bust=86.0, waist=74.0, hip=88.0)
        self.assertEqual(res.status, "success")
        self.assertEqual(
            res.predicted_shape, "rectangle",
            f"Slender/typical rectangle (B=86, W=74, H=88) should be rectangle, but got {res.predicted_shape}"
        )

    def test_apple_standard(self):
        # Midsection prominent relative to bust and hip: B=92, W=88, H=90
        res = classify_from_measurements(bust=92.0, waist=88.0, hip=90.0)
        self.assertEqual(res.status, "success")
        self.assertEqual(res.predicted_shape, "apple")
        self.assertGreaterEqual(res.ratios["waist_to_hip_ratio"], 0.85)


class TestBorderlineAndEdgeCases(unittest.TestCase):
    """Tests sensitivity near classification decision boundaries."""

    def test_borderline_hourglass_rectangle(self):
        # Waist at the boundary WHR ~ 0.75: B=88, W=68, H=90 (WHR = 0.755)
        res = classify_from_measurements(bust=88.0, waist=68.0, hip=90.0)
        self.assertEqual(res.status, "success")
        self.assertIn(res.predicted_shape, ("hourglass", "rectangle"))

    def test_borderline_pear_hourglass(self):
        # Hip-Bust difference near 5cm boundary: B=88, W=64, H=93 (diff = -5.0cm)
        res = classify_from_measurements(bust=88.0, waist=64.0, hip=93.0)
        self.assertEqual(res.status, "success")
        self.assertTrue(res.is_borderline)
        self.assertTrue(any("Quả Lê" in w or "5cm" in w for w in res.warnings))

    def test_borderline_inverted_triangle_hourglass(self):
        # Bust-Hip difference near 5cm boundary: B=93, W=65, H=88 (diff = +5.0cm)
        res = classify_from_measurements(bust=93.0, waist=65.0, hip=88.0)
        self.assertEqual(res.status, "success")
        self.assertTrue(res.is_borderline)
        self.assertTrue(any("Tam Giác Ngược" in w or "5cm" in w for w in res.warnings))

    def test_athletic_inverted_triangle_with_narrow_hips(self):
        # Swimmer/athletic build: B=100, W=76, H=82 (diff_bh = +18cm)
        res = classify_from_measurements(bust=100.0, waist=76.0, hip=82.0)
        self.assertEqual(res.status, "success")
        self.assertEqual(
            res.predicted_shape, "inverted_triangle",
            f"Athletic build (B=100, W=76, H=82) should be inverted_triangle, but got {res.predicted_shape}"
        )

    def test_user_case_90_65_96_hourglass_leaning_pear(self):
        # Case (90, 65, 96): Bust 90, Waist 65, Hip 96.
        # Both bust and hip have dramatic waist indentations (B-W=25cm, H-W=31cm).
        # Hips are slightly fuller than bust (diff_bh = -6cm).
        # Must be recognized as Hourglass with borderline/hybrid note, NOT misrouted to flat Pear!
        res = classify_from_measurements(bust=90.0, waist=65.0, hip=96.0)
        self.assertEqual(res.status, "success")
        self.assertEqual(res.predicted_shape, "hourglass")
        self.assertTrue(res.is_borderline)
        self.assertTrue(any("lai Quả Lê" in w or "hông nở" in w for w in res.warnings))

    def test_user_case_96_65_90_hourglass_leaning_inverted_triangle(self):
        # Case (96, 65, 90): Bust 96, Waist 65, Hip 90.
        # Both bust and hip have dramatic waist indentations (B-W=31cm, H-W=25cm).
        # Bust is slightly fuller than hips (diff_bh = +6cm).
        # Must be recognized as Hourglass with borderline/hybrid note, NOT misrouted to flat Inverted Triangle!
        res = classify_from_measurements(bust=96.0, waist=65.0, hip=90.0)
        self.assertEqual(res.status, "success")
        self.assertEqual(res.predicted_shape, "hourglass")
        self.assertTrue(res.is_borderline)
        self.assertTrue(any("lai Tam Giác Ngược" in w or "ngực nở" in w for w in res.warnings))

    def test_user_case_90_64_92_classic_balanced_hourglass(self):
        # Case (90, 64, 92): Textbook classic balanced Hourglass
        res = classify_from_measurements(bust=90.0, waist=64.0, hip=92.0)
        self.assertEqual(res.status, "success")
        self.assertEqual(res.predicted_shape, "hourglass")
        self.assertFalse(res.is_borderline)
        self.assertGreaterEqual(res.confidence, 0.85)


class TestUnrealisticAndOutOfRange(unittest.TestCase):
    """Tests rejection of anatomically impossible or out-of-bounds measurements."""

    def test_negative_values(self):
        res = classify_from_measurements(bust=-80.0, waist=60.0, hip=90.0)
        self.assertEqual(res.status, "out_of_range")
        self.assertEqual(res.predicted_shape, "unknown")
        self.assertIsNone(res.confidence)

    def test_zero_values(self):
        res = classify_from_measurements(bust=0.0, waist=0.0, hip=0.0)
        self.assertEqual(res.status, "out_of_range")
        self.assertEqual(res.predicted_shape, "unknown")

    def test_extreme_bust_too_small(self):
        res = classify_from_measurements(bust=30.0, waist=60.0, hip=80.0)
        self.assertEqual(res.status, "out_of_range")
        self.assertEqual(res.predicted_shape, "unknown")

    def test_extreme_bust_too_large(self):
        res = classify_from_measurements(bust=200.0, waist=70.0, hip=90.0)
        self.assertEqual(res.status, "out_of_range")
        self.assertEqual(res.predicted_shape, "unknown")

    def test_extreme_waist_too_large(self):
        res = classify_from_measurements(bust=90.0, waist=180.0, hip=90.0)
        self.assertEqual(res.status, "out_of_range")
        self.assertEqual(res.predicted_shape, "unknown")

    def test_extreme_hip_too_large(self):
        res = classify_from_measurements(bust=90.0, waist=70.0, hip=220.0)
        self.assertEqual(res.status, "out_of_range")
        self.assertEqual(res.predicted_shape, "unknown")


class TestMissingAndInvalidData(unittest.TestCase):
    """Tests handling of None, partial data, and non-numeric inputs."""

    def test_all_none(self):
        res = classify_from_measurements(bust=None, waist=None, hip=None)
        self.assertEqual(res.status, "incomplete_measurements")
        self.assertEqual(res.predicted_shape, "unknown")
        self.assertIsNone(res.confidence)

    def test_one_missing(self):
        res = classify_from_measurements(bust=90.0, waist=None, hip=90.0)
        self.assertEqual(res.status, "incomplete_measurements")
        self.assertEqual(res.predicted_shape, "unknown")

    def test_two_missing(self):
        res = classify_from_measurements(bust=90.0, waist=None, hip=None)
        self.assertEqual(res.status, "incomplete_measurements")
        self.assertEqual(res.predicted_shape, "unknown")

    def test_string_non_numeric(self):
        res = classify_from_measurements(bust="abc", waist=60.0, hip=90.0)
        self.assertEqual(res.status, "invalid_number")
        self.assertEqual(res.predicted_shape, "unknown")


class TestCrossModalFusion(unittest.TestCase):
    """Tests fusion logic between ResNet18 image prediction and measurement prediction."""

    def test_image_only(self):
        img_res = {
            "predicted_shape": "hourglass",
            "confidence": 0.72,
            "reliability_level": "medium",
            "warnings": [],
        }
        fused = fuse_image_and_measurements(image_result=img_res, measurement_result=None)
        self.assertEqual(fused["predicted_shape"], "hourglass")
        self.assertEqual(fused["analysis_method"], "image_resnet18")
        self.assertFalse(fused["shape_verified"])
        self.assertTrue(any("chưa cung cấp số đo" in w for w in fused["warnings"]))

    def test_measurements_only(self):
        meas_res = classify_from_measurements(bust=90.0, waist=64.0, hip=92.0)
        fused = fuse_image_and_measurements(image_result=None, measurement_result=meas_res)
        self.assertEqual(fused["predicted_shape"], "hourglass")
        self.assertEqual(fused["analysis_method"], "measurements_rule")
        self.assertFalse(fused["shape_verified"])

    def test_cross_modal_agreement(self):
        img_res = {
            "predicted_shape": "hourglass",
            "confidence": 0.75,
            "reliability_level": "high",
        }
        meas_res = classify_from_measurements(bust=90.0, waist=64.0, hip=92.0)
        fused = fuse_image_and_measurements(image_result=img_res, measurement_result=meas_res)
        self.assertEqual(fused["predicted_shape"], "hourglass")
        self.assertEqual(fused["analysis_method"], "hybrid_fusion")
        self.assertFalse(fused["shape_verified"])
        self.assertTrue(any("đồng thuận" in r for r in fused["reasons"]))

    def test_cross_modal_conflict(self):
        img_res = {
            "predicted_shape": "hourglass",
            "confidence": 0.88,
            "reliability_level": "high",
        }
        meas_res = classify_from_measurements(bust=96.0, waist=94.0, hip=96.0)
        fused = fuse_image_and_measurements(image_result=img_res, measurement_result=meas_res)
        self.assertEqual(fused["analysis_method"], "hybrid_fusion")
        self.assertEqual(fused["reliability_level"], "medium")
        self.assertFalse(fused["shape_verified"])
        self.assertTrue(any("Phát hiện sự khác biệt" in w for w in fused["warnings"]))

    def test_neither_provided(self):
        fused = fuse_image_and_measurements(image_result=None, measurement_result=None)
        self.assertEqual(fused["predicted_shape"], "unknown")
        self.assertIsNone(fused["confidence"])
        self.assertEqual(fused["analysis_method"], "none")
        self.assertTrue(any("Vui lòng tải ảnh" in w for w in fused["warnings"]))


if __name__ == "__main__":
    unittest.main()
