import json
import sys
import urllib.request
from pathlib import Path
import httpx

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_URL = "http://127.0.0.1:8000"

# Sample products payload for recommendation
sample_products = [
    {
        "product_id": "test_p1",
        "source": "sql_server",
        "name": "Đầm ôm eo thanh lịch",
        "category": "Váy / Đầm",
        "price": 450000.0,
        "availability": "available",
        "attributes": {
            "product_type_name": "Dress",
            "detail_desc": "Đầm thắt eo dáng xòe tôn vinh đường cong đồng hồ cát",
            "styles": ["thanh lịch"],
            "occasions": ["đi làm"]
        }
    },
    {
        "product_id": "test_p2",
        "source": "sql_server",
        "name": "Áo sơ mi suông rộng",
        "category": "Áo",
        "price": 320000.0,
        "availability": "available",
        "attributes": {
            "product_type_name": "Shirt",
            "detail_desc": "Áo form rộng thoải mái che khuyết điểm bụng",
            "styles": ["tối giản"],
            "occasions": ["đi làm"]
        }
    }
]

client = httpx.Client(base_url=BASE_URL, timeout=15.0)

test_img_path = Path("ai-service/uploads/body_test_01.jpg")
if not test_img_path.exists():
    # search any jpg
    matches = list(Path("ai-service/datasets").glob("**/*.jpg"))
    test_img_path = matches[0]

print("Using test image:", test_img_path)

print("\n--- TEST CASE 1: CHỈ CÓ SỐ ĐO (MEASUREMENTS ONLY - HOURGLASS: 88/64/90) ---")
res1 = client.post(
    "/v1/analyze-and-recommend",
    data={
        "products": json.dumps(sample_products),
        "measurements": json.dumps({"bust": 88.0, "waist": 64.0, "hip": 90.0}),
    }
)
print("Status:", res1.status_code)
d1 = res1.json()
print("Body Shape:", d1.get("body_shape"))
print("Body Shape Source:", d1.get("body_shape_source"))
print("Shape Verified:", d1.get("shape_verified"))
print("Analysis Method:", d1.get("analysis", {}).get("analysis_method"))
print("Confidence:", d1.get("analysis", {}).get("confidence"))
print("Reasons:", d1.get("analysis", {}).get("unknown_reasons") or d1.get("analysis", {}).get("warnings"))
assert res1.status_code == 200
assert d1["body_shape"] == "hourglass"
assert d1["body_shape_source"] == "measurements"
assert d1["shape_verified"] is False  # Cannot verify self-reported tape measurements

print("\n--- TEST CASE 2: CHỈ CÓ ẢNH (IMAGE ONLY) ---")
with open(test_img_path, "rb") as f:
    res2 = client.post(
        "/v1/analyze-and-recommend",
        data={"products": json.dumps(sample_products)},
        files={"image": (test_img_path.name, f, "image/jpeg")}
    )
print("Status:", res2.status_code)
d2 = res2.json()
print("Body Shape:", d2.get("body_shape"))
print("Body Shape Source:", d2.get("body_shape_source"))
print("Analysis Method:", d2.get("analysis", {}).get("analysis_method"))
print("Confidence:", d2.get("analysis", {}).get("confidence"))
assert res2.status_code == 200
assert d2["body_shape_source"] == "predicted"

print("\n--- TEST CASE 3: CẢ ẢNH VÀ SỐ ĐO (BOTH - HYBRID FUSION) ---")
with open(test_img_path, "rb") as f:
    res3 = client.post(
        "/v1/analyze-and-recommend",
        data={
            "products": json.dumps(sample_products),
            "measurements": json.dumps({"bust": 92.0, "waist": 62.0, "hip": 94.0}), # Strong Hourglass
        },
        files={"image": (test_img_path.name, f, "image/jpeg")}
    )
print("Status:", res3.status_code)
d3 = res3.json()
print("Body Shape:", d3.get("body_shape"))
print("Body Shape Source:", d3.get("body_shape_source"))
print("Analysis Method:", d3.get("analysis", {}).get("analysis_method"))
print("Confidence:", d3.get("analysis", {}).get("confidence"))
print("Warnings:", d3.get("analysis", {}).get("warnings"))
assert res3.status_code == 200
assert d3["body_shape_source"] == "hybrid"
assert d3["analysis"]["analysis_method"] == "hybrid_fusion"

print("\n--- TEST CASE 4: SỐ ĐO BỊ SAI / VƯỢT QUÁ GIỚI HẠN (OUT OF BOUNDS: WAIST = 10cm) ---")
res4 = client.post(
    "/v1/analyze-and-recommend",
    data={
        "products": json.dumps(sample_products),
        "measurements": json.dumps({"bust": 90.0, "waist": 10.0, "hip": 92.0}),
    }
)
print("Status:", res4.status_code)
d4 = res4.json()
print("Body Shape:", d4.get("body_shape"))
print("Warnings:", d4.get("analysis", {}).get("warnings"))
assert res4.status_code == 200
assert d4["body_shape"] == "unknown"

print("\n--- TEST CASE 5: KHÔNG CÓ CẢ ẢNH LẪN SỐ ĐO (NEITHER - 422 ERROR) ---")
res5 = client.post(
    "/v1/analyze-and-recommend",
    data={"products": json.dumps(sample_products)}
)
print("Status:", res5.status_code)
print("Detail:", res5.json())
assert res5.status_code == 422
assert res5.json()["detail"]["code"] == "missing_input"

print("\n>>> TẤT CẢ 5 TEST CASES FASTAPI ĐỀU PASS 100%! <<<")
