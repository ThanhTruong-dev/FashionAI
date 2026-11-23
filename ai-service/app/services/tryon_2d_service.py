"""Cloud API 2D Virtual Try-On Service (FASHN Cloud API / Segmind IDM-VTON / fal.ai IDM-VTON).

Takes two input images:
1. `person_image`: Full-body or half-body photo uploaded by the user.
2. `garment_image`: Recommended clothing product image chosen by the user.

Calls the configured Cloud Virtual Try-On API and returns the synthesized 2D try-on image
as a base64 data URL (`data:image/jpeg;base64,...` or `data:image/png;base64,...`).
Requires zero local GPU and zero local model weights.
"""
from __future__ import annotations

import base64
import io
import json
import logging
import os
import time
import urllib.error
import urllib.request
from typing import Any

from PIL import Image, ImageOps

from app.services.analyze_recommend_service import UploadInputError

logger = logging.getLogger(__name__)

MAX_IMAGE_BYTES = 10 * 1024 * 1024
ALLOWED_MIMES = {"image/jpeg", "image/png", "image/webp"}


def _infer_category(category: str | None, garment_name: str | None) -> str:
    """Map garment category/name into canonical ('upper_body', 'lower_body', 'dresses')."""
    cat = (category or "auto").strip().lower()
    if cat in ("upper_body", "tops", "top", "shirt", "blouse", "jacket", "blazer", "sweater"):
        return "upper_body"
    if cat in ("lower_body", "bottoms", "bottom", "pants", "trousers", "jeans", "skirt", "shorts"):
        return "lower_body"
    if cat in ("dresses", "one-pieces", "one_pieces", "dress", "jumpsuit"):
        return "dresses"

    text = f"{cat} {(garment_name or '').strip().lower()}"
    # Check skirts / trousers BEFORE generic 'váy' so 'chân váy' maps to lower_body
    if any(k in text for k in ("chân váy", "skirt", "quần", "trousers", "pants", "jeans", "shorts", "leggings", "joggers", "culottes")):
        return "lower_body"
    if any(k in text for k in ("đầm", "váy liền", "váy dài", "váy xòe", "váy body", "váy hoa", "váy hai dây", "váy", "áo dài", "dress", "jumpsuit", "playsuit", "maxi", "midi", "sundress", "gown")):
        return "dresses"
    return "upper_body"


_SEGFORMER_SERVICE: Any = None


def _get_segformer_service() -> Any:
    global _SEGFORMER_SERVICE
    if _SEGFORMER_SERVICE is None:
        from app.services.tryon_3d_service import TryOn3DService
        _SEGFORMER_SERVICE = TryOn3DService()
    return _SEGFORMER_SERVICE


