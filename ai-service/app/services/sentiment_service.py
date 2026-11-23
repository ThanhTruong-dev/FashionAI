"""Local PhoBERT sentiment inference for product feedback."""
from __future__ import annotations

import logging
from pathlib import Path
from threading import Lock
from typing import Any

logger = logging.getLogger(__name__)


class FashionSentimentService:
    def __init__(self) -> None:
        self.model = None
        self.tokenizer = None
        self._lock = Lock()
        self._available = False

    def load(self) -> None:
        """Load local weights once; keep the API alive if weights are unavailable."""
        with self._lock:
            if self.model is not None or self._available:
                return
            model_path = Path(__file__).resolve().parents[2] / "models" / "fashion_sentiment_phobert"
            if not (model_path / "config.json").is_file():
                logger.warning("PhoBERT sentiment weights not found at %s", model_path)
                return
            try:
                import torch
                from transformers import AutoModelForSequenceClassification, AutoTokenizer

                self.tokenizer = AutoTokenizer.from_pretrained(str(model_path), local_files_only=True)
                self.model = AutoModelForSequenceClassification.from_pretrained(str(model_path), local_files_only=True)
                self.model.eval()
                self._torch = torch
                self._available = True
                logger.info("PhoBERT sentiment model loaded from %s", model_path)
            except Exception:
                logger.exception("Unable to load local PhoBERT sentiment model")

    def _predict(self, texts: list[str]) -> list[int]:
        if not texts or not self._available:
            return []
        try:
            from underthesea import word_tokenize
            cleaned = [word_tokenize(text.lower(), format="text") for text in texts]
        except Exception as exc:
            logger.warning("underthesea word_tokenize unavailable (%s); falling back to raw text.", exc)
            cleaned = [text.lower().strip() for text in texts]
        predictions: list[int] = []
        with self._torch.inference_mode():
            for start in range(0, len(cleaned), 64):
                inputs = self.tokenizer(cleaned[start:start + 64], padding=True, truncation=True, max_length=256, return_tensors="pt")
                logits = self.model(**inputs).logits
                predictions.extend(int(value) for value in logits.argmax(dim=-1).tolist())
        return predictions

    def analyze_product_trends(
        self,
        product_id: int,
        product_name: str,
        comments: list[str],
        ai_feedbacks: list[dict[str, Any]],
        metrics: dict[str, Any],
    ) -> dict[str, Any]:
        feedback_texts = [str(item.get("comment", "")).strip() for item in ai_feedbacks]
        feedback_texts = [text for text in feedback_texts if text]
        all_texts = [str(text).strip() for text in comments if str(text).strip()] + feedback_texts
        predictions = self._predict(all_texts)
        sentiments = list(predictions)
        # Feedback rating/like is an explicit label and takes precedence over its text.
        offset = max(0, len(sentiments) - len(feedback_texts))
        feedback_index = 0
        for feedback in ai_feedbacks:
            text = str(feedback.get("comment", "")).strip()
            label = None
            if feedback.get("isLiked") is True or (feedback.get("rating") is not None and int(feedback["rating"]) >= 4):
                label = 2
            elif feedback.get("isLiked") is False or (feedback.get("rating") is not None and int(feedback["rating"]) <= 2):
                label = 0
            elif feedback.get("rating") == 3:
                label = 1
            if text:
                if label is not None and offset + feedback_index < len(sentiments):
                    sentiments[offset + feedback_index] = label
                feedback_index += 1
            elif label is not None:
                sentiments.append(label)

        count = len(sentiments)
        positive = sum(label == 2 for label in sentiments)
        negative = sum(label == 0 for label in sentiments)
        positive_percentage = round(positive * 100 / count, 1) if count else 0.0
        negative_percentage = round(negative * 100 / count, 1) if count else 0.0
        impressions = max(0, int(metrics.get("impressions", 0) or 0))
        clicks = max(0, int(metrics.get("clicks", 0) or 0))
        saves = max(0, int(metrics.get("saves", 0) or 0))
        ctr = clicks / max(impressions, 1) * 100
        ctr_score = min((ctr / 5.0) * 100, 100)
        save_score = min((saves / 100.0) * 100, 100)
        hotness = round((0.4 * ctr_score) + (0.3 * save_score) + (0.3 * positive_percentage), 1)

        if count and negative_percentage >= 30.0:
            status, is_hot, modifier, recommendation = "Negative", False, -30.0, "⚠️ Phản hồi tiêu cực - Cần xem xét"
        elif count and positive_percentage >= 80.0 and hotness >= 75.0:
            status, is_hot, modifier, recommendation = "Positive", True, 30.0, "🔥 Đang Hot - Nên đẩy mạnh Ads"
        elif count and positive_percentage >= 65.0:
            is_hot = hotness >= 70.0
            status, modifier = "Positive", 15.0
            recommendation = "🔥 Đang Hot - Nên đẩy mạnh Ads" if is_hot else "👍 Tích cực ổn định - Duy trì hiển thị"
        else:
            status, is_hot, modifier, recommendation = "Neutral", False, 0.0, "Đang theo dõi thêm phản hồi"

        return {
            "productId": product_id,
            "productName": product_name,
            "sentimentStatus": status,
            "positivePercentage": positive_percentage,
            "negativePercentage": negative_percentage,
            "hotnessScore": hotness,
            "isHotProduct": is_hot,
            "sentimentModifier": modifier,
            "actionRecommendation": recommendation,
            "analyzedCommentCount": count,
        }
