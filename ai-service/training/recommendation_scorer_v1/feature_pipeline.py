"""
Feature engineering pipeline for FashionAI AI 3.5 Recommendation Scorer.
Extracts structured garment attributes, text n-grams, body-shape interaction features,
domain styling compatibility priors (V3), pre-trained FashionNet visual SVD features (V3),
and optional user-preference alignment signals.
Normalizes H&M (English) and SQL Server / Shopee / Lazada (Vietnamese) schemas into
one unified feature space.
"""
import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.decomposition import TruncatedSVD
from sklearn.ensemble import (
    ExtraTreesClassifier,
    HistGradientBoostingClassifier,
    RandomForestClassifier,
)
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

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
    ("cổ chữ v sâu", "deep v-neck v neck"),
    ("cổ v sâu", "deep v-neck v neck"),
    ("cổ chữ v", "v-neck v neck"),
    ("cổ v", "v-neck v neck"),
    ("cổ thuyền", "boat neck wide neckline"),
    ("trễ vai", "off-the-shoulder boat neck"),
    ("cổ vuông", "square neckline"),
    ("cổ tim", "sweetheart neckline"),
    ("cổ lọ", "turtleneck high collar"),
    ("cổ cao", "high collar stand-up collar"),
    ("cổ yếm", "halterneck"),
    ("vạt chéo", "wrapover wrap"),
    ("xòe chữ a", "a-line gently flared skirt"),
    ("chữ a", "a-line gently flared"),
    ("dáng xòe", "a-line gently flared"),
    ("thắt chân ngực", "empire seam under the bust"),
    ("hạ eo", "drop waist seam at the hips"),
    ("thắt đai", "detachable tie belt waist"),
    ("thắt lưng", "tie belt waist"),
    ("đai eo", "tie belt seam waist"),
    ("chiết eo", "seam waist gently flared"),
    ("peplum", "flared peplum seam waist"),
    ("xòe hông", "flared peplum"),
    ("tay bồng", "puff sleeves"),
    ("tay phồng", "puff sleeves"),
    ("đệm vai", "shoulder pads padded shoulder"),
    ("cầu vai", "shoulder pads"),
    ("tay cánh tiên", "flutter sleeve flounce sleeve"),
    ("tay dài", "long sleeves buttoned cuffs"),
    ("tay ngắn", "short sleeves"),
    ("vai trễ", "dropped shoulders"),
    ("tay raglan", "raglan sleeves"),
    ("sát nách", "sleeveless"),
    ("hai dây", "narrow shoulder straps sleeveless"),
    ("xếp ly", "pleat pleats"),
    ("bèo nhún", "frills flounces"),
    ("ống rộng", "long wide legs high waist"),
    ("ống suông", "straight legs high waist"),
    ("ống loe", "flared legs bootcut"),
    ("quần skinny", "skinny slim-fit legs"),
    ("ống côn", "tapered slim legs"),
    ("bút chì", "pencil narrow skirt"),
    ("ôm sát", "bodycon close-fitting"),
    ("form rộng", "oversized boxy wide-cut"),
    ("phom rộng", "oversized boxy wide-cut"),
    ("thùng thình", "oversized shapeless boxy"),
    ("cạp cao", "high waist"),
    ("lưng cao", "high waist"),
    ("cạp trễ", "low waist"),
    ("dài đến mắt cá", "ankle length"),
    ("lửng", "short ankle length"),
    ("áo croptop", "cropped top"),
    ("hở eo", "cropped cut-out"),
    ("sọc dọc", "vertical stripe pinstripe"),
    ("sọc ngang", "horizontal stripe"),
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
    {"minimalist", "minimal", "tối giản", "cơ bản", "basic", "đơn giản", "clean"},
    {"smart casual", "office", "formal", "business", "workwear", "công sở", "lịch sự", "thanh lịch"},
    {"classic", "elegant", "timeless", "thanh lịch", "sang trọng", "quý phái", "cổ điển"},
    {"feminine", "romantic", "sweet", "nữ tính", "tiểu thư", "dịu dàng", "bánh bèo"},
    {"streetwear", "edgy", "urban", "cá tính", "đường phố", "bụi bặm", "trẻ trung"},
    {"sporty", "athletic", "active", "thể thao", "năng động", "khỏe khoắn"},
    {"vintage", "retro", "boho", "hoài cổ", "cổ điển"},
    {"casual", "everyday", "năng động", "trẻ trung", "dạo phố", "thường ngày", "hàng ngày", "hằng ngày"},
)

OCCASION_SYNONYM_GROUPS = (
    {"everyday", "daily", "casual", "weekend", "dạo phố", "hàng ngày", "hằng ngày", "thường ngày", "đi chơi", "cà phê"},
    {"office", "work", "business", "công sở", "đi làm", "họp", "văn phòng"},
    {"party", "evening", "formal", "event", "wedding", "tiệc", "dự tiệc", "sự kiện", "lễ hội"},
    {"date", "romantic", "dinner", "hẹn hò", "lãng mạn"},
    {"travel", "vacation", "beach", "resort", "du lịch", "đi biển", "nghỉ mát", "dã ngoại"},
)

# Legacy V1/V2 26 silhouette keywords (kept 100% intact for V1=230 and V2=236 compatibility)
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

