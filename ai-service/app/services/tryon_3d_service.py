"""Pre-trained AI 3D Stylized Avatar Texture & Material Mapper Service.

Uses ONLY official pre-trained models (zero custom neural network training):
  1. `briaai/RMBG-1.4` (`weights/rmbg_1_4.onnx`) — studio shadow-free garment alpha matting.
  2. `mattmdjaga/segformer_b2_clothes` (`weights/segformer_b2_clothes.onnx`) — human/cloth parsing
     when catalog photos include a live model.
  3. `FashionNet` (`models/fashionnet.pt`) — garment type, colour & fabric pattern recognition
     (e.g. Lace, All-over floral pattern, Solid pleated dress, Denim).

Builds a 360-degree seamless 4-quadrant PBR Texture Atlas (1024x1024 RGBA) +
Sobel Tangent-Space 3D Normal Map (1024x1024 RGB) + structural fitting metadata
for the rigged Ready Player Me stylized 3D character (`stylized_female_avatar.glb`).
"""

from __future__ import annotations

import base64
import hashlib
from io import BytesIO
import json
import logging
import os
from pathlib import Path
import re
import time
from threading import Lock
from typing import Any
from urllib.parse import urlparse

import cv2
import numpy as np
from PIL import Image

from app.services.analyze_recommend_service import ROOT, UploadInputError
from app.services.catalog_hybrid import resolve_hm_image_path

logger = logging.getLogger(__name__)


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

ATLAS_SIZE = 1024
QUAD_SIZE = 512
QUAD_PAD = 24
ACTIVE_SIZE = QUAD_SIZE - 2 * QUAD_PAD  # 464x464 safe interior per quadrant

# Avatar warm porcelain skin tone matched directly to Wolf3D_Skin / Wolf3D_Head neck boundary
AVATAR_SKIN_RGB = np.array([238.0, 176.0, 157.0], dtype=np.float32)

CACHE_SCHEMA_VERSION = b"tryon3d_v5_silhouette_slot_strappy_dress_4quad_pbr"

LOWER_KEYWORDS = (
    "lower body", "chân váy", "chan vay", "skirt", "quần", "quan ", "trousers", "pants",
    "jeans", "denim", "shorts", "culottes", "leggings", "jogger",
)
SKIRT_KEYWORDS = (
    "chân váy", "chan vay", "skirt", "midi skirt", "mini skirt", "maxi skirt", "pleated skirt",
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

BODY_SHAPE_MORPHS: dict[str, dict[str, float]] = {
    "hourglass": {
        "shoulder_x": 1.02,
        "bust_z": 1.05,
        "waist_xz": 0.91,
        "hip_x": 1.05,
        "hip_z": 1.04,
    },
    "rectangle": {
        "shoulder_x": 1.00,
        "bust_z": 0.97,
        "waist_xz": 1.02,
        "hip_x": 0.98,
        "hip_z": 0.98,
    },
    "pear": {
        "shoulder_x": 0.95,
        "bust_z": 0.96,
        "waist_xz": 0.94,
        "hip_x": 1.10,
        "hip_z": 1.07,
    },
    "apple": {
        "shoulder_x": 1.03,
        "bust_z": 1.07,
        "waist_xz": 1.09,
        "hip_x": 1.01,
        "hip_z": 1.02,
    },
    "inverted_triangle": {
        "shoulder_x": 1.09,
        "bust_z": 1.03,
        "waist_xz": 0.97,
        "hip_x": 0.94,
        "hip_z": 0.95,
    },
}

UV_LAYOUT = {
    "front": [
        round(QUAD_PAD / ATLAS_SIZE, 5),
        round(QUAD_PAD / ATLAS_SIZE, 5),
        round((QUAD_SIZE - QUAD_PAD) / ATLAS_SIZE, 5),
        round((QUAD_SIZE - QUAD_PAD) / ATLAS_SIZE, 5),
    ],
    "back": [
        round((QUAD_SIZE + QUAD_PAD) / ATLAS_SIZE, 5),
        round(QUAD_PAD / ATLAS_SIZE, 5),
        round((ATLAS_SIZE - QUAD_PAD) / ATLAS_SIZE, 5),
        round((QUAD_SIZE - QUAD_PAD) / ATLAS_SIZE, 5),
    ],
    "sleeve": [
        round(QUAD_PAD / ATLAS_SIZE, 5),
        round((QUAD_SIZE + QUAD_PAD) / ATLAS_SIZE, 5),
        round((QUAD_SIZE - QUAD_PAD) / ATLAS_SIZE, 5),
        round((ATLAS_SIZE - QUAD_PAD) / ATLAS_SIZE, 5),
    ],
    "complement": [
        round((QUAD_SIZE + QUAD_PAD) / ATLAS_SIZE, 5),
        round((QUAD_SIZE + QUAD_PAD) / ATLAS_SIZE, 5),
        round((ATLAS_SIZE - QUAD_PAD) / ATLAS_SIZE, 5),
        round((ATLAS_SIZE - QUAD_PAD) / ATLAS_SIZE, 5),
    ],
}


class TryOn3DUnavailableError(RuntimeError):
    def __init__(self, status_report: dict[str, Any], message: str | None = None):
        super().__init__(message or "Pre-trained 3D Virtual Try-On runtime is unavailable")
        self.status_report = status_report


def _encode_png_base64(pil_img: Image.Image) -> str:
    buf = BytesIO()
    pil_img.save(buf, format="PNG", optimize=False)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _rgb_to_hex(rgb: np.ndarray | tuple[float, float, float]) -> str:
    r, g, b = [int(np.clip(round(float(v)), 0, 255)) for v in rgb[:3]]
    return f"#{r:02x}{g:02x}{b:02x}"


def _decontaminate_rgba_edges(rgb: np.ndarray, alpha_u8: np.ndarray) -> np.ndarray:
    out_rgb = rgb.copy()
    core = cv2.erode(
        (alpha_u8 >= 230).astype(np.uint8) * 255,
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)),
    )
    fringe = (alpha_u8 > 0) & (core == 0)
    if fringe.any() and (core > 0).any():
        inp_mask = fringe.astype(np.uint8) * 255
        repaired = cv2.inpaint(out_rgb, inp_mask, 4, cv2.INPAINT_TELEA)
        out_rgb[fringe] = repaired[fringe]
    return np.dstack([out_rgb, alpha_u8])


def _pad_tile_into_quadrant(
    atlas: np.ndarray,
    tile: np.ndarray,
    qx: int,
    qy: int,
) -> None:
    """Place (ACTIVE_SIZE, ACTIVE_SIZE, C) tile into quadrant (qx, qy) with replicated edge padding."""
    if tile.shape[0] != ACTIVE_SIZE or tile.shape[1] != ACTIVE_SIZE:
        tile = cv2.resize(tile, (ACTIVE_SIZE, ACTIVE_SIZE), interpolation=cv2.INTER_LANCZOS4)
    padded = cv2.copyMakeBorder(
        tile,
        QUAD_PAD,
        QUAD_PAD,
        QUAD_PAD,
        QUAD_PAD,
        borderType=cv2.BORDER_REPLICATE,
    )
    x0, y0 = qx * QUAD_SIZE, qy * QUAD_SIZE
    atlas[y0:y0 + QUAD_SIZE, x0:x0 + QUAD_SIZE] = padded


def resolve_3d_category(
    category: str | None,
    garment_name: str | None = None,
    fashionnet_type: str | None = None,
    aspect_ratio_hw: float = 1.25,
) -> str:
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

    f_type = (fashionnet_type or "").strip().lower()
    if any(k in f_type for k in ("dress", "jumpsuit", "dungarees")):
        return "dress"
    if any(k in f_type for k in ("trousers", "shorts", "skirt", "leggings")):
        return "lower"
    if any(k in f_type for k in ("blouse", "shirt", "top", "sweater", "jacket", "cardigan", "vest", "hoodie", "polo", "t-shirt")):
        return "upper"

    if aspect_ratio_hw >= 1.65:
        return "dress"
    return "upper"


def _refine_slot_from_cutout_silhouette(
    alpha_u8: np.ndarray,
    current_slot: str,
    raw_category: str | None,
    garment_name: str | None,
) -> str:
    """When category is 'auto' and garment_name has no explicit garment keyword,
    inspect the tight cropped garment silhouette to distinguish A-line/mini dresses
    and trousers from upper tops.
    """
    raw = (raw_category or "auto").strip().lower()
    if raw in ("upper", "lower", "dress"):
        return raw
    text = f"{raw} {(garment_name or '').strip().lower()}"
    if any(kw in text for kw in (*LOWER_KEYWORDS, *DRESS_KEYWORDS, *UPPER_KEYWORDS)):
        return current_slot

    mask = alpha_u8 > 95
    ch, cw = mask.shape
    if ch < 32 or cw < 32 or int(mask.sum()) < 200:
        return current_slot

    # 1. Check for two separate trouser legs in the lower 30% of the cutout
    y_leg0, y_leg1 = int(0.68 * ch), int(0.94 * ch)
    if y_leg1 > y_leg0 + 6:
        c_strip = mask[y_leg0:y_leg1, int(0.46 * cw):max(int(0.46 * cw) + 1, int(0.54 * cw))]
        l_strip = mask[y_leg0:y_leg1, int(0.18 * cw):max(int(0.18 * cw) + 1, int(0.42 * cw))]
        r_strip = mask[y_leg0:y_leg1, int(0.58 * cw):max(int(0.58 * cw) + 1, int(0.82 * cw))]
        if float(c_strip.mean()) < 0.22 and float(l_strip.mean()) > 0.38 and float(r_strip.mean()) > 0.38:
            return "lower"

    # 2. Check for A-line / flared dress silhouette (cinched waist -> wide solid skirt flare)
    row_widths = np.zeros(ch, dtype=np.float32)
    row_fills = np.zeros(ch, dtype=np.float32)
    for y in range(ch):
        xs = np.flatnonzero(mask[y])
        if len(xs) >= 4:
            span = float(xs[-1] - xs[0] + 1)
            row_widths[y] = span
            row_fills[y] = float(len(xs)) / span

    w_band = row_widths[int(0.30 * ch):max(int(0.30 * ch) + 2, int(0.54 * ch))]
    s_band = row_widths[int(0.66 * ch):max(int(0.66 * ch) + 2, int(0.90 * ch))]
    s_fill = row_fills[int(0.66 * ch):max(int(0.66 * ch) + 2, int(0.90 * ch))]
    if len(w_band) >= 4 and len(s_band) >= 4:
        waist_w = float(np.percentile(w_band[w_band > 0], 25)) if (w_band > 0).any() else 0.0
        skirt_w = float(np.percentile(s_band, 85))
        median_fill = float(np.median(s_fill))
        # A flared A-line dress widens >= 1.22x from waist to skirt and is solid fabric across the skirt
        if waist_w > 0.18 * cw and skirt_w >= 1.22 * waist_w and median_fill >= 0.86:
            return "dress"

    if float(ch) / float(cw) >= 1.48 and float(np.median(s_fill)) >= 0.80:
        return "dress"

    return current_slot


