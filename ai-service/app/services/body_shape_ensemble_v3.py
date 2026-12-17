"""Multi-Modal Pre-Trained Ensemble V3 for RGB Body Shape Classification (AI 3.4).

Fuses four local pre-trained backbones without modifying any baseline weights:
1. ResNet18 (`models/body_shape_baseline/resnet18_v1/best.pt`):
   - Square 1:1 Portrait Crop TTA (matches `cleaned_v1` square framing without hard letterbox bars)
   - Tight Person Crop TTA + Foreground-Softened RGB TTA (softens cluttered background toward ImageNet gray)
   - Frozen ImageNet `layer3` 3-band spatial features (`upper`, `waist`, `hip`) + within-image spatial contrasts
   - Penultimate `avgpool` 512-D features projected via regularized train-only PCA + LogisticRegression
2. SegFormer-B2-Clothes (`weights/segformer_b2_clothes.onnx`, ONNXRuntime CPU):
   - 18-class human parsing (`Upper-clothes=4, Skirt=5, Pants=6, Dress=7, Belt=8, Face=11, Legs=12,13, Arms=14,15, Hair=2, Bag=16`)
   - Arm-free, bag-free, hair-free torso silhouette & multi-band widths (shoulder, chest, dynamic min waist, symmetric waist, abdomen, hip, thigh)
   - Skirt/dress flare compensation (`has_skirt_or_dress`, `skirt_flare_slope`, `sf_hip_w_comp`) & `loose_upper_ind`
3. YOLOv8n-Pose + YOLOBodyGeometryAnalyzerV2 (`weights/yolov8n-pose.pt`, `weights/yolov8n-seg.pt`):
   - Clothing-invariant skeletal joint ratios (`kp_sh_ratio`, `kp_torso_aspect`, `kp_torso_to_hip`, `kp_leg_to_torso`)
   - Pose turn/tilt, arm-torso proximity, and `YOLOBodyGeometryAnalyzerV2` silhouette ratios
4. MobileNetV3-Small BodyM 3D-Scan Regressor (`models/bodym_ratio_baseline/mobilenetv3_small_v1/best.pt`):
   - Continuous 3D-scan-trained `bodym_waist_hip`, `bodym_chest_hip`, and derived `bodym_waist_chest` on clean silhouettes
"""
from __future__ import annotations

from collections import Counter
import json
import math
from pathlib import Path
import time
from typing import Any

import cv2
import joblib
import numpy as np
import onnxruntime as ort
from PIL import Image
from scipy.special import softmax
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.decomposition import PCA
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import Normalizer, PolynomialFeatures, RobustScaler, StandardScaler
import torch

from app.services.person_segmenter import PersonSegmenter
from app.services.pose_detector import PoseDetector
from app.utils.image_utils import load_image
from experiments.rgb_bodym_v1.pipeline import BodyMRatioPredictor
from experiments.rgb_shape_flexible_v1.pipeline import RGBShapePredictor
from experiments.rgb_shape_flexible_v1.policy import assess_rgb
from experiments.yolo_geometry_v2.yolo_body_geometry_v2 import YOLOBodyGeometryAnalyzerV2

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL_DIR = ROOT / "models" / "body_shape_ensemble_v3"

CLASSES: list[str] = [
    "apple",
    "pear",
    "hourglass",
    "rectangle",
    "inverted_triangle",
]

ANATOMICAL_FEATURE_NAMES: list[str] = [
    # SegFormer multi-band & flare-compensated torso ratios (20)
    "sf_sh_comp",
    "sf_ch_comp",
    "sf_wh_comp",
    "sf_ws",
    "sf_wc",
    "sf_sym_wh",
    "sf_sym_ws",
    "sf_ab_waist",
    "sf_ab_hip",
    "sf_ab_sh",
    "sf_hip_thigh",
    "sf_dual_indent",
    "sf_sym_dual_indent",
    "sf_sh_balance",
    "sf_upper_lower_dom",
    "sf_bmi_proxy",
    "sf_waist_pct",
    "has_skirt_or_dress",
    "skirt_flare_slope",
    "loose_upper_ind",
    # YOLOv8n-Pose skeletal + YOLOBodyGeometryAnalyzerV2 ratios (7)
    "kp_sh_ratio",
    "kp_torso_aspect",
    "kp_torso_to_hip",
    "kp_leg_to_torso",
    "yv2_sh",
    "yv2_wh",
    "yv2_ws",
    # MobileNetV3-Small BodyM 3D-Scan continuous ratios (6)
    "bm_nat_wh",
    "bm_nat_ch",
    "bm_nat_wc",
    "bm_can_wh",
    "bm_can_ch",
    "bm_can_indent",
]


def _bbox_iou(b1: list[float] | tuple[float, ...], b2: list[float] | tuple[float, ...]) -> float:
    x1 = max(float(b1[0]), float(b2[0]))
    y1 = max(float(b1[1]), float(b2[1]))
    x2 = min(float(b1[2]), float(b2[2]))
    y2 = min(float(b1[3]), float(b2[3]))
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    a1 = max(1.0, (float(b1[2]) - float(b1[0])) * (float(b1[3]) - float(b1[1])))
    a2 = max(1.0, (float(b2[2]) - float(b2[0])) * (float(b2[3]) - float(b2[1])))
    return float(inter / (a1 + a2 - inter + 1e-6))


def _keep_torso_component(mask: np.ndarray, sx: float, sy: float, hx: float, hy: float) -> np.ndarray:
    u8 = mask.astype(np.uint8)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(u8, connectivity=8)
    if num_labels <= 1:
        return mask
    h, w = mask.shape
    spine_labels: Counter[int] = Counter()
    for alpha in np.linspace(0.05, 0.98, 12):
        px = int(np.clip(round(sx + alpha * (hx - sx)), 0, w - 1))
        py = int(np.clip(round(sy + alpha * (hy - sy)), 0, h - 1))
        for dx in (-4, 0, 4):
            qx = int(np.clip(px + dx, 0, w - 1))
            lb = int(labels[py, qx])
            if lb > 0:
                spine_labels[lb] += 1
    if spine_labels:
        best_lb = spine_labels.most_common(1)[0][0]
        best_area = stats[best_lb, cv2.CC_STAT_AREA]
        keep = labels == best_lb
        for lb in range(1, num_labels):
            if lb == best_lb:
                continue
            if stats[lb, cv2.CC_STAT_AREA] >= 0.22 * best_area:
                top_y = stats[lb, cv2.CC_STAT_TOP]
                bot_y = top_y + stats[lb, cv2.CC_STAT_HEIGHT]
                if bot_y > sy and top_y < hy + 0.35 * (hy - sy):
                    keep |= labels == lb
        return keep
    largest_lb = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    return labels == largest_lb


