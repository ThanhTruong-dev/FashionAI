"""
Feature engineering pipeline for FashionAI AI 3.5 Recommendation Scorer.
Extracts structured garment attributes, text n-grams, and body-shape interaction features.
Completely independent of FashionNet embeddings and product_ids, enabling scoring of any
e-commerce catalog (including Shopee products).
"""
import re
import unicodedata
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import OneHotEncoder

SHAPES = ["apple", "pear", "hourglass", "rectangle", "inverted_triangle"]

SILHOUETTE_KEYWORDS = {
    "v_neck": ["v-neck", "v neck", "wrapover", "wrap front", "wrap dress", "deep v", "v shape", "co chu v"],
    "boat_neck": ["boat neck", "boat-neck", "off-the-shoulder", "off the shoulder", "bardot", "co thuyen"],
    "turtleneck": ["turtle", "turtleneck", "high collar", "stand-up collar", "polo neck", "co lo"],
    "square_neck": ["square neck", "square neckline", "co vuong"],
    "round_neck": ["round neck", "crew neck", "co tron"],
    "puff_sleeves": ["puff sleeve", "puff-sleeve", "balloon sleeve", "gathered sleeve", "puffed", "tay bong"],
    "sleeveless": ["sleeveless", "vest top", "strappy", "strap", "sat nach"],
    "long_sleeves": ["long sleeve", "long-sleeve", "tay dai"],
    "dropped_shoulders": ["dropped shoulder", "low dropped", "vai tre"],
    "wrap": ["wrapover", "wrap dress", "wrap front", "wrap blouse", "vat cheo", "wrap"],
    "belted": ["tie belt", "fabric belt", "waist belt", "drawstring waist", "belt", "that dai", "that lung"],
    "fitted_waist": ["fitted waist", "waist seam", "elasticated waist", "cinched", "paperbag", "chiet eo"],
    "peplum": ["peplum", "xoe hong"],
    "a_line": ["a-line", "flared", "gently flared", "softly draping", "chu a", "dang xoe"],
    "pleated": ["pleat", "pleated", "pleats", "xep ly"],
    "pencil": ["pencil", "bodycon", "close-fitting", "om sat", "but chi"],
    "fitted": ["fitted", "slim fit", "om"],
    "wide_leg": ["wide", "wide-leg", "wide leg", "flared legs", "palazzo", "ong rong"],
    "straight_leg": ["straight", "straight-cut", "straight legs", "straight leg", "ong suong"],
    "skinny": ["skinny", "slim-fit", "narrow", "bo sat"],
    "high_waist": ["high waist", "high-waist", "high-waisted", "hw", "cap cao"],
    "cropped": ["cropped", "short length", "ankle-length", "lung", "ngang eo"],
    "oversized": ["oversized", "oversize", "loose", "wide-cut", "relaxed", "boxy", "thung thinh"],
    "tunic_kaftan": ["kaftan", "tunic"],
    "frills_ruffles": ["frill", "ruffle", "flounce", "frilled", "beo nhun"],
    "double_breasted": ["double-breasted", "2 hang cuc"]
}


def clean_text(s: str) -> str:
    if not s or not isinstance(s, str):
        return ""
    norm = unicodedata.normalize("NFKC", str(s)).casefold()
    return re.sub(r"[^\w\s-]", " ", norm)


class FashionFeaturePipeline:
    def __init__(self, tfidf_max_features: int = 60):
        self.tfidf_max_features = tfidf_max_features
        self.tfidf = TfidfVectorizer(
            max_features=tfidf_max_features,
            ngram_range=(1, 2),
            stop_words="english"
        )
        self.shape_encoder = OneHotEncoder(categories=[SHAPES], handle_unknown="ignore", sparse_output=False)
        self.ptype_encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
        self.feature_names = []
        self.is_fitted = False

    def extract_silhouette_vector(self, text: str) -> np.ndarray:
        c_text = clean_text(text)
        vec = np.zeros(len(SILHOUETTE_KEYWORDS), dtype=np.float32)
        for idx, (feat_name, keywords) in enumerate(SILHOUETTE_KEYWORDS.items()):
            if any(k in c_text for k in keywords):
                vec[idx] = 1.0
        return vec

    def fit(self, records: list[dict]):
        df = pd.DataFrame(records)

        # 1. Fit shape encoder
        shapes = df[["body_shape"]].fillna("unknown")
        self.shape_encoder.fit(shapes)

        # 2. Fit product_type encoder
        ptypes = df[["product_type"]].fillna("other")
        self.ptype_encoder.fit(ptypes)

        # 3. Fit TF-IDF on detail descriptions
        descs = df["detail_desc"].fillna("").astype(str)
        self.tfidf.fit(descs)

        self.is_fitted = True
        self._build_feature_names()
        return self

    def _build_feature_names(self):
        names = []
        # Shapes
        for cat in self.shape_encoder.categories_[0]:
            names.append(f"shape_{cat}")
        # Product types
        for cat in self.ptype_encoder.categories_[0]:
            names.append(f"ptype_{cat}")
        # Silhouette features
        sil_names = list(SILHOUETTE_KEYWORDS.keys())
        for sn in sil_names:
            names.append(f"sil_{sn}")
        # Interactions: shape * silhouette
        for sh in SHAPES:
            for sn in sil_names:
                names.append(f"inter_{sh}_x_{sn}")
        # TF-IDF
        for tn in self.tfidf.get_feature_names_out():
            names.append(f"tfidf_{tn}")
        self.feature_names = names

    def transform(self, records: list[dict]) -> np.ndarray:
        if not self.is_fitted:
            raise RuntimeError("Pipeline must be fitted before calling transform!")

        df = pd.DataFrame(records)
        n_samples = len(df)

        # 1. Shapes
        shapes = df[["body_shape"]].fillna("unknown")
        shape_feats = self.shape_encoder.transform(shapes)

        # 2. Product types
        ptypes = df[["product_type"]].fillna("other")
        ptype_feats = self.ptype_encoder.transform(ptypes)

        # 3. Silhouette features
        sil_feats = np.zeros((n_samples, len(SILHOUETTE_KEYWORDS)), dtype=np.float32)
        for i, row in df.iterrows():
            comb_text = f"{row.get('product_name', '')} {row.get('product_type', '')} {row.get('detail_desc', '')}"
            sil_feats[i] = self.extract_silhouette_vector(comb_text)

        # 4. Cross interactions: shape_one_hot x silhouette_feats
        inter_feats = []
        for sh_idx, sh in enumerate(SHAPES):
            sh_col = shape_feats[:, sh_idx : sh_idx + 1]  # (n_samples, 1)
            inter_sh = sh_col * sil_feats  # (n_samples, n_sil_feats)
            inter_feats.append(inter_sh)
        inter_feats = np.hstack(inter_feats)

        # 5. TF-IDF
        descs = df["detail_desc"].fillna("").astype(str)
        tfidf_feats = self.tfidf.transform(descs).toarray().astype(np.float32)

        X = np.hstack([shape_feats, ptype_feats, sil_feats, inter_feats, tfidf_feats])
        return X

    def fit_transform(self, records: list[dict]) -> np.ndarray:
        return self.fit(records).transform(records)

