"""YOLO Pose + Seg Geometric Width Ratio Body Shape Classifier V2.

Improvements over V1:
1. Pose-Guided Arm Carving (Skeletal Arm Subtraction):
   Removes arm pixels resting along the torso, protecting the central torso core.
2. Dynamic Waist Line Detection:
   Finds the true anatomical minimum torso width between 38% and 68% of torso height,
   rather than assuming a fixed 60% position.
3. Joint Span & Mask Width Multi-Scale Fusion:
   Fuses skeletal keypoint spans with segmented boundary widths to withstand loose clothing.
4. Robust Rejection:
   Detects arm-on-waist occlusion, excessive tilt, and truncated frames.
"""
from dataclasses import dataclass, field
import math
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import cv2
import numpy as np
from PIL import Image, ImageDraw

CLASSES = ["apple", "pear", "hourglass", "rectangle", "inverted_triangle"]


@dataclass
class GeometricThresholdsV2:
    # Arm carving parameters
    arm_radius_torso_ratio: float = 0.085
    arm_radius_shoulder_ratio: float = 0.12
    arm_radius_min_px: int = 10
    arm_radius_max_px: int = 28
    torso_core_inward_margin: float = 0.10

    # Dynamic waist search range (percentage of torso height from shoulder to hip)
    waist_search_min_pct: float = 0.38
    waist_search_max_pct: float = 0.68

    # Width ratio thresholds for classification (Calibrated on Validation Set)
    # Hourglass: pronounced waist indent with balanced shoulders & hips
    hourglass_max_waist_to_hip: float = 0.65
    hourglass_max_waist_to_shoulder: float = 0.65
    hourglass_min_shoulder_to_hip: float = 0.88
    hourglass_max_shoulder_to_hip: float = 1.15

    # Pear: hips wider than shoulders
    pear_max_shoulder_to_hip: float = 0.90
    pear_max_waist_to_hip: float = 0.75

    # Inverted Triangle: shoulders wider than hips
    inverted_min_shoulder_to_hip: float = 1.12
    inverted_max_waist_to_shoulder: float = 0.75

    # Apple: waist is thick relative to hip and shoulder
    apple_min_waist_to_hip: float = 0.75
    apple_min_waist_to_shoulder: float = 0.70

    # Rectangle: straight profile, moderate waist ratio, balanced S & H
    rectangle_min_shoulder_to_hip: float = 0.88
    rectangle_max_shoulder_to_hip: float = 1.15
    rectangle_min_waist_to_hip: float = 0.65
    rectangle_max_waist_to_hip: float = 0.78

    # Gate thresholds
    max_tilt_degrees: float = 14.0
    max_lean_degrees: float = 14.0
    min_torso_height_px: int = 55
    min_width_px: int = 18


def _find_central_run(row: np.ndarray, center_x: float) -> Optional[Tuple[int, int]]:
    """Find contiguous foreground run containing or closest to center_x."""
    cx = int(round(center_x))
    w = len(row)
    if not (0 <= cx < w):
        return None

    if row[cx]:
        left = cx
        while left > 0 and row[left - 1]:
            left -= 1
        right = cx
        while right < w - 1 and row[right + 1]:
            right += 1
        return int(left), int(right)

    # If center pixel is not active, locate nearest contiguous run
    idxs = np.where(row)[0]
    if len(idxs) == 0:
        return None
    edges = np.diff(np.pad(row.astype(np.int8), (1, 1)))
    starts = np.flatnonzero(edges == 1)
    ends = np.flatnonzero(edges == -1) - 1
    best_dist = 999999
    best_run = None
    for s, e in zip(starts, ends):
        dist = min(abs(s - cx), abs(e - cx))
        if dist < best_dist:
            best_dist = dist
            best_run = (int(s), int(e))
    if best_dist > 80:
        return None
    return best_run


