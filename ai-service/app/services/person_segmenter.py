"""Local pretrained YOLOv8n-Seg inference; no automatic downloads or training."""

import os
from pathlib import Path

import numpy as np

from app.services.pose_detector import SERVICE_ROOT
from app.utils.validators import validate_threshold

DEFAULT_SEGMENTATION_WEIGHTS = SERVICE_ROOT / "weights" / "yolov8n-seg.pt"


class PersonSegmenter:
    def __init__(self, weights=DEFAULT_SEGMENTATION_WEIGHTS, confidence=0.5,
                 device="cpu", image_size=640):
        self.weights = Path(weights).expanduser().resolve()
        if not self.weights.is_file():
            raise ValueError(f"Missing local segmentation weights: {self.weights}")
        self.confidence = validate_threshold(confidence, "Segmentation detection threshold")
        if image_size < 32 or image_size % 32:
            raise ValueError("Inference image size must be a positive multiple of 32.")
        self.device, self.image_size = device, image_size
        config = SERVICE_ROOT / "uploads" / ".ultralytics"
        matplotlib = SERVICE_ROOT / "uploads" / ".matplotlib"
        (config / "Ultralytics").mkdir(parents=True, exist_ok=True)
        matplotlib.mkdir(parents=True, exist_ok=True)
        os.environ.update(YOLO_CONFIG_DIR=str(config), MPLCONFIGDIR=str(matplotlib), YOLO_AUTOINSTALL="false")
        try:
            from ultralytics import YOLO, settings
        except ImportError as exc:
            raise ValueError("Install requirements-body-outline.txt in ai-service/.venv first.") from exc
        settings.update({"sync": False})
        try:
            self.model = YOLO(str(self.weights), task="segment")
        except Exception as exc:
            raise ValueError("Cannot load a complete official segmentation checkpoint.") from exc
        if self.model.task != "segment" or self.model.names.get(0) != "person":
            raise ValueError("Expected COCO instance segmentation weights with person class 0.")

    def segment(self, image):
        result = self.model.predict(
            source=image, classes=[0], conf=self.confidence, device=self.device,
            imgsz=self.image_size, retina_masks=True, max_det=300, save=False, verbose=False,
        )[0]
        instances = []
        if result.boxes is not None:
            for i in range(len(result.boxes)):
                bbox = result.boxes.xyxy[i].cpu().tolist()
                confidence = float(result.boxes.conf[i].cpu())
                if (len(bbox) != 4 or not np.isfinite([*bbox, confidence]).all()
                        or not 0 <= confidence <= 1 or bbox[2] < bbox[0] or bbox[3] < bbox[1]):
                    raise ValueError('Segmentation returned invalid detection coordinates/confidence.')
                mask = None
                if result.masks is not None and i < len(result.masks.data):
                    raw = result.masks.data[i].cpu().numpy()
                    # retina_masks=True maps masks to the original, EXIF-corrected image.
                    if raw.shape != (image.height, image.width) or not np.isfinite(raw).all():
                        raise ValueError("Segmentation mask does not align with the original image.")
                    mask = raw >= 0.5
                instances.append({
                    "bbox_xyxy": bbox, "confidence": confidence, "mask": mask,
                })
        return {"model": "yolov8n-seg", "instances": instances,
                "inference": {"weights": str(self.weights), "device": self.device,
                              "image_size": self.image_size, "detection_threshold": self.confidence,
                              "retina_masks": True}}