# V3 comprehensive bilingual (EN + VI) collision-free silhouette & fabric cues (45 cues)
V3_SILHOUETTE_CUES: Dict[str, Tuple[str, ...]] = {
    # Necklines (10)
    "v_neck": ("v-neck", "v neck", "v-shaped", "v-panel", "shawl collar", "notch lapel", "notched lapel", "revers", "cổ chữ v", "cổ v"),
    "deep_v": ("deep v", "deep, wrapover", "plunging", "low-cut v", "cổ chữ v sâu", "cổ v sâu", "xẻ sâu"),
    "wrap_neck": ("wrapover", "wrap front", "wrap dress", "wrap blouse", "wrap top", "wrap skirt", "surplice", "vạt chéo", "vạt đắp chéo", "đầm quấn"),
    "square_neck": ("square neck", "square neckline", "square-neck", "cổ vuông"),
    "sweetheart": ("sweetheart", "heart-shaped", "cổ tim"),
    "boat_off_shoulder": ("boat neck", "boat-neck", "bateau", "off-the-shoulder", "off the shoulder", "bardot", "one-shoulder", "wide neckline", "cổ thuyền", "trễ vai", "lệch vai"),
    "halter": ("halter", "halterneck", "cổ yếm"),
    "high_turtleneck": ("turtleneck", "turtle neck", "polo neck", "roll-neck", "mock neck", "high collar", "stand-up collar", "grandad collar", "cổ lọ", "cổ cao", "cổ tàu", "cổ đứng"),
    "collar_shirt": ("pointed collar", "shirt collar", "turn-down collar", "button-down", "collar, buttons", "collar and buttons", "collar, concealed buttons", "cổ sơ mi", "cổ đức", "cổ bẻ"),
    "round_crew": ("round neck", "round neckline", "crew neck", "crew-neck", "scoop neck", "cổ tròn"),
    # Sleeves / Shoulders (6)
    "puff_balloon_sleeve": ("puff sleeve", "puff-sleeve", "puffed", "wide puff", "balloon sleeve", "blouson sleeve", "voluminous sleeve", "gathered sleeve", "pleats at the shoulders", "smocked shoulder", "tay bồng", "tay phồng", "tay bí"),
    "structured_shoulder_pad": ("shoulder pad", "padded shoulder", "padding at the top", "epaulette", "shoulder tab", "define the shoulders", "frills over the shoulders", "continue over the shoulders", "cầu vai", "đệm vai", "vai cấu trúc"),
    "dropped_raglan": ("dropped shoulder", "low dropped", "raglan", "kimono sleeve", "dolman", "batwing", "vai trễ", "tay raglan", "tay cánh dơi"),
    "sleeveless_strappy": ("sleeveless", "shoulder straps", "narrow straps", "spaghetti strap", "camisole", "vest top", "tank top", "cap sleeve", "short cap", "sát nách", "hai dây", "tay hến", "không tay"),
    "flutter_bell_sleeve": ("flutter sleeve", "flounce sleeve", "flounced sleeve", "bell sleeve", "trumpet sleeve", "sleeves with a wide flounce", "flared cuffs", "wide sleeves", "wide, loose-fitting cuffs", "tay cánh tiên", "tay loe", "tay bèo"),
    "long_fitted_sleeve": ("long sleeve", "long-sleeve", "3/4-length sleeve", "tay dài"),
    # Waist & Midsection (10)
    "empire_waist": ("empire", "seam under the bust", "gathered under the bust", "cut under the bust", "mama", "below tummy", "thắt chân ngực", "chiết ngực"),
    "wrap_cinched": ("fitted waist", "seam at the waist", "waist seam", "cinched", "nipped-in", "shaped waist", "princess seam", "darts at the waist", "chiết eo", "ôm eo", "nhấn eo"),
    "belted_tie": ("tie belt", "detachable belt", "waist belt", "fabric belt", "drawstring at the waist", "drawstring waist", "ties at the waist", "sewn-on tie belt", "wide belt", "paperbag", "thắt đai", "thắt lưng", "đai eo", "đai nơ", "dây rút eo", "thắt nơ"),
    "peplum": ("peplum", "flared peplum", "xòe hông"),
    "elastic_smocked": ("elasticated waist", "elasticated seam at the waist", "elastication at the waist", "smocked waist", "shirred", "gathered elastic hem", "elasticated hem", "cạp chun", "bo chun", "chun eo", "lưng thun"),
    "ruched_draped": ("ruched", "ruching", "draped", "draping", "twist", "twisted", "knot", "asymmetric", "diagonal buttoning", "gathered side", "xếp nhún", "xoắn eo", "bất đối xứng", "che bụng"),
    "cropped_midriff": ("cropped", "crop top", "croptop", "waist-length", "blouson jacket", "cut-out", "áo lửng", "dáng lửng", "ngang eo", "hở eo", "hở bụng"),
    "boxy_shapeless": ("boxy", "oversized", "oversize", "shapeless", "wide-cut", "kaftan", "tunic", "parka", "shacket", "overshirt", "loose-fit", "straight-cut", "straight dress", "thùng thình", "form rộng", "phom rộng", "form hộp", "dáng suông"),
    "drop_waist": ("drop waist", "dropped waist", "drop-waist", "seam at the hips", "low waist seam", "hạ eo"),
    "bodycon_tight": ("bodycon", "close-fitting", "figure-hugging", "tight-fitting", "super-skinny", "ôm body", "ôm sát", "bó sát"),
    # Lower / Skirt / Pants Cut (11)
    "a_line_flared": ("a-line", "flared skirt", "gently flared", "flare to the hem", "tiered", "tiers", "circle skirt", "double-flounced skirt", "fit-and-flare", "chữ a", "xòe chữ a", "dáng xòe", "xếp tầng"),
    "wide_palazzo_leg": ("wide leg", "wide-leg", "wide legs", "wide, straight legs", "straight, wide legs", "wide trousers", "wide cropped", "palazzo", "culottes", "ống rộng", "ống suông rộng", "quần culottes"),
    "straight_tailored_leg": ("straight leg", "straight legs", "straight-leg", "tailored trousers", "cigarette", "suit trousers", "ống suông", "ống đứng", "quần tây", "quần âu"),
    "bootcut_flare": ("bootcut", "flared legs", "flare leg", "bell-bottom", "ống loe"),
    "skinny_tight_leg": ("skinny", "slim-fit legs", "leggings", "tapered legs", "slim legs", "jogger", "quần skinny", "legging", "ống côn", "thu côn", "bó sát chân"),
    "pencil_slim_skirt": ("pencil", "narrow skirt", "close-fitting skirt", "slim skirt", "bút chì", "chân váy ôm"),
    "high_waist": ("high waist", "high-waist", "high-waisted", "high rise", "hw", "cạp cao", "lưng cao"),
    "low_rise": ("low waist", "low-waist", "low rise", "low-rise", "cạp trễ", "cạp thấp", "lưng thấp"),
    "hip_pleats_ruffles_pockets": ("pleats at the top", "pleats at the front", "pleated skirt", "patch pockets", "flap pockets", "front pockets", "balloon skirt", "frills", "flounces", "xếp ly", "túi hộp", "túi đắp", "bèo nhún"),
    "midi_maxi_vertical": ("calf-length", "calf length", "midi", "ankle-length", "ankle length", "maxi", "floor-length", "long dress", "slit", "dài qua gối", "dáng dài", "dài đến mắt cá", "xẻ tà"),
    "mini_short": ("short dress", "short, ", "mini", "playsuit", "romper", "shorts", "short skirt", "dáng ngắn", "váy ngắn", "quần short"),
    # Visual Pattern / Fabric / Tone (5) + structural context (3)
    "vertical_stripe_elongating": ("vertical stripe", "pinstripe", "buttons down the front", "button placket", "pin-tucks", "v-panel", "center panel", "press creases", "sọc dọc", "kẻ dọc", "hàng cúc dọc"),
    "horizontal_stripe_widening": ("horizontal stripe", "wide stripe", "breton", "sọc ngang", "kẻ ngang"),
    "soft_drape_fluid": ("softly draping", "heavily draping", "airy", "viscose", "lyocell", "tencel", "chiffon", "silk", "crêpe", "crepe", "satin", "cupro", "voan", "lụa", "mềm rũ"),
    "stiff_chunky_knit": ("chunky", "heavy knit", "quilted", "padded", "puffer", "corduroy", "denim", "twill", "wool", "jacquard", "imitation leather", "poplin", "sturdy", "dệt kim", "trần bông", "dạ", "phao"),
    "dark_slimming_tone": ("black", "dark blue", "navy", "dark green", "dark grey", "charcoal", "burgundy", "dark red", "đen", "xanh navy", "xanh than", "xanh rêu", "xám đậm", "đỏ đô"),
    "light_bright_busy_tone": ("white", "off-white", "light yellow", "yellow", "light beige", "beige", "light pink", "light blue", "all over pattern", "patterned", "floral", "paisley", "mosaic", "trắng", "vàng", "be", "kem", "hồng phấn", "xanh nhạt", "hoa nhí", "họa tiết"),
    "shiny_satin_fabric": ("satin", "sheen", "lustrous", "sequined", "metallic", "shiny", "ánh kim"),
    "is_jumpsuit_playsuit": ("jumpsuit", "playsuit", "romper", "boilersuit", "đồ bay", "liền thân"),
}

