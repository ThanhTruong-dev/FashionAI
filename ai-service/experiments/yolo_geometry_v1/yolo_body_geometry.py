"""YOLO Pose + YOLO Seg Geometric Width Ratio Body Shape Classifier.

Implements pure computer vision horizontal scanline width measurements (Shoulder, Waist, Hip)
from segmentation masks anchored by COCO pose keypoints.
Produces 5-class predictions (apple, pear, hourglass, rectangle, inverted_triangle, unknown)
and hybrid fusion with ResNet18.
"""
from dataclasses import asdict, dataclass
import math
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

CLASSES = ["apple", "pear", "hourglass", "rectangle", "inverted_triangle"]


@dataclass
class GeometricThresholds:
    # 2D Projected Width Ratio Thresholds (Calibrated on validation cohort)
    hourglass_max_waist_to_hip: float = 0.80
    hourglass_max_waist_to_shoulder: float = 0.82
    hourglass_min_shoulder_to_hip: float = 0.88
    hourglass_max_shoulder_to_hip: float = 1.15

    pear_max_shoulder_to_hip: float = 0.90
    pear_max_waist_to_hip: float = 0.86

    inverted_min_shoulder_to_hip: float = 1.12
    inverted_max_waist_to_shoulder: float = 0.85

    rectangle_min_shoulder_to_hip: float = 0.88
    rectangle_max_shoulder_to_hip: float = 1.15
    rectangle_min_waist_to_hip: float = 0.80
    rectangle_max_waist_to_hip: float = 0.92

    apple_min_waist_to_hip: float = 0.92
    apple_min_waist_to_shoulder: float = 0.90

    # Gate thresholds
    max_tilt_degrees: float = 12.0
    max_lean_degrees: float = 12.0
    min_torso_height_px: int = 60
    min_width_px: int = 20
    borderline_margin: float = 0.02


def _central_run(row, center_x):
    """Find contiguous foreground run containing or closest to center_x."""
    x = int(round(center_x))
    if not (0 <= x < len(row)):
        return None
    if row[x]:
        # Walk left and right from x
        left = x
        while left > 0 and row[left - 1]:
            left -= 1
        right = x
        while right < len(row) - 1 and row[right + 1]:
            right += 1
        return int(left), int(right)
    # If center pixel is 0, find nearest contiguous run
    idxs = np.where(row)[0]
    if len(idxs) == 0:
        return None
    edges = np.diff(np.pad(row.astype(np.int8), (1, 1)))
    starts = np.flatnonzero(edges == 1)
    ends = np.flatnonzero(edges == -1) - 1
    best_dist = 999999
    best_run = None
    for s, e in zip(starts, ends):
        dist = min(abs(s - x), abs(e - x))
        if dist < best_dist:
            best_dist = dist
            best_run = (int(s), int(e))
    # If run is too far from center (>100px), reject
    if best_dist > 100:
        return None
    return best_run


