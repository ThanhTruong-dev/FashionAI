"""Authenticated host-only bridge to the offline FASHN CPU worker.

Start from ai-service with its existing interpreter:
python -m uvicorn experiments.local_fashn_cpu.server:app --host 0.0.0.0 --port 18001
"""
from __future__ import annotations

import base64
from contextlib import asynccontextmanager
import hmac
import hashlib
import json
import os
from io import BytesIO
import logging
from pathlib import Path
from threading import Lock
from typing import Annotated, Any, Literal
from uuid import uuid4

from fastapi import FastAPI, File, Form, HTTPException, Path as PathParameter, Request, UploadFile
from fastapi.responses import JSONResponse
from PIL import Image

from app.schemas.vision import TryOn2DResponse
from app.services.analyze_recommend_service import UploadInputError
from app.services.local_fashn_runtime import LocalFashnBusyError, LocalFashnRuntime, SERVICE_ROOT
from app.services.upload_images import decode_upload

logger = logging.getLogger(__name__)
JOB_PATTERN = r"^[0-9a-f]{32}$"
PUBLIC_CATEGORIES = {"tops": "upper", "bottoms": "lower", "one-pieces": "dress",
                     "upper": "upper", "lower": "lower", "dress": "dress"}


CACHE_PIPELINE_VERSION = "fashn-v1.5-local-2026-11-15-v1"


def canonical_png_bytes(image: Image.Image) -> bytes:
    """Encode the same decoded RGB pixels used as the worker input."""
    buffer = BytesIO()
    image.convert("RGB").save(buffer, format="PNG")
    return buffer.getvalue()


