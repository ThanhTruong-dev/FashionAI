"""Dedicated 2D Pose-Guided Virtual Try-On route (/v1/try-on-2d).

Kept separate from /v1/virtual-try-on (CatVTON SD1.5 diffusion) so both
contracts remain transparent and tested independently.
"""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile

from app.schemas.vision import TryOn2DResponse, TryOn2DStatusResponse
from app.services.analyze_recommend_service import ModelUnavailableError, UploadInputError
from app.services.tryon_2d_service import TryOn2DUnavailableError, resolve_tryon_category
from app.services import local_fashn_client
from app.services.tryon_3d_service import load_garment_image_from_url
from app.services.upload_images import decode_upload

router = APIRouter(prefix="/v1/try-on-2d", tags=["try-on-2d"])
logger = logging.getLogger(__name__)


def get_tryon_2d_service(request: Request):
    return request.app.state.tryon_2d_service


def get_vision_service(request: Request):
    return request.app.state.vision_models_service


@router.get(
    "/status",
    response_model=TryOn2DStatusResponse,
    summary="Check LightTryOn2DNet checkpoint readiness and training metadata",
)
def get_tryon_2d_status(service=Depends(get_tryon_2d_service)):
    result = service.status()
    if local_fashn_client.configured():
        local = local_fashn_client.local_status()
        result.update(available=bool(local.get("configured")), status="ready" if local.get("configured") else "blocked",
                      model_version="FASHN-VTON 1.5 · Local CPU", device="local_cpu",
                      blockers=[] if local.get("configured") else ["local_runtime_unavailable"],
                      warnings=["Xử lý trên máy, không gửi ảnh ra ngoài. CPU có thể cần nhiều phút; tiến độ hiển thị theo từng bước."])
        result["validation_metrics"] = {"local_runtime_configured":True,"local_runtime_ready":bool(local.get("configured")),"local_composite_fallback":False}
    return result


@router.post("/jobs", status_code=202)
def create_local_tryon_job(person_image: UploadFile = File(...), garment_image: UploadFile | None = File(None),
                          garment_image_url: Annotated[str, Form(max_length=1024)] = "",
                          category: Annotated[str, Form(max_length=32)] = "auto",
                          garment_name: Annotated[str, Form(max_length=240)] = ""):
    images=[]
    try:
        person=decode_upload(person_image.file,person_image.content_type);images.append(person)
        if garment_image is not None and garment_image.filename:
            garment=decode_upload(garment_image.file,garment_image.content_type)
        elif garment_image_url:
            garment=load_garment_image_from_url(garment_image_url)
        else:
            raise UploadInputError(422,"missing_garment_image","Vui lòng chọn ảnh trang phục.")
        images.append(garment)
        if category not in ("auto","upper","lower","dress"):
            raise UploadInputError(422,"invalid_category","Loại trang phục không hợp lệ.")
        slot=resolve_tryon_category(category,garment_name,garment.height/max(1,garment.width))
        return local_fashn_client.create_job(person,garment,slot,garment_name)
    except UploadInputError as exc:
        raise HTTPException(exc.status,detail={"code":exc.code,"message":exc.message}) from exc
    finally:
        for im in images: im.close()
        for upload in (person_image,garment_image):
            if upload is not None: upload.file.close()


@router.get("/jobs/{job_id}")
def get_local_tryon_job(job_id: str):
    return local_fashn_client.job_request("GET",job_id)


@router.delete("/jobs/{job_id}")
def cancel_local_tryon_job(job_id: str):
    return local_fashn_client.job_request("DELETE",job_id)


@router.post(
    "",
    response_model=TryOn2DResponse,
    summary="Generate a 2D pose-warped & neural-refined try-on preview for upper, lower, or dress items",
)
def generate_tryon_2d(
    person_image: UploadFile = File(...),
    garment_image: UploadFile | None = File(None),
    garment_image_url: Annotated[str, Form(max_length=1024)] = "",
    category: Annotated[str, Form(max_length=32)] = "auto",
    garment_name: Annotated[str, Form(max_length=240)] = "",
    hf_token: Annotated[str, Form(max_length=256)] = "",
    service=Depends(get_tryon_2d_service),
    vision_service=Depends(get_vision_service),
):
    decoded_images = []
    try:
        person_pil = decode_upload(person_image.file, person_image.content_type)
        decoded_images.append(person_pil)

        has_garment_file = bool(garment_image is not None and garment_image.filename)
        clean_url = (garment_image_url or "").strip()
        if has_garment_file and garment_image is not None:
            garment_pil = decode_upload(garment_image.file, garment_image.content_type)
            decoded_images.append(garment_pil)
        elif clean_url:
            garment_pil = load_garment_image_from_url(clean_url)
            decoded_images.append(garment_pil)
        else:
            raise UploadInputError(422, "missing_garment_image", "Vui lòng chọn ảnh trang phục hoặc cung cấp URL ảnh.")

        normalized_cat = (category or "auto").strip().lower()
        if normalized_cat not in ("auto", "upper", "lower", "dress"):
            raise UploadInputError(422, "invalid_category", "category must be one of: auto, upper, lower, dress")

        return service.generate(
            person_image=person_pil,
            garment_image=garment_pil,
            vision_service=vision_service,
            category=normalized_cat,
            garment_name=garment_name,
            hf_token=hf_token.strip() or None,
        )
    except UploadInputError as exc:
        raise HTTPException(exc.status, detail={"code": exc.code, "message": exc.message}) from exc
    except TryOn2DUnavailableError as exc:
        raise HTTPException(
            503,
            detail={
                "code": "try_on_2d_unavailable",
                "message": str(exc),
                "status": exc.status_report,
            },
        ) from exc
    except ModelUnavailableError as exc:
        logger.exception("Vision model unavailable during 2D try-on")
        raise HTTPException(503, detail={"code": "vision_model_unavailable", "message": "Pose/Segmentation weights are unavailable"}) from exc
    except Exception as exc:
        logger.exception("2D Try-On inference failed")
        raise HTTPException(500, detail={"code": "try_on_2d_failed", "message": "Không thể ghép ảnh mặc thử 2D; vui lòng thử ảnh rõ nét hơn."}) from exc
    finally:
        for im in decoded_images:
            im.close()
        for up in (person_image, garment_image):
            if up is not None and getattr(up, "file", None) is not None:
                up.file.close()
