"""Model 2.2 CLI. Estimates only visible outline proxies under explicit conditions."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from uuid import uuid4

import numpy as np
from PIL import Image

from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from app.services.person_segmenter import DEFAULT_SEGMENTATION_WEIGHTS, PersonSegmenter
from app.services.pose_detector import DEFAULT_WEIGHTS, SERVICE_ROOT, PoseDetector
from app.utils.body_outline_visualization import render_outline_report
from app.utils.image_utils import load_image


def main(argv=None):
    parser = argparse.ArgumentParser(description="Experimental visible silhouette proxies, NOT body measurements")
    parser.add_argument("image",type=Path)
    parser.add_argument("--view",choices=["unknown","front","side","back"],default="unknown",
                        help="Operator declaration, not an automatic camera-view prediction")
    parser.add_argument("--clothing",choices=["unknown","fitted","loose"],default="unknown",
                        help="Operator declaration; unknown/loose blocks ratios")
    parser.add_argument("--pose-weights",type=Path,default=DEFAULT_WEIGHTS)
    parser.add_argument("--seg-weights",type=Path,default=DEFAULT_SEGMENTATION_WEIGHTS)
    parser.add_argument("--device",default="cpu")
    parser.add_argument("--conf",type=float,default=.25)
    parser.add_argument("--keypoint-conf",type=float,default=.5)
    parser.add_argument("--seg-conf",type=float,default=.5)
    parser.add_argument("--imgsz",type=int,default=640)
    parser.add_argument("--output-dir",type=Path,default=SERVICE_ROOT/"uploads"/"body_outline_results")
    args = parser.parse_args(argv)
    root = args.output_dir.expanduser().resolve()
    if not root.is_relative_to(SERVICE_ROOT):
        parser.error("Output directory must be inside ai-service.")
    try:
        image = load_image(args.image)
        analyzer = BodyOutlineAnalyzer(
            PoseDetector(args.pose_weights,args.conf,args.keypoint_conf,args.device,args.imgsz),
            PersonSegmenter(args.seg_weights,args.seg_conf,args.device,args.imgsz),
        )
        report, mask = analyzer.analyze(image,view=args.view,clothing=args.clothing)
        now = datetime.now(timezone.utc)
        report["created_at_utc"] = now.isoformat()
        report["image"]["source"] = str(args.image.expanduser().resolve())
        preview, layout = render_outline_report(image,report,mask)
        report["annotated_layout"] = layout
        folder = root/f"{args.image.stem[:60]}_{now:%Y%m%dT%H%M%S}_{uuid4().hex[:8]}"
        folder.mkdir(parents=True,exist_ok=False)
        output_image, output_json = folder/"annotated.jpg",folder/"result.json"
        output_mask = folder/"person_mask.png" if mask is not None else None
        preview.save(output_image,quality=95)
        if output_mask is not None:
            Image.fromarray(np.asarray(mask,dtype=np.uint8)*255).save(output_mask)
        report["outputs"] = {"annotated_image":str(output_image),"json":str(output_json),
                             "person_mask":str(output_mask) if output_mask else None}
        output_json.write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
    except (ValueError,OSError,RuntimeError) as exc:
        parser.exit(1,f"Error: {exc}\n")
    print(f"Status: {report['status']}")
    for reason in report["reasons"]:
        print(f"Reason: {reason['code']}")
    for warning in report.get("warnings",[]):
        print(f"Warning (non-blocking): {warning['code']}")
    if report["ratios"]:
        print("Visible-outline ratios only:")
        for name,value in report["ratios"].items():
            print(f"  {name}: {value:.3f}")
    print(f"Image: {output_image}\nJSON: {output_json}")
    if output_mask:
        print(f"Mask: {output_mask}")
    return 0 if report["status"] == "estimated_visible_outline" else 2


if __name__ == "__main__":
    raise SystemExit(main())