def load_garment_image_from_url(garment_image_url: str) -> Image.Image:
    """Resolve an exact H&M catalog path locally; remote images must be uploaded.

    The API backend downloads public product images and forwards their bytes.
    This service never makes a request to a caller-supplied URL, including when
    the local catalog image is missing.
    """
    url = (garment_image_url or "").strip()
    if not url:
        raise UploadInputError(422, "missing_garment_image", "Provide garment_image or garment_image_url")

    try:
        parsed = urlparse(url)
        valid_origin = (not parsed.scheme and not parsed.netloc) or (
            parsed.scheme in ("http", "https") and bool(parsed.hostname)
            and parsed.username is None and parsed.password is None
        )
        # Accessing port also rejects malformed authorities instead of raising 500.
        parsed.port
    except ValueError as exc:
        raise UploadInputError(422, "invalid_garment_url", "Invalid catalog image URL") from exc

    hm_match = re.fullmatch(r"/?v1/hm-images/([0-9]{6,12})\.jpg", parsed.path, flags=re.IGNORECASE)
    if not valid_origin or parsed.params or parsed.query or parsed.fragment or not hm_match:
        raise UploadInputError(422, "invalid_garment_url",
                               "Use a local /v1/hm-images/<article_id>.jpg catalog path or upload garment_image")
    if hm_match:
        local_path = resolve_hm_image_path(hm_match.group(1))
        if local_path is not None and local_path.is_file():
            with Image.open(local_path) as im:
                return im.convert("RGB")
    raise UploadInputError(422, "catalog_garment_not_found", "The requested local catalog image is unavailable")


def _torso_vertical_bounds(alpha: np.ndarray, slot: str) -> tuple[int, int]:
    """Shared source bounds for atlas rows and the measured waist UV coordinate."""
    h, w = alpha.shape
    mask = alpha > 95
    rows = np.flatnonzero(mask.any(axis=1))
    y_top = int(rows[0]) if len(rows) else 0
    center_rows = np.flatnonzero(mask[:, int(0.38 * w):max(int(0.38 * w) + 1, int(0.62 * w))].any(axis=1))
    if slot in ("upper", "dress") and len(center_rows) > 20:
        y_bottom = max(y_top + 24, int(np.percentile(center_rows, 99)) - max(2, int(0.012 * h)))
    else:
        y_bottom = int(rows[-1]) if len(rows) else h - 1
    return y_top, min(h - 1, y_bottom)


def _measure_dress_waist_v(g_rgba: np.ndarray) -> float:
    """Locate a waist/belt using silhouette narrowing and lateral horizontal edges.

    The returned coordinate uses exactly the atlas's vertical source bounds. A
    single source coordinate can therefore join the bodice and skirt without
    restarting the belt texture on a second overlapping surface.
    """
    alpha = g_rgba[:, :, 3]
    mask = alpha > 180
    h, w = mask.shape
    top, bottom = _torso_vertical_bounds(alpha, "dress")
    span = max(1, bottom - top)
    first, last = int(top + 0.27 * span), min(h, int(top + 0.62 * span))
    if last - first < 12:
        return 0.38
    smooth = cv2.GaussianBlur(g_rgba[:, :, :3].astype(np.float32), (0, 0), max(1.0, 0.003 * span))
    gray = cv2.cvtColor(smooth, cv2.COLOR_RGB2GRAY)
    grad = np.abs(cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)) / 8.0
    collar = _detect_collar_and_shoulders(alpha)
    shoulder_width = max(0.30 * w, collar["sh_rx"] - collar["sh_lx"])
    widths, edges, rows = [], [], []
    for y in range(first, last):
        # Follow the central connected bodice. Detached hanging sleeves must
        # not move the apparent narrowest waist down to their cuff height.
        row = cv2.morphologyEx(mask[y:y + 1].astype(np.uint8), cv2.MORPH_CLOSE,
                               np.ones((1, max(3, int(0.012 * w))), np.uint8))[0]
        seeds = np.flatnonzero(row[int(0.42 * w):int(0.58 * w)]) + int(0.42 * w)
        if not len(seeds):
            continue
        seed = int(seeds[np.argmin(np.abs(seeds - 0.5 * w))])
        breaks_left = np.flatnonzero(row[:seed] == 0)
        breaks_right = np.flatnonzero(row[seed + 1:] == 0)
        left = int(breaks_left[-1]) + 1 if len(breaks_left) else 0
        right = seed + int(breaks_right[0]) if len(breaks_right) else w - 1
        width = right - left
        if width < 0.18 * w:
            continue
        # Front closures and tie knots tend to occupy the center: score the two
        # lateral fabric bands where a belt produces a shared horizontal edge.
        body_width = min(width, 1.15 * shoulder_width)
        body_left = int(0.5 * (left + right - body_width))
        bands = [grad[y, body_left + int(a * body_width):body_left + int(b * body_width)]
                 for a, b in ((0.14, 0.36), (0.64, 0.86))]
        widths.append(float(body_width))
        edges.append(min(float(np.mean(band)) for band in bands))
        rows.append(y)
    if len(rows) < 12:
        return 0.38
    widths = _smooth_1d(np.asarray(widths, np.float32), 15)
    edges = _smooth_1d(np.asarray(edges, np.float32), max(3, int(0.025 * span) | 1))
    width_range = float(np.percentile(widths, 90) - np.percentile(widths, 10))
    edge_peak = float(np.max(edges))
    if width_range < 0.025 * w and (edge_peak < 0.15 or edge_peak < 1.45 * float(np.median(edges))):
        return 0.38
    narrow = np.clip((np.percentile(widths, 90) - widths) / max(0.04 * w, width_range), 0.0, 1.0)
    horizontal = np.clip(edges / max(0.15, edge_peak), 0.0, 1.0)
    score = 0.58 * narrow + 0.42 * horizontal
    best = int(np.argmax(score))
    nearby = (np.abs(np.asarray(rows) - rows[best]) < 0.022 * span) & (score >= score[best] - 0.08)
    waist_y = float(np.average(np.asarray(rows)[nearby], weights=score[nearby]))
    return round(float(np.clip((waist_y - top) / span, 0.27, 0.62)), 4)


