from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
import numpy as np
from PIL import Image

from app.main import app
from app.services.tryon_2d_service import (
    TryOn2DService,
    TryOn2DUnavailableError,
    build_vton_slot_mask,
    pad_to_vton_canvas,
    resolve_tryon_category,
    unpad_from_vton_canvas,
)


class _DummyVision:
    def analyze_pose(self, _im):
        kps = [{"x": 380.0, "y": 140.0, "confidence": 0.9} for _ in range(17)]
        kps[5] = {"x": 450.0, "y": 240.0, "confidence": 0.95}
        kps[6] = {"x": 310.0, "y": 240.0, "confidence": 0.95}
        kps[7] = {"x": 465.0, "y": 380.0, "confidence": 0.90}
        kps[8] = {"x": 295.0, "y": 380.0, "confidence": 0.90}
        kps[9] = {"x": 470.0, "y": 510.0, "confidence": 0.90}
        kps[10] = {"x": 290.0, "y": 510.0, "confidence": 0.90}
        kps[11] = {"x": 430.0, "y": 520.0, "confidence": 0.95}
        kps[12] = {"x": 330.0, "y": 520.0, "confidence": 0.95}
        kps[13] = {"x": 425.0, "y": 710.0, "confidence": 0.92}
        kps[14] = {"x": 335.0, "y": 710.0, "confidence": 0.92}
        kps[15] = {"x": 420.0, "y": 900.0, "confidence": 0.95}
        kps[16] = {"x": 340.0, "y": 900.0, "confidence": 0.95}
        return {"person_count": 1, "persons": [{"bbox_xyxy": [200.0, 100.0, 560.0, 950.0], "confidence": 0.95, "keypoints": kps}]}

    def analyze_segmentation(self, _im):
        return {"person_count": 0, "persons": []}


