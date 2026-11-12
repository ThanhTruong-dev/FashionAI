"""
Live Verification Script for FashionAI AI 3.5 Recommendation FastAPI Integration
Runs realistic test scenarios and prints detailed outputs for all 5 body shapes,
feature flag modes, fallback handling, and AI 3.4 fusion.
"""
import sys
import json
import os
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "training" / "recommendation_scorer_v1"))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from fastapi.testclient import TestClient
from app.main import app

# 10 Realistic Products (Shopee + SQL Server)
CANDIDATE_PRODUCTS = [
    {
        "product_id": "SP_01_DRESS_WRAP",
        "source": "external",
        "marketplace": "shopee",
        "name": "Đầm voan hoa nhí cổ chữ V vạt chéo dáng xòe A-line",
        "category": "Váy / Đầm",
        "attributes": {
            "product_type_name": "Dress",
            "colour_group_name": "Vàng kem",
            "graphical_appearance_name": "Hoa nhí",
            "detail_desc": "Thiết kế vạt chéo wrapover cổ chữ V sâu thanh thoát, có đai nơ thắt eo, chân váy xòe chữ A che bụng và đùi to cực đỉnh.",
            "styles": ["Nữ tính", "Thanh lịch"],
            "occasions": ["Đi làm", "Dạo phố"]
        },
        "price": 289000,
        "currency": "VND",
        "image_url": "https://example.com/sp01.jpg",
        "product_url": "https://shopee.vn/sp01",
        "availability": "available"
    },
    {
        "product_id": "SP_02_TOP_CROPTOP",
        "source": "sql_server",
        "marketplace": None,
        "name": "Áo croptop cổ lọ cao dệt kim ôm body",
        "category": "Áo len",
        "attributes": {
            "product_type_name": "Top",
            "colour_group_name": "Đen",
            "graphical_appearance_name": "Trơn",
            "detail_desc": "Áo dệt kim cổ lọ cao giữ nhiệt ấm áp, phom ngắn croptop ôm sát body.",
            "styles": ["Trẻ trung"],
            "occasions": ["Dạo phố"]
        },
        "price": 149000,
        "currency": "VND",
        "image_url": "https://example.com/sp02.jpg",
        "product_url": "https://fashionai.com/sp02",
        "availability": "available"
    },
    {
        "product_id": "SP_03_PANTS_WIDE_LEG",
        "source": "external",
        "marketplace": "shopee",
        "name": "Quần tây ống rộng cạp cao lưng thun khóa trước",
        "category": "Quần dài",
        "attributes": {
            "product_type_name": "Trousers",
            "colour_group_name": "Đen",
            "graphical_appearance_name": "Trơn",
            "detail_desc": "Quần ống suông rộng rủ palazzo, cạp cao high waist xếp ly đôi che bụng dưới và đùi to, chất tuyết mưa đứng phom.",
            "styles": ["Công sở"],
            "occasions": ["Đi làm"]
        },
        "price": 235000,
        "currency": "VND",
        "image_url": "https://example.com/sp03.jpg",
        "product_url": "https://shopee.vn/sp03",
        "availability": "available"
    },
    {
        "product_id": "SP_04_BLOUSE_PEPLUM",
        "source": "external",
        "marketplace": "shopee",
        "name": "Áo sơ mi peplum chiết eo phối tay bồng cổ vuông",
        "category": "Áo sơ mi",
        "attributes": {
            "product_type_name": "Shirt",
            "colour_group_name": "Trắng",
            "graphical_appearance_name": "Trơn",
            "detail_desc": "Phom áo peplum chiết eo xòe nhẹ phần hông, tay bồng phồng che bắp tay to, cổ vuông khoe xương quai xanh.",
            "styles": ["Tiểu thư"],
            "occasions": ["Đi làm", "Tiệc"]
        },
        "price": 195000,
        "currency": "VND",
        "image_url": "https://example.com/sp04.jpg",
        "product_url": "https://shopee.vn/sp04",
        "availability": "available"
    },
    {
        "product_id": "SP_05_SKINNY_JEANS",
        "source": "sql_server",
        "marketplace": None,
        "name": "Quần jeans skinny cạp trễ ôm sát chân",
        "category": "Quần dài",
        "attributes": {
            "product_type_name": "Trousers",
            "colour_group_name": "Xanh bò",
            "graphical_appearance_name": "Mài nhẹ",
            "detail_desc": "Quần bò skinny ôm sát hông đùi, cạp trễ ngang hông, vải denim co giãn.",
            "styles": ["Năng động"],
            "occasions": ["Dạo phố"]
        },
        "price": 270000,
        "currency": "VND",
        "image_url": "https://example.com/sp05.jpg",
        "product_url": "https://fashionai.com/sp05",
        "availability": "available"
    },
    {
        "product_id": "SP_06_SKIRT_ALINE",
        "source": "external",
        "marketplace": "shopee",
        "name": "Chân váy chữ A midi cạp cao xếp ly nhẹ",
        "category": "Chân váy",
        "attributes": {
            "product_type_name": "Skirt",
            "colour_group_name": "Nâu be",
            "graphical_appearance_name": "Trơn",
            "detail_desc": "Chân váy xòe chữ A dáng lửng qua gối, cạp cao tôn eo che đùi to.",
            "styles": ["Thanh lịch"],
            "occasions": ["Đi làm", "Đi chơi"]
        },
        "price": 180000,
        "currency": "VND",
        "image_url": "https://example.com/sp06.jpg",
        "product_url": "https://shopee.vn/sp06",
        "availability": "available"
    },
    {
        "product_id": "SP_07_SKIRT_PENCIL",
        "source": "sql_server",
        "marketplace": None,
        "name": "Chân váy bút chì công sở xẻ tà sau",
        "category": "Chân váy",
        "attributes": {
            "product_type_name": "Skirt",
            "colour_group_name": "Đen",
            "graphical_appearance_name": "Trơn",
            "detail_desc": "Chân váy bút chì ôm sát hông và đùi, chi tiết xẻ tà sau thanh lịch.",
            "styles": ["Công sở"],
            "occasions": ["Đi làm"]
        },
        "price": 210000,
        "currency": "VND",
        "image_url": "https://example.com/sp07.jpg",
        "product_url": "https://fashionai.com/sp07",
        "availability": "available"
    },
    {
        "product_id": "SP_08_BLAZER_FITTED",
        "source": "external",
        "marketplace": "shopee",
        "name": "Áo khoác blazer chiết eo có đệm vai nhẹ",
        "category": "Áo khoác",
        "attributes": {
            "product_type_name": "Jacket",
            "colour_group_name": "Ghi xám",
            "graphical_appearance_name": "Kẻ sọc nhỏ",
            "detail_desc": "Blazer một cúc chiết nhẹ eo, đệm vai mỏng tạo phom đứng dáng thanh thoát.",
            "styles": ["Công sở"],
            "occasions": ["Đi làm"]
        },
        "price": 380000,
        "currency": "VND",
        "image_url": "https://example.com/sp08.jpg",
        "product_url": "https://shopee.vn/sp08",
        "availability": "available"
    },
    {
        "product_id": "SP_09_MISSING_ATTRS",
        "source": "sql_server",
        "marketplace": None,
        "name": "Đầm suông cổ chữ V tay lửng",
        "category": None,
        "attributes": {
            "product_type_name": None,
            "colour_group_name": None,
            "graphical_appearance_name": None,
            "detail_desc": ""
        },
        "price": 220000,
        "currency": "VND",
        "image_url": "https://example.com/sp09.jpg",
        "product_url": "https://fashionai.com/sp09",
        "availability": "available"
    },
    {
        "product_id": "SP_10_BASIC_TSHIRT",
        "source": "external",
        "marketplace": "shopee",
        "name": "Áo thun cotton trơn cổ tròn basic unisex",
        "category": "Áo thun",
        "attributes": {
            "product_type_name": "Top",
            "colour_group_name": "Trắng",
            "graphical_appearance_name": "Trơn",
            "detail_desc": "Áo phông dáng suông basic cotton 100% thoáng mát.",
            "styles": ["Basic"],
            "occasions": ["Hàng ngày"]
        },
        "price": 99000,
        "currency": "VND",
        "image_url": "https://example.com/sp10.jpg",
        "product_url": "https://shopee.vn/sp10",
        "availability": "available"
    }
]

