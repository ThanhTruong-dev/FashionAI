"""Read local images and draw pose results without changing the source file."""

from pathlib import Path
import warnings

from PIL import Image, ImageDraw, ImageOps, UnidentifiedImageError

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_IMAGE_PIXELS = 20_000_000
SUPPORTED_FORMATS = {"JPEG", "PNG", "WEBP"}
SKELETON = (
    (0, 1), (0, 2), (1, 3), (2, 4), (5, 6),
    (5, 7), (7, 9), (6, 8), (8, 10), (5, 11), (6, 12),
    (11, 12), (11, 13), (13, 15), (12, 14), (14, 16),
)


def load_image(path):
    path = Path(path).expanduser().resolve()
    if not path.is_file():
        raise ValueError(f"Image not found: {path}")
    if path.stat().st_size > MAX_UPLOAD_BYTES:
        raise ValueError("Image exceeds 10 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path) as source:
                if source.format not in SUPPORTED_FORMATS:
                    raise ValueError("Only JPEG, PNG and WEBP images are supported.")
                if source.width * source.height > MAX_IMAGE_PIXELS:
                    raise ValueError("Image exceeds 20 million pixels.")
                if getattr(source, "n_frames", 1) > 1:
                    raise ValueError("Animated images are not supported.")
                corrected = ImageOps.exif_transpose(source)
                if "A" in corrected.getbands() or "transparency" in corrected.info:
                    rgba = corrected.convert("RGBA")
                    background = Image.new("RGBA", rgba.size, "white")
                    return Image.alpha_composite(background, rgba).convert("RGB")
                return corrected.convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError,
            Image.DecompressionBombWarning) as exc:
        raise ValueError(f"Cannot safely decode image: {path.name}") from exc


def draw_pose(image, report):
    """Coordinates refer to the EXIF-corrected input, in pixels."""
    canvas = image.copy()
    draw = ImageDraw.Draw(canvas)
    radius = max(3, round(min(canvas.size) / 180))
    for person in report["persons"]:
        x1, y1, x2, y2 = person["bbox_xyxy"]
        draw.rectangle((x1, y1, x2, y2), outline="#00bfff", width=3)
        label = f"P{person['person_id']} {person['confidence']:.0%}"
        text_box = draw.textbbox((x1 + 4, y1 + 4), label)
        draw.rectangle(text_box, fill="black")
        draw.text((x1 + 4, y1 + 4), label, fill="white")
        points = person["keypoints"]
        for a, b in SKELETON:
            if points[a]["reliable"] and points[b]["reliable"]:
                draw.line((points[a]["x"], points[a]["y"],
                           points[b]["x"], points[b]["y"]), fill="#00cc66", width=3)
        for point in points:
            x, y = point["x"], point["y"]
            if x is None or y is None or not (0 <= x < canvas.width and 0 <= y < canvas.height):
                continue
            if (x, y) == (0, 0):
                continue
            color = "#00cc66" if point["reliable"] else "#ff9900"
            draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=color)
            draw.text((x+radius+1, y), str(point["index"]), fill=color)
    draw.rectangle((0, 0, canvas.width, 36), fill="black")
    draw.text((6, 4), report["status"], fill="white")
    draw.text((6, 20), f"people: {report['person_count']} | pose only", fill="white")
    return canvas
