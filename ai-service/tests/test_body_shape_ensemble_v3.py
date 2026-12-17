"""Comprehensive Unit & Integration Tests for BodyShapeEnsembleV3, `analyze_shape_only`, and Borderline Log-Prob Fusion."""
from __future__ import annotations

from io import BytesIO
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import warnings

import joblib
import numpy as np
from PIL import Image

AI_SERVICE_DIR = Path(__file__).resolve().parent.parent
TESTS_DIR = Path(__file__).resolve().parent
for _p in (str(AI_SERVICE_DIR), str(TESTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from app.schemas.recommendation import Analysis
from app.services.analyze_recommend_service import (
    AnalyzeRecommendService,
    ModelUnavailableError,
    ROOT,
    UploadInputError,
)
from app.services.body_measurements_classifier import (
    CLASSES,
    classify_from_measurements,
    compute_measurement_probabilities,
    fuse_image_and_measurements,
)
from app.services.body_shape_ensemble_v3 import (
    ANATOMICAL_FEATURE_NAMES,
    BodyShapeEnsembleV3,
    BodyShapeMultiModalClassifierV3,
    DEFAULT_MODEL_DIR,
)
from body_outline_fixtures import outline_fixture
from training.body_shape_ensemble_v3.train_and_evaluate_v3 import build_and_verify_splits


def _png_bytes(width: int = 48, height: int = 96, color: str = "#4f6272") -> bytes:
    buf = BytesIO()
    Image.new("RGB", (width, height), color).save(buf, format="PNG")
    return buf.getvalue()


def _synthetic_feature_bundle(
    *,
    raw_person_count: int = 1,
    secondary_area_ratio: float = 0.0,
    lower_sil: float = 0.85,
    skirt_flare_slope: float = 0.02,
    loose_upper_ind: float = 0.01,
    arm_waist_prox: float = 0.0,
    pose_turn: float = 0.05,
    pose_override: dict | None = None,
    seg_override: dict | None = None,
) -> tuple[Image.Image, dict]:
    img, pose, seg = outline_fixture()
    p_use = pose_override if pose_override is not None else pose
    s_use = seg_override if seg_override is not None else seg
    rng = np.random.default_rng(42)
    feat = {
        "X_anat": rng.normal(0.9, 0.1, size=(len(ANATOMICAL_FEATURE_NAMES),)).astype(np.float32),
        "l3_bands": rng.normal(0.1, 0.05, size=(768,)).astype(np.float32),
        "ap_fg": rng.normal(0.1, 0.05, size=(512,)).astype(np.float32),
        "logits_square": np.array([-0.5, 2.4, 0.4, -0.2, -0.8], dtype=np.float32),
        "logits_crop": np.array([-0.4, 2.2, 0.3, -0.1, -0.7], dtype=np.float32),
        "logits_fg": np.array([-0.3, 2.1, 0.5, -0.2, -0.6], dtype=np.float32),
        "visual_ratios": {
            "shoulder_to_hip_ratio": 0.91,
            "chest_to_hip_ratio": 0.89,
            "waist_to_hip_ratio": 0.72,
            "waist_to_shoulder_ratio": 0.79,
            "skeletal_shoulder_to_hip_ratio": 0.94,
            "bodym_waist_to_hip_ratio": 0.76,
            "bodym_chest_to_hip_ratio": 0.91,
            "bodym_waist_to_chest_ratio": 0.84,
            "skirt_flare_slope": round(skirt_flare_slope, 4),
            "has_skirt_or_dress": 0.0,
        },
        "diagnostics": {
            "raw_person_count": raw_person_count,
            "secondary_area_ratio": secondary_area_ratio,
            "primary_pose": p_use,
            "primary_seg": s_use,
            "lower_silhouette_in_torso_units": lower_sil,
            "arm_waist_prox": arm_waist_prox,
            "pose_turn": pose_turn,
            "s_tilt": 1.0,
            "h_tilt": 1.0,
            "lean_deg": 1.0,
            "has_skirt_or_dress": 0.8 if skirt_flare_slope > 0.1 else 0.0,
            "skirt_flare_slope": skirt_flare_slope,
            "loose_upper_ind": loose_upper_ind,
            "elapsed_ms": 42.0,
        },
    }
    return img, feat


class TestZeroLeakageAndSavedArtifacts(unittest.TestCase):
    def test_zero_leakage_splits_invariants(self):
        splits = build_and_verify_splits()
        audit = splits["leakage_audit"]
        self.assertEqual(len(splits["train"]), 182)
        self.assertEqual(len(splits["valid"]), 32)
        self.assertEqual(len(splits["test31"]), 31)
        self.assertEqual(len(splits["test40_clean"]), 37)
        self.assertEqual(len(splits["test40_extended"]), 38)
        self.assertTrue(audit["zero_sha256_overlap"])
        self.assertTrue(audit["zero_dhash_le4_overlap"])
        self.assertTrue(audit["zero_family_overlap"])
        self.assertTrue(audit["zero_source_group_overlap"])

    def test_saved_v3_artifacts_and_evaluation_report(self):
        model_path = DEFAULT_MODEL_DIR / "model.joblib"
        meta_path = DEFAULT_MODEL_DIR / "metadata.json"
        eval_path = DEFAULT_MODEL_DIR / "evaluation_report_v3.json"
        self.assertTrue(model_path.is_file(), f"Missing {model_path}")
        self.assertTrue(meta_path.is_file(), f"Missing {meta_path}")
        self.assertTrue(eval_path.is_file(), f"Missing {eval_path}")

        with warnings.catch_warnings():
            warnings.simplefilter("error")
            clf = joblib.load(model_path)
        self.assertIsInstance(clf, BodyShapeMultiModalClassifierV3)

        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        self.assertEqual(meta["classes"], CLASSES)
        self.assertEqual(meta["anatomical_feature_names"], ANATOMICAL_FEATURE_NAMES)

        report = json.loads(eval_path.read_text(encoding="utf-8"))
        t40_comp = report["head_to_head_comparisons"]["test40_clean_37"]
        v3_t40 = t40_comp["body_shape_ensemble_v3"]
        v1_uncrop = t40_comp["resnet18_v1_uncropped"]
        v1_crop = t40_comp["resnet18_v1_person_crop"]
        self.assertGreater(v3_t40["accuracy"], v1_uncrop["accuracy"])
        self.assertGreater(v3_t40["macro_f1"], v1_uncrop["macro_f1"])
        self.assertGreater(v3_t40["balanced_accuracy"], v1_crop["balanced_accuracy"])
        self.assertLess(v3_t40["ece_10bin"], v1_crop["ece_10bin"])


class TestBodyShapeEnsembleV3Service(unittest.TestCase):
    def _make_stub_service(self, probs: list[float]) -> tuple[BodyShapeEnsembleV3, Mock]:
        extractor = Mock()
        service = BodyShapeEnsembleV3.__new__(BodyShapeEnsembleV3)
        service.model_dir = DEFAULT_MODEL_DIR
        service.metadata = {}
        service.extractor = extractor
        service.classifier = Mock()
        service.classifier.predict_proba = Mock(return_value=np.array([probs], dtype=np.float64))
        return service, extractor

    def test_rejects_no_person_and_ambiguous_group(self):
        service, extractor = self._make_stub_service([0.1, 0.6, 0.1, 0.1, 0.1])
        img, feat_none = _synthetic_feature_bundle(raw_person_count=0)
        extractor.extract.return_value = feat_none
        res_none = service.predict_image(img)
        self.assertEqual(res_none["predicted_shape"], "unknown")
        self.assertIsNone(res_none["confidence"])
        self.assertIn("no_person", res_none["unknown_reasons"])
        self.assertFalse(res_none["image_processing"]["rgb_invoked"])

        _, feat_grp = _synthetic_feature_bundle(raw_person_count=2, secondary_area_ratio=0.65)
        extractor.extract.return_value = feat_grp
        res_grp = service.predict_image(img)
        self.assertEqual(res_grp["predicted_shape"], "unknown")
        self.assertIn("ambiguous_people", res_grp["unknown_reasons"])

    def test_crouched_pose_is_rejected_even_with_lower_body_silhouette(self):
        service, extractor = self._make_stub_service([0.1, 0.6, 0.1, 0.1, 0.1])
        img, feat = _synthetic_feature_bundle(lower_sil=1.0, skirt_flare_slope=0.2)
        points = feat["diagnostics"]["primary_pose"]["persons"][0]["keypoints"]
        points[13].update(x=296.0, y=286.0)
        points[14].update(x=108.0, y=292.0)
        extractor.extract.return_value = feat

        result = service.predict_image(img)

        self.assertEqual(result["image_processing"]["status"], "input_rejected")
        self.assertEqual(result["image_processing"]["reasons"], ["non_standing_pose"])
        service.classifier.predict_proba.assert_not_called()

    def test_silhouette_can_replace_hidden_knees_only_for_a_dress_or_skirt(self):
        service, extractor = self._make_stub_service([0.1, 0.6, 0.1, 0.1, 0.1])
        img, feat = _synthetic_feature_bundle(lower_sil=1.0)
        points = feat["diagnostics"]["primary_pose"]["persons"][0]["keypoints"]
        for point in points[13:]:
            point["reliable"] = False
        extractor.extract.return_value = feat

        rejected = service.predict_image(img)
        self.assertIn("insufficient_lower_body_evidence", rejected["image_processing"]["reasons"])
        service.classifier.predict_proba.assert_not_called()

        feat["diagnostics"]["has_skirt_or_dress"] = 0.8
        accepted = service.predict_image(img)
        self.assertTrue(accepted["image_processing"]["rgb_invoked"])

    def test_exact_tie_returns_unknown(self):
        service, extractor = self._make_stub_service([0.35, 0.35, 0.10, 0.10, 0.10])
        img, feat = _synthetic_feature_bundle()
        extractor.extract.return_value = feat
        res = service.predict_image(img)
        self.assertEqual(res["predicted_shape"], "unknown")
        self.assertIsNone(res["confidence"])
        self.assertEqual(res["unknown_reasons"], ["top1_not_unique"])

    def test_skirt_flare_and_loose_garment_attenuate_high_reliability(self):
        service, extractor = self._make_stub_service([0.04, 0.72, 0.10, 0.08, 0.06])
        img, feat = _synthetic_feature_bundle(skirt_flare_slope=0.20, loose_upper_ind=0.12)
        extractor.extract.return_value = feat
        res = service.predict_image(img)
        self.assertEqual(res["predicted_shape"], "pear")
        self.assertAlmostEqual(res["confidence"], 0.72, places=5)
        self.assertEqual(res["reliability_level"], "medium")
        self.assertIn("flared_skirt_or_dress_detected_compensated", res["warning_codes"])
        self.assertIn("loose_garment_contour_attenuated", res["warning_codes"])
        self.assertTrue(math.isclose(sum(res["class_probabilities"].values()), 1.0, abs_tol=1e-4))

    def test_real_4_backbone_end_to_end_smoke_inference(self):
        sample_dir = ROOT / "datasets" / "body_shape_classification" / "cleaned_v1" / "valid" / "hourglass"
        sample_img = sorted(sample_dir.glob("*.*"))[0]
        service = BodyShapeEnsembleV3()
        out = service.predict_image(sample_img)
        self.assertEqual(out["status"], "completed")
        self.assertIn(out["predicted_shape"], CLASSES + ["unknown"])
        self.assertFalse(out["shape_verified"])
        self.assertFalse(out["confidence_is_accuracy"])
        if out["predicted_shape"] != "unknown":
            self.assertIsNotNone(out["class_probabilities"])
            self.assertEqual(set(out["class_probabilities"].keys()), set(CLASSES))
            self.assertTrue(math.isclose(sum(out["class_probabilities"].values()), 1.0, abs_tol=1e-4))


class TestAnalyzeShapeOnlyAdapter(unittest.TestCase):
    def setUp(self):
        (ROOT / "uploads").mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="_v3_test_", dir=ROOT / "uploads")
        self.bases = tuple(Path(self.temp.name) / str(i) for i in range(3))
        self.legacy_factory = Mock(side_effect=AssertionError("Legacy H&M session must NOT be loaded in ensemble_v3 mode!"))
        self.v3_mock = Mock()
        self.v3_mock.predict_image.return_value = {
            "status": "completed",
            "image_processing": {"status": "processed_reference", "rgb_invoked": True, "reasons": []},
            "predicted_shape": "hourglass",
            "confidence": 0.64,
            "reliability_level": "high",
            "prediction_kind": "reference_prediction",
            "shape_verified": False,
            "confidence_is_accuracy": False,
            "warnings": ["Dự đoán tham khảo V3."],
            "warning_codes": ["reference_prediction_not_verified_anatomy"],
            "unknown_reasons": [],
            "class_probabilities": {
                "apple": 0.05,
                "pear": 0.12,
                "hourglass": 0.64,
                "rectangle": 0.11,
                "inverted_triangle": 0.08,
            },
            "visual_ratios": {"waist_to_hip_ratio": 0.71, "shoulder_to_hip_ratio": 1.01},
        }
        self.v3_factory = Mock(return_value=self.v3_mock)
        self.service = AnalyzeRecommendService(self.legacy_factory, self.bases, v3_factory=self.v3_factory)

    def tearDown(self):
        self.service.close()
        self.temp.cleanup()

    def assert_clean_temp(self):
        for b in self.bases:
            self.assertFalse(b.exists() and any(b.iterdir()))

    def test_analyze_shape_only_skips_legacy_hm_session_and_caches_v3(self):
        r1 = self.service.analyze_shape_only(BytesIO(_png_bytes()), "image/png")
        r2 = self.service.analyze_shape_only(BytesIO(_png_bytes()), "image/png")
        self.legacy_factory.assert_not_called()
        self.v3_factory.assert_called_once()
        self.assertEqual(r1["predicted_shape"], "hourglass")
        self.assertEqual(r2["confidence"], 0.64)
        self.assertIn("class_probabilities", r1)
        self.assertIn("visual_ratios", r1)
        self.assert_clean_temp()

    def test_analyze_shape_only_upload_validation_errors(self):
        with self.assertRaises(UploadInputError) as ctx_mime:
            self.service.analyze_shape_only(BytesIO(_png_bytes()), "text/plain")
        self.assertEqual(ctx_mime.exception.status, 415)

        with self.assertRaises(UploadInputError) as ctx_empty:
            self.service.analyze_shape_only(BytesIO(b""), "image/png")
        self.assertEqual(ctx_empty.exception.status, 422)

        with self.assertRaises(UploadInputError) as ctx_bad:
            self.service.analyze_shape_only(BytesIO(b"corrupt_bytes"), "image/png")
        self.assertEqual(ctx_bad.exception.status, 422)

        with self.assertRaises(UploadInputError) as ctx_big:
            self.service.analyze_shape_only(BytesIO(b"x" * (10 * 1024 * 1024 + 1)), "image/png")
        self.assertEqual(ctx_big.exception.status, 413)
        self.v3_factory.assert_not_called()
        self.assert_clean_temp()

    def test_analyze_shape_only_model_unavailable_and_legacy_fallback(self):
        bad_service = AnalyzeRecommendService(
            self.legacy_factory,
            self.bases,
            v3_factory=Mock(side_effect=FileNotFoundError("missing")),
        )
        with self.assertRaises(ModelUnavailableError):
            bad_service.analyze_shape_only(BytesIO(_png_bytes()), "image/png")
        self.assert_clean_temp()

        # Verify BODY_SHAPE_ENGINE=legacy_v2 delegates cleanly to self.analyze()
        with patch.dict(os.environ, {"BODY_SHAPE_ENGINE": "legacy_v2"}):
            with patch.object(
                self.service,
                "analyze",
                return_value={
                    "status": "completed",
                    "image_processing": {"status": "processed_reference", "rgb_invoked": True, "reasons": []},
                    "predicted_shape": "rectangle",
                    "confidence": 0.52,
                    "reliability_level": "low",
                    "prediction_kind": "reference_prediction",
                    "shape_verified": False,
                    "confidence_is_accuracy": False,
                    "warnings": [],
                    "warning_codes": [],
                    "unknown_reasons": [],
                    "recommendation_mode": "preferences_only",
                    "recommendations": {},
                },
            ) as mock_legacy:
                out = self.service.analyze_shape_only(BytesIO(_png_bytes()), "image/png")
                mock_legacy.assert_called_once()
                self.assertEqual(out["predicted_shape"], "rectangle")
                self.assertIsNone(out["class_probabilities"])


class TestBorderlineMeasurementLogProbFusion(unittest.TestCase):
    def test_borderline_pear_hourglass_resolved_smoothly_by_v3_probabilities(self):
        # B=85, W=69, H=90 -> diff_bh = -5.0cm, diff_bw = 16 < 17, diff_hw = 21 >= 14 -> borderline Pear!
        meas = classify_from_measurements(bust=85.0, waist=69.0, hip=90.0)
        self.assertTrue(meas.is_borderline)
        self.assertEqual(meas.predicted_shape, "pear")

        m_probs = compute_measurement_probabilities(meas)
        self.assertIsNotNone(m_probs)
        self.assertTrue(math.isclose(sum(m_probs.values()), 1.0, abs_tol=1e-5))

        # Strong V3 visual evidence of balanced shoulders + clear waist indent -> Hourglass
        v3_img = {
            "predicted_shape": "hourglass",
            "confidence": 0.72,
            "reliability_level": "high",
            "class_probabilities": {
                "apple": 0.03,
                "pear": 0.12,
                "hourglass": 0.72,
                "rectangle": 0.08,
                "inverted_triangle": 0.05,
            },
        }
        fused = fuse_image_and_measurements(v3_img, meas)
        self.assertEqual(fused["predicted_shape"], "hourglass")
        self.assertEqual(fused["analysis_method"], "hybrid_fusion")
        self.assertEqual(fused["body_shape_source"], "hybrid")
        # Validate strict Pydantic `Analysis` contract compatibility (`extra='forbid'`)
        validated = Analysis.model_validate(
            {
                "predicted_shape": fused["predicted_shape"],
                "confidence": fused["confidence"],
                "reliability_level": fused["reliability_level"],
                "prediction_kind": "hybrid_prediction",
                "shape_verified": fused["shape_verified"],
                "confidence_is_accuracy": False,
                "warnings": fused["warnings"],
                "warning_codes": [],
                "unknown_reasons": [],
                "reasons": fused["reasons"],
                "analysis_method": fused["analysis_method"],
                "measurement_ratios": fused["measurement_ratios"],
                "body_shape_source": fused["body_shape_source"],
            }
        )
        self.assertEqual(validated.predicted_shape, "hourglass")

        # Symmetric check: B=88, W=64, H=93 -> borderline Hourglass (lai Quả Lê) resolved to Pear by strong V3 Pear evidence
        meas_hg_pear = classify_from_measurements(bust=88.0, waist=64.0, hip=93.0)
        self.assertTrue(meas_hg_pear.is_borderline)
        self.assertEqual(meas_hg_pear.predicted_shape, "hourglass")
        v3_pear = {
            "predicted_shape": "pear",
            "confidence": 0.74,
            "reliability_level": "high",
            "class_probabilities": {
                "apple": 0.03,
                "pear": 0.74,
                "hourglass": 0.12,
                "rectangle": 0.07,
                "inverted_triangle": 0.04,
            },
        }
        fused_pear = fuse_image_and_measurements(v3_pear, meas_hg_pear)
        self.assertEqual(fused_pear["predicted_shape"], "pear")

    def test_borderline_fusion_vetoes_anatomically_impossible_image_class(self):
        # B=85, W=69, H=90 (WHR=0.767, diff_bh=-5.0 -> borderline Pear, anatomically incompatible with Apple!)
        meas = classify_from_measurements(bust=85.0, waist=69.0, hip=90.0)
        noisy_v3_img = {
            "predicted_shape": "apple",
            "confidence": 0.56,
            "reliability_level": "medium",
            "class_probabilities": {
                "apple": 0.56,
                "pear": 0.20,
                "hourglass": 0.12,
                "rectangle": 0.07,
                "inverted_triangle": 0.05,
            },
        }
        fused = fuse_image_and_measurements(noisy_v3_img, meas)
        self.assertNotEqual(fused["predicted_shape"], "apple")
        self.assertEqual(fused["predicted_shape"], "pear")

    def test_non_borderline_direct_measurements_override_conflicting_v3_photo(self):
        # Clear textbook Apple: B=96, W=94, H=96 (is_borderline == False)
        meas = classify_from_measurements(bust=96.0, waist=94.0, hip=96.0)
        self.assertFalse(meas.is_borderline)
        self.assertEqual(meas.predicted_shape, "apple")

        conflicting_v3_img = {
            "predicted_shape": "hourglass",
            "confidence": 0.82,
            "reliability_level": "high",
            "class_probabilities": {
                "apple": 0.04,
                "pear": 0.04,
                "hourglass": 0.82,
                "rectangle": 0.05,
                "inverted_triangle": 0.05,
            },
        }
        fused = fuse_image_and_measurements(conflicting_v3_img, meas)
        self.assertEqual(fused["predicted_shape"], "apple")
        self.assertEqual(fused["reliability_level"], "medium")


if __name__ == "__main__":
    unittest.main()
