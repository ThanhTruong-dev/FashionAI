"""Generative virtual try-on providers with verified-output caching.

FASHN-VTON 1.5 handles tops, bottoms and dresses; IDM-VTON is an
upper-garment fallback and OOTDiffusion supports DressCode categories.
Provider failures are explicit. Geometric preview helpers remain available
for research and shared 3D extraction but are never returned by generate().
"""

from __future__ import annotations

import base64
import hashlib
from io import BytesIO
import json
import logging
import os
from pathlib import Path
import time
from typing import Any

import cv2
import numpy as np
from PIL import Image
import requests

from app.services.analyze_recommend_service import ROOT, UploadInputError

logger = logging.getLogger(__name__)

VTON_WIDTH = 768
VTON_HEIGHT = 1024
PIPELINE_CACHE_VERSION = b"v7_generative_only_fashn_50_steps"

LOWER_KEYWORDS = (
    "lower body", "chân váy", "chan vay", "skirt", "quần", "quan ", "trousers", "pants",
    "jeans", "denim pants", "shorts", "culottes", "leggings", "jogger",
)
DRESS_KEYWORDS = (
    "full body", "đầm", "dam ", "dress", "váy liền", "vay lien", "váy chữ a", "vay chu a",
    "váy maxi", "vay maxi", "váy midi", "vay midi", "váy xòe", "vay xoe",
    "bodycon", "jumpsuit", "playsuit", "sundress", "gown", "váy ", "vay ",
)
UPPER_KEYWORDS = (
    "upper body", "áo", "ao ", "shirt", "t-shirt", "tee", "blouse", "top", "jacket",
    "blazer", "cardigan", "sweater", "hoodie", "polo", "coat", "vest", "croptop",
)

KP_NOSE = 0
KP_L_SHOULDER = 5
KP_R_SHOULDER = 6
KP_L_ELBOW = 7
KP_R_ELBOW = 8
KP_L_WRIST = 9
KP_R_WRIST = 10
KP_L_HIP = 11
KP_R_HIP = 12
KP_L_KNEE = 13
KP_R_KNEE = 14
KP_L_ANKLE = 15
KP_R_ANKLE = 16


class TryOn2DUnavailableError(RuntimeError):
    def __init__(self, status_report: dict[str, Any], message: str | None = None):
        super().__init__(message or "Pre-trained Virtual Try-On runtime is unavailable")
        self.status_report = status_report


def resolve_tryon_category(category: str | None, garment_name: str | None = None, aspect_ratio_hw: float = 1.2) -> str:
    raw = (category or "auto").strip().lower()
    if raw in ("upper", "lower", "dress"):
        return raw

    text = f"{raw} {(garment_name or '').strip().lower()}"
    if any(kw in text for kw in LOWER_KEYWORDS):
        return "lower"
    if any(kw in text for kw in DRESS_KEYWORDS):
        return "dress"
    if any(kw in text for kw in UPPER_KEYWORDS):
        return "upper"

    if aspect_ratio_hw >= 1.65:
        return "dress"
    return "upper"


def _kp_xy(keypoints: list[dict[str, Any]], idx: int, min_conf: float = 0.25) -> np.ndarray | None:
    if idx >= len(keypoints):
        return None
    kp = keypoints[idx]
    x, y, conf = kp.get("x"), kp.get("y"), kp.get("confidence", 0.0)
    if x is None or y is None or conf is None or float(conf) < min_conf:
        return None
    return np.array([float(x), float(y)], dtype=np.float32)


def pad_to_vton_canvas(pil_img: Image.Image) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """Resize & letterbox image into 768x1024 (3:4) without stretching proportions."""
    rgb = pil_img.convert("RGB")
    orig_w, orig_h = rgb.size
    scale = min(VTON_WIDTH / max(1.0, float(orig_w)), VTON_HEIGHT / max(1.0, float(orig_h)))
    new_w = max(16, int(round(orig_w * scale)))
    new_h = max(16, int(round(orig_h * scale)))
    resized = rgb.resize((new_w, new_h), Image.Resampling.LANCZOS)

    arr = np.asarray(resized)
    border = np.concatenate([arr[0, :, :], arr[-1, :, :], arr[:, 0, :], arr[:, -1, :]], axis=0)
    bg_color = tuple(int(round(v)) for v in np.median(border, axis=0))

    canvas = Image.new("RGB", (VTON_WIDTH, VTON_HEIGHT), bg_color)
    x0 = (VTON_WIDTH - new_w) // 2
    y0 = (VTON_HEIGHT - new_h) // 2
    canvas.paste(resized, (x0, y0))
    return canvas, (x0, y0, x0 + new_w, y0 + new_h)


def unpad_from_vton_canvas(vton_img: Image.Image, box: tuple[int, int, int, int], target_size: tuple[int, int]) -> Image.Image:
    """Crop 768x1024 output back to the user's original aspect ratio."""
    rgb = vton_img.convert("RGB")
    if rgb.size != (VTON_WIDTH, VTON_HEIGHT):
        rgb = rgb.resize((VTON_WIDTH, VTON_HEIGHT), Image.Resampling.LANCZOS)
    cropped = rgb.crop(box)
    out_w, out_h = target_size
    if max(out_w, out_h) > 1024:
        sc = 1024.0 / max(out_w, out_h)
        out_w, out_h = max(64, int(round(out_w * sc))), max(64, int(round(out_h * sc)))
    return cropped.resize((out_w, out_h), Image.Resampling.LANCZOS)


def build_vton_slot_mask(
    person_rgb: np.ndarray,
    person_mask: np.ndarray | None,
    keypoints: list[dict[str, Any]],
    bbox_xyxy: list[float],
    slot: str,
) -> np.ndarray:
    """Build binary garment replacement mask (uint8 0 or 255) from YOLOv8 Pose + Seg."""
    h, w = person_rgb.shape[:2]
    bx0, by0, bx1, by1 = bbox_xyxy
    bw, bh = max(40.0, bx1 - bx0), max(80.0, by1 - by0)

    ls = _kp_xy(keypoints, KP_L_SHOULDER, 0.25)
    rs = _kp_xy(keypoints, KP_R_SHOULDER, 0.25)
    lh = _kp_xy(keypoints, KP_L_HIP, 0.25)
    rh = _kp_xy(keypoints, KP_R_HIP, 0.25)
    la = _kp_xy(keypoints, KP_L_ANKLE, 0.25)
    ra = _kp_xy(keypoints, KP_R_ANKLE, 0.25)
    nose = _kp_xy(keypoints, KP_NOSE, 0.25)

    if ls is not None and rs is not None:
        sh_lx, sh_rx = float(min(ls[0], rs[0])), float(max(ls[0], rs[0]))
        sh_y = 0.5 * float(ls[1] + rs[1])
    else:
        sh_lx, sh_rx = float(bx0 + 0.22 * bw), float(bx1 - 0.22 * bw)
        sh_y = float(by0 + 0.19 * bh)

    sh_span = max(36.0, sh_rx - sh_lx)
    sh_cx = 0.5 * (sh_lx + sh_rx)

    if lh is not None and rh is not None:
        hip_lx, hip_rx = float(min(lh[0], rh[0])), float(max(lh[0], rh[0]))
        hip_y = 0.5 * float(lh[1] + rh[1])
    else:
        hip_lx, hip_rx = sh_lx + 0.05 * sh_span, sh_rx - 0.05 * sh_span
        hip_y = min(by1 - 0.25 * bh, sh_y + 1.38 * sh_span)

    torso = max(56.0, hip_y - sh_y)
    if la is not None and ra is not None:
        ankle_y = float(max(la[1], ra[1]))
    else:
        ankle_y = float(by1 - 0.06 * bh)

    neck_y = sh_y - 0.15 * torso
    if nose is not None:
        neck_y = max(neck_y, float(nose[1]) + 0.38 * max(16.0, sh_y - float(nose[1])))

    mask = np.zeros((h, w), dtype=np.uint8)
    if slot == "upper":
        y0 = int(max(0, round(neck_y)))
        y1 = int(min(h, round(hip_y + 0.20 * torso)))
        x0 = int(max(0, round(sh_lx - 0.45 * sh_span)))
        x1 = int(min(w, round(sh_rx + 0.45 * sh_span)))
        cv2.rectangle(mask, (x0, y0), (x1, y1), 255, -1)
    elif slot == "lower":
        waist_y = hip_y - 0.20 * torso
        y0 = int(max(0, round(waist_y)))
        y1 = int(min(h, round(ankle_y + 0.02 * torso)))
        x0 = int(max(0, round(min(hip_lx, sh_lx) - 0.36 * sh_span)))
        x1 = int(min(w, round(max(hip_rx, sh_rx) + 0.36 * sh_span)))
        cv2.rectangle(mask, (x0, y0), (x1, y1), 255, -1)
    else:
        y0 = int(max(0, round(neck_y)))
        y1 = int(min(h, round(ankle_y + 0.02 * torso)))
        x0 = int(max(0, round(sh_lx - 0.50 * sh_span)))
        x1 = int(min(w, round(sh_rx + 0.50 * sh_span)))
        cv2.rectangle(mask, (x0, y0), (x1, y1), 255, -1)

    if person_mask is not None and (person_mask > 0).sum() >= 200:
        dil_px = max(24, int(round(0.45 * sh_span)))
        pm_dil = cv2.dilate(
            (person_mask > 0).astype(np.uint8) * 255,
            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (dil_px * 2 + 1, dil_px * 2 + 1)),
        )
        mask = cv2.bitwise_and(mask, pm_dil)

    head_cy = int(round(sh_y - 0.36 * torso))
    head_r = int(round(0.35 * sh_span))
    cv2.circle(mask, (int(round(sh_cx)), head_cy), head_r, 0, -1)

    for w_idx in (KP_L_WRIST, KP_R_WRIST):
        w_pt = _kp_xy(keypoints, w_idx, 0.30)
        if w_pt is not None:
            hand_r = int(round(0.16 * sh_span))
            cv2.circle(mask, (int(round(w_pt[0])), int(round(w_pt[1] + 0.08 * torso))), hand_r, 0, -1)

    return mask


def _encode_png_bytes(pil_img: Image.Image) -> bytes:
    buf = BytesIO()
    pil_img.save(buf, format="PNG")
    return buf.getvalue()


def _encode_jpg_bytes(pil_img: Image.Image) -> bytes:
    buf = BytesIO()
    pil_img.convert("RGB").save(buf, format="JPEG", quality=95)
    return buf.getvalue()


def _encode_png_base64(pil_img: Image.Image) -> str:
    return base64.b64encode(_encode_png_bytes(pil_img)).decode("ascii")


def _build_mask_overlay_preview(canvas_pil: Image.Image, mask_u8: np.ndarray) -> Image.Image:
    arr = np.asarray(canvas_pil.convert("RGB")).astype(np.float32)
    m = (mask_u8 > 127).astype(np.float32)[:, :, None]
    tint = np.array([236.0, 72.0, 153.0], dtype=np.float32).reshape(1, 1, 3)
    blended = (1.0 - 0.42 * m) * arr + (0.42 * m) * tint
    return Image.fromarray(np.clip(blended, 0.0, 255.0).astype(np.uint8))