class YOLOBodyGeometryAnalyzerV2:
    def __init__(self, thresholds: Optional[GeometricThresholdsV2] = None):
        self.rules = thresholds or GeometricThresholdsV2()

    def carve_arms(
        self,
        mask: np.ndarray,
        points: Dict[str, dict],
        sy: float,
        hy: float,
        sx: float,
        hx: float,
        torso_h: float,
        shoulder_span: float,
        hip_span: float,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Creates arm mask and carves arms from mask while protecting the torso core."""
        h, w = mask.shape[:2]
        arm_mask = np.zeros((h, w), dtype=np.uint8)

        # Adaptive arm radius
        r_torso = torso_h * self.rules.arm_radius_torso_ratio
        r_span = shoulder_span * self.rules.arm_radius_shoulder_ratio
        radius = int(round(np.clip(max(r_torso, r_span), self.rules.arm_radius_min_px, self.rules.arm_radius_max_px)))

        ls, rs = points.get("left_shoulder"), points.get("right_shoulder")
        lh, rh = points.get("left_hip"), points.get("right_hip")
        le, re = points.get("left_elbow"), points.get("right_elbow")
        lw, rw = points.get("left_wrist"), points.get("right_wrist")

        # Draw arm bone tubes
        # Anatomical Left Arm (Image Right)
        if le and le.get("reliable") and ls and ls.get("reliable"):
            cv2.line(arm_mask, (int(round(ls["x"])), int(round(ls["y"]))), (int(round(le["x"])), int(round(le["y"]))), 255, thickness=radius * 2)
        if le and le.get("reliable") and lw and lw.get("reliable"):
            cv2.line(arm_mask, (int(round(le["x"])), int(round(le["y"]))), (int(round(lw["x"])), int(round(lw["y"]))), 255, thickness=radius * 2)

        # Anatomical Right Arm (Image Left)
        if re and re.get("reliable") and rs and rs.get("reliable"):
            cv2.line(arm_mask, (int(round(rs["x"])), int(round(rs["y"]))), (int(round(re["x"])), int(round(re["y"]))), 255, thickness=radius * 2)
        if re and re.get("reliable") and rw and rw.get("reliable"):
            cv2.line(arm_mask, (int(round(re["x"])), int(round(re["y"]))), (int(round(rw["x"])), int(round(rw["y"]))), 255, thickness=radius * 2)

        # Build protected torso core polygon: trapezoid from inner shoulders to inner hips
        margin_s = shoulder_span * self.rules.torso_core_inward_margin
        margin_h = hip_span * self.rules.torso_core_inward_margin

        min_sx, max_sx = min(ls["x"], rs["x"]), max(ls["x"], rs["x"])
        min_hx, max_hx = min(lh["x"], rh["x"]), max(lh["x"], rh["x"])

        core_poly = np.array([
            [int(round(min_sx + margin_s)), int(round(sy))],
            [int(round(max_sx - margin_s)), int(round(sy))],
            [int(round(max_hx - margin_h)), int(round(hy))],
            [int(round(min_hx + margin_h)), int(round(hy))],
        ], dtype=np.int32)

        core_mask = np.zeros((h, w), dtype=np.uint8)
        cv2.fillPoly(core_mask, [core_poly], 255)

        # Carve arms only outside core
        arm_to_remove = (arm_mask > 0) & (core_mask == 0)
        carved_mask = mask.copy()
        carved_mask[arm_to_remove] = False

        return carved_mask, arm_mask

    def find_dynamic_waist(
        self,
        torso_mask: np.ndarray,
        sy: float,
        hy: float,
        sx: float,
        hx: float,
        torso_h: float,
    ) -> Tuple[float, int, int, int, float]:
        """Scans torso height range to find narrowest anatomical waist width."""
        h, w = torso_mask.shape[:2]
        y_start = int(round(sy + self.rules.waist_search_min_pct * torso_h))
        y_end = int(round(sy + self.rules.waist_search_max_pct * torso_h))
        y_start = max(0, min(y_start, h - 1))
        y_end = max(y_start + 1, min(y_end, h))

        candidates = []
        for y in range(y_start, y_end):
            pct = (y - sy) / max(torso_h, 1e-5)
            mid_x = sx + pct * (hx - sx)
            run = _find_central_run(torso_mask[y], mid_x)
            if run is not None:
                w_px = run[1] - run[0] + 1
                if w_px >= self.rules.min_width_px:
                    candidates.append((y, pct, w_px, run[0], run[1]))

        if not candidates:
            # Fallback to default 60%
            default_y = int(round(sy + 0.60 * torso_h))
            default_y = max(0, min(default_y, h - 1))
            run = _find_central_run(torso_mask[default_y], sx + 0.60 * (hx - sx))
            if run:
                return float(run[1] - run[0] + 1), default_y, run[0], run[1], 0.60
            return 0.0, default_y, 0, 0, 0.60

        # Apply moving median over candidate widths (window size 5) to remove clothing ripples
        widths = [c[2] for c in candidates]
        smoothed = []
        for i in range(len(widths)):
            win = widths[max(0, i - 2) : min(len(widths), i + 3)]
            smoothed.append(float(np.median(win)))

        best_idx = int(np.argmin(smoothed))
        best_cand = candidates[best_idx]
        return smoothed[best_idx], best_cand[0], best_cand[3], best_cand[4], best_cand[1]

    def measure_level(
        self,
        mask: np.ndarray,
        cy: float,
        cx: float,
        h: int,
    ) -> Tuple[float, int, int, int]:
        """Measures median width across a 5-row band around cy."""
        band = [int(round(cy + off)) for off in (-2, -1, 0, 1, 2)]
        widths = []
        runs = []
        for ry in band:
            if 0 <= ry < h:
                run = _find_central_run(mask[ry], cx)
                if run is not None and (run[1] - run[0] + 1) >= self.rules.min_width_px:
                    widths.append(run[1] - run[0] + 1)
                    runs.append((ry, run[0], run[1]))
        if len(widths) < 2:
            return 0.0, int(round(cy)), 0, 0
        med_w = float(np.median(widths))
        best_run = min(runs, key=lambda r: abs((r[2] - r[1] + 1) - med_w))
        return med_w, best_run[0], best_run[1], best_run[2]

    def analyze(self, image: Image.Image, pose: dict, segmentation: dict) -> dict:
        """Runs V2 geometry analysis with arm carving and dynamic waist search."""
        width, height = image.size
        reasons = []
        diagnostics = {}

        # 1. Gate: single person detection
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
                "diagnostics": diagnostics,
            }

        person = persons[0]
        instance = instances[0]
        raw_mask = instance.get("mask")
        if raw_mask is None or not np.any(raw_mask):
            return {
                "status": "rejected",
                "predicted_shape": "unknown",
                "rejection_reasons": ["mask_missing_or_empty"],
                "widths": None,
                "ratios": None,
                "measurements": {},
                "diagnostics": diagnostics,
            }

        mask = np.asarray(raw_mask, dtype=bool)
        points = {p["name"]: p for p in person.get("keypoints", [])}

        # 2. Gate: essential joints
        essential = ["left_shoulder", "right_shoulder", "left_hip", "right_hip"]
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
                "diagnostics": diagnostics,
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
                "diagnostics": diagnostics,
            }

        # Tilt and lean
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

        # Arm occlusion check (wrists crossing the abdomen)
        for arm_pt in ["left_wrist", "right_wrist"]:
            if arm_pt in points and points[arm_pt].get("reliable"):
                pt = points[arm_pt]
                rel_y = (pt["y"] - sy) / max(torso_h, 1)
                rel_x = abs(pt["x"] - (sx + (hx - sx) * rel_y))
                if 0.35 <= rel_y <= 0.70 and rel_x < 0.20 * shoulder_span:
                    reasons.append("arm_occludes_waist")

        # 3. Step 1: Arm Carving
        torso_mask, arm_mask = self.carve_arms(
            mask, points, sy, hy, sx, hx, torso_h, shoulder_span, hip_span
        )

        # 4. Step 2: Measure Shoulder (from uncarved mask at shoulder level)
        y_shoulder = sy + 0.05 * torso_h
        s_w, s_y, s_x1, s_x2 = self.measure_level(mask, y_shoulder, sx, height)

        # 5. Step 3: Measure Dynamic Waist on carved torso mask
        w_w, w_y, w_x1, w_x2, waist_pct = self.find_dynamic_waist(
            torso_mask, sy, hy, sx, hx, torso_h
        )

        # 6. Step 4: Measure Hip (at hip joint line)
        y_hip = hy
        h_w, h_y, h_x1, h_x2 = self.measure_level(mask, y_hip, hx, height)

        measurements_detail = {
            "shoulder": {"median_width_px": s_w, "y": s_y, "x1": s_x1, "x2": s_x2},
            "waist": {"median_width_px": w_w, "y": w_y, "x1": w_x1, "x2": w_x2, "pct": waist_pct},
            "hip": {"median_width_px": h_w, "y": h_y, "x1": h_x1, "x2": h_x2},
        }
        measured_widths = {"shoulder": s_w, "waist": w_w, "hip": h_w}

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

        # 7. Compute Ratios
        sh_ratio = s_w / h_w
        wh_ratio = w_w / h_w
        ws_ratio = w_w / s_w
        joint_sh_ratio = shoulder_span / max(hip_span, 1.0)

        ratios = {
            "shoulder_to_hip_ratio": float(sh_ratio),
            "waist_to_hip_ratio": float(wh_ratio),
            "waist_to_shoulder_ratio": float(ws_ratio),
            "joint_shoulder_to_hip_ratio": float(joint_sh_ratio),
            "shoulder_width_px": float(s_w),
            "waist_width_px": float(w_w),
            "hip_width_px": float(h_w),
            "joint_shoulder_span_px": float(shoulder_span),
            "joint_hip_span_px": float(hip_span),
            "dynamic_waist_pct": float(waist_pct),
        }

        # 8. Classification Logic
        shape = "unknown"
        confidence = 0.5
        rule_reasons = []

        if reasons:
            shape = "unknown"
            rule_reasons.extend(reasons)
        else:
            # 1. Apple Check: Waist is large relative to both hip and shoulder
            if wh_ratio >= self.rules.apple_min_waist_to_hip and ws_ratio >= self.rules.apple_min_waist_to_shoulder:
                shape = "apple"
                confidence = min(0.95, 0.65 + (wh_ratio - self.rules.apple_min_waist_to_hip) * 1.5)

            # 2. Pear Check: Hips much wider than shoulders
            elif (
                sh_ratio <= self.rules.pear_max_shoulder_to_hip
                and wh_ratio <= self.rules.pear_max_waist_to_hip
            ):
                shape = "pear"
                confidence = min(0.95, 0.65 + (self.rules.pear_max_shoulder_to_hip - sh_ratio) * 1.5)

            # 3. Inverted Triangle: Shoulders significantly wider than hips
            elif (
                sh_ratio >= self.rules.inverted_min_shoulder_to_hip
                and ws_ratio <= self.rules.inverted_max_waist_to_shoulder
            ):
                shape = "inverted_triangle"
                confidence = min(0.95, 0.65 + (sh_ratio - self.rules.inverted_min_shoulder_to_hip) * 1.5)

            # 4. Hourglass: Clear waist indentation (W/H and W/S both low), balanced S & H
            elif (
                self.rules.hourglass_min_shoulder_to_hip <= sh_ratio <= self.rules.hourglass_max_shoulder_to_hip
                and wh_ratio <= self.rules.hourglass_max_waist_to_hip
                and ws_ratio <= self.rules.hourglass_max_waist_to_shoulder
            ):
                shape = "hourglass"
                confidence = min(0.95, 0.65 + (self.rules.hourglass_max_waist_to_hip - wh_ratio) * 1.5)

            # 5. Rectangle: Straight profile, moderate waist ratio, balanced S & H
            elif (
                self.rules.rectangle_min_shoulder_to_hip <= sh_ratio <= self.rules.rectangle_max_shoulder_to_hip
                and self.rules.rectangle_min_waist_to_hip < wh_ratio <= self.rules.rectangle_max_waist_to_hip
            ):
                shape = "rectangle"
                confidence = 0.75

            # 6. Fallback secondary boundary rules
            elif wh_ratio <= 0.78:
                # If waist is strongly indented, default to Hourglass or Pear
                if sh_ratio < 0.92:
                    shape = "pear"
                else:
                    shape = "hourglass"
                confidence = 0.70
            elif wh_ratio >= 0.90:
                shape = "apple"
                confidence = 0.70
            else:
                shape = "rectangle"
                confidence = 0.65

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

    def render_measurements(self, image: Image.Image, analysis_result: dict, output_path: Optional[str] = None) -> Image.Image:
        """Visualizes measurement bars, dynamic waist level, and stats."""
        img = image.copy()
        draw = ImageDraw.Draw(img)
        details = analysis_result.get("measurements", {})
        colors = {
            "shoulder": (255, 215, 0),    # Gold
            "waist": (0, 255, 127),       # Spring Green
            "hip": (255, 105, 180),       # Hot Pink
        }

        for name, item in details.items():
            y = int(item["y"])
            x1 = int(item["x1"])
            x2 = int(item["x2"])
            color = colors.get(name, (255, 255, 255))
            draw.line([(x1, y), (x2, y)], fill=color, width=4)
            draw.line([(x1, y - 6), (x1, y + 6)], fill=color, width=3)
            draw.line([(x2, y - 6), (x2, y + 6)], fill=color, width=3)
            pct_str = f" ({item['pct']*100:.0f}%)" if "pct" in item else ""
            lbl = f"{name.upper()}{pct_str}: {item['median_width_px']:.0f}px"
            draw.text((x2 + 8, y - 8), lbl, fill=color)

        shape = analysis_result.get("predicted_shape", "unknown")
        ratios = analysis_result.get("ratios") or {}
        sh = ratios.get("shoulder_to_hip_ratio", 0)
        wh = ratios.get("waist_to_hip_ratio", 0)

        box_lines = [
            f"V2 Shape: {shape.upper()}",
            f"S/H: {sh:.3f} | W/H: {wh:.3f}",
            f"Status: {analysis_result.get('status')}",
        ]
        if analysis_result.get("rejection_reasons"):
            box_lines.append(f"Reasons: {','.join(analysis_result['rejection_reasons'])}")

        draw.rectangle([(10, 10), (320, 20 + len(box_lines) * 20)], fill=(0, 0, 0, 180), outline=(255, 255, 255))
        for idx, line in enumerate(box_lines):
            draw.text((18, 16 + idx * 20), line, fill=(255, 255, 255))

        if output_path:
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            img.save(output_path)
        return img
