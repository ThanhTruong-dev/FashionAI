"""
Feature engineering pipeline for FashionAI AI 3.5 Recommendation Scorer.
Extracts structured garment attributes, text n-grams, body-shape interaction features,
and optional user-preference alignment signals.
Normalizes H&M (English) and SQL Server / Shopee / Lazada (Vietnamese) schemas into
one unified feature space.
"""
import re
import unicodedata
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import OneHotEncoder

SHAPES = ["apple", "pear", "hourglass", "rectangle", "inverted_triangle"]
CANONICAL_PTYPES = [
    "Blouse",
    "Coat",
    "Dress",
    "Jacket",
    "Shirt",
    "Shorts",
    "Skirt",
    "Top",
    "Trousers",
]

PRODUCT_TYPE_ALIASES = {
    "Dress": [
        "dress", "one-piece", "jumpsuit", "playsuit", "romper", "kaftan", "sundress",
        "váy liền", "đầm", "váy / đầm", "váy đầm", "đồ bay",
    ],
    "Blouse": [
        "blouse", "tunic", "peplum top", "áo kiểu", "áo bánh bèo", "áo blouse", "áo peplum",
    ],
    "Shirt": [
        "shirt", "button-down", "polo shirt", "áo sơ mi", "sơ mi", "áo polo",
    ],
    "Top": [
        "top", "t-shirt", "tee", "vest top", "tank top", "camisole", "sweater",
        "cardigan", "knitwear", "hoodie", "sweatshirt", "crop top", "croptop",
        "áo thun", "áo phông", "áo hai dây", "áo sát nách", "áo len", "áo dệt kim", "áo croptop",
    ],
    "Trousers": [
        "trousers", "pants", "jeans", "leggings", "chinos", "culottes", "palazzo",
        "quần dài", "quần tây", "quần âu", "quần bò", "quần jean", "quần jeans",
        "quần ống rộng", "quần ống suông", "quần culottes", "quần legging",
    ],
    "Shorts": [
        "shorts", "bermuda", "cycling shorts", "quần short", "quần đùi", "quần ngố", "quần soóc",
    ],
    "Skirt": [
        "skirt", "mini skirt", "midi skirt", "maxi skirt", "chân váy", "váy chữ a", "váy bút chì", "váy xếp ly",
    ],
    "Jacket": [
        "jacket", "blazer", "denim jacket", "biker jacket", "bomber", "windbreaker", "vest",
        "áo khoác", "áo blazer", "áo vest", "khoác nhẹ", "khoác bò", "khoác jean",
    ],
    "Coat": [
        "coat", "trench coat", "overcoat", "parka", "puffer", "áo măng tô", "măng tô", "áo dạ", "áo phao",
    ],
}

COLOUR_GROUP_ALIASES = {
    "Black": ["black", "đen", "đen tuyền"],
    "White": ["white", "off-white", "ivory", "trắng", "trắng tinh", "trắng kem", "trắng ngà"],
    "Beige": ["beige", "light beige", "dark beige", "cream", "nude", "sand", "khaki", "be", "kem", "vàng kem", "nâu be"],
    "Blue": ["blue", "dark blue", "light blue", "navy", "denim blue", "xanh dương", "xanh navy", "xanh than", "xanh bò", "xanh nhạt", "xanh đậm"],
    "Red": ["red", "dark red", "burgundy", "maroon", "wine", "đỏ", "đỏ đô", "đỏ rượu"],
    "Pink": ["pink", "light pink", "dusty pink", "rose", "hồng", "hồng phấn", "hồng pastel"],
    "Green": ["green", "dark green", "olive", "mint", "sage", "xanh lá", "xanh rêu", "xanh mint", "xanh bơ"],
    "Yellow": ["yellow", "mustard", "gold", "vàng", "vàng nghệ", "vàng nhạt"],
    "Brown": ["brown", "camel", "chocolate", "coffee", "tan", "nâu", "nâu đất", "nâu tây", "nâu cà phê"],
    "Grey": ["grey", "gray", "light grey", "dark grey", "silver", "charcoal", "xám", "ghi", "ghi xám", "bạc"],
}

PATTERN_ALIASES = {
    "Solid": ["solid", "plain", "unicolour", "trơn", "màu trơn", "đơn sắc"],
    "Stripe": ["stripe", "striped", "pinstripe", "kẻ sọc", "sọc", "sọc ngang", "sọc dọc"],
    "Floral": ["floral", "flower", "all over pattern", "botanical", "hoa", "hoa nhí", "họa tiết hoa"],
    "Check": ["check", "checked", "plaid", "gingham", "houndstooth", "caro", "kẻ caro", "kẻ ô"],
    "Dot": ["dot", "polka dot", "spotted", "chấm bi"],
    "Denim": ["denim", "washed", "mài nhẹ", "jean", "bò"],
    "Melange": ["melange", "marl", "heather", "muối tiêu", "xước"],
}

