"""Dedicated 360-degree Stylized 3D Avatar Virtual Try-On route (/v1/try-on-3d).

Generates an anatomically-aligned 4-quadrant PBR Texture Atlas, 3D Sobel Normal Map,
and structural fitting parameters from a garment image or catalog URL using ONLY
official pre-trained models (BRIA RMBG-1.4 + SegFormer-B2-Clothes + FashionNet).
"""

from __future__ import annotations

import logging
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field

from app.services.analyze_recommend_service import ModelUnavailableError, UploadInputError
from app.services.tryon_3d_service import (
    BODY_SHAPE_MORPHS,
    TryOn3DService,
    TryOn3DUnavailableError,
    load_garment_image_from_url,
)
from app.services.upload_images import decode_upload

router = APIRouter(prefix="/v1/try-on-3d", tags=["try-on-3d"])
logger = logging.getLogger(__name__)

VALID_CATEGORIES = ("auto", "upper", "lower", "dress")
VALID_BODY_SHAPES = tuple(BODY_SHAPE_MORPHS.keys())


class TryOn3DStructuralParams(BaseModel):
    garment_subtype: str
    sleeve_type: str
    sleeve_length_ratio: float
    neckline_type: str
    neckline_depth: float
    length_ratio: float
    hem_style: str
    lower_is_skirt: bool
    fabric_roughness: float
    normal_strength: float
    waist_v: float = Field(default=0.38, ge=0.0, le=1.0)


class TryOn3DStatusResponse(BaseModel):
    available: bool
    status: str
    model_id: str
    model_version: str
    avatar_asset: str
    avatar_glb_ready: bool
    pretrained_components: dict[str, bool]
    supported_categories: list[str]
    supported_body_shapes: list[str]
    uv_layout: dict[str, list[float]]
    blockers: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class TryOn3DResponse(BaseModel):
    model_version: str
    avatar_model_url: str
    category_used: str
    back_texture_mode: str = "sampled_fabric_approximation"
    fashionnet_attributes: dict[str, str] = Field(default_factory=dict)
    structural_params: TryOn3DStructuralParams
    dominant_color_hex: str
    secondary_color_hex: str
    body_shape_applied: str
    body_morph_scales: dict[str, float]
    uv_layout: dict[str, list[float]]
    texture_atlas_base64: str
    normal_map_base64: str
    garment_cutout_base64: str
    inference_ms: float
    warnings: list[str] = Field(default_factory=list)


def get_tryon_3d_service(request: Request) -> TryOn3DService:
    svc = getattr(request.app.state, "tryon_3d_service", None)
    if svc is None:
        svc = TryOn3DService()
        request.app.state.tryon_3d_service = svc
    return svc


def get_fashionnet_service(request: Request) -> Any:
    return getattr(request.app.state, "fashionnet_service", None)


@router.get(
    "/status",
    response_model=TryOn3DStatusResponse,
    summary="Check pre-trained 3D Stylized Avatar Try-On readiness and UV layout metadata",
)
def get_tryon_3d_status(service: TryOn3DService = Depends(get_tryon_3d_service)):
    return service.status()


@router.post(
    "",
    response_model=TryOn3DResponse,
    summary="Generate 360-degree PBR texture atlas, normal map, and 3D fitting metadata for stylized avatar",
)
def generate_tryon_3d(
    garment_image: UploadFile | None = File(None),
    garment_image_url: Annotated[str, Form(max_length=1024)] = "",
    category: Annotated[str, Form(max_length=32)] = "auto",
    garment_name: Annotated[str, Form(max_length=240)] = "",
    body_shape: Annotated[str, Form(max_length=32)] = "hourglass",
    service: TryOn3DService = Depends(get_tryon_3d_service),
    fashionnet_service: Any = Depends(get_fashionnet_service),
):
    decoded_images = []
    try:
        has_upload = bool(garment_image is not None and garment_image.filename)
        clean_url = (garment_image_url or "").strip()

        if has_upload and garment_image is not None:
            garment_pil = decode_upload(garment_image.file, garment_image.content_type)
            decoded_images.append(garment_pil)
        elif clean_url:
            garment_pil = load_garment_image_from_url(clean_url)
            decoded_images.append(garment_pil)
        else:
            raise UploadInputError(
                422,
                "missing_garment_image",
                "Either garment_image file or garment_image_url must be provided",
            )

        normalized_cat = (category or "auto").strip().lower()
        if normalized_cat not in VALID_CATEGORIES:
            raise UploadInputError(
                422,
                "invalid_category",
                f"category must be one of: {', '.join(VALID_CATEGORIES)}",
            )

        normalized_shape = (body_shape or "hourglass").strip().lower()
        if normalized_shape == "unknown" or not normalized_shape:
            normalized_shape = "hourglass"
        if normalized_shape not in VALID_BODY_SHAPES:
            raise UploadInputError(
                422,
                "invalid_body_shape",
                f"body_shape must be one of: {', '.join(VALID_BODY_SHAPES)}",
            )

        return service.generate(
            garment_image=garment_pil,
            category=normalized_cat,
            garment_name=garment_name,
            body_shape=normalized_shape,
            fashionnet_service=fashionnet_service,
        )
    except UploadInputError as exc:
        raise HTTPException(exc.status, detail={"code": exc.code, "message": exc.message}) from exc
    except TryOn3DUnavailableError as exc:
        raise HTTPException(
            503,
            detail={
                "code": "try_on_3d_unavailable",
                "message": str(exc),
                "status": exc.status_report,
            },
        ) from exc
    except ModelUnavailableError as exc:
        logger.exception("Pre-trained vision model unavailable during 3D try-on")
        raise HTTPException(
            503,
            detail={"code": "vision_model_unavailable", "message": "Pre-trained segmentation weights are unavailable"},
        ) from exc
    except Exception as exc:
        logger.exception("3D Try-On PBR texture mapping failed")
        raise HTTPException(
            500,
            detail={
                "code": "try_on_3d_failed",
                "message": "Không thể tạo chất liệu mặc thử 3D 360°; vui lòng thử ảnh sản phẩm rõ nét hơn.",
            },
        ) from exc
    finally:
        for im in decoded_images:
            im.close()
        if garment_image is not None:
            garment_image.file.close()
