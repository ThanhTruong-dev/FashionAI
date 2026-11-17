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

# Ensure both ai-service root and training folder are in path for unpickling custom pipeline
AI_SERVICE_ROOT = Path(__file__).resolve().parents[2]
TRAINING_DIR = AI_SERVICE_ROOT / "training" / "recommendation_scorer_v1"
for _p in (str(AI_SERVICE_ROOT), str(TRAINING_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

DEFAULT_MODEL_DIR = AI_SERVICE_ROOT / "models" / "recommendation_scorer_v1"
V2_MODEL_DIR = AI_SERVICE_ROOT / "models" / "recommendation_scorer_runs" / "run_v2_clean_20261110"
V3_MODEL_DIR = AI_SERVICE_ROOT / "models" / "recommendation_scorer_v3"
SHAPES = ["apple", "pear", "hourglass", "rectangle", "inverted_triangle"]


def resolve_default_model_dir() -> Path:
    """Resolve active default scorer directory via RECOMMENDATION_SCORER_VERSION env var (defaults to V3 if available)."""
    ver = os.getenv("RECOMMENDATION_SCORER_VERSION", "").strip().lower()
    if ver in ("v1", "1", "1.0", "1.0.0"):
        return DEFAULT_MODEL_DIR
    if ver in ("v2", "2", "2.0", "2.0.0"):
        if (V2_MODEL_DIR / "model.joblib").is_file():
            return V2_MODEL_DIR
        return DEFAULT_MODEL_DIR
    if (V3_MODEL_DIR / "model.joblib").is_file():
        return V3_MODEL_DIR
    return DEFAULT_MODEL_DIR


LABEL_NAMES = {
    0: "Ít phù hợp (Unflattering)",
    1: "Trung bình (Neutral)",
    2: "Phù hợp / Tôn dáng (Flattering)"
}


class RecommendationScorer:
    def __init__(self, model_dir: Optional[Path] = None):
        self._explicit_model_dir = model_dir is not None
        self.model_dir = Path(model_dir) if model_dir else resolve_default_model_dir()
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

    def _normalize_product_dict(
        self,
        raw_prod: Dict[str, Any],
        body_shape: str,
        preferences: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Maps arbitrary product fields (e.g. from Shopee, SQL Server, or UnifiedProduct) to standard schema."""
        attrs = raw_prod.get("attributes") or {}
        if not isinstance(attrs, dict) and hasattr(attrs, "model_dump"):
            attrs = attrs.model_dump()
        elif not isinstance(attrs, dict) and hasattr(attrs, "__dict__"):
            attrs = attrs.__dict__
        elif not isinstance(attrs, dict):
            attrs = {}

        prefs_raw = (
            preferences
            if preferences is not None
            else (raw_prod.get("preferences") or raw_prod.get("user_preferences") or {})
        )
        if not isinstance(prefs_raw, dict) and hasattr(prefs_raw, "model_dump"):
            prefs_raw = prefs_raw.model_dump()
        elif not isinstance(prefs_raw, dict) and hasattr(prefs_raw, "__dict__"):
            prefs_raw = dict(prefs_raw.__dict__)
        elif not isinstance(prefs_raw, dict):
            prefs_raw = {}
        else:
            prefs_raw = dict(prefs_raw)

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
        styles = list(raw_prod.get("styles") or attrs.get("styles") or [])
        occasions = list(raw_prod.get("occasions") or attrs.get("occasions") or [])

        try:
            from feature_pipeline import (
                normalize_product_type,
                normalize_colour_group,
                normalize_pattern_group,
                bridge_vietnamese_to_english_desc,
            )
            norm_ptype = normalize_product_type(ptype, name, desc)
            norm_colour = normalize_colour_group(colour, name, desc)
            norm_pattern = normalize_pattern_group(pattern, name, desc)
            bridged_desc = bridge_vietnamese_to_english_desc(desc, name) if desc else ""
        except Exception:
            norm_ptype = ptype
            norm_colour = colour
            norm_pattern = pattern
            bridged_desc = desc

        return {
            "product_id": pid,
            "article_id": pid,
            "product_name": name,
            "product_type": norm_ptype or ptype,
            "detail_desc": bridged_desc if desc else "",
            "raw_detail_desc": desc,
            "colour": norm_colour or colour,
            "pattern": norm_pattern or pattern,
            "styles": styles,
            "occasions": occasions,
            "attributes": attrs,
            "preferences": prefs_raw,
            "body_shape": body_shape.lower().strip()
        }

    def score_single_product(
        self,
        raw_prod: Dict[str, Any],
        body_shape: str,
        preferences: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Calculates suitability score for a single product with respect to a body shape
        and optional user preferences.
        Returns:
            - suitability_score: float in [0.0, 1.0]
            - predicted_label: 0, 1, or 2
            - label_name: descriptive string
            - probabilities: dict of class probabilities
            - active_silhouette_cues: list of active silhouette features
            - preference_features: dict of 6 binary preference alignment signals
            - preference_match_count: int in [0, 6]
            - feature_count: int (230 for V1, 236 for V2)
            - is_unknown_shape: bool
            - is_metadata_limited: bool
        """
        from feature_pipeline import (
            PREFERENCE_FEATURE_NAMES,
            SILHOUETTE_KEYWORDS,
            compute_preference_feature_vector,
        )

        shape_clean = body_shape.lower().strip() if body_shape else "unknown"

        # Safe handling for unknown body shape: do not fabricate predictions
        if shape_clean not in SHAPES:
            std_record = self._normalize_product_dict(raw_prod, "unknown", preferences=preferences)
            pref_vec = compute_preference_feature_vector(std_record, std_record.get("preferences"))
            expected_feat_cnt = len(getattr(self.pipeline, "feature_names", [])) or (
                236 if getattr(self.pipeline, "include_preference_features", False) else 230
            )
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
                "preference_features": {
                    k: float(pref_vec[i]) for i, k in enumerate(PREFERENCE_FEATURE_NAMES)
                },
                "preference_match_count": int(np.sum(pref_vec)),
                "feature_count": int(expected_feat_cnt),
                "scorer_model": self.metadata.get("model_name", type(self.model).__name__),
                "is_unknown_shape": True,
                "is_metadata_limited": False
            }

        std_record = self._normalize_product_dict(raw_prod, shape_clean, preferences=preferences)
        X = self.pipeline.transform([std_record])
        pref_vec = compute_preference_feature_vector(std_record, std_record.get("preferences"))

        # Model inference
        pred_label = int(self.model.predict(X)[0])
        classes = list(self.model.classes_)
        proba_raw = self.model.predict_proba(X)[0]

        p0 = float(proba_raw[classes.index(0)]) if 0 in classes else 0.0
        p1 = float(proba_raw[classes.index(1)]) if 1 in classes else 0.0
        p2 = float(proba_raw[classes.index(2)]) if 2 in classes else 0.0

        # Continuous suitability score from 0.0 to 1.0
        continuous_score = float(0.0 * p0 + 0.5 * p1 + 1.0 * p2)

        # Detect active silhouette cues & apply V3 domain anti-clash guardrails
        comb_text = f"{std_record['product_name']} {std_record['product_type']} {std_record['detail_desc']}"
        if getattr(self.pipeline, "_is_v3", False) and hasattr(self.pipeline, "extract_active_cues"):
            active_features = self.pipeline.extract_active_cues(std_record)
            try:
                from feature_pipeline import compute_domain_styling_priors, normalize_unified_product_record
                priors = compute_domain_styling_priors(normalize_unified_product_record(std_record))
                if priors.get("severe_clash_flag", 0.0) > 0.5:
                    continuous_score = float(np.clip(continuous_score * 0.82, 0.0, 0.38))
                    if pred_label == 2:
                        pred_label = 0 if p0 >= p1 else 1
            except Exception:
                pass
        else:
            sil_vec = self.pipeline.extract_silhouette_vector(comb_text)
            active_features = [k for idx, k in enumerate(SILHOUETTE_KEYWORDS.keys()) if sil_vec[idx] > 0]

        # Check provenance before the Vietnamese/English description bridge. A
        # title used as fallback remains sparse metadata even if translation adds
        # words. This flag only annotates the explanation, never model inputs.
        raw_attrs = raw_prod.get("attributes") or {}
        if not isinstance(raw_attrs, dict):
            raw_attrs = raw_attrs.model_dump() if hasattr(raw_attrs, "model_dump") else vars(raw_attrs)
        source_description = str(
            raw_attrs.get("detail_desc") or raw_prod.get("detail_desc")
            or raw_prod.get("description") or raw_prod.get("desc") or ""
        ).strip()
        source_name = str(raw_prod.get("product_name") or raw_prod.get("name") or raw_prod.get("title") or "").strip()
        is_metadata_limited = bool(
            not source_description
            or source_description == source_name
            or not std_record["detail_desc"]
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
            "preference_features": {
                k: float(pref_vec[i]) for i, k in enumerate(PREFERENCE_FEATURE_NAMES)
            },
            "preference_match_count": int(np.sum(pref_vec)),
            "feature_count": int(X.shape[1]),
            "scorer_model": self.metadata.get("model_name", type(self.model).__name__),
            "is_unknown_shape": False,
            "is_metadata_limited": is_metadata_limited
        }

    def rank_products(
        self,
        products: List[Dict[str, Any]],
        body_shape: str,
        top_n: int = 10,
        min_suitability_score: float = 0.0,
        preferences: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Ranks candidate products for a given body shape (and optional preferences).
        Returns Top-N products sorted by suitability_score (and preference alignment) descending.
        """
        if not products:
            return []

        shape_clean = body_shape.lower().strip() if body_shape else "unknown"
        scored_items = []

        for p in products:
            scored = self.score_single_product(p, shape_clean, preferences=preferences)
            # Retain original extra product properties
            for k, v in p.items():
                if k not in scored:
                    scored[k] = v
            if scored["suitability_score"] >= min_suitability_score:
                scored_items.append(scored)

        # Sort descending by suitability_score + bounded preference alignment tie-break, then p_flattering_2
        has_prefs = bool(preferences)
        scored_items.sort(
            key=lambda x: (
                round(x["suitability_score"] + (0.02 * x.get("preference_match_count", 0) if has_prefs else 0.0), 4),
                x["suitability_score"],
                x.get("preference_match_count", 0),
                x["probabilities"]["p_flattering_2"],
            ),
            reverse=True
        )

        for rank, item in enumerate(scored_items, 1):
            item["rank"] = rank

        return scored_items[:top_n]


_GLOBAL_SCORER: Optional[RecommendationScorer] = None

def get_recommendation_scorer() -> RecommendationScorer:
    global _GLOBAL_SCORER
    desired_dir = resolve_default_model_dir()
    if _GLOBAL_SCORER is None or (
        getattr(_GLOBAL_SCORER, "_is_default_instance", False)
        and _GLOBAL_SCORER.model_dir != desired_dir
    ):
        scorer = RecommendationScorer()
        scorer._is_default_instance = True
        _GLOBAL_SCORER = scorer
    return _GLOBAL_SCORER

def reset_recommendation_scorer():
    global _GLOBAL_SCORER
    _GLOBAL_SCORER = None