def _measure_band_profile(
    mask: np.ndarray,
    sy: float,
    hy: float,
    sx: float,
    hx: float,
    torso_h: float,
    max_half_w: float,
    core_connect_half_w: float,
    t_min: float,
    t_max: float,
) -> tuple[list[float], list[float], list[float]]:
    """Measure smoothed full outer span and symmetric core span across relative torso band [t_min, t_max]."""
    h, w = mask.shape
    y0 = max(0, int(round(sy + t_min * torso_h)))
    y1 = min(h - 1, int(round(sy + t_max * torso_h)))
    if y1 < y0:
        return [], [], []

    raw_rows = []
    for y in range(y0, y1 + 1):
        t = (y - sy) / max(torso_h, 1e-4)
        cx = sx + t * (hx - sx)
        xl = max(0, int(round(cx - max_half_w)))
        xr = min(w, int(round(cx + max_half_w)))
        if xr <= xl + 4:
            continue
        row = mask[y, xl:xr]
        if not np.any(row):
            continue
        edges = np.diff(np.pad(row.astype(np.int8), (1, 1)))
        starts = np.flatnonzero(edges == 1) + xl
        ends = np.flatnonzero(edges == -1) - 1 + xl
        valid_s, valid_e = [], []
        for s, e in zip(starts, ends):
            dist_to_cx = 0.0 if (s <= cx <= e) else min(abs(s - cx), abs(e - cx))
            if dist_to_cx <= core_connect_half_w and (e - s + 1) >= 4:
                valid_s.append(s)
                valid_e.append(e)
        if not valid_s:
            continue
        left_x = float(min(valid_s))
        right_x = float(max(valid_e))
        fw = right_x - left_x + 1.0
        lh = max(2.0, cx - left_x)
        rh = max(2.0, right_x - cx)
        sym_w = 2.0 * min(lh, rh) + 1.0
        raw_rows.append((t, fw, sym_w))

    if not raw_rows:
        return [], [], []

    fws = [r[1] for r in raw_rows]
    sws = [r[2] for r in raw_rows]
    ts = [r[0] for r in raw_rows]
    sm_fw, sm_sw = [], []
    for i in range(len(raw_rows)):
        lo, hi = max(0, i - 2), min(len(raw_rows), i + 3)
        sm_fw.append(float(np.median(fws[lo:hi])))
        sm_sw.append(float(np.median(sws[lo:hi])))
    return sm_fw, sm_sw, ts


def make_square_portrait_crop(img: Image.Image, bx: list[float] | tuple[float, ...]) -> Image.Image:
    """Create a 1:1 square portrait centered on primary person (h_fill ~ 0.90) matching `cleaned_v1` framing.
    Extends narrow frames via softly blurred border reflection so `Letterbox(224)` never creates hard gray bars.
    """
    arr = np.asarray(img)
    h, w = arr.shape[:2]
    bw = max(16.0, float(bx[2]) - float(bx[0]))
    bh = max(16.0, float(bx[3]) - float(bx[1]))
    cx = 0.5 * (float(bx[0]) + float(bx[2]))
    cy = 0.5 * (float(bx[1]) + float(bx[3]))

    side = int(round(max(bh / 0.90, bw / 0.82, 64.0)))
    y1 = int(round(cy - 0.51 * side))
    y2 = y1 + side
    if side <= h:
        if y1 < 0:
            y2 -= y1
            y1 = 0
        if y2 > h:
            y1 -= (y2 - h)
            y2 = h

    x1 = int(round(cx - 0.50 * side))
    x2 = x1 + side
    if side <= w:
        if x1 < 0:
            x2 -= x1
            x1 = 0
        if x2 > w:
            x1 -= (x2 - w)
            x2 = w

    pad_t = max(0, -y1)
    pad_b = max(0, y2 - h)
    pad_l = max(0, -x1)
    pad_r = max(0, x2 - w)

    iy1, iy2 = max(0, y1), min(h, y2)
    ix1, ix2 = max(0, x1), min(w, x2)
    core = arr[iy1:iy2, ix1:ix2]

    if pad_t > 0 or pad_b > 0 or pad_l > 0 or pad_r > 0:
        padded = cv2.copyMakeBorder(core, pad_t, pad_b, pad_l, pad_r, borderType=cv2.BORDER_REFLECT_101)
        blurred = cv2.GaussianBlur(padded, (25, 25), 8.0)
        neutral = np.array([128.0, 122.0, 114.0], dtype=np.float32).reshape(1, 1, 3)
        soft_pad = np.clip(0.65 * blurred.astype(np.float32) + 0.35 * neutral, 0, 255).astype(np.uint8)
        soft_pad[pad_t:pad_t + core.shape[0], pad_l:pad_l + core.shape[1]] = core
        sq = soft_pad
    else:
        sq = core
    return Image.fromarray(sq)


def add_layer3_spatial_contrasts(l3_bands: np.ndarray) -> np.ndarray:
    """Append illumination/fabric-invariant spatial band contrasts (upper-hip, waist-mid) to 768-D layer3 bands."""
    single = l3_bands.ndim == 1
    arr = l3_bands[None, :] if single else l3_bands
    upper = arr[:, :256]
    waist = arr[:, 256:512]
    hip = arr[:, 512:768]
    out = np.hstack([upper, waist, hip, upper - hip, waist - 0.5 * (upper + hip)]).astype(np.float32)
    return out[0] if single else out


