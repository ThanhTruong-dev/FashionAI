"""Anthropometric 3-Circumference Body Shape Classifier.

Classifies adult female/male body shapes into 5 standard classes:
apple, pear, hourglass, rectangle, inverted_triangle
based on Bust, Waist, and Hip circumference measurements in centimeters.

Includes boundary handling, borderline detection, and cross-modal fusion with ResNet18.
"""
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

CLASSES = ["apple", "pear", "hourglass", "rectangle", "inverted_triangle"]

# Anatomical adult measurement bounds in cm
MIN_BUST_CM = 55.0
MAX_BUST_CM = 160.0
MIN_WAIST_CM = 45.0
MAX_WAIST_CM = 150.0
MIN_HIP_CM = 55.0
MAX_HIP_CM = 175.0


@dataclass
class MeasurementResult:
    status: str
    predicted_shape: str
    confidence: Optional[float]
    reliability_level: str
    ratios: Dict[str, float]
    differences_cm: Dict[str, float]
    reasons: List[str]
    warnings: List[str]
    is_borderline: bool


def classify_from_measurements(
    bust: Optional[float],
    waist: Optional[float],
    hip: Optional[float],
) -> MeasurementResult:
    """Classifies 5 body shapes from Bust, Waist, Hip (in cm)."""
    # 1. Validation check
    if bust is None or waist is None or hip is None:
        return MeasurementResult(
            status="incomplete_measurements",
            predicted_shape="unknown",
            confidence=None,
            reliability_level="low",
            ratios={},
            differences_cm={},
            reasons=["Thiếu ít nhất một trong 3 số đo: ngực, eo hoặc hông."],
            warnings=["Vui lòng nhập đầy đủ 3 vòng (ngực, eo, hông) để phân tích."],
            is_borderline=False,
        )

    try:
        b = float(bust)
        w = float(waist)
        h = float(hip)
    except (ValueError, TypeError):
        return MeasurementResult(
            status="invalid_number",
            predicted_shape="unknown",
            confidence=None,
            reliability_level="low",
            ratios={},
            differences_cm={},
            reasons=["Số đo phải là giá trị số thực dương hợp lệ."],
            warnings=["Số đo không hợp lệ."],
            is_borderline=False,
        )

    # Check realistic anatomical ranges
    if not (MIN_BUST_CM <= b <= MAX_BUST_CM):
        return MeasurementResult(
            status="out_of_range",
            predicted_shape="unknown",
            confidence=None,
            reliability_level="low",
            ratios={"bust": b, "waist": w, "hip": h},
            differences_cm={},
            reasons=[f"Vòng ngực ({b:.1f} cm) nằm ngoài phạm vi giải phẫu thực tế ({MIN_BUST_CM}-{MAX_BUST_CM} cm)."],
            warnings=["Vui lòng kiểm tra lại số đo vòng ngực."],
            is_borderline=False,
        )
    if not (MIN_WAIST_CM <= w <= MAX_WAIST_CM):
        return MeasurementResult(
            status="out_of_range",
            predicted_shape="unknown",
            confidence=None,
            reliability_level="low",
            ratios={"bust": b, "waist": w, "hip": h},
            differences_cm={},
            reasons=[f"Vòng eo ({w:.1f} cm) nằm ngoài phạm vi giải phẫu thực tế ({MIN_WAIST_CM}-{MAX_WAIST_CM} cm)."],
            warnings=["Vui lòng kiểm tra lại số đo vòng eo."],
            is_borderline=False,
        )
    if not (MIN_HIP_CM <= h <= MAX_HIP_CM):
        return MeasurementResult(
            status="out_of_range",
            predicted_shape="unknown",
            confidence=None,
            reliability_level="low",
            ratios={"bust": b, "waist": w, "hip": h},
            differences_cm={},
            reasons=[f"Vòng hông ({h:.1f} cm) nằm ngoài phạm vi giải phẫu thực tế ({MIN_HIP_CM}-{MAX_HIP_CM} cm)."],
            warnings=["Vui lòng kiểm tra lại số đo vòng hông."],
            is_borderline=False,
        )

    # 2. Compute key ratios and differences (dimensionless ratios only, avoid persisting raw cm)
    whr = w / h          # Waist-to-Hip Ratio
    wbr = w / b          # Waist-to-Bust Ratio
    bhr = b / h          # Bust-to-Hip Ratio
    diff_bh = b - h      # Bust - Hip
    diff_bw = b - w      # Bust - Waist
    diff_hw = h - w      # Hip - Waist

    ratios = {
        "waist_to_hip_ratio": round(whr, 3),
        "waist_to_bust_ratio": round(wbr, 3),
        "bust_to_hip_ratio": round(bhr, 3),
    }
    differences = {
        "bust_minus_hip": round(diff_bh, 1),
        "bust_minus_waist": round(diff_bw, 1),
        "hip_minus_waist": round(diff_hw, 1),
    }

    reasons = []
    warnings = []
    is_borderline = False
    shape = "unknown"
    confidence = 0.85

    # 3. Anthropometric Classification Rules
    # Step 1: Detect dual curve for Hourglass candidates first to avoid prematurely routing to Pear or Inverted Triangle.
    # A true Hourglass has deep waist indentation relative to BOTH bust and hip:
    has_dual_curve = (diff_bw >= 17.0 and diff_hw >= 17.0 and whr <= 0.77)

    # Step 2: Apple (Vòng eo lớn, phần thân giữa dày, tích tụ mỡ trung tâm so với cả ngực và hông)
    # Lưu ý: Người có ngực hoặc hông thon thắt sâu (diff_bw >= 16 hoặc diff_hw >= 16) không phải Quả Táo.
    is_apple = (
        (w >= h and w >= b)
        or (w >= h - 4.0 and w >= b - 4.0)
        or (whr >= 0.86 and wbr >= 0.82 and diff_bw < 15.0 and diff_hw < 15.0)
    )

    if is_apple:
        shape = "apple"
        confidence = min(0.88, 0.82 + (whr - 0.85) * 0.5) if whr >= 0.85 else 0.82
        reasons.append(f"Vòng eo có tỷ lệ lớn so với ngực và hông (WHR: {whr:.2f}, WBR: {wbr:.2f}).")
        if abs(whr - 0.85) < 0.02 or abs(diff_bw - 15.0) < 2.0 or abs(diff_hw - 15.0) < 2.0:
            is_borderline = True
            warnings.append("Số đo nằm sát ranh giới giữa Dáng Quả Táo và Dáng Thước Kẻ.")

    elif has_dual_curve:
        # Cả ngực và hông đều có độ thắt eo sâu (Hourglass / Lai Hourglass)
        if abs(diff_bh) < 5.0:
            shape = "hourglass"
            confidence = min(0.90, 0.84 + (0.75 - whr) * 0.8) if whr <= 0.75 else 0.84
            reasons.append(f"Ngực và hông cân đối, eo thon thắt rõ rệt (WHR: {whr:.2f}, WBR: {wbr:.2f}).")
            if abs(whr - 0.75) < 0.02:
                is_borderline = True
                warnings.append("Độ thắt eo sát ngưỡng 0.75 giữa Dáng Đồng Hồ Cát và Thước Kẻ.")
        elif diff_bh <= -5.0:
            # Hông nở hơn ngực nhưng vẫn có ngực và eo thắt
            if diff_bh <= -9.0 and diff_bw < 20.0:
                shape = "pear"
                confidence = 0.82
                is_borderline = True
                reasons.append(f"Hông nở nang vượt trội (chênh lệch hông - ngực {abs(diff_bh):.1f}cm), eo thon (WHR: {whr:.2f}).")
                warnings.append("Dáng Quả Lê nhưng có eo thon rõ rệt (lai Đồng Hồ Cát).")
            else:
                shape = "hourglass"
                confidence = 0.84
                is_borderline = True
                reasons.append(f"Ngực và hông đều có độ thắt eo sâu, phần hông hơi nở hơn ngực {abs(diff_bh):.1f}cm (WHR: {whr:.2f}).")
                warnings.append("Dáng Đồng Hồ Cát thiên về hông nở (lai Quả Lê).")
        else:  # diff_bh >= 5.0
            # Ngực nở hơn hông nhưng vẫn có hông và eo thắt
            if diff_bh >= 9.0 and diff_hw < 20.0:
                shape = "inverted_triangle"
                confidence = 0.82
                is_borderline = True
                reasons.append(f"Ngực nở nang vượt trội (chênh lệch ngực - hông {diff_bh:.1f}cm), eo thon (WHR: {whr:.2f}).")
                warnings.append("Dáng Tam Giác Ngược nhưng có eo thon rõ rệt (lai Đồng Hồ Cát).")
            else:
                shape = "hourglass"
                confidence = 0.84
                is_borderline = True
                reasons.append(f"Ngực và hông đều có độ thắt eo sâu, phần ngực hơi nở hơn hông {diff_bh:.1f}cm (WHR: {whr:.2f}).")
                warnings.append("Dáng Đồng Hồ Cát thiên về ngực nở (lai Tam Giác Ngược).")

    # Step 3: Quả Lê rõ rệt (Hông lớn hơn ngực >= 5cm, đường cong tập trung thân dưới)
    elif diff_bh <= -5.0 and diff_hw >= 14.0:
        shape = "pear"
        confidence = min(0.88, 0.82 + abs(diff_bh - (-5.0)) * 0.01)
        reasons.append(f"Vòng hông nở nang hơn so với ngực (chênh lệch hông - ngực {abs(diff_bh):.1f}cm, WHR: {whr:.2f}).")
        if abs(diff_bh - (-5.0)) < 2.0:
            is_borderline = True
            warnings.append("Độ chênh lệch hông - ngực sát ngưỡng 5cm giữa Dáng Quả Lê và Đồng Hồ Cát.")

    # Step 4: Tam Giác Ngược rõ rệt (Ngực lớn hơn hông >= 5cm, bờ vai/ngực nở, hông hẹp)
    elif diff_bh >= 5.0 and diff_bw >= 14.0:
        shape = "inverted_triangle"
        confidence = min(0.88, 0.82 + (diff_bh - 5.0) * 0.01)
        reasons.append(f"Vòng ngực rộng hơn đáng kể so với hông (chênh lệch ngực - hông {diff_bh:.1f}cm).")
        if abs(diff_bh - 5.0) < 2.0:
            is_borderline = True
            warnings.append("Độ chênh lệch ngực - hông sát ngưỡng 5cm giữa Dáng Tam Giác Ngược và Đồng Hồ Cát.")

    # Step 5: Thước Kẻ / Chữ Nhật (Ngực và hông tương đối cân đối, eo ít thắt)
    elif abs(diff_bh) < 7.0 and (diff_bw < 18.0 or diff_hw < 18.0) and whr < 0.88:
        shape = "rectangle"
        confidence = 0.84
        reasons.append(f"Ngực, eo và hông có tỷ lệ tương đối đồng đều thẳng đứng (WHR: {whr:.2f}).")
        if abs(whr - 0.75) < 0.02:
            is_borderline = True
            warnings.append("Độ thắt eo nằm ở ranh giới giữa Thước Kẻ và Đồng Hồ Cát.")
        elif abs(whr - 0.85) < 0.02:
            is_borderline = True
            warnings.append("Độ thắt eo nằm ở ranh giới giữa Thước Kẻ và Quả Táo.")

    # Secondary Boundary Resolvers
    elif diff_bh <= -5.0:
        shape = "pear"
        confidence = 0.78
        is_borderline = True
        warnings.append("Số đo nằm ở ranh giới Dáng Quả Lê.")
    elif diff_bh >= 5.0:
        shape = "inverted_triangle"
        confidence = 0.78
        is_borderline = True
        warnings.append("Số đo nằm ở ranh giới Dáng Tam Giác Ngược.")
    elif whr <= 0.78:
        shape = "hourglass"
        confidence = 0.78
        is_borderline = True
        warnings.append("Số đo nằm ở ranh giới Dáng Đồng Hồ Cát.")
    elif whr >= 0.85:
        shape = "apple"
        confidence = 0.78
        is_borderline = True
        warnings.append("Số đo nằm ở ranh giới Dáng Quả Táo.")
    else:
        shape = "rectangle"
        confidence = 0.78
        is_borderline = True
        warnings.append("Số đo nằm ở ranh giới Dáng Thước Kẻ.")

    reliability = "high"
    if is_borderline or confidence < 0.80:
        reliability = "medium"

    return MeasurementResult(
        status="success",
        predicted_shape=shape,
        confidence=round(confidence, 4),
        reliability_level=reliability,
        ratios=ratios,
        differences_cm=differences,
        reasons=reasons,
        warnings=warnings,
        is_borderline=is_borderline,
    )