class PretrainedTryOn2DTests(unittest.TestCase):
    def test_category_resolution_vietnamese_english_and_hm(self):
        self.assertEqual(resolve_tryon_category("auto", "Áo sơ mi lụa công sở", 1.1), "upper")
        self.assertEqual(resolve_tryon_category("auto", "Daniela Garment Upper body", 1.75), "upper")
        self.assertEqual(resolve_tryon_category("auto", "Alex Garment Lower body", 1.2), "lower")
        self.assertEqual(resolve_tryon_category("auto", "Luna Garment Full body", 1.1), "dress")
        self.assertEqual(resolve_tryon_category("auto", "Quần âu ống suông tôn dáng", 1.4), "lower")
        self.assertEqual(resolve_tryon_category("auto", "Chân váy xếp ly dáng dài", 1.5), "lower")
        self.assertEqual(resolve_tryon_category("auto", "Teis dress", 1.7), "dress")
        self.assertEqual(resolve_tryon_category("dress", "Áo khoác", 1.0), "dress")

    def test_aspect_preserving_pad_and_unpad(self):
        orig = Image.new("RGB", (600, 900), (210, 210, 210))
        canvas, box = pad_to_vton_canvas(orig)
        self.assertEqual(canvas.size, (768, 1024))
        restored = unpad_from_vton_canvas(canvas, box, orig.size)
        self.assertEqual(restored.size, orig.size)

    def test_build_vton_slot_mask_shapes_for_all_slots(self):
        rgb = np.full((1024, 768, 3), 230, dtype=np.uint8)
        pmask = np.zeros((1024, 768), dtype=np.uint8)
        pmask[100:950, 220:540] = 1
        kps = _DummyVision().analyze_pose(None)["persons"][0]["keypoints"]

        for slot in ("upper", "lower", "dress"):
            m = build_vton_slot_mask(rgb, pmask, kps, [220.0, 100.0, 540.0, 950.0], slot)
            self.assertEqual(m.shape, (1024, 768))
            self.assertGreater(int((m > 0).sum()), 1000)

    def test_production_app_does_not_mount_any_tryon_2d_routes(self):
        paths = (
            '/v1/try-on-2d',
            '/v1/try-on-2d/status',
            '/v1/try-on-2d/jobs',
            '/v1/try-on-2d/jobs/test-job',
            '/v1/try-on-2d/history',
        )
        self.assertFalse(any(getattr(route, 'path', '').startswith('/v1/try-on-2d') for route in app.routes))
        with TestClient(app) as client:
            self.assertEqual(client.get(paths[1]).status_code, 404)
            self.assertEqual(client.post(paths[0]).status_code, 404)
            self.assertEqual(client.post(paths[2]).status_code, 404)
            self.assertEqual(client.get(paths[3]).status_code, 404)
            self.assertEqual(client.delete(paths[3]).status_code, 404)
            self.assertEqual(client.get(paths[4]).status_code, 404)

    def test_tryon_2d_request_is_retired_before_input_validation(self):
        with TestClient(app) as client:
            resp = client.post('/v1/try-on-2d', data={'category': 'hat'})
            self.assertEqual(resp.status_code, 404)

    def test_provider_failover_from_idm_to_ootd(self):
        with tempfile.TemporaryDirectory() as tmp:
            svc = TryOn2DService(cache_dir=Path(tmp))
            fake_out = Image.new("RGB", (768, 1024), (25, 25, 30))
            with patch.object(svc, "_call_idm_vton_space", side_effect=RuntimeError("queue full")), \
                 patch.object(svc, "_call_fashn_vton_space", side_effect=RuntimeError("quota")), \
                 patch.object(svc, "_call_ootdiffusion_space", return_value=fake_out):
                out = svc.generate(
                    Image.new("RGB", (480, 640), (220, 220, 220)),
                    Image.new("RGB", (400, 600), (20, 20, 20)),
                    _DummyVision(),
                    category="dress",
                    garment_name="Teis dress",
                )
                self.assertEqual(out["status"], "ok")
                self.assertIn("OOTDiffusion", out["model_version"])
                self.assertEqual(out["category_used"], "dress")

    def test_no_pasted_image_when_generative_gpu_is_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            svc = TryOn2DService(cache_dir=Path(tmp))
            with patch.object(svc, "_call_fashn_vton_space", side_effect=RuntimeError("ZeroGPU quota exceeded")), \
                 patch.object(svc, "_call_idm_vton_space") as idm, \
                 patch.object(svc, "_call_ootdiffusion_space") as ootd, \
                 patch.object(svc, "_run_local_segformer_tryon") as composite:
                with self.assertRaises(TryOn2DUnavailableError) as caught:
                    svc.generate(Image.new("RGB", (480, 640)), Image.new("RGB", (400, 520)),
                                 _DummyVision(), category="dress")
                self.assertIn("generative_gpu_quota_exhausted", caught.exception.status_report["blockers"])
                composite.assert_not_called()
                idm.assert_not_called()
                ootd.assert_not_called()
                self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_fashn_preferred_and_cache_never_reuses_composite(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            svc = TryOn2DService(cache_dir=Path(tmp))
            person = Image.new("RGB", (480, 640), "gray")
            garment = Image.new("RGB", (400, 520), "blue")
            generated = Image.new("RGB", (768, 1024), (30, 45, 60))
            with patch.object(svc, "_call_fashn_vton_space", return_value=generated) as fashn, \
                 patch.object(svc, "_call_idm_vton_space") as idm, \
                 patch.object(svc, "_run_local_segformer_tryon") as composite:
                first = svc.generate(person, garment, _DummyVision(), category="dress")
                second = svc.generate(person, garment, _DummyVision(), category="dress")
                self.assertEqual(first["garment_extraction_mode"], "mmdit_maskless_vton")
                self.assertEqual(first["result_image_base64"], second["result_image_base64"])
                self.assertEqual(fashn.call_count, 1)
                # Even if a stale composite lands under a new key, never serve it.
                meta_path = next(Path(tmp).glob("*_meta.json"))
                meta = json.loads(meta_path.read_text(encoding="utf8"))
                meta.update(is_local_fallback=True, garment_extraction_mode="rmbg14_segformer_pose_composite")
                meta_path.write_text(json.dumps(meta), encoding="utf8")
                svc.generate(person, garment, _DummyVision(), category="dress")
                self.assertEqual(fashn.call_count, 2)
                idm.assert_not_called()
                composite.assert_not_called()

    def test_anatomical_tps_warping_aligns_shoulders_waist_and_wrists(self):
        svc = TryOn2DService()
        person_np = np.full((1024, 768, 3), 232, dtype=np.uint8)
        kps = _DummyVision().analyze_pose(None)["persons"][0]["keypoints"]
        kps[7] = {"x": 485.0, "y": 380.0, "confidence": 0.95}
        kps[8] = {"x": 275.0, "y": 380.0, "confidence": 0.95}
        kps[9] = {"x": 495.0, "y": 510.0, "confidence": 0.95}
        kps[10] = {"x": 265.0, "y": 510.0, "confidence": 0.95}
        anat = svc._extract_person_anatomy(person_np, None, kps)

        # Synthetic flat-lay long-sleeve waist-length blouse with wide fanned sleeves
        g_rgba = np.zeros((620, 560, 4), dtype=np.uint8)
        g_rgba[50:360, 150:410] = [40, 45, 65, 255]
        g_rgba[50:85, 230:330] = [0, 0, 0, 0]
        for ry in range(70, 560):
            t = (ry - 70) / 490.0
            lx0 = int(145 - 125 * t)
            lx1 = int(155 - 45 * t)
            rx0 = int(405 + 45 * t)
            rx1 = int(415 + 125 * t)
            g_rgba[ry, max(5, lx0):lx1] = [40, 45, 65, 255]
            g_rgba[ry, rx0:min(555, rx1)] = [40, 45, 65, 255]

        warped, sleeve_type = svc._warp_garment_anatomical_tps(g_rgba, anat, "upper")
        self.assertEqual(sleeve_type, "long")
        self.assertEqual(warped.shape, (1024, 768, 4))

        alpha = warped[:, :, 3]
        ys, _ = np.where(alpha > 100)
        self.assertGreater(len(ys), 5000)
        # Sleeve cuffs at left/right wrist x-columns must terminate right at wrist level (y=510) and NEVER cover hands
        l_slv_ys = np.where(alpha[:, int(anat["wr_l"][0])] > 100)[0]
        r_slv_ys = np.where(alpha[:, int(anat["wr_r"][0])] > 100)[0]
        self.assertGreater(len(l_slv_ys), 40)
        self.assertGreater(len(r_slv_ys), 40)
        self.assertLessEqual(int(l_slv_ys.max()), int(anat["wr_l"][1] + 6))
        self.assertLessEqual(int(r_slv_ys.max()), int(anat["wr_r"][1] + 6))
        # Waist region (torso core excluding hanging sleeves) must stay fitted
        torso_waist_xs = np.where(alpha[int(anat["waist_y"]), 300:460] > 100)[0]
        self.assertGreater(len(torso_waist_xs), 80)


if __name__ == "__main__":
    unittest.main()