def _build_full_garment_mask(person_img: Image.Image, target_cat: str) -> Image.Image | None:
    """Build an RGBA inpainting mask using local SegFormer-B2-Clothes for full-length dresses or lower-body items."""
    if target_cat not in ("dresses", "lower_body"):
        return None
    try:
        import cv2
        import numpy as np

        rgb_np = np.array(person_img.convert("RGB"))
        h, w = rgb_np.shape[:2]
        seg = _get_segformer_service()._run_segformer(rgb_np)
        if seg is None:
            return None

        # SegFormer ATR/LIP 18-class labels:
        # 1=Hat, 2=Hair, 3=Sunglasses, 4=Upper-clothes, 5=Skirt, 6=Pants, 7=Dress,
        # 8=Belt, 9=Left-shoe, 10=Right-shoe, 11=Face, 12=Left-leg, 13=Right-leg,
        # 14=Left-arm, 15=Right-arm, 16=Bag, 17=Scarf
        protect = np.isin(seg, [1, 2, 3, 9, 10, 11]).astype(np.uint8)
        # Slightly protect face & hair borders so identity stays crisp
        face_hair = np.isin(seg, [2, 11]).astype(np.uint8)
        fh_k = max(3, int(round(min(h, w) * 0.012)) | 1)
        face_hair = cv2.dilate(face_hair, np.ones((fh_k, fh_k), np.uint8), iterations=1)
        protect = np.clip(protect | face_hair, 0, 1)

        if target_cat == "dresses":
            body_clothes = np.isin(seg, [4, 5, 6, 7, 8, 12, 13]).astype(np.uint8)
            arms = np.isin(seg, [14, 15]).astype(np.uint8)
            if int(body_clothes.sum()) < 200:
                return None

            # Include upper/mid arms (exclude lowest ~15% hand/wrist tip so hands stay natural)
            arm_ys = np.where(arms > 0)[0]
            if arm_ys.size > 0:
                arm_cutoff = int(arm_ys.min() + (arm_ys.max() - arm_ys.min()) * 0.84)
                arms[arm_cutoff:, :] = 0

            mask = np.clip(body_clothes | arms, 0, 1)

            # Fill between left & right legs below waist so long dress drapes smoothly without a trouser split
            lower_region = np.isin(seg, [5, 6, 7, 12, 13]).astype(np.uint8)
            lower_ys = np.where(lower_region > 0)[0]
            if lower_ys.size > 0:
                y_start = int(lower_ys.min())
                y_end = int(lower_ys.min() + (lower_ys.max() - lower_ys.min()) * 0.96)
                pad_x = max(8, int(round(w * 0.045)))
                for y in range(y_start, min(h, y_end + 1)):
                    xs = np.where(lower_region[y] > 0)[0]
                    if xs.size >= 2:
                        x0 = max(0, int(xs.min()) - pad_x)
                        x1 = min(w - 1, int(xs.max()) + pad_x)
                        mask[y, x0 : x1 + 1] = 1
        else:
            # lower_body: pants / skirts — keep upper-clothes untouched!
            lower_region = np.isin(seg, [5, 6, 8, 12, 13]).astype(np.uint8)
            if int(lower_region.sum()) < 200:
                return None
            mask = lower_region.copy()
            lower_ys = np.where(lower_region > 0)[0]
            if lower_ys.size > 0:
                y_start = int(lower_ys.min())
                y_end = int(lower_ys.min() + (lower_ys.max() - lower_ys.min()) * 0.96)
                pad_x = max(6, int(round(w * 0.035)))
                for y in range(y_start, min(h, y_end + 1)):
                    xs = np.where(lower_region[y] > 0)[0]
                    if xs.size >= 2:
                        x0 = max(0, int(xs.min()) - pad_x)
                        x1 = min(w - 1, int(xs.max()) + pad_x)
                        mask[y, x0 : x1 + 1] = 1
            protect = np.clip(protect | (seg == 4).astype(np.uint8), 0, 1)

        # Smooth dilation for natural garment drape
        dil_k = max(9, int(round(min(h, w) * 0.028)) | 1)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (dil_k, dil_k))
        mask = cv2.dilate(mask, kernel, iterations=1)
        mask[protect > 0] = 0

        if int(mask.sum()) < 300:
            return None

        rgba = np.zeros((h, w, 4), dtype=np.uint8)
        rgba[mask > 0] = (255, 255, 255, 255)
        return Image.fromarray(rgba, mode="RGBA")
    except Exception as exc:
        logger.warning("Failed to build SegFormer inpaint mask for %s: %s", target_cat, exc)
        return None


