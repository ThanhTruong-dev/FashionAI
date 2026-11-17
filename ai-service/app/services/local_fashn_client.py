"""Private transport to an optional local FASHN worker; never sends photos to cloud."""
from io import BytesIO
import os
from pathlib import Path
import re

import requests
from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[2]


def configured() -> bool:
    return bool(os.environ.get("LOCAL_FASHN_BASE_URL", "").strip())


def _headers():
    path = Path(os.environ.get("LOCAL_FASHN_KEY_FILE", str(ROOT / "uploads/local_fashn_runtime.key")))
    try:
        key = path.read_text(encoding="utf8").strip()
    except OSError:
        key = ""
    if not key:
        raise HTTPException(503, detail={"code":"local_try_on_not_configured", "message":"Chưa cấu hình kết nối tới model thử đồ local. Hãy khởi động dịch vụ FASHN trên máy."})
    return {"X-Local-Fashn-Key": key}


def request_worker(method, path, **kwargs):
    base = os.environ.get("LOCAL_FASHN_BASE_URL", "").strip().rstrip("/")
    if not base:
        raise HTTPException(503, detail={"code":"local_try_on_not_configured", "message":"Model thử đồ local chưa được cấu hình."})
    try:
        with requests.Session() as session:
            session.trust_env = False
            response = session.request(method, base + path, headers=_headers(), timeout=(3, 30), **kwargs)
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise HTTPException(503, detail={"code":"local_try_on_unavailable", "message":"Chưa kết nối được dịch vụ FASHN local. Khởi động scripts/Start-LocalFashn.ps1 rồi thử lại."}) from exc
    if response.status_code >= 400:
        detail = payload.get("detail", {}) if isinstance(payload, dict) else {}
        if not isinstance(detail, dict): detail = {}
        raise HTTPException(response.status_code, detail={"code":detail.get("code", "local_try_on_failed"), "message":detail.get("message", "Dịch vụ thử đồ local chưa xử lý được yêu cầu.")})
    return payload


def local_status():
    try:
        return request_worker("GET", "/status")
    except HTTPException as exc:
        return {"configured":False,"message":exc.detail.get("message", "Dịch vụ local chưa sẵn sàng.")}


def create_job(person, garment, category, garment_name):
    p, g = BytesIO(), BytesIO()
    person.save(p,format="PNG"); garment.save(g,format="PNG")
    return request_worker("POST", "/jobs", files={"person_image":("person.png",p.getvalue(),"image/png"), "garment_image":("garment.png",g.getvalue(),"image/png")}, data={"category":category, "garment_name":garment_name})


def job_request(method, job_id):
    if not re.fullmatch(r"[0-9a-f]{32}", job_id):
        raise HTTPException(422,detail={"code":"invalid_job_id","message":"Mã yêu cầu không hợp lệ."})
    return request_worker(method, "/jobs/" + job_id)