class BodyShapeMultiModalFeatureExtractor:
    """Extracts 4-backbone multi-modal visual, semantic-parsing, skeletal, and 3D-ratio features."""

    def __init__(self, root: Path = ROOT):
        self.root = Path(root)
        torch.set_num_threads(4)
        self.pose_det = PoseDetector()
        self.seg_det = PersonSegmenter(confidence=0.35)
        self.seg_det_low = PersonSegmenter(confidence=0.20)
        self.geo_v2 = YOLOBodyGeometryAnalyzerV2()
        self.bodym = BodyMRatioPredictor()
        self.rgb_v1 = RGBShapePredictor()

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 4
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        sf_path = self.root / "weights" / "segformer_b2_clothes.onnx"
        if not sf_path.is_file():
            raise FileNotFoundError(f"Missing SegFormer weights: {sf_path}")
        self.segformer = ort.InferenceSession(
            str(sf_path),
            sess_options=opts,
            providers=["CPUExecutionProvider"],
        )
        self.sf_input_name = self.segformer.get_inputs()[0].name

    @staticmethod
    def _mask_to_bodym_tensor(mask_bool: np.ndarray, flip: bool = False) -> torch.Tensor:
        pil_m = Image.fromarray(mask_bool.astype(np.uint8) * 255, mode="L")
        if flip:
            pil_m = pil_m.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        sc = 256.0 / max(pil_m.size)
        rw = max(1, round(pil_m.width * sc))
        rh = max(1, round(pil_m.height * sc))
        res_m = pil_m.resize((rw, rh), Image.Resampling.NEAREST)
        canvas = Image.new("L", (256, 256), 0)
        canvas.paste(res_m, ((256 - rw) // 2, (256 - rh) // 2))
        x = torch.from_numpy(np.array(canvas, dtype=np.float32) / 255.0).unsqueeze(0).repeat(3, 1, 1)
        mean = torch.tensor([0.485, 0.456, 0.406])[:, None, None]
        std = torch.tensor([0.229, 0.224, 0.225])[:, None, None]
        return (x - mean) / std

    @torch.inference_mode()
    def extract(self, img: Image.Image) -> dict[str, Any]:
        t0 = time.perf_counter()
        if img.mode != "RGB":
            img = img.convert("RGB")
        w, h = img.size
        rgb_np = np.asarray(img)

        # 1. YOLOv8-Pose + YOLOv8-Seg primary subject detection
        pose = self.pose_det.analyze(img)
        seg = self.seg_det.segment(img)
        if not seg["instances"] and pose["persons"]:
            seg = self.seg_det_low.segment(img)

        persons = pose.get("persons", [])
        instances = seg.get("instances", [])

        primary_person = None
        secondary_area_ratio = 0.0
        if persons:
            scored = []
            for p in persons:
                bx_p = p["bbox_xyxy"]
                area = max(1.0, (bx_p[2] - bx_p[0]) * (bx_p[3] - bx_p[1]))
                cx = 0.5 * (bx_p[0] + bx_p[2])
                c_wt = 1.0 - 0.30 * abs(cx / max(w, 1) - 0.5)
                scored.append((area * (0.5 + 0.5 * float(p.get("confidence", 0.0))) * c_wt, area, p))
            scored.sort(key=lambda z: -z[0])
            primary_person = scored[0][2]
            if len(scored) > 1:
                secondary_area_ratio = float(scored[1][1] / max(scored[0][1], 1.0))

        primary_inst = None
        if primary_person is not None and instances:
            pbox = primary_person["bbox_xyxy"]
            best_iou, best_inst = -1.0, None
            for inst in instances:
                iou = _bbox_iou(pbox, inst["bbox_xyxy"])
                if iou > best_iou:
                    best_iou, best_inst = iou, inst
            if best_iou >= 0.25:
                primary_inst = best_inst
        elif instances:
            primary_inst = max(
                instances,
                key=lambda ins: (ins["bbox_xyxy"][2] - ins["bbox_xyxy"][0]) * (ins["bbox_xyxy"][3] - ins["bbox_xyxy"][1]),
            )

        primary_pose = dict(
            pose,
            person_count=1 if primary_person is not None else 0,
            persons=[primary_person] if primary_person is not None else [],
        )
        primary_seg = dict(seg, instances=[primary_inst] if primary_inst is not None else [])
        geo_res = self.geo_v2.analyze(img, primary_pose, primary_seg)

        if primary_person is not None:
            bx = list(primary_person["bbox_xyxy"])
            if primary_inst is not None and primary_inst.get("mask") is not None:
                ys_m, xs_m = np.nonzero(primary_inst["mask"])
                if len(xs_m) > 20:
                    bx = [
                        min(bx[0], float(xs_m.min())),
                        min(bx[1], float(ys_m.min())),
                        max(bx[2], float(xs_m.max())),
                        max(bx[3], float(ys_m.max())),
                    ]
        elif primary_inst is not None:
            bx = list(primary_inst["bbox_xyxy"])
        else:
            bx = [0.0, 0.0, float(w), float(h)]

        bw_box = max(16.0, bx[2] - bx[0])
        bh_box = max(16.0, bx[3] - bx[1])

        # 2. SegFormer-B2-Clothes 18-class semantic parsing
        px1 = max(0, int(round(bx[0] - 0.10 * bw_box)))
        py1 = max(0, int(round(bx[1] - 0.05 * bh_box)))
        px2 = min(w, int(round(bx[2] + 0.10 * bw_box)))
        py2 = min(h, int(round(bx[3] + 0.05 * bh_box)))
        if px2 <= px1 + 8 or py2 <= py1 + 8:
            px1, py1, px2, py2 = 0, 0, w, h
        parse_rgb = rgb_np[py1:py2, px1:px2]
        ph, pw = parse_rgb.shape[:2]

        sf_inp = cv2.resize(parse_rgb, (384, 512), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0
        sf_inp = (
            (sf_inp - np.array([0.485, 0.456, 0.406], dtype=np.float32))
            / np.array([0.229, 0.224, 0.225], dtype=np.float32)
        ).transpose(2, 0, 1)[None, ...]
        sf_logits = self.segformer.run(None, {self.sf_input_name: sf_inp})[0][0]
        up_logits = np.empty((sf_logits.shape[0], ph, pw), dtype=np.float32)
        for c_i in range(sf_logits.shape[0]):
            up_logits[c_i] = cv2.resize(sf_logits[c_i], (pw, ph), interpolation=cv2.INTER_LINEAR)
        parsing = np.argmax(up_logits, axis=0).astype(np.uint8)

        yolo_mask_full = (
            np.asarray(primary_inst["mask"], dtype=bool)
            if (primary_inst is not None and primary_inst.get("mask") is not None)
            else None
        )
        yolo_mask_crop = yolo_mask_full[py1:py2, px1:px2] if yolo_mask_full is not None else None

        sf_fg = (parsing > 0) & (parsing != 16)
        if yolo_mask_crop is not None and yolo_mask_crop.shape == (ph, pw):
            clean_person_crop = (sf_fg | yolo_mask_crop) & (parsing != 16)
        else:
            clean_person_crop = sf_fg

        clean_person_full = np.zeros((h, w), dtype=bool)
        clean_person_full[py1:py2, px1:px2] = clean_person_crop

        # 3. Backbone 1 — ResNet18 Multi-View TTA (Square 1:1 Portrait + Tight Person Crop + FG-Softened Crop)
        pbox_orig = primary_person["bbox_xyxy"] if primary_person is not None else bx
        sq_pil = make_square_portrait_crop(img, pbox_orig)

        rx1 = max(0, int(pbox_orig[0] - 0.04 * (pbox_orig[2] - pbox_orig[0])))
        ry1 = max(0, int(pbox_orig[1] - 0.02 * (pbox_orig[3] - pbox_orig[1])))
        rx2 = min(w, int(pbox_orig[2] + 0.04 * (pbox_orig[2] - pbox_orig[0])))
        ry2 = min(h, int(pbox_orig[3] + 0.02 * (pbox_orig[3] - pbox_orig[1])))
        if rx2 <= rx1 + 8 or ry2 <= ry1 + 8:
            rx1, ry1, rx2, ry2 = 0, 0, w, h

        crop_pil = img.crop((rx1, ry1, rx2, ry2))
        crop_arr = np.asarray(crop_pil, dtype=np.float32)
        alpha_crop = clean_person_full[ry1:ry2, rx1:rx2].astype(np.float32)
        if alpha_crop.mean() > 0.05:
            alpha_soft = cv2.GaussianBlur(alpha_crop, (9, 9), 2.2)[:, :, None]
            bg_gray = np.array([124.0, 116.0, 104.0], dtype=np.float32).reshape(1, 1, 3)
            fg_arr = alpha_soft * crop_arr + (1.0 - alpha_soft) * (0.18 * crop_arr + 0.82 * bg_gray)
            fg_crop_pil = Image.fromarray(np.clip(fg_arr, 0, 255).astype(np.uint8))
        else:
            fg_crop_pil = crop_pil

        views = [
            sq_pil,
            sq_pil.transpose(Image.Transpose.FLIP_LEFT_RIGHT),
            crop_pil,
            crop_pil.transpose(Image.Transpose.FLIP_LEFT_RIGHT),
            fg_crop_pil,
            fg_crop_pil.transpose(Image.Transpose.FLIP_LEFT_RIGHT),
        ]
        batch_t = torch.stack([self.rgb_v1.transform(v) for v in views], dim=0)
        l3_buf: list[torch.Tensor] = []
        ap_buf: list[torch.Tensor] = []
        h_l3 = self.rgb_v1.model.layer3.register_forward_hook(lambda m, a, out: l3_buf.append(out))
        h_ap = self.rgb_v1.model.avgpool.register_forward_hook(lambda m, a, out: ap_buf.append(out))
        try:
            logits_6 = self.rgb_v1.model(batch_t).cpu().numpy()
        finally:
            h_l3.remove()
            h_ap.remove()

        l3_feat = l3_buf[0]  # (6, 256, 14, 14) - 100% frozen ImageNet weights
        ap_feat = ap_buf[0].squeeze(-1).squeeze(-1).cpu().numpy()  # (6, 512)

        logits_square = (0.5 * (logits_6[0] + logits_6[1])).astype(np.float32)
        logits_crop = (0.5 * (logits_6[2] + logits_6[3])).astype(np.float32)
        logits_fg = (0.5 * (logits_6[4] + logits_6[5])).astype(np.float32)

        l3_fg = 0.5 * (l3_feat[4] + l3_feat[5])
        l3_upper = l3_fg[:, 2:6, 3:11].mean(dim=(1, 2)).cpu().numpy()
        l3_waist = l3_fg[:, 5:9, 3:11].mean(dim=(1, 2)).cpu().numpy()
        l3_hip = l3_fg[:, 8:12, 3:11].mean(dim=(1, 2)).cpu().numpy()
        l3_bands = np.concatenate([l3_upper, l3_waist, l3_hip]).astype(np.float32)
        ap_fg = (0.5 * (ap_feat[4] + ap_feat[5])).astype(np.float32)

        # 4. Anatomical Widths & Clothing Flare Compensation (SegFormer + YOLOv8-Pose)
        pts = {p["name"]: p for p in (primary_person["keypoints"] if primary_person else [])}

        def kp_in_crop(name: str, min_c: float = 0.25) -> tuple[float, float, float] | None:
            p = pts.get(name)
            if p and p.get("x") is not None and p.get("y") is not None and float(p.get("confidence") or 0.0) >= min_c:
                return float(p["x"] - px1), float(p["y"] - py1), float(p["confidence"])
            return None

        ls_c, rs_c = kp_in_crop("left_shoulder"), kp_in_crop("right_shoulder")
        lh_c, rh_c = kp_in_crop("left_hip"), kp_in_crop("right_hip")
        lk_c, rk_c = kp_in_crop("left_knee", 0.20), kp_in_crop("right_knee", 0.20)
        le_c, re_c = kp_in_crop("left_elbow", 0.25), kp_in_crop("right_elbow", 0.25)
        lw_c, rw_c = kp_in_crop("left_wrist", 0.25), kp_in_crop("right_wrist", 0.25)

        ys_fg, xs_fg = np.nonzero(clean_person_crop)
        if len(xs_fg) > 40:
            fg_top, fg_bot = float(ys_fg.min()), float(ys_fg.max())
            fg_left, fg_right = float(xs_fg.min()), float(xs_fg.max())
        else:
            fg_top, fg_bot, fg_left, fg_right = 0.0, float(ph - 1), 0.0, float(pw - 1)
        fg_h = max(32.0, fg_bot - fg_top)
        fg_w = max(24.0, fg_right - fg_left)

        if ls_c and rs_c:
            sy = 0.5 * (ls_c[1] + rs_c[1])
            sx = 0.5 * (ls_c[0] + rs_c[0])
            sh_span = max(12.0, abs(ls_c[0] - rs_c[0]))
            s_tilt = math.degrees(math.atan2(abs(ls_c[1] - rs_c[1]), sh_span))
        else:
            sy = fg_top + 0.18 * fg_h
            sx = 0.5 * (fg_left + fg_right)
            sh_span = 0.44 * fg_w
            s_tilt = 0.0

        if lh_c and rh_c:
            hy = 0.5 * (lh_c[1] + rh_c[1])
            hx = 0.5 * (lh_c[0] + rh_c[0])
            hip_span = max(12.0, abs(lh_c[0] - rh_c[0]))
            h_tilt = math.degrees(math.atan2(abs(lh_c[1] - rh_c[1]), hip_span))
        else:
            hy = sy + 0.34 * fg_h
            hx = sx
            hip_span = 0.40 * fg_w
            h_tilt = 0.0

        torso_h = max(28.0, hy - sy)
        lean_deg = math.degrees(math.atan2(abs(sx - hx), torso_h))
        if lk_c or rk_c:
            ky = float(np.mean([k[1] for k in (lk_c, rk_c) if k is not None]))
            leg_upper_h = max(16.0, ky - hy)
        else:
            leg_upper_h = 0.72 * torso_h

        conf_asym = 0.0
        if ls_c and rs_c and lh_c and rh_c:
            conf_asym = 0.5 * (abs(ls_c[2] - rs_c[2]) + abs(lh_c[2] - rh_c[2]))
        pose_turn = abs(sx - hx) / max(sh_span, 1.0) + conf_asym

        arm_waist_prox = 0.0
        for pt_c in (le_c, re_c, lw_c, rw_c):
            if pt_c is not None:
                rel_t = (pt_c[1] - sy) / torso_h
                if 0.28 <= rel_t <= 0.78:
                    spine_x = sx + rel_t * (hx - sx)
                    dist_norm = abs(pt_c[0] - spine_x) / max(0.5 * sh_span, 1.0)
                    if dist_norm < 1.35:
                        arm_waist_prox = max(arm_waist_prox, 1.35 - dist_norm)

        hair_free_mask = clean_person_crop & ~np.isin(parsing, [1, 2, 3, 16, 17])
        hair_free_mask = _keep_torso_component(hair_free_mask, sx, sy, hx, hy)

        arm_tube = np.zeros((ph, pw), dtype=np.uint8)
        rad = int(np.clip(round(0.11 * max(sh_span, torso_h * 0.65)), 6, 26))
        for p_a, p_b in ((ls_c, le_c), (le_c, lw_c), (rs_c, re_c), (re_c, rw_c)):
            if p_a is not None and p_b is not None:
                cv2.line(
                    arm_tube,
                    (int(round(p_a[0])), int(round(p_a[1]))),
                    (int(round(p_b[0])), int(round(p_b[1]))),
                    255,
                    thickness=rad * 2,
                )

        core_poly = np.array(
            [
                [int(round(sx - 0.36 * sh_span)), int(round(sy))],
                [int(round(sx + 0.36 * sh_span)), int(round(sy))],
                [int(round(hx + 0.40 * hip_span)), int(round(hy + 0.25 * torso_h))],
                [int(round(hx - 0.40 * hip_span)), int(round(hy + 0.25 * torso_h))],
            ],
            dtype=np.int32,
        )
        core_prot = np.zeros((ph, pw), dtype=np.uint8)
        cv2.fillPoly(core_prot, [core_poly], 255)

        is_arm_pixel = (np.isin(parsing, [14, 15]) | (arm_tube > 0)) & (core_prot == 0)
        torso_hip_raw = hair_free_mask & (~is_arm_pixel)
        kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 5))
        torso_hip_closed = cv2.morphologyEx(torso_hip_raw.astype(np.uint8) * 255, cv2.MORPH_CLOSE, kern) > 0
        torso_hip_mask = _keep_torso_component(torso_hip_closed, sx, sy, hx, hy)

        ref_span = max(sh_span, hip_span, 20.0)
        max_half_w = max(ref_span * 1.45, 0.28 * pw)
        core_conn_w = ref_span * 0.65

        sh_fw, _, _ = _measure_band_profile(hair_free_mask, sy, hy, sx, hx, torso_h, max_half_w, core_conn_w, 0.01, 0.12)
        ch_fw, _, _ = _measure_band_profile(torso_hip_mask, sy, hy, sx, hx, torso_h, max_half_w, core_conn_w, 0.20, 0.35)
        wa_fw, wa_sw, wa_ts = _measure_band_profile(torso_hip_mask, sy, hy, sx, hx, torso_h, max_half_w, core_conn_w, 0.38, 0.68)
        ab_fw, _, _ = _measure_band_profile(torso_hip_mask, sy, hy, sx, hx, torso_h, max_half_w, core_conn_w, 0.66, 0.84)
        hi_fw, hi_sw, _ = _measure_band_profile(torso_hip_mask, sy, hy, sx, hx, torso_h, max_half_w, core_conn_w, 0.90, 1.08)
        th_fw, _, _ = _measure_band_profile(torso_hip_mask, sy, hy, sx, hx, torso_h, max_half_w, core_conn_w, 1.10, 1.24)
        hm_fw, _, _ = _measure_band_profile(torso_hip_mask, sy, hy, sx, hx, torso_h, max_half_w, core_conn_w * 1.25, 1.22, 1.38)

        sf_shoulder_w = float(np.percentile(sh_fw, 75)) if sh_fw else sh_span * 1.32
        sf_chest_w = float(np.median(ch_fw)) if ch_fw else sf_shoulder_w * 0.88
        if wa_fw:
            w_idx = int(np.argmin(wa_fw))
            sf_waist_w = float(np.percentile(wa_fw, 15))
            sf_waist_pct = float(wa_ts[w_idx])
        else:
            sf_waist_w = sf_chest_w * 0.82
            sf_waist_pct = 0.55
        sf_sym_waist_w = float(np.percentile(wa_sw, 15)) if wa_sw else sf_waist_w
        sf_abdomen_w = float(np.percentile(ab_fw, 70)) if ab_fw else sf_waist_w * 1.05
        sf_hip_w = float(np.percentile(hi_fw, 80)) if hi_fw else hip_span * 1.62
        sf_sym_hip_w = float(np.percentile(hi_sw, 80)) if hi_sw else sf_hip_w
        sf_thigh_w = float(np.median(th_fw)) if th_fw else sf_hip_w * 0.92
        sf_hem_w = float(np.median(hm_fw)) if hm_fw else sf_thigh_w

        zy0 = max(0, int(round(sy)))
        zy1 = min(ph, int(round(hy + 0.38 * torso_h)))
        ly0 = max(0, int(round(sy + 0.72 * torso_h)))
        zone_p = parsing[zy0:zy1, :]
        low_p = parsing[ly0:zy1, :]
        fg_zone_cnt = max(1, int(np.sum(zone_p > 0)))
        fg_low_cnt = max(1, int(np.sum(low_p > 0)))

        frac_upper = float(np.sum(zone_p == 4) / fg_zone_cnt)
        frac_skirt = float(np.sum(low_p == 5) / fg_low_cnt)
        frac_dress = float(np.sum(low_p == 7) / fg_low_cnt)
        has_skirt_or_dress = min(1.0, frac_skirt + frac_dress)

        raw_flare_slope = (sf_hem_w - sf_abdomen_w) / max(torso_h, 1.0)
        skirt_flare_slope = raw_flare_slope * has_skirt_or_dress if raw_flare_slope > 0 else 0.0

        expected_max_anat_hip = max(hip_span * 1.68, sf_abdomen_w * 1.08)
        excess_hip = max(0.0, sf_hip_w - expected_max_anat_hip) * has_skirt_or_dress
        if skirt_flare_slope > 0.08:
            excess_hip = max(excess_hip, 0.55 * max(0.0, sf_hip_w - hip_span * 1.58) * has_skirt_or_dress)
        sf_hip_w_comp = max(hip_span * 1.25, sf_hip_w - 0.65 * excess_hip)

        waist_indent_raw = 1.0 - (sf_waist_w / max(0.5 * (sf_shoulder_w + sf_hip_w_comp), 1.0))
        loose_upper_ind = max(0.0, 0.16 - waist_indent_raw) * (1.0 + 0.6 * frac_dress + 0.4 * frac_upper)

        # 5. Backbone 4 — MobileNetV3-Small BodyM 3D-Scan Regressor (Native + Canonical 3:4 Silhouette TTA)
        nat_mask = clean_person_full if clean_person_full.any() else np.ones((h, w), dtype=bool)
        ys_c, xs_c = np.nonzero(hair_free_mask)
        if len(xs_c) > 40:
            sub = hair_free_mask[ys_c.min():ys_c.max() + 1, xs_c.min():xs_c.max() + 1]
            mh_s, mw_s = sub.shape
            th_c = max(32, int(round(mh_s / 0.84)))
            tw_c = max(int(round(th_c * 0.75)), int(round(mw_s / 0.84)))
            can_mask = np.zeros((th_c, tw_c), dtype=bool)
            oy_c, ox_c = (th_c - mh_s) // 2, (tw_c - mw_s) // 2
            can_mask[oy_c:oy_c + mh_s, ox_c:ox_c + mw_s] = sub
        else:
            can_mask = nat_mask

        bm_batch = torch.stack(
            [
                self._mask_to_bodym_tensor(nat_mask, flip=False),
                self._mask_to_bodym_tensor(nat_mask, flip=True),
                self._mask_to_bodym_tensor(can_mask, flip=False),
                self._mask_to_bodym_tensor(can_mask, flip=True),
            ],
            dim=0,
        )
        bm_std = self.bodym.model(bm_batch).cpu().numpy().astype(np.float64)
        bm_log = bm_std * np.asarray(self.bodym.scaler["std"]) + np.asarray(self.bodym.scaler["mean"])
        bm_rat = np.exp(bm_log)
        bm_nat = 0.5 * (bm_rat[0] + bm_rat[1])
        bm_can = 0.5 * (bm_rat[2] + bm_rat[3])

        gr = geo_res.get("ratios") or {}
        eps = 1e-4
        kp_sh_ratio = float(np.clip(sh_span / max(hip_span, 1.0), 0.75, 2.30))
        yv2_sh = float(np.clip(gr.get("shoulder_to_hip_ratio", sf_shoulder_w / max(sf_hip_w, 1.0)), 0.55, 1.85))
        yv2_wh = float(np.clip(gr.get("waist_to_hip_ratio", sf_waist_w / max(sf_hip_w, 1.0)), 0.45, 1.25))
        yv2_ws = float(np.clip(gr.get("waist_to_shoulder_ratio", sf_waist_w / max(sf_shoulder_w, 1.0)), 0.45, 1.25))

        sf_sh_comp = float(np.clip(sf_shoulder_w / max(sf_hip_w_comp, eps), 0.55, 1.85))
        sf_ch_comp = float(np.clip(sf_chest_w / max(sf_hip_w_comp, eps), 0.55, 1.75))
        sf_wh_comp = float(np.clip(sf_waist_w / max(sf_hip_w_comp, eps), 0.45, 1.25))
        sf_ws = float(np.clip(sf_waist_w / max(sf_shoulder_w, eps), 0.42, 1.25))
        sf_wc = float(np.clip(sf_waist_w / max(sf_chest_w, eps), 0.45, 1.25))
        sf_sym_wh = float(np.clip(sf_sym_waist_w / max(sf_sym_hip_w, eps), 0.42, 1.25))
        sf_sym_ws = float(np.clip(sf_sym_waist_w / max(sf_shoulder_w, eps), 0.40, 1.25))

        sf_ab_waist = float(np.clip(sf_abdomen_w / max(sf_waist_w, eps), 0.80, 1.55))
        sf_ab_hip = float(np.clip(sf_abdomen_w / max(sf_hip_w_comp, eps), 0.55, 1.35))
        sf_ab_sh = float(np.clip(sf_abdomen_w / max(sf_shoulder_w, eps), 0.50, 1.35))
        sf_hip_thigh = float(np.clip(sf_hip_w / max(sf_thigh_w, eps), 0.70, 1.45))

        sf_dual_indent = 1.0 - 0.5 * (sf_wh_comp + sf_ws)
        sf_sym_dual_indent = 1.0 - 0.5 * (sf_sym_wh + sf_sym_ws)
        sf_sh_balance = abs(sf_sh_comp - 1.0)
        sf_upper_lower_dom = (sf_shoulder_w + sf_chest_w) / max(sf_hip_w_comp + sf_thigh_w, eps)
        sf_bmi_proxy = ((sf_chest_w + sf_waist_w + sf_hip_w_comp) / 3.0) / max(torso_h, eps)

        bm_nat_wh, bm_nat_ch = float(bm_nat[0]), float(bm_nat[1])
        bm_nat_wc = bm_nat_wh / max(bm_nat_ch, eps)
        bm_can_wh, bm_can_ch = float(bm_can[0]), float(bm_can[1])
        bm_can_wc = bm_can_wh / max(bm_can_ch, eps)
        bm_can_indent = 1.0 - 0.5 * (bm_can_wh + bm_can_wc)

        feature_map: dict[str, float] = {
            "sf_sh_comp": sf_sh_comp,
            "sf_ch_comp": sf_ch_comp,
            "sf_wh_comp": sf_wh_comp,
            "sf_ws": sf_ws,
            "sf_wc": sf_wc,
            "sf_sym_wh": sf_sym_wh,
            "sf_sym_ws": sf_sym_ws,
            "sf_ab_waist": sf_ab_waist,
            "sf_ab_hip": sf_ab_hip,
            "sf_ab_sh": sf_ab_sh,
            "sf_hip_thigh": sf_hip_thigh,
            "sf_dual_indent": sf_dual_indent,
            "sf_sym_dual_indent": sf_sym_dual_indent,
            "sf_sh_balance": sf_sh_balance,
            "sf_upper_lower_dom": sf_upper_lower_dom,
            "sf_bmi_proxy": sf_bmi_proxy,
            "sf_waist_pct": sf_waist_pct,
            "has_skirt_or_dress": has_skirt_or_dress,
            "skirt_flare_slope": skirt_flare_slope,
            "loose_upper_ind": loose_upper_ind,
            "kp_sh_ratio": kp_sh_ratio,
            "kp_torso_aspect": float(np.clip(torso_h / max(sh_span, eps), 0.7, 2.8)),
            "kp_torso_to_hip": float(np.clip(torso_h / max(hip_span, eps), 0.8, 3.8)),
            "kp_leg_to_torso": float(np.clip(leg_upper_h / max(torso_h, eps), 0.35, 1.45)),
            "yv2_sh": yv2_sh,
            "yv2_wh": yv2_wh,
            "yv2_ws": yv2_ws,
            "bm_nat_wh": bm_nat_wh,
            "bm_nat_ch": bm_nat_ch,
            "bm_nat_wc": bm_nat_wc,
            "bm_can_wh": bm_can_wh,
            "bm_can_ch": bm_can_ch,
            "bm_can_indent": bm_can_indent,
        }
        X_anat = np.array([feature_map[k] for k in ANATOMICAL_FEATURE_NAMES], dtype=np.float32)

        lower_silhouette_in_torso_units = float(max(0.0, fg_bot - hy) / max(torso_h, 1.0))
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        visual_ratios = {
            "shoulder_to_hip_ratio": round(sf_sh_comp, 4),
            "chest_to_hip_ratio": round(sf_ch_comp, 4),
            "waist_to_hip_ratio": round(sf_wh_comp, 4),
            "waist_to_shoulder_ratio": round(sf_ws, 4),
            "skeletal_shoulder_to_hip_ratio": round(kp_sh_ratio, 4),
            "bodym_waist_to_hip_ratio": round(bm_can_wh, 4),
            "bodym_chest_to_hip_ratio": round(bm_can_ch, 4),
            "bodym_waist_to_chest_ratio": round(bm_can_wc, 4),
            "skirt_flare_slope": round(skirt_flare_slope, 4),
            "has_skirt_or_dress": round(has_skirt_or_dress, 4),
        }

        return {
            "X_anat": X_anat,
            "l3_bands": l3_bands,
            "ap_fg": ap_fg,
            "logits_square": logits_square,
            "logits_crop": logits_crop,
            "logits_fg": logits_fg,
            "visual_ratios": visual_ratios,
            "diagnostics": {
                "raw_person_count": len(persons),
                "secondary_area_ratio": secondary_area_ratio,
                "primary_pose": primary_pose,
                "primary_seg": primary_seg,
                "lower_silhouette_in_torso_units": lower_silhouette_in_torso_units,
                "arm_waist_prox": float(arm_waist_prox),
                "pose_turn": float(pose_turn),
                "s_tilt": float(s_tilt),
                "h_tilt": float(h_tilt),
                "lean_deg": float(lean_deg),
                "has_skirt_or_dress": float(has_skirt_or_dress),
                "skirt_flare_slope": float(skirt_flare_slope),
                "loose_upper_ind": float(loose_upper_ind),
                "elapsed_ms": elapsed_ms,
            },
        }


class BodyShapeMultiModalClassifierV3(BaseEstimator, ClassifierMixin):
    """Calibrated 4-backbone multi-modal stacking classifier compatible with scikit-learn 1.9.1."""

    def __init__(
        self,
        fusion_mode: str = "linear",
        weights: tuple[float, float, float] = (0.42, 0.36, 0.22),
        r18_temperature: float = 2.0,
        r18_view_weights: tuple[float, float, float] = (0.75, 0.15, 0.10),
        r18_avgpool_weight: float = 0.20,
        random_state: int = 42,
    ):
        self.fusion_mode = fusion_mode
        self.weights = weights
        self.r18_temperature = r18_temperature
        self.r18_view_weights = r18_view_weights
        self.r18_avgpool_weight = r18_avgpool_weight
        self.random_state = random_state

    def _build_submodels(self) -> dict[str, Any]:
        rs = self.random_state
        return {
            "ap_head": Pipeline(
                [
                    ("norm", Normalizer(norm="l2")),
                    ("sc", StandardScaler()),
                    ("pca", PCA(n_components=20, whiten=True, random_state=rs)),
                    ("clf", LogisticRegression(C=0.08, class_weight="balanced", max_iter=1000, random_state=rs)),
                ]
            ),
            "l3_bands": Pipeline(
                [
                    ("norm", Normalizer(norm="l2")),
                    ("sc", StandardScaler()),
                    ("pca", PCA(n_components=36, whiten=True, random_state=rs)),
                    ("clf", LogisticRegression(C=0.20, class_weight="balanced", max_iter=1000, random_state=rs)),
                ]
            ),
            "l3_contrasts": Pipeline(
                [
                    ("norm", Normalizer(norm="l2")),
                    ("sc", StandardScaler()),
                    ("pca", PCA(n_components=40, whiten=True, random_state=rs)),
                    ("clf", LogisticRegression(C=0.18, class_weight="balanced", max_iter=1000, random_state=rs)),
                ]
            ),
            "anat_et": ExtraTreesClassifier(
                n_estimators=500,
                max_depth=6,
                min_samples_leaf=3,
                max_features="sqrt",
                class_weight="balanced",
                random_state=rs,
            ),
            "anat_rf": RandomForestClassifier(
                n_estimators=500,
                max_depth=6,
                min_samples_leaf=3,
                max_features="sqrt",
                class_weight="balanced",
                random_state=rs,
            ),
            "anat_quad_lr": Pipeline(
                [
                    ("sc", RobustScaler()),
                    ("pca", PCA(n_components=12, random_state=rs)),
                    ("poly", PolynomialFeatures(degree=2)),
                    ("sc2", StandardScaler()),
                    ("clf", LogisticRegression(C=0.06, class_weight="balanced", max_iter=1000, random_state=rs)),
                ]
            ),
        }

    def fit(self, features: dict[str, np.ndarray], y: np.ndarray) -> "BodyShapeMultiModalClassifierV3":
        self.classes_ = np.arange(len(CLASSES), dtype=np.int64)
        self.models_ = self._build_submodels()

        X_anat = np.asarray(features["X_anat"], dtype=np.float32)
        l3_b = np.asarray(features["l3_bands"], dtype=np.float32)
        l3_c = add_layer3_spatial_contrasts(l3_b)
        ap_fg = np.asarray(features["ap_fg"], dtype=np.float32)

        self.models_["ap_head"].fit(ap_fg, y)
        self.models_["l3_bands"].fit(l3_b, y)
        self.models_["l3_contrasts"].fit(l3_c, y)
        self.models_["anat_et"].fit(X_anat, y)
        self.models_["anat_rf"].fit(X_anat, y)
        self.models_["anat_quad_lr"].fit(X_anat, y)
        return self

    def _r18_logits_probs(self, features: dict[str, np.ndarray]) -> np.ndarray:
        vw0, vw1, vw2 = self.r18_view_weights
        lsq = np.atleast_2d(np.asarray(features["logits_square"], dtype=np.float64))
        lcr = np.atleast_2d(np.asarray(features["logits_crop"], dtype=np.float64))
        lfg = np.atleast_2d(np.asarray(features["logits_fg"], dtype=np.float64))
        blended_logits = vw0 * lsq + vw1 * lcr + vw2 * lfg
        return softmax(blended_logits / float(self.r18_temperature), axis=1)

    def _combine_modalities(
        self,
        p_r18: np.ndarray,
        p_l3: np.ndarray,
        p_anat: np.ndarray,
        in_c1_mask: np.ndarray | None = None,
    ) -> np.ndarray:
        w1, w2, w3 = self.weights
        if self.fusion_mode == "log":
            full = softmax(
                w1 * np.log(np.clip(p_r18, 1e-4, 1.0))
                + w2 * np.log(np.clip(p_l3, 1e-4, 1.0))
                + w3 * np.log(np.clip(p_anat, 1e-4, 1.0)),
                axis=1,
            )
            if in_c1_mask is not None:
                w2_lf = w2 / max(w2 + w3, 1e-8)
                w3_lf = w3 / max(w2 + w3, 1e-8)
                lf = softmax(
                    w2_lf * np.log(np.clip(p_l3, 1e-4, 1.0))
                    + w3_lf * np.log(np.clip(p_anat, 1e-4, 1.0)),
                    axis=1,
                )
                full = np.where(in_c1_mask[:, None], lf, full)
        else:
            full = w1 * p_r18 + w2 * p_l3 + w3 * p_anat
            if in_c1_mask is not None:
                w2_lf = w2 / max(w2 + w3, 1e-8)
                w3_lf = w3 / max(w2 + w3, 1e-8)
                lf = w2_lf * p_l3 + w3_lf * p_anat
                full = np.where(in_c1_mask[:, None], lf, full)

        full = np.clip(full, 1e-6, 1.0)
        full /= full.sum(axis=1, keepdims=True)
        return full

    def predict_proba(self, features: dict[str, np.ndarray]) -> np.ndarray:
        X_anat = np.atleast_2d(np.asarray(features["X_anat"], dtype=np.float32))
        l3_b = np.atleast_2d(np.asarray(features["l3_bands"], dtype=np.float32))
        l3_c = add_layer3_spatial_contrasts(l3_b)
        ap_fg = np.atleast_2d(np.asarray(features["ap_fg"], dtype=np.float32))

        p_r18_logits = self._r18_logits_probs(features)
        p_ap = self.models_["ap_head"].predict_proba(ap_fg)
        p_r18 = (1.0 - self.r18_avgpool_weight) * p_r18_logits + self.r18_avgpool_weight * p_ap

        p_l3 = 0.60 * self.models_["l3_bands"].predict_proba(l3_b) + 0.40 * self.models_["l3_contrasts"].predict_proba(l3_c)
        p_anat = (
            0.55 * self.models_["anat_et"].predict_proba(X_anat)
            + 0.25 * self.models_["anat_rf"].predict_proba(X_anat)
            + 0.20 * self.models_["anat_quad_lr"].predict_proba(X_anat)
        )
        return self._combine_modalities(p_r18, p_l3, p_anat)

    def predict(self, features: dict[str, np.ndarray]) -> np.ndarray:
        return np.argmax(self.predict_proba(features), axis=1)

    def cross_val_predict_proba(
        self,
        features: dict[str, np.ndarray],
        y: np.ndarray,
        groups: np.ndarray,
        in_c1_mask: np.ndarray | None = None,
        n_splits: int = 5,
    ) -> np.ndarray:
        """Compute strictly leak-free GroupKFold OOF probabilities (excluding R18 fc/layer4 on `c1_train` rows)."""
        X_anat = np.asarray(features["X_anat"], dtype=np.float32)
        l3_b = np.asarray(features["l3_bands"], dtype=np.float32)
        l3_c = add_layer3_spatial_contrasts(l3_b)
        ap_fg = np.asarray(features["ap_fg"], dtype=np.float32)

        n = len(y)
        oof_ap = np.zeros((n, len(CLASSES)), dtype=np.float64)
        oof_l3b = np.zeros((n, len(CLASSES)), dtype=np.float64)
        oof_l3c = np.zeros((n, len(CLASSES)), dtype=np.float64)
        oof_et = np.zeros((n, len(CLASSES)), dtype=np.float64)
        oof_rf = np.zeros((n, len(CLASSES)), dtype=np.float64)
        oof_qlr = np.zeros((n, len(CLASSES)), dtype=np.float64)

        cv = StratifiedGroupKFold(n_splits=n_splits)
        for tr_idx, va_idx in cv.split(X_anat, y, groups):
            fold_models = self._build_submodels()
            fold_models["ap_head"].fit(ap_fg[tr_idx], y[tr_idx])
            fold_models["l3_bands"].fit(l3_b[tr_idx], y[tr_idx])
            fold_models["l3_contrasts"].fit(l3_c[tr_idx], y[tr_idx])
            fold_models["anat_et"].fit(X_anat[tr_idx], y[tr_idx])
            fold_models["anat_rf"].fit(X_anat[tr_idx], y[tr_idx])
            fold_models["anat_quad_lr"].fit(X_anat[tr_idx], y[tr_idx])

            oof_ap[va_idx] = fold_models["ap_head"].predict_proba(ap_fg[va_idx])
            oof_l3b[va_idx] = fold_models["l3_bands"].predict_proba(l3_b[va_idx])
            oof_l3c[va_idx] = fold_models["l3_contrasts"].predict_proba(l3_c[va_idx])
            oof_et[va_idx] = fold_models["anat_et"].predict_proba(X_anat[va_idx])
            oof_rf[va_idx] = fold_models["anat_rf"].predict_proba(X_anat[va_idx])
            oof_qlr[va_idx] = fold_models["anat_quad_lr"].predict_proba(X_anat[va_idx])

        p_r18_logits = self._r18_logits_probs(features)
        p_r18 = (1.0 - self.r18_avgpool_weight) * p_r18_logits + self.r18_avgpool_weight * oof_ap
        p_l3 = 0.60 * oof_l3b + 0.40 * oof_l3c
        p_anat = 0.55 * oof_et + 0.25 * oof_rf + 0.20 * oof_qlr
        return self._combine_modalities(p_r18, p_l3, p_anat, in_c1_mask=in_c1_mask)


REJECTION_MESSAGES_VI: dict[str, str] = {
    "non_standing_pose": "Ảnh có tư thế ngồi hoặc ngồi xổm. Vui lòng chọn ảnh đứng thẳng, thấy rõ từ vai đến qua gối.",
    "no_person": "Không phát hiện được người trong ảnh. Vui lòng tải ảnh toàn thân rõ nét của 1 người.",
    "ambiguous_people": "Phát hiện nhiều người có kích thước tương đương trong khung hình; không xác định được chủ thể chính.",
    "person_too_small": "Chủ thể trong ảnh quá nhỏ để phân tích tỷ lệ cơ thể chính xác.",
    "insufficient_visual_contrast": "Ảnh quá tối hoặc thiếu độ tương phản để nhận diện đường viền cơ thể.",
    "severe_blur_or_no_visual_detail": "Ảnh bị mờ nhòe nghiêm trọng, không đủ chi tiết hình thể.",
    "insufficient_visible_torso_evidence": "Không nhìn thấy rõ vùng thân trên (vai và hông). Vui lòng chụp ảnh thấy rõ từ vai đến qua gối.",
    "insufficient_torso_resolution_or_geometry": "Vùng thân người quá nhỏ hoặc góc chụp biến dạng.",
    "insufficient_lower_body_evidence": "Ảnh bị cắt ngang hông hoặc thiếu phần thân dưới; cần ảnh chụp tối thiểu từ vai đến qua đùi/gối.",
    "top1_not_unique": "Hai nhóm dáng người có xác suất ngang nhau; chưa đủ cơ sở chọn một dáng duy nhất.",
}


def _has_seated_or_crouched_pose(pose: dict[str, Any]) -> bool:
    persons = pose.get("persons", [])
    if not persons:
        return False

    points = {point["name"]: point for point in persons[0]["keypoints"] if point["reliable"]}
    shoulders = [points[f"{side}_shoulder"]["y"] for side in ("left", "right") if f"{side}_shoulder" in points]
    hips = [points[f"{side}_hip"]["y"] for side in ("left", "right") if f"{side}_hip" in points]
    if not shoulders or not hips:
        return False

    torso_height = sum(hips) / len(hips) - sum(shoulders) / len(shoulders)
    if torso_height <= 0:
        return False

    bent_legs = 0
    has_clear_bend = False
    for side in ("left", "right"):
        hip = points.get(f"{side}_hip")
        knee = points.get(f"{side}_knee")
        if hip is None or knee is None:
            continue

        drop = knee["y"] - hip["y"]
        if drop > 0.35 * torso_height:
            # One clearly lowered knee is possible in a standing pose with the other leg bent.
            return False
        if drop <= 0.25 * torso_height:
            bent_legs += 1
            ankle = points.get(f"{side}_ankle")
            has_clear_bend |= (
                drop <= -0.1 * torso_height
                or (
                    abs(knee["x"] - hip["x"]) >= 0.35 * torso_height
                    and ankle is not None
                    and ankle["y"] - knee["y"] >= 0.25 * torso_height
                )
            )

    return bent_legs == 2 or has_clear_bend


class BodyShapeEnsembleV3:
    """Fast production multi-modal body shape service skipping legacy 105k H&M catalog scans."""

    def __init__(
        self,
        model_dir: Path = DEFAULT_MODEL_DIR,
        extractor: BodyShapeMultiModalFeatureExtractor | None = None,
    ):
        self.model_dir = Path(model_dir)
        model_path = self.model_dir / "model.joblib"
        meta_path = self.model_dir / "metadata.json"
        if not model_path.is_file():
            raise FileNotFoundError(f"Missing V3 ensemble model artifact: {model_path}")
        self.classifier: BodyShapeMultiModalClassifierV3 = joblib.load(model_path)
        self.metadata: dict[str, Any] = (
            json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}
        )
        self.extractor = extractor if extractor is not None else BodyShapeMultiModalFeatureExtractor()

    def predict_image(self, image_or_path: Image.Image | str | Path) -> dict[str, Any]:
        if isinstance(image_or_path, Image.Image):
            img = image_or_path.convert("RGB") if image_or_path.mode != "RGB" else image_or_path
        else:
            img = load_image(image_or_path)

        feat = self.extractor.extract(img)
        diag = feat["diagnostics"]

        # 1. Primary subject & RGB admission safety checks
        rejection_reasons: list[str] = []
        if diag["raw_person_count"] == 0:
            rejection_reasons.append("no_person")
        elif diag["secondary_area_ratio"] >= 0.42:
            rejection_reasons.append("ambiguous_people")
        elif _has_seated_or_crouched_pose(diag["primary_pose"]):
            rejection_reasons.append("non_standing_pose")
        else:
            quality = assess_rgb(img, diag["primary_pose"], diag["primary_seg"])
            q_reasons = list(quality.get("rejection_reasons", []))
            # If knees are covered by a long dress/skirt, allow when clean lower-body silhouette extends >= 0.55 * torso_h below hip
            if (
                "insufficient_lower_body_evidence" in q_reasons
                and diag["has_skirt_or_dress"] >= 0.15
                and diag["lower_silhouette_in_torso_units"] >= 0.55
            ):
                q_reasons.remove("insufficient_lower_body_evidence")
            rejection_reasons.extend(q_reasons)

        base_warning_codes = [
            "reference_prediction_not_verified_anatomy",
            "ensemble_v3_multimodal_calibrated_reference",
            "clothing_fit_and_true_body_contour_not_verified",
        ]
        base_warnings_vi = [
            "Đây là dự đoán tham khảo từ tổ hợp đa mô hình V3 (ResNet18 + SegFormer + YOLOv8-Pose + BodyM 3D), chưa thay thế số đo thực tế.",
        ]

        if rejection_reasons:
            dedup_reasons = sorted(set(rejection_reasons))
            for r_code in dedup_reasons:
                msg = REJECTION_MESSAGES_VI.get(r_code)
                if msg and msg not in base_warnings_vi:
                    base_warnings_vi.append(msg)
            return {
                "status": "completed",
                "image_processing": {
                    "status": "input_rejected",
                    "rgb_invoked": False,
                    "reasons": dedup_reasons,
                },
                "predicted_shape": "unknown",
                "confidence": None,
                "reliability_level": "low",
                "prediction_kind": "unknown",
                "shape_verified": False,
                "confidence_is_accuracy": False,
                "warnings": base_warnings_vi,
                "warning_codes": sorted(set(base_warning_codes + dedup_reasons)),
                "unknown_reasons": dedup_reasons,
                "class_probabilities": None,
                "visual_ratios": feat["visual_ratios"],
            }

        # 2. Multi-modal probability inference
        probs_arr = self.classifier.predict_proba(feat)[0]
        if (
            len(probs_arr) != len(CLASSES)
            or not np.isfinite(probs_arr).all()
            or not math.isclose(float(probs_arr.sum()), 1.0, abs_tol=1e-4)
        ):
            raise RuntimeError("Invalid probability simplex returned by BodyShapeMultiModalClassifierV3")

        class_probs = {cls_name: round(float(probs_arr[i]), 6) for i, cls_name in enumerate(CLASSES)}
        ordered = sorted(CLASSES, key=lambda c: -probs_arr[CLASSES.index(c)])
        top_cls = ordered[0]
        top_prob = float(probs_arr[CLASSES.index(ordered[0])])
        second_prob = float(probs_arr[CLASSES.index(ordered[1])])
        gap = top_prob - second_prob

        if gap <= 1e-6:
            msg = REJECTION_MESSAGES_VI["top1_not_unique"]
            base_warnings_vi.append(msg)
            return {
                "status": "completed",
                "image_processing": {
                    "status": "processed_unknown",
                    "rgb_invoked": True,
                    "reasons": ["top1_not_unique"],
                },
                "predicted_shape": "unknown",
                "confidence": None,
                "reliability_level": "low",
                "prediction_kind": "unknown",
                "shape_verified": False,
                "confidence_is_accuracy": False,
                "warnings": base_warnings_vi,
                "warning_codes": sorted(set(base_warning_codes + ["top1_not_unique"])),
                "unknown_reasons": ["top1_not_unique"],
                "class_probabilities": class_probs,
                "visual_ratios": feat["visual_ratios"],
            }

        # 3. Calibrated 5-class reliability level + clothing/pose caution attenuation
        if top_prob >= 0.62 and gap >= 0.22:
            level = "high"
        elif top_prob >= 0.44 and gap >= 0.12:
            level = "medium"
        else:
            level = "low"

        if diag["skirt_flare_slope"] > 0.12:
            base_warning_codes.append("flared_skirt_or_dress_detected_compensated")
            base_warnings_vi.append(
                "Phát hiện váy/đầm xòe chữ A; hệ thống đã bù trừ độ xòe tà váy khi ước tính tỷ lệ hông."
            )
            if level == "high":
                level = "medium"

        if diag["loose_upper_ind"] > 0.08:
            base_warning_codes.append("loose_garment_contour_attenuated")
            base_warnings_vi.append(
                "Trang phục có độ rộng/suông quanh eo; kết hợp thêm số đo 3 vòng sẽ cho kết quả chính xác hơn."
            )
            if level == "high":
                level = "medium"

        if diag["arm_waist_prox"] > 0.55 or diag["pose_turn"] > 0.38:
            base_warning_codes.append("pose_or_arm_partial_occlusion")
            base_warnings_vi.append(
                "Tay đặt gần eo hoặc góc đứng hơi nghiêng; độ tin cậy hình ảnh được điều chỉnh thận trọng."
            )
            if level == "high":
                level = "medium"

        if level == "low":
            base_warning_codes.append("weak_or_occluded_reference_prediction_use_small_styling_weight")
            base_warnings_vi.append(
                "Dấu hiệu hình thể trên ảnh ở mức ranh giới; nên nhập kèm số đo 3 vòng để tăng độ chính xác."
            )

        return {
            "status": "completed",
            "image_processing": {
                "status": "processed_reference",
                "rgb_invoked": True,
                "reasons": [],
            },
            "predicted_shape": top_cls,
            "confidence": round(top_prob, 6),
            "reliability_level": level,
            "prediction_kind": "reference_prediction",
            "shape_verified": False,
            "confidence_is_accuracy": False,
            "warnings": base_warnings_vi,
            "warning_codes": sorted(set(base_warning_codes)),
            "unknown_reasons": [],
            "class_probabilities": class_probs,
            "visual_ratios": feat["visual_ratios"],
        }


def load_body_shape_ensemble_v3() -> BodyShapeEnsembleV3:
    return BodyShapeEnsembleV3()