def _normalize_image_to_data_url(raw_bytes: bytes, content_type: str | None, field_label: str) -> tuple[str, str, tuple[int, int]]:
    """Validate and resize an image to <= 1024px, returning (data_url, raw_base64, (w, h))."""
    if not raw_bytes:
        raise UploadInputError(422, f"empty_{field_label}", f"Ảnh {field_label} trống.")
    if len(raw_bytes) > MAX_IMAGE_BYTES:
        raise UploadInputError(413, f"{field_label}_too_large", f"Ảnh {field_label} vượt quá giới hạn 10 MiB.")
    mime = (content_type or "image/jpeg").strip().lower()
    if mime not in ALLOWED_MIMES:
        raise UploadInputError(415, "unsupported_image_type", "Chỉ hỗ trợ ảnh JPEG, PNG hoặc WEBP.")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            w, h = img.size
            if w < 64 or h < 64:
                raise UploadInputError(422, f"{field_label}_too_small", f"Kích thước ảnh {field_label} quá nhỏ (tối thiểu 64x64 px).")
            img.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
            out_w, out_h = img.size
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=92)
            jpeg_bytes = buf.getvalue()
    except UploadInputError:
        raise
    except Exception as exc:
        raise UploadInputError(422, f"invalid_{field_label}", f"Không đọc được định dạng ảnh {field_label}.") from exc

    b64 = base64.b64encode(jpeg_bytes).decode("ascii")
    return f"data:image/jpeg;base64,{b64}", b64, (out_w, out_h)


def _download_image_as_data_url(image_url: str) -> tuple[str, tuple[int, int]]:
    req = urllib.request.Request(
        image_url,
        headers={"User-Agent": "FashionAI-TryOn2D/1.0"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        raw = resp.read()
    with Image.open(io.BytesIO(raw)) as img:
        img = ImageOps.exif_transpose(img).convert("RGB")
        w, h = img.size
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=93)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}", (w, h)


