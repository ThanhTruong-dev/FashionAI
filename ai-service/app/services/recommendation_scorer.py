"""
FashionAI AI 3.5 — Personalized Garment Recommendation Scorer
Loads the trained Machine Learning model from ai-service/models/recommendation_scorer_v1/.
Scores and ranks products for 5 body shapes based purely on extracted garment attributes
and textual descriptions. Independent of product_ids and FashionNet embeddings, ready to
ingest candidate products from Shopee or SQL Server via Backend C#.
"""
import os
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional
import numpy as np
import joblib

# Ensure training folder is in path for unpickling custom pipeline
TRAINING_DIR = Path(__file__).resolve().parents[2] / "training" / "recommendation_scorer_v1"
if str(TRAINING_DIR) not in sys.path:
    sys.path.insert(0, str(TRAINING_DIR))

DEFAULT_MODEL_DIR = Path(__file__).resolve().parents[2] / "models" / "recommendation_scorer_v1"
SHAPES = ["apple", "pear", "hourglass", "rectangle", "inverted_triangle"]

LABEL_NAMES = {
    0: "Ít phù hợp (Unflattering)",
    1: "Trung bình (Neutral)",
    2: "Phù hợp / Tôn dáng (Flattering)"
}


class RecommendationScorer:
    def __init__(self, model_dir: Optional[Path] = None):
        self.model_dir = Path(model_dir) if model_dir else DEFAULT_MODEL_DIR
        self.model = None
        self.pipeline = None
        self.metadata = {}
        self.load()

    def load(self):
        model_path = self.model_dir / "model.joblib"
        pipeline_path = self.model_dir / "preprocessor.joblib"
        meta_path = self.model_dir / "metadata.json"

        if not model_path.is_file() or not pipeline_path.is_file():
            raise FileNotFoundError(
                f"Trained model artifacts not found in {self.model_dir}. "
                f"Please run train_and_evaluate.py first."
            )

        self.model = joblib.load(model_path)
        self.pipeline = joblib.load(pipeline_path)

        if meta_path.is_file():
            import json
            with open(meta_path, "r", encoding="utf-8") as f:
                self.metadata = json.load(f)

    def _normalize_product_dict(self, raw_prod: Dict[str, Any], body_shape: str) -> Dict[str, Any]:
        """Maps arbitrary product fields (e.g. from Shopee, SQL Server, or UnifiedProduct) to standard schema."""
        attrs = raw_prod.get("attributes") or {}
        if not isinstance(attrs, dict) and hasattr(attrs, "model_dump"):
            attrs = attrs.model_dump()
        elif not isinstance(attrs, dict) and hasattr(attrs, "__dict__"):
            attrs = attrs.__dict__
        elif not isinstance(attrs, dict):
            attrs = {}

        pid = str(raw_prod.get("product_id") or raw_prod.get("id") or raw_prod.get("article_id") or "")
        name = str(raw_prod.get("product_name") or raw_prod.get("name") or raw_prod.get("title") or "")
        ptype = str(
            raw_prod.get("product_type")
            or attrs.get("product_type_name")
            or raw_prod.get("category_name")
            or raw_prod.get("category")
            or raw_prod.get("type")
            or "other"
        )
        desc = str(
            attrs.get("detail_desc")
            or raw_prod.get("detail_desc")
            or raw_prod.get("description")
            or raw_prod.get("desc")
            or name
        )
        colour = str(
            attrs.get("colour_group_name")
            or raw_prod.get("colour")
            or raw_prod.get("color")
            or ""
        )
        pattern = str(
            attrs.get("graphical_appearance_name")
            or raw_prod.get("pattern")
            or ""
        )

        return {
            "product_id": pid,
            "product_name": name,
            "product_type": ptype,
            "detail_desc": desc,
            "colour": colour,
            "pattern": pattern,
            "body_shape": body_shape.lower().strip()
        }

    def score_single_product(self, raw_prod: Dict[str, Any], body_shape: str) -> Dict[str, Any]:
        """
        Calculates suitability score for a single product with respect to a body shape.
        Returns:
            - suitability_score: float in [0.0, 1.0]
            - predicted_label: 0, 1, or 2
            - label_name: descriptive string
            - probabilities: dict of class probabilities
            - active_silhouette_cues: list of active silhouette features
            - is_unknown_shape: bool
            - is_metadata_limited: bool
        """
        shape_clean = body_shape.lower().strip() if body_shape else "unknown"

        # Safe handling for unknown body shape: do not fabricate predictions
        if shape_clean not in SHAPES:
            std_record = self._normalize_product_dict(raw_prod, "unknown")
            return {
                "product_id": std_record["product_id"],
                "product_name": std_record["product_name"],
                "product_type": std_record["product_type"],
                "body_shape": "unknown",
                "suitability_score": 0.5,
                "predicted_label": 1,
                "label_name": "Chưa có dáng người (Neutral)",
                "probabilities": {
                    "p_unflattering_0": 0.0,
                    "p_neutral_1": 1.0,
                    "p_flattering_2": 0.0
                },
                "active_silhouette_cues": [],
                "scorer_model": self.metadata.get("model_name", "RandomForest"),
                "is_unknown_shape": True,
                "is_metadata_limited": False
            }

        std_record = self._normalize_product_dict(raw_prod, shape_clean)
        X = self.pipeline.transform([std_record])

        # Model inference
        pred_label = int(self.model.predict(X)[0])
        classes = list(self.model.classes_)
        proba_raw = self.model.predict_proba(X)[0]

        p0 = float(proba_raw[classes.index(0)]) if 0 in classes else 0.0
        p1 = float(proba_raw[classes.index(1)]) if 1 in classes else 0.0
        p2 = float(proba_raw[classes.index(2)]) if 2 in classes else 0.0

        # Continuous suitability score from 0.0 to 1.0
        continuous_score = float(0.0 * p0 + 0.5 * p1 + 1.0 * p2)

        # Detect active silhouette cues
        comb_text = f"{std_record['product_name']} {std_record['product_type']} {std_record['detail_desc']}"
        sil_vec = self.pipeline.extract_silhouette_vector(comb_text)
        from feature_pipeline import SILHOUETTE_KEYWORDS
        active_features = [k for idx, k in enumerate(SILHOUETTE_KEYWORDS.keys()) if sil_vec[idx] > 0]

        is_metadata_limited = bool(
            not std_record["detail_desc"]
            or std_record["detail_desc"].strip() == std_record["product_name"].strip()
            or len(comb_text.split()) < 3
        )

        return {
            "product_id": std_record["product_id"],
            "product_name": std_record["product_name"],
            "product_type": std_record["product_type"],
            "body_shape": shape_clean,
            "suitability_score": round(continuous_score, 4),
            "predicted_label": pred_label,
            "label_name": LABEL_NAMES.get(pred_label, "Không xác định"),
            "probabilities": {
                "p_unflattering_0": round(p0, 4),
                "p_neutral_1": round(p1, 4),
                "p_flattering_2": round(p2, 4)
            },
            "active_silhouette_cues": active_features,
            "scorer_model": self.metadata.get("model_name", "RandomForest"),
            "is_unknown_shape": False,
            "is_metadata_limited": is_metadata_limited
        }

    def rank_products(
        self,
        products: List[Dict[str, Any]],
        body_shape: str,
        top_n: int = 10,
        min_suitability_score: float = 0.0
    ) -> List[Dict[str, Any]]:
        """
        Ranks candidate products for a given body shape.
        Returns Top-N products sorted by suitability_score descending.
        """
        if not products:
            return []

        shape_clean = body_shape.lower().strip() if body_shape else "unknown"
        scored_items = []

        for p in products:
            scored = self.score_single_product(p, shape_clean)
            # Retain original extra product properties
            for k, v in p.items():
                if k not in scored:
                    scored[k] = v
            if scored["suitability_score"] >= min_suitability_score:
                scored_items.append(scored)

        # Sort descending by suitability_score, tie-break by p_flattering_2
        scored_items.sort(
            key=lambda x: (x["suitability_score"], x["probabilities"]["p_flattering_2"]),
            reverse=True
        )

        for rank, item in enumerate(scored_items, 1):
            item["rank"] = rank

        return scored_items[:top_n]


_GLOBAL_SCORER: Optional[RecommendationScorer] = None

def get_recommendation_scorer() -> RecommendationScorer:
    global _GLOBAL_SCORER
    if _GLOBAL_SCORER is None:
        _GLOBAL_SCORER = RecommendationScorer()
    return _GLOBAL_SCORER

def reset_recommendation_scorer():
    global _GLOBAL_SCORER
    _GLOBAL_SCORER = None