VI_TO_EN_TFIDF_BRIDGE = (
    ("cổ chữ v", "v-neck v neck"),
    ("cổ v", "v-neck v neck"),
    ("vạt chéo", "wrapover wrap"),
    ("xòe chữ a", "a-line gently flared skirt"),
    ("chữ a", "a-line gently flared"),
    ("dáng xòe", "a-line gently flared"),
    ("thắt đai", "detachable tie belt waist"),
    ("thắt lưng", "tie belt waist"),
    ("đai eo", "tie belt seam waist"),
    ("chiết eo", "seam waist gently flared"),
    ("peplum", "flared peplum seam waist"),
    ("tay bồng", "puff sleeves"),
    ("tay phồng", "puff sleeves"),
    ("tay dài", "long sleeves buttoned cuffs"),
    ("tay ngắn", "short sleeves"),
    ("vai trễ", "dropped shoulders"),
    ("xếp ly", "pleat pleats"),
    ("ống rộng", "long wide legs high waist"),
    ("ống suông", "straight legs high waist"),
    ("cạp cao", "high waist"),
    ("lưng cao", "high waist"),
    ("dài đến mắt cá", "ankle length"),
    ("lửng", "short ankle length"),
    ("cổ sơ mi", "collar buttons"),
    ("cài cúc", "collar buttons buttoned"),
    ("cúc ẩn", "concealed buttons"),
    ("khóa kéo", "zip fly concealed"),
    ("túi", "pockets flap"),
    ("vải đũi", "linen weave"),
    ("linen", "linen weave"),
    ("voan", "airy viscose weave"),
    ("lụa", "airy viscose blend weave"),
    ("không lót", "unlined"),
)

STYLE_SYNONYM_GROUPS = (
    {"casual", "năng động", "trẻ trung", "dạo phố", "thường ngày", "hàng ngày"},
    {"elegant", "thanh lịch", "sang trọng", "quý phái"},
    {"minimalist", "tối giản", "cơ bản", "basic"},
    {"feminine", "nữ tính", "tiểu thư", "dịu dàng", "bánh bèo"},
    {"office", "formal", "công sở", "lịch sự"},
    {"streetwear", "cá tính", "đường phố"},
    {"vintage", "retro", "cổ điển"},
)

OCCASION_SYNONYM_GROUPS = (
    {"everyday", "daily", "casual", "dạo phố", "hàng ngày", "thường ngày", "đi chơi"},
    {"office", "work", "business", "công sở", "đi làm", "họp"},
    {"party", "evening", "date", "tiệc", "dự tiệc", "hẹn hò", "sự kiện"},
    {"travel", "vacation", "beach", "du lịch", "đi biển", "nghỉ mát"},
)

