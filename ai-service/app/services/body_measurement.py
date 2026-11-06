"""Experimental visible-silhouette ratios, never anatomical measurements.

All quality thresholds below are conservative engineering heuristics, not validated
anthropometry. Unknown view/clothing blocks estimates. COCO has no waist landmark.
"""

from dataclasses import asdict, dataclass
import math

import cv2
import numpy as np

from app.utils.validators import REQUIRED_KEYPOINTS, keypoint_is_reliable


@dataclass(frozen=True)
class OutlineRules:
    waist_torso_fraction: float = 0.60
    shoulder_torso_offset: float = 0.03
    band_half_height_fraction: float = 0.025
    maximum_tilt_degrees: float = 10.0
    maximum_torso_lean_degrees: float = 10.0
    minimum_person_height_px: int = 300
    minimum_torso_height_px: int = 80
    minimum_shoulder_joint_span_px: int = 40
    minimum_cross_section_width_px: int = 30
    minimum_projected_shoulder_to_torso: float = 0.50
    minimum_projected_hip_to_torso: float = 0.20
    minimum_detection_score: float = 0.65
    minimum_bbox_iou: float = 0.60
    minimum_largest_component_fraction: float = 0.98
    maximum_band_relative_spread: float = 0.15
    maximum_outline_to_shoulder_joint_span: float = 2.30
    frame_near_edge_fraction: float = 0.005
    arm_near_band_distance_px: int = 2


REASON_MESSAGES = {
    "view_unconfirmed": "Chưa xác nhận ảnh chụp chính diện.",
    "view_not_front": "Góc chụp được khai báo không phải chính diện.",
    "clothing_unconfirmed": "Chưa xác nhận trang phục ôm vừa, không che đường viền.",
    "loose_clothing": "Trang phục được khai báo rộng; không thể suy ra đường viền cần phân tích.",
    "pose_not_ready": "Pose không đủ điều kiện một người toàn thân.",
    "segmentation_person_count": "Segmentation không phát hiện đúng một người.",
    "segmentation_mask_missing": "Không có mask người để phân tích.",
    "segmentation_mask_invalid": "Mask trống, sai kích thước hoặc chứa dữ liệu không hợp lệ.",
    "segmentation_low_detection_score": "Điểm detection segmentation thấp; không dùng như độ tin cậy mask.",
    "segmentation_pose_mismatch": "Bounding box segmentation và pose không khớp đủ.",
    "segmentation_fragmented": "Mask bị chia thành nhiều vùng đáng kể.",
    "segmentation_fill_implausible": "Diện tích mask không phù hợp với bounding box pose.",
    "keypoints_unreliable": "Thiếu mốc tin cậy để kiểm tra mặt, toàn thân hoặc tay.",
    "keypoints_outside_mask": "Các khớp chính không được mask hỗ trợ.",
    "frame_clipped": "Mask người chính chạm biên ảnh hoặc box vượt ngoài ảnh; không xác nhận được cơ thể đầy đủ.",
    "full_body_unconfirmed": "Không đủ bằng chứng về đầu, gối, cổ chân và vùng dưới cổ chân.",
    "resolution_too_low": "Độ phân giải người hoặc thân trên quá thấp.",
    "pose_geometry_invalid": "Thứ tự hoặc vị trí mốc cơ thể không hợp lý.",
    "shoulders_tilted": "Đường vai nghiêng quá ngưỡng thử nghiệm.",
    "hips_tilted": "Đường hông nghiêng quá ngưỡng thử nghiệm.",
    "torso_leaning": "Trục thân nghiêng quá ngưỡng thử nghiệm.",
    "possible_side_view_or_twist": "Tỷ lệ chiếu/đối xứng có dấu hiệu nghiêng, xoay hoặc không rõ góc chụp.",
    "arms_occlude_torso": "Đường tay giao vùng thân và cùng đoạn mask liên tục; có nguy cơ che khuất.",
    "mask_center_missing": "Mask không liên tục qua tâm thân tại vùng phân tích.",
    "outline_unstable": "Độ rộng thay đổi quá mạnh trong dải phân tích.",
    "outline_too_narrow": "Độ rộng đường viền quá nhỏ để ước lượng ổn định.",
    "outline_ambiguous": "Đường viền quá lệch so với mốc pose; có thể gồm tay, trang phục rộng hoặc mask lỗi.",
    "arms_touch_analysis_band": "Đường tay nằm trong đoạn mask liên tục đang đo; độ rộng có thể gồm cả tay.",
    "arm_mask_alignment_uncertain": "Đường tay gần dải đo nhưng không được mask hỗ trợ; chưa phân biệt được lỗi căn chỉnh và che khuất.",
}

