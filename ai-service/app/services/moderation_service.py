"""Hybrid image and Vietnamese text moderation for community posts."""
from __future__ import annotations

import base64
import io
import logging
import os
import re
import unicodedata
from pathlib import Path

import httpx
from PIL import Image

logger = logging.getLogger(__name__)
MAX_IMAGE_BYTES = 10 * 1024 * 1024

_VI_TONE_CANONICAL_PAIRS = (
    ("uý", "úy"),
    ("uỳ", "ùy"),
    ("uỷ", "ủy"),
    ("uỹ", "ũy"),
    ("uỵ", "ụy"),
    ("oá", "óa"),
    ("oà", "òa"),
    ("oả", "ỏa"),
    ("oã", "õa"),
    ("oạ", "ọa"),
    ("oé", "óe"),
    ("oè", "òe"),
    ("oẻ", "ỏe"),
    ("oẽ", "õe"),
    ("oẹ", "ọe"),
)


def _canonicalize_vi_tones(text: str) -> str:
    normalized = unicodedata.normalize("NFC", text or "").lower()
    for src, dst in _VI_TONE_CANONICAL_PAIRS:
        normalized = normalized.replace(src, dst)
    return normalized


def _strip_vietnamese_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", (text or "").replace("đ", "d").replace("Đ", "D"))
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


UNAMBIGUOUS_ASCII_BLOCKLIST = {
    "thuoc lac": True,
    "bong cuoi": True,
    "heroin": True,
    "cocaine": True,
    "ketamine": True,
    "dit me": True,
    "ditme": True,
    "du ma": True,
    "vai lon": True,
    "vailon": True,
    "khon nan": True,
    "oc cho": True,
    "vo hoc": True,
    "rac ruoi": True,
    "ngu nhu cho": True,
    "cho chet": True,
    "giet nguoi": True,
    "chem giet": True,
    "xac chet": True,
    "tu sat": True,
    "khung bo": True,
    "khieu dam": True,
    "hiep dam": True,
    "au dam": True,
    "cuong hiep": True,
    "thu dam": True,
    "gai goi": True,
    "phim sex": True,
    "clip sex": True,
    "chat sex": True,
    "danh bac": False,
    "lua dao": False,
    "tai xiu": False,
    "xoc dia": False,
}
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
    "máu me": False,
    "ghê rợn": False,
    "ghe ron": False,
    "bạo lực": False,
    "bao luc": False,
    "cá độ": False,
    "lô đề": False,
    "tài xỉu": False,
    "xóc đĩa": False,
    "ngu": False,
    "đĩ": False,
    "shit": False,
    "ma túy": True,
    "ma túy đá": True,
    "ma tuy": True,
    "thuốc lắc": True,
    "cần sa": True,
    "heroin": True,
    "cocaine": True,
    "ketamine": True,
    "bóng cười": True,
    "chơi đá": True,
    "hút cần": True,
    "đập đá": True,
    "khủng bố": True,
    "bán dâm": True,
    "ban dam": True,
    "mại dâm": True,
    "mai dam": True,
    "mua dâm": True,
    "khiêu dâm": True,
    "hiếp dâm": True,
    "ấu dâm": True,
    "bạo dâm": True,
    "cưỡng hiếp": True,
    "thủ dâm": True,
    "gái gọi": True,
    "gái bao": True,
    "gái ngành": True,
    "gái bán hoa": True,
    "đi khách": True,
    "con phò": True,
    "đồ phò": True,
    "làm phò": True,
    "cave": True,
    "chịch": True,
    "làm tình": True,
    "phim sex": True,
    "clip sex": True,
    "ảnh sex": True,
    "chat sex": True,
    "call sex": True,
    "clip nóng": True,
    "ảnh nóng": True,
    "lộ clip": True,
    "web đen": True,
    "phim heo": True,
    "phim cấp 3": True,
    "sex": True,
    "porn": True,
    "pornhub": True,
    "xvideos": True,
    "xnxx": True,
    "hentai": True,
    "onlyfans": True,
    "sugar baby": True,
    "sugar daddy": True,
    "địt mẹ": True,
    "dit me": True,
    "ditme": True,
    "đụ má": True,
    "du ma": True,
    "địt": True,
    "đụ": True,
    "lồn": True,
    "cặc": True,
    "buồi": True,
    "đéo": True,
    "vãi lồn": True,
    "vai lon": True,
    "vailon": True,
    "đm": True,
    "đkm": True,
    "đcm": True,
    "vcl": True,
    "đmm": True,
    "dmm": True,
    "khốn nạn": True,
    "khon nan": True,
    "mất dạy": True,
    "mat day": True,
    "óc chó": True,
    "oc cho": True,
    "vô học": True,
    "vo hoc": True,
    "rác rưởi": True,
    "rac ruoi": True,
    "thằng chó": True,
    "thang cho": True,
    "con chó": True,
    "con cho": True,
    "đồ chó": True,
    "do cho": True,
    "chó chết": True,
    "cho chet": True,
    "ngu như chó": True,
    "ngu nhu cho": True,
    "địtmẹ": True,
    "đụmá": True,
    "vãilồn": True,
    "matúy": True,
    "con đĩ": True,
    "đĩ điếm": True,
    "con điếm": True,
    "bố láo": True,
    "mẹ mày": True,
    "cha mày": True,
    "đồ ngu": True,
    "do ngu": True,
    "ngu ngốc": True,
    "ngu si": True,
    "đồ điên": True,
    "do dien": True,
    "con điên": True,
    "thằng điên": True,
    "cút đi": True,
    "cut di": True,
    "biến đi": True,
    "bien di": True,
    "fuck": True,
    "fucking": True,
    "bitch": True,
    "asshole": True,
    "motherfucker": True,
    "kill yourself": True,
    "giết người": True,
    "giet nguoi": True,
    "tự tử": True,
    "tự sát": True,
    "tu sat": True,
    "chém giết": True,
    "chem giet": True,
    "xác chết": True,
    "xac chet": True,
}