class YOLOBodyGeometryAnalyzer:
    def __init__(self, thresholds=None):
        self.rules = thresholds or GeometricThresholds()

    def analyze(self, image, pose, segmentation):
        """Measures widths and classifies shape based on YOLO Pose & Seg."""
        width, height = image.size
        reasons = []
        diagnostics = {}

        # 1. Check person count
        persons = pose.get("persons", [])
        instances = segmentation.get("instances", [])
        if len(persons) != 1 or len(instances) != 1:
            return {
                "status": "rejected",
                "predicted_shape": "unknown",
                "rejection_reasons": ["single_person_not_detected"],
                "widths": None,
                "ratios": None,
                "measurements": {},
            }

        person = persons[0]
        instance = instances[0]
        mask = instance.get("mask")
        if mask is None or not np.any(mask):
            return {
                "status": "rejected",
                "predicted_shape": "unknown",
                "rejection_reasons": ["mask_missing_or_empty"],
                "widths": None,
                "ratios": None,
                "measurements": {},
            }

        mask = np.asarray(mask, dtype=bool)
        points = {p["name"]: p for p in person.get("keypoints", [])}

        # 2. Check essential joints
        essential = [
            "left_shoulder",
            "right_shoulder",
            "left_hip",
            "right_hip",
            "left_knee",
            "right_knee",
        ]
        if any(
            k not in points
            or not points[k].get("reliable")
            or points[k].get("confidence", 0) < 0.35
            for k in essential
        ):
            return {
                "status": "rejected",
                "predicted_shape": "unknown",
                "rejection_reasons": ["essential_keypoints_unreliable"],
                "widths": None,
                "ratios": None,
                "measurements": {},
            }

        ls, rs = points["left_shoulder"], points["right_shoulder"]
        lh, rh = points["left_hip"], points["right_hip"]

        sy = (ls["y"] + rs["y"]) / 2.0
        hy = (lh["y"] + rh["y"]) / 2.0
        sx = (ls["x"] + rs["x"]) / 2.0
        hx = (lh["x"] + rh["x"]) / 2.0

        torso_h = hy - sy
        shoulder_span = abs(ls["x"] - rs["x"])
        hip_span = abs(lh["x"] - rh["x"])

        if torso_h < self.rules.min_torso_height_px or shoulder_span <= 0 or hip_span <= 0:
            return {
                "status": "rejected",
                "predicted_shape": "unknown",
                "rejection_reasons": ["torso_too_small_or_invalid"],
                "widths": None,
                "ratios": None,
                "measurements": {},
            }

        # Check tilt
        s_tilt = math.degrees(math.atan2(abs(ls["y"] - rs["y"]), max(shoulder_span, 1)))
        h_tilt = math.degrees(math.atan2(abs(lh["y"] - rh["y"]), max(hip_span, 1)))
        lean = math.degrees(math.atan2(abs(sx - hx), max(torso_h, 1)))

        diagnostics["shoulder_tilt_deg"] = s_tilt
        diagnostics["hip_tilt_deg"] = h_tilt
        diagnostics["torso_lean_deg"] = lean

        if s_tilt > self.rules.max_tilt_degrees or h_tilt > self.rules.max_tilt_degrees:
            reasons.append("excessive_tilt")
        if lean > self.rules.max_lean_degrees:
            reasons.append("excessive_lean")

        # 3. Check arm occlusion at waist
        # Check if wrists or forearms cross the central abdomen
        for arm_name in ["left_wrist", "right_wrist", "left_elbow", "right_elbow"]:
            if arm_name in points and points[arm_name].get("reliable"):
                pt = points[arm_name]
                # If wrist/elbow is within waist band (between 0.40 and 0.75 torso) and close to center
                rel_y = (pt["y"] - sy) / max(torso_h, 1)
                rel_x = abs(pt["x"] - (sx + (hx - sx) * rel_y))
                if 0.40 <= rel_y <= 0.75 and rel_x < 0.25 * shoulder_span:
                    reasons.append("arm_occludes_waist")

        # 4. Measure Scanlines at Shoulder, Waist, Hip
        # Shoulder level: 5% below shoulder joints
        y_shoulder = sy + 0.05 * torso_h
        # Waist level: 60% of torso height
        y_waist = sy + 0.60 * torso_h
        # Hip level: at hip joints
        y_hip = hy

        levels = {
            "shoulder": (y_shoulder, sx),
            "waist": (y_waist, sx + 0.60 * (hx - sx)),
            "hip": (y_hip, hx),
        }

        measured_widths = {}
        measurements_detail = {}

        for name, (cy, cx) in levels.items():
            band_rows = [int(round(cy + offset)) for offset in (-2, -1, 0, 1, 2)]
            row_widths = []
            row_bounds = []
            for ry in band_rows:
                if 0 <= ry < height:
                    run = _central_run(mask[ry], cx)
                    if run is not None and (run[1] - run[0] + 1) >= self.rules.min_width_px:
                        w_px = run[1] - run[0] + 1
                        row_widths.append(w_px)
                        row_bounds.append((ry, run[0], run[1]))

            if len(row_widths) < 3:
                reasons.append(f"insufficient_mask_at_{name}")
                measured_widths[name] = 0
            else:
                med_w = float(np.median(row_widths))
                measured_widths[name] = med_w
                # Pick representative row closest to median
                best_row = min(row_bounds, key=lambda b: abs((b[2] - b[1] + 1) - med_w))
                measurements_detail[name] = {
                    "median_width_px": med_w,
                    "y": best_row[0],
                    "x1": best_row[1],
                    "x2": best_row[2],
                }

        s_w = measured_widths.get("shoulder", 0)
        w_w = measured_widths.get("waist", 0)
        h_w = measured_widths.get("hip", 0)

        if s_w <= 0 or w_w <= 0 or h_w <= 0:
            return {
                "status": "cannot_estimate",
                "predicted_shape": "unknown",
                "rejection_reasons": reasons or ["incomplete_width_measurements"],
                "widths": measured_widths,
                "ratios": None,
                "measurements": measurements_detail,
                "diagnostics": diagnostics,
            }

        # Compute Ratios
        sh_ratio = s_w / h_w
        wh_ratio = w_w / h_w
        ws_ratio = w_w / s_w

        ratios = {
            "shoulder_to_hip_ratio": float(sh_ratio),
            "waist_to_hip_ratio": float(wh_ratio),
            "waist_to_shoulder_ratio": float(ws_ratio),
            "shoulder_width_px": float(s_w),
            "waist_width_px": float(w_w),
            "hip_width_px": float(h_w),
            "joint_shoulder_span_px": float(shoulder_span),
            "joint_hip_span_px": float(hip_span),
            "joint_shoulder_to_hip_ratio": float(shoulder_span / max(hip_span, 1)),
        }

        # 5. Classification Logic
        shape = "unknown"
        confidence = 0.5
        rule_reasons = []

        if reasons:
            shape = "unknown"
            rule_reasons.extend(reasons)
        else:
            # Check Apple
            if wh_ratio >= self.rules.apple_min_waist_to_hip or ws_ratio >= self.rules.apple_min_waist_to_shoulder:
                shape = "apple"
                confidence = min(0.95, 0.65 + (wh_ratio - 0.92) * 1.5)
            # Check Pear
            elif sh_ratio <= self.rules.pear_max_shoulder_to_hip and wh_ratio <= self.rules.pear_max_waist_to_hip:
                shape = "pear"
                confidence = min(0.95, 0.65 + (0.90 - sh_ratio) * 1.5)
            # Check Inverted Triangle
            elif sh_ratio >= self.rules.inverted_min_shoulder_to_hip and ws_ratio <= self.rules.inverted_max_waist_to_shoulder:
                shape = "inverted_triangle"
                confidence = min(0.95, 0.65 + (sh_ratio - 1.12) * 1.5)
            # Check Hourglass
            elif (
                self.rules.hourglass_min_shoulder_to_hip <= sh_ratio <= self.rules.hourglass_max_shoulder_to_hip
                and wh_ratio <= self.rules.hourglass_max_waist_to_hip
                and ws_ratio <= self.rules.hourglass_max_waist_to_shoulder
            ):
                shape = "hourglass"
                confidence = min(0.95, 0.65 + (0.80 - wh_ratio) * 1.5)
            # Check Rectangle
            elif (
                self.rules.rectangle_min_shoulder_to_hip <= sh_ratio <= self.rules.rectangle_max_shoulder_to_hip
                and self.rules.rectangle_min_waist_to_hip < wh_ratio <= self.rules.rectangle_max_waist_to_hip
            ):
                shape = "rectangle"
                confidence = 0.75
            else:
                shape = "unknown"
                rule_reasons.append("ambiguous_borderline_ratios")

        return {
            "status": "success" if shape != "unknown" else "unknown",
            "predicted_shape": shape,
            "confidence": float(confidence) if shape != "unknown" else None,
            "rejection_reasons": rule_reasons,
            "widths": measured_widths,
            "ratios": ratios,
            "measurements": measurements_detail,
            "diagnostics": diagnostics,
        }

    def render_measurements(self, image, analysis_result, output_path=None):
        """Draws measurement bars, pose keypoints, and ratio stats onto image."""
        img = image.copy()
        draw = ImageDraw.Draw(img)
        w_img, h_img = img.size

        details = analysis_result.get("measurements", {})
        colors = {
            "shoulder": (255, 215, 0),    # Gold
            "waist": (0, 255, 127),       # Spring Green
            "hip": (255, 105, 180),       # Hot Pink
        }

        for name, item in details.items():
            y = item["y"]
            x1 = item["x1"]
            x2 = item["x2"]
            color = colors.get(name, (255, 255, 255))

            # Draw measurement line
            draw.line([(x1, y), (x2, y)], fill=color, width=4)
            # Draw end tick marks
            draw.line([(x1, y - 6), (x1, y + 6)], fill=color, width=3)
            draw.line([(x2, y - 6), (x2, y + 6)], fill=color, width=3)

            # Draw label text
            lbl = f"{name.upper()}: {item['median_width_px']:.0f}px"
            draw.text((x2 + 8, y - 8), lbl, fill=color)

        # Draw summary box on top-left
        shape = analysis_result.get("predicted_shape", "unknown")
        ratios = analysis_result.get("ratios") or {}
        sh = ratios.get("shoulder_to_hip_ratio", 0)
        wh = ratios.get("waist_to_hip_ratio", 0)

        box_lines = [
            f"YOLO Shape: {shape.upper()}",
            f"S/H: {sh:.3f} | W/H: {wh:.3f}",
            f"Status: {analysis_result.get('status')}",
        ]
        if analysis_result.get("rejection_reasons"):
            box_lines.append(f"Reasons: {','.join(analysis_result['rejection_reasons'])}")

        # Semi-transparent box background
        draw.rectangle([(10, 10), (320, 20 + len(box_lines) * 20)], fill=(0, 0, 0, 180), outline=(255, 255, 255))
        for idx, line in enumerate(box_lines):
            draw.text((18, 16 + idx * 20), line, fill=(255, 255, 255))

        if output_path:
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            img.save(output_path)

        return img