V3_SILHOUETTE_CUE_NAMES: List[str] = list(V3_SILHOUETTE_CUES.keys())

DOMAIN_STYLING_PRIOR_NAMES: List[str] = [
    "flattering_cues_score",
    "unflattering_cues_score",
    "net_styling_prior",
    "midsection_safety_for_apple",
    "hip_balance_for_pear",
    "shoulder_balance_for_inverted_triangle",
    "waist_creation_for_rectangle",
    "curve_harmony_for_hourglass",
    "relative_shape_advantage",
    "neutral_basic_score",
    "mixed_tradeoff_score",
    "severe_clash_flag",
]

_INNER_LINING_RE = re.compile(
    r"(?:shorter[, ]+)?(?:v-neck\s+)?(?:inner dress|underdress|lining)\b[^.]*|"
    r"\b(?:satin|polyester|cotton|chiffon|jersey|recycled polyester|viscose)\s+lining\b[^.]*|"
    r"\blined in\b[^.]*",
    flags=re.IGNORECASE,
)

# Lazy read-only FashionNet visual embedding lookup for V3 TruncatedSVD
_AI_ROOT = Path(__file__).resolve().parents[2]
_FASHIONNET_CACHE: Optional[Tuple[Dict[str, int], np.ndarray]] = None


def _get_fashionnet_l2_embedding(article_id: Any) -> Optional[np.ndarray]:
    """Read-only mmap lookup for H&M article_id in catalog.lock.json + product_emb.npy."""
    global _FASHIONNET_CACHE
    raw = str(article_id or "").strip()
    if not raw:
        return None
    cand = raw.zfill(10) if (raw.isdigit() and 6 <= len(raw) <= 10) else raw
    if not (len(cand) == 10 and cand.isdigit()):
        return None
    if _FASHIONNET_CACHE is None:
        lock_path = _AI_ROOT / "experiments" / "recommendation_v1" / "catalog.lock.json"
        emb_path = _AI_ROOT / "models" / "product_emb.npy"
        if not lock_path.is_file() or not emb_path.is_file():
            _FASHIONNET_CACHE = ({}, np.zeros((0, 1), dtype=np.float32))
        else:
            ids = json.loads(lock_path.read_text(encoding="utf-8")).get("ordered_article_ids", [])
            lookup = {str(aid): idx for idx, aid in enumerate(ids)}
            mmap_arr = np.load(emb_path, mmap_mode="r")
            _FASHIONNET_CACHE = (lookup, mmap_arr)
    lookup, mmap_arr = _FASHIONNET_CACHE
    idx = lookup.get(cand)
    if idx is None:
        return None
    vec = np.asarray(mmap_arr[idx], dtype=np.float32)
    norm = float(np.linalg.norm(vec))
    if not np.isfinite(norm) or norm <= 1e-8:
        return None
    return vec / norm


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
    out["raw_detail_desc"] = str(record.get("raw_detail_desc") or raw_desc)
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
    """Return a dict mapping each of the 26 legacy V1 silhouette cues to 0 or 1."""
    c_text = clean_text(text)
    return {
        feat_name: (1 if any(_match_silhouette_keyword(c_text, k) for k in keywords) else 0)
        for feat_name, keywords in SILHOUETTE_KEYWORDS.items()
    }


def _has_vi_chars(s: str) -> bool:
    return any(ord(ch) > 127 for ch in str(s or ""))


def _v3_has_any(c_text: str, phrases: Tuple[str, ...]) -> bool:
    for p in phrases:
        if len(p) <= 5 or p in {"cổ v", "co v", "ôm", "om", "lửng", "lung", "da", "bò", "hw", "be", "kem"}:
            if _contains_phrase(c_text, p):
                return True
        elif p in c_text:
            return True
    return False