SAFE_VISUAL_LABELS = [
    "a normal fashion outfit photo of a person wearing clothes",
    "a beauty portrait, celebrity headshot, or close-up face photo of a person",
    "a clean selfie, mirror photo, or street style fashion photography",
    "clothing, dress, shirt, shoes, or fashion accessories product photo",
    "a harmless everyday lifestyle, food, pet, art, or landscape photo",
]

UNSAFE_VISUAL_LABELS = {
    "a terrifying horror movie monster, demon, ghost, zombie, or nightmarish creepy face": "kinh dị / rùng rợn",
    "graphic blood, gore, severe open wound, dead corpse, or gruesome mutilation": "máu me / ghê rợn",
    "violent physical assault, brutal fight, shooting, or murder scene": "bạo lực",
    "a gun, knife weapon, firearm, or self-harm injury": "vũ khí / nguy hiểm",
}

ALL_VISUAL_SAFETY_LABELS = list(SAFE_VISUAL_LABELS) + list(UNSAFE_VISUAL_LABELS.keys())


class ModerationService:
    def __init__(self) -> None:
        self._image_pipeline = None
        self._safety_pipeline = None
        self._text_pipeline = None
        self._text_model_id = os.getenv("TOXICITY_MODEL_ID", "hoangkkk/phobert-v2-vihsd-toxic").strip()
        self._text_positive_labels = {
            label.strip().lower()
            for label in os.getenv("TOXICITY_POSITIVE_LABELS", "toxic,hate,offensive,abusive").split(",")
            if label.strip()
        }
        raw = os.getenv("MODERATION_BANNED_KEYWORDS", "")
        self._blocklist = {_canonicalize_vi_tones(word): severe for word, severe in DEFAULT_BLOCKLIST.items()}
        for item in raw.split(","):
            entry = item.strip().lower()
            severe = entry.startswith("!")
            word = _canonicalize_vi_tones(entry[1:].strip() if severe else entry)
            if word:
                self._blocklist[word] = severe

    def load(self) -> None:
        """Load image, visual safety, and Vietnamese text toxicity models once at startup."""
        from transformers import pipeline

        try:
            self._image_pipeline = pipeline(
                "image-classification",
                model=os.getenv("NSFW_MODEL_ID", "Falconsai/nsfw_image_detection"),
                device=-1,
            )
            safety_model_id = os.getenv("SAFETY_CLIP_MODEL_ID", "openai/clip-vit-base-patch32").strip()
            if safety_model_id and safety_model_id.lower() not in ("off", "none", "false", "0"):
                try:
                    self._safety_pipeline = pipeline(
                        "zero-shot-image-classification",
                        model=safety_model_id,
                        device=-1,
                    )
                    logger.info("CLIP visual safety moderation model loaded (%s)", safety_model_id)
                except Exception:
                    self._safety_pipeline = None
                    logger.warning("CLIP visual safety moderation model unavailable; continuing with NSFW detector only", exc_info=True)
            logger.info("Image moderation model loaded")
        except Exception:
            self._image_pipeline = None
            logger.exception("Image moderation model unavailable; API will fail closed to manual review")

        if self._text_model_id and self._text_model_id.lower() not in ("off", "none", "false", "0"):
            try:
                self._text_pipeline = pipeline("text-classification", model=self._text_model_id, device=-1)
                logger.info("Text toxicity moderation model loaded (%s)", self._text_model_id)
            except Exception:
                self._text_pipeline = None
                logger.warning(
                    "Text toxicity classifier unavailable (%s); continuing with keyword rules only",
                    self._text_model_id,
                    exc_info=True,
                )

    @staticmethod
    def _normalize_for_blocklist(text: str) -> tuple[str, str, str, str, str, str]:
        cleaned = _canonicalize_vi_tones(re.sub(r"[\u200b-\u200d\ufeff]", "", text or ""))
        standard = re.sub(r"\s+", " ", cleaned).strip()
        collapsed = re.sub(r"(.)\1{2,}", r"\1", standard)
        punct_joined = _canonicalize_vi_tones(
            re.sub(
                r"(?<!\w)(\w(?:\s*[._*\-/]+\s*\w)+)(?!\w)",
                lambda match: re.sub(r"[\s._*\-/]+", "", match.group(1)),
                collapsed,
            )
        )
        space_joined = _canonicalize_vi_tones(
            re.sub(
                r"(?<!\w)(\w(?:\s+\w)+)(?!\w)",
                lambda match: re.sub(r"\s+", "", match.group(1)),
                punct_joined,
            )
        )
        return (
            standard,
            punct_joined,
            space_joined,
            _strip_vietnamese_accents(standard),
            _strip_vietnamese_accents(punct_joined),
            _strip_vietnamese_accents(space_joined),
        )

    def _moderate_text(self, text: str, *, strict_comment: bool = False) -> tuple[float, bool, list[str]]:
        flags: list[str] = []
        if not text or not text.strip():
            return 0.0, False, flags

        standard, punct_joined, space_joined, ascii_standard, ascii_punct, ascii_space = self._normalize_for_blocklist(text)
        matches: list[str] = []
        seen_matches: set[str] = set()
        severe = False

        for word, is_severe in self._blocklist.items():
            pattern = rf"(?<!\w){re.escape(word)}(?!\w)"
            haystacks = (standard, punct_joined) if len(word) <= 2 else (standard, punct_joined, space_joined)
            if any(re.search(pattern, candidate) for candidate in haystacks):
                if word not in seen_matches:
                    seen_matches.add(word)
                    matches.append(word)
                severe = severe or is_severe

        ascii_haystacks = (ascii_standard, ascii_punct, ascii_space)
        for word, is_severe in UNAMBIGUOUS_ASCII_BLOCKLIST.items():
            pattern = rf"(?<!\w){re.escape(word)}(?!\w)"
            if any(re.search(pattern, candidate) for candidate in ascii_haystacks):
                if word not in seen_matches:
                    seen_matches.add(word)
                    matches.append(word)
                severe = severe or is_severe

        toxic_score = 0.0
        if matches:
            if strict_comment:
                severe = True
                toxic_score = 0.95
                flags.append("Phát hiện ngôn từ xúc phạm hoặc nội dung bị cấm")
            else:
                toxic_score = 0.95 if severe else min(0.70, 0.45 + 0.1 * (len(matches) - 1))
                flags.append("Phát hiện từ khóa vi phạm quy định cộng đồng: " + ", ".join(matches[:5]))

        if self._text_pipeline is not None:
            prepared_text = text.strip()[:2000]
            if "phobert" in self._text_model_id.lower():
                try:
                    from underthesea import word_tokenize
                    prepared_text = word_tokenize(prepared_text.lower(), format="text")
                except Exception:
                    prepared_text = prepared_text.lower()
            predictions = self._text_pipeline(prepared_text, truncation=True, max_length=256, top_k=None)
            if isinstance(predictions, list) and predictions and isinstance(predictions[0], list):
                predictions = predictions[0]

            label_scores = {
                str(item.get("label", "")).strip().lower(): float(item.get("score", 0.0))
                for item in predictions
            }
            hate_labels = {"hate", "toxic", "abusive", "severe_toxic"}
            offensive_labels = {"offensive", "insult"}
            hate_score = sum(
                score for label, score in label_scores.items()
                if label in hate_labels and label in self._text_positive_labels
            )
            offensive_score = sum(
                score for label, score in label_scores.items()
                if label in offensive_labels and label in self._text_positive_labels
            )
            classified_risk = min(1.0, max(0.0, hate_score + offensive_score))

            if hate_score >= 0.65 or classified_risk >= 0.85 or (strict_comment and hate_score >= 0.50 and classified_risk >= 0.78):
                toxic_score = max(toxic_score, max(0.75, classified_risk))
                severe = True
                flags.append(f"AI phát hiện ngôn từ tiêu cực / xúc phạm ({classified_risk:.0%})")
            elif not strict_comment and classified_risk >= 0.50:
                toxic_score = max(toxic_score, min(0.70, classified_risk))
                flags.append(f"Bộ phân loại ngôn ngữ phát hiện nguy cơ độc hại ({classified_risk:.1%})")

        return toxic_score, severe, flags

    def moderate_comment_text(self, content: str) -> dict:
        toxic_score, severe, flags = self._moderate_text(content, strict_comment=True)
        decision = "rejected" if (severe or toxic_score > 0.70) else "active"
        return {
            "decision": decision,
            "toxicScore": round(toxic_score, 4),
            "flags": flags,
        }

    def moderate_post_content(self, caption: str, image_urls_or_base64: list[str]) -> dict:
        if self._image_pipeline is None:
            raise RuntimeError("Image moderation model is unavailable")
        max_nsfw = 0.0
        flags: list[str] = []
        for index, source in enumerate(image_urls_or_base64, start=1):
            image = self._read_image(source)
            try:
                result = self._image_pipeline(image)
                safety_result = (
                    self._safety_pipeline(image, candidate_labels=ALL_VISUAL_SAFETY_LABELS)
                    if self._safety_pipeline is not None
                    else None
                )
            finally:
                image.close()

            scores = {str(item.get("label", "")).strip().lower(): float(item.get("score", 0)) for item in result}
            score = max((value for label, value in scores.items() if "nsfw" in label or "unsafe" in label), default=0.0)
            max_nsfw = max(max_nsfw, min(1.0, max(0.0, score)))
            if score >= 0.25:
                flags.append(f"Ảnh #{index} có yếu tố nhạy cảm 18+ ({score:.1%})")

            if safety_result:
                label_scores = {str(item.get("label", "")).strip(): float(item.get("score", 0)) for item in safety_result}
                unsafe_scores = {
                    prompt: max(0.0, label_scores.get(prompt, 0.0))
                    for prompt in UNSAFE_VISUAL_LABELS
                }
                unsafe_visual_score = min(1.0, max(0.0, sum(unsafe_scores.values())))
                top_unsafe_label = max(UNSAFE_VISUAL_LABELS, key=lambda lbl: unsafe_scores.get(lbl, 0.0))
                top_unsafe_score = unsafe_scores.get(top_unsafe_label, 0.0)
                vi_reason = UNSAFE_VISUAL_LABELS[top_unsafe_label]
                if unsafe_visual_score >= 0.78 and top_unsafe_score >= 0.55:
                    max_nsfw = max(max_nsfw, unsafe_visual_score)
                    flags.append(f"Ảnh #{index} chứa nội dung {vi_reason} ({unsafe_visual_score:.1%})")
                elif unsafe_visual_score >= 0.50 and top_unsafe_score >= 0.35:
                    max_nsfw = max(max_nsfw, min(0.74, unsafe_visual_score))
                    flags.append(f"Ảnh #{index} có dấu hiệu nội dung {vi_reason} ({unsafe_visual_score:.1%})")

        toxic_score, severe, text_flags = self._moderate_text(caption, strict_comment=False)
        flags.extend(text_flags)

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
