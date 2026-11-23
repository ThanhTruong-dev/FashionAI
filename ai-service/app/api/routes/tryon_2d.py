"""FastAPI routes for Cloud 2D Virtual Try-On (`/v1/try-on-2d`)."""
from __future__ import annotations

import logging
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from app.services.analyze_recommend_service import UploadInputError
from app.services.tryon_2d_service import TryOn2DService

router = APIRouter(prefix="/v1/try-on-2d", tags=["try-on-2d"])
logger = logging.getLogger(__name__)


def get_tryon_2d_service(request: Request) -> TryOn2DService:
    svc = getattr(request.app.state, "tryon_2d_service", None)
    if svc is None:
        svc = TryOn2DService()
        request.app.state.tryon_2d_service = svc
    return svc


@router.get("/status", summary="Check Cloud 2D Virtual Try-On API availability")
def tryon_2d_status(request: Request):
    return get_tryon_2d_service(request).get_status()


@router.post("", summary="Synthesize 2D Virtual Try-On image from person image + garment image")
def generate_tryon_2d(
    request: Request,
    person_image: UploadFile = File(...),
    garment_image: UploadFile = File(...),
    category: str = Form("auto"),
    garment_name: str = Form(""),
):
    try:
        person_bytes = person_image.file.read()
        garment_bytes = garment_image.file.read()
        svc = get_tryon_2d_service(request)
        return svc.generate_tryon(
            person_bytes=person_bytes,
            person_content_type=person_image.content_type,
            garment_bytes=garment_bytes,
            garment_content_type=garment_image.content_type,
            category=category,
            garment_name=garment_name,
        )
    except UploadInputError as exc:
        raise HTTPException(status_code=exc.status, detail={"code": exc.code, "message": exc.message}) from exc
    except Exception as exc:
        logger.exception("2D Virtual Try-On failed")
        raise HTTPException(
            status_code=500,
            detail={"code": "tryon_2d_failed", "message": "Không thể xử lý ghép ảnh mặc thử 2D. Vui lòng thử lại."},
        ) from exc
    finally:
        if person_image and person_image.file:
            person_image.file.close()
        if garment_image and garment_image.file:
            garment_image.file.close()