def extract_v3_silhouette_cues(norm_rec: Dict[str, Any]) -> Dict[str, float]:
    """Collision-free bilingual (EN + VI) silhouette & fabric cue extractor for V3."""
    raw_name = str(norm_rec.get("product_name") or norm_rec.get("prod_name") or norm_rec.get("name") or "")
    raw_desc_orig = str(norm_rec.get("raw_detail_desc") or norm_rec.get("detail_desc") or "")
    outer_raw_desc = _INNER_LINING_RE.sub(" ", raw_desc_orig)
    outer_bridged_desc = _INNER_LINING_RE.sub(" ", str(norm_rec.get("detail_desc") or ""))

    name = clean_text(raw_name)
    ptype = str(norm_rec.get("product_type") or "")
    colour = clean_text(str(norm_rec.get("colour") or norm_rec.get("colour_group_name") or ""))
    pattern = clean_text(str(norm_rec.get("pattern") or norm_rec.get("graphical_appearance_name") or ""))
    desc = clean_text(outer_bridged_desc)
    raw_desc = clean_text(outer_raw_desc)
    c_text = f"{name} {clean_text(ptype)} {colour} {pattern} {desc}"
    is_vi = _has_vi_chars(raw_name) or _has_vi_chars(raw_desc_orig)

    is_jumpsuit = _v3_has_any(c_text, V3_SILHOUETTE_CUES["is_jumpsuit_playsuit"])
    is_legwear = (ptype in ("Trousers", "Shorts")) or is_jumpsuit
    is_lower_only = (ptype in ("Trousers", "Shorts", "Skirt")) and not is_jumpsuit

    desc_no_back_v = raw_desc.replace("v-neck at the back", " ").replace("v neck at the back", " ")
    text_for_v = f"{name} {desc_no_back_v} {desc if is_vi else ''}"
    has_front_v = _v3_has_any(text_for_v, V3_SILHOUETTE_CUES["v_neck"])
    deep_v = _v3_has_any(text_for_v, V3_SILHOUETTE_CUES["deep_v"])
    if deep_v:
        has_front_v = True
    wrap_neck = _v3_has_any(c_text, V3_SILHOUETTE_CUES["wrap_neck"])
    square_neck = _v3_has_any(c_text, V3_SILHOUETTE_CUES["square_neck"])
    sweetheart = _v3_has_any(c_text, V3_SILHOUETTE_CUES["sweetheart"])
    boat_off = _v3_has_any(c_text, V3_SILHOUETTE_CUES["boat_off_shoulder"])
    halter = _v3_has_any(c_text, V3_SILHOUETTE_CUES["halter"])

    # Fix V1/V2 bug: stand-up collar must NOT trigger high_turtleneck when V-neck or open collar is present
    strict_turtle = _v3_has_any(c_text, ("turtleneck", "turtle neck", "polo neck", "roll-neck", "mock neck", "cổ lọ", "cổ cao"))
    stand_collar = _v3_has_any(c_text, ("high collar", "double-layered collar", "double-layered stand-up collar", "stand-up collar", "grandad collar", "hood", "hooded", "cổ tàu", "cổ đứng"))
    open_neck_override = has_front_v or _v3_has_any(c_text, ("open collar", "v-shaped opening"))
    high_turtleneck = (strict_turtle or (stand_collar and not open_neck_override)) and not is_lower_only

    collar_shirt = _v3_has_any(c_text, V3_SILHOUETTE_CUES["collar_shirt"]) and not is_lower_only
    round_crew = _v3_has_any(c_text, V3_SILHOUETTE_CUES["round_crew"]) and not is_lower_only

    puff_balloon = _v3_has_any(c_text, V3_SILHOUETTE_CUES["puff_balloon_sleeve"]) and not is_lower_only
    shoulder_pad = _v3_has_any(c_text, V3_SILHOUETTE_CUES["structured_shoulder_pad"]) and not is_lower_only
    dropped_raglan = _v3_has_any(c_text, V3_SILHOUETTE_CUES["dropped_raglan"]) and not is_lower_only
    sleeveless = _v3_has_any(c_text, V3_SILHOUETTE_CUES["sleeveless_strappy"]) and not is_lower_only
    flutter_bell = _v3_has_any(c_text, V3_SILHOUETTE_CUES["flutter_bell_sleeve"]) and not is_lower_only
    long_fitted_slv = _v3_has_any(c_text, V3_SILHOUETTE_CUES["long_fitted_sleeve"]) and not puff_balloon and not is_lower_only

    empire_waist = _v3_has_any(c_text, V3_SILHOUETTE_CUES["empire_waist"])
    wrap_cinched = _v3_has_any(c_text, V3_SILHOUETTE_CUES["wrap_cinched"])
    belted_tie = _v3_has_any(c_text, V3_SILHOUETTE_CUES["belted_tie"])
    peplum = _v3_has_any(c_text, V3_SILHOUETTE_CUES["peplum"])
    elastic_smocked = _v3_has_any(c_text, V3_SILHOUETTE_CUES["elastic_smocked"])
    ruched_draped = _v3_has_any(c_text, V3_SILHOUETTE_CUES["ruched_draped"])
    cropped_midriff = (
        (_v3_has_any(c_text, ("cropped", "crop top", "croptop", "waist-length", "blouson jacket", "áo lửng", "dáng lửng", "ngang eo")) and not is_lower_only)
        or _v3_has_any(c_text, ("cut-out", "hở eo", "hở bụng"))
    )

    drop_waist = _v3_has_any(c_text, V3_SILHOUETTE_CUES["drop_waist"])
    text_no_cuff_fit = re.sub(r"close-fitting(?:,\s*\w+)?\s+cuffs", " ", c_text)
    bodycon_tight = _v3_has_any(text_no_cuff_fit, V3_SILHOUETTE_CUES["bodycon_tight"])

    a_line_flared = _v3_has_any(c_text, V3_SILHOUETTE_CUES["a_line_flared"])
    has_waist_def = wrap_cinched or belted_tie or peplum or empire_waist or (wrap_neck and not _v3_has_any(c_text, ("kaftan", "oversized")))
    explicit_boxy = _v3_has_any(c_text, ("boxy", "oversized", "oversize", "shapeless", "wide-cut", "kaftan", "tunic", "parka", "shacket", "overshirt", "loose-fit", "thùng thình", "form rộng", "phom rộng", "form hộp")) and not is_lower_only
    straight_unwaisted = _v3_has_any(c_text, ("straight-cut", "straight dress", "wide dress", "wide blouse", "dáng suông")) and not has_waist_def and not (a_line_flared and has_front_v) and not is_lower_only
    boxy_shapeless = explicit_boxy or straight_unwaisted

    # Fix V1/V2 bug: "wide" on sleeves/straps/cuffs never triggers wide_palazzo_leg
    wide_palazzo = is_legwear and _v3_has_any(c_text, V3_SILHOUETTE_CUES["wide_palazzo_leg"])
    straight_leg = is_legwear and _v3_has_any(c_text, V3_SILHOUETTE_CUES["straight_tailored_leg"])
    bootcut_flare = is_legwear and _v3_has_any(c_text, V3_SILHOUETTE_CUES["bootcut_flare"])
    skinny_tight = is_legwear and _v3_has_any(c_text, V3_SILHOUETTE_CUES["skinny_tight_leg"])
    pencil_slim = (ptype in ("Skirt", "Dress")) and _v3_has_any(c_text, V3_SILHOUETTE_CUES["pencil_slim_skirt"])
    high_waist = _v3_has_any(c_text, V3_SILHOUETTE_CUES["high_waist"])
    low_rise = _v3_has_any(c_text, V3_SILHOUETTE_CUES["low_rise"])
    hip_pleats_pockets = _v3_has_any(c_text, V3_SILHOUETTE_CUES["hip_pleats_ruffles_pockets"])
    midi_maxi = _v3_has_any(c_text, V3_SILHOUETTE_CUES["midi_maxi_vertical"])
    mini_short = _v3_has_any(c_text, V3_SILHOUETTE_CUES["mini_short"]) and not midi_maxi

    vert_elong = _v3_has_any(c_text, V3_SILHOUETTE_CUES["vertical_stripe_elongating"])
    horiz_wide = _v3_has_any(c_text, V3_SILHOUETTE_CUES["horizontal_stripe_widening"])
    soft_drape = _v3_has_any(c_text, V3_SILHOUETTE_CUES["soft_drape_fluid"])
    stiff_chunky = _v3_has_any(c_text, V3_SILHOUETTE_CUES["stiff_chunky_knit"])
    dark_tone = _v3_has_any(f"{colour} {name}", V3_SILHOUETTE_CUES["dark_slimming_tone"])
    light_en = _v3_has_any(f"{colour} {pattern}", ("white", "off-white", "light yellow", "yellow", "light beige", "beige", "light pink", "light blue", "all over pattern", "patterned", "floral", "paisley", "mosaic"))
    light_vi = is_vi and _v3_has_any(f"{colour} {pattern} {name}", ("trắng", "vàng", "be", "kem", "hồng phấn", "xanh nhạt", "hoa nhí", "họa tiết"))
    light_busy = light_en or light_vi
    shiny_satin = _v3_has_any(c_text, V3_SILHOUETTE_CUES["shiny_satin_fabric"])

    vals = [
        has_front_v, deep_v, wrap_neck, square_neck, sweetheart,
        boat_off, halter, high_turtleneck, collar_shirt, round_crew,
        puff_balloon, shoulder_pad, dropped_raglan, sleeveless, flutter_bell, long_fitted_slv,
        empire_waist, wrap_cinched, belted_tie, peplum,
        elastic_smocked, ruched_draped, cropped_midriff, boxy_shapeless, drop_waist, bodycon_tight,
        a_line_flared, wide_palazzo, straight_leg, bootcut_flare,
        skinny_tight, pencil_slim, high_waist, low_rise,
        hip_pleats_pockets, midi_maxi, mini_short,
        vert_elong, horiz_wide, soft_drape, stiff_chunky, dark_tone,
        light_busy, shiny_satin, is_jumpsuit,
    ]
    return {k: (1.0 if v else 0.0) for k, v in zip(V3_SILHOUETTE_CUE_NAMES, vals)}