SILHOUETTE_KEYWORDS = {
    "v_neck": ["v-neck", "v neck", "wrapover", "wrap front", "wrap dress", "deep v", "v shape", "co chu v", "cổ chữ v", "cổ v"],
    "boat_neck": ["boat neck", "boat-neck", "off-the-shoulder", "off the shoulder", "bardot", "co thuyen", "cổ thuyền", "trễ vai"],
    "turtleneck": ["turtle", "turtleneck", "high collar", "stand-up collar", "polo neck", "co lo", "cổ lọ", "cổ cao"],
    "square_neck": ["square neck", "square neckline", "co vuong", "cổ vuông"],
    "round_neck": ["round neck", "crew neck", "co tron", "cổ tròn"],
    "puff_sleeves": ["puff sleeve", "puff-sleeve", "balloon sleeve", "gathered sleeve", "puffed", "tay bong", "tay bồng", "tay phồng"],
    "sleeveless": ["sleeveless", "vest top", "strappy", "strap", "sat nach", "sát nách", "hai dây"],
    "long_sleeves": ["long sleeve", "long-sleeve", "tay dai", "tay dài"],
    "dropped_shoulders": ["dropped shoulder", "low dropped", "vai tre", "vai trễ"],
    "wrap": ["wrapover", "wrap dress", "wrap front", "wrap blouse", "vat cheo", "vạt chéo", "wrap"],
    "belted": ["tie belt", "fabric belt", "waist belt", "drawstring waist", "belt", "that dai", "that lung", "thắt đai", "thắt lưng", "đai eo"],
    "fitted_waist": ["fitted waist", "waist seam", "elasticated waist", "cinched", "paperbag", "chiet eo", "chiết eo", "ôm eo"],
    "peplum": ["peplum", "xoe hong", "xòe hông"],
    "a_line": ["a-line", "flared", "gently flared", "softly draping", "chu a", "dang xoe", "chữ a", "dáng xòe"],
    "pleated": ["pleat", "pleated", "pleats", "xep ly", "xếp ly"],
    "pencil": ["pencil", "bodycon", "close-fitting", "om sat", "but chi", "ôm sát", "bút chì"],
    "fitted": ["fitted", "slim fit", "om", "ôm vừa", "ôm nhẹ"],
    "wide_leg": ["wide", "wide-leg", "wide leg", "flared legs", "palazzo", "ong rong", "ống rộng"],
    "straight_leg": ["straight", "straight-cut", "straight legs", "straight leg", "ong suong", "ống suông", "dáng suông"],
    "skinny": ["skinny", "slim-fit", "narrow", "bo sat", "bó sát"],
    "high_waist": ["high waist", "high-waist", "high-waisted", "hw", "cap cao", "cạp cao", "lưng cao"],
    "cropped": ["cropped", "short length", "ankle-length", "lung", "ngang eo", "croptop"],
    "oversized": ["oversized", "oversize", "loose", "wide-cut", "relaxed", "boxy", "thung thinh", "form rộng", "phom rộng"],
    "tunic_kaftan": ["kaftan", "tunic", "babydoll"],
    "frills_ruffles": ["frill", "ruffle", "flounce", "frilled", "beo nhun", "bèo nhún", "đuôi cá"],
    "double_breasted": ["double-breasted", "2 hang cuc", "2 hàng cúc"]
}

PREFERENCE_FEATURE_NAMES = [
    "pref_product_type_match",
    "pref_colour_match",
    "pref_pattern_match",
    "pref_style_match",
    "pref_occasion_match",
    "pref_keyword_match",
]


def clean_text(s: str) -> str:
    if not s or not isinstance(s, str):
        return ""
    norm = unicodedata.normalize("NFKC", str(s)).casefold()
    return re.sub(r"[^\w\s-]", " ", norm)


def normalize_product_type(raw_type: Any, raw_name: Any = "", raw_desc: Any = "") -> str:
    """Normalize English (H&M) or Vietnamese (SQL Server/Shopee) garment types to canonical H&M types."""
    t_str = clean_text(str(raw_type or "")).strip()
    for canon in CANONICAL_PTYPES:
        if t_str == canon.lower():
            return canon

    for canon, aliases in PRODUCT_TYPE_ALIASES.items():
        if any(alias in t_str for alias in aliases):
            return canon

    combined = clean_text(f"{raw_name or ''} {raw_desc or ''}")
    for canon, aliases in PRODUCT_TYPE_ALIASES.items():
        if any(alias in combined for alias in aliases):
            return canon

    return str(raw_type) if raw_type else "other"


def normalize_colour_group(raw_colour: Any, raw_name: Any = "", raw_desc: Any = "") -> str:
    c_str = clean_text(str(raw_colour or "")).strip()
    for canon, aliases in COLOUR_GROUP_ALIASES.items():
        if any(alias in c_str for alias in aliases):
            return canon
    combined = clean_text(f"{raw_name or ''} {raw_desc or ''}")
    for canon, aliases in COLOUR_GROUP_ALIASES.items():
        if any(f" {alias} " in f" {combined} " for alias in aliases):
            return canon
    return str(raw_colour or "").strip()


def normalize_pattern_group(raw_pattern: Any, raw_name: Any = "", raw_desc: Any = "") -> str:
    p_str = clean_text(str(raw_pattern or "")).strip()
    for canon, aliases in PATTERN_ALIASES.items():
        if any(alias in p_str for alias in aliases):
            return canon
    combined = clean_text(f"{raw_name or ''} {raw_desc or ''}")
    for canon, aliases in PATTERN_ALIASES.items():
        if any(f" {alias} " in f" {combined} " for alias in aliases):
            return canon
    return str(raw_pattern or "").strip()


def _contains_phrase(c_text: str, phrase: str) -> bool:
    """Match keyword/phrase with word boundaries so 'cổ v' never matches 'cổ vuông'."""
    p = clean_text(phrase).strip()
    if not p:
        return False
    return bool(re.search(rf"(?<!\w){re.escape(p)}(?!\w)", c_text))


