"""Offline regressions for the geometry of local garment compositing."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

from app.services.tryon_2d_service import (
    TryOn2DService,
    _detect_garment_waist_row,
    _warp_garment_monotonic_rows,
)


class GarmentGeometryTests(unittest.TestCase):
    def test_rows_preserve_belt_and_do_not_reverse_texture(self):
        garment = np.zeros((120, 100, 4), np.uint8)
        garment[:, :, :3] = np.arange(120, dtype=np.uint8)[:, None, None]
        garment[:, 10:90, 3] = 255
        garment[48:53, 10:90, :3] = [230, 20, 20]
        result = _warp_garment_monotonic_rows(
            garment,
            [(0, 10, 89), (50, 10, 89), (119, 10, 89)],
            [(10, 40, 100), (90, 25, 115), (190, 15, 125)],
            (210, 150),
        )
        red = (result[:, :, 0] > 200) & (result[:, :, 1] < 50) & (result[:, :, 3] > 200)
        # A belt has the same top/bottom at both sides despite changing width.
        belt_left = np.flatnonzero(red[:, 40])
        belt_right = np.flatnonzero(red[:, 100])
        np.testing.assert_array_equal(belt_left, belt_right)
        self.assertIn(90, belt_left)
        for ys in (slice(12, 82), slice(100, 188)):
            self.assertTrue(np.all(np.diff(result[ys, 70, 0].astype(int)) >= 0))
        self.assertEqual(int(result[:10, :, 3].max()), 0)
        self.assertEqual(int(result[191:, :, 3].max()), 0)

    def test_premultiplied_edges_do_not_pick_up_white_background(self):
        garment = np.full((40, 40, 4), 255, np.uint8)
        garment[:, :, 3] = 0
        garment[5:35, 10:30] = [30, 60, 90, 255]
        result = _warp_garment_monotonic_rows(
            garment, [(0, 0, 39), (39, 0, 39)],
            [(5.2, 2.3, 52.4), (58.8, 2.3, 52.4)], (70, 60),
        )
        fringe = (result[:, :, 3] > 10) & (result[:, :, 3] < 245)
        self.assertGreater(int(fringe.sum()), 10)
        np.testing.assert_allclose(result[:, :, :3][fringe],
                                   np.tile([30, 60, 90], (fringe.sum(), 1)), atol=1)

    def test_cross_sections_reject_foldovers_and_zero_width(self):
        garment = np.ones((30, 30, 4), np.uint8) * 255
        cases = [
            ([(0, 0, 20), (20, 0, 20)], [(20, 0, 20), (10, 0, 20)]),
            ([(0, 0, 20), (0, 0, 20)], [(0, 0, 20), (20, 0, 20)]),
            ([(0, 0, 20), (20, 4, 4)], [(0, 0, 20), (20, 0, 20)]),
        ]
        for source, target in cases:
            with self.subTest(source=source, target=target):
                with self.assertRaises(ValueError):
                    _warp_garment_monotonic_rows(garment, source, target, (40, 40))

    def test_waist_follows_broad_belt_instead_of_buttons_or_placket(self):
        garment = np.zeros((600, 320, 4), np.uint8)
        garment[:, 60:260] = [210, 205, 195, 255]
        garment[:, 155:162, :3] = 35  # Vertical placket.
        for y in (100, 150, 290):
            cv2.circle(garment, (160, y), 8, (20, 20, 20, 255), -1)
        garment[207:218, 60:260, :3] = 100
        waist = _detect_garment_waist_row(garment, 20, 180, 590)
        self.assertAlmostEqual(waist, 212, delta=7)

    @staticmethod
    def _short_sleeve_dress():
        garment = np.zeros((720, 400, 4), np.uint8)
        polygon = np.array([[145, 5], [245, 5], [310, 35], [390, 120],
                            [340, 170], [300, 220], [300, 300], [330, 700],
                            [70, 700], [100, 300], [100, 220], [60, 170],
                            [10, 120], [90, 35]], np.int32)
        cv2.fillPoly(garment, [polygon], (200, 190, 170, 255))
        cv2.fillPoly(garment, [np.array([[160, 0], [230, 0], [195, 180]], np.int32)],
                     (0, 0, 0, 0))
        garment[295:305, 100:301] = [220, 20, 20, 255]
        keypoints = [{"x": 380., "y": 140., "confidence": .95} for _ in range(17)]
        points = {5: (450, 240), 6: (310, 240), 7: (465, 380), 8: (295, 380),
                  9: (470, 510), 10: (290, 510), 11: (430, 520), 12: (330, 520),
                  13: (425, 710), 14: (335, 710), 15: (420, 900), 16: (340, 900)}
        for index, (x, y) in points.items():
            keypoints[index].update(x=float(x), y=float(y))
        anatomy = TryOn2DService._extract_person_anatomy(
            np.full((1024, 768, 3), 232, np.uint8), None, keypoints)
        return garment, anatomy

    def test_short_dress_keeps_belt_at_waist_and_sleeves_on_upper_arms(self):
        garment, anatomy = self._short_sleeve_dress()
        result, sleeve = TryOn2DService._warp_garment_anatomical_tps(garment, anatomy, "dress")
        self.assertEqual(sleeve, "short")
        red = (result[:, :, 0] > 200) & (result[:, :, 1] < 50) & (result[:, :, 3] > 200)
        self.assertAlmostEqual(float(np.median(np.where(red)[0])), anatomy["waist_y"], delta=3)
        self.assertEqual(int(result[int(anatomy["sh_y"]), int(anatomy["sh_cx"]), 3]), 0)
        upper_arm = result[250:350, :, 3] > 100
        xs = np.where(upper_arm)[1]
        self.assertGreater(len(xs), 500)
        # Detached flat-lay wings used to become oversized horizontal spikes.
        self.assertLess(float(np.max(np.abs(xs - anatomy["sh_cx"]))), .76 * anatomy["p_sh_w"])
        # Short sleeves must not fill the forearm beside the fitted torso.
        self.assertEqual(int(result[390:420, :280, 3].max()), 0)
        self.assertEqual(int(result[390:420, 480:, 3].max()), 0)

    def test_cropped_dress_with_unordered_landmarks_has_a_safe_fallback(self):
        _, anatomy = self._short_sleeve_dress()
        garment = np.zeros((40, 100, 4), np.uint8)
        garment[4:-4, 4:-4] = [70, 60, 50, 255]
        result, _ = TryOn2DService._warp_garment_anatomical_tps(garment, anatomy, "dress")
        self.assertEqual(result.shape, (1024, 768, 4))
        self.assertGreater(int((result[:, :, 3] > 100).sum()), 100)

    def test_wrap_skirt_slit_does_not_shift_the_button_column(self):
        garment, anatomy = self._short_sleeve_dress()
        garment[330:701, 238:243] = [20, 20, 240, 255]
        garment[620:701, 198:210] = 0
        result, _ = TryOn2DService._warp_garment_anatomical_tps(garment, anatomy, "dress")
        blue = (result[:, :, 2] > 200) & (result[:, :, 0] < 50) & (result[:, :, 3] > 200)
        centers = [float(np.mean(np.flatnonzero(row))) for row in blue[560:] if row.any()]
        self.assertGreater(len(centers), 60)
        # Both wrap panels count toward the hem, so their slit cannot pull the
        # lower garment sideways or bend a vertical fastening line.
        self.assertLess(max(centers) - min(centers), 12.)

    def test_tee_sleeve_tips_are_not_mistaken_for_shoulder_seams(self):
        _, anatomy = self._short_sleeve_dress()
        garment = np.zeros((600, 560, 4), np.uint8)
        polygon = np.array([[230, 10], [330, 10], [410, 40], [550, 130],
                            [475, 230], [410, 195], [410, 590], [150, 590],
                            [150, 195], [85, 230], [10, 130], [150, 40]], np.int32)
        cv2.fillPoly(garment, [polygon], (150, 20, 30, 255))
        cv2.ellipse(garment, (280, 10), (48, 45), 0, 0, 180, (0, 0, 0, 0), -1)
        result, sleeve = TryOn2DService._warp_garment_anatomical_tps(garment, anatomy, "upper")
        self.assertEqual(sleeve, "short")
        self.assertGreater(int((result[260:325, 270:300, 3] > 100).sum()), 200)
        self.assertGreater(int((result[260:325, 460:490, 3] > 100).sum()), 200)
        self.assertGreater(int(result[300, 380, 3]), 240)

    def test_tagged_round_neck_uses_front_binding_and_keeps_chest_fabric(self):
        rgb = np.full((640, 400, 3), 245, np.uint8)
        mask = np.zeros((640, 400), np.uint8)
        polygon = np.array([[155, 20], [245, 20], [320, 50], [380, 140],
                            [310, 610], [90, 610], [20, 140], [80, 50]], np.int32)
        cv2.fillPoly(mask, [polygon], 255)
        rgb[mask > 0] = [130, 20, 30]
        rgb[55:76, 194:205] = [210, 210, 210]
        cv2.ellipse(rgb, (200, 45), (50, 55), 0, 0, 180, (65, 8, 12), 3)
        collar = {"neck_lx": 130., "neck_ly": 0., "neck_rx": 230., "neck_ry": 0.,
                  "sh_lx": 60., "sh_ly": 30., "sh_rx": 300., "sh_ry": 30.}
        with tempfile.TemporaryDirectory() as tmp:
            service = TryOn2DService(cache_dir=Path(tmp))
            with patch.object(service, "_run_segformer_parsing", return_value=None), \
                 patch.object(service, "_run_rmbg_matting", return_value=mask.astype(float) / 255), \
                 patch("app.services.tryon_2d_service._detect_collar_and_shoulders", return_value=collar):
                crop = service._extract_garment_crop_local(rgb, "upper")
        self.assertLess(int(crop[45, 180, 3]), 10)  # Sewn-in label removed.
        self.assertLess(int(crop[73, 180, 3]), 50)  # Open to the curved front binding.
        self.assertGreater(int(crop[105, 180, 3]), 240)  # No invented V over chest.

    def test_tag_joined_to_neck_stitch_is_opened_without_erasing_lapels(self):
        rgb = np.full((640, 400, 3), 245, np.uint8)
        mask = np.zeros((640, 400), np.uint8)
        polygon = np.array([[155, 20], [245, 20], [320, 50], [380, 140],
                            [310, 610], [90, 610], [20, 140], [80, 50]], np.int32)
        cv2.fillPoly(mask, [polygon], 255)
        rgb[mask > 0] = [214, 210, 202]
        rgb[42:44, 160:240] = [185, 180, 174]  # Thin connecting stitch.
        rgb[43:54, 183:219] = [174, 148, 140]  # Muted, dark sewn-in label.
        cv2.line(rgb, (170, 100), (200, 170), (155, 147, 137), 2)
        collar = {"neck_lx": 140., "neck_ly": 0., "neck_rx": 220., "neck_ry": 0.,
                  "sh_lx": 60., "sh_ly": 30., "sh_rx": 300., "sh_ry": 30.}
        with tempfile.TemporaryDirectory() as tmp:
            service = TryOn2DService(cache_dir=Path(tmp))
            with patch.object(service, "_run_segformer_parsing", return_value=None), \
                 patch.object(service, "_run_rmbg_matting", return_value=mask.astype(float) / 255), \
                 patch("app.services.tryon_2d_service._detect_collar_and_shoulders", return_value=collar):
                crop = service._extract_garment_crop_local(rgb, "dress")
        # Crop starts at (20, 20). The label/back panel should expose the neck.
        self.assertLess(int(crop[28, 180, 3]), 10)
        self.assertGreater(int(crop[75, 110, 3]), 240)
        self.assertGreater(int(crop[220, 180, 3]), 240)


if __name__ == "__main__":
    unittest.main()