class TryOn2DService:
    """Unified Cloud 2D Virtual Try-On client supporting FASHN AI, Segmind IDM-VTON, and fal.ai IDM-VTON."""

    def get_status(self) -> dict[str, Any]:
        provider, _ = self._resolve_provider()
        configured = provider is not None
        return {
            "available": configured,
            "provider": provider or "unconfigured",
            "supported_providers": ["fashn_cloud", "segmind_idm_vton", "fal_idm_vton", "hf_spaces_vton"],
            "message": (
                f"Dịch vụ Mặc thử 2D Cloud ({provider}) đã sẵn sàng."
                if configured
                else "Chưa cấu hình API Key cho Mặc thử 2D (HF_TOKEN, SEGMIND_API_KEY, FASHN_API_KEY hoặc FAL_KEY)."
            ),
        }

    def _resolve_provider(self) -> tuple[str | None, str | None]:
        fashn_key = os.getenv("FASHN_API_KEY", "").strip()
        if fashn_key and "*" not in fashn_key:
            return "fashn_cloud", fashn_key

        segmind_key = os.getenv("SEGMIND_API_KEY", "").strip()
        if segmind_key and "*" not in segmind_key:
            return "segmind_idm_vton", segmind_key

        fal_key = os.getenv("FAL_KEY", "").strip()
        if fal_key and "*" not in fal_key:
            return "fal_idm_vton", fal_key

        hf_token = os.getenv("HF_TOKEN", "").strip()
        if hf_token and "*" not in hf_token:
            return "hf_spaces_vton", hf_token

        return None, None

    def generate_tryon(
        self,
        person_bytes: bytes,
        person_content_type: str | None,
        garment_bytes: bytes,
        garment_content_type: str | None,
        category: str = "auto",
        garment_name: str | None = None,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        provider, api_key = self._resolve_provider()
        if not provider or not api_key:
            raise UploadInputError(
                503,
                "tryon_2d_not_configured",
                "Chưa cấu hình API Key Mặc thử 2D. Vui lòng điền SEGMIND_API_KEY, FASHN_API_KEY hoặc FAL_KEY trong docker-compose.yml / .env.",
            )

        person_data_url, person_b64, _ = _normalize_image_to_data_url(person_bytes, person_content_type, "person_image")
        garment_data_url, garment_b64, _ = _normalize_image_to_data_url(garment_bytes, garment_content_type, "garment_image")
        resolved_cat = _infer_category(category, garment_name)

        if provider == "fashn_cloud":
            result_data_url, (out_w, out_h) = self._run_fashn_cloud(api_key, person_data_url, garment_data_url, resolved_cat)
        elif provider == "segmind_idm_vton":
            result_data_url, (out_w, out_h) = self._run_segmind_idm_vton(
                api_key, person_b64, garment_b64, resolved_cat, garment_name
            )
        elif provider == "fal_idm_vton":
            result_data_url, (out_w, out_h) = self._run_fal_idm_vton(
                api_key, person_data_url, garment_data_url, resolved_cat, garment_name
            )
        else:
            result_data_url, (out_w, out_h) = self._run_hf_spaces_vton(
                api_key, person_bytes, garment_bytes, resolved_cat, garment_name
            )

        elapsed_ms = int(round((time.perf_counter() - started) * 1000))
        return {
            "status": "ok",
            "provider": provider,
            "category": resolved_cat,
            "garment_name": garment_name or "",
            "result_image_data_url": result_data_url,
            "width": out_w,
            "height": out_h,
            "elapsed_ms": elapsed_ms,
        }

    def _run_fashn_cloud(
        self,
        api_key: str,
        person_data_url: str,
        garment_data_url: str,
        resolved_cat: str,
    ) -> tuple[str, tuple[int, int]]:
        fashn_cat = {
            "upper_body": "tops",
            "lower_body": "bottoms",
            "dresses": "one-pieces",
        }.get(resolved_cat, "auto")

        payload = json.dumps({
            "model_name": "tryon-v1.6",
            "inputs": {
                "model_image": person_data_url,
                "garment_image": garment_data_url,
                "category": fashn_cat,
            },
        }).encode("utf-8")

        req = urllib.request.Request(
            "https://api.fashn.ai/v1/run",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
                "User-Agent": "FashionAI-TryOn2D/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                run_data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            err_body = err.read().decode("utf-8", errors="replace")
            logger.warning("FASHN Cloud /v1/run HTTP %s: %s", err.code, err_body)
            raise UploadInputError(
                502,
                "fashn_api_error",
                f"FASHN Cloud API trả về lỗi HTTP {err.code}. Hãy kiểm tra lại FASHN_API_KEY hoặc số dư credit.",
            ) from err

        pred_id = run_data.get("id")
        if not pred_id:
            raise UploadInputError(502, "fashn_invalid_response", "FASHN Cloud API không trả về mã tiến trình.")

        deadline = time.monotonic() + 95.0
        while time.monotonic() < deadline:
            time.sleep(2.5)
            status_req = urllib.request.Request(
                f"https://api.fashn.ai/v1/status/{pred_id}",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "User-Agent": "FashionAI-TryOn2D/1.0",
                },
                method="GET",
            )
            with urllib.request.urlopen(status_req, timeout=20) as resp:
                status_data = json.loads(resp.read().decode("utf-8"))
            st = str(status_data.get("status") or "").lower()
            if st == "completed":
                outputs = status_data.get("output") or []
                out_url = outputs[0] if isinstance(outputs, list) and outputs else None
                if not out_url:
                    raise UploadInputError(502, "fashn_empty_output", "FASHN Cloud API hoàn tất nhưng không có ảnh đầu ra.")
                if out_url.startswith("data:image/"):
                    return out_url, (768, 1024)
                return _download_image_as_data_url(out_url)
            if st in ("failed", "canceled", "cancelled"):
                err_msg = status_data.get("error") or "Không thể ghép trang phục với ảnh này."
                raise UploadInputError(422, "fashn_generation_failed", f"FASHN AI không thể ghép ảnh: {err_msg}")

        raise UploadInputError(504, "tryon_2d_timeout", "Quá thời gian chờ FASHN Cloud API xử lý ảnh.")

    def _run_segmind_idm_vton(
        self,
        api_key: str,
        person_b64: str,
        garment_b64: str,
        resolved_cat: str,
        garment_name: str | None,
    ) -> tuple[str, tuple[int, int]]:
        payload = json.dumps({
            "human_img": person_b64,
            "garm_img": garment_b64,
            "garment_des": (garment_name or "stylish fashion garment").strip()[:160],
            "category": resolved_cat,
            "crop": True,
            "steps": 30,
            "seed": 42,
            "base64": False,
        }).encode("utf-8")

        req = urllib.request.Request(
            "https://api.segmind.com/v1/idm-vton",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "x-api-key": api_key,
                "User-Agent": "FashionAI-TryOn2D/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=95) as resp:
                raw = resp.read()
                ctype = (resp.headers.get("Content-Type") or "").lower()
        except urllib.error.HTTPError as err:
            err_body = err.read().decode("utf-8", errors="replace")
            logger.warning("Segmind IDM-VTON HTTP %s: %s", err.code, err_body)
            raise UploadInputError(
                502,
                "segmind_api_error",
                f"Segmind IDM-VTON API trả về lỗi HTTP {err.code}. Hãy kiểm tra lại SEGMIND_API_KEY hoặc số dư credit miễn phí.",
            ) from err

        if "application/json" in ctype:
            parsed = json.loads(raw.decode("utf-8"))
            img_b64 = parsed.get("image")
            if not img_b64:
                raise UploadInputError(502, "segmind_invalid_response", "Segmind API không trả về dữ liệu ảnh.")
            raw = base64.b64decode(img_b64)

        with Image.open(io.BytesIO(raw)) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            w, h = img.size
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=93)
            out_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{out_b64}", (w, h)

    def _run_fal_idm_vton(
        self,
        api_key: str,
        person_data_url: str,
        garment_data_url: str,
        resolved_cat: str,
        garment_name: str | None,
    ) -> tuple[str, tuple[int, int]]:
        payload = json.dumps({
            "human_image_url": person_data_url,
            "garment_image_url": garment_data_url,
            "description": (garment_name or "stylish fashion garment").strip()[:160],
            "category": resolved_cat,
            "num_inference_steps": 30,
            "seed": 42,
        }).encode("utf-8")

        req = urllib.request.Request(
            "https://fal.run/fal-ai/idm-vton",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Key {api_key}",
                "User-Agent": "FashionAI-TryOn2D/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=95) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            err_body = err.read().decode("utf-8", errors="replace")
            logger.warning("fal.ai IDM-VTON HTTP %s: %s", err.code, err_body)
            raise UploadInputError(
                502,
                "fal_api_error",
                f"fal.ai IDM-VTON API trả về lỗi HTTP {err.code}. Hãy kiểm tra lại FAL_KEY hoặc số dư credit.",
            ) from err

        image_obj = data.get("image") or {}
        out_url = image_obj.get("url") if isinstance(image_obj, dict) else None
        if not out_url:
            raise UploadInputError(502, "fal_empty_output", "fal.ai API không trả về URL ảnh kết quả.")
        if out_url.startswith("data:image/"):
            return out_url, (768, 1024)
        return _download_image_as_data_url(out_url)

    def _run_hf_spaces_vton(
        self,
        hf_token: str,
        person_bytes: bytes,
        garment_bytes: bytes,
        resolved_cat: str,
        garment_name: str | None,
    ) -> tuple[str, tuple[int, int]]:
        import tempfile
        from pathlib import Path
        from gradio_client import Client, handle_file

        with tempfile.TemporaryDirectory(prefix="hf_vton_") as tmpdir:
            tmp = Path(tmpdir)
            person_path = tmp / "person.jpg"
            garment_path = tmp / "garment.jpg"
            mask_path = tmp / "mask.png"

            with Image.open(io.BytesIO(person_bytes)) as img:
                person_pil = ImageOps.exif_transpose(img).convert("RGB")
                person_pil.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
                person_pil.save(person_path, format="JPEG", quality=92)

            with Image.open(io.BytesIO(garment_bytes)) as img:
                img = ImageOps.exif_transpose(img).convert("RGB")
                img.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
                img.save(garment_path, format="JPEG", quality=92)

            desc = (garment_name or "stylish fashion garment").strip()[:120]
            leffa_type = {
                "upper_body": "upper_body",
                "lower_body": "lower_body",
                "dresses": "dresses",
            }.get(resolved_cat, "upper_body")
            leffa_model = "dress_code" if leffa_type in ("dresses", "lower_body") else "viton_hd"

            # Build custom SegFormer full-body/lower-body mask for IDM-VTON when trying dresses or bottoms
            custom_mask_pil = _build_full_garment_mask(person_pil, leffa_type)
            use_custom_mask = custom_mask_pil is not None
            if use_custom_mask:
                custom_mask_pil.save(mask_path, format="PNG")

            if leffa_type == "dresses":
                idm_desc = f"full-length long dress, one-piece dress, {desc}"
            elif leffa_type == "lower_body":
                idm_desc = f"lower body bottoms, pants or skirt, {desc}"
            else:
                idm_desc = desc

            errors: list[str] = []

            def _try_idm_vton() -> tuple[str, tuple[int, int]] | None:
                try:
                    client = Client("yisol/IDM-VTON", hf_token=hf_token)
                    editor_dict = {
                        "background": handle_file(str(person_path)),
                        "layers": [handle_file(str(mask_path))] if use_custom_mask else [],
                        "composite": None,
                    }
                    res = client.predict(
                        dict=editor_dict,
                        garm_img=handle_file(str(garment_path)),
                        garment_des=idm_desc,
                        is_checked=not use_custom_mask,
                        is_checked_crop=False,
                        denoise_steps=25,
                        seed=42,
                        api_name="/tryon",
                    )
                    out_path = res[0] if isinstance(res, (list, tuple)) else res
                    if isinstance(out_path, dict):
                        out_path = out_path.get("path") or out_path.get("url")
                    if out_path and Path(str(out_path)).is_file():
                        return self._encode_local_result(Path(str(out_path)))
                except Exception as exc:
                    logger.warning("HF Space yisol/IDM-VTON (%s, custom_mask=%s) failed: %s", leffa_type, use_custom_mask, exc)
                    errors.append(f"IDM-VTON: {exc}")
                return None

            def _try_leffa() -> tuple[str, tuple[int, int]] | None:
                try:
                    client = Client("franciszzj/Leffa", hf_token=hf_token)
                    res = client.predict(
                        src_image_path=handle_file(str(person_path)),
                        ref_image_path=handle_file(str(garment_path)),
                        ref_acceleration=False,
                        step=30,
                        scale=2.5,
                        seed=42,
                        vt_model_type=leffa_model,
                        vt_garment_type=leffa_type,
                        vt_repaint=False,
                        api_name="/leffa_predict_vt",
                    )
                    out_path = res[0] if isinstance(res, (list, tuple)) else res
                    if isinstance(out_path, dict):
                        out_path = out_path.get("path") or out_path.get("url")
                    if out_path and Path(str(out_path)).is_file():
                        return self._encode_local_result(Path(str(out_path)))
                except Exception as exc:
                    logger.warning("HF Space franciszzj/Leffa (%s/%s) failed: %s", leffa_model, leffa_type, exc)
                    errors.append(f"Leffa: {exc}")
                return None

            # Use IDM-VTON first (fits within free ZeroGPU quota AND uses SegFormer full-body mask for dresses/bottoms),
            # then fall back to Leffa DressCode/VITON-HD if IDM-VTON is busy.
            result = _try_idm_vton()
            if result is not None:
                return result
            result = _try_leffa()
            if result is not None:
                return result

            raise UploadInputError(
                503,
                "hf_spaces_unavailable",
                f"Dịch vụ mặc thử 2D hiện đang bận hoặc hết lượt GPU miễn phí hôm nay. Chi tiết: {' | '.join(errors)[:240]}",
            )

    @staticmethod
    def _encode_local_result(path) -> tuple[str, tuple[int, int]]:
        with Image.open(path) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            w, h = img.size
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=93)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{b64}", (w, h)

