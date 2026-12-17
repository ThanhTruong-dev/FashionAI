from base64 import b64decode
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
import cv2
import numpy as np

from app.api.routes import tryon_3d
from app.services.catalog_hybrid import resolve_hm_image_path
from app.services.tryon_3d_service import (
    ATLAS_SIZE,
    ACTIVE_SIZE,
    CACHE_SCHEMA_VERSION,
    BODY_SHAPE_MORPHS,
    TryOn3DService,
    resolve_3d_category,
    _measure_sleeve_geometry,
    _measure_dress_waist_v,
    _torso_vertical_bounds,
)


def _create_test_app(cache_dir: Path) -> FastAPI:
    test_app = FastAPI()
    test_app.state.tryon_3d_service = TryOn3DService(cache_dir=cache_dir)
    test_app.state.fashionnet_service = None
    test_app.include_router(tryon_3d.router)
    return test_app


def _make_synthetic_garment_bytes(
    fmt: str = "PNG",
    width: int = 360,
    height: int = 480,
    garment_rgb: tuple[int, int, int] = (34, 62, 118),
    short_sleeve: bool = False,
) -> bytes:
    im = Image.new("RGB", (width, height), (244, 244, 246))
    d = ImageDraw.Draw(im)
    # Torso body
    d.rectangle([105, 55, 255, 425], fill=garment_rgb)
    # Left & right sleeves
    sl_bot = 195 if short_sleeve else 390
    d.polygon([(105, 65), (42, 145), (58, sl_bot), (105, 185)], fill=garment_rgb)
    d.polygon([(255, 65), (318, 145), (302, sl_bot), (255, 185)], fill=garment_rgb)
    # V-neck dip in studio background color
    d.polygon([(152, 54), (208, 54), (180, 125)], fill=(244, 244, 246))
    buf = BytesIO()
    im.save(buf, format=fmt)
    return buf.getvalue()