def content_cache_key(person_png: bytes, garment_png: bytes, category: str, *, dynamic_int8: bool = False) -> str:
    """Content-address the ordered image pair and all fixed inference settings."""
    options = {"pipeline_version": CACHE_PIPELINE_VERSION,
               "person_sha256": hashlib.sha256(person_png).hexdigest(),
               "garment_sha256": hashlib.sha256(garment_png).hexdigest(),
               "category": PUBLIC_CATEGORIES[category], "steps": 20, "seed": 42, "guidance_scale": 1.5,
               "segmentation_free": True, "garment_photo_type": "flat-lay",
               "quantization_version": "dynamic_int8_linear_v1" if dynamic_int8 else "float32_v1"}
    return hashlib.sha256(json.dumps(options, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def write_cache_entry(cache_dir: Path, cache_key: str, job_id: str) -> None:
    """Local provisioning helper; reading the entry still verifies the real result."""
    if len(cache_key) != 64 or any(c not in "0123456789abcdef" for c in cache_key):
        raise ValueError("Invalid content cache key")
    if len(job_id) != 32 or any(c not in "0123456789abcdef" for c in job_id):
        raise ValueError("Invalid job id")
    cache_dir = Path(cache_dir).resolve()
    cache_dir.mkdir(parents=True, exist_ok=True)
    destination = cache_dir / (cache_key + ".json")
    temporary = cache_dir / (cache_key + ".tmp")
    temporary.write_text(json.dumps({"cache_key": cache_key, "job_id": job_id}), encoding="utf-8")
    os.replace(temporary, destination)


def cached_job(cache_dir: Path, cache_key: str, runtime: LocalFashnRuntime, *, dynamic_int8: bool = False) -> dict[str, Any] | None:
    try:
        entry = json.loads((cache_dir / (cache_key + ".json")).read_text(encoding="utf-8"))
        if entry.get("cache_key") != cache_key:
            return None
        job_id = entry["job_id"]
        if len(job_id) != 32 or any(c not in "0123456789abcdef" for c in job_id):
            return None
        state = runtime.get(job_id)
        if state.get("status") == "succeeded":
            expected_quantization = "dynamic_int8_linear" if dynamic_int8 else "none"
            if (state.get("steps") != 20 or state.get("seed") != 42 or state.get("guidance_scale") != 1.5
                    or state.get("quantization", "none") != expected_quantization):
                return None
            _public_result(state, runtime)
            return state
        if state.get("status") in {"queued", "running"} and runtime.is_active(job_id):
            return state
    except (KeyError, OSError, TypeError, ValueError):
        pass
    return None


def _public_result(state: dict[str, Any], runtime: LocalFashnRuntime) -> dict[str, Any]:
    if state.get("real_inference_verified") is not True:
        raise ValueError("The worker has not verified genuine inference")
    expected = (runtime.config.jobs_dir / state["job_id"] / "result.png").resolve()
    if Path(state.get("output_path") or "").resolve() != expected:
        raise ValueError("The result does not belong to this job")
    raw = expected.read_bytes()
    if hashlib.sha256(raw).hexdigest() != state.get("output_sha256"):
        raise ValueError("The generated image does not match the worker report")
    with Image.open(BytesIO(raw)) as image:
        if image.format != "PNG":
            raise ValueError("The result must be a generated PNG")
        width, height = image.size
        image.verify()
    result = TryOn2DResponse(
        status="ok", model_id="fashn_local_v1_5", model_version="FASHN-VTON 1.5 (local CPU)",
        training_mode="official_pretrained_weights",
        category_used=PUBLIC_CATEGORIES[state["category"]], garment_extraction_mode="fashn_local_v1_5",
        inference_ms=round(float(state.get("inference_seconds", state.get("elapsed_seconds", 0))) * 1000),
        image_width=width, image_height=height, result_image_base64=base64.b64encode(raw).decode("ascii"),
        warped_garment_base64="",
        warnings=["Ảnh được tạo trên CPU của máy này; quá trình có thể mất nhiều phút.",
                  "Ảnh mô phỏng không xác định số đo hoặc độ vừa vặn thực tế."])
    return result.model_dump()


def public_snapshot(state: dict[str, Any], runtime: LocalFashnRuntime) -> dict[str, Any]:
    status = state.get("status", "failed")
    stage = state.get("stage", "unknown")
    messages = {"queued": "Đã nhận yêu cầu tạo ảnh.", "succeeded": "Đã tạo ảnh mặc thử.",
                "cancelled": "Đã hủy tạo ảnh.", "failed": "Không thể hoàn tất tạo ảnh trên máy này."}
    progress_messages = {"starting": "Đang khởi động tác vụ.", "preflight": "Đang kiểm tra mô hình và bộ nhớ.",
                         "loading_model": "Đang tải mô hình vào bộ nhớ.",
                         "quantizing_model": "Đang chuẩn bị mô hình cho CPU.",
                         "generating": "Đang phân tích ảnh và trang phục.", "sampling": "Đang tạo ảnh mặc thử."}
    message = progress_messages.get(stage, "Đang tạo ảnh mặc thử.") if status == "running" else messages.get(status, messages["failed"])
    if status == "failed" and state.get("error_type") == "MemoryError":
        message = "Bộ nhớ khả dụng chưa đủ để tải mô hình; hãy đóng bớt ứng dụng và thử lại."
    public = {"job_id": state["job_id"], "status": status, "stage": stage,
              "completed_steps": int(state.get("completed_steps", 0)),
              "total_steps": int(state.get("total_steps", state.get("steps", 20))),
              "elapsed_seconds": round(float(state.get("elapsed_seconds", 0)), 3), "message": message}
    if status == "succeeded":
        try:
            public["result"] = _public_result(state, runtime)
        except (KeyError, OSError, ValueError):
            logger.exception("Local FASHN output validation failed")
            public.update(status="failed", stage="result_unavailable", message="Ảnh kết quả không khả dụng; vui lòng tạo lại.")
    return public


def create_app(*, runtime: LocalFashnRuntime | None = None, key_path: Path | None = None,
               inputs_dir: Path | None = None, cache_dir: Path | None = None) -> FastAPI:
    key_path = Path(key_path or SERVICE_ROOT / "uploads/local_fashn_runtime.key").resolve()
    inputs_dir = Path(inputs_dir or SERVICE_ROOT / "uploads/local_fashn_inputs").resolve()
    cache_dir = Path(cache_dir or SERVICE_ROOT / "uploads/local_fashn_cache").resolve()
    submission_lock = Lock()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        try:
            secret = key_path.read_text(encoding="utf-8-sig").strip()
        except OSError as exc:
            raise RuntimeError("The local FASHN authentication key file is unavailable") from exc
        if len(secret) < 32 or len(secret) > 256:
            raise RuntimeError("The local FASHN authentication key must contain 32 to 256 characters")
        application.state.local_key = secret.encode("utf-8")
        application.state.runtime = runtime if runtime is not None else LocalFashnRuntime()
        inputs_dir.mkdir(parents=True, exist_ok=True)
        yield

    application = FastAPI(title="Local FASHN Worker", lifespan=lifespan,
                          docs_url=None, redoc_url=None, openapi_url=None)

    @application.middleware("http")
    async def authenticate(request: Request, call_next):
        supplied = request.headers.get("X-Local-Fashn-Key", "").encode("utf-8")
        expected = getattr(request.app.state, "local_key", b"")
        if not expected or not hmac.compare_digest(supplied, expected):
            return JSONResponse(status_code=401, content={"detail": {"code": "unauthorized", "message": "Local worker authentication required"}})
        return await call_next(request)

    @application.get("/health")
    def health():
        return {"status": "ok", "service": "fashn_local", "device": "cpu"}

    @application.get("/status")
    def status(request: Request):
        state = request.app.state.runtime.readiness()
        return {"configured": bool(state.get("configured")), "device": "cpu", "model_id": "fashn_local_v1_5",
                "available_memory_gib": state.get("available_memory_gib"),
                "min_available_memory_gib": state.get("min_available_memory_gib"),
                "memory_sufficient": bool(state.get("memory_sufficient")), "busy": bool(state.get("busy")),
                "missing_asset_count": len(state.get("missing_assets", [])),
                "invalid_asset_count": len(state.get("invalid_assets", [])),
                "missing_dependency_count": len(state.get("missing_dependencies", [])),
                "supported_categories": ["upper", "lower", "dress"], "external_inference": False}

    @application.post("/jobs", status_code=202)
    def create_job(request: Request, person_image: UploadFile = File(...), garment_image: UploadFile = File(...),
                   category: Annotated[Literal["upper", "lower", "dress"], Form()] = "upper",
                   garment_name: Annotated[str, Form(max_length=240)] = ""):
        decoded = []
        folder = None
        started = False
        try:
            for upload in (person_image, garment_image):
                decoded.append(decode_upload(upload.file, upload.content_type))
            person_png, garment_png = (canonical_png_bytes(image) for image in decoded)
            worker = request.app.state.runtime
            key = content_cache_key(person_png, garment_png, category,
                                    dynamic_int8=getattr(worker.config, "dynamic_int8", False))
            with submission_lock:
                cached = cached_job(cache_dir, key, worker, dynamic_int8=getattr(worker.config, "dynamic_int8", False))
                if cached is not None:
                    return public_snapshot(cached, worker)
                folder = (inputs_dir / uuid4().hex).resolve()
                if folder.parent != inputs_dir:
                    raise RuntimeError("Invalid local input directory")
                folder.mkdir(exist_ok=False)
                person_path, garment_path = folder / "person.png", folder / "garment.png"
                person_path.write_bytes(person_png)
                garment_path.write_bytes(garment_png)
                # garment_name is application metadata; the image conditions inference.
                state = worker.start(person_path=person_path, garment_path=garment_path,
                                     category=category, garment_photo_type="flat-lay", steps=20)
                started = True
                try:
                    write_cache_entry(cache_dir, key, state["job_id"])
                except OSError:
                    logger.exception("Unable to persist the local FASHN cache entry")
            return public_snapshot(state, worker)
        except UploadInputError as exc:
            raise HTTPException(exc.status, detail={"code": exc.code, "message": exc.message}) from exc
        except LocalFashnBusyError as exc:
            raise HTTPException(429, detail={"code": "local_worker_busy", "message": "Một tác vụ tạo ảnh đang chạy; hãy chờ hoặc hủy tác vụ đó."}) from exc
        except FileNotFoundError as exc:
            raise HTTPException(503, detail={"code": "local_worker_unavailable", "message": "Mô hình hoặc thư viện cục bộ chưa sẵn sàng."}) from exc
        except OSError as exc:
            logger.exception("Unable to start local FASHN worker")
            raise HTTPException(503, detail={"code": "local_worker_unavailable", "message": "Không thể khởi động tác vụ tạo ảnh cục bộ."}) from exc
        finally:
            for image in decoded:
                image.close()
            for upload in (person_image, garment_image):
                upload.file.close()
            if folder is not None and not started:
                # Delete only the two files created above, under the verified input root.
                if folder.parent == inputs_dir and folder.is_relative_to(inputs_dir):
                    for name in ("person.png", "garment.png"):
                        (folder / name).unlink(missing_ok=True)
                    folder.rmdir()

    def lookup(request: Request, job_id: str, *, cancel: bool = False):
        try:
            worker = request.app.state.runtime
            state = worker.cancel(job_id) if cancel else worker.get(job_id)
            return public_snapshot(state, worker)
        except (KeyError, ValueError) as exc:
            raise HTTPException(404, detail={"code": "job_not_found", "message": "Không tìm thấy tác vụ."}) from exc
        except (OSError, RuntimeError) as exc:
            logger.exception("Unable to access local FASHN job")
            raise HTTPException(503, detail={"code": "local_job_unavailable", "message": "Tác vụ cục bộ tạm thời không khả dụng."}) from exc

    @application.get("/jobs/{job_id}")
    def get_job(request: Request, job_id: Annotated[str, PathParameter(pattern=JOB_PATTERN)]):
        return lookup(request, job_id)

    @application.delete("/jobs/{job_id}")
    def cancel_job(request: Request, job_id: Annotated[str, PathParameter(pattern=JOB_PATTERN)]):
        return lookup(request, job_id, cancel=True)

    return application


app = create_app()
