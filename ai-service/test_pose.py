"""Standalone pose inspection. Does not call the API, FashionNet or a database."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from uuid import uuid4

from app.services.pose_detector import DEFAULT_WEIGHTS, SERVICE_ROOT, PoseDetector
from app.utils.image_utils import draw_pose, load_image


def main(argv=None):
    parser = argparse.ArgumentParser(description="Detect people and 17 COCO keypoints with YOLOv8n-Pose")
    parser.add_argument("image", type=Path, help="Local JPG/PNG/WEBP image path")
    parser.add_argument("--weights", type=Path, default=DEFAULT_WEIGHTS)
    parser.add_argument("--output-dir", type=Path, default=SERVICE_ROOT / "uploads" / "pose_results")
    parser.add_argument("--conf", type=float, default=0.25, help="Person confidence threshold (default: 0.25)")
    parser.add_argument("--keypoint-conf", type=float, default=0.5, help="Keypoint confidence threshold (default: 0.5)")
    parser.add_argument("--device", default="cpu", help="cpu or CUDA device, e.g. 0")
    parser.add_argument("--imgsz", type=int, default=640)
    args = parser.parse_args(argv)
    output_root = args.output_dir.expanduser().resolve()
    if not output_root.is_relative_to(SERVICE_ROOT):
        parser.error("Output directory must be inside ai-service.")
    try:
        image = load_image(args.image)
        detector = PoseDetector(args.weights, args.conf, args.keypoint_conf, args.device, args.imgsz)
        report = detector.analyze(image)
        now = datetime.now(timezone.utc)
        report["created_at_utc"] = now.isoformat()
        report["image"]["source"] = str(args.image.expanduser().resolve())
        # A separate folder per run prevents overwriting the input or an earlier result.
        stem = args.image.stem[:60]
        output = output_root / f"{stem}_{now:%Y%m%dT%H%M%S}_{uuid4().hex[:8]}"
        output.mkdir(parents=True, exist_ok=False)
        image_path = output / "annotated.jpg"
        json_path = output / "result.json"
        report["outputs"] = {"annotated_image": str(image_path), "json": str(json_path)}
        draw_pose(image, report).save(image_path, quality=95)
        json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    print(f"Status: {report['status']} | detected people: {report['person_count']}")
    for person in report["persons"]:
        missing = person["missing_required_keypoints"]
        print(f"P{person['person_id']} missing required keypoints: {', '.join(missing) or 'none'}")
    print(f"Image: {image_path}")
    print(f"JSON: {json_path}")
    return 0 if report["status"] == "pose_ready" else 2


if __name__ == "__main__":
    raise SystemExit(main())
