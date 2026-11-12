import csv
import io
from pathlib import Path
import time
from PIL import Image
import requests

BASE_URL = "http://127.0.0.1:8000"

# Case 1: Valid clean image
valid_img_path = (
    "ai-service/datasets/body_shape_classification/cleaned_v1/test/apple/"
    "apple_29_jpg.rf.6c2638f40c1bdac00194d802e35835b5.jpg"
)

# Case 2: Non-person (synthetic blank/colored square)
blank = Image.new("RGB", (256, 256), color=(70, 130, 180))
blank_buf = io.BytesIO()
blank.save(blank_buf, format="JPEG")
blank_bytes = blank_buf.getvalue()

# Load CSV to pick multi-person and cropped images
audit_csv = "ai-service/datasets/body_shape_classification/body_shape_audit_344.csv"
with open(audit_csv, encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

# Case 3: Multi-person image
multi_rows = [r for r in rows if r["phan_loai"] == "Không phù hợp (Nhiều người)"]
multi_img_path = multi_rows[0]["duong_dan_tuyet_doi"]

# Case 4: Cropped images
cropped_rows = [r for r in rows if r["phan_loai"] == "Không phù hợp (Thiếu khớp COCO)"]
cropped_img_path = cropped_rows[0]["duong_dan_tuyet_doi"]

cases = [
    ("Case 1: Ảnh hợp lệ (Valid Person)", valid_img_path, None),
    ("Case 2: Ảnh sai (Non-person / Blank)", None, blank_bytes),
    ("Case 3: Ảnh nhiều người (Multi-person)", multi_img_path, None),
    ("Case 4: Ảnh bị cắt (Cropped / Insufficient Body)", cropped_img_path, None),
]

print("=== KIỂM THỬ PIPELINE & API FASTAPI (HTTP THỰC TẾ) ===\n")
for name, p, b in cases:
    t0 = time.time()
    if p:
        with open(p, "rb") as f:
            resp = requests.post(
                f"{BASE_URL}/analyze-and-recommend",
                files={"image": ("sample.jpg", f, "image/jpeg")},
            )
    else:
        resp = requests.post(
            f"{BASE_URL}/analyze-and-recommend",
            files={"image": ("sample.jpg", b, "image/jpeg")},
        )
    dur = time.time() - t0

    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    data = resp.json()
    print(f"Test: {name}")
    print(f"  Status Code: {resp.status_code} ({dur:.3f}s)")
    print(f"  Predicted Shape: {data.get('predicted_shape')}")
    print(f"  Confidence: {data.get('confidence')}")
    print(f"  Reliability: {data.get('reliability_level')}")
    print(f"  Image Status: {data.get('image_processing', {}).get('status')}")
    print(f"  Image Reasons: {data.get('image_processing', {}).get('reasons')}")
    print(f"  Unknown Reasons: {data.get('unknown_reasons')}")
    print(f"  Shape Verified: {data.get('shape_verified')}")
    print(f"  Warnings count: {len(data.get('warnings', []))}")
    print("-" * 60)

