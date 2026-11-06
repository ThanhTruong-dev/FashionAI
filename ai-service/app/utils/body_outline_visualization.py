"""Diagnostic preview with explicit source-coordinate offsets and quality state."""

import textwrap

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from app.utils.image_utils import SKELETON


def render_outline_report(image, report, mask=None):
    pixels = np.asarray(image).copy()
    valid_mask = mask is not None and np.asarray(mask).shape == (image.height, image.width)
    if valid_mask:
        mask = np.asarray(mask, dtype=bool)
        pixels[mask] = (pixels[mask]*.72 + np.array([30,180,220])*.28).astype(np.uint8)
    preview = Image.fromarray(pixels)
    draw = ImageDraw.Draw(preview)
    if valid_mask:
        contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            coordinates = [tuple(map(int,p[0])) for p in contour]
            if len(coordinates) > 1:
                draw.line(coordinates+[coordinates[0]], fill="#ee66dd", width=2)
    for person in report.get("pose", {}).get("persons", []):
        points = person["keypoints"]
        draw.rectangle(person["bbox_xyxy"], outline="#40c8ff", width=2)
        for a,b in SKELETON:
            if points[a]["reliable"] and points[b]["reliable"]:
                draw.line((points[a]["x"],points[a]["y"],points[b]["x"],points[b]["y"]),
                          fill="#aaffaa", width=2)
        for point in points:
            if point["reliable"]:
                x,y = point["x"],point["y"]
                draw.ellipse((x-3,y-3,x+3,y+3), fill="#aaffaa")
    colors = {"shoulder_proxy":"#ffdc60", "waist_proxy":"#63efae", "hip_proxy":"#ff9ec7"}
    for name, region in report["analysis_regions"].items():
        color = colors[name] if region["accepted"] else "#ffaa44"
        for y in (region["y_min"],region["y_max"]):
            for x in range(0,image.width,12):
                draw.line((x,y,min(x+6,image.width-1),y), fill=color)
        if report["widths_px"]:
            section = report["widths_px"][name]
            y,left,right = section["representative_y"],section["left_x"],section["right_x"]
            draw.line((left,y,right,y), fill=color, width=4)
            draw.line((left,y-6,left,y+6), fill=color, width=2)
            draw.line((right,y-6,right,y+6), fill=color, width=2)
    font = ImageFont.load_default(size=14)
    lines = ["Mask: magenta outline / blue tint. Keypoints: pale green.",
             "Dashed bands: proposed proxy locations. Solid lines: accepted widths.",
             "Waist proxy is fixed at 60% of shoulder-to-hip joint height."]
    if report["ratios"]:
        for name,value in report["ratios"].items():
            lines.append(f"{name}: {value:.3f}")
    else:
        lines.append("No ratios returned. Reasons:")
        lines.extend("- "+r["code"] for r in report["reasons"][:8])
        if len(report["reasons"]) > 8:
            lines.append("More reasons in result.json.")
    if report.get("warnings"):
        lines.append("Non-blocking warnings:")
        lines.extend("- "+w["code"] for w in report["warnings"])
    lines.append("Pixel silhouettes include clothing; not cm, circumferences or body-shape labels.")
    canvas_width = max(640,image.width)
    wrapped = [part for line in lines for part in textwrap.wrap(line,width=max(60,canvas_width//8))]
    header_height = 76
    footer_height = 24 + 20*len(wrapped)
    canvas = Image.new("RGB",(canvas_width,image.height+header_height+footer_height),"#121826")
    offset_x = (canvas_width-image.width)//2
    canvas.paste(preview,(offset_x,header_height))
    draw = ImageDraw.Draw(canvas)
    draw.text((12,10),"Model 2.2 / experimental visible outline",font=font,fill="white")
    color = "#63efae" if report["ratios"] else "#ffaa44"
    draw.text((12,32),report["status"],font=font,fill=color)
    draw.text((12,54),"Quality gates are unvalidated heuristics. No anatomical measurements.",font=font,fill="white")
    for i,line in enumerate(wrapped):
        draw.text((12,header_height+image.height+12+i*20),line,font=font,fill="white")
    return canvas,{"source_origin_xy":[offset_x,header_height],
                   "width":canvas.width,"height":canvas.height,
                   "note":"JSON coordinates refer to the source image before preview padding."}
