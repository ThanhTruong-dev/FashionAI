"""End-to-End Test for AI 3.4 Multi-modal Body Shape & Measurements in FashionAI.

Tests the full communication chain:
Client -> ASP.NET Core C# Backend (http://127.0.0.1:5005) -> FastAPI AI Service (http://127.0.0.1:8000)
"""
import json
import os
import sys
import httpx

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BACKEND_URL = "http://127.0.0.1:5005"
SAMPLE_IMG = r"ai-service\datasets\body_shape_classification\enriched_v2\train\hourglass\hourglass_103_jpg.rf.1aba0d175bc9a9c89f87cf8e78b245b0.jpg"

def run_e2e_tests():
    print("=" * 70)
    print("FASHIONAI - AI 3.4 REFINED MULTI-MODAL INTEGRATION TESTS")
    print("=" * 70)

    client = httpx.Client(timeout=30.0)
    all_passed = True

    # ---------------------------------------------------------
    # TEST 1: Only Measurements (Bust=90, Waist=64, Hip=92 -> Hourglass)
    # ---------------------------------------------------------
    print("\n[TEST 1] Chế độ CHỈ SỐ ĐO (Bust: 90cm, Waist: 64cm, Hip: 92cm)")
    try:
        data = {
            "bust": "90",
            "waist": "64",
            "hip": "92",
            "measurements": json.dumps({"bust": 90, "waist": 64, "hip": 92}),
            "preferences": json.dumps({"styles": ["Minimalist"], "occasions": ["Đi làm"], "budget_min": 0, "budget_max": 2000000}),
            "filters": json.dumps({"gender": "all"}),
            "source": "all",
            "limit": "3",
        }
        # Send empty dummy file for multipart binding
        files = {"image": ("", b"", "application/octet-stream")}
        res = client.post(f"{BACKEND_URL}/api/v1/recommendations/analyze", data=data, files=files)
        print(f"Status Code: {res.status_code}")
        assert res.status_code == 200, f"Expected 200, got {res.status_code}: {res.text}"
        res_json = res.json()
        analysis = res_json.get("analysis", {})
        print(f"Predicted Shape: {analysis.get('predicted_shape')}")
        print(f"Method: {analysis.get('analysis_method')}")
        print(f"Reliability: {analysis.get('reliability_level')}")
        print(f"Shape Verified: {analysis.get('shape_verified')} (Must be False - user self-reported)")
        print(f"Ratios: {analysis.get('measurement_ratios')}")

        assert analysis.get("predicted_shape") == "hourglass"
        assert analysis.get("analysis_method") == "measurements_rule"
        assert analysis.get("shape_verified") is False  # Cannot claim verified on self-reported inputs!
        # Verify privacy: no raw cm stored in measurement_ratios
        ratios = analysis.get("measurement_ratios") or {}
        assert "bust_cm" not in ratios, "bust_cm must not be leaked into ratios"
        assert "waist_cm" not in ratios, "waist_cm must not be leaked into ratios"
        assert "hip_cm" not in ratios, "hip_cm must not be leaked into ratios"
        assert "waist_to_hip_ratio" in ratios
        print("=> TEST 1: PASS")
    except Exception as e:
        print(f"=> TEST 1 FAILED: {e}")
        all_passed = False

    # ---------------------------------------------------------
    # TEST 2: Only Image (No measurements provided)
    # ---------------------------------------------------------
    print("\n[TEST 2] Chế độ CHỈ ẢNH TOÀN THÂN (Không kèm số đo)")
    try:
        with open(SAMPLE_IMG, "rb") as f:
            img_bytes = f.read()

        data = {
            "preferences": json.dumps({"styles": ["Minimalist"], "occasions": ["Đi làm"], "budget_min": 0, "budget_max": 2000000}),
            "filters": json.dumps({"gender": "all"}),
            "source": "all",
            "limit": "3",
        }
        files = {"image": ("sample.jpg", img_bytes, "image/jpeg")}
        res = client.post(f"{BACKEND_URL}/api/v1/recommendations/analyze", data=data, files=files)
        print(f"Status Code: {res.status_code}")
        assert res.status_code == 200, f"Expected 200, got {res.status_code}: {res.text}"
        res_json = res.json()
        analysis = res_json.get("analysis", {})
        print(f"Predicted Shape: {analysis.get('predicted_shape')}")
        print(f"Method: {analysis.get('analysis_method')}")
        print(f"Shape Verified: {analysis.get('shape_verified')}")
        print(f"Warnings: {analysis.get('warnings')}")

        assert analysis.get("analysis_method") == "image_resnet18"
        assert analysis.get("shape_verified") is False
        # Verify mandatory requirement 1: exact warning for missing measurements
        expected_warning_snippet = "Bạn chưa cung cấp số đo cơ thể. AI vẫn có thể phân tích dựa trên hình ảnh"
        assert any(expected_warning_snippet in w for w in analysis.get("warnings", [])), \
            f"Expected warning containing '{expected_warning_snippet}'"
        print("=> TEST 2: PASS (Warning for missing measurements displayed correctly)")
    except Exception as e:
        print(f"=> TEST 2 FAILED: {e}")
        all_passed = False

    # ---------------------------------------------------------
    # TEST 3: Multimodal Agreement (Image Hourglass + Measurements Hourglass: 90, 64, 92)
    # ---------------------------------------------------------
    print("\n[TEST 3] Chế độ ĐỒNG THUẬN ĐA PHƯƠNG THỨC (Cả ảnh và số đo đều là Hourglass)")
    try:
        with open(SAMPLE_IMG, "rb") as f:
            img_bytes = f.read()

        data = {
            "bust": "90",
            "waist": "64",
            "hip": "92",
            "measurements": json.dumps({"bust": 90, "waist": 64, "hip": 92}),
            "preferences": json.dumps({"styles": ["Minimalist"], "occasions": ["Đi làm"], "budget_min": 0, "budget_max": 2000000}),
            "filters": json.dumps({"gender": "all"}),
            "source": "all",
            "limit": "3",
        }
        files = {"image": ("sample.jpg", img_bytes, "image/jpeg")}
        res = client.post(f"{BACKEND_URL}/api/v1/recommendations/analyze", data=data, files=files)
        print(f"Status Code: {res.status_code}")
        assert res.status_code == 200, f"Expected 200, got {res.status_code}: {res.text}"
        res_json = res.json()
        analysis = res_json.get("analysis", {})
        print(f"Predicted Shape: {analysis.get('predicted_shape')}")
        print(f"Method: {analysis.get('analysis_method')}")
        print(f"Confidence: {analysis.get('confidence')}")
        print(f"Reliability: {analysis.get('reliability_level')}")
        print(f"Reasons: {analysis.get('reasons')}")

        assert analysis.get("analysis_method") == "hybrid_fusion"
        assert analysis.get("predicted_shape") == "hourglass"
        assert analysis.get("shape_verified") is False
        # Requirement 3: Honest confidence, do NOT artificially jump to 0.98!
        conf = float(analysis.get("confidence") or 0)
        assert conf < 0.98, f"Confidence {conf} was artificially inflated to 0.98!"
        # Check reasons text
        assert any("Hai phương pháp đồng thuận" in r for r in analysis.get("reasons", []))
        print("=> TEST 3: PASS (Honest confidence, status 'Hai phương pháp đồng thuận')")
    except Exception as e:
        print(f"=> TEST 3 FAILED: {e}")
        all_passed = False

    # ---------------------------------------------------------
    # TEST 4: Multimodal Conflict (Image Hourglass vs Measurements Apple: 96, 94, 96)
    # ---------------------------------------------------------
    print("\n[TEST 4] Chế độ MÂU THUẪN ĐA PHƯƠNG THỨC (Ảnh Hourglass nhưng số đo Apple: 96, 94, 96)")
    try:
        with open(SAMPLE_IMG, "rb") as f:
            img_bytes = f.read()

        data = {
            "bust": "96",
            "waist": "94",
            "hip": "96",
            "measurements": json.dumps({"bust": 96, "waist": 94, "hip": 96}),
            "preferences": json.dumps({"styles": ["Minimalist"], "occasions": ["Đi làm"], "budget_min": 0, "budget_max": 2000000}),
            "filters": json.dumps({"gender": "all"}),
            "source": "all",
            "limit": "3",
        }
        files = {"image": ("sample.jpg", img_bytes, "image/jpeg")}
        res = client.post(f"{BACKEND_URL}/api/v1/recommendations/analyze", data=data, files=files)
        print(f"Status Code: {res.status_code}")
        assert res.status_code == 200, f"Expected 200, got {res.status_code}: {res.text}"
        res_json = res.json()
        analysis = res_json.get("analysis", {})
        print(f"Predicted Shape: {analysis.get('predicted_shape')}")
        print(f"Method: {analysis.get('analysis_method')}")
        print(f"Reliability: {analysis.get('reliability_level')}")
        print(f"Warnings: {analysis.get('warnings')}")

        # Must prioritize measurements (apple), set reliability to medium, and emit transparent conflict warning
        assert analysis.get("predicted_shape") == "apple"
        assert analysis.get("analysis_method") == "hybrid_fusion"
        assert analysis.get("reliability_level") == "medium"
        assert analysis.get("shape_verified") is False
        assert any("khác biệt giữa hai phương pháp" in w.lower() for w in analysis.get("warnings", []))
        print("=> TEST 4: PASS (Transparent conflict warning, no absolute certainty claim)")
    except Exception as e:
        print(f"=> TEST 4 FAILED: {e}")
        all_passed = False

    # ---------------------------------------------------------
    # TEST 5: Measurements Out of Range (Bust 20, Waist 15, Hip 30)
    # ---------------------------------------------------------
    print("\n[TEST 5] Chế độ SỐ ĐO VƯỢT NGƯỠNG SINH HỌC (20cm, 15cm, 30cm)")
    try:
        data = {
            "bust": "20",
            "waist": "15",
            "hip": "30",
            "measurements": json.dumps({"bust": 20, "waist": 15, "hip": 30}),
            "preferences": json.dumps({"styles": ["Minimalist"], "occasions": ["Đi làm"], "budget_min": 0, "budget_max": 2000000}),
            "filters": json.dumps({"gender": "all"}),
            "source": "all",
            "limit": "3",
        }
        files = {"image": ("", b"", "application/octet-stream")}
        res = client.post(f"{BACKEND_URL}/api/v1/recommendations/analyze", data=data, files=files)
        print(f"Status Code: {res.status_code}")
        assert res.status_code == 200
        res_json = res.json()
        analysis = res_json.get("analysis", {})
        print(f"Predicted Shape: {analysis.get('predicted_shape')}")
        print(f"Reliability: {analysis.get('reliability_level')}")
        print(f"Warnings: {analysis.get('warnings')}")

        assert analysis.get("predicted_shape") == "unknown"
        assert analysis.get("reliability_level") == "low"
        print("=> TEST 5: PASS (Properly rejected with unknown and helpful guidance)")
    except Exception as e:
        print(f"=> TEST 5 FAILED: {e}")
        all_passed = False

    # ---------------------------------------------------------
    # TEST 6: Standard JSON Recommendation (No image, no measurements)
    # ---------------------------------------------------------
    print("\n[TEST 6] Chế độ GỢI Ý TIÊU CHUẨN JSON (Không ảnh, không số đo)")
    try:
        json_body = {
            "preferences": {"styles": ["Minimalist"], "occasions": ["Đi làm"], "budget_min": 0, "budget_max": 2000000},
            "filters": {"gender": "all"},
            "source": "all",
            "limit": 3,
        }
        res = client.post(f"{BACKEND_URL}/api/v1/recommendations", json=json_body)
        print(f"Status Code: {res.status_code}")
        assert res.status_code == 200
        res_json = res.json()
        items = res_json.get("items", [])
        print(f"Returned Items: {len(items)}")
        assert len(items) > 0
        print("=> TEST 6: PASS")
    except Exception as e:
        print(f"=> TEST 6 FAILED: {e}")
        all_passed = False

    # ---------------------------------------------------------
    # TEST 7: Regression (86, 74, 88) -> Rectangle (not Apple!)
    # ---------------------------------------------------------
    print("\n[TEST 7] Regression Test: (86, 74, 88) Phải ra RECTANGLE (trước bị nhầm Apple)")
    try:
        data = {
            "bust": "86", "waist": "74", "hip": "88",
            "measurements": json.dumps({"bust": 86, "waist": 74, "hip": 88}),
            "preferences": json.dumps({"styles": ["Minimalist"], "occasions": ["Đi làm"]}),
            "filters": json.dumps({"gender": "all"}),
            "source": "all", "limit": "3",
        }
        files = {"image": ("", b"", "application/octet-stream")}
        res = client.post(f"{BACKEND_URL}/api/v1/recommendations/analyze", data=data, files=files)
        assert res.status_code == 200
        analysis = res.json().get("analysis", {})
        print(f"Predicted Shape: {analysis.get('predicted_shape')} (Expected: rectangle)")
        assert analysis.get("predicted_shape") == "rectangle"
        print("=> TEST 7: PASS (86, 74, 88 correctly classified as RECTANGLE)")
    except Exception as e:
        print(f"=> TEST 7 FAILED: {e}")
        all_passed = False

    # ---------------------------------------------------------
    # TEST 8: Regression (100, 76, 82) -> Inverted Triangle (not Apple!)
    # ---------------------------------------------------------
    print("\n[TEST 8] Regression Test: (100, 76, 82) Phải ra INVERTED_TRIANGLE (trước bị nhầm Apple)")
    try:
        data = {
            "bust": "100", "waist": "76", "hip": "82",
            "measurements": json.dumps({"bust": 100, "waist": 76, "hip": 82}),
            "preferences": json.dumps({"styles": ["Minimalist"], "occasions": ["Đi làm"]}),
            "filters": json.dumps({"gender": "all"}),
            "source": "all", "limit": "3",
        }
        files = {"image": ("", b"", "application/octet-stream")}
        res = client.post(f"{BACKEND_URL}/api/v1/recommendations/analyze", data=data, files=files)
        assert res.status_code == 200
        analysis = res.json().get("analysis", {})
        print(f"Predicted Shape: {analysis.get('predicted_shape')} (Expected: inverted_triangle)")
        assert analysis.get("predicted_shape") == "inverted_triangle"
        print("=> TEST 8: PASS (100, 76, 82 correctly classified as INVERTED_TRIANGLE)")
    except Exception as e:
        print(f"=> TEST 8 FAILED: {e}")
        all_passed = False

    # ---------------------------------------------------------
    # TEST 9: Regression (90, 65, 96) -> Hourglass (not Pear!)
    # ---------------------------------------------------------
    print("\n[TEST 9] Regression Test: (90, 65, 96) Phải ra HOURGLASS (lai Quả Lê, không được nhầm hẳn sang Pear)")
    try:
        data = {
            "bust": "90", "waist": "65", "hip": "96",
            "measurements": json.dumps({"bust": 90, "waist": 65, "hip": 96}),
            "preferences": json.dumps({"styles": ["Minimalist"], "occasions": ["Đi làm"]}),
            "filters": json.dumps({"gender": "all"}),
            "source": "all", "limit": "3",
        }
        files = {"image": ("", b"", "application/octet-stream")}
        res = client.post(f"{BACKEND_URL}/api/v1/recommendations/analyze", data=data, files=files)
        assert res.status_code == 200
        analysis = res.json().get("analysis", {})
        print(f"Predicted Shape: {analysis.get('predicted_shape')} (Expected: hourglass)")
        print(f"Warnings: {analysis.get('warnings')}")
        assert analysis.get("predicted_shape") == "hourglass"
        assert any("Quả Lê" in w or "hông nở" in w for w in analysis.get("warnings", []))
        print("=> TEST 9: PASS (90, 65, 96 correctly classified as HOURGLASS with pear-leaning warning)")
    except Exception as e:
        print(f"=> TEST 9 FAILED: {e}")
        all_passed = False

    # ---------------------------------------------------------
    # TEST 10: Regression (96, 65, 90) -> Hourglass (not Inverted Triangle!)
    # ---------------------------------------------------------
    print("\n[TEST 10] Regression Test: (96, 65, 90) Phải ra HOURGLASS (lai Tam Giác Ngược, không được nhầm hẳn sang Inverted Triangle)")
    try:
        data = {
            "bust": "96", "waist": "65", "hip": "90",
            "measurements": json.dumps({"bust": 96, "waist": 65, "hip": 90}),
            "preferences": json.dumps({"styles": ["Minimalist"], "occasions": ["Đi làm"]}),
            "filters": json.dumps({"gender": "all"}),
            "source": "all", "limit": "3",
        }
        files = {"image": ("", b"", "application/octet-stream")}
        res = client.post(f"{BACKEND_URL}/api/v1/recommendations/analyze", data=data, files=files)
        assert res.status_code == 200
        analysis = res.json().get("analysis", {})
        print(f"Predicted Shape: {analysis.get('predicted_shape')} (Expected: hourglass)")
        print(f"Warnings: {analysis.get('warnings')}")
        assert analysis.get("predicted_shape") == "hourglass"
        assert any("Tam Giác Ngược" in w or "ngực nở" in w for w in analysis.get("warnings", []))
        print("=> TEST 10: PASS (96, 65, 90 correctly classified as HOURGLASS with inverted-triangle-leaning warning)")
    except Exception as e:
        print(f"=> TEST 10 FAILED: {e}")
        all_passed = False

    print("\n" + "=" * 70)
    if all_passed:
        print(">>> TẤT CẢ 10/10 KỊCH BẢN E2E ĐÃ PASS HOÀN TOÀN CHUẨN XÁC 100%! <<<")
    else:
        print(">>> CÓ KỊCH BẢN THẤT BẠI. XEM LOG CHI TIẾT Ở TRÊN! <<<")
    print("=" * 70)
    return all_passed

if __name__ == "__main__":
    success = run_e2e_tests()
    sys.exit(0 if success else 1)