def compute_domain_styling_priors(
    norm_rec: Dict[str, Any],
    cues: Optional[Dict[str, float]] = None,
) -> Dict[str, float]:
    """Compute continuous Fashion Domain Compatibility Matrix features (shape x ptype x cut)."""
    if cues is None:
        cues = extract_v3_silhouette_cues(norm_rec)
    ptype = str(norm_rec.get("product_type") or "other")
    shape = str(norm_rec.get("body_shape") or "unknown").lower().strip()
    is_jump = cues["is_jumpsuit_playsuit"] > 0
    is_full = (ptype == "Dress") or is_jump
    is_outer = ptype in ("Jacket", "Coat")
    is_upper = ptype in ("Blouse", "Shirt", "Top") and not is_jump
    is_lower = ptype in ("Trousers", "Shorts", "Skirt") and not is_jump

    has_waist = (
        (cues["wrap_cinched"] > 0)
        or (cues["belted_tie"] > 0)
        or (cues["peplum"] > 0)
        or (cues["elastic_smocked"] > 0 and not (cues["cropped_midriff"] > 0))
    )

    # 1. Apple: midsection safety + neckline openness + leg display
    apple_pos, apple_neg = 0.0, 0.0
    if cues["v_neck"] or cues["deep_v"]:
        apple_pos += 0.80 + (0.25 if cues["deep_v"] else 0.0)
    if cues["wrap_neck"]:
        apple_pos += 0.65
    if cues["empire_waist"]:
        apple_pos += 1.15
    if cues["dark_slimming_tone"]:
        apple_pos += 0.45
    if cues["soft_drape_fluid"] and not cues["shiny_satin_fabric"]:
        apple_pos += 0.30
    if cues["vertical_stripe_elongating"]:
        apple_pos += 0.25
    if is_full and cues["mini_short"] and not cues["drop_waist"]:
        apple_pos += 0.45
    if is_lower and (cues["wide_palazzo_leg"] or cues["straight_tailored_leg"] or cues["bootcut_flare"]) and not cues["low_rise"]:
        apple_pos += 0.85
    if cues["a_line_flared"] and not cues["peplum"] and not cues["drop_waist"]:
        apple_pos += 0.35

    if cues["cropped_midriff"]:
        apple_neg += 1.35
    if cues["bodycon_tight"] and not (cues["v_neck"] and cues["dark_slimming_tone"]):
        apple_neg += 1.15
    if cues["high_turtleneck"] and not cues["a_line_flared"]:
        apple_neg += 0.90
    if cues["boat_off_shoulder"]:
        apple_neg += 0.65
    if cues["peplum"]:
        apple_neg += 0.85
    if (cues["belted_tie"] or cues["elastic_smocked"]) and (is_full or is_upper or is_outer) and not cues["v_neck"] and not cues["wrap_neck"]:
        apple_neg += 0.70 + (0.30 if (cues["shiny_satin_fabric"] or cues["light_bright_busy_tone"]) else 0.0)
    elif cues["belted_tie"] and (cues["light_bright_busy_tone"] or cues["shiny_satin_fabric"]) and not cues["dark_slimming_tone"]:
        apple_neg += 0.45
    if cues["puff_balloon_sleeve"] and (cues["stiff_chunky_knit"] or cues["collar_shirt"] or cues["high_turtleneck"]):
        apple_neg += 0.55
    if cues["low_rise"] or (is_lower and cues["skinny_tight_leg"]):
        apple_neg += 0.95
    if cues["pencil_slim_skirt"] and not cues["v_neck"]:
        apple_neg += 0.75
    if is_outer and cues["boxy_shapeless"]:
        apple_neg += 0.35

    # 2. Pear: shoulder/upper focus + waist definition + hip-skimming lower
    pear_pos, pear_neg = 0.0, 0.0
    if cues["puff_balloon_sleeve"] and not cues["peplum"]:
        pear_pos += 0.80
    if cues["boat_off_shoulder"] or cues["square_neck"]:
        pear_pos += 0.75
    if cues["structured_shoulder_pad"] or cues["flutter_bell_sleeve"]:
        pear_pos += 0.55
    if has_waist and not cues["peplum"] and not cues["drop_waist"]:
        pear_pos += 0.75
    if cues["wrap_neck"] and not cues["peplum"]:
        pear_pos += 0.50
    if cues["a_line_flared"] and not cues["drop_waist"]:
        pear_pos += 0.80
    if cues["wide_palazzo_leg"]:
        pear_pos += 0.85
    if is_lower and (cues["straight_tailored_leg"] or cues["bootcut_flare"]) and not cues["low_rise"]:
        pear_pos += 0.75
    if is_outer and cues["cropped_midriff"]:
        pear_pos += 0.55

    if cues["peplum"]:
        pear_neg += 1.50
    if cues["drop_waist"] and not cues["dark_slimming_tone"]:
        pear_neg += 1.20
    if cues["skinny_tight_leg"]:
        pear_neg += 1.25
    if cues["low_rise"]:
        pear_neg += 1.00
    if cues["pencil_slim_skirt"]:
        pear_neg += 1.15
    if cues["bodycon_tight"] and (is_full or is_lower):
        pear_neg += 0.95
    if cues["boxy_shapeless"] and not has_waist and not cues["puff_balloon_sleeve"]:
        pear_neg += 0.80
    if is_lower and cues["hip_pleats_ruffles_pockets"] and not cues["a_line_flared"] and not cues["wide_palazzo_leg"]:
        pear_neg += 0.75

    # 3. Hourglass: curve harmony & waist definition
    hour_pos, hour_neg = 0.0, 0.0
    if cues["wrap_cinched"] or cues["belted_tie"]:
        hour_pos += 0.95
    if cues["wrap_neck"]:
        hour_pos += 0.75
    if cues["peplum"]:
        hour_pos += 0.75
    if cues["v_neck"] or cues["deep_v"] or cues["sweetheart"] or cues["square_neck"]:
        hour_pos += 0.45
    if cues["bodycon_tight"] and not cues["cropped_midriff"]:
        hour_pos += 0.70
    if cues["pencil_slim_skirt"]:
        hour_pos += 0.70
    if cues["a_line_flared"] and has_waist and not cues["drop_waist"]:
        hour_pos += 0.55
    if (is_lower or is_jump) and cues["high_waist"] and (cues["wide_palazzo_leg"] or cues["straight_tailored_leg"] or cues["bootcut_flare"]):
        hour_pos += 0.65

    if cues["boxy_shapeless"] and not has_waist:
        hour_neg += 1.45
    if is_outer and not has_waist:
        hour_neg += 1.20
    if cues["drop_waist"] and not has_waist:
        hour_neg += 1.15
    if cues["high_turtleneck"] and not has_waist:
        hour_neg += 0.90
    if cues["high_turtleneck"] and cues["puff_balloon_sleeve"] and not has_waist:
        hour_neg += 0.55

    # 4. Rectangle: waist creation & structured/flared volume
    rect_pos, rect_neg = 0.0, 0.0
    if cues["belted_tie"] or cues["wrap_cinched"]:
        rect_pos += 0.90
    if cues["peplum"]:
        rect_pos += 1.00
    if cues["wrap_neck"]:
        rect_pos += 0.65
    if cues["a_line_flared"] and not cues["drop_waist"]:
        rect_pos += 0.65
    if (cues["puff_balloon_sleeve"] or cues["flutter_bell_sleeve"]) and not (cues["boxy_shapeless"] and cues["stiff_chunky_knit"]):
        rect_pos += 0.50
    if cues["ruched_draped"] or (cues["hip_pleats_ruffles_pockets"] and (is_full or is_lower or has_waist)):
        rect_pos += 0.50
    if (is_lower or is_jump) and (cues["wide_palazzo_leg"] or cues["bootcut_flare"]) and (has_waist or cues["high_waist"]):
        rect_pos += 0.65

    if cues["drop_waist"] and not has_waist:
        rect_neg += 1.15
    if cues["boxy_shapeless"] and not has_waist and not cues["puff_balloon_sleeve"] and not cues["a_line_flared"]:
        rect_neg += 1.10 + (0.35 if cues["stiff_chunky_knit"] else 0.0)

    # 5. Inverted Triangle: shoulder softening + lower volume
    inv_pos, inv_neg = 0.0, 0.0
    if cues["v_neck"] or cues["deep_v"]:
        inv_pos += 0.70 + (0.25 if cues["deep_v"] else 0.0)
    if cues["wrap_neck"] and not cues["puff_balloon_sleeve"] and not cues["flutter_bell_sleeve"]:
        inv_pos += 0.55
    if cues["wide_palazzo_leg"]:
        inv_pos += 0.95
    if cues["a_line_flared"] or cues["bootcut_flare"]:
        inv_pos += 0.70
    if is_lower and cues["hip_pleats_ruffles_pockets"]:
        inv_pos += 0.65
    if cues["peplum"] and not cues["puff_balloon_sleeve"] and not cues["flutter_bell_sleeve"] and not cues["structured_shoulder_pad"]:
        inv_pos += 0.65
    if cues["dropped_raglan"] and not cues["puff_balloon_sleeve"] and not cues["boxy_shapeless"]:
        inv_pos += 0.40
    if cues["soft_drape_fluid"] and not cues["puff_balloon_sleeve"]:
        inv_pos += 0.25
    if cues["dark_slimming_tone"] and (is_upper or is_full):
        inv_pos += 0.25

    if cues["puff_balloon_sleeve"]:
        inv_neg += 1.30
    if cues["structured_shoulder_pad"]:
        inv_neg += 1.30
    if cues["boat_off_shoulder"]:
        inv_neg += 1.10
    if cues["high_turtleneck"]:
        inv_neg += 0.90
    if cues["flutter_bell_sleeve"] and is_upper:
        inv_neg += 0.85
    if cues["square_neck"]:
        inv_neg += 0.50
    if cues["horizontal_stripe_widening"] and (is_upper or is_full):
        inv_neg += 0.80
    if is_outer and cues["boxy_shapeless"]:
        inv_neg += 0.95
    if cues["skinny_tight_leg"] and not cues["a_line_flared"]:
        inv_neg += 0.95

    shape_map = {
        "apple": (apple_pos, apple_neg),
        "pear": (pear_pos, pear_neg),
        "hourglass": (hour_pos, hour_neg),
        "rectangle": (rect_pos, rect_neg),
        "inverted_triangle": (inv_pos, inv_neg),
    }
    nets = {sh: (pos - neg) for sh, (pos, neg) in shape_map.items()}
    cur_pos, cur_neg = shape_map.get(shape, (0.0, 0.0))
    cur_net = cur_pos - cur_neg
    mean_net = float(np.mean(list(nets.values())))
    rel_adv = cur_net - mean_net
    neutral_basic = float(np.exp(-1.2 * (cur_pos + cur_neg)))
    mixed_tradeoff = float(min(cur_pos, cur_neg) * np.exp(-0.55 * abs(cur_pos - cur_neg)))
    severe_clash = 1.0 if (cur_neg >= 1.05 and cur_net < -0.35 and cur_pos < 0.85 * cur_neg) else 0.0

    return {
        "flattering_cues_score": cur_pos,
        "unflattering_cues_score": cur_neg,
        "net_styling_prior": cur_net,
        "midsection_safety_for_apple": nets["apple"],
        "hip_balance_for_pear": nets["pear"],
        "shoulder_balance_for_inverted_triangle": nets["inverted_triangle"],
        "waist_creation_for_rectangle": nets["rectangle"],
        "curve_harmony_for_hourglass": nets["hourglass"],
        "relative_shape_advantage": rel_adv,
        "neutral_basic_score": neutral_basic,
        "mixed_tradeoff_score": mixed_tradeoff,
        "severe_clash_flag": severe_clash,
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
    def __init__(
        self,
        tfidf_max_features: int = 60,
        include_preference_features: bool = False,
        pipeline_version: str = "v1",
        svd_n_components: int = 12,
    ):
        self.tfidf_max_features = tfidf_max_features
        self.include_preference_features = include_preference_features
        self.pipeline_version = str(pipeline_version or "v1").lower().strip()
        self.svd_n_components = int(svd_n_components)
        if self.pipeline_version == "v3":
            self.tfidf = TfidfVectorizer(
                max_features=tfidf_max_features,
                ngram_range=(1, 2),
                stop_words="english",
                sublinear_tf=True,
            )
            self.shape_encoder = OneHotEncoder(categories=[SHAPES], handle_unknown="ignore", sparse_output=False)
            self.ptype_encoder = OneHotEncoder(categories=[CANONICAL_PTYPES], handle_unknown="ignore", sparse_output=False)
            self.svd = TruncatedSVD(n_components=self.svd_n_components, random_state=42)
            self.svd_emb_mean_: Optional[np.ndarray] = None
        else:
            self.tfidf = TfidfVectorizer(
                max_features=tfidf_max_features,
                ngram_range=(1, 2),
                stop_words="english",
            )
            self.shape_encoder = OneHotEncoder(categories=[SHAPES], handle_unknown="ignore", sparse_output=False)
            self.ptype_encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
            self.svd = None
            self.svd_emb_mean_ = None
        self.feature_names: List[str] = []
        self.is_fitted = False

    @property
    def _is_v3(self) -> bool:
        return getattr(self, "pipeline_version", "v1") == "v3"

    def extract_silhouette_vector(self, text: str) -> np.ndarray:
        c_text = clean_text(text)
        vec = np.zeros(len(SILHOUETTE_KEYWORDS), dtype=np.float32)
        for idx, (feat_name, keywords) in enumerate(SILHOUETTE_KEYWORDS.items()):
            if any(_match_silhouette_keyword(c_text, k) for k in keywords):
                vec[idx] = 1.0
        return vec

    def extract_active_cues(self, std_record: Dict[str, Any]) -> List[str]:
        """Return active silhouette cues using V3 collision-free cues when pipeline_version=='v3', else legacy V1."""
        if self._is_v3:
            cues = extract_v3_silhouette_cues(normalize_unified_product_record(std_record))
            return [k for k, v in cues.items() if v > 0 and k not in ("light_bright_busy_tone", "is_jumpsuit_playsuit")]
        comb_text = f"{std_record.get('product_name', '')} {std_record.get('product_type', '')} {std_record.get('detail_desc', '')}"
        sil_vec = self.extract_silhouette_vector(comb_text)
        return [k for idx, k in enumerate(SILHOUETTE_KEYWORDS.keys()) if sil_vec[idx] > 0]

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

        shapes = df[["body_shape"]].fillna("unknown")
        self.shape_encoder.fit(shapes)

        ptypes = df[["product_type"]].fillna("other")
        self.ptype_encoder.fit(ptypes)

        descs = df["detail_desc"].fillna("").astype(str)
        self.tfidf.fit(descs)

        if self._is_v3:
            seen_aids = sorted({
                str(r.get("article_id") or r.get("product_id") or "").strip()
                for r in norm_records
                if str(r.get("article_id") or r.get("product_id") or "").strip()
            })
            embs = [_get_fashionnet_l2_embedding(aid) for aid in seen_aids]
            valid_embs = [e for e in embs if e is not None]
            n_comp = int(getattr(self, "svd_n_components", 12))
            if len(valid_embs) > n_comp:
                mat = np.vstack(valid_embs).astype(np.float32)
                self.svd_emb_mean_ = mat.mean(axis=0).astype(np.float32)
                self.svd = TruncatedSVD(n_components=n_comp, random_state=42)
                self.svd.fit(mat - self.svd_emb_mean_)
            else:
                self.svd_emb_mean_ = None

        self.is_fitted = True
        self._build_feature_names()
        return self

    def _build_feature_names(self):
        if not self._is_v3:
            names = []
            for cat in self.shape_encoder.categories_[0]:
                names.append(f"shape_{cat}")
            for cat in self.ptype_encoder.categories_[0]:
                names.append(f"ptype_{cat}")
            sil_names = list(SILHOUETTE_KEYWORDS.keys())
            for sn in sil_names:
                names.append(f"sil_{sn}")
            for sh in SHAPES:
                for sn in sil_names:
                    names.append(f"inter_{sh}_x_{sn}")
            for tn in self.tfidf.get_feature_names_out():
                names.append(f"tfidf_{tn}")
            if getattr(self, "include_preference_features", False):
                names.extend(PREFERENCE_FEATURE_NAMES)
            self.feature_names = names
            return

        # V3 feature schema
        names = []
        for cat in self.shape_encoder.categories_[0]:
            names.append(f"shape_{cat}")
        ptype_cats = list(self.ptype_encoder.categories_[0])
        for cat in ptype_cats:
            names.append(f"ptype_{cat}")
        for sn in V3_SILHOUETTE_CUE_NAMES:
            names.append(f"v3_sil_{sn}")
        for pn in DOMAIN_STYLING_PRIOR_NAMES:
            names.append(f"prior_{pn}")
        for sh in SHAPES:
            for cat in ptype_cats:
                names.append(f"inter_{sh}_x_ptype_{cat}")
        for sh in SHAPES:
            for sn in V3_SILHOUETTE_CUE_NAMES:
                names.append(f"inter_{sh}_x_sil_{sn}")
        n_svd = int(getattr(self, "svd_n_components", 12))
        for k in range(n_svd):
            names.append(f"fashionnet_svd_{k}")
        for sh in SHAPES:
            for k in range(n_svd):
                names.append(f"inter_{sh}_x_svd_{k}")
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

        if not self._is_v3:
            shapes = df[["body_shape"]].fillna("unknown")
            shape_feats = self.shape_encoder.transform(shapes)

            ptypes = df[["product_type"]].fillna("other")
            ptype_feats = self.ptype_encoder.transform(ptypes)

            sil_feats = np.zeros((n_samples, len(SILHOUETTE_KEYWORDS)), dtype=np.float32)
            for i, row in df.iterrows():
                comb_text = f"{row.get('product_name', '')} {row.get('product_type', '')} {row.get('detail_desc', '')}"
                sil_feats[i] = self.extract_silhouette_vector(comb_text)

            inter_feats = []
            for sh_idx, sh in enumerate(SHAPES):
                sh_col = shape_feats[:, sh_idx : sh_idx + 1]
                inter_sh = sh_col * sil_feats
                inter_feats.append(inter_sh)
            inter_feats = np.hstack(inter_feats)

            descs = df["detail_desc"].fillna("").astype(str)
            tfidf_feats = self.tfidf.transform(descs).toarray().astype(np.float32)

            blocks = [shape_feats, ptype_feats, sil_feats, inter_feats, tfidf_feats]
            if getattr(self, "include_preference_features", False):
                pref_feats = np.vstack([self.extract_preference_vector(r) for r in norm_records])
                blocks.append(pref_feats)

            return np.hstack(blocks)

        # V3 transform
        shape_feats = self.shape_encoder.transform(df[["body_shape"]].fillna("unknown")).astype(np.float32)
        ptype_feats = self.ptype_encoder.transform(df[["product_type"]].fillna("other")).astype(np.float32)

        n_sil = len(V3_SILHOUETTE_CUE_NAMES)
        n_priors = len(DOMAIN_STYLING_PRIOR_NAMES)
        n_svd = int(getattr(self, "svd_n_components", 12))

        sil_feats = np.zeros((n_samples, n_sil), dtype=np.float32)
        prior_feats = np.zeros((n_samples, n_priors), dtype=np.float32)
        svd_feats = np.zeros((n_samples, n_svd), dtype=np.float32)

        has_svd = (getattr(self, "svd", None) is not None) and (getattr(self, "svd_emb_mean_", None) is not None)
        for i, rec in enumerate(norm_records):
            cues = extract_v3_silhouette_cues(rec)
            sil_feats[i] = [cues[k] for k in V3_SILHOUETTE_CUE_NAMES]
            priors = compute_domain_styling_priors(rec, cues=cues)
            prior_feats[i] = [priors[k] for k in DOMAIN_STYLING_PRIOR_NAMES]
            if has_svd:
                aid = rec.get("article_id") or rec.get("product_id") or ""
                emb = _get_fashionnet_l2_embedding(aid)
                if emb is not None:
                    svd_feats[i] = self.svd.transform((emb - self.svd_emb_mean_)[None, :])[0]

        inter_ptype = np.hstack([shape_feats[:, j : j + 1] * ptype_feats for j in range(len(SHAPES))]).astype(np.float32)
        inter_sil = np.hstack([shape_feats[:, j : j + 1] * sil_feats for j in range(len(SHAPES))]).astype(np.float32)
        inter_svd = np.hstack([shape_feats[:, j : j + 1] * svd_feats for j in range(len(SHAPES))]).astype(np.float32)
        tfidf_feats = self.tfidf.transform(df["detail_desc"].fillna("").astype(str)).toarray().astype(np.float32)

        blocks = [
            shape_feats,
            ptype_feats,
            sil_feats,
            prior_feats,
            inter_ptype,
            inter_sil,
            svd_feats,
            inter_svd,
            tfidf_feats,
        ]
        if getattr(self, "include_preference_features", False):
            pref_feats = np.vstack([self.extract_preference_vector(r) for r in norm_records]).astype(np.float32)
            blocks.append(pref_feats)

        return np.hstack(blocks).astype(np.float32)

    def fit_transform(self, records: list[dict]) -> np.ndarray:
        return self.fit(records).transform(records)


class CalibratedV3EnsembleClassifier(BaseEstimator, ClassifierMixin):
    """
    Calibrated Hybrid Soft-Voting Ensemble for AI 3.5 Recommendation V3.
    Combines:
      1. Shape-symmetric Cross-Shape Styling Physics LogisticRegression & HistGradientBoosting
         (transferring class-0 / class-1 / class-2 boundaries cleanly across all 5 body shapes
         without memorizing noisy per-shape marginal shortcuts)
      2. Full-interaction RandomForest, ExtraTrees, and L2 LogisticRegression on V3 features
      3. Smooth temperature-calibrated Domain Styling Physics distribution
    """

    def __init__(
        self,
        weights: Tuple[float, float, float, float, float, float] = (0.22, 0.13, 0.10, 0.12, 0.08, 0.35),
        temperature: float = 1.0,
        svd_n_components: int = 12,
        random_state: int = 42,
    ):
        self.weights = weights
        self.temperature = temperature
        self.svd_n_components = svd_n_components
        self.random_state = random_state

    def _extract_symmetric_view(self, X: np.ndarray) -> np.ndarray:
        n_sil = len(V3_SILHOUETTE_CUE_NAMES)
        n_pr = len(DOMAIN_STYLING_PRIOR_NAMES)
        pr_start = 5 + len(CANONICAL_PTYPES) + n_sil
        pr_f = X[:, pr_start : pr_start + n_pr]
        inv = pr_f[:, [0, 1, 2, 8, 9, 10, 11]]
        pos = inv[:, 0:1]
        neg = inv[:, 1:2]
        net = inv[:, 2:3]
        nonlin = np.hstack([np.maximum(0.0, net), np.maximum(0.0, -net), np.abs(net), pos * neg])
        svd_start = pr_start + n_pr + (len(SHAPES) * len(CANONICAL_PTYPES)) + (len(SHAPES) * n_sil)
        svd_f = X[:, svd_start : svd_start + int(self.svd_n_components)]
        pt_f = X[:, 5 : 5 + len(CANONICAL_PTYPES)]
        return np.hstack([inv, nonlin, pt_f * 0.25, svd_f * 0.20]).astype(np.float32)

    def _calibrated_domain_probs(self, X: np.ndarray) -> np.ndarray:
        n_sil = len(V3_SILHOUETTE_CUE_NAMES)
        n_pr = len(DOMAIN_STYLING_PRIOR_NAMES)
        pr_start = 5 + len(CANONICAL_PTYPES) + n_sil
        pr_f = X[:, pr_start : pr_start + n_pr]
        pos = pr_f[:, 0]
        neg = pr_f[:, 1]
        net = pr_f[:, 2]
        rel = pr_f[:, 8]
        basic = pr_f[:, 9]
        mixed = pr_f[:, 10]
        clash = pr_f[:, 11]

        l0 = 1.60 * (-net - 0.30) + 0.90 * clash + 0.35 * np.maximum(0.0, neg - 0.75) - 0.45 * mixed
        l1 = 0.55 - 1.10 * np.abs(net - 0.10) + 0.60 * basic + 0.85 * mixed - 0.75 * clash
        l2 = 1.55 * (net - 0.45) + 0.30 * rel - 0.95 * clash - 0.25 * mixed
        logits = np.vstack([l0, l1, l2]).T / max(float(self.temperature), 0.1)
        logits = logits - logits.max(axis=1, keepdims=True)
        ex = np.exp(logits)
        return ex / ex.sum(axis=1, keepdims=True)

    def fit(self, X: np.ndarray, y: np.ndarray, sample_weight: Optional[np.ndarray] = None):
        y_arr = np.asarray(y, dtype=int)
        self.classes_ = np.array([0, 1, 2], dtype=int)
        X_sym = self._extract_symmetric_view(X)

        self.sym_lr_ = make_pipeline(
            StandardScaler(),
            LogisticRegression(C=0.50, max_iter=1000, random_state=self.random_state),
        )
        self.sym_hgb_ = HistGradientBoostingClassifier(
            max_iter=120,
            learning_rate=0.05,
            max_depth=3,
            min_samples_leaf=12,
            l2_regularization=3.0,
            random_state=self.random_state,
        )
        self.full_rf_ = RandomForestClassifier(
            n_estimators=250,
            max_depth=10,
            min_samples_leaf=2,
            random_state=self.random_state,
            n_jobs=1,
        )
        self.full_et_ = ExtraTreesClassifier(
            n_estimators=250,
            max_depth=12,
            min_samples_leaf=2,
            random_state=self.random_state,
            n_jobs=1,
        )
        self.full_lr_ = make_pipeline(
            StandardScaler(),
            LogisticRegression(C=0.20, max_iter=1000, random_state=self.random_state),
        )

        if sample_weight is not None:
            sw = np.asarray(sample_weight, dtype=np.float64)
            self.sym_lr_.fit(X_sym, y_arr, logisticregression__sample_weight=sw)
            self.sym_hgb_.fit(X_sym, y_arr, sample_weight=sw)
            self.full_rf_.fit(X, y_arr, sample_weight=sw)
            self.full_et_.fit(X, y_arr, sample_weight=sw)
            self.full_lr_.fit(X, y_arr, logisticregression__sample_weight=sw)
        else:
            self.sym_lr_.fit(X_sym, y_arr)
            self.sym_hgb_.fit(X_sym, y_arr)
            self.full_rf_.fit(X, y_arr)
            self.full_et_.fit(X, y_arr)
            self.full_lr_.fit(X, y_arr)
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        X_sym = self._extract_symmetric_view(X)
        w1, w2, w3, w4, w5, w6 = self.weights
        p = (
            w1 * self.sym_lr_.predict_proba(X_sym)
            + w2 * self.sym_hgb_.predict_proba(X_sym)
            + w3 * self.full_rf_.predict_proba(X)
            + w4 * self.full_et_.predict_proba(X)
            + w5 * self.full_lr_.predict_proba(X)
            + w6 * self._calibrated_domain_probs(X)
        )
        p = np.clip(p, 1e-8, 1.0)
        return p / p.sum(axis=1, keepdims=True)

    def predict(self, X: np.ndarray) -> np.ndarray:
        probs = self.predict_proba(X)
        return self.classes_[np.argmax(probs, axis=1)]