WARNING_MESSAGES = {
    "frame_near_edge": "Người gần biên nhưng mask chính chưa chạm biên; đây không phải bằng chứng chắc chắn bị cắt.",
    "segmentation_border_noise": "Một thành phần mask nhỏ chạm biên, tách khỏi mask người chính.",
    "arms_near_analysis_band": "Tay gần dải đo nhưng ở đoạn foreground riêng, có khoảng nền tách khỏi đoạn thân trong mask.",
}


def bbox_iou(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    intersection = max(0, x2-x1) * max(0, y2-y1)
    area_a = max(0, a[2]-a[0]) * max(0, a[3]-a[1])
    area_b = max(0, b[2]-b[0]) * max(0, b[3]-b[1])
    return intersection / max(area_a + area_b - intersection, 1e-9)


def _segment_samples(a, b, start=0.0):
    return [((1-t)*a["x"] + t*b["x"], (1-t)*a["y"] + t*b["y"])
            for t in np.linspace(start, 1, 41)]


def _central_run(row, center):
    x = int(round(center))
    if not 0 <= x < len(row) or not row[x]:
        return None
    edges = np.diff(np.pad(row.astype(np.int8), (1, 1)))
    starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1) - 1
    for left, right in zip(starts, ends):
        if left <= x <= right:
            return int(left), int(right)
    return None


def _segment_row_interval(a, b, row, start=0.0):
    """Exact centerline intersection with one pixel row, including horizontal arms.

    No limb radius is inferred. Unlike a fixed sample count, this cannot skip a
    narrow analysis band when the source image/forearm is large.
    """
    ax = (1-start)*a["x"] + start*b["x"]
    ay = (1-start)*a["y"] + start*b["y"]
    bx, by = b["x"], b["y"]
    if abs(by-ay) < 1e-9:
        return (min(ax,bx),max(ax,bx)) if abs(row-ay) <= .5 else None
    t0,t1 = sorted(((row-.5-ay)/(by-ay),(row+.5-ay)/(by-ay)))
    t0,t1 = max(0.0,t0),min(1.0,t1)
    if t0 > t1:
        return None
    x0,x1 = ax+t0*(bx-ax),ax+t1*(bx-ax)
    return min(x0,x1),max(x0,x1)


def _arm_run_relationship(row_mask, run, interval, near_distance=2):
    """Distinguish merged mask, separate foreground and unsupported pose proximity."""
    left,right = run
    first,last = math.ceil(interval[0]-.5),math.floor(interval[1]+.5)
    distance = max(left-last,first-right,0)
    if distance == 0:
        relationship = "central_run_overlap"
    else:
        start,stop = max(0,first),min(len(row_mask),last+1)
        supported = stop > start and bool(row_mask[start:stop].any())
        if supported:
            relationship = "separate_nearby_foreground" if distance <= near_distance else "separate_foreground"
        else:
            relationship = "nearby_mask_unsupported" if distance <= near_distance else "outside_analysis_run"
    return {"relationship":relationship,"distance_to_run_px":int(distance),
            "arm_interval_x":list(map(float,interval)),"central_run_x":[int(left),int(right)]}


