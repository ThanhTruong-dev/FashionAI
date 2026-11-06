"""Compose the unchanged Model 2.1 with pretrained person segmentation."""

from app.services.body_measurement import estimate_visible_outline
from app.services.person_segmenter import PersonSegmenter
from app.services.pose_detector import PoseDetector


class BodyOutlineAnalyzer:
    def __init__(self, pose_detector=None, segmenter=None):
        self.pose_detector = pose_detector if pose_detector is not None else PoseDetector()
        self.segmenter = segmenter if segmenter is not None else PersonSegmenter()

    def analyze(self, image, *, view="unknown", clothing="unknown"):
        pose = self.pose_detector.analyze(image)
        segmentation = self.segmenter.segment(image)
        report = estimate_visible_outline(pose, segmentation, image.size, view=view, clothing=clothing)
        report["pose"] = pose
        report["segmentation"] = {
            "model": segmentation["model"], "person_count": len(segmentation["instances"]),
            "inference": segmentation.get("inference", {}),
            "instances": [{"bbox_xyxy": p["bbox_xyxy"], "confidence": p["confidence"],
                           "mask_available": p["mask"] is not None} for p in segmentation["instances"]],
            "mask_meaning": "visible person including clothing; not body parsing or an anatomical mask",
        }
        mask = segmentation["instances"][0]["mask"] if len(segmentation["instances"]) == 1 else None
        return report, mask
