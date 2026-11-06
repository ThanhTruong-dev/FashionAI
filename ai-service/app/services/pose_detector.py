"""YOLOv8n-Pose inference only. No training or body-shape classification."""

import math
import os
from pathlib import Path

from app.utils.validators import (
    KEYPOINT_NAMES, REQUIRED_KEYPOINTS, assess_pose,
    keypoint_is_reliable, validate_threshold,
)

SERVICE_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_WEIGHTS = SERVICE_ROOT / "weights" / "yolov8n-pose.pt"


def _finite(value):
    value = float(value)
    return value if math.isfinite(value) else None


def build_pose_report(result, image_size, detection_threshold=0.25, keypoint_threshold=0.5):
    """Convert an Ultralytics result to JSON-safe values, preserving all people."""
    detection_threshold = validate_threshold(detection_threshold, "Detection threshold")
    keypoint_threshold = validate_threshold(keypoint_threshold, "Keypoint threshold")
    width, height = image_size
    persons = []
    boxes = result.boxes
    if boxes is not None and len(boxes):
        coordinates = boxes.xyxy.cpu().tolist()
        scores = boxes.conf.cpu().tolist()
        classes = boxes.cls.cpu().tolist()
        if not (len(coordinates) == len(scores) == len(classes)):
            raise ValueError('Model detection arrays have inconsistent lengths.')
        data = result.keypoints.data.cpu().tolist() if result.keypoints is not None else []
        for i, (bbox, score, class_id) in enumerate(zip(coordinates, scores, classes)):
            if not math.isfinite(float(class_id)) or not math.isfinite(float(score)):
                raise ValueError('Model returned non-finite detection values.')
            if int(class_id) != 0 or score < detection_threshold:
                continue
            if not all(math.isfinite(float(v)) for v in (*bbox, score)):
                raise ValueError("Model returned non-finite detection values.")
            if len(bbox) != 4 or bbox[2] < bbox[0] or bbox[3] < bbox[1]:
                raise ValueError("Model returned an invalid bounding box.")
            if not 0 <= score <= 1:
                raise ValueError('Model returned detection confidence outside [0,1].')
            raw_points = data[i] if i < len(data) else []
            if raw_points and (len(raw_points) != 17 or any(len(p) != 3 for p in raw_points)):
                raise ValueError("Expected 17 COCO keypoints with x, y and confidence.")
            points = []
            for k, name in enumerate(KEYPOINT_NAMES):
                x, y, confidence = map(_finite, raw_points[k]) if raw_points else (None, None, 0.0)
                points.append({
                    "index": k, "name": name, "x": x, "y": y, "confidence": confidence,
                    "reliable": keypoint_is_reliable(x, y, confidence, width, height, keypoint_threshold),
                })
            persons.append({
                "person_id": len(persons) + 1,
                "bbox_xyxy": [float(v) for v in bbox], "confidence": float(score),
                "keypoints": points,
            })
    status, message = assess_pose(persons)
    return {
        "schema_version": 1, "stage": "pose_detection", "model": "yolov8n-pose",
        "status": status, "message": message, "person_count": len(persons),
        "image": {"width": width, "height": height, "coordinates": "exif_corrected_pixels"},
        "thresholds": {"detection": detection_threshold, "keypoint": keypoint_threshold},
        "required_keypoints": list(REQUIRED_KEYPOINTS), "persons": persons,
        "body_shape": None, "body_measurements": None,
        "limitations": [
            "Detected people and keypoints may be missed or incorrect.",
            "Pose-ready does not confirm a frontal full-body view or accurate measurements.",
            "COCO joints do not include waist points or silhouette widths.",
        ],
    }


class PoseDetector:
    def __init__(self, weights=DEFAULT_WEIGHTS, detection_threshold=0.25,
                 keypoint_threshold=0.5, device="cpu", image_size=640):
        self.weights = Path(weights).expanduser().resolve()
        if not self.weights.is_file():
            raise ValueError(f"Missing local weights: {self.weights}. Download them explicitly first.")
        self.detection_threshold = validate_threshold(detection_threshold, "Detection threshold")
        self.keypoint_threshold = validate_threshold(keypoint_threshold, "Keypoint threshold")
        if image_size < 32 or image_size % 32:
            raise ValueError("Inference image size must be a positive multiple of 32.")
        self.image_size = image_size
        self.device = device
        # Keep library settings/caches inside ai-service and prevent dependency auto-install.
        os.environ["YOLO_CONFIG_DIR"] = str(SERVICE_ROOT / "uploads" / ".ultralytics")
        os.environ["MPLCONFIGDIR"] = str(SERVICE_ROOT / "uploads" / ".matplotlib")
        os.environ["YOLO_AUTOINSTALL"] = "false"
        (Path(os.environ["YOLO_CONFIG_DIR"]) / "Ultralytics").mkdir(parents=True, exist_ok=True)
        Path(os.environ["MPLCONFIGDIR"]).mkdir(parents=True, exist_ok=True)
        try:
            from ultralytics import YOLO, settings
        except ImportError as exc:
            raise ValueError("Install requirements-pose.txt in ai-service/.venv first.") from exc
        settings.update({"sync": False})
        try:
            self.model = YOLO(str(self.weights), task="pose")
        except Exception as exc:
            raise ValueError("Cannot load pose weights. Check the file is a complete official checkpoint.") from exc
        if self.model.task != "pose" or list(self.model.names.values()) != ["person"]:
            raise ValueError("Weights must be a human pose model with the person class.")
        if list(getattr(self.model.model.model[-1], "kpt_shape", [])) != [17, 3]:
            raise ValueError("Weights must provide the 17 COCO keypoints and confidence.")

    def analyze(self, image):
        results = self.model.predict(
            source=image, conf=self.detection_threshold, device=self.device,
            imgsz=self.image_size, classes=[0], max_det=300,
            save=False, verbose=False,
        )
        report = build_pose_report(results[0], image.size,
                                   self.detection_threshold, self.keypoint_threshold)
        report["inference"] = {"device": self.device, "image_size": self.image_size,
                               "weights": str(self.weights)}
        return report