def main():
    print("=" * 80)
    print("KIỂM THỬ THỰC TẾ FASTAPI RECOMMENDATION API (AI 3.5)")
    print("=" * 80)

    with TestClient(app) as client:
        # 1. Kiểm tra Feature Flag OFF (Mặc định: Heuristic)
        print("\n--- 1. KIỂM TRA CHẾ ĐỘ MẶC ĐỊNH (FEATURE FLAG OFF: HEURISTIC) ---")
        req_default = {
            "products": CANDIDATE_PRODUCTS,
            "body_shape": "pear",
            "catalog_status": {"sql_server": "ok", "external": "ok"}
        }
        res_default = client.post("/v1/recommendations", json=req_default).json()
        print(f"Engine Version:     {res_default['engine_version']}")
        print(f"Score is Probability: {res_default['score_is_probability']}")
        print(f"Top 1 Product:      {res_default['items'][0]['product_id']} - Score: {res_default['items'][0]['score']}")
        print(f"Top 1 Reason:       {res_default['items'][0]['reason']}")

        # 2. Kiểm tra Feature Flag ON qua Query Param (?engine=ml)
        print("\n--- 2. KIỂM TRA BẬT AI 3.5 RANDOM FOREST QUA QUERY PARAM (?engine=ml) ---")
        res_ml = client.post("/v1/recommendations?engine=ml", json=req_default).json()
        print(f"Engine Version:     {res_ml['engine_version']}")
        print(f"Score is Probability: {res_ml['score_is_probability']}")
        print(f"Warnings:           {res_ml['warnings']}")
        print(f"Top 1 Product:      {res_ml['items'][0]['product_id']} - Score: {res_ml['items'][0]['score']} (ML Suitability: {res_ml['items'][0]['suitability_score']})")
        print(f"Top 1 Reason:       {res_ml['items'][0]['reason']}")

        # 3. Kiểm tra chi tiết 5 dáng người trên AI 3.5 ML
        print("\n--- 3. KIỂM TRA BẢNG XẾP HẠNG TOP-3 CHO 5 DÁNG NGƯỜI TRÊN AI 3.5 ML ---")
        shapes = ["apple", "pear", "hourglass", "rectangle", "inverted_triangle"]
        for sh in shapes:
            payload = {
                "products": CANDIDATE_PRODUCTS,
                "body_shape": sh,
                "catalog_status": {"sql_server": "ok", "external": "ok"}
            }
            data = client.post("/v1/recommendations?engine=ml", json=payload).json()
            print(f"\n[Dáng: {sh.upper()}] (Returned {len(data['items'])} products):")
            for rank, it in enumerate(data['items'][:3], 1):
                suit = it['suitability_score']
                score = it['score']
                print(f"  Top {rank}: [{suit:.4f} | {score} pts] {it['product_id']:<20} - {it['name'][:40]}...")
                print(f"          Lý do: {it['reason'][:95]}...")

        # 4. Kiểm tra trường hợp body_shape = unknown
        print("\n--- 4. KIỂM TRA AN TOÀN KHI DÁNG NGƯỜI LÀ UNKNOWN ---")
        res_unk = client.post("/v1/recommendations?engine=ml", json={
            "products": CANDIDATE_PRODUCTS,
            "body_shape": "unknown",
            "catalog_status": {"sql_server": "ok", "external": "ok"}
        }).json()
        print(f"Body Shape:         {res_unk['body_shape']}")
        print(f"Warnings:           {res_unk['warnings']}")
        print(f"Sample Item Score:  {res_unk['items'][0]['suitability_score']}")
        print(f"Sample Item Reason: {res_unk['items'][0]['reason']}")

        # 5. Kiểm tra trường hợp thiếu metadata (SP_09)
        print("\n--- 5. KIỂM TRA SẢN PHẨM THIẾU METADATA (SP_09) ---")
        item_09 = next(it for it in res_ml['items'] if it['product_id'] == 'SP_09_MISSING_ATTRS')
        print(f"SP_09 Score:        {item_09['suitability_score']}")
        print(f"SP_09 Reason:       {item_09['reason']}")

        # 6. Kiểm tra luồng AI 3.4 (Số đo) -> AI 3.5 (ML Recommendation)
        print("\n--- 6. KIỂM TRA TÍCH HỢP TỰ ĐỘNG AI 3.4 (SỐ ĐO) -> AI 3.5 (ML RECOMMENDATION) ---")
        meas_json = json.dumps({"bust": 90.0, "waist": 62.0, "hip": 92.0})
        res_fusion = client.post(
            "/v1/analyze-and-recommend?engine=ml",
            data={
                "products": json.dumps(CANDIDATE_PRODUCTS),
                "measurements": meas_json,
                "preferences": "{}",
                "filters": "{}",
                "catalog_status": "{}"
            }
        ).json()
        print(f"AI 3.4 Predicted Shape: {res_fusion['analysis']['predicted_shape']} (Confidence: {res_fusion['analysis']['confidence']})")
        print(f"AI 3.5 Engine Version:  {res_fusion['engine_version']}")
        print(f"AI 3.5 Top 1 Product:   {res_fusion['items'][0]['product_id']} (Score: {res_fusion['items'][0]['suitability_score']})")
        print(f"AI 3.5 Top 1 Reason:    {res_fusion['items'][0]['reason']}")

    print("\n" + "=" * 80)
    print("✓ HOÀN THÀNH TOÀN BỘ KIỂM THỬ THỰC TẾ CHO FASTAPI RECOMMENDATION AI 3.5")
    print("=" * 80)

if __name__ == "__main__":
    main()