class PretrainedTryOn3DTests(unittest.TestCase):
    def test_segmentation_matches_full_resolution_argmax(self):
        logits = np.random.default_rng(7).standard_normal((18, 9, 7), dtype=np.float32)
        logits[1] = logits[0]
        image = np.zeros((111, 74, 3), dtype=np.uint8)
        session = Mock()
        session.run.return_value = [logits[None, ...]]
        service = TryOn3DService()
        with patch.object(service, "_get_session", return_value=(session, "input")):
            labels = service.segment_clothing(image)

        height, width = image.shape[:2]
        reference = np.stack([cv2.resize(scores, (width, height), interpolation=cv2.INTER_LINEAR) for scores in logits])
        np.testing.assert_array_equal(labels, np.argmax(reference, axis=0))
        self.assertEqual(labels.dtype, np.uint8)

    def test_disk_cache_hits_keep_the_in_memory_cache_bounded(self):
        with tempfile.TemporaryDirectory() as tmp, Image.new("RGB", (64, 64)) as image:
            cache_dir = Path(tmp)
            service = TryOn3DService(cache_dir=cache_dir)
            with patch("app.services.tryon_3d_service.hashlib.sha256") as hash_factory:
                for index in range(service._MEM_CACHE_LIMIT + 3):
                    key = f"demo-{index}"
                    (cache_dir / f"{key}.json").write_text('{"category_used":"dress"}', encoding="utf-8")
                    hash_factory.return_value.hexdigest.return_value = key
                    self.assertEqual(service.generate(image)["category_used"], "dress")

            self.assertEqual(len(service._mem_cache), service._MEM_CACHE_LIMIT)
            self.assertNotIn("demo-0", service._mem_cache)
            self.assertTrue((cache_dir / "demo-0.json").is_file())

    def test_category_resolution_supports_vi_en_and_fashionnet(self):
        self.assertEqual(resolve_3d_category("auto", "Daniela blouse", "Blouse", 1.4), "upper")
        self.assertEqual(resolve_3d_category("auto", "Teis dress", "Dress", 1.5), "dress")
        self.assertEqual(resolve_3d_category("auto", "Chân váy chữ A xếp ly", None, 1.2), "lower")
        self.assertEqual(resolve_3d_category("auto", "Quần jeans ống đứng", None, 1.4), "lower")
        self.assertEqual(resolve_3d_category("auto", "", "Trousers", 1.3), "lower")
        self.assertEqual(resolve_3d_category("dress", "Áo thun", "Blouse", 1.0), "dress")

    def test_status_endpoint_reports_pretrained_components_and_avatar_glb(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = TestClient(_create_test_app(Path(tmp)))
            resp = client.get("/v1/try-on-3d/status")
            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertTrue(body["available"])
            self.assertEqual(body["status"], "ready")
            self.assertTrue(body["avatar_glb_ready"])
            self.assertEqual(set(body["supported_categories"]), {"upper", "lower", "dress"})
            self.assertEqual(set(body["supported_body_shapes"]), set(BODY_SHAPE_MORPHS.keys()))
            self.assertIn("front", body["uv_layout"])
            self.assertIn("back", body["uv_layout"])
            self.assertIn("sleeve", body["uv_layout"])
            self.assertIn("complement", body["uv_layout"])

    def test_validation_rejects_missing_input_and_invalid_enums(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = TestClient(_create_test_app(Path(tmp)))
            # Missing both garment_image and garment_image_url
            r_missing = client.post("/v1/try-on-3d", data={"category": "upper"})
            self.assertEqual(r_missing.status_code, 422)

            raw = _make_synthetic_garment_bytes()
            r_bad_cat = client.post(
                "/v1/try-on-3d",
                files={"garment_image": ("top.png", raw, "image/png")},
                data={"category": "shoes"},
            )
            self.assertEqual(r_bad_cat.status_code, 422)

            r_bad_shape = client.post(
                "/v1/try-on-3d",
                files={"garment_image": ("top.png", raw, "image/png")},
                data={"category": "upper", "body_shape": "hexagon"},
            )
            self.assertEqual(r_bad_shape.status_code, 422)

    def test_post_upload_generates_1024_atlas_and_normal_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = TestClient(_create_test_app(Path(tmp)))
            raw = _make_synthetic_garment_bytes(short_sleeve=True)
            resp = client.post(
                "/v1/try-on-3d",
                files={"garment_image": ("summer_top.png", raw, "image/png")},
                data={
                    "category": "upper",
                    "garment_name": "Summer V-neck short sleeve blouse",
                    "body_shape": "pear",
                },
            )
            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertEqual(body["category_used"], "upper")
            self.assertEqual(body["back_texture_mode"], "sampled_fabric_approximation")
            self.assertIn("waist_v", body["structural_params"])
            self.assertEqual(body["body_shape_applied"], "pear")
            self.assertEqual(body["body_morph_scales"], BODY_SHAPE_MORPHS["pear"])
            self.assertEqual(body["structural_params"]["neckline_type"], "v_neck")
            self.assertIn(body["structural_params"]["sleeve_type"], ("short", "sleeveless", "three_quarter"))

            atlas_im = Image.open(BytesIO(b64decode(body["texture_atlas_base64"])))
            normal_im = Image.open(BytesIO(b64decode(body["normal_map_base64"])))
            cutout_im = Image.open(BytesIO(b64decode(body["garment_cutout_base64"])))
            self.assertEqual(atlas_im.size, (ATLAS_SIZE, ATLAS_SIZE))
            self.assertEqual(normal_im.size, (ATLAS_SIZE, ATLAS_SIZE))
            self.assertGreater(cutout_im.width, 32)

    def test_local_hm_catalog_url_resolution_for_dress(self):
        if resolve_hm_image_path("0823939001") is None:
            self.skipTest("Local H&M dataset image 0823939001.jpg not present")
        with tempfile.TemporaryDirectory() as tmp:
            client = TestClient(_create_test_app(Path(tmp)))
            resp = client.post(
                "/v1/try-on-3d",
                data={
                    "garment_image_url": "http://localhost:8000/v1/hm-images/0823939001.jpg",
                    "category": "auto",
                    "garment_name": "Teis dress",
                    "body_shape": "hourglass",
                },
            )
            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertEqual(body["category_used"], "dress")
            self.assertEqual(body["structural_params"]["neckline_type"], "v_neck")
            self.assertEqual(body["structural_params"]["sleeve_type"], "long")
            self.assertEqual(body["structural_params"]["hem_style"], "tiered_midi_dress")


    def test_flared_skirt_is_not_counted_as_long_sleeves(self):
        alpha = np.zeros((600, 360), np.uint8)
        cv2.fillPoly(alpha, [np.array([[135, 15], [225, 15], [260, 55], [245, 245],
                                      [320, 580], [40, 580], [115, 245], [100, 55]])], 255)
        self.assertEqual(_measure_sleeve_geometry(alpha, "dress")["type"], "sleeveless")
        cv2.fillPoly(alpha, [np.array([[105, 50], [45, 95], [45, 130], [110, 115], [125, 100]])], 255)
        cv2.fillPoly(alpha, [np.array([[255, 50], [315, 95], [315, 130], [250, 115], [235, 100]])], 255)
        before = _measure_sleeve_geometry(alpha, "dress")
        self.assertEqual(before["type"], "short")
        # Widening/lengthening only the skirt cannot change sleeve classification.
        extended = np.pad(alpha, ((0, 150), (0, 0)))
        cv2.fillPoly(extended, [np.array([[80, 350], [280, 350], [355, 740], [5, 740]])], 255)
        after = _measure_sleeve_geometry(extended, "dress")
        self.assertEqual(after["type"], "short")
        self.assertAlmostEqual(before["ratio"], after["ratio"])

    def test_short_sleeve_atlas_exposes_forearm_and_flattens_skin_normal(self):
        rgb = Image.open(BytesIO(_make_synthetic_garment_bytes(short_sleeve=True))).convert("RGB")
        arr = np.asarray(rgb)
        alpha = (np.max(np.abs(arr.astype(np.int16) - [244, 244, 246]), axis=2) > 20).astype(np.uint8) * 255
        rgba = np.dstack([arr, alpha])
        params = TryOn3DService._analyze_structural_params(rgba, "upper", "", {}, {})
        params.update(sleeve_type="short", sleeve_length_ratio=0.34)
        _, _, sleeve, skin = TryOn3DService._unwrap_torso_and_sleeve_strips(rgba, "upper", params, np.array([34, 62, 118], np.float32))
        # Lower half of sleeve tile is bare skin; upper cap retains blue fabric.
        self.assertGreater(float(sleeve[-80:, :, 0].mean()), float(sleeve[:60, :, 0].mean()) + 60)
        self.assertGreater(float(skin[850:950, 100:400].mean()), 0.9)

    @staticmethod
    def _buttoned_dress(waist_y=235):
        image = Image.new("RGBA", (300, 480), (244, 244, 246, 0))
        draw = ImageDraw.Draw(image)
        draw.polygon([(90, 10), (210, 10), (250, 75), (215, waist_y - 30),
                      (200, waist_y), (255, 470), (45, 470), (100, waist_y),
                      (85, waist_y - 30), (50, 75)], fill=(210, 201, 184, 255))
        draw.polygon([(135, 10), (165, 10), (150, 65)], fill=(244, 244, 246, 0))
        draw.rectangle((175, 70, 181, 450), fill=(80, 55, 35, 255))
        for y in range(90, 440, 55):
            draw.ellipse((171, y - 5, 185, y + 5), fill=(35, 20, 10, 255))
        draw.rectangle((100, waist_y - 5, 200, waist_y + 9), fill=(65, 35, 20, 255))
        return np.asarray(image)

    def test_back_fabric_does_not_repeat_front_buttons_belt_or_placket(self):
        garment = self._buttoned_dress()
        params = TryOn3DService._analyze_structural_params(garment, "dress", "", {}, {})
        dom, _ = TryOn3DService._extract_palette(garment)
        front, back, _, _ = TryOn3DService._unwrap_torso_and_sleeve_strips(garment, "dress", params, dom)
        self.assertGreater(int((front[:, :, 0] < 100).sum()), 500)
        self.assertEqual(int((back[:, :, 0] < 100).sum()), 0)
        np.testing.assert_array_equal(front[:, 0], back[:, 0])
        np.testing.assert_array_equal(front[:, -1], back[:, -1])
        self.assertEqual(back.shape, (ACTIVE_SIZE, ACTIVE_SIZE, 3))
        self.assertNotEqual(CACHE_SCHEMA_VERSION, b"tryon3d_v2_cuff_geometry_rmbg14_fashionnet_4quad_pbr")

    def test_waist_uv_tracks_belt_location_in_atlas_source_bounds(self):
        anchors = []
        for waist_y in (190, 245):
            garment = self._buttoned_dress(waist_y)
            top, bottom = _torso_vertical_bounds(garment[:, :, 3], "dress")
            anchor = _measure_dress_waist_v(garment)
            anchors.append(anchor)
            self.assertAlmostEqual(anchor, (waist_y - top) / (bottom - top), delta=0.035)
        self.assertGreater(anchors[1] - anchors[0], 0.08)

    def test_waist_uv_fallback_for_uniform_straight_garment(self):
        garment = np.full((400, 200, 4), [100, 120, 160, 255], dtype=np.uint8)
        self.assertEqual(_measure_dress_waist_v(garment), 0.38)

    def test_real_malta_back_has_no_dark_front_closures(self):
        paths = [resolve_hm_image_path(pid) for pid in ("0798969001", "0769755002")]
        if any(path is None or not path.is_file() for path in paths):
            self.skipTest("Local Malta catalog images are not installed")
        service = TryOn3DService()
        for path in paths:
            with self.subTest(product=path.stem), Image.open(path) as image:
                image = image.convert("RGB")
                image.thumbnail((1400, 1400))
                rgba, meta = service._extract_clean_garment_rgba(np.asarray(image), "dress")
                params = service._analyze_structural_params(rgba, "dress", "", {}, meta)
                dom, _ = service._extract_palette(rgba)
                front, back, _, _ = service._unwrap_torso_and_sleeve_strips(rgba, "dress", params, dom)
                self.assertGreater(params["waist_v"], 0.43)
                self.assertLess(params["waist_v"], 0.56)
                self.assertGreater(float((front[:, :, :].mean(axis=2) < 100).mean()), 0.003)
                self.assertLess(float((back[:, :, :].mean(axis=2) < 100).mean()), 0.0001)

    def test_real_catalog_sleeve_types_without_name_hints(self):
        from app.services.analyze_recommend_service import ROOT
        cases = [("0798969001", "dress", "short"), ("0823939001", "dress", "long"),
                 ("tee", "upper", "short")]
        paths = [ROOT / "uploads/ao1.png" if pid == "tee" else resolve_hm_image_path(pid) for pid, _, _ in cases]
        if any(path is None or not path.is_file() for path in paths):
            self.skipTest("Local catalog regression images are not installed")
        service = TryOn3DService()
        for (pid, slot, expected), path in zip(cases, paths):
            with self.subTest(product=pid), Image.open(path) as image:
                image = image.convert("RGB")
                image.thumbnail((1400, 1400))
                rgba, meta = service._extract_clean_garment_rgba(np.asarray(image), slot)
                result = service._analyze_structural_params(rgba, slot, "", {}, meta)
                self.assertEqual(result["sleeve_type"], expected)
                self.assertEqual(result["sleeve_length_ratio"], 1.0 if expected == "long" else 0.34)
                if pid == "0823939001":
                    # Its waist seam is above the cuffs: hanging sleeves must
                    # not push the torso/skirt source split down to the cuffs.
                    self.assertGreaterEqual(result["waist_v"], 0.26)
                    self.assertLess(result["waist_v"], 0.36)


if __name__ == "__main__":
    unittest.main()