def estimate_visible_outline(pose, segmentation, image_size, *, view="unknown",
                             clothing="unknown", rules=None):
    """Pure quality gate + mask scanlines. Returns JSON-safe report and no model calls."""
    if view not in {"unknown", "front", "side", "back"}:
        raise ValueError("view must be unknown, front, side or back")
    if clothing not in {"unknown", "fitted", "loose"}:
        raise ValueError("clothing must be unknown, fitted or loose")
    rules = rules or OutlineRules()
    width, height = image_size
    reasons, warnings = [], []
    report = {
        "schema_version": 1, "stage": "visible_body_outline", "status": "cannot_estimate",
        "estimation_kind": "visible_clothed_silhouette_proxies", "body_shape": None,
        "body_measurements": None, "widths_px": None, "ratios": None,
        "capture_declarations": {"view": view, "clothing": clothing,
                                 "source": "operator_declaration_not_model_verified"},
        "image": {"width": width, "height": height, "coordinates": "exif_corrected_pixels"},
        "method": {"name": "pose_anchored_central_mask_runs_v2", "validation": "unvalidated_heuristics",
                   "rules": asdict(rules), "waist_location": "fixed fraction between shoulder and hip joint levels; not anatomical waist",
                   "width_definition": "median contiguous foreground run through torso center over a narrow horizontal band",
                   "ratio_units": "dimensionless pixel-width ratios; not cm or circumference"},
        "quality_diagnostics": {}, "analysis_regions": {}, "reasons": reasons, "warnings": warnings,
        "limitations": [
            "Mask includes clothing, hair and possible occluders; it is not the unclothed body.",
            "Front view and fitted clothing declarations cannot be verified reliably by these models.",
            "Passing gates does not prove accurate segmentation, frontal pose or anatomical landmark placement.",
            "Perspective, lens distortion, pose and clothing can change all ratios.",
            "No five-body-shape labels, calibrated quality score or real body measurements are produced.",
        ],
    }
    diagnostics = report["quality_diagnostics"]

    def reject(code):
        if not any(r["code"] == code for r in reasons):
            reasons.append({"code": code, "message": REASON_MESSAGES[code]})

    def warn(code):
        if not any(w["code"] == code for w in warnings):
            warnings.append({"code":code,"message":WARNING_MESSAGES[code]})

    if view != "front":
        reject("view_unconfirmed" if view == "unknown" else "view_not_front")
    if clothing != "fitted":
        reject("clothing_unconfirmed" if clothing == "unknown" else "loose_clothing")
    persons = pose.get("persons", [])
    if pose.get("status") != "pose_ready" or len(persons) != 1:
        reject("pose_not_ready")
    instances = segmentation.get("instances", [])
    if len(instances) != 1:
        reject("segmentation_person_count")
    if len(persons) != 1 or len(instances) != 1:
        return report
    person, instance = persons[0], instances[0]
    mask = instance.get("mask")
    if mask is None:
        reject("segmentation_mask_missing")
        return report
    mask = np.asarray(mask)
    if (mask.shape != (height, width) or not np.issubdtype(mask.dtype, np.number) and mask.dtype != bool
            or not np.isfinite(mask).all() or not np.isin(mask, [0, 1]).all() or not mask.any()):
        reject("segmentation_mask_invalid")
        return report
    mask = mask.astype(bool)
    scores_and_boxes = [instance.get("confidence"), *instance.get("bbox_xyxy", []), *person.get("bbox_xyxy", [])]
    if len(scores_and_boxes) != 9 or not all(v is not None and math.isfinite(v) for v in scores_and_boxes):
        reject("segmentation_mask_invalid")
        return report
    score = float(instance["confidence"])
    diagnostics["segmentation_detection_score_not_mask_confidence"] = score
    if not rules.minimum_detection_score <= score <= 1:
        reject("segmentation_low_detection_score")
    overlap = bbox_iou(person["bbox_xyxy"], instance["bbox_xyxy"])
    diagnostics["pose_segmentation_bbox_iou"] = float(overlap)
    if overlap < rules.minimum_bbox_iou:
        reject("segmentation_pose_mismatch")
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    main_label = 1+int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    main_mask = labels == main_label
    main_fraction = int(stats[main_label, cv2.CC_STAT_AREA]) / int(mask.sum())
    diagnostics["largest_component_fraction"] = main_fraction
    if main_fraction < rules.minimum_largest_component_fraction:
        reject("segmentation_fragmented")
    ys, xs = np.nonzero(main_mask)
    x1, y1, x2, y2 = map(float, person["bbox_xyxy"])
    fill = int(mask.sum()) / max((x2-x1)*(y2-y1), 1)
    diagnostics["mask_area_over_pose_box_area"] = fill
    if not .20 <= fill <= 1.05:
        reject("segmentation_fill_implausible")
    margin = max(2, round(min(width, height)*rules.frame_near_edge_fraction))
    box_clearance = {"left":x1,"top":y1,"right":width-x2,"bottom":height-y2}
    mask_clearance = {"left":int(xs.min()),"top":int(ys.min()),
                      "right":int(width-1-xs.max()),"bottom":int(height-1-ys.max())}
    contact = {"left":bool(main_mask[:,0].any()),"top":bool(main_mask[0].any()),
               "right":bool(main_mask[:,-1].any()),"bottom":bool(main_mask[-1].any())}
    diagnostics["frame"] = {"near_edge_margin_px":margin,"pose_box_clearance_px":box_clearance,
                            "main_mask_clearance_px":mask_clearance,"main_mask_contacts_frame":contact}
    # A loose/rounded detection box near an edge does not establish truncation.
    # Keep actual foreground contact (and invalid outside-frame boxes) blocking.
    if any(contact.values()) or min(box_clearance.values()) < -1e-3:
        reject("frame_clipped")
    elif min(*box_clearance.values(),*mask_clearance.values()) < margin:
        warn("frame_near_edge")
    if not any(contact.values()) and (mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any()):
        warn("segmentation_border_noise")
    points = {p["name"]: p for p in person.get("keypoints", [])}
    needed = (*REQUIRED_KEYPOINTS, "nose", "left_eye", "right_eye",
              "left_elbow", "right_elbow", "left_wrist", "right_wrist")
    if any(name not in points or not points[name].get("reliable") or not keypoint_is_reliable(
            points[name].get("x"), points[name].get("y"), points[name].get("confidence"),
            width, height, .5) for name in needed):
        reject("keypoints_unreliable")
        return report
    ls, rs, lh, rh = (points[n] for n in ("left_shoulder", "right_shoulder", "left_hip", "right_hip"))
    sy, hy = (ls["y"]+rs["y"])/2, (lh["y"]+rh["y"])/2
    sx, hx = (ls["x"]+rs["x"])/2, (lh["x"]+rh["x"])/2
    torso, span = hy-sy, abs(ls["x"]-rs["x"])
    hip_span = abs(lh["x"]-rh["x"])
    if torso <= 0 or span <= 0 or hip_span <= 0:
        reject("pose_geometry_invalid")
        return report
    if (y2-y1 < rules.minimum_person_height_px or torso < rules.minimum_torso_height_px
            or span < rules.minimum_shoulder_joint_span_px):
        reject("resolution_too_low")
    shoulder_tilt = math.degrees(math.atan2(abs(ls["y"]-rs["y"]), span))
    hip_tilt = math.degrees(math.atan2(abs(lh["y"]-rh["y"]), hip_span))
    lean = math.degrees(math.atan2(abs(sx-hx), torso))
    diagnostics.update(shoulder_tilt_degrees=shoulder_tilt, hip_tilt_degrees=hip_tilt,
                       torso_lean_degrees=lean, projected_shoulder_to_torso=span/torso,
                       projected_hip_to_torso=hip_span/torso)
    if shoulder_tilt > rules.maximum_tilt_degrees:
        reject("shoulders_tilted")
    if hip_tilt > rules.maximum_tilt_degrees:
        reject("hips_tilted")
    if lean > rules.maximum_torso_lean_degrees:
        reject("torso_leaning")
    eye_span = abs(points["left_eye"]["x"] - points["right_eye"]["x"])
    if (span/torso < rules.minimum_projected_shoulder_to_torso
            or hip_span/torso < rules.minimum_projected_hip_to_torso
            or (ls["x"]-rs["x"])*(lh["x"]-rh["x"]) <= 0
            or eye_span/span < .12 or abs(points["nose"]["x"]-sx) > .30*span):
        reject("possible_side_view_or_twist")
    if (points["nose"]["y"] >= sy-.10*torso
            or points["nose"]["y"]-ys.min() < .05*torso
            or ys.max()-max(points["left_ankle"]["y"], points["right_ankle"]["y"]) < .03*torso
            or any(not hy < points[f"{side}_knee"]["y"] < points[f"{side}_ankle"]["y"]
                   or points[f"{side}_ankle"]["y"]-hy < .9*torso for side in ("left", "right"))):
        reject("full_body_unconfirmed")
    tolerance = max(2, round(torso*.025))
    for name in REQUIRED_KEYPOINTS:
        px, py = round(points[name]["x"]), round(points[name]["y"])
        if not mask[max(0,py-tolerance):min(height,py+tolerance+1),
                    max(0,px-tolerance):min(width,px+tolerance+1)].any():
            reject("keypoints_outside_mask")
    torso_polygon = np.array([
        (min(ls["x"],rs["x"]), sy+.12*torso), (max(ls["x"],rs["x"]), sy+.12*torso),
        (max(lh["x"],rh["x"])+.10*span, hy+.10*torso),
        (min(lh["x"],rh["x"])-.10*span, hy+.10*torso),
    ], dtype=np.float32)
    arm_segments = []
    for side in ("left", "right"):
        shoulder, elbow, wrist = (points[f"{side}_{joint}"] for joint in ("shoulder", "elbow", "wrist"))
        arm_segments.extend([(side,"upper_arm",shoulder,elbow,.30),(side,"forearm",elbow,wrist,0.0)])
        samples = _segment_samples(shoulder, elbow, .30) + _segment_samples(elbow, wrist)
        for x,y in samples:
            if cv2.pointPolygonTest(torso_polygon, (float(x),float(y)), False) < 0:
                continue
            row = int(round(y))
            if not 0 <= row < height:
                continue
            run = _central_run(mask[row],sx+(hx-sx)*(row-sy)/torso)
            if run and run[0] <= round(x) <= run[1]:
                reject("arms_occlude_torso")
                break
    half_band = max(2, round(rules.band_half_height_fraction*torso))
    levels = {"shoulder_proxy": sy+rules.shoulder_torso_offset*torso,
              "waist_proxy": sy+rules.waist_torso_fraction*torso, "hip_proxy": hy}
    widths = {}
    for name, center_y in levels.items():
        rows = range(round(center_y)-half_band, round(center_y)+half_band+1)
        region = {"center_y": float(center_y), "y_min": rows.start, "y_max": rows.stop-1,
                  "center_x": float(sx+(hx-sx)*(center_y-sy)/torso), "accepted": False}
        report["analysis_regions"][name] = region
        runs = []
        for y in rows:
            if not 0 <= y < height:
                break
            center_x = sx+(hx-sx)*(y-sy)/torso
            run = _central_run(mask[y], center_x)
            if run is None:
                break
            runs.append((y, *run))
        if len(runs) != len(rows):
            reject("mask_center_missing")
            continue
        row_widths = np.array([right-left+1 for _,left,right in runs])
        median = float(np.median(row_widths))
        spread = float((row_widths.max()-row_widths.min())/median)
        diagnostics[f"{name}_band_relative_spread"] = spread
        if spread > rules.maximum_band_relative_spread:
            reject("outline_unstable")
        if median < rules.minimum_cross_section_width_px:
            reject("outline_too_narrow")
        if median/span > rules.maximum_outline_to_shoulder_joint_span:
            reject("outline_ambiguous")
        arm_checks = {"counts":{},"evidence":[]}
        seen_evidence = set()
        for y,left,right in runs:
            for side,limb,a,b,start in arm_segments:
                interval = _segment_row_interval(a,b,y,start)
                if interval is None:
                    continue
                event = _arm_run_relationship(mask[y],(left,right),interval,rules.arm_near_band_distance_px)
                relationship = event["relationship"]
                arm_checks["counts"][relationship] = arm_checks["counts"].get(relationship,0)+1
                if relationship == "central_run_overlap":
                    reject("arms_touch_analysis_band")
                elif relationship == "nearby_mask_unsupported":
                    # Do not silently accept uncertain mask/pose registration.
                    reject("arm_mask_alignment_uncertain")
                elif relationship == "separate_nearby_foreground":
                    warn("arms_near_analysis_band")
                evidence_key = (side,limb,relationship)
                if evidence_key not in seen_evidence:
                    arm_checks["evidence"].append({"side":side,"limb":limb,"row_y":y,**event})
                    seen_evidence.add(evidence_key)
        region["arm_checks"] = arm_checks
        rep_y,left,right = min(runs, key=lambda r: (abs((r[2]-r[1]+1)-median), abs(r[0]-center_y)))
        widths[name] = {"median_width_px": median, "representative_y": rep_y,
                        "left_x": left, "right_x": right,
                        "band_half_height_px": half_band, "band_rows": len(runs)}
    if reasons:
        return report
    report["status"] = "estimated_visible_outline"
    report["widths_px"] = widths
    s,w,h = (widths[name]["median_width_px"] for name in ("shoulder_proxy", "waist_proxy", "hip_proxy"))
    report["ratios"] = {"shoulder_proxy_to_hip_proxy": s/h,
                        "waist_proxy_to_hip_proxy": w/h,
                        "waist_proxy_to_shoulder_proxy": w/s}
    for region in report["analysis_regions"].values():
        region["accepted"] = True
    return report