def _sample_back_fabric(g_rgba: np.ndarray, slot: str, dom_rgb: np.ndarray, waist_v: float) -> np.ndarray:
    """Approximate the unseen back from clean fabric color and fine weave only.

    A single front photograph cannot reveal back closures or construction. Do
    not mirror front buttons, plackets, pockets or belts into this surface.
    """
    rgb = g_rgba[:, :, :3].astype(np.float32)
    opaque = g_rgba[:, :, 3] > 230
    h, w = opaque.shape
    top, bottom = _torso_vertical_bounds(g_rgba[:, :, 3], slot)
    span = max(1, bottom - top)
    patch_h, patch_w = max(8, min(64, int(0.08 * span))), max(8, min(64, int(0.08 * w)))
    best_patch, best_score = None, float("inf")
    for t in np.linspace(0.20, 0.88, 12):
        if slot == "dress" and abs(t - waist_v) < 0.11:
            continue
        cy = int(top + t * span)
        xs = np.flatnonzero(opaque[min(h - 1, cy)])
        if len(xs) < patch_w * 3:
            continue
        for u in (0.22, 0.32, 0.68, 0.78):
            cx = int(xs[0] + u * (xs[-1] - xs[0]))
            y0, x0 = max(0, cy - patch_h // 2), max(0, cx - patch_w // 2)
            patch = rgb[y0:y0 + patch_h, x0:x0 + patch_w]
            if patch.shape[:2] != (patch_h, patch_w) or not opaque[y0:y0 + patch_h, x0:x0 + patch_w].all():
                continue
            median = np.median(patch, axis=(0, 1))
            contrast = np.linalg.norm(patch - median, axis=2)
            score = float(np.percentile(contrast, 90) + 0.20 * np.linalg.norm(median - dom_rgb))
            if score < best_score:
                best_patch, best_score = patch, score
    if best_patch is None:
        return np.broadcast_to(dom_rgb, (ACTIVE_SIZE, ACTIVE_SIZE, 3)).copy()
    # Remove broad folds and construction details. Bounded high-frequency weave
    # carries material character without creating invented repeated decoration.
    base = 0.65 * np.median(best_patch, axis=(0, 1)) + 0.35 * dom_rgb
    weave = best_patch - cv2.GaussianBlur(best_patch, (0, 0), 1.5)
    weave = np.clip(weave, -7.0, 7.0)
    weave = np.concatenate([weave, weave[:, ::-1]], axis=1)
    weave = np.concatenate([weave, weave[::-1]], axis=0)
    reps = (int(np.ceil(ACTIVE_SIZE / weave.shape[0])), int(np.ceil(ACTIVE_SIZE / weave.shape[1])), 1)
    texture = np.tile(weave, reps)[:ACTIVE_SIZE, :ACTIVE_SIZE]
    return np.clip(base[None, None, :] + texture, 0.0, 255.0)


def _measure_sleeve_geometry(alpha: np.ndarray, slot: str) -> dict[str, Any]:
    """Measure the shoulder-connected sleeve cuff, excluding a dress's skirt.

    Both sleeve contours turn inward at their cuffs. The skirt may later cross
    the same x columns, so its lowest lateral pixel cannot measure arm length.
    """
    mask = alpha > 95
    h, w = mask.shape
    result = {"type": "sleeveless", "ratio": 0.06, "shoulder_y": 0.0, "cuff_y": 0.0}
    if int(mask.sum()) < 40:
        return result
    collar = _detect_collar_and_shoulders(alpha)
    left, right = collar["sh_lx"], collar["sh_rx"]
    shoulder_y = 0.5 * (collar["sh_ly"] + collar["sh_ry"])

    row_left = np.full(h, 0.5 * w, dtype=np.float32)
    row_right = row_left.copy()
    for y in range(h):
        xs = np.flatnonzero(mask[y])
        if len(xs) >= 4:
            row_left[y], row_right[y] = xs[0], xs[-1]

    # A tee has a smooth shoulder-to-sleeve outline: the steep outer contour
    # can be its sleeve tip. Its sustained lower torso sides locate the seams.
    if slot == "upper":
        band = slice(int(0.60 * h), max(int(0.60 * h) + 1, int(0.80 * h)))
        body_left, body_right = float(np.median(row_left[band])), float(np.median(row_right[band]))
        body_width = body_right - body_left
        upper_width = float(np.max((row_right - row_left)[:max(1, int(0.45 * h))]))
        if (body_width > 0.35 * w and upper_width > 1.28 * body_width
                and left < body_left - 0.04 * w and right > body_right + 0.04 * w):
            left, right = body_left, body_right
            ly = np.flatnonzero(mask[:, int(round(left))])
            ry = np.flatnonzero(mask[:, int(round(right))])
            if len(ly) and len(ry):
                shoulder_y = 0.5 * float(ly[0] + ry[0])

    shoulder_width = max(24.0, right - left)
    center = mask[:, int(0.40 * w):max(int(0.40 * w) + 1, int(0.60 * w))]
    torso_rows = np.flatnonzero(center.any(axis=1))
    torso_hem = float(torso_rows[-1]) if len(torso_rows) else float(h - 1)
    result.update(shoulder_y=shoulder_y, cuff_y=shoulder_y)
    smooth_left, smooth_right = _smooth_1d(row_left, 9), _smooth_1d(row_right, 9)
    start = max(0, int(shoulder_y + 0.16 * shoulder_width))
    # Sleeve cuffs lie above the lower skirt; the rounded dress hem is not a cuff.
    stop = min(h - 6, int(shoulder_y + min(2.4 * shoulder_width,
                                        0.70 * (torso_hem - shoulder_y))))
    best = None
    for fraction in (0.07, 0.13, 0.19):
        step = max(8, int(round(fraction * shoulder_width)))
        for y in range(start, max(start, stop - step)):
            post = y + step
            retreat_left = float(smooth_left[post] - smooth_left[y])
            retreat_right = float(smooth_right[y] - smooth_right[post])
            if (smooth_left[y] > left - 0.045 * shoulder_width
                    or smooth_right[y] < right + 0.045 * shoulder_width):
                continue
            if (retreat_left > 0.035 * w and retreat_right > 0.035 * w
                    and smooth_right[post] - smooth_left[post] >= 0.50 * shoulder_width):
                score = retreat_left + retreat_right
                if best is None or score > best[0]:
                    best = (score, float(y + 0.68 * step))

    cuff_y = best[1] if best is not None else None
    if cuff_y is None:
        # Hanging sleeves on a blouse or cropped top can end near or below its
        # central hem. Require that evidence; skirt pixels beyond shoulder
        # columns alone must not turn a sleeveless A-line dress into a
        # long-sleeve garment.
        left_rows = np.where(mask[:, :max(1, int(left))])[0]
        right_rows = np.where(mask[:, min(w - 1, int(right)):])[0]
        if len(left_rows) > 20 and len(right_rows) > 20:
            left_end = float(np.percentile(left_rows, 98))
            right_end = float(np.percentile(right_rows, 98))
            hem_margin = 0.015 * shoulder_width if slot == "upper" else 0.08 * shoulder_width
            if min(left_end, right_end) > torso_hem + hem_margin:
                cuff_y = 0.5 * (left_end + right_end)
            elif slot == "upper" and min(left_end, right_end) > torso_hem - 0.12 * shoulder_width:
                # For upper tops whose long sleeves end flush with the waist hem,
                # verify wide lateral sleeve coverage in the lower half of the top.
                low_y0 = int(shoulder_y + 0.50 * (torso_hem - shoulder_y))
                low_y1 = max(low_y0 + 4, int(shoulder_y + 0.90 * (torso_hem - shoulder_y)))
                low_span = float(np.median(smooth_right[low_y0:low_y1] - smooth_left[low_y0:low_y1]))
                if low_span >= 1.12 * shoulder_width:
                    cuff_y = 0.5 * (left_end + right_end)
            elif slot == "upper" and min(left_end, right_end) >= shoulder_y + 0.85 * shoulder_width:
                # For flared/peplum/tunic long-sleeve shirts where sleeves hang straight down
                # alongside the torso and end above the curved lower hem.
                mid_y0 = int(shoulder_y + 0.22 * (torso_hem - shoulder_y))
                mid_y1 = max(mid_y0 + 4, int(shoulder_y + 0.72 * (torso_hem - shoulder_y)))
                mid_span = float(np.median(smooth_right[mid_y0:mid_y1] - smooth_left[mid_y0:mid_y1]))
                if mid_span >= 1.08 * shoulder_width:
                    cuff_y = 0.5 * (left_end + right_end)
    if cuff_y is None:
        return result

    drop = (cuff_y - shoulder_y) / shoulder_width
    if drop >= 1.12:
        kind, ratio = "long", 1.0
    elif drop >= 0.72:
        kind, ratio = "three_quarter", 0.72
    elif drop >= 0.18:
        kind, ratio = "short", 0.34
    else:
        kind, ratio = "sleeveless", 0.06
    return {"type": kind, "ratio": ratio, "shoulder_y": shoulder_y, "cuff_y": cuff_y}


class TryOn3DService:
    """Pre-trained RMBG-1.4 + SegFormer-B2 + FashionNet 360-degree 3D Avatar PBR Texture Mapper."""

    MODEL_SCHEMA = "pretrained_3d_avatar_pbr_mapper"
    _sessions: dict[Path, tuple[Any, str]] = {}
    _session_lock = Lock()
    _generation_lock = Lock()
    _MEM_CACHE_LIMIT = 8

    def __init__(self, cache_dir: Path | None = None) -> None:
        self.rmbg_onnx_path = ROOT / "weights" / "rmbg_1_4.onnx"
        self.segformer_onnx_path = ROOT / "weights" / "segformer_b2_clothes.onnx"
        self.fashionnet_ckpt_path = ROOT / "models" / "fashionnet.pt"
        self.avatar_glb_path = ROOT.parent / "frontend" / "public" / "models" / "stylized_female_avatar.glb"
        self.cache_dir = cache_dir or (ROOT / "uploads" / "tryon_3d_cache")

        self._mem_cache: dict[str, dict[str, Any]] = {}

    def _create_ort_session(self, onnx_path: Path) -> Any | None:
        if not onnx_path.is_file():
            return None
        try:
            import onnxruntime as ort
            opts = ort.SessionOptions()
            opts.intra_op_num_threads = min(8, max(2, os.cpu_count() or 4))
            opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            # Release large temporary inference buffers between the two models.
            opts.enable_cpu_mem_arena = False
            return ort.InferenceSession(str(onnx_path), sess_options=opts, providers=["CPUExecutionProvider"])
        except Exception as exc:
            logger.warning("Could not load ONNX session %s: %s", onnx_path.name, exc)
            return None

    def _get_session(self, path: Path) -> tuple[Any, str] | None:
        # Publish the session and its input name together. Failed loads can be retried.
        with self._session_lock:
            if path not in self._sessions:
                session = self._create_ort_session(path)
                if session is None:
                    return None
                self._sessions[path] = (session, session.get_inputs()[0].name)
            return self._sessions[path]

    def _run_rmbg(self, rgb_np: np.ndarray) -> np.ndarray | None:
        pair = self._get_session(self.rmbg_onnx_path)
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

    def segment_clothing(self, rgb_np: np.ndarray) -> np.ndarray | None:
        pair = self._get_session(self.segformer_onnx_path)
        if pair is None:
            return None
        sess, in_name = pair
        h, w = rgb_np.shape[:2]
        inp = cv2.resize(rgb_np, (512, 512), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0
        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
        inp = ((inp - mean) / std).transpose(2, 0, 1)[None, ...]
        logits = sess.run(None, {in_name: inp})[0][0]
        # Compare resized scores one class at a time. Strict comparison keeps
        # the first class on ties, matching argmax over a full-resolution stack.
        best = cv2.resize(logits[0], (w, h), interpolation=cv2.INTER_LINEAR)
        candidate = np.empty_like(best)
        wins = np.empty((h, w), dtype=bool)
        labels = np.zeros((h, w), dtype=np.uint8)
        for class_id in range(1, logits.shape[0]):
            cv2.resize(logits[class_id], (w, h), dst=candidate, interpolation=cv2.INTER_LINEAR)
            np.greater(candidate, best, out=wins)
            np.copyto(best, candidate, where=wins)
            np.copyto(labels, np.uint8(class_id), where=wins)
        return labels

    def status(self) -> dict[str, Any]:
        has_rmbg = self.rmbg_onnx_path.is_file()
        has_segformer = self.segformer_onnx_path.is_file()
        has_fashionnet = self.fashionnet_ckpt_path.is_file()
        has_avatar_glb = self.avatar_glb_path.is_file()
        blockers: list[str] = []
        if not has_rmbg and not has_segformer:
            blockers.append("segmentation_weights_missing")
        return {
            "available": len(blockers) == 0,
            "status": "ready" if len(blockers) == 0 else "blocked",
            "model_id": self.MODEL_SCHEMA,
            "model_version": "RMBG-1.4 + SegFormer-B2 + FashionNet 360° Stylized Avatar PBR",
            "avatar_asset": "/models/stylized_female_avatar.glb",
            "avatar_glb_ready": has_avatar_glb,
            "pretrained_components": {
                "rmbg_1_4_ready": has_rmbg,
                "segformer_b2_ready": has_segformer,
                "fashionnet_ready": has_fashionnet,
            },
            "supported_categories": ["upper", "lower", "dress"],
            "supported_body_shapes": list(BODY_SHAPE_MORPHS.keys()),
            "uv_layout": UV_LAYOUT,
            "blockers": blockers,
            "warnings": [
                "Sử dụng 100% mô hình nhân vật 3D Ready Player Me có sẵn kết hợp AI tách nền BRIA RMBG-1.4, SegFormer-B2 và FashionNet để ánh xạ chất liệu PBR 360°.",
            ],
        }

    def _extract_clean_garment_rgba(
        self,
        g_rgb: np.ndarray,
        slot: str,
    ) -> tuple[np.ndarray, dict[str, Any]]:
        """Segment garment RGBA cleanly and detect collar tag / keyhole geometry."""
        h, w = g_rgb.shape[:2]
        g_seg = self.segment_clothing(g_rgb)
        has_model = bool(
            g_seg is not None
            and int(np.isin(g_seg, [2, 11, 12, 13, 14, 15]).sum()) > int(0.018 * h * w)
        )

        b = max(6, int(round(0.04 * min(h, w))))
        lab = cv2.cvtColor(g_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
        b_lab = np.concatenate(
            [
                lab[:b, :, :].reshape(-1, 3),
                lab[-b:, :, :].reshape(-1, 3),
                lab[:, :b, :].reshape(-1, 3),
                lab[:, -b:, :].reshape(-1, 3),
            ],
            axis=0,
        )
        med_bg_lab = np.median(b_lab, axis=0)
        std_bg_lab = np.maximum(np.std(b_lab, axis=0), np.array([2.2, 1.5, 1.5], dtype=np.float32))
        diff_bg = np.sqrt(np.sum(((lab - med_bg_lab) / std_bg_lab) ** 2, axis=2))
        gray = cv2.cvtColor(g_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
        local_std = np.sqrt(np.maximum(0.0, cv2.blur(gray * gray, (7, 7)) - cv2.blur(gray, (7, 7)) ** 2))
        med_bg_gray = float(np.median(cv2.cvtColor(g_rgb[:b, :, :], cv2.COLOR_RGB2GRAY)))

        rmbg_a = self._run_rmbg(g_rgb)
        if rmbg_a is not None and float((rmbg_a > 0.35).sum()) > 0.025 * h * w:
            alpha_clean = np.clip((rmbg_a - 0.28) / 0.66, 0.0, 1.0)
            alpha_u8 = (alpha_clean * 255.0).astype(np.uint8)
        else:
            fg_seed = ((diff_bg > 4.2) | (local_std > 4.6)).astype(np.uint8) * 255
            fg_seed[:4, :] = 0
            fg_seed[-4:, :] = 0
            fg_seed[:, :4] = 0
            fg_seed[:, -4:] = 0
            alpha_u8 = cv2.morphologyEx(
                fg_seed, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
            )

        if has_model and g_seg is not None:
            slot_cls = [4, 7] if slot == "upper" else ([5, 6, 8] if slot == "lower" else [4, 5, 6, 7, 8])
            cloth_m = np.isin(g_seg, slot_cls).astype(np.uint8) * 255
            if (cloth_m > 0).sum() > int(0.04 * h * w):
                cloth_dil = cv2.dilate(cloth_m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
                alpha_u8 = cv2.bitwise_and(alpha_u8, cloth_dil)
                non_cloth = np.isin(g_seg, [1, 2, 3, 9, 10, 11, 12, 13, 14, 15]).astype(np.uint8) * 255
                alpha_u8[cv2.dilate(non_cloth, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))) > 0] = 0
        else:
            # Preserve genuine interior lace eyelets / keyhole tie-slits where studio bg clearly shows through,
            # while healing pinholes inside opaque dark/colored fabric!
            solid_seed = (alpha_u8 >= 110).astype(np.uint8) * 255
            solid_closed = cv2.morphologyEx(
                solid_seed, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
            )
            cnts, _ = cv2.findContours(solid_closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            outer_hull = np.zeros((h, w), dtype=np.uint8)
            for c in cnts:
                if cv2.contourArea(c) > 0.02 * h * w:
                    cv2.drawContours(outer_hull, [c], -1, 255, -1)
            definitely_fabric = (outer_hull > 0) & (diff_bg > 5.5)
            alpha_u8[definitely_fabric] = np.maximum(alpha_u8[definitely_fabric], 255)

        fg_pixels_gray = gray[alpha_u8 > 210]
        if len(fg_pixels_gray) > 200:
            med_fg_gray = float(np.median(fg_pixels_gray))
            if med_bg_gray - med_fg_gray > 75.0:
                shadow_thresh = med_fg_gray + 0.38 * (med_bg_gray - med_fg_gray)
                is_shadow = (gray > shadow_thresh) & (local_std < 11.0)
                alpha_u8[is_shadow] = 0

        bin_m = (alpha_u8 >= 95).astype(np.uint8) * 255
        num_l, lbls, stats, _ = cv2.connectedComponentsWithStats(bin_m)
        if num_l > 1:
            keep_m = np.zeros_like(bin_m)
            max_a = max(stats[i, cv2.CC_STAT_AREA] for i in range(1, num_l))
            for i in range(1, num_l):
                if stats[i, cv2.CC_STAT_AREA] >= 0.08 * max_a:
                    keep_m[lbls == i] = 255
            alpha_u8 = cv2.bitwise_and(
                alpha_u8, cv2.dilate(keep_m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
            )

        ys, xs = np.where(alpha_u8 > 32)
        if len(ys) < 30:
            fallback_a = np.full((h, w), 255, dtype=np.uint8)
            return np.dstack([g_rgb, fallback_a]), {"tag_detected": False, "has_open_slit": False}

        gy0, gy1, gx0, gx1 = int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())
        c_rgb = g_rgb[gy0:gy1 + 1, gx0:gx1 + 1].copy()
        c_a = alpha_u8[gy0:gy1 + 1, gx0:gx1 + 1].copy()
        ch, cw = c_rgb.shape[:2]

        tag_detected = False
        has_open_slit = False
        v_apex_rel = 0.0

        # Detect sewn-in back-neck brand tags on flat-lay tops/dresses & remove tag cleanly
        if slot in ("upper", "dress") and not has_model:
            zx0, zx1 = int(0.40 * cw), int(0.60 * cw)
            zy0, zy1 = int(0.005 * ch), int(0.15 * ch)
            zone_a = c_a[zy0:zy1, zx0:zx1]

            ring_mask = np.zeros((ch, cw), dtype=bool)
            ring_mask[int(0.02 * ch):int(0.16 * ch), int(0.30 * cw):int(0.40 * cw)] = True
            ring_mask[int(0.02 * ch):int(0.16 * ch), int(0.60 * cw):int(0.70 * cw)] = True
            ring_mask &= (c_a > 200)

            if ring_mask.sum() > 40 and (zone_a > 180).sum() > 30:
                c_lab = cv2.cvtColor(c_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
                med_collar_lab = np.median(c_lab[ring_mask], axis=0)
                z_lab = c_lab[zy0:zy1, zx0:zx1]
                tag_diff = np.sqrt(np.sum((z_lab - med_collar_lab) ** 2, axis=2))
                tag_cand = ((tag_diff > 22.0) & (zone_a > 160)).astype(np.uint8) * 255
                tag_cand = cv2.morphologyEx(tag_cand, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))

                tn, _, tstats, tcent = cv2.connectedComponentsWithStats(tag_cand)
                garment_area = float((c_a > 127).sum())
                found_tag = None
                for tid in range(1, tn):
                    tx, ty, tw, th_box, tarea = tstats[tid]
                    if 0.00025 * garment_area <= tarea <= 0.025 * garment_area and tw < 0.72 * (zx1 - zx0):
                        if tx > 2 and (tx + tw) < (zx1 - zx0 - 2):
                            found_tag = (zx0 + tx, zy0 + ty, tw, th_box, zx0 + tcent[tid][0])
                            break

                if found_tag is not None:
                    tag_detected = True
                    _, ty, tw, th_box, tcx = found_tag
                    below_strip = c_a[
                        min(ch - 1, ty + th_box):min(ch, int(0.26 * ch)),
                        max(0, int(tcx - 0.045 * cw)):min(cw, int(tcx + 0.045 * cw)),
                    ]
                    has_open_slit = bool(below_strip.size > 0 and (below_strip < 150).mean() > 0.055)

                    neck_cut = np.zeros((ch, cw), dtype=np.uint8)
                    if has_open_slit:
                        # Ruffled tie-neck keyhole blouse (e.g. Daniela): trim ONLY the white brand tag above tie strings!
                        top_half_w = max(tw * 0.95, 0.065 * cw)
                        pts = np.array(
                            [
                                [int(round(tcx - top_half_w)), 0],
                                [int(round(tcx + top_half_w)), 0],
                                [int(round(tcx + tw * 0.58)), int(round(ty + th_box + 0.012 * ch))],
                                [int(round(tcx - tw * 0.58)), int(round(ty + th_box + 0.012 * ch))],
                            ],
                            dtype=np.int32,
                        )
                        cv2.fillConvexPoly(neck_cut, pts, 255)
                    else:
                        # Shirt-collar V-neck placket (e.g. Teis dress): open clean V-neck wedge!
                        v_top_hw = min(0.064 * cw, max(tw * 1.25, 0.052 * cw))
                        v_apex_y = int(
                            round(
                                min(
                                    0.175 * ch if slot == "dress" else 0.195 * ch,
                                    max(ty + th_box + 0.085 * ch, 0.158 * ch),
                                )
                            )
                        )
                        v_apex_rel = float(v_apex_y) / float(ch)
                        pts = np.array(
                            [
                                [int(round(tcx - v_top_hw)), 0],
                                [int(round(tcx + v_top_hw)), 0],
                                [int(round(tcx)), v_apex_y],
                            ],
                            dtype=np.int32,
                        )
                        cv2.fillConvexPoly(neck_cut, pts, 255)

                    neck_cut_soft = cv2.GaussianBlur(neck_cut, (5, 5), 0).astype(np.float32) / 255.0
                    c_a = (c_a.astype(np.float32) * (1.0 - neck_cut_soft)).astype(np.uint8)

        c_a = cv2.GaussianBlur(cv2.erode(c_a, np.ones((2, 2), np.uint8)), (3, 3), 0)
        rgba = _decontaminate_rgba_edges(c_rgb, c_a)
        meta = {
            "tag_detected": tag_detected,
            "has_open_slit": has_open_slit,
            "v_apex_rel": v_apex_rel,
            "has_model": has_model,
        }
        return rgba, meta

    @staticmethod
    def _extract_palette(g_rgba: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        fg = g_rgba[:, :, :3][g_rgba[:, :, 3] > 180]
        if len(fg) < 50:
            c = np.array([210.0, 210.0, 215.0], dtype=np.float32)
            return c, c * 0.85
        sample = fg[:: max(1, len(fg) // 4000)].astype(np.float32)
        dom = np.median(sample, axis=0)
        dists = np.linalg.norm(sample - dom[None, :], axis=1)
        far = sample[dists > np.percentile(dists, 72)]
        sec = np.median(far, axis=0) if len(far) > 20 else np.clip(dom * 0.82, 0.0, 255.0)
        return dom, sec

    @staticmethod
    def _analyze_structural_params(
        g_rgba: np.ndarray,
        slot: str,
        garment_name: str,
        fnet_attrs: dict[str, str],
        seg_meta: dict[str, Any],
    ) -> dict[str, Any]:
        ch, cw = g_rgba.shape[:2]
        mask = g_rgba[:, :, 3] > 95
        aspect_hw = float(ch) / max(1.0, float(cw))
        name_low = (garment_name or "").lower()
        pattern_low = (fnet_attrs.get("pattern") or "").lower()
        type_low = (fnet_attrs.get("type") or "").lower()

        # 1. Neckline classification
        neckline_type = "round"
        neckline_depth = 0.08
        if slot in ("upper", "dress"):
            if seg_meta.get("tag_detected") and not seg_meta.get("has_open_slit"):
                neckline_type = "v_neck"
                neckline_depth = float(max(0.16, seg_meta.get("v_apex_rel", 0.17)))
            elif seg_meta.get("has_open_slit"):
                neckline_type = "high"
                neckline_depth = 0.04
            else:
                # Measure top foreground profile across collar peaks vs center
                def col_top(x0_f: float, x1_f: float) -> float:
                    sub = mask[:, max(0, int(x0_f * cw)):min(cw, int(x1_f * cw))]
                    ys_col = np.where(sub.any(axis=1))[0]
                    return float(ys_col[0]) / float(ch) if len(ys_col) else 0.15

                y_l = col_top(0.35, 0.42)
                y_c = col_top(0.47, 0.53)
                y_r = col_top(0.58, 0.65)
                dip = y_c - 0.5 * (y_l + y_r)
                top_band_fill = float(mask[:max(2, int(0.15 * ch)), :].mean())
                is_strappy_scoop = top_band_fill < 0.26 and y_c >= 0.12 and min(y_l, y_r) <= 0.06
                if is_strappy_scoop and "v-neck" not in name_low and "v neck" not in name_low:
                    neckline_type = "round"
                    neckline_depth = float(np.clip(y_c * 1.05, 0.14, 0.21))
                elif "v-neck" in name_low or "v neck" in name_low or "cổ v" in name_low or dip >= 0.085:
                    neckline_type = "v_neck"
                    neckline_depth = float(np.clip(max(0.15, y_c), 0.13, 0.24))
                elif dip <= 0.022 or y_c <= 0.032 or "mock" in name_low or "kiara" in name_low or "lace" in pattern_low:
                    neckline_type = "high"
                    neckline_depth = 0.03
                else:
                    neckline_type = "round"
                    neckline_depth = float(np.clip(max(0.08, dip + 0.05), 0.07, 0.14))

        # 2. Sleeve cuffs are measured relative to shoulder width, never dress length.
        sleeve_type, sleeve_ratio = "long", 1.0
        if slot in ("upper", "dress"):
            sleeves = _measure_sleeve_geometry(g_rgba[:, :, 3], slot)
            sleeve_type, sleeve_ratio = sleeves["type"], sleeves["ratio"]
            fnet_sleeve = (fnet_attrs.get("sleeve") or "").strip().lower()
            is_explicit_sleeveless = any(
                term in name_low for term in ("sleeveless", "hai dây", "ba lỗ", "sát nách", "cúp ngực", "tank", "camisole")
            )
            if is_explicit_sleeveless:
                sleeve_type, sleeve_ratio = "sleeveless", 0.05
            elif any(
                term in name_low
                for term in ("long sleeve", "long-sleeve", "dài tay", "tay dài", "hoodie", "sweater", "cardigan", "blazer", "jacket", "coat", "áo khoác", "áo len", "giữ nhiệt")
            ):
                if sleeve_type == "sleeveless":
                    sleeve_type, sleeve_ratio = "long", 1.0
            elif any(term in name_low for term in ("short sleeve", "short-sleeve", "ngắn tay", "tay ngắn", "t-shirt", "tee", "áo thun")):
                if sleeve_type == "sleeveless":
                    sleeve_type, sleeve_ratio = "short", 0.34
            elif sleeve_type == "sleeveless" and slot == "upper":
                # Fallback to FashionNet sleeve prediction when hanging sleeves blend into a flared/peplum hem
                if "long" in fnet_sleeve:
                    sleeve_type, sleeve_ratio = "long", 1.0
                elif "three" in fnet_sleeve or "3/4" in fnet_sleeve:
                    sleeve_type, sleeve_ratio = "three_quarter", 0.72
                elif "short" in fnet_sleeve:
                    sleeve_type, sleeve_ratio = "short", 0.34

        # 3. Hem style & garment length ratio
        lower_is_skirt = any(kw in name_low for kw in SKIRT_KEYWORDS) or ("skirt" in type_low)
        if slot == "dress":
            if "maxi" in name_low or "gown" in name_low or "dài chấm gót" in name_low:
                length_ratio = 0.88
                hem_style = "maxi_dress"
            elif "mini" in name_low or aspect_hw <= 1.38:
                length_ratio = 0.58
                hem_style = "mini_dress"
            else:
                length_ratio = 0.78
                hem_style = "tiered_midi_dress"
            garment_subtype = "shirt_dress" if neckline_type == "v_neck" else "midi_dress"
        elif slot == "upper":
            # Measure center bodice length relative to width
            c_col = np.where(mask[:, int(0.46 * cw):int(0.54 * cw)].any(axis=1))[0]
            c_span = (float(c_col[-1] - c_col[0]) / float(ch)) if len(c_col) > 10 else 0.88
            if "crop" in name_low or c_span < 0.72:
                length_ratio = 0.42
                hem_style = "cropped_top"
            elif "lace" in pattern_low or "kiara" in name_low or c_span < 0.86:
                length_ratio = 0.50
                hem_style = "waist_ruffle"
            else:
                length_ratio = 0.58
                hem_style = "peplum_blouse"
            garment_subtype = "lace_blouse" if "lace" in pattern_low else "blouse"
        else:
            if lower_is_skirt:
                length_ratio = 0.72 if aspect_hw >= 1.15 else 0.54
                hem_style = "a_line_skirt"
                garment_subtype = "skirt"
            elif "short" in name_low or aspect_hw < 0.92:
                length_ratio = 0.44
                hem_style = "tailored_shorts"
                garment_subtype = "shorts"
            else:
                length_ratio = 0.95
                hem_style = "tailored_pants"
                garment_subtype = "trousers"

        # 4. PBR Material parameters guided by FashionNet pattern
        if "lace" in pattern_low or "kiara" in name_low:
            fabric_roughness = 0.76
            normal_strength = 1.45
        elif "denim" in pattern_low or "jeans" in name_low:
            fabric_roughness = 0.80
            normal_strength = 1.20
        elif slot == "dress":
            fabric_roughness = 0.66
            normal_strength = 1.15
        else:
            fabric_roughness = 0.70
            normal_strength = 0.95

        return {
            "garment_subtype": garment_subtype,
            "sleeve_type": sleeve_type,
            "sleeve_length_ratio": round(sleeve_ratio, 3),
            "neckline_type": neckline_type,
            "neckline_depth": round(neckline_depth, 3),
            "length_ratio": round(length_ratio, 3),
            "hem_style": hem_style,
            "lower_is_skirt": bool(lower_is_skirt),
            "fabric_roughness": fabric_roughness,
            "normal_strength": normal_strength,
            "waist_v": _measure_dress_waist_v(g_rgba) if slot == "dress" else 0.38,
        }

    @staticmethod
    def _unwrap_torso_and_sleeve_strips(
        g_rgba: np.ndarray,
        slot: str,
        params: dict[str, Any],
        dom_rgb: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Build 464x464 RGB tiles + skin-zone mask for Q0 (Front), Q1 (Back), and Q2 (Sleeve 360).

        Every row of the central bodice/skirt is resampled seam-to-seam across [0..ACTIVE_SIZE-1]
        so ZERO background corners ever appear on the 3D mesh!
        """
        ch, cw = g_rgba.shape[:2]
        rgb = g_rgba[:, :, :3].astype(np.float32)
        alpha_f = g_rgba[:, :, 3].astype(np.float32) / 255.0
        mask = alpha_f > 0.36

        # Composite interior semi-transparent lace/keyhole openings over warm shaded avatar skin!
        skin_underlay = AVATAR_SKIN_RGB[None, None, :] * 0.95
        comp_over_skin = rgb * alpha_f[:, :, None] + skin_underlay * (1.0 - alpha_f[:, :, None])
        comp_over_fabric = rgb * alpha_f[:, :, None] + dom_rgb[None, None, :] * (1.0 - alpha_f[:, :, None])

        cx = int(round(0.5 * cw))
        # Match the measured waist coordinate to the same atlas source rows.
        ys_all = np.where(mask.any(axis=1))[0]
        y_top, y_torso_bot = _torso_vertical_bounds(g_rgba[:, :, 3], slot)
        span_h = max(16, y_torso_bot - y_top)

        # Build interior silhouette mask so eyelet/keyhole skin peek ONLY happens strictly inside the garment!
        closed_hull = cv2.morphologyEx(
            (alpha_f > 0.35).astype(np.uint8) * 255,
            cv2.MORPH_CLOSE,
            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25)),
        )
        interior_eroded = cv2.erode(
            closed_hull, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
        ) > 0
        # Outside the garment silhouette, nearest opaque fabric RGB is propagated outward (zero background/skin bleed!)
        outside_mask = (alpha_f < 0.75).astype(np.uint8) * 255
        solid_fabric_rgb = cv2.inpaint(
            g_rgba[:, :, :3], outside_mask, 7, cv2.INPAINT_TELEA
        ).astype(np.float32)
        comp_interior_lace = np.where(
            interior_eroded[:, :, None],
            comp_over_skin,
            solid_fabric_rgb * np.clip(alpha_f[:, :, None] + 0.35, 0.0, 1.0)
            + dom_rgb[None, None, :] * (1.0 - np.clip(alpha_f[:, :, None] + 0.35, 0.0, 1.0)),
        )

        # Measure shoulder width around y = y_top + 0.09 * span_h
        sh_row_0 = min(ch - 1, y_top + int(0.06 * span_h))
        sh_row_1 = min(ch, max(sh_row_0 + 2, y_top + int(0.14 * span_h)))
        sh_xs = np.where(mask[sh_row_0:sh_row_1, :])[1]
        sh_half_w = 0.5 * float(sh_xs.max() - sh_xs.min()) if len(sh_xs) > 10 else 0.28 * cw
        sh_half_w = float(np.clip(sh_half_w, 0.20 * cw, 0.35 * cw))

        front_tile = np.zeros((ACTIVE_SIZE, ACTIVE_SIZE, 3), dtype=np.float32)
        front_skin_mask = np.zeros((ACTIVE_SIZE, ACTIVE_SIZE), dtype=np.float32)

        torso_left_bounds = np.zeros(ch, dtype=np.int32)
        torso_right_bounds = np.zeros(ch, dtype=np.int32)

        for r in range(ACTIVE_SIZE):
            t = float(r) / float(ACTIVE_SIZE - 1)
            src_y = int(np.clip(round(y_top + t * span_h), 0, ch - 1))
            row_m = mask[src_y]

            if slot in ("upper", "dress"):
                if slot == "dress":
                    if t < 0.54:
                        max_hw = sh_half_w * (0.90 + 0.08 * (t / 0.54))
                    else:
                        skirt_t = (t - 0.54) / 0.46
                        max_hw = sh_half_w * (0.98 + 0.46 * skirt_t)
                else:
                    if t < 0.22:
                        max_hw = sh_half_w * (0.84 + 0.12 * (t / 0.22))
                    else:
                        max_hw = sh_half_w * (0.96 + 0.12 * ((t - 0.22) / 0.78))

                lim_l = max(0, int(round(cx - max_hw)))
                lim_r = min(cw - 1, int(round(cx + max_hw)))
                seed_l = max(lim_l, int(round(cx - 0.08 * cw)))
                seed_r = min(lim_r, int(round(cx + 0.08 * cw)))

                xl = seed_l
                gap_run = 0
                for x in range(seed_l, lim_l - 1, -1):
                    if row_m[x]:
                        xl = x
                        gap_run = 0
                    else:
                        gap_run += 1
                        if gap_run >= max(3, int(0.011 * cw)) and t > 0.14:
                            break

                xr = seed_r
                gap_run = 0
                for x in range(seed_r, lim_r + 1):
                    if row_m[x]:
                        xr = x
                        gap_run = 0
                    else:
                        gap_run += 1
                        if gap_run >= max(3, int(0.011 * cw)) and t > 0.14:
                            break

                # Trim 3px inward from detected side boundaries to reject background edge anti-aliasing
                half_span = max(0.5 * (xr - xl) - 3.0, 0.62 * sh_half_w)
                half_span = min(half_span, max_hw)
                x0 = max(0, int(round(cx - half_span)))
                x1 = min(cw - 1, int(round(cx + half_span)))
            else:
                xs_r = np.where(row_m)[0]
                if len(xs_r) >= 8:
                    x0, x1 = int(xs_r[0]) + 2, max(int(xs_r[0]) + 6, int(xs_r[-1]) - 2)
                else:
                    x0, x1 = max(0, int(0.22 * cw)), min(cw - 1, int(0.78 * cw))

            torso_left_bounds[src_y] = x0
            torso_right_bounds[src_y] = x1

            u_grid = np.linspace(float(x0), float(x1), ACTIVE_SIZE, dtype=np.float32)
            xi = np.clip(np.round(u_grid).astype(np.int32), 0, cw - 1)
            center_rel = np.abs(np.linspace(-1.0, 1.0, ACTIVE_SIZE, dtype=np.float32))
            is_keyhole_zone = (t < 0.28) & (center_rel < 0.20) & (slot in ("upper", "dress"))

            row_lace = comp_interior_lace[src_y, xi]
            row_keyhole = comp_over_skin[src_y, xi]
            front_tile[r] = np.where(is_keyhole_zone[:, None], row_keyhole, row_lace)
            front_skin_mask[r] = np.where(is_keyhole_zone & (alpha_f[src_y, xi] < 0.25), 1.0, 0.0)

        # Smooth horizontal bounds & apply explicit crisp V-neck / round-neck skin collar when detected
        neckline_type = params["neckline_type"]
        neckline_depth = float(params["neckline_depth"])
        if slot in ("upper", "dress") and neckline_type in ("v_neck", "round"):
            yy, xx = np.meshgrid(
                np.linspace(0.0, 1.0, ACTIVE_SIZE, dtype=np.float32),
                np.linspace(-1.0, 1.0, ACTIVE_SIZE, dtype=np.float32),
                indexing="ij",
            )
            if neckline_type == "v_neck":
                depth = float(np.clip(neckline_depth * 1.15, 0.16, 0.26))
                # Crisp tailored V-neck tapering from +-0.23 at collar rim to 0.0 at V-apex
                v_hw = 0.235 * np.maximum(0.0, 1.0 - yy / depth)
                dist = v_hw - np.abs(xx)
            else:
                depth = float(np.clip(neckline_depth * 1.05, 0.09, 0.22))
                w_rad = 0.33 if depth >= 0.15 else 0.27
                rad = 1.0 - ((xx / w_rad) ** 2 + (yy / depth) ** 2)
                dist = rad * 0.08

            skin_w = np.clip(dist / 0.016, 0.0, 1.0) * (yy <= depth + 0.02).astype(np.float32)
            # Subtle 3D lapel shadow right along the fabric border outside V-cutout
            lapel_rim = np.exp(-((np.abs(dist) / 0.026) ** 2)) * (dist < 0).astype(np.float32) * (yy <= depth + 0.02)
            front_tile = front_tile * (1.0 - 0.18 * lapel_rim[:, :, None])

            # Shaded clavicle/neck skin inside V-opening matching Wolf3D_Head neck boundary seamlessly
            clavicle_shade = 1.01 - 0.07 * (xx ** 2) - 0.05 * (yy / max(0.1, depth))
            skin_patch = np.clip(AVATAR_SKIN_RGB[None, None, :] * clavicle_shade[:, :, None], 0.0, 255.0)
            # Soft contact shadow just inside the lapel edge on skin
            inner_shadow = 1.0 - 0.14 * np.exp(-((np.maximum(0.0, dist) / 0.022) ** 2)) * (skin_w > 0.05)
            skin_patch *= inner_shadow[:, :, None]

            front_tile = front_tile * (1.0 - skin_w[:, :, None]) + skin_patch * skin_w[:, :, None]
            front_skin_mask = np.maximum(front_skin_mask, skin_w)

        # The unseen rear is a neutral sampled-fabric approximation, never a
        # repeated front photograph containing duplicated belts or buttons.
        back_tile = _sample_back_fabric(g_rgba, slot, dom_rgb, float(params.get("waist_v", 0.38)))

        # Blend front lateral edges into the clean rear fabric. Copying the front
        # back into Q1 would reintroduce closure/belt details at the side seam.
        blend_w = max(12, int(0.08 * ACTIVE_SIZE))
        ramp = np.linspace(1.0, 0.0, blend_w, dtype=np.float32)[None, :, None]
        front_tile[:, :blend_w] = (1.0 - ramp) * front_tile[:, :blend_w] + ramp * back_tile[:, :blend_w]
        reverse_ramp = ramp[:, ::-1, :]
        front_tile[:, -blend_w:] = (1.0 - reverse_ramp) * front_tile[:, -blend_w:] + reverse_ramp * back_tile[:, -blend_w:]

        # Build Q2 (Sleeve 360 cylindrical tile): vertical v = shoulder (0) -> wrist (1), horizontal u = 360 around arm
        sleeve_tile = np.zeros((ACTIVE_SIZE, ACTIVE_SIZE, 3), dtype=np.float32)
        sleeve_skin_mask = np.zeros((ACTIVE_SIZE, ACTIVE_SIZE), dtype=np.float32)

        if slot in ("upper", "dress"):
            sleeve_ratio = float(params["sleeve_length_ratio"])
            # Extract clean contiguous opaque sleeve run outside torso bounds (zero air-gap streaks!)
            solid_sleeve_m = alpha_f > 0.78
            outer_limit_y = int(ys_all[-1]) if len(ys_all) else ch - 1
            max_sl_y = min(outer_limit_y, int(round(y_top + (0.54 * (outer_limit_y - y_top) if slot == "dress" else 0.96 * (outer_limit_y - y_top)))))
            sl_y0 = min(ch - 2, y_top + int(0.10 * span_h))
            measured_sleeves = _measure_sleeve_geometry(g_rgba[:, :, 3], slot)
            if measured_sleeves["type"] != "sleeveless":
                sl_y0 = max(y_top, int(round(measured_sleeves["shoulder_y"])))
                max_sl_y = int(round(measured_sleeves["cuff_y"]))
            sl_y1 = max(sl_y0 + 8, min(ch - 1, max_sl_y))

            def longest_true_run(bool_1d: np.ndarray, offset: int = 0) -> tuple[int, int] | None:
                if not bool_1d.any():
                    return None
                padded = np.concatenate([[False], bool_1d, [False]])
                starts = np.where(padded[1:] & ~padded[:-1])[0]
                ends = np.where(~padded[1:] & padded[:-1])[0] - 1
                lengths = ends - starts + 1
                best = int(np.argmax(lengths))
                if lengths[best] < 12:
                    return None
                return int(starts[best] + offset), int(ends[best] + offset)

            sl_rows: list[np.ndarray] = []
            default_tl = max(4, int(round(cx - 0.90 * sh_half_w)))
            default_tr = min(cw - 4, int(round(cx + 0.90 * sh_half_w)))

            for sy in range(sl_y0, sl_y1 + 1):
                tl = torso_left_bounds[sy] if torso_left_bounds[sy] > 0 else default_tl
                tr = torso_right_bounds[sy] if torso_right_bounds[sy] > 0 else default_tr
                tl = max(4, tl - 4)
                tr = min(cw - 4, tr + 4)

                run_l = longest_true_run(solid_sleeve_m[sy, :tl], 0)
                run_r = longest_true_run(solid_sleeve_m[sy, tr:], tr)

                chosen_run = None
                if run_l is not None and run_r is not None:
                    chosen_run = run_l if (run_l[1] - run_l[0]) >= (run_r[1] - run_r[0]) else run_r
                else:
                    chosen_run = run_l or run_r

                if chosen_run is not None:
                    # Trim 3px inward on both sides of the contiguous sleeve run -> 100% pure sleeve fabric!
                    sx0, sx1 = chosen_run[0] + 3, chosen_run[1] - 3
                    if sx1 - sx0 >= 8:
                        q_len = ACTIVE_SIZE // 4
                        u_s = np.linspace(float(sx0), float(sx1), q_len, dtype=np.float32)
                        q_strip = comp_interior_lace[sy, np.clip(np.round(u_s).astype(np.int32), 0, cw - 1)]
                        # 4-way symmetric wrap around 360 arm cylinder -> natural 1:1 floral/lace scale & zero seam!
                        full_ring = np.concatenate([q_strip, q_strip[::-1], q_strip, q_strip[::-1]], axis=0)
                        if len(full_ring) != ACTIVE_SIZE:
                            full_ring = cv2.resize(full_ring[None, :, :], (ACTIVE_SIZE, 1), interpolation=cv2.INTER_LINEAR)[0]
                        sl_rows.append(full_ring)

            if len(sl_rows) >= 12:
                raw_sleeve = np.stack(sl_rows, axis=0)
                fab_sleeve = cv2.resize(raw_sleeve, (ACTIVE_SIZE, ACTIVE_SIZE), interpolation=cv2.INTER_LANCZOS4)
            else:
                # Fallback: clean body fabric strip made horizontally periodic
                half_b = back_tile[:, : ACTIVE_SIZE // 2, :]
                fab_sleeve = np.concatenate([half_b, half_b[:, ::-1, :]], axis=1)

            # Apply sleeve_length_ratio cutoff -> transition smoothly to bare 3D forearm skin when short/3-4/sleeveless!
            s_axis = np.linspace(0.0, 1.0, ACTIVE_SIZE, dtype=np.float32)[:, None]
            if sleeve_ratio < 0.96:
                arm_skin_w = np.clip((s_axis - sleeve_ratio) / 0.025, 0.0, 1.0)
                cuff_shadow = 1.0 - 0.16 * np.exp(-(((s_axis - (sleeve_ratio + 0.012)) / 0.018) ** 2)) * (s_axis >= sleeve_ratio)
                theta = np.linspace(-np.pi, np.pi, ACTIVE_SIZE, dtype=np.float32)[None, :]
                arm_cyl = (0.98 + 0.04 * np.cos(theta)) * cuff_shadow
                bare_arm = np.clip(AVATAR_SKIN_RGB[None, None, :] * arm_cyl[:, :, None], 0.0, 255.0)
                sleeve_tile = fab_sleeve * (1.0 - arm_skin_w[:, :, None]) + bare_arm * arm_skin_w[:, :, None]
                sleeve_skin_mask = np.broadcast_to(arm_skin_w, (ACTIVE_SIZE, ACTIVE_SIZE)).copy()
            else:
                sleeve_tile = fab_sleeve
        else:
            # Lower garment: Q2 holds crisp white studio top sleeve fabric
            sleeve_tile[:] = np.array([244.0, 244.0, 247.0], dtype=np.float32)

        full_skin_mask = np.zeros((ATLAS_SIZE, ATLAS_SIZE), dtype=np.float32)
        _pad_tile_into_quadrant(full_skin_mask, front_skin_mask, 0, 0)
        _pad_tile_into_quadrant(full_skin_mask, sleeve_skin_mask, 0, 1)

        return (
            np.clip(front_tile, 0, 255).astype(np.uint8),
            np.clip(back_tile, 0, 255).astype(np.uint8),
            np.clip(sleeve_tile, 0, 255).astype(np.uint8),
            full_skin_mask,
        )

    @staticmethod
    def _build_complementary_tile(slot: str) -> tuple[np.ndarray, bool]:
        """Build Q3 (464x464 RGB) complementary garment/skin tile + is_skin flag."""
        yy, xx = np.meshgrid(
            np.linspace(0.0, 1.0, ACTIVE_SIZE, dtype=np.float32),
            np.linspace(0.0, 1.0, ACTIVE_SIZE, dtype=np.float32),
            indexing="ij",
        )
        if slot == "upper":
            # Classic Indigo Blue 3D Denim Jeans texture with diagonal twill weave & subtle thigh highlight
            base = np.array([56.0, 86.0, 134.0], dtype=np.float32)[None, None, :]
            fade_leg = np.exp(-(((xx - 0.5) / 0.26) ** 2)) * np.exp(-(((yy - 0.36) / 0.28) ** 2))
            whisker = 0.06 * np.sin(yy * 95.0) * np.exp(-(((yy - 0.18) / 0.09) ** 2))
            px = np.arange(ACTIVE_SIZE, dtype=np.float32)[None, :]
            py = np.arange(ACTIVE_SIZE, dtype=np.float32)[:, None]
            twill = 3.2 * np.sin((px * 1.4 + py * 1.4) * 1.2) + 1.8 * np.cos((px * 0.7 - py * 1.9) * 1.5)
            seam = np.exp(-((np.minimum(xx, 1.0 - xx) / 0.015) ** 2))
            denim = base * (0.92 + 0.20 * fade_leg + whisker)[:, :, None] + twill[:, :, None]
            # Subtle warm gold denim outseam stitch hint
            stitch = (np.sin(py * 0.9) > 0.35).astype(np.float32) * seam
            denim = denim * (1.0 - 0.35 * seam[:, :, None]) + stitch[:, :, None] * np.array([178.0, 136.0, 74.0]) * 0.45
            return np.clip(denim, 0, 255).astype(np.uint8), False

        if slot == "dress":
            # Smooth porcelain bare calves & crisp white low-cut ankle sock rim near bottom of calf
            shin_hl = 1.02 - 0.06 * ((xx - 0.5) * 2.0) ** 2 - 0.04 * np.exp(-((yy / 0.14) ** 2))
            skin = AVATAR_SKIN_RGB[None, None, :] * shin_hl[:, :, None]
            sock_w = np.clip((yy - 0.84) / 0.025, 0.0, 1.0)[:, :, None]
            sock_rib = (238.0 + 5.0 * np.sin(xx * 120.0))[:, :, None] * np.ones((1, 1, 3), dtype=np.float32)
            calf_tile = skin * (1.0 - sock_w) + sock_rib * sock_w
            return np.clip(calf_tile, 0, 255).astype(np.uint8), True

        # slot == "lower": Clean minimalist studio ribbed ivory-white knit top for Wolf3D_Outfit_Top
        rib = 242.0 + 4.5 * np.sin(xx * 150.0) - 8.0 * ((xx - 0.5) ** 2)
        top_tile = np.dstack([rib, rib - 1.0, rib - 3.0])
        return np.clip(top_tile, 0, 255).astype(np.uint8), False

    @staticmethod
    def _generate_normal_map(
        atlas_rgb: np.ndarray,
        skin_mask: np.ndarray,
        normal_strength: float,
        slot: str,
    ) -> np.ndarray:
        """Compute 1024x1024 tangent-space Sobel normal map, keeping bare skin silky smooth."""
        gray = cv2.cvtColor(atlas_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0

        # Add subtle woven micro-relief & vertical dress pleat relief on dark solid fabrics
        if slot == "dress":
            u_coord = np.linspace(0.0, 1.0, ACTIVE_SIZE, dtype=np.float32)[None, :]
            v_coord = np.linspace(0.0, 1.0, ACTIVE_SIZE, dtype=np.float32)[:, None]
            pleat_wave = 0.035 * np.sin(u_coord * 28.0 * np.pi) * np.clip((v_coord - 0.28) / 0.20, 0.0, 1.0)
            for qx in (0, 1):
                y0, x0 = QUAD_PAD, qx * QUAD_SIZE + QUAD_PAD
                gray[y0:y0 + ACTIVE_SIZE, x0:x0 + ACTIVE_SIZE] += pleat_wave

        gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3) * normal_strength * 2.2
        gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3) * normal_strength * 2.2

        # Attenuate bumps on skin zones (Q0 V-neck, Q2 short-sleeve forearms, Q3 bare calves for dress)
        full_skin = skin_mask.copy()
        if slot == "dress":
            # Keep top 84% of Q3 (bare calf skin) silky smooth while ankle sock keeps rib bump
            calf_skin = np.zeros((ACTIVE_SIZE, ACTIVE_SIZE), dtype=np.float32)
            calf_skin[: int(0.84 * ACTIVE_SIZE), :] = 0.92
            q3_mask = np.zeros((ATLAS_SIZE, ATLAS_SIZE), dtype=np.float32)
            _pad_tile_into_quadrant(q3_mask, calf_skin, 1, 1)
            full_skin = np.maximum(full_skin, q3_mask)

        damp = 1.0 - 0.92 * np.clip(full_skin, 0.0, 1.0)
        nx = -gx * damp
        ny = -gy * damp
        nz = np.ones_like(nx)
        norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
        nx, ny, nz = nx / norm, ny / norm, nz / norm

        n_rgb = np.dstack(
            [
                np.clip((nx * 0.5 + 0.5) * 255.0, 0.0, 255.0),
                np.clip((ny * 0.5 + 0.5) * 255.0, 0.0, 255.0),
                np.clip((nz * 0.5 + 0.5) * 255.0, 0.0, 255.0),
            ]
        ).astype(np.uint8)
        return n_rgb

    def generate(
        self,
        garment_image: Image.Image,
        category: str = "auto",
        garment_name: str = "",
        body_shape: str = "hourglass",
        fashionnet_service: Any = None,
    ) -> dict[str, Any]:
        # Queue the memory-heavy pipeline when several 3D requests arrive together.
        with self._generation_lock:
            return self._generate(garment_image, category, garment_name, body_shape, fashionnet_service)

    def _cache_result(self, key: str, payload: dict[str, Any]) -> None:
        if len(self._mem_cache) >= self._MEM_CACHE_LIMIT:
            self._mem_cache.pop(next(iter(self._mem_cache)))
        self._mem_cache[key] = payload

    def _generate(
        self,
        garment_image: Image.Image,
        category: str,
        garment_name: str,
        body_shape: str,
        fashionnet_service: Any,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        g_rgb_pil = garment_image.convert("RGB")
        # Cap oversized catalog photos cleanly while preserving fine lace/floral detail
        if max(g_rgb_pil.size) > 1400:
            sc = 1400.0 / float(max(g_rgb_pil.size))
            g_rgb_pil = g_rgb_pil.resize(
                (max(64, int(round(g_rgb_pil.width * sc))), max(64, int(round(g_rgb_pil.height * sc)))),
                Image.Resampling.LANCZOS,
            )

        norm_shape = (body_shape or "hourglass").strip().lower()
        if norm_shape not in BODY_SHAPE_MORPHS:
            norm_shape = "hourglass"

        g_np = np.asarray(g_rgb_pil)
        cache_hash = hashlib.sha256(
            CACHE_SCHEMA_VERSION
            + g_np.tobytes()
            + f"|{category}|{garment_name.strip().lower()}".encode("utf-8")
        ).hexdigest()[:28]

        cached = self._mem_cache.get(cache_hash)
        if cached is not None:
            out = dict(cached)
            out["body_shape_applied"] = norm_shape
            out["body_morph_scales"] = BODY_SHAPE_MORPHS[norm_shape]
            out["inference_ms"] = round((time.perf_counter() - t0) * 1000.0, 1)
            return out

        disk_file = self.cache_dir / f"{cache_hash}.json"
        if disk_file.is_file():
            try:
                disk_payload = json.loads(disk_file.read_text(encoding="utf-8"))
                self._cache_result(cache_hash, disk_payload)
                out = dict(disk_payload)
                out["body_shape_applied"] = norm_shape
                out["body_morph_scales"] = BODY_SHAPE_MORPHS[norm_shape]
                out["inference_ms"] = round((time.perf_counter() - t0) * 1000.0, 1)
                return out
            except Exception:
                pass

        # 1. Run pre-trained FashionNet attribute recognition if available
        fnet_summary: dict[str, str] = {}
        if fashionnet_service is not None:
            try:
                f_res = fashionnet_service.analyze(g_rgb_pil, include_embedding=False)
                for task_name, preds in f_res.get("attributes", {}).items():
                    if preds:
                        fnet_summary[task_name] = str(preds[0]["label"])
            except Exception as exc:
                logger.warning("FashionNet attribute analysis skipped in 3D mapper: %s", exc)

        aspect_hw = float(g_np.shape[0]) / max(1.0, float(g_np.shape[1]))
        slot = resolve_3d_category(
            category=category,
            garment_name=garment_name,
            fashionnet_type=fnet_summary.get("type"),
            aspect_ratio_hw=aspect_hw,
        )

        # 2. Extract studio shadow-free garment RGBA via pre-trained BRIA RMBG-1.4 + SegFormer-B2
        g_rgba, seg_meta = self._extract_clean_garment_rgba(g_np, slot)
        slot = _refine_slot_from_cutout_silhouette(
            g_rgba[:, :, 3], slot, category, garment_name
        )
        dom_rgb, sec_rgb = self._extract_palette(g_rgba)
        params = self._analyze_structural_params(g_rgba, slot, garment_name, fnet_summary, seg_meta)

        # 3. Build 360-degree 4-quadrant PBR Texture Atlas (1024x1024) + Sobel 3D Normal Map
        front_tile, back_tile, sleeve_tile, skin_mask = self._unwrap_torso_and_sleeve_strips(
            g_rgba, slot, params, dom_rgb
        )
        comp_tile, _ = self._build_complementary_tile(slot)

        atlas_rgb = np.zeros((ATLAS_SIZE, ATLAS_SIZE, 3), dtype=np.uint8)
        _pad_tile_into_quadrant(atlas_rgb, front_tile, 0, 0)   # Q0 Top-Left: Front
        _pad_tile_into_quadrant(atlas_rgb, back_tile, 1, 0)    # Q1 Top-Right: Back
        _pad_tile_into_quadrant(atlas_rgb, sleeve_tile, 0, 1)  # Q2 Bottom-Left: Sleeve 360
        _pad_tile_into_quadrant(atlas_rgb, comp_tile, 1, 1)    # Q3 Bottom-Right: Jeans / Calves / Studio Top

        atlas_rgba = np.dstack([atlas_rgb, np.full((ATLAS_SIZE, ATLAS_SIZE), 255, dtype=np.uint8)])
        normal_rgb = self._generate_normal_map(
            atlas_rgb, skin_mask, float(params["normal_strength"]), slot
        )

        # Compact preview thumbnail of segmented garment RGBA
        cutout_pil = Image.fromarray(g_rgba, mode="RGBA")
        cutout_pil.thumbnail((360, 480), Image.Resampling.LANCZOS)

        atlas_b64 = _encode_png_base64(Image.fromarray(atlas_rgba, mode="RGBA"))
        normal_b64 = _encode_png_base64(Image.fromarray(normal_rgb, mode="RGB"))
        cutout_b64 = _encode_png_base64(cutout_pil)

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        payload: dict[str, Any] = {
            "model_version": "RMBG-1.4 + SegFormer-B2 + FashionNet 360° PBR",
            "avatar_model_url": "/models/stylized_female_avatar.glb",
            "category_used": slot,
            "back_texture_mode": "sampled_fabric_approximation",
            "fashionnet_attributes": fnet_summary,
            "structural_params": params,
            "dominant_color_hex": _rgb_to_hex(dom_rgb),
            "secondary_color_hex": _rgb_to_hex(sec_rgb),
            "body_shape_applied": norm_shape,
            "body_morph_scales": BODY_SHAPE_MORPHS[norm_shape],
            "uv_layout": UV_LAYOUT,
            "texture_atlas_base64": atlas_b64,
            "normal_map_base64": normal_b64,
            "garment_cutout_base64": cutout_b64,
            "inference_ms": elapsed_ms,
            "warnings": [
                "Mặt sau là mô phỏng chất liệu từ ảnh mặt trước; cần ảnh mặt sau để thể hiện đúng chi tiết, đường may và khóa áo.",
                "Mô hình nhân vật hoạt hình 3D sử dụng tài sản Ready Player Me có sẵn, kết hợp BRIA RMBG-1.4 + FashionNet tạo bản đồ chất liệu PBR & Normal 3D xoay 360°.",
            ],
        }

        self._cache_result(cache_hash, payload)

        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            disk_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        except Exception as exc:
            logger.debug("Could not persist 3D try-on cache: %s", exc)

        return payload