def _decontaminate_rgba_edges(rgb: np.ndarray, alpha_u8: np.ndarray) -> np.ndarray:
    """Propagate interior foreground RGB outward into semi-transparent edge pixels to prevent studio halos."""
    out_rgb = rgb.copy()
    core = cv2.erode((alpha_u8 >= 235).astype(np.uint8) * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    fringe = (alpha_u8 > 0) & (core == 0)
    if fringe.any() and (core > 0).any():
        inp_mask = ((alpha_u8 > 0) & (core == 0)).astype(np.uint8) * 255
        repaired = cv2.inpaint(out_rgb, inp_mask, 4, cv2.INPAINT_TELEA)
        out_rgb[fringe] = repaired[fringe]
    return np.dstack([out_rgb, alpha_u8])


def _is_zerogpu_quota_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "zerogpu quota" in msg or "exceeded your gpu quota" in msg or "exceeded your zerogpu" in msg


def _smooth_1d(arr: np.ndarray, k: int) -> np.ndarray:
    k = max(3, int(k) | 1)
    pad = k // 2
    padded = np.pad(arr.astype(np.float32), (pad, pad), mode="edge")
    kernel = np.ones(k, dtype=np.float32) / float(k)
    return np.convolve(padded, kernel, mode="valid")


def _detect_collar_and_shoulders(mask_u8: np.ndarray) -> dict[str, float]:
    """Detect garment collar peaks and shoulder seam corners from alpha silhouette."""
    ch, cw = mask_u8.shape[:2]
    m = mask_u8 > 90
    y_top = np.full(cw, float(ch), dtype=np.float32)
    for x in range(cw):
        ys = np.where(m[:, x])[0]
        if len(ys):
            y_top[x] = float(ys[0])

    valid_xs = np.where(y_top < ch)[0]
    if len(valid_xs) < 16:
        return {
            "neck_lx": 0.36 * cw, "neck_ly": 0.02 * ch,
            "neck_rx": 0.64 * cw, "neck_ry": 0.02 * ch,
            "sh_lx": 0.18 * cw, "sh_ly": 0.07 * ch,
            "sh_rx": 0.82 * cw, "sh_ry": 0.07 * ch,
        }

    y_sm = _smooth_1d(y_top, max(5, cw // 55))

    lx0, lx1 = max(0, int(0.24 * cw)), max(1, int(0.49 * cw))
    rx0, rx1 = min(cw - 2, int(0.51 * cw)), min(cw, int(0.76 * cw))

    l_scores = y_sm[lx0:lx1] + 0.035 * np.abs(np.arange(lx0, lx1, dtype=np.float32) - 0.38 * cw)
    r_scores = y_sm[rx0:rx1] + 0.035 * np.abs(np.arange(rx0, rx1, dtype=np.float32) - 0.62 * cw)
    neck_lx = int(lx0 + int(np.argmin(l_scores)))
    neck_rx = int(rx0 + int(np.argmin(r_scores)))
    neck_ly = float(y_sm[neck_lx])
    neck_ry = float(y_sm[neck_rx])

    # On high mock-neck collars, step slightly outward if collar wall drops vertically to shoulder seam
    step_c = max(6, int(0.028 * cw))
    while neck_lx - step_c > int(0.26 * cw):
        dy = float(y_sm[neck_lx - step_c] - y_sm[neck_lx])
        if 8.0 < dy < 0.045 * ch and float(y_sm[neck_lx]) < 0.022 * ch:
            neck_lx -= step_c // 2
            break
        break
    while neck_rx + step_c < int(0.74 * cw):
        dy = float(y_sm[neck_rx + step_c] - y_sm[neck_rx])
        if 8.0 < dy < 0.045 * ch and float(y_sm[neck_rx]) < 0.022 * ch:
            neck_rx += step_c // 2
            break
        break

    step = max(8, int(0.032 * cw))
    sh_lx = max(int(valid_xs.min()), int(0.14 * cw))
    for x in range(neck_lx, max(step + 2, int(0.06 * cw)), -4):
        slope = (float(y_sm[x - step]) - float(y_sm[x])) / float(step)
        drop = float(y_sm[x]) - neck_ly
        sh_lx = x
        if slope >= 0.88 or drop > 0.145 * cw:
            break

    sh_rx = min(int(valid_xs.max()), int(0.86 * cw))
    for x in range(neck_rx, min(cw - step - 3, int(0.94 * cw)), 4):
        slope = (float(y_sm[x + step]) - float(y_sm[x])) / float(step)
        drop = float(y_sm[x]) - neck_ry
        sh_rx = x
        if slope >= 0.88 or drop > 0.145 * cw:
            break

    if sh_rx - sh_lx < 0.28 * cw:
        sh_lx = int(max(valid_xs.min(), round(0.20 * cw)))
        sh_rx = int(min(valid_xs.max(), round(0.80 * cw)))

    return {
        "neck_lx": float(neck_lx),
        "neck_ly": float(y_sm[neck_lx]),
        "neck_rx": float(neck_rx),
        "neck_ry": float(y_sm[neck_rx]),
        "sh_lx": float(sh_lx),
        "sh_ly": float(y_sm[sh_lx]),
        "sh_rx": float(sh_rx),
        "sh_ry": float(y_sm[sh_rx]),
    }


def _solve_tps_remap(
    src_rgba: np.ndarray,
    src_pts: np.ndarray,
    dst_pts: np.ndarray,
    out_hw: tuple[int, int],
    roi_pad: int = 28,
    grid_step: int = 6,
    reg: float = 1.2e-3,
) -> np.ndarray:
    """Warp src_rgba onto (H, W, 4) using premultiplied-alpha 2D Thin-Plate Spline inverse mapping."""
    out_h, out_w = out_hw
    sh, sw = src_rgba.shape[:2]
    out = np.zeros((out_h, out_w, 4), dtype=np.uint8)
    if sh < 4 or sw < 4 or len(src_pts) < 4:
        return out

    s_pts = np.asarray(src_pts, dtype=np.float64).copy()
    d_pts = np.asarray(dst_pts, dtype=np.float64).copy()

    # Anti-aliased area pre-downsampling when shrinking high-res studio garment crops
    s_span = np.maximum(16.0, s_pts.max(axis=0) - s_pts.min(axis=0))
    d_span = np.maximum(16.0, d_pts.max(axis=0) - d_pts.min(axis=0))
    avg_scale = float(np.clip(max(d_span[0] / s_span[0], d_span[1] / s_span[1]) * 1.25, 0.22, 1.0))

    a_orig = src_rgba[:, :, 3:4].astype(np.float32) / 255.0
    premul_full = np.concatenate([
        src_rgba[:, :, :3].astype(np.float32) * a_orig,
        src_rgba[:, :, 3:4].astype(np.float32),
    ], axis=2)

    if avg_scale < 0.82 and min(sw, sh) > 160:
        nsw = max(32, int(round(sw * avg_scale)))
        nsh = max(32, int(round(sh * avg_scale)))
        premul_src = cv2.resize(premul_full, (nsw, nsh), interpolation=cv2.INTER_AREA)
        s_pts[:, 0] *= float(nsw) / float(sw)
        s_pts[:, 1] *= float(nsh) / float(sh)
        sw_eff, sh_eff = float(nsw), float(nsh)
    else:
        premul_src = premul_full
        sw_eff, sh_eff = float(sw), float(sh)

    # Add 4 outer frame boundary anchors (mapped via best-fit affine) to prevent foldover outside hull
    M_aff = np.hstack([np.ones((len(d_pts), 1), dtype=np.float64), d_pts])
    aff_params, _, _, _ = np.linalg.lstsq(M_aff, s_pts, rcond=None)
    dx0, dy0 = d_pts.min(axis=0) - max(48.0, 0.35 * float(max(d_span)))
    dx1, dy1 = d_pts.max(axis=0) + max(48.0, 0.35 * float(max(d_span)))
    frame_d = np.array([[dx0, dy0], [dx1, dy0], [dx0, dy1], [dx1, dy1]], dtype=np.float64)
    frame_s = np.hstack([np.ones((4, 1), dtype=np.float64), frame_d]) @ aff_params

    d_all = np.vstack([d_pts, frame_d])
    s_all = np.vstack([s_pts, frame_s])
    n_pts = len(d_all)

    cx_d, cy_d = d_all.mean(axis=0)
    sc_d = max(20.0, float(np.max(np.abs(d_all - np.array([cx_d, cy_d])))))
    Q = (d_all - np.array([cx_d, cy_d])) / sc_d

    diff = Q[:, None, :] - Q[None, :, :]
    r2 = np.sum(diff * diff, axis=2)
    K = np.where(r2 > 1e-12, r2 * np.log(np.maximum(r2, 1e-12)), 0.0)
    K[np.diag_indices(n_pts)] += reg
    # Lighter regularization on interior landmarks, slightly stronger on outer frame
    K[n_pts - 4:, n_pts - 4:] += np.eye(4) * (reg * 4.0)

    P_mat = np.hstack([np.ones((n_pts, 1), dtype=np.float64), Q])
    L = np.zeros((n_pts + 3, n_pts + 3), dtype=np.float64)
    L[:n_pts, :n_pts] = K
    L[:n_pts, n_pts:] = P_mat
    L[n_pts:, :n_pts] = P_mat.T

    rhs = np.zeros((n_pts + 3, 2), dtype=np.float64)
    rhs[:n_pts, :] = s_all
    params, _, _, _ = np.linalg.lstsq(L, rhs, rcond=None)
    W_tps = params[:n_pts, :]
    A_tps = params[n_pts:, :]

    rx0 = max(0, int(np.floor(d_pts[:, 0].min())) - roi_pad)
    ry0 = max(0, int(np.floor(d_pts[:, 1].min())) - roi_pad)
    rx1 = min(out_w, int(np.ceil(d_pts[:, 0].max())) + roi_pad)
    ry1 = min(out_h, int(np.ceil(d_pts[:, 1].max())) + roi_pad)
    rw, rh = rx1 - rx0, ry1 - ry0
    if rw < 4 or rh < 4:
        return out

    gw_c = max(4, rw // grid_step + 2)
    gh_c = max(4, rh // grid_step + 2)
    gx = np.linspace(float(rx0), float(rx1 - 1), gw_c, dtype=np.float64)
    gy = np.linspace(float(ry0), float(ry1 - 1), gh_c, dtype=np.float64)
    gxx, gyy = np.meshgrid(gx, gy)
    pts_q = np.stack([(gxx - cx_d) / sc_d, (gyy - cy_d) / sc_d], axis=-1).reshape(-1, 2)

    d_grid = pts_q[:, None, :] - Q[None, :, :]
    r2_grid = np.sum(d_grid * d_grid, axis=2)
    U_grid = np.where(r2_grid > 1e-12, r2_grid * np.log(np.maximum(r2_grid, 1e-12)), 0.0)
    mapped = U_grid @ W_tps + A_tps[0:1, :] + pts_q @ A_tps[1:, :]

    map_u_c = mapped[:, 0].reshape(gh_c, gw_c).astype(np.float32)
    map_v_c = mapped[:, 1].reshape(gh_c, gw_c).astype(np.float32)
    map_u = cv2.resize(map_u_c, (rw, rh), interpolation=cv2.INTER_CUBIC)
    map_v = cv2.resize(map_v_c, (rw, rh), interpolation=cv2.INTER_CUBIC)

    # Zero out any out-of-bounds extrapolation beyond [0..sw_eff, 0..sh_eff]
    warped = cv2.remap(
        premul_src,
        map_u,
        map_v,
        interpolation=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(0.0, 0.0, 0.0, 0.0),
    )
    valid_uv = (map_u >= -0.5) & (map_u <= sw_eff - 0.5) & (map_v >= -0.5) & (map_v <= sh_eff - 0.5)
    w_a = np.where(valid_uv, np.clip(warped[:, :, 3], 0.0, 255.0), 0.0)
    denom = np.maximum(w_a[:, :, None] / 255.0, 1e-3)
    w_rgb = np.where(w_a[:, :, None] > 0.5, np.clip(warped[:, :, :3] / denom, 0.0, 255.0), 0.0)

    out[ry0:ry1, rx0:rx1, :3] = w_rgb.astype(np.uint8)
    out[ry0:ry1, rx0:rx1, 3] = w_a.astype(np.uint8)
    return out


def _warp_garment_monotonic_rows(
    src_rgba: np.ndarray,
    src_rows: list[tuple[float, float, float]],
    dst_rows: list[tuple[float, float, float]],
    out_hw: tuple[int, int],
) -> np.ndarray:
    """Map a torso by ordered (y, left, right) cross-sections without foldovers.

    Every output row samples exactly one input row. Horizontal belt/seam details
    stay horizontal and y cannot reverse; widths and center follow the person.
    Alpha is remapped premultiplied to avoid studio-background edge halos.
    """
    out_h, out_w = out_hw
    out = np.zeros((out_h, out_w, 4), dtype=np.uint8)
    if len(src_rows) < 2 or len(src_rows) != len(dst_rows):
        return out
    src, dst = np.asarray(src_rows, np.float64), np.asarray(dst_rows, np.float64)
    if not np.isfinite(src).all() or not np.isfinite(dst).all():
        raise ValueError("Garment cross-sections must be finite")
    if np.any(np.diff(src[:, 0]) <= 0) or np.any(np.diff(dst[:, 0]) <= 0):
        raise ValueError("Garment cross-sections must be strictly increasing")
    if np.any(src[:, 2] <= src[:, 1]) or np.any(dst[:, 2] <= dst[:, 1]):
        raise ValueError("Garment cross-sections must have positive width")

    y0 = max(0, int(np.ceil(dst[0, 0])))
    y1 = min(out_h, int(np.floor(dst[-1, 0])) + 1)
    if y1 <= y0:
        return out
    yy = np.arange(y0, y1, dtype=np.float32)
    sy = np.interp(yy, dst[:, 0], src[:, 0]).astype(np.float32)
    sc = np.interp(sy, src[:, 0], 0.5 * (src[:, 1] + src[:, 2])).astype(np.float32)
    sh = np.interp(sy, src[:, 0], 0.5 * (src[:, 2] - src[:, 1])).astype(np.float32)
    dc = np.interp(yy, dst[:, 0], 0.5 * (dst[:, 1] + dst[:, 2])).astype(np.float32)
    dh = np.interp(yy, dst[:, 0], 0.5 * (dst[:, 2] - dst[:, 1])).astype(np.float32)
    xx = np.arange(out_w, dtype=np.float32)[None, :]
    map_u = sc[:, None] + (xx - dc[:, None]) * (sh / dh)[:, None]
    map_v = np.broadcast_to(sy[:, None], map_u.shape).copy()
    a = src_rgba[:, :, 3:4].astype(np.float32) / 255.0
    premul = np.concatenate((src_rgba[:, :, :3].astype(np.float32) * a,
                            src_rgba[:, :, 3:4].astype(np.float32)), axis=2)
    warped = cv2.remap(premul, map_u, map_v, cv2.INTER_LINEAR,
                       borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    wa = np.clip(warped[:, :, 3], 0, 255)
    rgb = np.where(wa[:, :, None] > 0.5,
                   warped[:, :, :3] / np.maximum(wa[:, :, None] / 255.0, 1e-3), 0)
    out[y0:y1, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    out[y0:y1, :, 3] = wa.astype(np.uint8)
    return out


def _detect_garment_waist_row(
    rgba: np.ndarray, shoulder_y: float, shoulder_width: float, hem_y: float,
) -> float:
    """Find a dress waist from a sustained torso constriction or horizontal seam.

    Search only the bodice region, exclude sleeve wings from the edge signal,
    and require a seam to span both sides of the center placket. A single
    button, print speck or vertical placket cannot win the row vote.
    """
    h, w = rgba.shape[:2]
    mask = rgba[:, :, 3] > 100
    length = max(20.0, hem_y - shoulder_y)
    y0 = max(1, int(round(shoulder_y + max(0.30 * shoulder_width, 0.16 * length))))
    y1 = min(h - 2, int(round(shoulder_y + min(1.50 * shoulder_width, 0.48 * length))))
    default = float(np.clip(shoulder_y + 0.30 * length, y0, max(y0, y1)))
    if y1 <= y0 + 12:
        return default
    cx = 0.5 * w
    x0, x1 = max(0, int(cx - 0.34 * shoulder_width)), min(w, int(cx + 0.34 * shoulder_width))
    if x1 <= x0 + 12:
        return default
    gray = cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_RGB2GRAY).astype(np.float32)
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    dy = np.abs(gray[2:, :] - gray[:-2, :]) * 0.5
    votes = []
    widths = []
    for y in range(y0, y1 + 1):
        row = mask[y]
        xs = np.flatnonzero(row)
        widths.append(float(xs[-1] - xs[0]) if len(xs) > 8 else float(w))
        good = mask[y - 1, x0:x1] & mask[y + 1, x0:x1]
        vals = dy[y - 1, x0:x1]
        left = vals[:len(vals) // 2][good[:len(vals) // 2]]
        right = vals[len(vals) // 2:][good[len(vals) // 2:]]
        if len(left) > 6 and len(right) > 6:
            # Lower quantile requires a broad horizontal signal, not one dark spot.
            votes.append(min(float(np.percentile(left, 60)), float(np.percentile(right, 60))))
        else:
            votes.append(0.0)
    vote = _smooth_1d(np.asarray(votes), 3)
    peak = int(np.argmax(vote))
    if vote[peak] > max(2.5, float(np.median(vote)) * 2.3):
        # A belt has two edges. Group strong neighboring rows into one waist band.
        near = np.flatnonzero((vote >= max(2.5, 0.55 * vote[peak]))
                              & (np.abs(np.arange(len(vote)) - peak) <= 0.10 * shoulder_width))
        if len(near):
            return float(y0 + np.average(near, weights=vote[near]))
    widths = _smooth_1d(np.asarray(widths), max(5, int(0.07 * shoulder_width)))
    narrow = np.flatnonzero(widths <= np.percentile(widths, 20))
    if len(narrow) and float(widths.max() - widths.min()) > 0.08 * shoulder_width:
        return float(y0 + np.median(narrow))
    return default

class TryOn2DService:
    """Multi-tier pre-trained Virtual Try-On orchestrator (IDM-VTON + FASHN-VTON + OOTDiffusion + Local RMBG-1.4/SegFormer-B2)."""

    MODEL_SCHEMA = "pretrained_vton_multitier"

    def __init__(self, cache_dir: Path | None = None) -> None:
        self.fashn_spaces = [
            ("fashn-ai/fashn-vton-1.5", "https://fashn-ai-fashn-vton-1-5.hf.space", "/gradio_api"),
            ("merve/fashn-vton-1.5", "https://merve-fashn-vton-1-5.hf.space", "/gradio_api"),
        ]
        self.idm_spaces = [
            ("yisol/IDM-VTON", "https://yisol-idm-vton.hf.space", ""),
            ("Nymbo/Virtual-Try-On", "https://nymbo-virtual-try-on.hf.space", ""),
        ]
        self.ootd_space = ("levihsu/OOTDiffusion", "https://levihsu-ootdiffusion.hf.space", "/gradio_api")
        self.segformer_onnx_path = ROOT / "weights" / "segformer_b2_clothes.onnx"
        self.rmbg_onnx_path = ROOT / "weights" / "rmbg_1_4.onnx"
        self.cache_dir = cache_dir or (ROOT / "uploads" / "tryon_cache")
        self._segformer_session: Any = None
        self._segformer_input_name: str = ""
        self._rmbg_session: Any = None
        self._rmbg_input_name: str = ""
        self._anon_zerogpu_cooldown_until: float = 0.0
        self._garment_rgba_mem_cache: dict[str, np.ndarray] = {}

    def _create_ort_session(self, onnx_path: Path) -> Any | None:
        if not onnx_path.is_file():
            return None
        try:
            import onnxruntime as ort
            opts = ort.SessionOptions()
            opts.intra_op_num_threads = min(8, max(2, os.cpu_count() or 4))
            opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            return ort.InferenceSession(str(onnx_path), sess_options=opts, providers=["CPUExecutionProvider"])
        except Exception as exc:
            logger.warning("Could not load ONNX session %s: %s", onnx_path.name, exc)
            return None

    def _get_segformer_session(self) -> tuple[Any, str] | None:
        if self._segformer_session is not None:
            return self._segformer_session, self._segformer_input_name
        sess = self._create_ort_session(self.segformer_onnx_path)
        if sess is None:
            return None
        self._segformer_session = sess
        self._segformer_input_name = sess.get_inputs()[0].name
        return sess, self._segformer_input_name

    def _get_rmbg_session(self) -> tuple[Any, str] | None:
        if self._rmbg_session is not None:
            return self._rmbg_session, self._rmbg_input_name
        sess = self._create_ort_session(self.rmbg_onnx_path)
        if sess is None:
            return None
        self._rmbg_session = sess
        self._rmbg_input_name = sess.get_inputs()[0].name
        return sess, self._rmbg_input_name

    def _run_segformer_parsing(self, rgb_np: np.ndarray) -> np.ndarray | None:
        pair = self._get_segformer_session()
        if pair is None:
            return None
        sess, in_name = pair
        h, w = rgb_np.shape[:2]
        inp = cv2.resize(rgb_np, (512, 512), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0
        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
        inp = ((inp - mean) / std).transpose(2, 0, 1)[None, ...]
        logits = sess.run(None, {in_name: inp})[0][0]
        up = np.empty((logits.shape[0], h, w), dtype=np.float32)
        for c in range(logits.shape[0]):
            up[c] = cv2.resize(logits[c], (w, h), interpolation=cv2.INTER_LINEAR)
        return np.argmax(up, axis=0).astype(np.uint8)

    def _run_rmbg_matting(self, rgb_np: np.ndarray) -> np.ndarray | None:
        """Run official pre-trained briaai/RMBG-1.4 ONNX to get shadow-free alpha matte in [0, 1]."""
        pair = self._get_rmbg_session()
        if pair is None:
            return None
        sess, in_name = pair
        h, w = rgb_np.shape[:2]
        inp = cv2.resize(rgb_np, (1024, 1024), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0
        inp = (inp - 0.5).transpose(2, 0, 1)[None, ...]
        out = sess.run(None, {in_name: inp})[0][0, 0]
        lo, hi = float(out.min()), float(out.max())
        if hi - lo > 1e-5:
            out = (out - lo) / (hi - lo)
        return cv2.resize(out, (w, h), interpolation=cv2.INTER_LINEAR)

    def _auth_headers(self, request_hf_token: str | None = None) -> dict[str, str]:
        token = (request_hf_token or os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN") or "").strip()
        if token and not token.lower().startswith("bearer "):
            return {"Authorization": f"Bearer {token}"}
        if token:
            return {"Authorization": token}
        return {}

    def status(self) -> dict[str, Any]:
        blockers: list[str] = []
        if not (ROOT / "weights" / "yolov8n-pose.pt").is_file():
            blockers.append("pose_weights_missing")
        if not (ROOT / "weights" / "yolov8n-seg.pt").is_file():
            blockers.append("seg_weights_missing")

        has_hf_token = bool((os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN") or "").strip())
        has_local_segformer = self.segformer_onnx_path.is_file()
        has_local_rmbg = self.rmbg_onnx_path.is_file()
        return {
            "available": len(blockers) == 0,
            "status": "ready" if len(blockers) == 0 else "blocked",
            "model_id": self.MODEL_SCHEMA,
            "model_version": "FASHN-VTON 1.5 (generative) + IDM-VTON / OOTDiffusion",
            "training_mode": "official_pretrained_weights",
            "trained_epochs": None,
            "validation_metrics": {
                "cloud_primary": "fashn-ai/fashn-vton-1.5",
                "cloud_fallback": "yisol/IDM-VTON (upper only) + levihsu/OOTDiffusion",
                "local_composite_fallback": False,
                "remote_inference_verified": False,
                "local_segformer_ready": has_local_segformer,
                "local_rmbg_ready": has_local_rmbg,
                "hf_token_configured": has_hf_token,
            },
            "supported_categories": ["upper", "lower", "dress"],
            "device": "cloud_gpu_generative",
            "blockers": blockers,
            "warnings": [
                "Ảnh mặc thử được sinh bằng FASHN-VTON trên GPU dịch vụ; ảnh người và ảnh trang phục được gửi tới nhà cung cấp Hugging Face.",
                "Trạng thái ready chỉ xác nhận đầu vào local; GPU, hạn mức và chất lượng dịch vụ cần được xác nhận bằng lượt sinh ảnh thật. Không trả ảnh ghép local thay thế.",
            ],
        }

    def _call_fashn_vton_space(
        self,
        model_label: str,
        base_url: str,
        api_prefix: str,
        person_jpg: bytes,
        garment_jpg: bytes,
        slot: str,
        hf_token: str | None = None,
    ) -> Image.Image:
        fashn_cat = {"upper": "tops", "lower": "bottoms", "dress": "one-pieces"}[slot]
        headers = self._auth_headers(hf_token)
        with requests.Session() as client:
            if headers:
                client.headers.update(headers)
            up_resp = client.post(
                f"{base_url}{api_prefix}/upload",
                files=[
                    ("files", ("person.jpg", person_jpg, "image/jpeg")),
                    ("files", ("garment.jpg", garment_jpg, "image/jpeg")),
                ],
                timeout=35.0,
            )
            up_resp.raise_for_status()
            p_srv, g_srv = up_resp.json()
            p_fd = {"path": p_srv, "url": f"{base_url}{api_prefix}/file={p_srv}", "orig_name": "person.jpg", "mime_type": "image/jpeg", "is_stream": False, "meta": {"_type": "gradio.FileData"}}
            g_fd = {"path": g_srv, "url": f"{base_url}{api_prefix}/file={g_srv}", "orig_name": "garment.jpg", "mime_type": "image/jpeg", "is_stream": False, "meta": {"_type": "gradio.FileData"}}

            call_resp = client.post(
                f"{base_url}{api_prefix}/call/try_on",
                json={"data": [p_fd, g_fd, fashn_cat, "flat-lay", 50, 1.5, 42, True]},
                timeout=30.0,
            )
            call_resp.raise_for_status()
            event_id = call_resp.json()["event_id"]

            ev_type = None
            with client.get(f"{base_url}{api_prefix}/call/try_on/{event_id}", stream=True, timeout=(15.0, 90.0)) as stream:
                stream.raise_for_status()
                for raw_line in stream.iter_lines(decode_unicode=True):
                    if not raw_line:
                        continue
                    line = raw_line.decode("utf-8", errors="replace") if isinstance(raw_line, bytes) else raw_line
                    if line.startswith("event:"):
                        ev_type = line.split(":", 1)[1].strip()
                    elif line.startswith("data:"):
                        raw_data = line.split(":", 1)[1].strip()
                        if ev_type == "complete":
                            parsed = json.loads(raw_data)
                            out_info = parsed[0]
                            img_url = out_info.get("url") or f"{base_url}{api_prefix}/file={out_info['path']}"
                            img_resp = client.get(img_url, timeout=30.0)
                            img_resp.raise_for_status()
                            with Image.open(BytesIO(img_resp.content)) as im:
                                return im.convert("RGB")
                        elif ev_type == "error":
                            raise RuntimeError(f"{model_label} SSE error: {raw_data}")
        raise RuntimeError(f"{model_label} stream closed unexpectedly")

    def _call_idm_vton_space(
        self,
        model_label: str,
        base_url: str,
        api_prefix: str,
        person_jpg: bytes,
        garment_jpg: bytes,
        mask_rgba_png: bytes | None,
        garment_desc: str,
        use_auto_upper_mask: bool,
        hf_token: str | None = None,
    ) -> Image.Image:
        headers = self._auth_headers(hf_token)
        with requests.Session() as client:
            if headers:
                client.headers.update(headers)
            files = [
                ("files", ("person.jpg", person_jpg, "image/jpeg")),
                ("files", ("garment.jpg", garment_jpg, "image/jpeg")),
            ]
            if not use_auto_upper_mask and mask_rgba_png is not None:
                files.append(("files", ("mask.png", mask_rgba_png, "image/png")))

            up_resp = client.post(f"{base_url}{api_prefix}/upload", files=files, timeout=45.0)
            up_resp.raise_for_status()
            uploaded = up_resp.json()

            p_srv, g_srv = uploaded[0], uploaded[1]
            p_fd = {"path": p_srv, "url": f"{base_url}{api_prefix}/file={p_srv}", "orig_name": "person.jpg", "mime_type": "image/jpeg", "is_stream": False, "meta": {"_type": "gradio.FileData"}}
            g_fd = {"path": g_srv, "url": f"{base_url}{api_prefix}/file={g_srv}", "orig_name": "garment.jpg", "mime_type": "image/jpeg", "is_stream": False, "meta": {"_type": "gradio.FileData"}}

            layers = []
            if not use_auto_upper_mask and len(uploaded) >= 3:
                m_srv = uploaded[2]
                layers.append({"path": m_srv, "url": f"{base_url}{api_prefix}/file={m_srv}", "orig_name": "mask.png", "mime_type": "image/png", "is_stream": False, "meta": {"_type": "gradio.FileData"}})

            editor_dict = {"background": p_fd, "layers": layers, "composite": None}
            payload = {"data": [editor_dict, g_fd, garment_desc, bool(use_auto_upper_mask), False, 25, 42]}
            call_resp = client.post(f"{base_url}{api_prefix}/call/tryon", json=payload, timeout=35.0)
            call_resp.raise_for_status()
            event_id = call_resp.json()["event_id"]

            ev_type = None
            with client.get(f"{base_url}{api_prefix}/call/tryon/{event_id}", stream=True, timeout=(15.0, 110.0)) as stream:
                stream.raise_for_status()
                for raw_line in stream.iter_lines(decode_unicode=True):
                    if not raw_line:
                        continue
                    line = raw_line.decode("utf-8", errors="replace") if isinstance(raw_line, bytes) else raw_line
                    if line.startswith("event:"):
                        ev_type = line.split(":", 1)[1].strip()
                    elif line.startswith("data:"):
                        raw_data = line.split(":", 1)[1].strip()
                        if ev_type == "complete":
                            parsed = json.loads(raw_data)
                            out_info = parsed[0]
                            img_url = out_info.get("url") or f"{base_url}{api_prefix}/file={out_info['path']}"
                            img_resp = client.get(img_url, timeout=30.0)
                            img_resp.raise_for_status()
                            with Image.open(BytesIO(img_resp.content)) as im:
                                return im.convert("RGB")
                        elif ev_type == "error":
                            raise RuntimeError(f"{model_label} SSE error: {raw_data}")
        raise RuntimeError(f"{model_label} stream closed unexpectedly")

    def _call_ootdiffusion_space(
        self,
        person_jpg: bytes,
        garment_jpg: bytes,
        slot: str,
        hf_token: str | None = None,
    ) -> Image.Image:
        model_label, base_url, api_prefix = self.ootd_space
        ootd_cat = {"upper": "Upper-body", "lower": "Lower-body", "dress": "Dress"}[slot]
        headers = self._auth_headers(hf_token)

        with requests.Session() as client:
            if headers:
                client.headers.update(headers)
            up_resp = client.post(
                f"{base_url}{api_prefix}/upload",
                files=[
                    ("files", ("person.jpg", person_jpg, "image/jpeg")),
                    ("files", ("garment.jpg", garment_jpg, "image/jpeg")),
                ],
                timeout=45.0,
            )
            up_resp.raise_for_status()
            p_srv, g_srv = up_resp.json()
            p_fd = {"path": p_srv, "url": f"{base_url}{api_prefix}/file={p_srv}", "orig_name": "person.jpg", "mime_type": "image/jpeg", "is_stream": False, "meta": {"_type": "gradio.FileData"}}
            g_fd = {"path": g_srv, "url": f"{base_url}{api_prefix}/file={g_srv}", "orig_name": "garment.jpg", "mime_type": "image/jpeg", "is_stream": False, "meta": {"_type": "gradio.FileData"}}

            call_resp = client.post(
                f"{base_url}{api_prefix}/call/process_dc",
                json={"data": [p_fd, g_fd, ootd_cat, 1, 20, 2.0, 42]},
                timeout=35.0,
            )
            call_resp.raise_for_status()
            event_id = call_resp.json()["event_id"]

            ev_type = None
            with client.get(f"{base_url}{api_prefix}/call/process_dc/{event_id}", stream=True, timeout=(15.0, 110.0)) as stream:
                stream.raise_for_status()
                for raw_line in stream.iter_lines(decode_unicode=True):
                    if not raw_line:
                        continue
                    line = raw_line.decode("utf-8", errors="replace") if isinstance(raw_line, bytes) else raw_line
                    if line.startswith("event:"):
                        ev_type = line.split(":", 1)[1].strip()
                    elif line.startswith("data:"):
                        raw_data = line.split(":", 1)[1].strip()
                        if ev_type == "complete":
                            parsed = json.loads(raw_data)
                            first_item = parsed[0][0]["image"] if isinstance(parsed[0], list) else parsed[0]
                            img_url = first_item.get("url") or f"{base_url}{api_prefix}/file={first_item['path']}"
                            img_resp = client.get(img_url, timeout=30.0)
                            img_resp.raise_for_status()
                            with Image.open(BytesIO(img_resp.content)) as im:
                                return im.convert("RGB")
                        elif ev_type == "error":
                            raise RuntimeError(f"{model_label} SSE error: {raw_data}")
        raise RuntimeError(f"{model_label} stream closed unexpectedly")

    def _extract_garment_crop_local(self, g_rgb: np.ndarray, slot: str) -> np.ndarray:
        """Extract tightly-cropped, shadow-free garment RGBA using pre-trained BRIA RMBG-1.4 + SegFormer-B2."""
        mem_key = hashlib.sha256(g_rgb.tobytes() + b"|" + slot.encode("utf-8")).hexdigest()[:24]
        cached_crop = self._garment_rgba_mem_cache.get(mem_key)
        if cached_crop is not None:
            return cached_crop

        h, w = g_rgb.shape[:2]
        g_seg = self._run_segformer_parsing(g_rgb)
        has_model = bool(g_seg is not None and int(np.isin(g_seg, [2, 11, 12, 13, 14, 15]).sum()) > int(0.018 * h * w))

        b = max(6, int(round(0.04 * min(h, w))))
        lab = cv2.cvtColor(g_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
        b_lab = np.concatenate([
            lab[:b, :, :].reshape(-1, 3),
            lab[-b:, :, :].reshape(-1, 3),
            lab[:, :b, :].reshape(-1, 3),
            lab[:, -b:, :].reshape(-1, 3),
        ], axis=0)
        med_bg_lab = np.median(b_lab, axis=0)
        std_bg_lab = np.maximum(np.std(b_lab, axis=0), np.array([2.2, 1.5, 1.5], dtype=np.float32))
        diff_bg = np.sqrt(np.sum(((lab - med_bg_lab) / std_bg_lab) ** 2, axis=2))
        gray = cv2.cvtColor(g_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
        local_std = np.sqrt(np.maximum(0.0, cv2.blur(gray * gray, (7, 7)) - cv2.blur(gray, (7, 7)) ** 2))
        med_bg_gray = float(np.median(cv2.cvtColor(g_rgb[:b, :, :], cv2.COLOR_RGB2GRAY)))

        rmbg_a = self._run_rmbg_matting(g_rgb)
        if rmbg_a is not None and float((rmbg_a > 0.35).sum()) > 0.03 * h * w:
            alpha_clean = np.clip((rmbg_a - 0.28) / 0.66, 0.0, 1.0)
            alpha_u8 = (alpha_clean * 255.0).astype(np.uint8)
        else:
            # Fallback studio LAB segmentation (e.g. synthetic flat-rectangle unit-test images)
            fg_seed = ((diff_bg > 4.2) | (local_std > 4.6)).astype(np.uint8) * 255
            fg_seed[:4, :] = 0
            fg_seed[-4:, :] = 0
            fg_seed[:, :4] = 0
            fg_seed[:, -4:] = 0
            fg_seed = cv2.morphologyEx(fg_seed, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
            alpha_u8 = fg_seed

        if has_model and g_seg is not None:
            slot_cls = [4, 7] if slot == "upper" else ([5, 6, 8] if slot == "lower" else [4, 5, 6, 7, 8])
            cloth_m = np.isin(g_seg, slot_cls).astype(np.uint8) * 255
            if (cloth_m > 0).sum() > int(0.04 * h * w):
                cloth_dil = cv2.dilate(cloth_m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
                alpha_u8 = cv2.bitwise_and(alpha_u8, cloth_dil)
                non_cloth = np.isin(g_seg, [1, 2, 3, 9, 10, 11, 12, 13, 14, 15]).astype(np.uint8) * 255
                non_cloth_dil = cv2.dilate(non_cloth, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
                alpha_u8[non_cloth_dil > 0] = 0
        else:
            # Heal any INT8 quantization pinholes inside solid non-background fabric
            solid_seed = (alpha_u8 >= 110).astype(np.uint8) * 255
            solid_closed = cv2.morphologyEx(solid_seed, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
            cnts, _ = cv2.findContours(solid_closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            outer_hull = np.zeros((h, w), dtype=np.uint8)
            for c in cnts:
                if cv2.contourArea(c) > 0.02 * h * w:
                    cv2.drawContours(outer_hull, [c], -1, 255, -1)
            definitely_fabric = (outer_hull > 0) & (diff_bg > 5.2)
            alpha_u8[definitely_fabric] = np.maximum(alpha_u8[definitely_fabric], 255)

        # Reject soft studio drop-shadows under dark/richly colored garments
        fg_pixels_gray = gray[alpha_u8 > 210]
        if len(fg_pixels_gray) > 200:
            med_fg_gray = float(np.median(fg_pixels_gray))
            if med_bg_gray - med_fg_gray > 75.0:
                shadow_thresh = med_fg_gray + 0.38 * (med_bg_gray - med_fg_gray)
                is_shadow = (gray > shadow_thresh) & (local_std < 11.0)
                alpha_u8[is_shadow] = 0

        bin_m = (alpha_u8 >= 95).astype(np.uint8) * 255
        num_l, lbls, stats, _ = cv2.connectedComponentsWithStats(bin_m)
        keep_m = np.zeros_like(bin_m)
        if num_l > 1:
            max_a = max(stats[i, cv2.CC_STAT_AREA] for i in range(1, num_l))
            for i in range(1, num_l):
                if stats[i, cv2.CC_STAT_AREA] >= 0.08 * max_a:
                    keep_m[lbls == i] = 255
            alpha_u8 = cv2.bitwise_and(alpha_u8, cv2.dilate(keep_m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))))

        ys, xs = np.where(alpha_u8 > 32)
        if len(ys) < 20:
            result_rgba = _decontaminate_rgba_edges(g_rgb, alpha_u8)
            return result_rgba

        gy0, gy1, gx0, gx1 = int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())
        c_rgb = g_rgb[gy0:gy1 + 1, gx0:gx1 + 1].copy()
        c_a = alpha_u8[gy0:gy1 + 1, gx0:gx1 + 1].copy()
        ch, cw = c_rgb.shape[:2]

        # Automatically detect sewn-in back-neck brand tags on flat-lay tops/dresses and open V/scoop neckline!
        if slot in ("upper", "dress") and not has_model:
            col_info = _detect_collar_and_shoulders(c_a)
            gn_lx, gn_ly = col_info["neck_lx"], col_info["neck_ly"]
            gn_rx, gn_ry = col_info["neck_rx"], col_info["neck_ry"]
            neck_w = max(20.0, gn_rx - gn_lx)
            neck_cx = 0.5 * (gn_lx + gn_rx)

            zx0 = max(0, int(round(min(0.40 * cw, gn_lx + 0.10 * neck_w))))
            zx1 = min(cw, int(round(max(0.60 * cw, gn_rx - 0.10 * neck_w))))
            zy0, zy1 = int(0.004 * ch), int(0.15 * ch)
            zone_a = c_a[zy0:zy1, zx0:zx1]

            ring_mask = np.zeros((ch, cw), dtype=bool)
            ring_mask[int(0.03 * ch):int(0.17 * ch), max(0, int(gn_lx - 0.10 * cw)):max(1, int(gn_lx))] = True
            ring_mask[int(0.03 * ch):int(0.17 * ch), min(cw - 1, int(gn_rx)):min(cw, int(gn_rx + 0.10 * cw))] = True
            ring_mask &= (c_a > 200)

            c_gray = cv2.cvtColor(c_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
            c_lab = cv2.cvtColor(c_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)

            # Check top neckline depression at center between gn_lx and gn_rx
            mid_x0 = max(0, int(round(neck_cx - 0.04 * cw)))
            mid_x1 = min(cw, int(round(neck_cx + 0.04 * cw)))
            mid_ys = np.where(c_a[:, mid_x0:mid_x1] > 95)[0]
            y_top_mid = float(np.percentile(mid_ys, 2)) if len(mid_ys) > 5 else 0.5 * (gn_ly + gn_ry)
            y_peak_avg = 0.5 * (gn_ly + gn_ry)
            is_wide_scoop_geom = (neck_w >= 0.285 * cw) and ((y_top_mid - y_peak_avg) >= 0.016 * ch)

            if ring_mask.sum() > 40 and (zone_a > 180).sum() > 30:
                med_collar_lab = np.median(c_lab[ring_mask], axis=0)
                med_collar_gray = float(np.median(c_gray[ring_mask]))
                std_collar_gray = float(np.std(c_gray[ring_mask]))
                z_lab = c_lab[zy0:zy1, zx0:zx1]
                z_gray = c_gray[zy0:zy1, zx0:zx1]
                tag_diff = np.sqrt(np.sum((z_lab - med_collar_lab) ** 2, axis=2))
                # On white/ivory garments (med_collar_gray > 175), reject dark lace eyelet shadows;
                # on dark/colored garments (e.g. Teis dress), detect bright tag pixels OR enclosed tag holes!
                if med_collar_gray <= 170.0:
                    bright_tag = (tag_diff > 20.0) & (z_gray > med_collar_gray + 22.0) & (zone_a > 90)
                    # Also catch enclosed alpha holes where RMBG-1.4 knocked out a white brand label inside a dark collar
                    inv_holes = (zone_a < 140).astype(np.uint8) * 255
                    hn, hlbl, hst, _ = cv2.connectedComponentsWithStats(inv_holes)
                    enclosed_hole = np.zeros_like(inv_holes)
                    zh_box, zw_box = zone_a.shape
                    for hid in range(1, hn):
                        hx, hy, hw_b, hh_b, harea = hst[hid]
                        if hx > 2 and hy > 2 and (hx + hw_b) < (zw_box - 2) and (hy + hh_b) < (zh_box - 2):
                            if 25 <= harea <= int(0.35 * zh_box * zw_box) and (z_gray[hlbl == hid].mean() > med_collar_gray + 35.0):
                                enclosed_hole[hlbl == hid] = 255
                    tag_cand = np.maximum(bright_tag.astype(np.uint8) * 255, enclosed_hole)
                    tag_cand = cv2.morphologyEx(tag_cand, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
                else:
                    z_std5 = np.sqrt(np.maximum(0.0, cv2.blur(z_gray ** 2, (5, 5)) - cv2.blur(z_gray, (5, 5)) ** 2))
                    tag_cand = ((tag_diff > 22.0) & (zone_a > 170) & (z_gray > med_collar_gray - 8.0) & (z_std5 < 16.0)).astype(np.uint8) * 255
                    tag_cand = cv2.morphologyEx(tag_cand, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
                    # Beige/white flat-lays often have a darker sewn-in label.
                    # The previous bright-only test kept that back lining and
                    # pasted its tag over the person's neck. Admit only compact
                    # horizontal central label components, not lace shadows or
                    # vertical lapel edges.
                    dark_label = ((tag_diff > 18.0) & (zone_a > 170)
                                  & (z_gray < med_collar_gray - 14.0)).astype(np.uint8) * 255
                    # Separate the rectangular label from a thin back-neck stitch.
                    dark_label = cv2.morphologyEx(dark_label, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
                    dark_label = cv2.morphologyEx(dark_label, cv2.MORPH_CLOSE, np.ones((3, 5), np.uint8))
                    dn, dl, ds, dc = cv2.connectedComponentsWithStats(dark_label)
                    for did in range(1, dn):
                        dx, dy, dw, dh, da = ds[did]
                        global_cx = zx0 + float(dc[did][0])
                        if (1.7 <= dw / max(1.0, dh) <= 12.0
                                and 0.018 * cw <= dw <= 0.22 * cw
                                and da >= 20 and da / max(1.0, dw * dh) >= 0.45
                                and abs(global_cx - neck_cx) <= 0.16 * neck_w
                                and zy0 + dy + dh < 0.11 * ch):
                            tag_cand[dl == did] = 255

                tn, _, tstats, tcent = cv2.connectedComponentsWithStats(tag_cand)
                garment_area = float((c_a > 127).sum())
                found_tag = None
                for tid in range(1, tn):
                    tx, ty, tw, th_box, tarea = tstats[tid]
                    fill_box = float(tarea) / max(1.0, float(tw * th_box))
                    min_fill = 0.28 if med_collar_gray <= 170.0 else 0.55
                    if (
                        0.00020 * garment_area <= tarea <= 0.030 * garment_area
                        and tw < 0.76 * (zx1 - zx0)
                        and fill_box >= min_fill
                    ):
                        if tx > 1 and (tx + tw) < (zx1 - zx0 - 1):
                            found_tag = (zx0 + tx, zy0 + ty, tw, th_box, zx0 + tcent[tid][0])
                            break

                # Also catch white-on-white scoop back-linings (e.g. Daniela) via front-binding horizontal Sobel seam
                scoop_seam_y = None
                if found_tag is None and is_wide_scoop_geom:
                    sy0 = min(ch - 4, max(2, int(round(y_top_mid + 0.018 * ch))))
                    sy1 = min(ch - 2, int(round(y_top_mid + 0.052 * ch)))
                    sx0 = max(0, int(round(neck_cx - 0.07 * cw)))
                    sx1 = min(cw, int(round(neck_cx + 0.07 * cw)))
                    if sy1 > sy0 + 6 and sx1 > sx0 + 8:
                        gy_abs = np.abs(cv2.Sobel(c_gray[sy0:sy1, sx0:sx1], cv2.CV_32F, 0, 1, ksize=3))
                        row_edge = np.percentile(gy_abs, 80, axis=1)
                        if float(row_edge.max()) >= 18.0:
                            scoop_seam_y = float(sy0 + int(np.argmax(row_edge)))

                if found_tag is not None or scoop_seam_y is not None:
                    if found_tag is not None:
                        _, ty, tw, th_box, tcx = found_tag
                        below_strip = c_a[
                            min(ch - 1, ty + th_box):min(ch, int(0.24 * ch)),
                            max(0, int(tcx - 0.04 * cw)):min(cw, int(tcx + 0.04 * cw)),
                        ]
                        has_open_slit = below_strip.size > 0 and (below_strip < 90).mean() > 0.15
                        scoop_bot_y = float(ty + th_box + 0.015 * ch)
                    else:
                        tcx = neck_cx
                        has_open_slit = False
                        scoop_bot_y = float(scoop_seam_y)

                    # A sewn-in tag is also common in crew-neck T-shirts.
                    # Require the broad front binding below it before choosing
                    # a scoop; a label alone is never evidence of a V neckline.
                    round_binding_y = None
                    if found_tag is not None:
                        by0 = int(round(ty + th_box + 0.04 * neck_w))
                        by1 = min(ch - 3, int(0.18 * ch), int(round(ty + th_box + 0.55 * neck_w)))
                        bx0 = max(0, int(round(neck_cx - 0.30 * neck_w)))
                        bx1 = min(cw, int(round(neck_cx + 0.30 * neck_w)))
                        binding_scores = []
                        smooth_gray = cv2.GaussianBlur(c_gray, (3, 3), 0)
                        for by in range(by0, by1):
                            edge = np.abs(smooth_gray[by + 2, bx0:bx1] - smooth_gray[by - 2, bx0:bx1])
                            mid = len(edge) // 2
                            if mid >= 6:
                                binding_scores.append(min(float(np.percentile(edge[:mid], 55)),
                                                          float(np.percentile(edge[mid:], 55))))
                        if binding_scores:
                            peak = int(np.argmax(binding_scores))
                            if binding_scores[peak] > max(5.0, 2.3 * float(np.median(binding_scores))):
                                round_binding_y = float(by0 + peak)
                                scoop_bot_y = round_binding_y

                    neck_cut = np.zeros((ch, cw), dtype=np.uint8)
                    if has_open_slit or is_wide_scoop_geom or round_binding_y is not None:
                        # Smooth parabolic scoop removal from inner collar peaks down to front neckline seam
                        x_in_l = gn_lx + 0.03 * neck_w
                        x_in_r = gn_rx - 0.03 * neck_w
                        xs_curve = np.linspace(x_in_l, x_in_r, 33, dtype=np.float32)
                        u_norm = (xs_curve - 0.5 * (x_in_l + x_in_r)) / max(1.0, 0.5 * (x_in_r - x_in_l))
                        ys_curve = y_peak_avg + (scoop_bot_y - y_peak_avg) * np.clip(1.0 - (u_norm ** 2), 0.0, 1.0)
                        poly_pts = np.vstack([
                            [[int(round(x_in_l)), 0]],
                            np.stack([np.round(xs_curve), np.round(ys_curve)], axis=1).astype(np.int32),
                            [[int(round(x_in_r)), 0]],
                        ])
                        cv2.fillPoly(neck_cut, [poly_pts], 255)

                        # Also open any enclosed background-colored keyhole slit right below tie-knot (e.g. Daniela)
                        kx0 = max(0, int(round(neck_cx - 0.058 * cw)))
                        kx1 = min(cw, int(round(neck_cx + 0.058 * cw)))
                        ky0 = min(ch - 2, int(round(scoop_bot_y + 4)))
                        ky1 = min(ch - 1, int(round(0.255 * ch)))
                        if kx1 > kx0 + 6 and ky1 > ky0 + 10:
                            sub_lab = c_lab[ky0:ky1, kx0:kx1]
                            sub_gray = c_gray[ky0:ky1, kx0:kx1]
                            sub_diff_bg = np.sqrt(np.sum(((sub_lab - med_bg_lab) / std_bg_lab) ** 2, axis=2))
                            chroma_bg = np.sqrt(
                                (sub_lab[:, :, 1] - med_bg_lab[1]) ** 2
                                + (sub_lab[:, :, 2] - med_bg_lab[2]) ** 2
                            )
                            sub_std3 = np.sqrt(np.maximum(0.0, cv2.blur(sub_gray ** 2, (3, 3)) - cv2.blur(sub_gray, (3, 3)) ** 2))
                            kh_cand = (
                                ((sub_diff_bg < 4.2) | ((chroma_bg < 4.5) & (sub_gray < med_collar_gray - 3.5) & (sub_gray > med_bg_gray - 42.0)))
                                & (sub_std3 < 6.5)
                            ).astype(np.uint8) * 255
                            kh_cand = cv2.morphologyEx(kh_cand, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
                            kn_cc, klbl, kst, _ = cv2.connectedComponentsWithStats(kh_cand)
                            kh_h, kh_w = kh_cand.shape
                            for kid in range(1, kn_cc):
                                kx_b, ky_b, kw_b, kh_b, karea = kst[kid]
                                if (
                                    karea >= 55
                                    and kw_b < 0.72 * kh_w
                                    and kx_b >= 1
                                    and (kx_b + kw_b) <= (kh_w - 1)
                                    and (ky_b + kh_b) <= (kh_h - 1)
                                ):
                                    neck_cut[ky0:ky1, kx0:kx1][klbl == kid] = 255
                    else:
                        # Trace true V-neck / folded lapel convergence down to real V-apex (eliminates double V-neck!)
                        vx0 = max(0, int(round(tcx - 0.11 * cw)))
                        vx1 = min(cw, int(round(tcx + 0.11 * cw)))
                        vy_start = min(ch - 2, int(round(ty + th_box + 4)))
                        vy_lim = min(ch - 1, int(round(0.268 * ch)))

                        detected_apex_y = None
                        detected_apex_x = float(tcx)
                        if std_collar_gray < 26.0 and vy_lim > vy_start + 20 and vx1 > vx0 + 8:
                            groove_rows = []
                            for ry in range(vy_start, vy_lim):
                                row_s = c_gray[ry, vx0:vx1]
                                rmin = float(row_s.min())
                                if (med_collar_gray - rmin >= 13.0) or (rmin < 0.48 * med_collar_gray and med_collar_gray > 20.0):
                                    groove_rows.append((ry, vx0 + int(np.argmin(row_s))))
                            if len(groove_rows) >= int(0.05 * ch):
                                # Find where continuous groove ends cleanly above empire seam
                                last_ry, last_rx = groove_rows[-1]
                                for idx_g in range(len(groove_rows) - 1):
                                    if groove_rows[idx_g + 1][0] - groove_rows[idx_g][0] > max(10, int(0.012 * ch)):
                                        if groove_rows[idx_g][0] >= int(0.16 * ch):
                                            last_ry, last_rx = groove_rows[idx_g]
                                            break
                                if last_ry >= int(0.16 * ch):
                                    detected_apex_y = int(last_ry + max(2, int(0.003 * ch)))
                                    detected_apex_x = float(last_rx)

                        no_lapel_evidence = detected_apex_y is None
                        if no_lapel_evidence:
                            detected_apex_y = int(round(ty + th_box + 0.015 * ch))

                        x_in_l = gn_lx + 0.04 * neck_w
                        x_in_r = gn_rx - 0.04 * neck_w
                        y_collar_fold = max(gn_ly, gn_ry) + 2.0
                        y_mid_lapel = y_collar_fold + 0.46 * (float(detected_apex_y) - y_collar_fold)
                        x_mid_l = detected_apex_x - 0.53 * (detected_apex_x - x_in_l)
                        x_mid_r = detected_apex_x + 0.53 * (x_in_r - detected_apex_x)

                        pts = np.array([
                            [int(round(x_in_l)), 0],
                            [int(round(x_in_l)), int(round(y_collar_fold))],
                            [int(round(x_mid_l)), int(round(y_mid_lapel))],
                            [int(round(detected_apex_x)), int(detected_apex_y)],
                            [int(round(x_mid_r)), int(round(y_mid_lapel))],
                            [int(round(x_in_r)), int(round(y_collar_fold))],
                            [int(round(x_in_r)), 0],
                        ], dtype=np.int32)
                        if no_lapel_evidence:
                            xs_curve = np.linspace(x_in_l, x_in_r, 33)
                            u = (xs_curve - 0.5 * (x_in_l + x_in_r)) / max(1.0, 0.5 * (x_in_r - x_in_l))
                            ys_curve = y_peak_avg + (detected_apex_y - y_peak_avg) * np.clip(1.0 - u * u, 0.0, 1.0)
                            pts = np.vstack(([[x_in_l, 0]], np.column_stack((xs_curve, ys_curve)),
                                             [[x_in_r, 0]])).round().astype(np.int32)
                        cv2.fillPoly(neck_cut, [pts], 255)

                    neck_cut_soft = cv2.GaussianBlur(neck_cut, (5, 5), 0).astype(np.float32) / 255.0
                    c_a = (c_a.astype(np.float32) * (1.0 - neck_cut_soft)).astype(np.uint8)

        c_a = cv2.GaussianBlur(cv2.erode(c_a, np.ones((2, 2), np.uint8)), (3, 3), 0)
        result_rgba = _decontaminate_rgba_edges(c_rgb, c_a)
        if len(self._garment_rgba_mem_cache) >= 16:
            self._garment_rgba_mem_cache.pop(next(iter(self._garment_rgba_mem_cache)))
        self._garment_rgba_mem_cache[mem_key] = result_rgba
        return result_rgba

    @staticmethod
    def _extract_person_anatomy(
        person_rgb: np.ndarray,
        seg: np.ndarray | None,
        keypoints: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Measure true person anatomical landmarks (excluding flared sleeves/arms from torso widths)."""
        h, w = person_rgb.shape[:2]
        ls_raw = _kp_xy(keypoints, KP_L_SHOULDER, 0.25)
        rs_raw = _kp_xy(keypoints, KP_R_SHOULDER, 0.25)
        le_raw = _kp_xy(keypoints, KP_L_ELBOW, 0.25)
        re_raw = _kp_xy(keypoints, KP_R_ELBOW, 0.25)
        lw_raw = _kp_xy(keypoints, KP_L_WRIST, 0.25)
        rw_raw = _kp_xy(keypoints, KP_R_WRIST, 0.25)
        lh_raw = _kp_xy(keypoints, KP_L_HIP, 0.25)
        rh_raw = _kp_xy(keypoints, KP_R_HIP, 0.25)
        lk_raw = _kp_xy(keypoints, KP_L_KNEE, 0.25)
        rk_raw = _kp_xy(keypoints, KP_R_KNEE, 0.25)
        la_raw = _kp_xy(keypoints, KP_L_ANKLE, 0.25)
        ra_raw = _kp_xy(keypoints, KP_R_ANKLE, 0.25)

        def _order_lr(a: np.ndarray | None, b: np.ndarray | None, def_l: tuple[float, float], def_r: tuple[float, float]) -> tuple[np.ndarray, np.ndarray]:
            if a is not None and b is not None:
                return (a.copy(), b.copy()) if a[0] <= b[0] else (b.copy(), a.copy())
            return np.array(def_l, dtype=np.float32), np.array(def_r, dtype=np.float32)

        sh_l_kp, sh_r_kp = _order_lr(ls_raw, rs_raw, (0.36 * w, 0.20 * h), (0.64 * w, 0.20 * h))
        sh_span = max(44.0, float(sh_r_kp[0] - sh_l_kp[0]))
        sh_cx = 0.5 * float(sh_l_kp[0] + sh_r_kp[0])
        sh_y = 0.5 * float(sh_l_kp[1] + sh_r_kp[1])

        hip_l_kp, hip_r_kp = _order_lr(lh_raw, rh_raw, (sh_l_kp[0] + 0.08 * sh_span, sh_y + 1.45 * sh_span), (sh_r_kp[0] - 0.08 * sh_span, sh_y + 1.45 * sh_span))
        hip_y = 0.5 * float(hip_l_kp[1] + hip_r_kp[1])
        torso_h = max(64.0, hip_y - sh_y)

        el_l, el_r = _order_lr(le_raw, re_raw, (sh_l_kp[0] - 0.16 * sh_span, sh_y + 0.52 * torso_h), (sh_r_kp[0] + 0.16 * sh_span, sh_y + 0.52 * torso_h))
        wr_l, wr_r = _order_lr(lw_raw, rw_raw, (sh_l_kp[0] - 0.18 * sh_span, hip_y + 0.02 * torso_h), (sh_r_kp[0] + 0.18 * sh_span, hip_y + 0.02 * torso_h))
        kn_l, kn_r = _order_lr(lk_raw, rk_raw, (hip_l_kp[0], hip_y + 0.85 * torso_h), (hip_r_kp[0], hip_y + 0.85 * torso_h))
        an_l, an_r = _order_lr(la_raw, ra_raw, (hip_l_kp[0], min(0.92 * h, hip_y + 1.65 * torso_h)), (hip_r_kp[0], min(0.92 * h, hip_y + 1.65 * torso_h)))

        # Refine wrist x-centers and measure wrist widths directly from arm segmentation
        wrist_w = max(16.0, 0.155 * sh_span)
        if seg is not None:
            arms_m = np.isin(seg, [14, 15])
            for side_w, is_left in ((wr_l, True), (wr_r, False)):
                wy0 = max(0, int(round(side_w[1] - 6)))
                wy1 = min(h, int(round(side_w[1] + 6)))
                sub = arms_m[wy0:wy1, :int(round(sh_cx))] if is_left else arms_m[wy0:wy1, int(round(sh_cx)):]
                xs_w = np.where(sub)[1]
                if len(xs_w) >= 6:
                    if not is_left:
                        xs_w = xs_w + int(round(sh_cx))
                    side_w[0] = float(np.median(xs_w))
                    wrist_w = float(np.clip(np.percentile(xs_w, 95) - np.percentile(xs_w, 5), 15.0, 0.24 * sh_span))

        # True anatomical shoulder seam tips (acromion, NOT flared T-shirt sleeves)
        sh_seam_l = np.array([float(sh_l_kp[0] - 0.105 * sh_span), float(sh_l_kp[1] - 0.045 * torso_h)], dtype=np.float32)
        sh_seam_r = np.array([float(sh_r_kp[0] + 0.105 * sh_span), float(sh_r_kp[1] - 0.045 * torso_h)], dtype=np.float32)
        p_sh_w = float(sh_seam_r[0] - sh_seam_l[0])

        person_gray = cv2.cvtColor(person_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
        neck_lx, neck_rx = sh_cx - 0.205 * sh_span, sh_cx + 0.205 * sh_span
        neck_y = sh_y - 0.145 * torso_h

        waist_lx, waist_rx = sh_cx - 0.51 * sh_span, sh_cx + 0.51 * sh_span
        lower_top_y = hip_y - 0.09 * torso_h
        wb_lx, wb_rx = sh_cx - 0.62 * sh_span, sh_cx + 0.62 * sh_span
        hip_lx, hip_rx = sh_cx - 0.66 * sh_span, sh_cx + 0.66 * sh_span

        shoe_l_cx, shoe_r_cx = float(an_l[0]), float(an_r[0])
        shoe_l_top_y, shoe_r_top_y = float(an_l[1]), float(an_r[1])
        shoe_l_w, shoe_r_w = 0.26 * sh_span, 0.26 * sh_span

        if seg is not None:
            shirt_dil = cv2.dilate((seg == 4).astype(np.uint8) * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))) > 0
            ny0 = max(0, int(round(sh_y - 0.28 * torso_h)))
            ny1 = min(h, int(round(sh_y - 0.09 * torso_h)))
            n_l_list, n_r_list = [], []
            for ry in range(ny0, ny1):
                nxs = np.where((seg[ry] == 11) & (~shirt_dil[ry]))[0]
                if len(nxs) >= 8:
                    span_n = float(nxs.max() - nxs.min())
                    if 0.25 * sh_span <= span_n <= 0.68 * sh_span:
                        n_l_list.append(float(nxs.min()))
                        n_r_list.append(float(nxs.max()))
            if len(n_l_list) >= 3:
                neck_lx = float(np.median(n_l_list))
                neck_rx = float(np.median(n_r_list))

            # Pure torso waist width (below short-sleeve flare, excluding arms 14/15)
            wy0 = max(0, int(round(sh_y + 0.38 * torso_h)))
            wy1 = min(h, int(round(sh_y + 0.65 * torso_h)))
            w_l_list, w_r_list = [], []
            for ry in range(wy0, wy1):
                txs = np.where(np.isin(seg[ry], [4, 7]))[0]
                if len(txs) >= 12:
                    w_l_list.append(float(txs.min()))
                    w_r_list.append(float(txs.max()))
            if len(w_l_list) >= 4:
                waist_lx = max(sh_seam_l[0] + 0.04 * sh_span, float(np.median(w_l_list)))
                waist_rx = min(sh_seam_r[0] - 0.04 * sh_span, float(np.median(w_r_list)))

            # Lower garment top / hip contour (jeans/skirt, excluding arms)
            lower_m = np.isin(seg, [5, 6, 8])
            lys = np.where(lower_m)[0]
            if len(lys) > 40:
                lower_top_y = float(np.percentile(lys, 1.5))
                wby0 = max(0, int(round(lower_top_y)))
                wby1 = min(h, int(round(lower_top_y + 0.07 * torso_h)))
                wb_xs = np.where(lower_m[wby0:wby1, :])[1]
                if len(wb_xs) >= 15:
                    wb_lx, wb_rx = float(np.percentile(wb_xs, 1)), float(np.percentile(wb_xs, 99))
                hy0 = max(0, int(round(lower_top_y + 0.05 * torso_h)))
                hy1 = min(h, int(round(lower_top_y + 0.22 * torso_h)))
                h_xs = np.where(lower_m[hy0:hy1, :])[1]
                if len(h_xs) >= 15:
                    hip_lx, hip_rx = float(np.percentile(h_xs, 1)), float(np.percentile(h_xs, 99))

            # Left & right sneaker anchors
            shoes_m = np.isin(seg, [9, 10])
            if shoes_m.sum() > 40:
                all_sx = np.where(shoes_m)[1]
                mid_foot_x = int(round(0.5 * float(np.percentile(all_sx, 10) + np.percentile(all_sx, 90))))
                l_sy, l_sx = np.where(shoes_m[:, :mid_foot_x])
                r_sy, r_sx = np.where(shoes_m[:, mid_foot_x:])
                r_sx = r_sx + mid_foot_x
                if len(l_sy) > 15:
                    shoe_l_top_y = float(np.percentile(l_sy, 4))
                    top_l_mask = l_sy <= shoe_l_top_y + 18.0
                    shoe_l_cx = float(np.median(l_sx[top_l_mask]))
                    shoe_l_w = max(20.0, float(np.percentile(l_sx, 96) - np.percentile(l_sx, 4)))
                if len(r_sy) > 15:
                    shoe_r_top_y = float(np.percentile(r_sy, 4))
                    top_r_mask = r_sy <= shoe_r_top_y + 18.0
                    shoe_r_cx = float(np.median(r_sx[top_r_mask]))
                    shoe_r_w = max(20.0, float(np.percentile(r_sx, 96) - np.percentile(r_sx, 4)))

        bust_y = sh_y + 0.28 * torso_h
        waist_y = sh_y + 0.66 * torso_h
        bust_lx = max(sh_seam_l[0] + 0.03 * sh_span, waist_lx - 0.03 * sh_span)
        bust_rx = min(sh_seam_r[0] - 0.03 * sh_span, waist_rx + 0.03 * sh_span)
        ankle_y = 0.5 * (shoe_l_top_y + shoe_r_top_y)

        return {
            "h": h, "w": w,
            "sh_span": sh_span, "sh_cx": sh_cx, "sh_y": sh_y,
            "hip_y": hip_y, "torso_h": torso_h, "lower_top_y": lower_top_y, "ankle_y": ankle_y,
            "neck_lx": neck_lx, "neck_rx": neck_rx, "neck_cx": 0.5 * (neck_lx + neck_rx), "neck_y": neck_y,
            "sh_l": sh_seam_l, "sh_r": sh_seam_r, "p_sh_w": p_sh_w,
            "bust_lx": bust_lx, "bust_rx": bust_rx, "bust_y": bust_y,
            "waist_lx": waist_lx, "waist_rx": waist_rx, "waist_y": waist_y,
            "wb_lx": wb_lx, "wb_rx": wb_rx,
            "hip_lx": hip_lx, "hip_rx": hip_rx,
            "el_l": el_l, "el_r": el_r,
            "wr_l": wr_l, "wr_r": wr_r, "wrist_w": wrist_w,
            "kn_l": kn_l, "kn_r": kn_r,
            "shoe_l_cx": shoe_l_cx, "shoe_r_cx": shoe_r_cx,
            "shoe_l_top_y": shoe_l_top_y, "shoe_r_top_y": shoe_r_top_y,
            "shoe_l_w": shoe_l_w, "shoe_r_w": shoe_r_w,
            "person_gray": person_gray,
        }

    @staticmethod
    def _warp_garment_anatomical_tps(
        g_rgba: np.ndarray,
        anat: dict[str, Any],
        slot: str,
    ) -> tuple[np.ndarray, str]:
        """Fit torso cross-sections monotonically; articulate sleeves/lower pieces separately."""
        h, w = anat["h"], anat["w"]
        gh, gw = g_rgba.shape[:2]
        ga = g_rgba[:, :, 3]
        mask = ga > 80

        if int(mask.sum()) < 40:
            return np.zeros((h, w, 4), dtype=np.uint8), "sleeveless"

        if slot == "lower":
            # Measure garment waistband, hip, and leg/hem geometry
            wb_band = mask[max(0, int(0.02 * gh)):max(4, int(0.09 * gh)), :]
            wb_xs = np.where(wb_band)[1]
            g_wb_l = float(np.percentile(wb_xs, 1)) if len(wb_xs) > 10 else 0.20 * gw
            g_wb_r = float(np.percentile(wb_xs, 99)) if len(wb_xs) > 10 else 0.80 * gw
            g_wb_y = 0.035 * gh
            g_wb_w = max(24.0, g_wb_r - g_wb_l)

            hip_band = mask[int(0.18 * gh):max(int(0.18 * gh) + 4, int(0.28 * gh)), :]
            hip_xs = np.where(hip_band)[1]
            g_hip_l = float(np.percentile(hip_xs, 1)) if len(hip_xs) > 10 else 0.14 * gw
            g_hip_r = float(np.percentile(hip_xs, 99)) if len(hip_xs) > 10 else 0.86 * gw
            g_hip_y = 0.22 * gh

            bot_band = mask[int(0.84 * gh):max(int(0.84 * gh) + 4, int(0.98 * gh)), :]
            bot_xs = np.where(bot_band)[1]
            g_bot_l = float(np.percentile(bot_xs, 1)) if len(bot_xs) > 10 else 0.05 * gw
            g_bot_r = float(np.percentile(bot_xs, 99)) if len(bot_xs) > 10 else 0.95 * gw
            g_bot_y = float(np.percentile(np.where(mask)[0], 98.5))
            g_bot_w = max(32.0, g_bot_r - g_bot_l)

            # Detect trousers (central leg split gap in bottom 20%) vs skirt
            crotch_zone = mask[int(0.80 * gh):int(0.97 * gh), int(0.40 * gw):int(0.60 * gw)]
            col_fill = crotch_zone.mean(axis=0) if crotch_zone.size > 0 else np.ones(1)
            is_trousers = bool(col_fill.min() < 0.22)

            p_wb_l = anat["wb_lx"] - 3.0
            p_wb_r = anat["wb_rx"] + 3.0
            p_wb_w = max(40.0, p_wb_r - p_wb_l)
            p_wb_y = anat["lower_top_y"] - 0.018 * anat["torso_h"]

            p_hip_l = anat["hip_lx"] - 4.0
            p_hip_r = anat["hip_rx"] + 4.0
            p_hip_w = max(44.0, p_hip_r - p_hip_l)
            p_hip_y = max(p_wb_y + 28.0, anat["hip_y"] + 0.04 * anat["torso_h"])

            flare_ratio = g_bot_w / g_wb_w
            aspect_wb = float(gh) / g_wb_w
            ankle_y = anat["ankle_y"]

            if is_trousers:
                if flare_ratio >= 1.48 and aspect_wb < 3.35:
                    # Wide cropped culottes (e.g. Piano trousers)
                    tgt_hem_y = ankle_y - 0.18 * anat["torso_h"]
                else:
                    tgt_hem_y = ankle_y + 0.01 * anat["torso_h"]

                mid_split_x = int(0.40 * gw + int(np.argmin(col_fill)))
                l_leg_xs = np.where(bot_band[:, :mid_split_x])[1]
                r_leg_xs = np.where(bot_band[:, mid_split_x:])[1] + mid_split_x
                g_l_leg_cx = float(np.median(l_leg_xs)) if len(l_leg_xs) > 8 else 0.26 * gw
                g_r_leg_cx = float(np.median(r_leg_xs)) if len(r_leg_xs) > 8 else 0.74 * gw
                g_leg_w = float(np.percentile(l_leg_xs, 96) - np.percentile(l_leg_xs, 4)) if len(l_leg_xs) > 8 else 0.36 * gw

                leg_scale = p_wb_w / g_wb_w
                tgt_leg_hw = 0.5 * np.clip(g_leg_w * leg_scale * 0.92, 0.24 * p_hip_w, 0.58 * p_hip_w)
                kn_y = 0.52 * (p_hip_y + tgt_hem_y)

                p_l_hem_cx = 0.35 * anat["kn_l"][0] + 0.65 * anat["shoe_l_cx"]
                p_r_hem_cx = 0.35 * anat["kn_r"][0] + 0.65 * anat["shoe_r_cx"]
                # Prevent wide trouser legs from colliding wildly or sticking out ridiculously
                if p_l_hem_cx + tgt_leg_hw > p_r_hem_cx - tgt_leg_hw + 14.0:
                    p_l_hem_cx -= 5.0
                    p_r_hem_cx += 5.0

                g_mid_y = 0.58 * gh
                mid_band_l = np.where(mask[int(g_mid_y), :mid_split_x])[0]
                mid_band_r = np.where(mask[int(g_mid_y), mid_split_x:])[0] + mid_split_x
                g_kl_l = float(mid_band_l.min()) if len(mid_band_l) > 4 else 0.08 * gw
                g_kl_r = float(mid_band_r.max()) if len(mid_band_r) > 4 else 0.92 * gw
                p_kn_hw = 0.5 * (0.5 * p_hip_w + 2.0 * tgt_leg_hw) * 0.52

                src_pts = np.array([
                    [g_wb_l, g_wb_y], [0.5 * (g_wb_l + g_wb_r), g_wb_y], [g_wb_r, g_wb_y],
                    [g_hip_l, g_hip_y], [0.5 * (g_hip_l + g_hip_r), g_hip_y], [g_hip_r, g_hip_y],
                    [g_kl_l, g_mid_y], [0.5 * (g_kl_l + g_kl_r), g_mid_y], [g_kl_r, g_mid_y],
                    [g_l_leg_cx - 0.48 * g_leg_w, g_bot_y], [g_l_leg_cx, g_bot_y], [g_l_leg_cx + 0.45 * g_leg_w, g_bot_y],
                    [g_r_leg_cx - 0.45 * g_leg_w, g_bot_y], [g_r_leg_cx, g_bot_y], [g_r_leg_cx + 0.48 * g_leg_w, g_bot_y],
                ], dtype=np.float64)
                dst_pts = np.array([
                    [p_wb_l, p_wb_y], [0.5 * (p_wb_l + p_wb_r), p_wb_y], [p_wb_r, p_wb_y],
                    [p_hip_l, p_hip_y], [0.5 * (p_hip_l + p_hip_r), p_hip_y], [p_hip_r, p_hip_y],
                    [anat["kn_l"][0] - p_kn_hw, kn_y], [0.5 * (anat["kn_l"][0] + anat["kn_r"][0]), kn_y], [anat["kn_r"][0] + p_kn_hw, kn_y],
                    [p_l_hem_cx - tgt_leg_hw, tgt_hem_y], [p_l_hem_cx, tgt_hem_y], [p_l_hem_cx + tgt_leg_hw, tgt_hem_y],
                    [p_r_hem_cx - tgt_leg_hw, tgt_hem_y], [p_r_hem_cx, tgt_hem_y], [p_r_hem_cx + tgt_leg_hw, tgt_hem_y],
                ], dtype=np.float64)
            else:
                # Skirt (mini / midi / maxi)
                tgt_skirt_h = np.clip(aspect_wb * p_wb_w * 0.92, 0.85 * anat["torso_h"], (ankle_y - 0.10 * anat["torso_h"]) - p_wb_y)
                tgt_hem_y = p_wb_y + tgt_skirt_h
                tgt_hem_w = np.clip(flare_ratio * p_wb_w * 0.92, p_hip_w * 1.02, p_hip_w * 1.36)
                leg_cx = 0.5 * (anat["shoe_l_cx"] + anat["shoe_r_cx"])
                mid_cx = 0.5 * (0.5 * (p_hip_l + p_hip_r) + leg_cx)
                mid_y = 0.55 * (p_hip_y + tgt_hem_y)
                mid_w = 0.5 * (p_hip_w + tgt_hem_w)
                g_mid_y = 0.58 * gh
                mid_xs = np.where(mask[int(g_mid_y), :])[0]
                gm_l = float(mid_xs.min()) if len(mid_xs) > 6 else 0.5 * (g_hip_l + g_bot_l)
                gm_r = float(mid_xs.max()) if len(mid_xs) > 6 else 0.5 * (g_hip_r + g_bot_r)

                src_pts = np.array([
                    [g_wb_l, g_wb_y], [0.5 * (g_wb_l + g_wb_r), g_wb_y], [g_wb_r, g_wb_y],
                    [g_hip_l, g_hip_y], [0.5 * (g_hip_l + g_hip_r), g_hip_y], [g_hip_r, g_hip_y],
                    [gm_l, g_mid_y], [0.5 * (gm_l + gm_r), g_mid_y], [gm_r, g_mid_y],
                    [g_bot_l, g_bot_y], [0.5 * (g_bot_l + g_bot_r), g_bot_y], [g_bot_r, g_bot_y],
                ], dtype=np.float64)
                dst_pts = np.array([
                    [p_wb_l, p_wb_y], [0.5 * (p_wb_l + p_wb_r), p_wb_y], [p_wb_r, p_wb_y],
                    [p_hip_l, p_hip_y], [0.5 * (p_hip_l + p_hip_r), p_hip_y], [p_hip_r, p_hip_y],
                    [mid_cx - 0.5 * mid_w, mid_y], [mid_cx, mid_y], [mid_cx + 0.5 * mid_w, mid_y],
                    [leg_cx - 0.5 * tgt_hem_w, tgt_hem_y], [leg_cx, tgt_hem_y], [leg_cx + 0.5 * tgt_hem_w, tgt_hem_y],
                ], dtype=np.float64)

            warped_lower = _solve_tps_remap(g_rgba, src_pts, dst_pts, (h, w), reg=1.5e-3)
            return warped_lower, "sleeveless"

        # === UPPER & DRESS ANATOMICAL LANDMARK EXTRACTION + 3-PART ARTICULATED TPS ===
        col = _detect_collar_and_shoulders(ga)
        gn_lx, gn_ly = col["neck_lx"], col["neck_ly"]
        gn_rx, gn_ry = col["neck_rx"], col["neck_ry"]
        gsh_lx, gsh_ly = col["sh_lx"], col["sh_ly"]
        gsh_rx, gsh_ry = col["sh_rx"], col["sh_ry"]
        if slot == "upper":
            # Tee shoulders often join sleeves without a steep silhouette kink.
            # In that case the top-outline detector reaches the sleeve tips.
            # The sustained lower torso sides identify the actual armhole seam.
            lower_band = mask[int(0.60 * gh):int(0.80 * gh)]
            spans = [(float(xs[0]), float(xs[-1])) for row in lower_band
                     if len(xs := np.flatnonzero(row)) >= 12]
            if spans:
                body_left, body_right = np.median(np.asarray(spans), axis=0)
                body_width = body_right - body_left
                upper_widths = np.asarray([np.ptp(xs) if len(xs := np.flatnonzero(row)) > 1 else 0
                                           for row in mask[:max(1, int(0.45 * gh))]])
                if (body_width > 0.35 * gw and upper_widths.max() > 1.28 * body_width
                        and gsh_lx < body_left - 0.04 * gw and gsh_rx > body_right + 0.04 * gw):
                    gsh_lx, gsh_rx = float(body_left), float(body_right)
                    top_l = np.flatnonzero(mask[:, int(round(gsh_lx))])
                    top_r = np.flatnonzero(mask[:, int(round(gsh_rx))])
                    gsh_ly, gsh_ry = float(top_l[0]), float(top_r[0])
        g_sh_w = max(36.0, gsh_rx - gsh_lx)
        g_sh_y = 0.5 * (gsh_ly + gsh_ry)
        g_neck_w = max(18.0, gn_rx - gn_lx)
        g_neck_y = 0.5 * (gn_ly + gn_ry)

        # Center bodice/skirt hem
        c_strip = mask[:, max(0, int(gn_lx)):min(gw, int(gn_rx) + 1)]
        c_ys = np.where(c_strip)[0]
        g_center_hem_y = float(np.percentile(c_ys, 99)) if len(c_ys) > 10 else float(gh - 1)

        # Row-by-row outer left/right span to detect sleeve cuffs & torso core boundary
        x_left = np.full(gh, float(gw // 2), dtype=np.float32)
        x_right = np.full(gh, float(gw // 2), dtype=np.float32)
        has_row = np.zeros(gh, dtype=bool)
        for ry in range(gh):
            rxs = np.where(mask[ry])[0]
            if len(rxs) >= 4:
                x_left[ry] = float(rxs[0])
                x_right[ry] = float(rxs[-1])
                has_row[ry] = True

        search_y0 = min(gh - 2, max(int(round(g_sh_y + 0.18 * g_sh_w)), 4))
        search_y1 = min(gh - 1, int(round(g_sh_y + 2.25 * g_sh_w)))

        outer_l_area = mask[search_y0:search_y1, :max(1, int(round(gsh_lx - 0.015 * gw)))].sum()
        outer_r_area = mask[search_y0:search_y1, min(gw - 1, int(round(gsh_rx + 0.015 * gw))):].sum()
        has_wings = (outer_l_area > 0.008 * gh * gw) and (outer_r_area > 0.008 * gh * gw)

        sleeve_type = "sleeveless"
        g_cuff_ly = g_sh_y
        g_cuff_ry = g_sh_y
        g_body_lx_at_cuff = gsh_lx + 0.05 * g_sh_w
        g_body_rx_at_cuff = gsh_rx - 0.05 * g_sh_w
        cuff_step_found = False

        if has_wings:
            # Case A: Sleeves extend below center bodice hem (e.g. Kiara top)
            l_wing_ys = np.where(mask[:, :max(2, int(round(gsh_lx + 0.04 * g_sh_w)))])[0]
            r_wing_ys = np.where(mask[:, min(gw - 2, int(round(gsh_rx - 0.04 * g_sh_w))):])[0]
            l_max_y = float(np.percentile(l_wing_ys, 98.5)) if len(l_wing_ys) > 20 else g_sh_y
            r_max_y = float(np.percentile(r_wing_ys, 98.5)) if len(r_wing_ys) > 20 else g_sh_y

            if l_max_y > g_center_hem_y + 0.06 * g_sh_w and r_max_y > g_center_hem_y + 0.06 * g_sh_w:
                g_cuff_ly, g_cuff_ry = l_max_y, r_max_y
                # Measure inner sleeve edge below g_center_hem_y (exact side seam!)
                sub_y0 = min(gh - 2, int(round(g_center_hem_y + 8)))
                sub_y1 = min(gh, int(round(min(l_max_y, r_max_y) - 6)))
                if sub_y1 > sub_y0 + 4:
                    l_sub = np.where(mask[sub_y0:sub_y1, :gw // 2])[1]
                    r_sub = np.where(mask[sub_y0:sub_y1, gw // 2:])[1] + (gw // 2)
                    if len(l_sub) > 10 and len(r_sub) > 10:
                        g_body_lx_at_cuff = float(np.percentile(l_sub, 98))
                        g_body_rx_at_cuff = float(np.percentile(r_sub, 2))
                        cuff_step_found = True
            else:
                # Case B: Torso/skirt continues below sleeve cuffs (e.g. Teis dress, Daniela) -> multi-scale inward jump!
                # Guard: post-jump row must still be well above g_center_hem_y AND have valid torso width (>= 0.52 * g_sh_w)
                # so a rounded bottom tunic/skirt hem never masquerades as a sleeve cuff!
                xl_sm = _smooth_1d(x_left, 9)
                xr_sm = _smooth_1d(x_right, 9)
                best_jump = 0.0
                best_y = int(round(min(l_max_y, r_max_y)))
                best_post_y = best_y
                max_post_y = min(gh - 6, int(round(g_center_hem_y - max(18.0, 0.032 * gh))), search_y1)
                for jump_frac in (0.07, 0.13, 0.19):
                    jump_dy = max(14, int(round(jump_frac * g_sh_w)))
                    for ry in range(search_y0, max(search_y0 + 1, max_post_y - jump_dy)):
                        post_ry = ry + jump_dy
                        post_span = float(xr_sm[post_ry] - xl_sm[post_ry])
                        if post_span < 0.52 * g_sh_w:
                            continue
                        jl = float(xl_sm[post_ry] - xl_sm[ry])
                        jr = float(xr_sm[ry] - xr_sm[post_ry])
                        if jl > 0.045 * gw and jr > 0.045 * gw and (jl + jr) > best_jump:
                            best_jump = jl + jr
                            best_y = ry + int(round(0.68 * jump_dy))
                            best_post_y = post_ry
                if best_jump > 0.10 * gw:
                    g_cuff_ly = float(best_y)
                    g_cuff_ry = float(best_y)
                    post_y0 = min(gh - 4, best_post_y)
                    post_y1 = min(int(round(g_center_hem_y - 12)), post_y0 + max(10, int(round(0.05 * g_sh_w))))
                    if post_y1 <= post_y0:
                        post_y1 = min(gh, post_y0 + 6)
                    g_body_lx_at_cuff = float(np.median(xl_sm[post_y0:post_y1]))
                    g_body_rx_at_cuff = float(np.median(xr_sm[post_y0:post_y1]))
                    cuff_step_found = True
                else:
                    g_cuff_ly, g_cuff_ry = l_max_y, r_max_y

            slv_drop = 0.5 * (g_cuff_ly + g_cuff_ry) - g_sh_y
            if slv_drop >= 1.12 * g_sh_w:
                sleeve_type = "long"
            elif slv_drop >= 0.72 * g_sh_w:
                sleeve_type = "three_quarter"
            elif slv_drop >= 0.22 * g_sh_w:
                sleeve_type = "short"

        # Clamp torso side-seam estimates to realistic garment proportions
        g_armpit_y = g_sh_y + 0.30 * g_sh_w
        g_armpit_lx = float(np.clip(
            g_body_lx_at_cuff if (cuff_step_found and slot == "upper") else (gsh_lx + 0.055 * g_sh_w),
            gsh_lx - 0.02 * g_sh_w,
            gn_lx - 0.08 * g_sh_w,
        ))
        g_armpit_rx = float(np.clip(
            g_body_rx_at_cuff if (cuff_step_found and slot == "upper") else (gsh_rx - 0.055 * g_sh_w),
            gn_rx + 0.08 * g_sh_w,
            gsh_rx + 0.02 * g_sh_w,
        ))
        if not cuff_step_found:
            g_body_lx_at_cuff = g_armpit_lx - 0.03 * g_sh_w
            g_body_rx_at_cuff = g_armpit_rx + 0.03 * g_sh_w

        # Person target coordinates for Torso/Skirt Core
        p_neck_w = max(30.0, anat["neck_rx"] - anat["neck_lx"])
        p_sh_w = anat["p_sh_w"]
        tgt_neck_hw = 0.5 * float(np.clip((g_neck_w / g_sh_w) * p_sh_w, p_neck_w * 1.08, p_sh_w * 0.68))
        tgt_neck_lx = anat["neck_cx"] - tgt_neck_hw
        tgt_neck_rx = anat["neck_cx"] + tgt_neck_hw
        tgt_neck_y = anat["neck_y"] - 0.022 * anat["torso_h"]

        # Slight allowance for structured shoulder ruffles if shoulder corner sits horizontally flat
        sh_extra = 0.025 * p_sh_w
        tgt_sh_l = np.array([anat["sh_l"][0] - sh_extra, anat["sh_l"][1] - 2.0], dtype=np.float64)
        tgt_sh_r = np.array([anat["sh_r"][0] + sh_extra, anat["sh_r"][1] - 2.0], dtype=np.float64)

        p_bust_w = max(44.0, anat["bust_rx"] - anat["bust_lx"])
        p_waist_w = max(42.0, anat["waist_rx"] - anat["waist_lx"])
        p_hip_w = max(48.0, anat["hip_rx"] - anat["hip_lx"])

        tgt_bust_hw = 0.5 * (p_bust_w * 1.06)
        tgt_bust_cx = 0.5 * (anat["bust_lx"] + anat["bust_rx"])
        tgt_bust_y = anat["bust_y"]

        g_waist_y = g_sh_y + 0.62 * g_sh_w
        g_waist_lx = 0.5 * (g_armpit_lx + g_body_lx_at_cuff)
        g_waist_rx = 0.5 * (g_armpit_rx + g_body_rx_at_cuff)
        g_waist_ratio = (g_waist_rx - g_waist_lx) / g_sh_w
        tgt_waist_hw = 0.5 * float(np.clip(g_waist_ratio * p_sh_w, p_waist_w * 1.07, p_waist_w * 1.19))
        tgt_waist_cx = 0.5 * (anat["waist_lx"] + anat["waist_rx"])
        tgt_waist_y = anat["waist_y"]

        bodice_aspect = (g_center_hem_y - g_neck_y) / g_sh_w
        hip_cx = 0.5 * (anat["hip_lx"] + anat["hip_rx"])

        if slot == "upper":
            if bodice_aspect <= 1.45:
                # Waist / upper-hip blouse (e.g. Kiara top)
                tgt_hem_y = anat["lower_top_y"] + 0.075 * anat["torso_h"]
                tgt_hem_hw = 0.5 * (p_hip_w * 1.03)
            else:
                # Longer tunic / peplum blouse (e.g. Daniela)
                extra_len = np.clip((bodice_aspect - 1.45) * 0.28, 0.04, 0.26) * anat["torso_h"]
                tgt_hem_y = anat["hip_y"] + extra_len
                tgt_hem_hw = 0.5 * float(np.clip((g_body_rx_at_cuff - g_body_lx_at_cuff) / g_sh_w * p_sh_w, p_hip_w * 1.06, p_hip_w * 1.15))

            g_hem_lx = g_body_lx_at_cuff
            g_hem_rx = g_body_rx_at_cuff
            torso_src = np.array([
                [gn_lx, g_neck_y], [0.5 * (gn_lx + gn_rx), g_neck_y], [gn_rx, g_neck_y],
                [gsh_lx, gsh_ly], [gsh_rx, gsh_ry],
                [g_armpit_lx, g_armpit_y], [0.5 * (g_armpit_lx + g_armpit_rx), g_armpit_y], [g_armpit_rx, g_armpit_y],
                [g_waist_lx, min(g_center_hem_y - 12.0, g_waist_y)],
                [0.5 * (g_waist_lx + g_waist_rx), min(g_center_hem_y - 12.0, g_waist_y)],
                [g_waist_rx, min(g_center_hem_y - 12.0, g_waist_y)],
                [g_hem_lx, g_center_hem_y], [0.5 * (g_hem_lx + g_hem_rx), g_center_hem_y], [g_hem_rx, g_center_hem_y],
            ], dtype=np.float64)
            torso_dst = np.array([
                [tgt_neck_lx, tgt_neck_y], [anat["neck_cx"], tgt_neck_y], [tgt_neck_rx, tgt_neck_y],
                tgt_sh_l, tgt_sh_r,
                [tgt_bust_cx - tgt_bust_hw, tgt_bust_y], [tgt_bust_cx, tgt_bust_y], [tgt_bust_cx + tgt_bust_hw, tgt_bust_y],
                [tgt_waist_cx - tgt_waist_hw, tgt_waist_y], [tgt_waist_cx, tgt_waist_y], [tgt_waist_cx + tgt_waist_hw, tgt_waist_y],
                [hip_cx - tgt_hem_hw, tgt_hem_y], [hip_cx, tgt_hem_y], [hip_cx + tgt_hem_hw, tgt_hem_y],
            ], dtype=np.float64)
        else:
            # Dress: collar -> shoulders -> bust -> waist -> hips -> mid-skirt -> midi/maxi hem
            g_hip_y = g_sh_y + 1.35 * g_sh_w
            g_mid_sk_y = 0.55 * (min(g_hip_y, 0.65 * g_center_hem_y) + g_center_hem_y)
            bot_xs = np.where(mask[max(0, int(0.92 * g_center_hem_y)):int(g_center_hem_y) + 1, :])[1]
            g_hem_lx = float(np.percentile(bot_xs, 1)) if len(bot_xs) > 10 else 0.08 * gw
            g_hem_rx = float(np.percentile(bot_xs, 99)) if len(bot_xs) > 10 else 0.92 * gw
            mid_xs = np.where(mask[int(g_mid_sk_y), :])[0]
            gm_lx = float(mid_xs.min()) if len(mid_xs) > 6 else 0.5 * (g_body_lx_at_cuff + g_hem_lx)
            gm_rx = float(mid_xs.max()) if len(mid_xs) > 6 else 0.5 * (g_body_rx_at_cuff + g_hem_rx)

            # Natural midi / maxi length from bodice_aspect
            tgt_hem_y = float(np.clip(
                anat["sh_y"] + bodice_aspect * 0.59 * p_sh_w,
                anat["ankle_y"] - 0.42 * anat["torso_h"],
                anat["ankle_y"] - 0.14 * anat["torso_h"],
            ))
            tgt_hip_hw = 0.5 * (p_hip_w * 1.09)
            hem_flare = (g_hem_rx - g_hem_lx) / g_sh_w
            tgt_hem_hw = 0.5 * float(np.clip(hem_flare * p_sh_w * 0.95, p_hip_w * 1.12, p_hip_w * 1.30))
            tgt_mid_hw = 0.5 * (tgt_hip_hw + tgt_hem_hw) * 1.01
            leg_cx = 0.5 * (anat["shoe_l_cx"] + anat["shoe_r_cx"])
            mid_cx = 0.5 * (hip_cx + leg_cx)
            tgt_mid_y = 0.55 * (anat["hip_y"] + tgt_hem_y)

            torso_src = np.array([
                [gn_lx, g_neck_y], [0.5 * (gn_lx + gn_rx), g_neck_y], [gn_rx, g_neck_y],
                [gsh_lx, gsh_ly], [gsh_rx, gsh_ry],
                [g_armpit_lx, g_armpit_y], [0.5 * (g_armpit_lx + g_armpit_rx), g_armpit_y], [g_armpit_rx, g_armpit_y],
                [g_waist_lx, g_waist_y], [0.5 * (g_waist_lx + g_waist_rx), g_waist_y], [g_waist_rx, g_waist_y],
                [g_body_lx_at_cuff, min(g_center_hem_y - 40.0, g_hip_y)],
                [0.5 * (g_body_lx_at_cuff + g_body_rx_at_cuff), min(g_center_hem_y - 40.0, g_hip_y)],
                [g_body_rx_at_cuff, min(g_center_hem_y - 40.0, g_hip_y)],
                [gm_lx, g_mid_sk_y], [0.5 * (gm_lx + gm_rx), g_mid_sk_y], [gm_rx, g_mid_sk_y],
                [g_hem_lx, g_center_hem_y], [0.5 * (g_hem_lx + g_hem_rx), g_center_hem_y], [g_hem_rx, g_center_hem_y],
            ], dtype=np.float64)
            torso_dst = np.array([
                [tgt_neck_lx, tgt_neck_y], [anat["neck_cx"], tgt_neck_y], [tgt_neck_rx, tgt_neck_y],
                tgt_sh_l, tgt_sh_r,
                [tgt_bust_cx - tgt_bust_hw, tgt_bust_y], [tgt_bust_cx, tgt_bust_y], [tgt_bust_cx + tgt_bust_hw, tgt_bust_y],
                [tgt_waist_cx - tgt_waist_hw, tgt_waist_y], [tgt_waist_cx, tgt_waist_y], [tgt_waist_cx + tgt_waist_hw, tgt_waist_y],
                [hip_cx - tgt_hip_hw, anat["hip_y"]], [hip_cx, anat["hip_y"]], [hip_cx + tgt_hip_hw, anat["hip_y"]],
                [mid_cx - tgt_mid_hw, tgt_mid_y], [mid_cx, tgt_mid_y], [mid_cx + tgt_mid_hw, tgt_mid_y],
                [leg_cx - tgt_hem_hw, tgt_hem_y], [leg_cx, tgt_hem_y], [leg_cx + tgt_hem_hw, tgt_hem_y],
            ], dtype=np.float64)

        # Dress torso uses ordered cross-sections, not a globally deformable TPS.
        # A physical belt/seam and the source silhouette determine the waist;
        # shoulder-width guesses otherwise drag the belt below the user's waist.
        row_src = row_dst = None
        if slot == "dress":
            source_waist_y = _detect_garment_waist_row(g_rgba, g_sh_y, g_sh_w, g_center_hem_y)
            source_waist_y = float(np.clip(source_waist_y, g_armpit_y + 8.0, g_center_hem_y - 32.0))
            # Use the actual shoulder-to-waist bodice length for the bust,
            # including loose and dropped-shoulder dresses.
            g_armpit_y = max(g_armpit_y, g_sh_y + 0.50 * (source_waist_y - g_sh_y))
            source_hip_y = source_waist_y + 0.22 * (g_center_hem_y - source_waist_y)
            source_mid_y = source_hip_y + 0.55 * (g_center_hem_y - source_hip_y)

            def _body_span(y: float, fallback_l: float, fallback_r: float) -> tuple[float, float]:
                iy = int(np.clip(round(y), 0, gh - 1))
                band = mask[max(0, iy - 3):min(gh, iy + 4)]
                # Select the foreground run that crosses the bodice center.
                # Hanging sleeve pieces must not count as torso width.
                cx = int(round(0.5 * (gn_lx + gn_rx)))
                spans = []
                for rr in band:
                    # A slit can separate wrap-skirt panels. Both sides belong
                    # to the skirt silhouette once we are below the sleeves.
                    xs = np.flatnonzero(rr)
                    if y > max(g_cuff_ly, g_cuff_ry) + 8.0 and len(xs) >= 16:
                        spans.append((float(xs[0]), float(xs[-1])))
                        continue
                    edges = np.diff(np.pad(rr.astype(np.int8), (1, 1)))
                    starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1) - 1
                    for left, right in zip(starts, ends):
                        if left <= cx <= right and right - left >= 16:
                            spans.append((float(left), float(right)))
                            break
                return (tuple(np.median(np.asarray(spans), axis=0)) if spans
                        else (float(fallback_l), float(fallback_r)))

            waist_l, waist_r = _body_span(source_waist_y, g_waist_lx, g_waist_rx)
            hip_l, hip_r = _body_span(source_hip_y, g_body_lx_at_cuff, g_body_rx_at_cuff)
            mid_l, mid_r = _body_span(source_mid_y, gm_lx, gm_rx)
            hem_l, hem_r = _body_span(g_center_hem_y - 3.0, g_hem_lx, g_hem_rx)
            # Preserve the garment's flare relative to its real waist, while
            # retaining sufficient hip ease. Do not force every dress to maxi.
            source_waist_width = max(24.0, waist_r - waist_l)
            dst_waist_width = 2.0 * tgt_waist_hw
            dst_hip_width = max(p_hip_w * 1.06,
                                min((hip_r - hip_l) / source_waist_width * dst_waist_width,
                                    p_hip_w * 1.24))
            dst_hem_width = float(np.clip(
                (hem_r - hem_l) / source_waist_width * dst_waist_width,
                dst_hip_width * 0.92, p_hip_w * 1.60))
            dst_mid_width = float(np.clip(
                (mid_r - mid_l) / source_waist_width * dst_waist_width,
                min(dst_hip_width, dst_hem_width), max(dst_hip_width, dst_hem_width)))
            source_hip_y = max(source_waist_y + 8.0, source_hip_y)
            target_mid_y = anat["hip_y"] + 0.55 * (tgt_hem_y - anat["hip_y"])
            source_top_y = float(np.where(mask)[0].min())
            target_sh_y = 0.5 * (tgt_sh_l[1] + tgt_sh_r[1])
            # The high back collar belongs just above shoulder level, not up on
            # the user's neck. Preserve its own depth at the shoulder scale.
            collar_scale = p_sh_w / max(g_sh_w, 1.0)
            target_top_y = target_sh_y - max(3.0, min(0.13 * anat["torso_h"],
                                                    (g_sh_y - source_top_y) * collar_scale))
            source_top_y = min(source_top_y, g_sh_y - 1.0)
            row_src = [
                (source_top_y, gsh_lx, gsh_rx),
                (g_sh_y, gsh_lx, gsh_rx),
                (g_armpit_y, g_armpit_lx, g_armpit_rx),
                (source_waist_y, waist_l, waist_r),
                (source_hip_y, hip_l, hip_r),
                (source_mid_y, mid_l, mid_r),
                (g_center_hem_y, hem_l, hem_r),
            ]
            row_dst = [
                (target_top_y, tgt_sh_l[0], tgt_sh_r[0]),
                (target_sh_y, tgt_sh_l[0], tgt_sh_r[0]),
                (tgt_bust_y, tgt_bust_cx - tgt_bust_hw, tgt_bust_cx + tgt_bust_hw),
                (tgt_waist_y, tgt_waist_cx - tgt_waist_hw, tgt_waist_cx + tgt_waist_hw),
                (anat["hip_y"], hip_cx - 0.5 * dst_hip_width, hip_cx + 0.5 * dst_hip_width),
                (target_mid_y, mid_cx - 0.5 * dst_mid_width, mid_cx + 0.5 * dst_mid_width),
                (tgt_hem_y, leg_cx - 0.5 * dst_hem_width, leg_cx + 0.5 * dst_hem_width),
            ]

        if slot == "upper" and sleeve_type == "short":
            source_waist_y = max(g_armpit_y + 16.0, g_sh_y + 0.68 * (g_center_hem_y - g_sh_y))
            waist_l, waist_r = g_body_lx_at_cuff, g_body_rx_at_cuff
            source_underarm_y = min(source_waist_y - 12.0, max(g_armpit_y, g_cuff_ly, g_cuff_ry))
            source_top_y = min(float(np.where(mask)[0].min()), g_sh_y - 1.0)
            target_sh_y = float(0.5 * (tgt_sh_l[1] + tgt_sh_r[1]))
            target_top_y = target_sh_y - max(3.0, min(0.13 * anat["torso_h"],
                                                     (g_sh_y - source_top_y) * p_sh_w / g_sh_w))
            row_src = [(source_top_y, gsh_lx, gsh_rx), (g_sh_y, gsh_lx, gsh_rx),
                       (source_underarm_y, waist_l, waist_r),
                       (source_waist_y, waist_l, waist_r),
                       (g_center_hem_y, waist_l, waist_r)]
            row_dst = [(target_top_y, tgt_sh_l[0], tgt_sh_r[0]),
                       (target_sh_y, tgt_sh_l[0], tgt_sh_r[0]),
                       (tgt_bust_y, tgt_bust_cx - tgt_bust_hw, tgt_bust_cx + tgt_bust_hw),
                       (tgt_waist_y, tgt_waist_cx - tgt_waist_hw, tgt_waist_cx + tgt_waist_hw),
                       (tgt_hem_y, hip_cx - tgt_hem_hw, hip_cx + tgt_hem_hw)]

        if row_src is not None:
            source_sections = np.asarray(row_src, dtype=np.float64)
            target_sections = np.asarray(row_dst, dtype=np.float64)
            # A cropped or mislabeled garment may not have enough vertical
            # extent for every torso landmark. Preserve the existing TPS
            # fallback rather than passing contradictory rows to the mapper.
            if (np.any(np.diff(source_sections[:, 0]) <= 0)
                    or np.any(np.diff(target_sections[:, 0]) <= 0)
                    or np.any(source_sections[:, 2] <= source_sections[:, 1])
                    or np.any(target_sections[:, 2] <= target_sections[:, 1])):
                row_src = row_dst = None

        articulate_short = row_src is not None and sleeve_type == "short"
        if sleeve_type not in ("long", "three_quarter") and not articulate_short:
            if row_src is not None:
                return _warp_garment_monotonic_rows(g_rgba, row_src, row_dst, (h, w)), sleeve_type
            # Short-sleeve or sleeveless: single smooth TPS sheet (plus gentle upper-arm cap anchor if short-sleeve)
            if sleeve_type == "short":
                slv_y = 0.5 * (g_cuff_ly + g_cuff_ry)
                l_cap_x = float(x_left[min(gh - 1, int(round(slv_y * 0.85)))])
                r_cap_x = float(x_right[min(gh - 1, int(round(slv_y * 0.85)))])
                p_cap_l = 0.65 * tgt_sh_l + 0.35 * anat["el_l"].astype(np.float64) - np.array([0.09 * p_sh_w, 0.0])
                p_cap_r = 0.65 * tgt_sh_r + 0.35 * anat["el_r"].astype(np.float64) + np.array([0.09 * p_sh_w, 0.0])
                torso_src = np.vstack([torso_src, [[l_cap_x, slv_y * 0.85], [r_cap_x, slv_y * 0.85]]])
                torso_dst = np.vstack([torso_dst, [p_cap_l, p_cap_r]])
            return _solve_tps_remap(g_rgba, torso_src, torso_dst, (h, w), reg=1.2e-3), sleeve_type

        # === ARTICULATED 3-PART TPS (TORSO/SKIRT CORE + LEFT SLEEVE + RIGHT SLEEVE) ===
        yy_g, xx_g = np.meshgrid(np.arange(gh, dtype=np.float32), np.arange(gw, dtype=np.float32), indexing="ij")
        cuff_cut_y = max(g_cuff_ly, g_cuff_ry) + 8.0
        if articulate_short:
            # Diagonal cuffs have their outer tips above the underarm. Keep
            # their full wings separate until they meet the waist seam.
            short_underarm_y = source_underarm_y if slot == "upper" else source_waist_y
            cuff_cut_y = short_underarm_y
            g_body_lx_at_cuff, g_body_rx_at_cuff = waist_l, waist_r

        # Piecewise-linear seam x_div_l(y) and x_div_r(y) separating sleeves from bodice
        t_seam = np.clip((yy_g - gsh_ly) / max(12.0, g_cuff_ly - gsh_ly), 0.0, 1.0)
        x_div_l = np.where(
            yy_g <= g_armpit_y,
            gsh_lx + (g_armpit_lx - gsh_lx) * np.clip((yy_g - gsh_ly) / max(8.0, g_armpit_y - gsh_ly), 0.0, 1.0),
            g_armpit_lx + (g_body_lx_at_cuff - g_armpit_lx) * np.clip((yy_g - g_armpit_y) / max(12.0, g_cuff_ly - g_armpit_y), 0.0, 1.0),
        )
        if articulate_short:
            t_short = np.clip((yy_g - g_sh_y) / max(12.0, short_underarm_y - g_sh_y), 0.0, 1.0)
            x_div_l = gsh_lx + (waist_l - gsh_lx) * t_short
        x_div_r = np.where(
            yy_g <= g_armpit_y,
            gsh_rx + (g_armpit_rx - gsh_rx) * np.clip((yy_g - gsh_ry) / max(8.0, g_armpit_y - gsh_ry), 0.0, 1.0),
            g_armpit_rx + (g_body_rx_at_cuff - g_armpit_rx) * np.clip((yy_g - g_armpit_y) / max(12.0, g_cuff_ry - g_armpit_y), 0.0, 1.0),
        )

        if articulate_short:
            x_div_r = gsh_rx + (waist_r - gsh_rx) * t_short

        # Feather across armhole seam, keeping 9px overlap on torso side so zero gap ever opens at shoulder/armpit!
        slv_vert_gate = np.clip((yy_g - (min(gsh_ly, gsh_ry) - 4.0)) / 8.0, 0.0, 1.0) * np.clip((cuff_cut_y - yy_g) / 8.0, 0.0, 1.0)
        w_slv_l = np.clip((x_div_l + 4.0 - xx_g) / 7.0, 0.0, 1.0) * slv_vert_gate
        w_slv_r = np.clip((xx_g - (x_div_r - 4.0)) / 7.0, 0.0, 1.0) * slv_vert_gate
        w_torso = np.clip(
            1.0
            - np.clip((x_div_l - 9.0 - xx_g) / 8.0, 0.0, 1.0) * slv_vert_gate
            - np.clip((xx_g - (x_div_r + 9.0)) / 8.0, 0.0, 1.0) * slv_vert_gate,
            0.0,
            1.0,
        )
        if g_center_hem_y < min(g_cuff_ly, g_cuff_ry) - 10.0:
            # Below cropped bodice hem (e.g. Kiara top), 100% belongs to sleeves
            below_hem_w = np.clip((yy_g - (g_center_hem_y + 4.0)) / 8.0, 0.0, 1.0)
            w_torso *= (1.0 - below_hem_w)
            w_slv_l = np.maximum(w_slv_l, below_hem_w * (xx_g < 0.5 * gw).astype(np.float32))
            w_slv_r = np.maximum(w_slv_r, below_hem_w * (xx_g >= 0.5 * gw).astype(np.float32))

        torso_part = g_rgba.copy()
        torso_part[:, :, 3] = np.round(ga.astype(np.float32) * w_torso).astype(np.uint8)
        slv_l_part = g_rgba.copy()
        slv_l_part[:, :, 3] = np.round(ga.astype(np.float32) * w_slv_l).astype(np.uint8)
        slv_r_part = g_rgba.copy()
        slv_r_part[:, :, 3] = np.round(ga.astype(np.float32) * w_slv_r).astype(np.uint8)

        torso_warped = (_warp_garment_monotonic_rows(torso_part, row_src, row_dst, (h, w))
                          if row_src is not None else
                          _solve_tps_remap(torso_part, torso_src, torso_dst, (h, w), reg=1.2e-3))

        def _warp_single_sleeve(part_rgba: np.ndarray, is_left: bool) -> np.ndarray:
            pm = part_rgba[:, :, 3] > 60
            if int(pm.sum()) < 30:
                return np.zeros((h, w, 4), dtype=np.uint8)

            sh_src = np.array([gsh_lx, gsh_ly] if is_left else [gsh_rx, gsh_ry], dtype=np.float64)
            ap_src = np.array([g_armpit_lx, g_armpit_y] if is_left else [g_armpit_rx, g_armpit_y], dtype=np.float64)
            sh_dst = tgt_sh_l if is_left else tgt_sh_r
            # Tuck sleeve armpit anchor 4px inside torso bust edge so upper armhole is 100% fused with zero gap
            ap_dst = np.array(
                [tgt_bust_cx - tgt_bust_hw + 4.5, tgt_bust_y] if is_left else [tgt_bust_cx + tgt_bust_hw - 4.5, tgt_bust_y],
                dtype=np.float64,
            )

            if articulate_short:
                # Keep each short sleeve as a coherent panel rotated down the
                # upper arm; torso row scaling must not stretch wing pixels.
                sy, sx = np.where(pm)
                outer_x = float(np.percentile(sx, 1 if is_left else 99))
                tip_band = np.abs(sx - outer_x) <= max(4.0, 0.025 * g_sh_w)
                tip_y = float(np.median(sy[tip_band]))
                underarm_src = np.array([waist_l if is_left else waist_r,
                                         short_underarm_y - 4.0], dtype=np.float64)
                elbow = anat["el_l" if is_left else "el_r"].astype(np.float64)
                tip_dst = 0.45 * sh_dst + 0.55 * elbow
                tip_dst[0] += (-1.0 if is_left else 1.0) * 0.14 * p_sh_w
                src_tri = np.asarray([sh_src, underarm_src, [outer_x, tip_y]], np.float32)
                dst_tri = np.asarray([sh_dst, ap_dst, tip_dst], np.float32)
                matrix = cv2.getAffineTransform(src_tri, dst_tri)
                alpha = part_rgba[:, :, 3:4].astype(np.float32) / 255.0
                premul = np.concatenate((part_rgba[:, :, :3].astype(np.float32) * alpha,
                                        part_rgba[:, :, 3:4].astype(np.float32)), axis=2)
                mapped = cv2.warpAffine(premul, matrix, (w, h), flags=cv2.INTER_LINEAR,
                                        borderMode=cv2.BORDER_CONSTANT, borderValue=0)
                out_a = np.clip(mapped[:, :, 3:4], 0, 255)
                out_rgb = np.where(out_a > 0.5,
                                    mapped[:, :, :3] / np.maximum(out_a / 255.0, 1e-3), 0)
                return np.concatenate((np.clip(out_rgb, 0, 255), out_a), axis=2).astype(np.uint8)

            cuff_y_src = g_cuff_ly if is_left else g_cuff_ry

            def _row_outer_inner(yc: float) -> tuple[float, float]:
                ry_i = min(gh - 1, max(0, int(round(yc))))
                row_band = pm[max(0, ry_i - 5):min(gh, ry_i + 6), :].any(axis=0)
                padded = np.concatenate([[False], row_band, [False]])
                starts = np.where(padded[1:] & ~padded[:-1])[0]
                ends = np.where(~padded[1:] & padded[:-1])[0] - 1
                runs = [(int(s), int(e)) for s, e in zip(starts, ends) if (e - s) >= 5]
                if runs:
                    # Pick outermost contiguous foreground run so an underarm gap never pulls bodice pixels into sleeve!
                    s_run, e_run = runs[0] if is_left else runs[-1]
                    return (float(s_run), float(e_run)) if is_left else (float(e_run), float(s_run))
                return (0.06 * gw if is_left else 0.94 * gw), float(ap_src[0])

            # Measure true sleeve cuff rim (outer, center, inner column bottoms) strictly outside torso seam
            # so diagonal flat-lay cuffs (e.g. Daniela) rotate cleanly to horizontal right at the wrist!
            seam_guard_x = int(round(g_body_lx_at_cuff - 8.0)) if is_left else int(round(g_body_rx_at_cuff + 8.0))
            cuff_band_y0 = max(0, int(round(cuff_y_src - 0.16 * g_sh_w)))
            cuff_band_y1 = min(gh, int(round(cuff_y_src + 10.0)))
            if is_left:
                pm_cuff = pm[cuff_band_y0:cuff_band_y1, :max(8, seam_guard_x)]
                x_off = 0
            else:
                x_off = min(gw - 8, seam_guard_x)
                pm_cuff = pm[cuff_band_y0:cuff_band_y1, x_off:]

            cy_idx, cx_idx = np.where(pm_cuff)
            cy_idx = cy_idx + cuff_band_y0
            cx_idx = cx_idx + x_off

            if len(cx_idx) >= 16:
                # Focus on the bottom 32% of the cuff band so curved bishop/bell sleeves (e.g. Daniela, Kiara)
                # anchor directly on the gathered cuff opening rather than the wider upper puff!
                bot_rim = cy_idx >= np.percentile(cy_idx, 68)
                rim_cx = cx_idx[bot_rim] if int(bot_rim.sum()) >= 8 else cx_idx
                rim_cy = cy_idx[bot_rim] if int(bot_rim.sum()) >= 8 else cy_idx
                x_lo_c = float(np.percentile(rim_cx, 4))
                x_hi_c = float(np.percentile(rim_cx, 96))
                c_span = max(8.0, x_hi_c - x_lo_c)
                c_out_x = x_lo_c if is_left else x_hi_c
                c_in_x = x_hi_c if is_left else x_lo_c
                c_mid_x = 0.5 * (c_out_x + c_in_x)

                def _col_bot_y(xc: float) -> float:
                    sel = np.abs(rim_cx - xc) <= max(5.0, 0.24 * c_span)
                    if int(sel.sum()) >= 3:
                        return float(np.percentile(rim_cy[sel], 96))
                    return float(np.percentile(rim_cy, 95))

                y_out_bot = _col_bot_y(c_out_x)
                y_mid_bot = _col_bot_y(c_mid_x)
                y_in_bot = _col_bot_y(c_in_x)
            else:
                c_out_x = 0.05 * gw if is_left else 0.95 * gw
                c_in_x = 0.20 * gw if is_left else 0.80 * gw
                c_mid_x = 0.5 * (c_out_x + c_in_x)
                y_out_bot = y_mid_bot = y_in_bot = c_ref_y = cuff_y_src

            el_pt = anat["el_l"].astype(np.float64) if is_left else anat["el_r"].astype(np.float64)
            wr_pt = anat["wr_l"].astype(np.float64) if is_left else anat["wr_r"].astype(np.float64)
            if sleeve_type == "three_quarter":
                end_pt = 0.40 * el_pt + 0.60 * wr_pt
            else:
                # End sleeve cuff cleanly right on the wrist crease so full hand & fingers stay visible!
                end_pt = np.array([wr_pt[0], wr_pt[1] + 1.5], dtype=np.float64)

            wrist_w = anat["wrist_w"]
            sign_out = -1.0 if is_left else 1.0

            # Articulated sleeve ribbon:
            # - Keep upper armhole (t < 0.45) fused along sh_src -> ap_src with ONLY an outer shoulder-cap guide
            # - Below elbow (t = 0.50, 0.70, 0.86, 1.00), smoothly gather wide/bishop puffs into a fitted wrist cuff!
            yb_up = 0.72 * sh_src[1] + 0.28 * min(y_out_bot, y_mid_bot)
            up_out_x, _ = _row_outer_inner(yb_up)

            yb_el = 0.50 * sh_src[1] + 0.50 * min(y_out_bot, y_mid_bot)
            el_out_s, el_in_s = _row_outer_inner(yb_el)
            tw_el = float(np.clip((abs(el_in_s - el_out_s) / g_sh_w) * p_sh_w * 0.64, wrist_w * 1.28, wrist_w * 1.52))
            el_out_dst = np.array([el_pt[0] + sign_out * 0.50 * tw_el, el_pt[1]], dtype=np.float64)

            s_list = [
                sh_src.tolist(),
                ap_src.tolist(),
                [up_out_x, yb_up],
            ]
            d_list = [
                sh_dst.tolist(),
                ap_dst.tolist(),
                (0.52 * sh_dst + 0.48 * el_out_dst).tolist(),
            ]

            band_specs = [
                (0.50, el_pt,                        0.64, 1.28, 1.52),
                (0.70, 0.50 * el_pt + 0.50 * end_pt, 0.58, 1.22, 1.42),
                (0.86, 0.20 * el_pt + 0.80 * end_pt, 0.50, 1.15, 1.32),
            ]
            for t_b, ctr_dst, scale_f, w_min_f, w_max_f in band_specs:
                yb = (1.0 - t_b) * sh_src[1] + t_b * min(y_out_bot, y_mid_bot)
                bx_out, bx_in = _row_outer_inner(yb)
                bw_src = abs(bx_in - bx_out)
                tw_dst = float(np.clip((bw_src / g_sh_w) * p_sh_w * scale_f, wrist_w * w_min_f, wrist_w * w_max_f))
                s_list.extend([
                    [bx_out, yb],
                    [0.5 * (bx_out + bx_in), yb],
                    [bx_in, yb],
                ])
                d_list.extend([
                    [ctr_dst[0] + sign_out * 0.50 * tw_dst, ctr_dst[1]],
                    [ctr_dst[0], ctr_dst[1]],
                    [ctr_dst[0] - sign_out * 0.50 * tw_dst, ctr_dst[1]],
                ])

            g_cuff_slv_w = abs(c_in_x - c_out_x)
            tgt_cuff_w = float(np.clip((g_cuff_slv_w / g_sh_w) * p_sh_w * 0.50, wrist_w * 1.10, wrist_w * 1.26))
            s_list.extend([
                [c_out_x, y_out_bot - 1.5],
                [c_mid_x, y_mid_bot - 1.0],
                [c_in_x, y_in_bot - 1.5],
            ])
            d_list.extend([
                [end_pt[0] + sign_out * 0.50 * tgt_cuff_w, end_pt[1] - 1.5],
                [end_pt[0], end_pt[1] + 1.0],
                [end_pt[0] - sign_out * 0.50 * tgt_cuff_w, end_pt[1] - 1.5],
            ])

            s_pts = np.asarray(s_list, dtype=np.float64)
            d_pts = np.asarray(d_list, dtype=np.float64)

            warped_slv = _solve_tps_remap(part_rgba, s_pts, d_pts, (h, w), reg=7.5e-4)
            # Gently curved cuff-rim clip right at wrist bone so hands emerge naturally with rounded cuff arc
            if sleeve_type == "long":
                xx_cuff = np.arange(w, dtype=np.float32)[None, :]
                yy_cuff = np.arange(h, dtype=np.float32)[:, None]
                rel_dx = (xx_cuff - float(end_pt[0])) / max(8.0, 0.65 * tgt_cuff_w)
                cuff_arc_y = float(end_pt[1] + 2.0) - 3.0 * np.clip(rel_dx ** 2, 0.0, 1.8)
                fade = np.clip((cuff_arc_y + 2.5 - yy_cuff) / 2.5, 0.0, 1.0)
                warped_slv[:, :, 3] = np.round(warped_slv[:, :, 3].astype(np.float32) * fade).astype(np.uint8)
            return warped_slv

        slv_l_warped = _warp_single_sleeve(slv_l_part, is_left=True)
        slv_r_warped = _warp_single_sleeve(slv_r_part, is_left=False)

        # Alpha-composite sleeves with subtle 3D under-sleeve ambient shadow onto bodice/skirt sides
        comp_rgb = torso_warped[:, :, :3].astype(np.float32)
        comp_a = torso_warped[:, :, 3].astype(np.float32) / 255.0

        for slv_w in (slv_l_warped, slv_r_warped):
            sa = slv_w[:, :, 3].astype(np.float32) / 255.0
            if sa.max() < 0.02:
                continue
            s_rgb = slv_w[:, :, :3].astype(np.float32)
            # Subtle 5px inner-seam AO where sleeve overlaps side of bodice/skirt below armpit
            seam_zone = (np.arange(h, dtype=np.float32)[:, None] > (tgt_bust_y + 8.0)).astype(np.float32)
            sa_blur = cv2.GaussianBlur(sa, (11, 11), 0)
            ao = 1.0 - 0.12 * sa_blur * (1.0 - sa) * comp_a * seam_zone
            comp_rgb = comp_rgb * ao[:, :, None]

            out_a = sa + comp_a * (1.0 - sa)
            safe_a = np.maximum(out_a[:, :, None], 1e-4)
            comp_rgb = (s_rgb * sa[:, :, None] + comp_rgb * comp_a[:, :, None] * (1.0 - sa[:, :, None])) / safe_a
            comp_a = out_a

        overlay = np.zeros((h, w, 4), dtype=np.uint8)
        overlay[:, :, :3] = np.clip(np.round(comp_rgb), 0, 255).astype(np.uint8)
        overlay[:, :, 3] = np.clip(np.round(comp_a * 255.0), 0, 255).astype(np.uint8)
        return overlay, sleeve_type

    def _run_local_segformer_tryon(
        self,
        person_rgb: np.ndarray,
        garment_rgb: np.ndarray,
        keypoints: list[dict[str, Any]],
        fallback_slot_mask: np.ndarray,
        slot: str,
    ) -> tuple[Image.Image, np.ndarray]:
        """100% Local Pre-Trained CPU Ensemble (BRIA RMBG-1.4 + NVIDIA SegFormer-B2-Clothes + YOLOv8-Pose)."""
        h, w = person_rgb.shape[:2]
        seg = self._run_segformer_parsing(person_rgb)
        if seg is not None and int((seg > 0).sum()) < 100:
            seg = None

        g_crop = self._extract_garment_crop_local(garment_rgb, slot)
        anat = self._extract_person_anatomy(person_rgb, seg, keypoints)
        sh_cx = anat["sh_cx"]
        sh_y = anat["sh_y"]
        sh_span = anat["sh_span"]
        torso_h = anat["torso_h"]
        ankle_y = anat["ankle_y"]
        person_gray = anat["person_gray"]

        if seg is not None:
            shirt_dil_collar = cv2.dilate((seg == 4).astype(np.uint8) * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))) > 0
            neck_band = (
                (seg == 11)
                & (~shirt_dil_collar)
                & (np.arange(h)[:, None] > (sh_y - 0.34 * torso_h))
                & (np.arange(h)[:, None] < (sh_y - 0.11 * torso_h))
            )
            if neck_band.sum() > 30:
                skin_rgb = np.median(person_rgb[neck_band], axis=0).astype(np.float32)
            elif (seg == 11).sum() > 80:
                skin_rgb = np.median(person_rgb[seg == 11], axis=0).astype(np.float32) * 0.94
            else:
                skin_rgb = np.array([222.0, 193.0, 174.0], dtype=np.float32)

            old_shirt = seg == 4
            shirt_med_rgb = np.median(person_rgb[old_shirt], axis=0).astype(np.float32) if old_shirt.sum() > 50 else np.array([235.0, 235.0, 235.0], dtype=np.float32)
            shirt_med_y = float(0.299 * shirt_med_rgb[0] + 0.587 * shirt_med_rgb[1] + 0.114 * shirt_med_rgb[2])

            person_dil = cv2.dilate((seg > 0).astype(np.uint8) * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25)))
            bg_plate = cv2.inpaint(person_rgb, person_dil, 15, cv2.INPAINT_TELEA)
        else:
            shirt_dil_collar = np.zeros((h, w), dtype=bool)
            skin_rgb = np.array([222.0, 193.0, 174.0], dtype=np.float32)
            shirt_med_rgb = np.array([235.0, 235.0, 235.0], dtype=np.float32)
            shirt_med_y = 235.0
            bg_plate = cv2.inpaint(person_rgb, cv2.dilate(fallback_slot_mask, np.ones((15, 15), np.uint8)), 15, cv2.INPAINT_TELEA)

        skin_y = float(0.299 * skin_rgb[0] + 0.587 * skin_rgb[1] + 0.114 * skin_rgb[2])

        overlay, sleeve_type = self._warp_garment_anatomical_tps(g_crop, anat, slot)
        # Purge any tiny disconnected speck (< 2% of main garment area) from warped overlay
        ov_bin = (overlay[:, :, 3] > 28).astype(np.uint8) * 255
        ov_nl, ov_lbl, ov_st, _ = cv2.connectedComponentsWithStats(ov_bin)
        if ov_nl > 2:
            ov_max_a = max(ov_st[i, cv2.CC_STAT_AREA] for i in range(1, ov_nl))
            ov_keep = np.zeros_like(ov_bin)
            for i in range(1, ov_nl):
                if ov_st[i, cv2.CC_STAT_AREA] >= 0.02 * ov_max_a:
                    ov_keep[ov_lbl == i] = 255
            overlay[:, :, 3] = cv2.bitwise_and(
                overlay[:, :, 3],
                cv2.dilate(ov_keep, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))),
            )

        is_long_sleeve = sleeve_type in ("long", "three_quarter")

        # Independent left/right wrist cutoffs so both hands remain 100% visible below cuffs
        if sleeve_type == "long":
            wr_cut_l = int(round(float(anat["wr_l"][1]) - 2.0))
            wr_cut_r = int(round(float(anat["wr_r"][1]) - 2.0))
        elif sleeve_type == "three_quarter":
            wr_cut_l = int(round(0.40 * float(anat["el_l"][1]) + 0.60 * float(anat["wr_l"][1])))
            wr_cut_r = int(round(0.40 * float(anat["el_r"][1]) + 0.60 * float(anat["wr_r"][1])))
        else:
            wr_cut_l, wr_cut_r = 0, 0

        yy_idx, xx_idx = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
        arm_above_cuff = ((xx_idx < int(round(sh_cx))) & (yy_idx < wr_cut_l)) | ((xx_idx >= int(round(sh_cx))) & (yy_idx < wr_cut_r))

        if seg is not None:
            if slot == "upper":
                erase = np.isin(seg, [4, 7, 17]).astype(np.uint8) * 255
            elif slot == "lower":
                erase = np.isin(seg, [5, 6, 8]).astype(np.uint8) * 255
            else:
                erase = np.isin(seg, [4, 5, 6, 7, 8, 17]).astype(np.uint8) * 255

            if slot in ("upper", "dress"):
                # Erase every bright old-shirt collar pixel near neck/shoulder/hair boundary (including seg==2 hair fringe!)
                collar_fringe = shirt_dil_collar & np.isin(seg, [11, 0]) & (
                    (np.abs(person_gray - skin_y) > 14.0) | (np.abs(person_gray - shirt_med_y) < 25.0)
                )
                erase[collar_fringe] = 255
                hair_m_early = seg == 2
                if hair_m_early.sum() > 40:
                    hair_core_e = cv2.erode(hair_m_early.astype(np.uint8) * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) > 0
                    hp80_e = float(np.percentile(person_gray[hair_core_e if hair_core_e.sum() > 20 else hair_m_early], 82))
                    mis_hair_shirt = (
                        hair_m_early
                        & shirt_dil_collar
                        & (yy_idx > int(round(sh_y - 0.28 * torso_h)))
                        & ((person_gray > hp80_e + 34.0) | (np.abs(person_gray - shirt_med_y) < 28.0))
                    )
                    erase[mis_hair_shirt] = 255

            if slot in ("upper", "dress") and is_long_sleeve:
                erase[np.isin(seg, [14, 15]) & arm_above_cuff] = 255
        else:
            erase = fallback_slot_mask

        erase_dil = cv2.dilate(erase, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
        erase_soft = cv2.GaussianBlur(erase_dil, (15, 15), 0).astype(np.float32) / 255.0
        canvas = (
            person_rgb.astype(np.float32) * (1.0 - erase_soft[:, :, None])
            + bg_plate.astype(np.float32) * erase_soft[:, :, None]
        ).astype(np.uint8)

        ov_alpha_f = overlay[:, :, 3].astype(np.float32) / 255.0

        # Reconstruct realistic neck, collarbone & deep V-neck chest skin (centered on true neck_cx!)
        if slot in ("upper", "dress"):
            neck_cx = anat["neck_cx"]
            neck_hw = 0.5 * max(30.0, anat["neck_rx"] - anat["neck_lx"])
            neck_mask = np.zeros((h, w), dtype=np.uint8)
            neck_poly = np.array([
                [int(round(neck_cx - neck_hw * 1.42)), int(round(anat["neck_y"] - 0.10 * torso_h))],
                [int(round(neck_cx + neck_hw * 1.42)), int(round(anat["neck_y"] - 0.10 * torso_h))],
                [int(round(neck_cx + 0.30 * sh_span)), int(round(sh_y + 0.72 * torso_h))],
                [int(round(neck_cx - 0.30 * sh_span)), int(round(sh_y + 0.72 * torso_h))],
            ], dtype=np.int32)
            cv2.fillConvexPoly(neck_mask, neck_poly, 255)

            # Clip skin shield horizontally so it only fills real neck OR interior between left/right garment sides
            garment_span_mask = np.zeros((h, w), dtype=np.uint8)
            for ry in range(max(0, int(round(anat["neck_y"] - 0.10 * torso_h))), min(h, int(round(sh_y + 0.74 * torso_h)))):
                oxs = np.where(ov_alpha_f[ry] > 0.35)[0]
                if len(oxs) >= 4:
                    garment_span_mask[ry, int(oxs[0]):int(oxs[-1]) + 1] = 255
            if seg is not None:
                garment_span_mask[(seg == 11) & (yy_idx < int(round(anat["neck_y"] + 8.0)))] = 255
                # Bridge tiny trapezius corner between neck base, hair flip, and collar rim so bg_plate never peeks out!
                trap_bridge = cv2.dilate((seg == 11).astype(np.uint8) * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (27, 17)))
                near_collar_or_hair = cv2.dilate(((ov_alpha_f > 0.25) | (seg == 2)).astype(np.uint8) * 255, np.ones((15, 15), np.uint8))
                garment_span_mask = np.maximum(garment_span_mask, cv2.bitwise_and(trap_bridge, near_collar_or_hair))

            neck_mask = cv2.bitwise_and(neck_mask, garment_span_mask)
            neck_mask_f = cv2.GaussianBlur(neck_mask, (9, 9), 0).astype(np.float32) / 255.0

            yy_grid = yy_idx.astype(np.float32)
            xx_grid = xx_idx.astype(np.float32)
            lat = np.clip((xx_grid - neck_cx) / max(1.0, 0.24 * sh_span), -1.0, 1.0)
            vert = np.clip((yy_grid - anat["neck_y"]) / max(1.0, 0.55 * torso_h), 0.0, 1.0)
            # Subtle collar/lapel edge ambient shadow onto exposed V-neck/scoop chest skin
            lapel_near = cv2.GaussianBlur((ov_alpha_f > 0.45).astype(np.float32), (11, 11), 0)
            vneck_ao = 1.0 - 0.13 * lapel_near * np.clip((yy_grid - anat["neck_y"]) / max(12.0, 0.10 * torso_h), 0.0, 1.0)
            chest_shade = ((1.015 - 0.07 * (lat ** 2) - 0.025 * vert) * vneck_ao)[:, :, None]
            chest_base = skin_rgb.copy()
            if seg is not None:
                arm_pixels = person_rgb[np.isin(seg, [14, 15])]
                if len(arm_pixels) > 80:
                    arm_color = np.median(arm_pixels, axis=0).astype(np.float32)
                    if np.linalg.norm(arm_color - skin_rgb) < 55.0:
                        # The neck is often in chin shadow; visible arms provide
                        # the same person's ambient-lit skin tone for the chest.
                        chest_base = 0.5 * skin_rgb + 0.5 * arm_color
            skin_surface = np.broadcast_to(chest_base, (h, w, 3)).copy()
            if seg is not None:
                # Keep the photographed neck. Extend its soft illumination only
                # into the area hidden by the original shirt, rather than
                # repainting a flat polygon across the real neckline.
                skin_distance = np.linalg.norm(person_rgb.astype(np.float32) - skin_rgb, axis=2)
                skin_chroma = person_rgb[:, :, 0].astype(np.float32) - person_rgb[:, :, 2].astype(np.float32)
                visible_neck = ((seg == 11) & (skin_distance < 55.0)
                                & (skin_chroma > max(5.0, 0.65 * float(skin_rgb[0] - skin_rgb[2])))
                                & (yy_idx > anat["neck_y"] - 0.16 * torso_h)
                                & (yy_idx < sh_y + 0.12 * torso_h))
                if visible_neck.sum() > 30:
                    # Parsing includes anti-aliased shirt binding at the skin
                    # boundary. Erode that fringe and feather inward so the old
                    # crew-neck ring cannot be pasted over the new V opening.
                    neck_core = cv2.erode(visible_neck.astype(np.uint8), np.ones((5, 5), np.uint8))
                    neck_weight = neck_core.astype(np.float32)
                    sigma = max(8.0, 0.12 * sh_span)
                    weight_field = cv2.GaussianBlur(neck_weight, (0, 0), sigma)
                    color_field = cv2.GaussianBlur(person_rgb.astype(np.float32) * neck_weight[:, :, None], (0, 0), sigma)
                    extrapolated = color_field / np.maximum(weight_field[:, :, None], 1e-5)
                    influence = np.clip(weight_field * 12.0, 0.0, 1.0)[:, :, None]
                    skin_surface = skin_surface * (1.0 - influence) + extrapolated * influence
                    visible_soft = np.minimum(neck_weight, cv2.distanceTransform(neck_core, cv2.DIST_L2, 3) / 5.0)
                    neck_mask_f *= 1.0 - visible_soft
                    restore = visible_soft[:, :, None]
                    canvas = (canvas.astype(np.float32) * (1.0 - restore) + person_rgb.astype(np.float32) * restore).astype(np.uint8)
            chest_rgb = np.clip(skin_surface * chest_shade, 0.0, 255.0)
            canvas = (canvas.astype(np.float32) * (1.0 - neck_mask_f[:, :, None]) + chest_rgb * neck_mask_f[:, :, None]).astype(np.uint8)

        # Clean bare lower-leg / ankle reconstruction for midi dresses, skirts & cropped trousers (ZERO sock_zone blocks!)
        if seg is not None and slot in ("dress", "lower"):
            pants_or_legs = np.isin(seg, [6, 12, 13])
            shoes_only = np.isin(seg, [9, 10])
            allowed_leg_sil = cv2.erode(
                (pants_or_legs | shoes_only).astype(np.uint8) * 255,
                np.ones((1, 3), np.uint8),
            ) > 0
            allowed_leg_sil |= shoes_only

            ov_ys = np.where(ov_alpha_f > 0.45)[0]
            hem_y = float(np.percentile(ov_ys, 97.5)) if len(ov_ys) > 50 else (ankle_y - 0.15 * torso_h)

            if hem_y < ankle_y - 4.0:
                calf_mask = np.zeros((h, w), dtype=np.float32)
                calf_color = np.zeros((h, w, 3), dtype=np.float32)

                leg_mid_x = int(round(0.5 * (anat["shoe_l_cx"] + anat["shoe_r_cx"])))
                y_start = max(0, int(round(hem_y - 0.08 * torso_h)))

                for side in ("left", "right"):
                    shoe_cx = anat["shoe_l_cx"] if side == "left" else anat["shoe_r_cx"]
                    shoe_top_y = anat["shoe_l_top_y"] if side == "left" else anat["shoe_r_top_y"]
                    shoe_w = anat["shoe_l_w"] if side == "left" else anat["shoe_r_w"]
                    y_end = min(h - 1, int(round(shoe_top_y + 4.0)))
                    if y_end <= y_start:
                        continue

                    last_cx, last_hw = shoe_cx, 0.34 * shoe_w
                    for y in range(y_start, y_end + 1):
                        row_m = pants_or_legs[y, :leg_mid_x] if side == "left" else pants_or_legs[y, leg_mid_x:]
                        xs_leg = np.where(row_m)[0]
                        if len(xs_leg) >= 4:
                            if side == "right":
                                xs_leg = xs_leg + leg_mid_x
                            raw_cx = 0.5 * float(xs_leg.min() + xs_leg.max())
                            raw_hw = 0.5 * float(xs_leg.max() - xs_leg.min())
                            last_cx, last_hw = raw_cx, raw_hw
                        else:
                            raw_cx, raw_hw = last_cx, last_hw

                        t = float(np.clip((float(y) - float(y_start)) / max(1.0, shoe_top_y - float(y_start)), 0.0, 1.0))
                        # Guide ankle center smoothly into top center of sneaker opening
                        cx = (1.0 - (t ** 1.6) * 0.65) * raw_cx + ((t ** 1.6) * 0.65) * shoe_cx
                        ankle_hw = float(np.clip(0.32 * shoe_w, 6.5, 10.5))
                        calf_hw = float(np.clip(raw_hw * 0.62, ankle_hw + 1.5, 0.115 * sh_span))
                        hw = (1.0 - (t ** 1.15)) * calf_hw + (t ** 1.15) * ankle_hw

                        x_lo = max(0, int(np.floor(cx - hw - 2)))
                        x_hi = min(w - 1, int(np.ceil(cx + hw + 2)))
                        xs_span = np.arange(x_lo, x_hi + 1, dtype=np.float32)
                        dist = np.abs(xs_span - cx)
                        alpha_row = np.clip((hw + 0.8 - dist) / 1.8, 0.0, 1.0)
                        # Strictly clip inside original leg/jeans/sneaker silhouette so zero pixels ever protrude!
                        alpha_row *= allowed_leg_sil[y, x_lo:x_hi + 1].astype(np.float32)
                        calf_mask[y, x_lo:x_hi + 1] = np.maximum(calf_mask[y, x_lo:x_hi + 1], alpha_row)

                        rel_x = np.clip((xs_span - cx) / max(1.0, hw), -1.0, 1.0)
                        hem_dist = max(0.0, float(y) - hem_y)
                        hem_shadow = 0.83 + 0.17 * np.clip(hem_dist / max(12.0, 0.10 * torso_h), 0.0, 1.0)
                        cyl_leg = (1.02 - 0.13 * (rel_x ** 2)) * hem_shadow
                        calf_color[y, x_lo:x_hi + 1] = np.clip((skin_rgb * 0.97)[None, :] * cyl_leg[:, None], 0, 255)

                canvas = (canvas.astype(np.float32) * (1.0 - calf_mask[:, :, None]) + calf_color * calf_mask[:, :, None]).astype(np.uint8)

        hands_fg_mask = np.zeros((h, w), dtype=bool)
        if seg is not None:
            # For upper/dress, only restore original neck pixels above collarbone (prevents old crew-neck collar ring!)
            if slot in ("upper", "dress"):
                clean_face_neck = (seg == 11) & (yy_idx < int(round(anat["neck_y"] + 1.0))) & (~shirt_dil_collar)
            else:
                clean_face_neck = seg == 11
            keep_bool = np.isin(seg, [1, 3, 9, 10]) | clean_face_neck
            warm_hand_px = (person_rgb[:, :, 0].astype(np.float32) - person_rgb[:, :, 2].astype(np.float32)) >= 5.0
            hands_below_cuff = np.isin(seg, [14, 15]) & (~arm_above_cuff) & warm_hand_px & (person_gray > skin_y - 52.0)

            if slot == "upper":
                keep_bool |= np.isin(seg, [5, 6, 8, 12, 13])
                if not is_long_sleeve:
                    keep_bool |= np.isin(seg, [14, 15]) & warm_hand_px
                else:
                    keep_bool |= hands_below_cuff
                    hands_fg_mask = hands_below_cuff
            elif slot == "dress":
                if not is_long_sleeve:
                    keep_bool |= np.isin(seg, [14, 15]) & warm_hand_px
                else:
                    keep_bool |= hands_below_cuff
                    hands_fg_mask = hands_below_cuff
            else:
                keep_bool |= np.isin(seg, [4]) | (np.isin(seg, [14, 15]) & warm_hand_px)

            keep_soft = np.maximum(
                cv2.GaussianBlur(keep_bool.astype(np.float32), (3, 3), 0),
                np.isin(seg, [9, 10]).astype(np.float32),
            )
            canvas = (canvas.astype(np.float32) * (1.0 - keep_soft[:, :, None]) + person_rgb.astype(np.float32) * keep_soft[:, :, None]).astype(np.uint8)

        shadow_shift = np.zeros_like(ov_alpha_f)
        dy_sh = max(4, int(round(0.025 * torso_h)))
        shadow_shift[dy_sh:, :] = ov_alpha_f[:-dy_sh, :]
        shadow_blur = cv2.GaussianBlur(shadow_shift, (15, 15), 0)
        body_receiver = np.isin(seg, [4, 5, 6, 8, 11, 12, 13, 14, 15]).astype(np.float32) if seg is not None else np.zeros((h, w), dtype=np.float32)
        if slot in ("dress", "lower"):
            body_receiver = np.maximum(body_receiver, (np.abs(canvas.astype(np.int16) - bg_plate.astype(np.int16)).sum(axis=2) > 18).astype(np.float32))
        contact_shadow = 1.0 - 0.15 * shadow_blur * (1.0 - ov_alpha_f) * body_receiver
        canvas_shaded = canvas.astype(np.float32) * contact_shadow[:, :, None]

        ov_xs = np.where(ov_alpha_f > 0.1)[1]
        ox0 = int(ov_xs.min()) if len(ov_xs) else 0
        ox1 = int(ov_xs.max()) + 1 if len(ov_xs) else w
        xx_span = np.linspace(-1.0, 1.0, max(1, ox1 - ox0), dtype=np.float32)[None, :]
        cyl = 1.022 - 0.060 * (xx_span ** 2)
        shade_full = np.ones((h, w), dtype=np.float32)
        if ox1 > ox0:
            shade_full[:, ox0:ox1] = cyl

        ov_rgb = np.clip(overlay[:, :, :3].astype(np.float32) * shade_full[:, :, None], 0.0, 255.0)
        comp = canvas_shaded * (1.0 - ov_alpha_f[:, :, None]) + ov_rgb * ov_alpha_f[:, :, None]

        # Ensure hands emerging from long-sleeve cuffs remain cleanly in front with subtle cuff contact shading
        if seg is not None and hands_fg_mask.any():
            hand_m = cv2.GaussianBlur(hands_fg_mask.astype(np.float32), (3, 3), 0)
            cuff_near = cv2.GaussianBlur(ov_alpha_f, (9, 9), 0)
            hand_shaded = person_rgb.astype(np.float32) * (1.0 - 0.09 * cuff_near[:, :, None])
            comp = comp * (1.0 - hand_m[:, :, None]) + hand_shaded * hand_m[:, :, None]

        if seg is not None:
            upper_face_only = (seg == 11) & (yy_idx < int(round(sh_y - 0.21 * torso_h)))
            face_m = cv2.GaussianBlur(upper_face_only.astype(np.float32), (3, 3), 0)
            comp = comp * (1.0 - face_m[:, :, None]) + person_rgb.astype(np.float32) * face_m[:, :, None]

            hair_raw = seg == 2
            if hair_raw.sum() > 40:
                hair_core = cv2.erode(hair_raw.astype(np.uint8) * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) > 0
                hair_med_rgb = np.median(person_rgb[hair_core if hair_core.sum() > 20 else hair_raw], axis=0).astype(np.float32)
                hair_p80_y = float(np.percentile(person_gray[hair_core if hair_core.sum() > 20 else hair_raw], 82))

                # Recover genuinely dark hair-fringe pixels right below seg==2 (never grey shirt shadow!)
                hair_adj = cv2.dilate(hair_raw.astype(np.uint8) * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))) > 0
                recovered_wisp = hair_adj & (seg == 4) & (person_gray < min(shirt_med_y - 48.0, hair_p80_y + 28.0)) & (yy_idx < int(round(sh_y + 0.25 * torso_h)))
                hair_ext = hair_raw | recovered_wisp

                hair_dil = cv2.dilate(hair_ext.astype(np.uint8) * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))) > 0
                hair_alpha = cv2.GaussianBlur(hair_ext.astype(np.float32), (3, 3), 0)
                hair_rgb_clean = person_rgb.astype(np.float32).copy()

                lower_hair_zone = hair_dil & (yy_idx > int(round(sh_y - 0.28 * torso_h)))
                if shirt_med_y > hair_p80_y + 24.0 and lower_hair_zone.any():
                    unmix_a = np.clip((shirt_med_y - 14.0 - person_gray) / max(22.0, shirt_med_y - 14.0 - hair_p80_y), 0.0, 1.0)
                    hair_alpha[lower_hair_zone] = np.minimum(hair_alpha[lower_hair_zone], unmix_a[lower_hair_zone])
                    denom = np.maximum(hair_alpha[:, :, None], 0.35)
                    unmixed = np.clip((person_rgb.astype(np.float32) - (1.0 - hair_alpha[:, :, None]) * shirt_med_rgb[None, None, :]) / denom, 0.0, 255.0)
                    wisp_w = np.clip(hair_alpha[:, :, None] / 0.75, 0.0, 1.0)
                    hair_rgb_clean[lower_hair_zone] = (
                        wisp_w[lower_hair_zone] * unmixed[lower_hair_zone]
                        + (1.0 - wisp_w[lower_hair_zone]) * hair_med_rgb[None, :]
                    )

                hair_alpha = cv2.GaussianBlur(hair_alpha, (3, 3), 0)
                comp = comp * (1.0 - hair_alpha[:, :, None]) + hair_rgb_clean * hair_alpha[:, :, None]

        return Image.fromarray(np.clip(comp, 0, 255).astype(np.uint8)), erase_dil

    def _cache_paths(self, key: str) -> tuple[Path, Path, Path]:
        return (
            self.cache_dir / f"{key}_res.png",
            self.cache_dir / f"{key}_mask.png",
            self.cache_dir / f"{key}_meta.json",
        )

    def generate(
        self,
        person_image: Image.Image,
        garment_image: Image.Image,
        vision_service: Any,
        category: str = "auto",
        garment_name: str = "",
        hf_token: str | None = None,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        state_report = self.status()
        if not state_report["available"]:
            raise TryOn2DUnavailableError(state_report)

        orig_size = person_image.size
        vton_person_pil, crop_box = pad_to_vton_canvas(person_image)
        vton_person_np = np.asarray(vton_person_pil)

        # 1. Validate person & extract pose/segmentation on 768x1024 canvas using local pre-trained YOLOv8
        pose_report = vision_service.analyze_pose(vton_person_pil)
        if pose_report.get("person_count", 0) < 1:
            raise UploadInputError(
                422,
                "no_person_detected",
                "Không tìm thấy người trong ảnh của bạn. Vui lòng tải ảnh chụp thẳng rõ phần thân người.",
            )

        primary_person = pose_report["persons"][0]
        keypoints = primary_person["keypoints"]
        bbox_xyxy = primary_person["bbox_xyxy"]

        person_mask: np.ndarray | None = None
        try:
            if hasattr(vision_service, "analyze_segmentation"):
                seg_report = vision_service.analyze_segmentation(vton_person_pil)
                if seg_report.get("person_count", 0) >= 1 and seg_report["persons"][0].get("mask") is not None:
                    person_mask = np.asarray(seg_report["persons"][0]["mask"])
            elif hasattr(vision_service, "segment"):
                vision_service.segment(vton_person_pil, include_masks=False)
                if getattr(vision_service, "seg", None) is not None:
                    raw_seg = vision_service.seg.segment(vton_person_pil)
                    if raw_seg.get("instances") and raw_seg["instances"][0].get("mask") is not None:
                        person_mask = np.asarray(raw_seg["instances"][0]["mask"])
        except Exception as exc:
            logger.warning("Segmentation mask fallback to pose box: %s", exc)

        gw, gh = garment_image.size
        aspect_hw = float(gh) / max(1.0, float(gw))
        slot = resolve_tryon_category(category, garment_name, aspect_hw)

        if garment_image.mode in ("RGBA", "LA") or ("transparency" in garment_image.info):
            g_rgba = garment_image.convert("RGBA")
            white_bg = Image.new("RGBA", g_rgba.size, (255, 255, 255, 255))
            g_clean = Image.alpha_composite(white_bg, g_rgba).convert("RGB")
        else:
            g_clean = garment_image.convert("RGB")

        person_jpg_bytes = _encode_jpg_bytes(vton_person_pil)
        garment_jpg_bytes = _encode_jpg_bytes(g_clean)
        effective_token = (hf_token or os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN") or "").strip()

        # Tier 0: Versioned SHA-256 content cache
        cache_key = hashlib.sha256(
            PIPELINE_CACHE_VERSION + b"|" + person_jpg_bytes + b"|" + garment_jpg_bytes + b"|" + slot.encode("utf-8")
        ).hexdigest()[:28]
        res_cache_p, mask_cache_p, meta_cache_p = self._cache_paths(cache_key)
        if res_cache_p.is_file() and mask_cache_p.is_file() and meta_cache_p.is_file():
            try:
                meta = json.loads(meta_cache_p.read_text(encoding="utf-8"))
                if (meta.get("is_local_fallback") is False
                        and meta.get("garment_extraction_mode") in {
                            "mmdit_maskless_vton", "diffusion_inpaint_auto",
                            "yolov8_mask_diffusion_inpaint", "ootdiffusion_dresscode"}):
                    with Image.open(res_cache_p) as rim, Image.open(mask_cache_p) as mim:
                        res_im = rim.convert("RGB")
                        msk_im = mim.convert("RGB")
                    elapsed_ms = int(round((time.perf_counter() - started) * 1000))
                    return {
                        "status": "ok",
                        "model_id": self.MODEL_SCHEMA,
                        "model_version": meta["model_version"],
                        "training_mode": "official_pretrained_weights",
                        "category_used": slot,
                        "garment_extraction_mode": meta["garment_extraction_mode"],
                        "inference_ms": elapsed_ms,
                        "image_width": res_im.width,
                        "image_height": res_im.height,
                        "result_image_base64": _encode_png_base64(res_im),
                        "warped_garment_base64": _encode_png_base64(msk_im),
                        "warnings": meta["warnings"],
                    }
            except Exception as exc:
                logger.debug("Cache read skipped: %s", exc)

        slot_mask_u8 = build_vton_slot_mask(vton_person_np, person_mask, keypoints, bbox_xyxy, slot)
        mask_rgba = np.zeros((VTON_HEIGHT, VTON_WIDTH, 4), dtype=np.uint8)
        mask_rgba[slot_mask_u8 > 127] = [255, 255, 255, 255]
        mask_rgba_bytes = _encode_png_bytes(Image.fromarray(mask_rgba, mode="RGBA"))

        slot_desc_map = {
            "upper": f"stylish upper body garment {garment_name}".strip(),
            "lower": f"full lower body trousers pants or skirt {garment_name}".strip(),
            "dress": f"full length one-piece dress {garment_name}".strip(),
        }
        garment_desc = slot_desc_map[slot]

        generated_vton_pil: Image.Image | None = None
        used_provider = ""
        extraction_mode = "yolov8_mask_diffusion_inpaint"
        is_local_fallback = False

        skip_anon_cloud = (not effective_token) and (time.monotonic() < self._anon_zerogpu_cooldown_until)
        anon_quota_tripped = False

        if not skip_anon_cloud:
            use_auto_upper = slot == "upper"
            # FASHN models the full garment category. IDM's published pipeline
            # is trained for upper garments; do not send dresses/bottoms there.
            tier_order = ["fashn", "idm", "ootd"] if slot == "upper" else ["fashn", "ootd"]

            for tier in tier_order:
                if generated_vton_pil is not None or anon_quota_tripped:
                    break
                if tier == "idm":
                    for space_label, space_url, api_pref in self.idm_spaces:
                        try:
                            generated_vton_pil = self._call_idm_vton_space(
                                model_label=space_label,
                                base_url=space_url,
                                api_prefix=api_pref,
                                person_jpg=person_jpg_bytes,
                                garment_jpg=garment_jpg_bytes,
                                mask_rgba_png=mask_rgba_bytes,
                                garment_desc=garment_desc,
                                use_auto_upper_mask=use_auto_upper,
                                hf_token=effective_token or None,
                            )
                            used_provider = f"{space_label} (Pre-trained ECCV 2024)"
                            extraction_mode = "diffusion_inpaint_auto" if use_auto_upper else "yolov8_mask_diffusion_inpaint"
                            break
                        except Exception as exc:
                            logger.warning("Generative VTON provider %s failed (%s)", space_label, type(exc).__name__)
                            if not effective_token and _is_zerogpu_quota_error(exc):
                                anon_quota_tripped = True
                                self._anon_zerogpu_cooldown_until = time.monotonic() + 300.0
                                break
                elif tier == "fashn":
                    for space_label, space_url, api_pref in self.fashn_spaces:
                        try:
                            generated_vton_pil = self._call_fashn_vton_space(
                                model_label=space_label,
                                base_url=space_url,
                                api_prefix=api_pref,
                                person_jpg=person_jpg_bytes,
                                garment_jpg=garment_jpg_bytes,
                                slot=slot,
                                hf_token=effective_token or None,
                            )
                            used_provider = f"{space_label} (Pre-trained MMDiT)"
                            extraction_mode = "mmdit_maskless_vton"
                            break
                        except Exception as exc:
                            logger.warning("Generative FASHN provider %s failed (%s)", space_label, type(exc).__name__)
                            if not effective_token and _is_zerogpu_quota_error(exc):
                                anon_quota_tripped = True
                                self._anon_zerogpu_cooldown_until = time.monotonic() + 300.0
                                break
                elif tier == "ootd":
                    try:
                        generated_vton_pil = self._call_ootdiffusion_space(
                            person_jpg=person_jpg_bytes,
                            garment_jpg=garment_jpg_bytes,
                            slot=slot,
                            hf_token=effective_token or None,
                        )
                        used_provider = "levihsu/OOTDiffusion (Pre-trained AAAI 2025)"
                        extraction_mode = "ootdiffusion_dresscode"
                    except Exception as exc:
                        logger.warning("Generative OOTDiffusion failed (%s)", type(exc).__name__)
                        if not effective_token and _is_zerogpu_quota_error(exc):
                            anon_quota_tripped = True
                            self._anon_zerogpu_cooldown_until = time.monotonic() + 300.0

        active_erase_mask = slot_mask_u8
        if generated_vton_pil is None:
            unavailable = dict(state_report, available=False, status="blocked")
            unavailable["blockers"] = ["generative_gpu_quota_exhausted" if (anon_quota_tripped or skip_anon_cloud)
                                       else "generative_provider_unavailable"]
            raise TryOn2DUnavailableError(
                unavailable,
                "Dịch vụ GPU tạo ảnh mặc thử hiện chưa khả dụng hoặc đã hết hạn mức. "
                "Vui lòng thử lại sau hoặc kết nối tài khoản Hugging Face có GPU khả dụng. "
                "Hệ thống không dùng ảnh dán thay cho kết quả mặc thử; ảnh đầu vào của bạn vẫn được giữ để thử lại.",
            )

        final_pil = unpad_from_vton_canvas(generated_vton_pil, crop_box, orig_size)
        mask_overlay_vton = _build_mask_overlay_preview(vton_person_pil, active_erase_mask)
        mask_overlay_pil = unpad_from_vton_canvas(mask_overlay_vton, crop_box, orig_size)

        warnings_list = [
            f"Sinh ảnh bằng model pre-trained có sẵn: {used_provider}.",
            "Ảnh mặc thử chỉ mang tính tham khảo phối đồ, không xác nhận kích cỡ (size) thực tế.",
        ]
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            final_pil.save(res_cache_p, format="PNG")
            mask_overlay_pil.save(mask_cache_p, format="PNG")
            meta_cache_p.write_text(
                json.dumps(
                    {
                        "model_version": used_provider,
                        "garment_extraction_mode": extraction_mode,
                        "warnings": warnings_list,
                        "is_local_fallback": is_local_fallback,
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
        except Exception as exc:
            logger.debug("Cache write skipped: %s", exc)

        elapsed_ms = int(round((time.perf_counter() - started) * 1000))
        return {
            "status": "ok",
            "model_id": self.MODEL_SCHEMA,
            "model_version": used_provider,
            "training_mode": "official_pretrained_weights",
            "category_used": slot,
            "garment_extraction_mode": extraction_mode,
            "inference_ms": elapsed_ms,
            "image_width": final_pil.width,
            "image_height": final_pil.height,
            "result_image_base64": _encode_png_base64(final_pil),
            "warped_garment_base64": _encode_png_base64(mask_overlay_pil),
            "warnings": warnings_list,
        }



