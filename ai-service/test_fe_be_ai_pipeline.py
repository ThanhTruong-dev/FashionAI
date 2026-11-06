"""
End-to-End Pipeline Verification Script:
Simulates Frontend requests going to Backend C# (http://127.0.0.1:5005/api/v1/recommendations/analyze)
which pulls products from SQL Server and proxies to FastAPI (http://127.0.0.1:8000).

Tests:
1. 3 Số đo (Measurements only) -> AI 3.4 rule -> AI 3.5 Random Forest
2. Ảnh (Image only) -> AI 3.4 vision -> AI 3.5 Random Forest
3. Ảnh + 3 Số đo (Hybrid fusion) -> AI 3.4 fusion -> AI 3.5 Random Forest
"""
import io
import json
import sys
from pathlib import Path
import urllib.request
import urllib.error

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BACKEND_URL = "http://127.0.0.1:5005/api/v1"
FASTAPI_URL = "http://127.0.0.1:8000"

from PIL import Image

def create_test_image_bytes():
    stream = io.BytesIO()
    # Create a simple portrait test image
    img = Image.new("RGB", (256, 512), color=(200, 200, 200))
    img.save(stream, format="JPEG")
    return stream.getvalue()

def build_multipart(fields: dict, files: dict):
    boundary = "----WebKitFormBoundary7MA4YWxkTrZu0gW"
    body = bytearray()
    
    for key, value in fields.items():
        body.extend(f"--{boundary}\r\n".encode("utf-8"))
        body.extend(f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode("utf-8"))
        body.extend(f"{value}\r\n".encode("utf-8"))
        
    for key, (filename, content, content_type) in files.items():
        body.extend(f"--{boundary}\r\n".encode("utf-8"))
        body.extend(f'Content-Disposition: form-data; name="{key}"; filename="{filename}"\r\n'.encode("utf-8"))
        body.extend(f"Content-Type: {content_type}\r\n\r\n".encode("utf-8"))
        body.extend(content)
        body.extend(b"\r\n")
        
    body.extend(f"--{boundary}--\r\n".encode("utf-8"))
    return boundary, bytes(body)

def send_request(endpoint: str, fields: dict, files: dict):
    boundary, body = build_multipart(fields, files)
    url = f"{BACKEND_URL}{endpoint}"
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "User-Agent": "FashionAI-Frontend-Test"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw)
    except urllib.error.HTTPError as e:
        raw_err = e.read().decode("utf-8")
        return e.code, json.loads(raw_err) if "{" in raw_err else raw_err

def main():
    print("=" * 80)
    print("FASHIONAI E2E TEST: FRONTEND -> BACKEND C# -> AI 3.4 -> AI 3.5 RANDOM FOREST")
    print("=" * 80)

    # -------------------------------------------------------------
    # TEST 1: Số đo 3 vòng (Measurements only: 90 - 62 - 92 -> Hourglass)
    # -------------------------------------------------------------
    print("\n[TEST 1] CHỈ DÙNG 3 SỐ ĐO (90 - 62 - 92):")
    fields_1 = {
        "bust": "90",
        "waist": "62",
        "hip": "92",
        "measurements": json.dumps({"bust": 90.0, "waist": 62.0, "hip": 92.0}),
        "preferences": json.dumps({"product_types": [], "colours": [], "keywords": []}),
        "filters": json.dumps({}),
        "source": "all",
        "limit": "100"
    }
    status_1, data_1 = send_request("/recommendations/analyze", fields_1, {})
    print(f"HTTP Status: {status_1}")
    if status_1 == 200 and data_1.get("success"):
        res = data_1["data"]
        print(f"AI 3.4 Predicted Shape: {res.get('body_shape')} (source: {res.get('body_shape_source')})")
        print(f"AI 3.5 Engine Version:  {res.get('engine_version')}")
        print(f"Score is Probability:   {res.get('score_is_probability')}")
        print(f"Total Ranked Items:     {len(res.get('items', []))}")
        for idx, item in enumerate(res.get("items", [])[:3], 1):
            print(f"  Top {idx}: {item.get('product_id')} | Suitability: {item.get('score_breakdown', {}).get('ml_suitability_score')} | Score: {item.get('score')}")
            print(f"         Lý do: {item.get('reason')}")
    else:
        print(f"Lỗi: {data_1}")

    # -------------------------------------------------------------
    # TEST 2: Chỉ dùng ảnh toàn thân (Image only)
    # -------------------------------------------------------------
    print("\n[TEST 2] CHỈ DÙNG ẢNH TOÀN THÂN (Image only):")
    img_bytes = create_test_image_bytes()
    fields_2 = {
        "preferences": json.dumps({}),
        "filters": json.dumps({}),
        "source": "all",
        "limit": "100"
    }
    files_2 = {
        "image": ("user_outfit.jpg", img_bytes, "image/jpeg")
    }
    status_2, data_2 = send_request("/recommendations/analyze", fields_2, files_2)
    print(f"HTTP Status: {status_2}")
    if status_2 == 200 and data_2.get("success"):
        res = data_2["data"]
        print(f"AI 3.4 Predicted Shape: {res.get('body_shape')} (confidence: {res.get('analysis', {}).get('confidence')})")
        print(f"AI 3.5 Engine Version:  {res.get('engine_version')}")
        print(f"Score is Probability:   {res.get('score_is_probability')}")
        for idx, item in enumerate(res.get("items", [])[:3], 1):
            print(f"  Top {idx}: {item.get('product_id')} | Suitability: {item.get('score_breakdown', {}).get('ml_suitability_score')} | Score: {item.get('score')}")
            print(f"         Lý do: {item.get('reason')}")
    else:
        print(f"Lỗi: {data_2}")

    # -------------------------------------------------------------
    # TEST 3: Kết hợp Ảnh + 3 Số đo (Hybrid Fusion: 96 - 82 - 90 -> Apple)
    # -------------------------------------------------------------
    print("\n[TEST 3] KẾT HỢP ẢNH + 3 SỐ ĐO (Hybrid Fusion: 96 - 82 - 90):")
    fields_3 = {
        "bust": "96",
        "waist": "82",
        "hip": "90",
        "measurements": json.dumps({"bust": 96.0, "waist": 82.0, "hip": 90.0}),
        "preferences": json.dumps({}),
        "filters": json.dumps({}),
        "source": "all",
        "limit": "100"
    }
    files_3 = {
        "image": ("user_outfit.jpg", img_bytes, "image/jpeg")
    }
    status_3, data_3 = send_request("/recommendations/analyze", fields_3, files_3)
    print(f"HTTP Status: {status_3}")
    if status_3 == 200 and data_3.get("success"):
        res = data_3["data"]
        print(f"AI 3.4 Predicted Shape: {res.get('body_shape')} (method: {res.get('analysis', {}).get('analysis_method')})")
        print(f"AI 3.5 Engine Version:  {res.get('engine_version')}")
        print(f"Score is Probability:   {res.get('score_is_probability')}")
        for idx, item in enumerate(res.get("items", [])[:3], 1):
            print(f"  Top {idx}: {item.get('product_id')} | Suitability: {item.get('score_breakdown', {}).get('ml_suitability_score')} | Score: {item.get('score')}")
            print(f"         Lý do: {item.get('reason')}")
    else:
        print(f"Lỗi: {data_3}")

    print("\n" + "=" * 80)
    print("✓ HOÀN THÀNH KIỂM THỬ E2E: FRONTEND CONTRACT -> C# BACKEND -> AI 3.4 -> AI 3.5")
    print("=" * 80)

if __name__ == "__main__":
    main()

