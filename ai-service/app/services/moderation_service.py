"""Hybrid image and Vietnamese text moderation for community posts."""
from __future__ import annotations

import base64
import io
import logging
import os
import re
from pathlib import Path

import httpx
from PIL import Image

logger = logging.getLogger(__name__)
MAX_IMAGE_BYTES = 10 * 1024 * 1024
DEFAULT_BLOCKLIST = {
    "lừa đảo": False,
    "lua dao": False,
    "đánh bạc": False,
    "danh bac": False,
    "cờ bạc": False,
    "co bac": False,
    "đồ khốn": False,
    "do khon": False,
    "chết đi": False,
    "chet di": False,
    "ma túy": True,
    "ma tuy": True,
    "bán dâm": True,
    "ban dam": True,
    "địt mẹ": True,
    "dit me": True,
    "đụ má": True,
    "du ma": True,
}


class ModerationService:
    def __init__(self) -> None:
        self._image_pipeline = None
        self._text_pipeline = None
        self._text_positive_labels = {
            label.strip().lower()
            for label in os.getenv("TOXICITY_POSITIVE_LABELS", "toxic,hate,offensive,abusive").split(",")
            if label.strip()
        }
        raw = os.getenv("MODERATION_BANNED_KEYWORDS", "")
        self._blocklist = dict(DEFAULT_BLOCKLIST)
        for item in raw.split(","):
            entry = item.strip().lower()
            severe = entry.startswith("!")
            word = entry[1:].strip() if severe else entry
            if word:
                self._blocklist[word] = severe

    def load(self) -> None:
        """Load image model once at startup; service degrades safely if unavailable."""
        try:
            from transformers import pipeline
            self._image_pipeline = pipeline(
                "image-classification",
                model=os.getenv("NSFW_MODEL_ID", "Falconsai/nsfw_image_detection"),
                device=-1,
            )
            text_model_id = os.getenv("TOXICITY_MODEL_ID", "").strip()
            if text_model_id:
                try:
                    self._text_pipeline = pipeline("text-classification", model=text_model_id, device=-1)
                except Exception:
                    logger.exception("Optional toxicity classifier unavailable; using the configured keyword rules")
            logger.info("Image moderation model loaded")
        except Exception:
            self._image_pipeline = None
            logger.exception("Image moderation model unavailable; API will fail closed to manual review")

    def moderate_post_content(self, caption: str, image_urls_or_base64: list[str]) -> dict:
        if self._image_pipeline is None:
            raise RuntimeError("Image moderation model is unavailable")
        max_nsfw = 0.0
        flags: list[str] = []
        for index, source in enumerate(image_urls_or_base64, start=1):
            image = self._read_image(source)
            try:
                result = self._image_pipeline(image)
            finally:
                image.close()
            scores = {str(item.get("label", "")).strip().lower(): float(item.get("score", 0)) for item in result}
            score = max((value for label, value in scores.items() if "nsfw" in label or "unsafe" in label), default=0.0)
            max_nsfw = max(max_nsfw, min(1.0, max(0.0, score)))
            if score >= 0.25:
                flags.append(f"Ảnh #{index} có yếu tố nhạy cảm ({score:.1%})")

        normalized = re.sub(r"\s+", " ", caption.lower()).strip()
        matches = [word for word in self._blocklist if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", normalized)]
        severe = any(self._blocklist[word] for word in matches)
        toxic_score = 0.0
        if matches:
            toxic_score = 0.95 if severe else min(0.70, 0.45 + 0.1 * (len(matches) - 1))
            flags.append("Phát hiện từ khóa vi phạm quy định cộng đồng: " + ", ".join(matches[:5]))
        if self._text_pipeline is not None and caption.strip():
            predictions = self._text_pipeline(caption[:4000], truncation=True)
            classified_risk = max(
                (float(item.get("score", 0)) for item in predictions
                 if str(item.get("label", "")).strip().lower() in self._text_positive_labels),
                default=0.0,
            )
            toxic_score = max(toxic_score, min(1.0, classified_risk))
            if classified_risk >= 0.30:
                flags.append(f"Bộ phân loại ngôn ngữ phát hiện nguy cơ độc hại ({classified_risk:.1%})")

        if max_nsfw > 0.75 or toxic_score > 0.70 or severe:
            decision = "rejected"
        elif 0.25 <= max_nsfw <= 0.75 or 0.30 <= toxic_score <= 0.70:
            decision = "pending_review"
        else:
            decision = "active"
        return {"decision": decision, "nsfwScore": round(max_nsfw, 4), "toxicScore": round(toxic_score, 4), "flags": flags}

    @staticmethod
    def _read_image(source: str) -> Image.Image:
        if not isinstance(source, str) or not source:
            raise ValueError("Image source is empty")
        if source.startswith("data:"):
            try:
                payload = source.split(",", 1)[1]
                content = base64.b64decode(payload, validate=True)
            except Exception as exc:
                raise ValueError("Malformed image data URL") from exc
        elif source.startswith(("http://", "https://")):
            with httpx.Client(timeout=8, follow_redirects=False) as client:
                response = client.get(source)
                response.raise_for_status()
                content = response.content
        else:
            path = Path(source).expanduser().resolve()
            content = path.read_bytes()
        if len(content) > MAX_IMAGE_BYTES:
            raise ValueError("Image exceeds 10 MiB moderation limit")
        image = Image.open(io.BytesIO(content))
        image.verify()
        image = Image.open(io.BytesIO(content)).convert("RGB")
        if image.width * image.height > 40_000_000:
            image.close()
            raise ValueError("Image dimensions exceed moderation limit")
        return image