def bridge_vietnamese_to_english_desc(desc: str, product_name: str = "") -> str:
    """Append canonical English garment phrases when Vietnamese descriptions are supplied."""
    base = f"{desc or ''} {product_name or ''}".strip()
    norm = clean_text(base)
    bridged_terms = []
    for vi_phrase, en_equiv in VI_TO_EN_TFIDF_BRIDGE:
        if _contains_phrase(norm, vi_phrase):
            bridged_terms.append(en_equiv)
    if not bridged_terms:
        return str(desc or "")
    return f"{desc or ''} {' '.join(bridged_terms)}".strip()


def normalize_unified_product_record(record: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize any H&M CSV or SQL Server / External product record into a shared schema."""
    attrs = record.get("attributes") if isinstance(record.get("attributes"), dict) else {}
    raw_name = record.get("product_name") or record.get("name") or record.get("prod_name") or ""
    raw_desc = (
        record.get("detail_desc")
        or attrs.get("detail_desc")
        or record.get("description")
        or raw_name
    )
    raw_type = (
        record.get("product_type")
        or attrs.get("product_type_name")
        or record.get("product_type_name")
        or record.get("category_name")
        or record.get("category")
        or ""
    )
    raw_colour = (
        record.get("colour")
        or attrs.get("colour_group_name")
        or record.get("colour_group_name")
        or record.get("color")
        or ""
    )
    raw_pattern = (
        record.get("pattern")
        or attrs.get("graphical_appearance_name")
        or record.get("graphical_appearance_name")
        or ""
    )

    norm_type = normalize_product_type(raw_type, raw_name, raw_desc)
    norm_colour = normalize_colour_group(raw_colour, raw_name, raw_desc)
    norm_pattern = normalize_pattern_group(raw_pattern, raw_name, raw_desc)
    bridged_desc = bridge_vietnamese_to_english_desc(str(raw_desc), str(raw_name))

    out = dict(record)
    out["product_name"] = str(raw_name)
    out["product_type"] = norm_type
    out["product_type_name"] = norm_type
    out["colour"] = norm_colour
    out["colour_group_name"] = norm_colour
    out["pattern"] = norm_pattern
    out["graphical_appearance_name"] = norm_pattern
    out["detail_desc"] = bridged_desc
    out["raw_detail_desc"] = str(raw_desc)
    if "user_preferences" in out and "preferences" not in out:
        out["preferences"] = out["user_preferences"]
    return out


def _expand_group_synonyms(values: List[str], groups: tuple) -> set[str]:
    base = {clean_text(v).strip() for v in values if v and clean_text(v).strip()}
    if not base:
        return set()
    expanded = set(base)
    for grp in groups:
        if base & grp:
            expanded |= grp
    return expanded


def _normalize_keyword_tokens(text: str) -> str:
    bridged = bridge_vietnamese_to_english_desc(str(text or ""), "")
    cleaned = clean_text(bridged)
    return " ".join(re.sub(r"[-_]+", " ", cleaned).split())


def _keyword_phrase_candidates(raw_kw: str) -> List[str]:
    norm_kw = clean_text(str(raw_kw or "")).strip()
    if not norm_kw:
        return []
    cands = [" ".join(re.sub(r"[-_]+", " ", norm_kw).split())]
    for vi_phrase, en_equiv in VI_TO_EN_TFIDF_BRIDGE:
        if _contains_phrase(norm_kw, vi_phrase):
            cands.append(" ".join(re.sub(r"[-_]+", " ", clean_text(en_equiv.split()[0])).split()))
    return [c for c in dict.fromkeys(cands) if c]


def _match_silhouette_keyword(c_text: str, kw: str) -> bool:
    if kw in {"cổ v", "co v", "ôm", "om", "be", "bò"}:
        return _contains_phrase(c_text, kw)
    return kw in c_text


def extract_silhouette_flags(text: str) -> Dict[str, int]:
    """Return a dict mapping each of the 26 silhouette cues to 0 or 1."""
    c_text = clean_text(text)
    return {
        feat_name: (1 if any(_match_silhouette_keyword(c_text, k) for k in keywords) else 0)
        for feat_name, keywords in SILHOUETTE_KEYWORDS.items()
    }


def compute_preference_feature_vector(row: Dict[str, Any], preferences: Optional[Dict[str, Any]] = None) -> np.ndarray:
    """Module-level helper to compute the 6 preference alignment features for a normalized row."""
    merged = dict(row)
    if preferences is not None:
        merged["preferences"] = preferences
    elif "user_preferences" in merged and "preferences" not in merged:
        merged["preferences"] = merged["user_preferences"]
    return FashionFeaturePipeline().extract_preference_vector(merged)


class FashionFeaturePipeline:
    def __init__(self, tfidf_max_features: int = 60, include_preference_features: bool = False):
        self.tfidf_max_features = tfidf_max_features
        self.include_preference_features = include_preference_features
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
            if any(_match_silhouette_keyword(c_text, k) for k in keywords):
                vec[idx] = 1.0
        return vec

    def extract_preference_vector(self, row: Dict[str, Any]) -> np.ndarray:
        """Compute 6 binary alignment features between a normalized product row and user preferences."""
        prefs = row.get("preferences") or row.get("user_preferences") or {}
        if not isinstance(prefs, dict) and hasattr(prefs, "model_dump"):
            prefs = prefs.model_dump()
        if not isinstance(prefs, dict):
            return np.zeros(len(PREFERENCE_FEATURE_NAMES), dtype=np.float32)

        raw_name = str(row.get("product_name") or row.get("name") or "")
        raw_desc = str(row.get("detail_desc") or "")
        ptype = clean_text(normalize_product_type(row.get("product_type"), raw_name, raw_desc)).strip()
        colour = clean_text(normalize_colour_group(row.get("colour"), raw_name, raw_desc)).strip()
        pattern = clean_text(normalize_pattern_group(row.get("pattern"), raw_name, raw_desc)).strip()
        attrs = row.get("attributes") if isinstance(row.get("attributes"), dict) else {}
        styles = _expand_group_synonyms([str(x) for x in (row.get("styles") or attrs.get("styles") or []) if x], STYLE_SYNONYM_GROUPS)
        occasions = _expand_group_synonyms([str(x) for x in (row.get("occasions") or attrs.get("occasions") or []) if x], OCCASION_SYNONYM_GROUPS)
        desc_norm = _normalize_keyword_tokens(f"{raw_name} {raw_desc}")

        pref_ptypes = {clean_text(normalize_product_type(x)).strip() for x in (prefs.get("product_types") or []) if x}
        pref_colours = {clean_text(normalize_colour_group(x)).strip() for x in (prefs.get("colours") or []) if x}
        pref_patterns = {clean_text(normalize_pattern_group(x)).strip() for x in (prefs.get("patterns") or []) if x}
        pref_styles = _expand_group_synonyms([str(x) for x in (prefs.get("styles") or []) if x], STYLE_SYNONYM_GROUPS)
        pref_occasions = _expand_group_synonyms([str(x) for x in (prefs.get("occasions") or []) if x], OCCASION_SYNONYM_GROUPS)
        pref_keyword_groups = [_keyword_phrase_candidates(str(x)) for x in (prefs.get("keywords") or []) if x]

        vec = np.zeros(len(PREFERENCE_FEATURE_NAMES), dtype=np.float32)
        vec[0] = 1.0 if (pref_ptypes and ptype in pref_ptypes) else 0.0
        vec[1] = 1.0 if (pref_colours and colour in pref_colours) else 0.0
        vec[2] = 1.0 if (pref_patterns and pattern in pref_patterns) else 0.0
        vec[3] = 1.0 if (pref_styles and (bool(pref_styles & styles) or any(f" {s} " in f" {desc_norm} " for s in pref_styles if s))) else 0.0
        vec[4] = 1.0 if (pref_occasions and (bool(pref_occasions & occasions) or any(f" {o} " in f" {desc_norm} " for o in pref_occasions if o))) else 0.0
        vec[5] = 1.0 if (
            pref_keyword_groups
            and any(
                any(f" {cand} " in f" {desc_norm} " for cand in cand_list if cand)
                for cand_list in pref_keyword_groups
            )
        ) else 0.0
        return vec

    def fit(self, records: list[dict]):
        norm_records = [normalize_unified_product_record(r) for r in records]
        df = pd.DataFrame(norm_records)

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
        if getattr(self, "include_preference_features", False):
            names.extend(PREFERENCE_FEATURE_NAMES)
        self.feature_names = names

    def transform(self, records: list[dict]) -> np.ndarray:
        if not self.is_fitted:
            raise RuntimeError("Pipeline must be fitted before calling transform!")

        norm_records = [normalize_unified_product_record(r) for r in records]
        df = pd.DataFrame(norm_records)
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

        blocks = [shape_feats, ptype_feats, sil_feats, inter_feats, tfidf_feats]
        if getattr(self, "include_preference_features", False):
            pref_feats = np.vstack([self.extract_preference_vector(r) for r in norm_records])
            blocks.append(pref_feats)

        X = np.hstack(blocks)
        return X

    def fit_transform(self, records: list[dict]) -> np.ndarray:
        return self.fit(records).transform(records)