def fuse_image_and_measurements(
    image_result: Optional[dict],
    measurement_result: Optional[MeasurementResult],
) -> dict:
    """Fuses ResNet18 image prediction and anthropometric measurement prediction.

    Handles:
    - Image only
    - Measurements only
    - Agreement (cross-modal confirmation)
    - Conflict (reasoning, prioritized guidance)
    """
    has_image = (
        image_result is not None
        and image_result.get("predicted_shape") not in (None, "unknown", "")
    )
    has_meas = (
        measurement_result is not None
        and measurement_result.predicted_shape != "unknown"
        and measurement_result.status == "success"
    )

    # 1. Neither provided or both failed
    if not has_image and not has_meas:
        reasons = []
        if measurement_result and measurement_result.reasons:
            reasons.extend(measurement_result.reasons)
        if image_result and image_result.get("unknown_reasons"):
            reasons.extend(image_result.get("unknown_reasons"))
        if not reasons:
            reasons.append("Không có ảnh hợp lệ và không có số đo 3 vòng.")

        return {
            "predicted_shape": "unknown",
            "confidence": None,
            "reliability_level": "low",
            "analysis_method": "none",
            "body_shape_source": "unknown",
            "shape_verified": False,
            "warnings": [
                "Vui lòng tải ảnh toàn thân rõ nét hoặc nhập đủ số đo 3 vòng (ngực, eo, hông) để nhận diện dáng người."
            ],
            "reasons": reasons,
            "measurement_ratios": measurement_result.ratios if measurement_result else None,
        }

    # 2. Measurements only (No image or image rejected)
    if has_meas and not has_image:
        warns = list(measurement_result.warnings)
        if image_result and image_result.get("predicted_shape") == "unknown":
            warns.append("Ảnh chụp không đủ điều kiện phân tích, kết quả được tính hoàn toàn dựa trên số đo 3 vòng do bạn cung cấp.")

        return {
            "predicted_shape": measurement_result.predicted_shape,
            "confidence": measurement_result.confidence,
            "reliability_level": measurement_result.reliability_level,
            "analysis_method": "measurements_rule",
            "body_shape_source": "measurements",
            "shape_verified": False,
            "warnings": warns,
            "reasons": measurement_result.reasons,
            "measurement_ratios": measurement_result.ratios,
        }

    # 3. Image only (No measurements provided)
    if has_image and not has_meas:
        warns = list(image_result.get("warnings", []))
        no_meas_warning = (
            "Bạn chưa cung cấp số đo cơ thể. AI vẫn có thể phân tích dựa trên hình ảnh, "
            "tuy nhiên kết quả chỉ mang tính tham khảo và có thể chưa phản ánh chính xác hoàn toàn dáng người thực tế."
        )
        if no_meas_warning not in warns:
            warns.append(no_meas_warning)

        return {
            "predicted_shape": image_result["predicted_shape"],
            "confidence": image_result.get("confidence"),
            "reliability_level": image_result.get("reliability_level", "low"),
            "analysis_method": "image_resnet18",
            "body_shape_source": "predicted",
            "shape_verified": False,
            "warnings": warns,
            "reasons": ["Dự đoán dựa trên ảnh toàn thân RGB qua mô hình ResNet18 (không kèm số đo)."],
            "measurement_ratios": None,
        }

    # 4. Both Image and Measurements are available
    img_shape = image_result["predicted_shape"]
    meas_shape = measurement_result.predicted_shape
    img_conf = float(image_result.get("confidence") or 0.5)
    meas_conf = float(measurement_result.confidence or 0.85)

    all_warnings = list(measurement_result.warnings)

    if img_shape == meas_shape:
        # Cross-modal agreement: Do NOT artificially boost to 0.98. Use honest, measured confidence.
        fused_conf = round(meas_conf, 4)
        return {
            "predicted_shape": meas_shape,
            "confidence": fused_conf,
            "reliability_level": "high",
            "analysis_method": "hybrid_fusion",
            "body_shape_source": "hybrid",
            "shape_verified": False,
            "warnings": all_warnings,
            "reasons": [
                f"Hai phương pháp đồng thuận: Cả phân tích hình ảnh (ResNet18) và số đo người dùng cung cấp đều xác định vóc dáng {meas_shape.upper()}."
            ] + measurement_result.reasons,
            "measurement_ratios": measurement_result.ratios,
        }
    else:
        # Cross-modal conflict:
        # User self-reported tape measurements vs RGB image drape.
        # Prioritize measurement ratios for personalized fit, but state uncertainty transparently.
        conflict_msg = (
            f"Phát hiện sự khác biệt giữa hai phương pháp: Ảnh gợi ý dáng {img_shape.upper()} (tham khảo {img_conf*100:.0f}%), "
            f"trong khi số đo bạn cung cấp phù hợp hơn với dáng {meas_shape.upper()} (tham khảo {meas_conf*100:.0f}%). "
            f"Hệ thống tạm ưu tiên số đo bạn cung cấp để đề xuất trang phục, "
            f"tuy nhiên bạn nên cân nhắc thêm dáng người thực tế vì đây chỉ là dữ liệu tự nhập."
        )
        all_warnings.append(conflict_msg)
        return {
            "predicted_shape": meas_shape,
            "confidence": round(meas_conf * 0.88, 4),
            "reliability_level": "medium",
            "analysis_method": "hybrid_fusion",
            "body_shape_source": "hybrid",
            "shape_verified": False,
            "warnings": all_warnings,
            "reasons": [
                f"Phát hiện khác biệt giữa ảnh và số đo: Tạm ưu tiên dáng {meas_shape.upper()} theo số đo người dùng cung cấp (kết quả mang tính tham khảo)."
            ] + measurement_result.reasons,
            "measurement_ratios": measurement_result.ratios,
        }
