"""One deterministic, source-neutral score for caller-supplied products.

Supports two recommendation engines via Feature Flag:
- Heuristic Baseline (default): Rule-based scoring with preference weights.
- AI 3.5 Hybrid: existing Random Forest suitability, content preferences and
  read-only CSV embedding similarity. No training is performed at inference time.
"""
import json
import logging
import os
from pathlib import Path
import re
import unicodedata
from typing import Optional, Dict, Any, List

from app.schemas.recommendation import RecommendationRequest
from experiments.recommendation_v1.product_sources import UnifiedProduct, merge_products

logger = logging.getLogger(__name__)

RULES = json.loads((Path(__file__).resolve().parents[2] / 'experiments/recommendation_v1/rules.json').read_text(encoding='utf-8'))
POLICY = json.loads((Path(__file__).resolve().parents[2] / 'experiments/ai_stylist_v2/policy.json').read_text(encoding='utf-8'))
WEIGHTS = {**RULES['preference_weights'], 'styles': 2, 'occasions': 2}
FIELDS = {'product_types': 'product_type_name', 'colours': 'colour_group_name',
          'patterns': 'graphical_appearance_name', 'styles': 'styles', 'occasions': 'occasions'}

CUE_VI_MAP = {
    'v_neck': 'cổ chữ V thanh thoát',
    'deep_v': 'cổ chữ V xẻ sâu kéo dài cổ',
    'wrap_neck': 'vạt đắp chéo tôn dáng',
    'a_line': 'phom xòe chữ A cân bằng tỷ lệ',
    'a_line_flared': 'phom xòe chữ A cân bằng tỷ lệ',
    'high_waist': 'cạp cao hack chân thon',
    'low_rise': 'cạp trễ ngang hông',
    'wrapover': 'vạt chéo tôn eo',
    'wrap_cinched': 'chiết eo ôm gọn',
    'peplum': 'chiết eo xòe hông peplum',
    'fit_flare': 'ôm ngực xòe thân dưới',
    'wide_leg': 'ống rộng suông rủ cân bằng hông',
    'wide_palazzo_leg': 'ống rộng suông rủ cân bằng tỷ lệ',
    'straight_tailored_leg': 'ống đứng suông thẳng thanh lịch',
    'bootcut_flare': 'ống loe nhẹ cân đối chân',
    'flare_pants': 'ống loe nhẹ',
    'skinny_tight_leg': 'ống ôm sát chân',
    'pencil_slim_skirt': 'chân váy bút chì ôm gọn',
    'slit': 'chi tiết xẻ tà thanh thoát',
    'ruched': 'xếp ly che bụng',
    'ruched_draped': 'xếp nhún rủ khéo che vòng eo',
    'cinched_waist': 'chiết eo thắt gọn',
    'belted': 'thắt lưng tạo điểm nhấn tỷ lệ',
    'belted_tie': 'đai thắt eo tạo điểm nhấn tỷ lệ',
    'empire_waist': 'chiết chân ngực cao thanh thoát',
    'elastic_smocked': 'bo chun eo co giãn',
    'straight_cut': 'phom suông thẳng',
    'boxy_shapeless': 'phom rộng suông thoải mái',
    'cropped_midriff': 'dáng lửng croptop ngang eo',
    'drop_waist': 'thiết kế hạ eo',
    'bodycon_tight': 'phom ôm sát tôn đường cong',
    'pleated': 'xếp ly duyên dáng',
    'hip_pleats_ruffles_pockets': 'chi tiết xếp ly / bèo nhấn hông',
    'square_neck': 'cổ vuông mở rộng vai',
    'sweetheart': 'cổ tim tôn vòng một',
    'boat_off_shoulder': 'cổ thuyền / trễ vai mở ngang vai',
    'halter': 'cổ yếm thanh mảnh',
    'high_turtleneck': 'cổ cao / cổ lọ kín đáo',
    'collar_shirt': 'cổ sơ mi chỉn chu',
    'round_crew': 'cổ tròn cơ bản',
    'puff_balloon_sleeve': 'tay bồng tạo điểm nhấn vai',
    'structured_shoulder_pad': 'cầu vai cấu trúc đứng phom',
    'dropped_raglan': 'vai trễ mềm mại',
    'sleeveless_strappy': 'thiết kế sát nách / hai dây gọn nhẹ',
    'flutter_bell_sleeve': 'tay cánh tiên / tay loe mềm mại',
    'long_fitted_sleeve': 'tay dài thanh lịch',
    'midi_maxi_vertical': 'dáng dài midi/maxi tạo trục dọc',
    'mini_short': 'dáng ngắn khoe đôi chân',
    'vertical_stripe_elongating': 'kẻ sọc dọc kéo dài vóc dáng',
    'horizontal_stripe_widening': 'kẻ sọc ngang tạo độ rộng',
    'soft_drape_fluid': 'chất liệu mềm rủ uyển chuyển',
    'stiff_chunky_knit': 'chất liệu dày đứng phom',
    'dark_slimming_tone': 'tông màu trầm thon gọn',
    'shiny_satin_fabric': 'bề mặt lụa satin bắt sáng',
}

SHAPE_VI_MAP = {
    'apple': 'Quả Táo',
    'pear': 'Quả Lê',
    'hourglass': 'Đồng Hồ Cát',
    'rectangle': 'Chữ Nhật',
    'inverted_triangle': 'Tam Giác Ngược',
    'unknown': 'Chưa xác định'
}

BABY_CHILDREN_KEYWORDS = (
    'baby/children',
    'children',
    'baby',
    'kids',
    'toddler',
    'infant',
    'newborn',
    'trẻ em',
    'sơ sinh',
    'bé trai',
    'bé gái',
    'cho bé',
)


def normalized(value):
    return unicodedata.normalize('NFKC', value or '').strip().casefold()


def words(value):
    return ' '.join(re.sub(r'[^\w]+', ' ', normalized(value)).split())


def contains(description, keyword):
    return bool(words(keyword)) and f' {words(keyword)} ' in f' {words(description)} '


def _is_adult_product(product: UnifiedProduct) -> bool:
    """Return True only for adult products; strictly filter out Baby/Children items."""
    attrs = product.attributes or {}
    if normalized(attrs.get('index_group_name')) == 'baby/children':
        return False
    if normalized(product.category) == 'baby/children':
        return False

    if product.source == 'csv':
        try:
            from app.services.catalog_hybrid import get_catalog, ADULT_GARMENT_GROUPS, EXCLUDED_AUDIENCE_GROUPS
            catalog = get_catalog()
            idx = catalog.lookup.get(product.product_id)
            if idx is not None:
                row = catalog.rows[idx]
                if row.get('index_group_name') in EXCLUDED_AUDIENCE_GROUPS:
                    return False
                if row.get('product_group_name') not in ADULT_GARMENT_GROUPS:
                    return False
        except Exception:
            pass

    text_fields = (
        product.category or '',
        product.name or '',
        str(attrs.get('product_type_name') or ''),
        str(attrs.get('detail_desc') or ''),
    )
    combined = ' '.join(text_fields)
    for kw in BABY_CHILDREN_KEYWORDS:
        if contains(combined, kw):
            return False
    return True


def is_ml_recommendation_enabled(engine_override: Optional[str] = None) -> bool:
    """
    Determines whether AI 3.5 ML Recommendation is enabled.
    Priority:
    1. Explicit engine override from request (query param 'engine' or header 'X-Recommendation-Engine')
    2. Environment variable 'FEATURE_RECOMMENDATION_ML' ('true'/'false') or 'RECOMMENDATION_ENGINE' ('ml'/'heuristic')
    3. Default: False (Heuristic mode)
    """
    if engine_override:
        ov = engine_override.strip().lower()
        if ov in ("ml", "random_forest", "ai_35", "rf", "true", "1"):
            return True
        if ov in ("heuristic", "rule", "rules", "false", "0"):
            return False

    env_flag = os.getenv("FEATURE_RECOMMENDATION_ML", "").strip().lower()
    if env_flag in ("true", "1", "yes", "on"):
        return True
    if env_flag in ("false", "0", "no", "off"):
        return False

    env_engine = os.getenv("RECOMMENDATION_ENGINE", "").strip().lower()
    if env_engine in ("ml", "random_forest", "ai_35", "rf"):
        return True

    return False


_SYNONYM_GROUPS: Dict[str, List[set[str]]] = {
    'product_types': [
        {'dress', 'váy', 'đầm', 'váy / đầm', 'đầm xòe', 'đầm suông'},
        {'trousers', 'pants', 'quần', 'quần dài', 'quần tây', 'quần ống rộng', 'quần jeans', 'jeans'},
        {'skirt', 'chân váy'},
        {'blouse', 'áo kiểu', 'áo blouse'},
        {'shirt', 'áo sơ mi', 'sơ mi'},
        {'t-shirt', 'tee', 'áo thun', 'áo phông'},
        {'top', 'vest top', 'áo hai dây', 'áo croptop'},
        {'sweater', 'cardigan', 'áo len', 'áo dệt kim'},
        {'blazer', 'jacket', 'coat', 'áo khoác', 'áo vest'},
        {'shorts', 'quần short', 'quần đùi'},
        {'jumpsuit', 'jumpsuit/playsuit', 'đồ bay'},
    ],
    'colours': [
        {'black', 'đen'},
        {'white', 'off white', 'trắng', 'trắng kem'},
        {'beige', 'light beige', 'cream', 'be', 'kem', 'vàng kem', 'nâu nhạt'},
        {'blue', 'dark blue', 'light blue', 'navy', 'xanh', 'xanh dương', 'xanh navy', 'xanh lam', 'xanh bò', 'xanh coban'},
        {'red', 'dark red', 'burgundy', 'đỏ', 'đỏ đô', 'đỏ rượu'},
        {'pink', 'light pink', 'hồng', 'hồng phấn', 'hồng pastel'},
        {'green', 'dark green', 'olive', 'khaki green', 'xanh lá', 'xanh rêu', 'xanh olive'},
        {'yellow', 'light yellow', 'vàng'},
        {'brown', 'dark brown', 'nâu'},
        {'grey', 'gray', 'light grey', 'dark grey', 'xám', 'ghi'},
        {'purple', 'lilac', 'tím'},
        {'orange', 'light orange', 'cam'},
    ],
    'patterns': [
        {'solid', 'plain', 'trơn', 'màu trơn'},
        {'stripe', 'striped', 'kẻ sọc', 'sọc'},
        {'check', 'checked', 'plaid', 'gingham', 'kẻ caro', 'caro'},
        {'all over pattern', 'floral', 'flower', 'hoa', 'hoa nhí', 'họa tiết'},
        {'dot', 'polka dot', 'chấm bi'},
        {'denim', 'bò', 'jean', 'mài nhẹ'},
    ],
    'styles': [
        {'classic', 'elegant', 'sophisticated', 'timeless', 'thanh lịch', 'sang trọng', 'cổ điển', 'quý phái'},
        {'smart casual', 'office', 'workwear', 'business', 'tailored', 'công sở', 'lịch sự', 'nhã nhặn'},
        {'minimalist', 'minimal', 'basic', 'clean', 'simple', 'tối giản', 'đơn giản', 'cơ bản'},
        {'feminine', 'romantic', 'sweet', 'graceful', 'nữ tính', 'tiểu thư', 'dịu dàng', 'bánh bèo', 'nàng thơ'},
        {'streetwear', 'edgy', 'urban', 'oversized', 'cá tính', 'đường phố', 'bụi bặm'},
        {'sporty', 'athletic', 'active', 'activewear', 'thể thao', 'năng động', 'khỏe khoắn'},
        {'vintage', 'retro', 'boho', 'nostalgic', 'hoài cổ', 'cổ điển'},
        {'casual', 'everyday', 'youthful', 'năng động', 'trẻ trung', 'hằng ngày', 'thoải mái', 'dạo phố'},
    ],
    'occasions': [
        {'đi làm', 'công sở', 'họp', 'văn phòng', 'work', 'office', 'business', 'workplace'},
        {'đi chơi', 'dạo phố', 'hằng ngày', 'cuối tuần', 'cà phê', 'casual', 'everyday', 'weekend', 'street', 'daily'},
        {'sự kiện', 'dự tiệc', 'tiệc', 'tiệc tối', 'cưới', 'party', 'event', 'evening', 'formal', 'wedding', 'cocktail'},
        {'hẹn hò', 'lãng mạn', 'kỷ niệm', 'date', 'dating', 'romantic', 'dinner'},
        {'du lịch', 'đi biển', 'nghỉ dưỡng', 'dã ngoại', 'travel', 'vacation', 'holiday', 'beach', 'resort'},
    ],
}

_FAKE_IMAGE_HOSTS = (
    'placeholder.com',
    'via.placeholder.com',
    'dummyimage.com',
    'placehold.co',
    'fakeimg.pl',
)

_EXAMPLE_IMAGE_HOSTS = (
    'example.com',
    'example.org',
    'example.net',
)


def _expand_synonyms(dimension: str, raw_values: List[Any]) -> set[str]:
    base = {normalized(str(v)) for v in raw_values if v}
    if not base:
        return set()
    expanded = set(base)
    for group in _SYNONYM_GROUPS.get(dimension, ()):
        if base & group:
            expanded |= group
    return expanded


def _has_valid_image_url(product: UnifiedProduct, strict_no_example: bool = False) -> bool:
    """Verify product has a real, non-placeholder image_url; for H&M items verify local file exists."""
    url = str(product.image_url or '').strip()
    if not url:
        return False
    from urllib.parse import urlparse
    parsed = urlparse(url)
    is_allowed_relative = (
        not parsed.scheme
        and not parsed.netloc
        and '..' not in parsed.path
        and (parsed.path.startswith('/v1/hm-images/') or parsed.path.startswith('/uploads/'))
    )
    if not is_allowed_relative:
        if parsed.scheme not in ('http', 'https') or not parsed.hostname:
            return False
        host = parsed.hostname.lower()
        if (
            host.endswith('.invalid')
            or host.endswith('.test')
            or host in _FAKE_IMAGE_HOSTS
            or any(host.endswith('.' + fh) for fh in _FAKE_IMAGE_HOSTS)
        ):
            return False
        if strict_no_example and (
            host in _EXAMPLE_IMAGE_HOSTS
            or host.endswith('.example')
            or any(host.endswith('.' + eh) for eh in _EXAMPLE_IMAGE_HOSTS)
        ):
            return False
    if product.source == 'csv' or '/v1/hm-images/' in url:
        from app.services.catalog_hybrid import resolve_hm_image_path
        article_id = product.product_id
        if '/v1/hm-images/' in url:
            tail = url.split('/v1/hm-images/', 1)[1].split('?', 1)[0]
            if tail.endswith('.jpg'):
                article_id = tail[:-4]
        if resolve_hm_image_path(article_id) is None:
            return False
    return True


_COLOR_SUFFIX_RE = re.compile(
    r'(?:\s*[-–/|]\s*|\s*\()(?:black|white|off[- ]?white|beige|light beige|cream|navy|dark blue|light blue|blue|red|dark red|burgundy|pink|light pink|green|dark green|olive|khaki|yellow|brown|grey|gray|purple|lilac|orange|đen|trắng|trắng kem|be|kem|xanh(?:\s+navy|\s+dương|\s+lá|\s+bò|\s+rêu)?|đỏ(?:\s+đô)?|hồng(?:\s+phấn)?|vàng|nâu|xám|ghi|tím|cam)\)?\s*$',
    re.IGNORECASE,
)


def _canonical_garment_family_name(raw_name: Any) -> str:
    s = normalized(str(raw_name or ''))
    if not s:
        return ''
    s = _COLOR_SUFFIX_RE.sub('', s).strip()
    return words(s)


def _macro_garment_category(p: Dict[str, Any]) -> str:
    attrs = p.get('attributes') or {}
    ptype = normalized(str(attrs.get('product_type_name') or ''))
    cat = normalized(str(p.get('category') or ''))
    name = normalized(str(p.get('name') or ''))
    probe = f'{ptype} {cat} {name}'
    if any(k in probe for k in ('skirt', 'chân váy', 'trousers', 'pants', 'jeans', 'shorts', 'culottes', 'leggings', 'garment lower body')) or (
        'quần' in probe and 'áo' not in ptype
    ):
        return 'Lower'
    if any(k in probe for k in ('dress', 'jumpsuit', 'playsuit', 'đầm', 'váy liền', 'đồ bay', 'garment full body')) or (
        'váy' in probe and 'chân váy' not in probe
    ):
        return 'Dress'
    if any(k in probe for k in ('top', 'blouse', 'shirt', 't-shirt', 'tee', 'sweater', 'cardigan', 'blazer', 'jacket', 'coat', 'hoodie', 'vest', 'áo', 'garment upper body')):
        return 'Upper'
    return 'Other'


def _parse_scorer_version_float(raw_ver: Any) -> float:
    s = str(raw_ver or '1.0').strip().lower().lstrip('v')
    parts = [pt for pt in re.split(r'[^0-9]+', s) if pt]
    if not parts:
        return 1.0
    if len(parts) == 1:
        return float(parts[0])
    return float(f'{parts[0]}.{parts[1]}')


def _select_top_n_deduplicated(
    items: List[Dict[str, Any]], strict_dedup: bool = False, top_n: int = 3
) -> List[Dict[str, Any]]:
    is_ml_mode = any(p.get('suitability_score') is not None for p in items)
    unique_keys = {str(p.get('product_key') or '') for p in items}
    distinct_sigs = {
        (_canonical_garment_family_name(p.get('name')), normalized((p.get('attributes') or {}).get('product_type_name') or p.get('category')))
        for p in items
        if _canonical_garment_family_name(p.get('name'))
    }
    enforce_sig_dedup = strict_dedup or (is_ml_mode and len(distinct_sigs) >= min(3, len(unique_keys)))

    deduped_pool: List[Dict[str, Any]] = []
    seen_keys: set[str] = set()
    seen_hm_families: set[str] = set()
    seen_images: set[str] = set()
    seen_signatures: set[tuple[str, str]] = set()

    for p in items:
        pkey = str(p.get('product_key') or '')
        if pkey in seen_keys:
            continue
        pid = str(p.get('product_id') or '').strip()
        hm_family = pid[:7] if (p.get('source') == 'csv' or (len(pid) == 10 and pid.isdigit())) and len(pid) >= 7 else ''
        if hm_family and hm_family in seen_hm_families:
            continue
        img = str(p.get('image_url') or '').strip()
        if strict_dedup and img and img in seen_images:
            continue
        attrs = p.get('attributes') or {}
        sig = (_canonical_garment_family_name(p.get('name')), normalized(attrs.get('product_type_name') or p.get('category')))
        if enforce_sig_dedup and sig[0] and sig in seen_signatures:
            continue
        seen_keys.add(pkey)
        if hm_family:
            seen_hm_families.add(hm_family)
        if img:
            seen_images.add(img)
        if sig[0]:
            seen_signatures.add(sig)
        deduped_pool.append(p)

    # In ML mode, when there are more candidates than requested and multiple items tie at the exact same rounded score,
    # prefer distinct canonical macro garment categories (Dress / Upper / Lower) without ever
    # violating monotonic suitability_score / hybrid score ordering.
    if is_ml_mode and len(deduped_pool) > top_n:
        chosen: List[Dict[str, Any]] = []
        seen_macro_cats: set[str] = set()
        idx = 0
        n_pool = len(deduped_pool)
        while idx < n_pool and len(chosen) < top_n:
            head = deduped_pool[idx]
            head_tier = (
                0 if head.get('image_url') else 1,
                round(float(head['score']), 4),
                round(float(head.get('suitability_score') or 0.0), 4),
            )
            bucket: List[Dict[str, Any]] = []
            while idx < n_pool:
                cur = deduped_pool[idx]
                cur_tier = (
                    0 if cur.get('image_url') else 1,
                    round(float(cur['score']), 4),
                    round(float(cur.get('suitability_score') or 0.0), 4),
                )
                if cur_tier != head_tier:
                    break
                bucket.append(cur)
                idx += 1

            picked_in_bucket: List[int] = []
            for b_i, cand in enumerate(bucket):
                mcat = _macro_garment_category(cand)
                if mcat not in seen_macro_cats:
                    seen_macro_cats.add(mcat)
                    picked_in_bucket.append(b_i)
                    chosen.append(dict(cand, rank=len(chosen) + 1))
                    if len(chosen) == top_n:
                        break
            if len(chosen) < top_n:
                picked_set = set(picked_in_bucket)
                for b_i, cand in enumerate(bucket):
                    if b_i not in picked_set:
                        seen_macro_cats.add(_macro_garment_category(cand))
                        chosen.append(dict(cand, rank=len(chosen) + 1))
                        if len(chosen) == top_n:
                            break
        return chosen

    return [dict(p, rank=i + 1) for i, p in enumerate(deduped_pool[:top_n])]


def _evaluate_preferences(attrs: Dict[str, Any], prefs: Dict[str, Any], product_name: str = '') -> tuple[float, list[str]]:
    points, reasons = 0.0, []
    try:
        from feature_pipeline import bridge_vietnamese_to_english_desc, _keyword_phrase_candidates
    except Exception:
        bridge_vietnamese_to_english_desc = None
        _keyword_phrase_candidates = None

    for dimension, desired in prefs.items():
        if not desired:
            continue
        actual = attrs.get(FIELDS.get(dimension, 'detail_desc'))
        if dimension == 'keywords':
            hit = any(contains(actual, value) for value in desired)
            if not hit and bridge_vietnamese_to_english_desc is not None:
                bridged_actual = bridge_vietnamese_to_english_desc(str(actual or ''), str(product_name or ''))
                hit = any(contains(bridged_actual, value) for value in desired)
                if not hit and _keyword_phrase_candidates is not None:
                    hit = any(
                        any(contains(bridged_actual, cand) for cand in _keyword_phrase_candidates(str(value)))
                        for value in desired
                    )
        else:
            values = actual if isinstance(actual, list) else [actual]
            desired_set = _expand_synonyms(dimension, desired)
            actual_set = _expand_synonyms(dimension, [v for v in values if v])
            hit = bool(desired_set & actual_set)
        if hit:
            points += WEIGHTS[dimension]
            reasons.append('Khớp sở thích ' + dimension + '.')
    return points, reasons


def _recommend_ml(
    eligible_products: List[UnifiedProduct],
    shape: str,
    origin: str,
    request: RecommendationRequest,
    analysis: Optional[Dict[str, Any]],
    warnings: List[str]
) -> Dict[str, Any]:
    from app.services.recommendation_scorer import get_recommendation_scorer

    scorer = get_recommendation_scorer()
    prefs = request.preferences.model_dump()
    max_pref_possible = sum(WEIGHTS[k] for k, v in prefs.items() if v)
    items = []
    from app.services.catalog_hybrid import embedding_scores
    similarities = embedding_scores(eligible_products, request.preferences)

    min_conf_threshold = float(RULES.get('minimum_predicted_confidence_for_shape_bonus', 0.6))
    analysis_conf = analysis.get('confidence') if analysis else None
    reliability_level = (analysis.get('reliability_level') or 'low') if analysis else 'high'
    is_low_confidence = (
        shape != 'unknown'
        and analysis is not None
        and (
            reliability_level == 'low'
            or (analysis_conf is not None and float(analysis_conf) < min_conf_threshold)
        )
    )
    if is_low_confidence:
        rel_mult = float(POLICY['reliability_budget_multipliers'].get(reliability_level, 0.25))
        conf_val = float(analysis_conf) if analysis_conf is not None else 0.35
        shape_weight_factor = round(min(1.0, max(0.15, (rel_mult * conf_val) / max(min_conf_threshold, 0.1))), 4)
    else:
        shape_weight_factor = 1.0

    has_csv = any(p.source == 'csv' for p in eligible_products)
    has_non_csv = any(p.source != 'csv' for p in eligible_products)

    for product in eligible_products:
        attrs = product.attributes or {}
        prod_dict = {
            "product_id": product.product_id,
            "product_name": product.name,
            "product_type": attrs.get("product_type_name") or product.category or "",
            "detail_desc": attrs.get("detail_desc") or product.name or "",
            "colour": attrs.get("colour_group_name") or "",
            "pattern": attrs.get("graphical_appearance_name") or "",
            "styles": attrs.get("styles") or [],
            "occasions": attrs.get("occasions") or [],
            "attributes": attrs,
            "preferences": prefs,
        }

        scored = scorer.score_single_product(prod_dict, shape, preferences=prefs)
        base_raw_suit_score = scored["suitability_score"]
        raw_suit_score = base_raw_suit_score
        pred_lbl = scored["predicted_label"]
        probs = scored["probabilities"]
        active_cues = scored.get("active_silhouette_cues", [])
        is_unknown = scored.get("is_unknown_shape", False)
        is_limited = scored.get("is_metadata_limited", False)

        # Fair cross-source normalization: bridge TF-IDF English-prose density gap for non-CSV
        # products proportionally to remaining headroom (1.0 - raw_suit_score) without any 0.92 cap.
        if has_csv and has_non_csv and product.source != 'csv' and not is_unknown and shape != 'unknown' and pred_lbl == 2 and active_cues:
            cue_count = min(len(active_cues), 4)
            headroom = max(0.0, 1.0 - base_raw_suit_score)
            cue_bridge = min(0.04 * cue_count, 0.90 * headroom)
            raw_suit_score = round(min(1.0, base_raw_suit_score + cue_bridge), 4)

        suit_score = (
            0.5 + (raw_suit_score - 0.5) * shape_weight_factor
            if is_low_confidence
            else raw_suit_score
        )

        pref_points, pref_reasons = _evaluate_preferences(attrs, prefs, product_name=product.name)

        # Build transparent natural Vietnamese explanation
        if is_unknown or shape == 'unknown':
            head_reason = "Chưa xác định dáng người. AI 3.5 xếp hạng dựa trên thông tin sản phẩm và sở thích người dùng."
        elif is_low_confidence:
            conf_pct = f"{float(analysis_conf) * 100:.0f}%" if analysis_conf is not None else "thấp"
            head_reason = (
                f"Độ tin cậy nhận diện dáng {SHAPE_VI_MAP.get(shape, shape)} ở mức thấp ({conf_pct}) — "
                f"AI giảm trọng số dáng người và ưu tiên phom dáng linh hoạt/sở thích (độ phù hợp điều chỉnh {suit_score * 100:.1f}%)."
            )
        elif pred_lbl == 2:
            head_reason = f"AI 3.5 đánh giá: Tôn dáng {SHAPE_VI_MAP.get(shape, shape)} (độ phù hợp {suit_score * 100:.1f}%)."
        elif pred_lbl == 1:
            head_reason = f"AI 3.5 đánh giá: Phù hợp vừa vặn với dáng {SHAPE_VI_MAP.get(shape, shape)} (độ phù hợp {suit_score * 100:.1f}%)."
        else:
            head_reason = f"AI 3.5 cảnh báo: Ít phù hợp cho dáng {SHAPE_VI_MAP.get(shape, shape)} (độ phù hợp {suit_score * 100:.1f}%)."

        cue_desc = ""
        if active_cues:
            cue_vi_list = [CUE_VI_MAP.get(c, c) for c in active_cues[:3]]
            cue_desc = f"Đặc trưng phom dáng: {', '.join(cue_vi_list)}."

        meta_desc = "Thông tin chi tiết phom dáng còn hạn chế." if is_limited else ""
        pref_desc = " ".join(pref_reasons)

        full_reason = " ".join(part for part in [head_reason, cue_desc, meta_desc, pref_desc] if part).strip()
        if not full_reason:
            full_reason = "Sản phẩm được xếp hạng theo mô hình AI 3.5 Random Forest."

        score_breakdown = {
            "ml_suitability_score": round(suit_score, 4),
            "raw_ml_suitability_score": round(raw_suit_score, 4),
            "base_ml_suitability_score": round(base_raw_suit_score, 4),
            "shape_weight_factor": shape_weight_factor,
            "p_flattering": round(probs.get("p_flattering_2", 0.0), 4),
            "p_neutral": round(probs.get("p_neutral_1", 0.0), 4),
            "p_unflattering": round(probs.get("p_unflattering_0", 0.0), 4),
            "preference_points": float(pref_points),
            "preference_match_count": int(scored.get("preference_match_count", 0)),
            "feature_count": int(scored.get("feature_count", 230)),
            "scorer_version": _parse_scorer_version_float(scorer.metadata.get("version", "1.0.0")),
        }

        # Scaled score in 0-100 range for display compatibility
        scaled_score = round(suit_score * 100, 2)
        if product.source == 'csv':
            similarity = similarities.get(product.product_id, 0.0)
        elif similarities and max_pref_possible > 0:
            similarity = round(min(1.0, pref_points / max_pref_possible), 4)
        else:
            similarity = 0.0
        embedding_weight = 0.4 if (has_csv and has_non_csv) else 10.0
        embedding_points = round(max(0.0, similarity) * embedding_weight, 4)
        effective_pref = min(pref_points, 12) if (has_csv and has_non_csv) else min(pref_points, 5)
        fallback_pref_boost = (1.0 - shape_weight_factor) * effective_pref * 2.0 if is_low_confidence else 0.0
        scaled_score = round(0.85 * scaled_score + effective_pref + fallback_pref_boost + embedding_points, 4)
        score_breakdown['embedding_similarity'] = similarity
        score_breakdown['embedding_points'] = embedding_points
        score_breakdown['hybrid_score'] = scaled_score

        data = product.to_dict()
        data.pop('namespaced_id', None)
        data.pop('purchaseable', None)

        item = dict(
            data,
            product_key=product.namespaced_id,
            score=scaled_score,
            suitability_score=round(suit_score, 4),
            reason=full_reason,
            score_breakdown=score_breakdown
        )
        items.append(item)

    # Prioritize products with verified image_url first, then ML hybrid score, preferences, product_id, product_key
    items.sort(key=lambda p: (
        0 if p.get('image_url') else 1,
        -p['score'],
        -p['score_breakdown']['preference_points'],
        p['product_id'],
        p['product_key']
    ))

    chosen = _select_top_n_deduplicated(
        items,
        strict_dedup=any(p.source == 'csv' for p in eligible_products),
        top_n=request.top_n,
    )

    ml_warnings = list(warnings)
    ml_warnings.append('ml_model_random_forest_v1_active')
    ml_warnings.append('csv_embedding_content_similarity_active' if similarities else 'no_matching_embeddings_for_sql_products')
    if shape == 'unknown':
        ml_warnings.append('body_shape_unknown_neutral_scoring_applied')
    elif is_low_confidence:
        ml_warnings.append('low_body_shape_confidence_attenuated_weighting')

    return dict(
        api_version='1.0',
        engine_version='recommendation_3.5_ml_rf_v1',
        status='ok' if len(chosen) == request.top_n else 'insufficient_matches',
        requested_count=request.top_n,
        returned_count=len(chosen),
        eligible_count=len(items),
        warnings=ml_warnings,
        catalog_status=request.catalog_status,
        body_shape=shape,
        body_shape_source=origin,
        shape_verified=bool(analysis.get('shape_verified', False)) if analysis else False,
        score_is_probability=False,
        analysis=analysis,
        items=chosen
    )


def _recommend_heuristic(
    eligible_products: List[UnifiedProduct],
    shape: str,
    origin: str,
    request: RecommendationRequest,
    analysis: Optional[Dict[str, Any]],
    warnings: List[str]
) -> Dict[str, Any]:
    budget = RULES['shape_budget_user_selected'] if origin == 'user_selected' else 0.
    if origin in ('predicted', 'measurements', 'hybrid'):
        multiplier = POLICY['reliability_budget_multipliers'].get(analysis.get('reliability_level', 'low'), 0.5) if analysis else 0.5
        conf = analysis.get('confidence') or 0.8 if analysis else 0.8
        budget = RULES['shape_budget_predicted_max'] * multiplier * conf
        min_conf_threshold = float(RULES.get('minimum_predicted_confidence_for_shape_bonus', 0.6))
        if analysis and (analysis.get('reliability_level') == 'low' or (analysis.get('confidence') is not None and float(analysis.get('confidence')) < min_conf_threshold)):
            warnings.append('low_body_shape_confidence_attenuated_weighting')

    shape_rules = RULES['shape_rules'].get(shape, [])
    total_rule_weight = sum(r['weight'] for r in shape_rules) or 1
    prefs = request.preferences.model_dump()
    max_points = sum(WEIGHTS[k] for k, v in prefs.items() if v)
    if not max_points:
        warnings.append('no_preferences_id_tiebreak_not_popularity')

    items = []
    for product in eligible_products:
        attrs = product.attributes or {}
        points, reasons = _evaluate_preferences(attrs, prefs)

        matched = [r for r in shape_rules if normalized(attrs.get('product_type_name')) in {normalized(x) for x in r['product_types']}
                   and any(contains(attrs.get('detail_desc'), x) for x in r['keywords'])]
        shape_points = budget * sum(r['weight'] for r in matched) / total_rule_weight
        if shape_points:
            reasons.extend(r['reason_vi'] for r in matched)

        score = round(100 * (points + shape_points) / (sum(WEIGHTS.values()) + RULES['shape_budget_user_selected']), 6)
        if not reasons:
            reasons.append('Chưa có thuộc tính khớp; thứ tự dự phòng theo mã sản phẩm.')

        data = product.to_dict()
        data.pop('namespaced_id', None)
        data.pop('purchaseable', None)

        items.append(dict(
            data,
            product_key=product.namespaced_id,
            score=score,
            suitability_score=None,
            reason=' '.join(reasons),
            score_breakdown={'preference_points': points, 'shape_points': shape_points}
        ))

    items.sort(key=lambda p: (0 if p.get('image_url') else 1, -p['score'], p['product_id'], p['product_key']))
    chosen = _select_top_n_deduplicated(
        items,
        strict_dedup=any(p.source == 'csv' for p in eligible_products),
        top_n=request.top_n,
    )

    heuristic_warnings = ['heuristic_score_not_probability', 'styling_rules_not_verified', 'no_external_embeddings_used'] + warnings

    return dict(
        api_version='1.0',
        engine_version='recommendation_3.5_unified_v1',
        status='ok' if len(chosen) == request.top_n else 'insufficient_matches',
        requested_count=request.top_n,
        returned_count=len(chosen),
        eligible_count=len(items),
        warnings=heuristic_warnings,
        catalog_status=request.catalog_status,
        body_shape=shape,
        body_shape_source=origin,
        shape_verified=bool(analysis.get('shape_verified', False)) if analysis else False,
        score_is_probability=False,
        analysis=analysis,
        items=chosen
    )


def recommend(
    request: RecommendationRequest,
    analysis=None,
    engine_override: Optional[str] = None,
    include_hm_catalog: bool = False,
):
    warnings = []
    from app.services.catalog_hybrid import csv_candidates, resolve_hm_image_url

    products = []
    for p in request.products:
        p_dict = p.model_dump(mode='json')
        if p_dict.get('source') == 'csv' and not p_dict.get('image_url'):
            p_dict['image_url'] = resolve_hm_image_url(p_dict.get('product_id', ''))
        products.append(UnifiedProduct(**p_dict))

    merged = merge_products(products)
    if len(merged) != len(products):
        warnings.append('duplicate_product_keys_first_wins')
    if not merged and request.catalog_status.sql_server in ('ok', 'error') and not request.filters.sources:
        merged, _ = csv_candidates(request.preferences)
        warnings.extend([
            'csv_reference_catalog_no_stock_or_purchase_links',
            'csv_prices_unknown_budget_not_verified',
            'hm_catalog_partial_local_images_100_of_105100',
        ])

    failed = {k for k, v in request.catalog_status.model_dump().items() if v == 'error'}
    warnings.extend(f'{source}_catalog_error' for source in sorted(failed))

    for source in ('sql_server', 'external'):
        if getattr(request.catalog_status, source) == 'not_requested' and any(p.source == source for p in merged):
            warnings.append(f'{source}_products_supplied_despite_not_requested')

    shape = analysis['predicted_shape'] if analysis else request.body_shape
    origin = (analysis.get('body_shape_source', 'predicted') if analysis else 'user_selected') if shape != 'unknown' else 'unknown'
    filters = request.filters

    # Hard filtering based on catalog errors, availability, adult-only policy, image validity, and user filters
    eligible_products = []
    excluded_baby_children = False
    excluded_invalid_image = False
    for product in merged:
        if product.source in failed or product.availability != 'available':
            continue
        if not _is_adult_product(product):
            excluded_baby_children = True
            continue
        if product.image_url and not _has_valid_image_url(product, strict_no_example=include_hm_catalog):
            excluded_invalid_image = True
            continue
        if include_hm_catalog and not _has_valid_image_url(product, strict_no_example=True):
            excluded_invalid_image = True
            continue
        if product.namespaced_id in filters.exclude_product_keys:
            continue
        if filters.sources and product.source not in filters.sources:
            continue
        if filters.categories and normalized(product.category) not in {normalized(x) for x in filters.categories}:
            continue
        if product.source != 'csv' and filters.min_price is not None and (product.price is None or product.price < filters.min_price):
            continue
        if product.source != 'csv' and filters.max_price is not None and (product.price is None or product.price > filters.max_price):
            continue
        eligible_products.append(product)

    if excluded_baby_children:
        warnings.append('baby_children_products_excluded')
    if excluded_invalid_image:
        warnings.append('invalid_or_missing_image_products_excluded')

    # Merge imaged adult H&M CSV reference candidates when hybrid catalog is requested
    # OR when multi-source catalog lacks at least 3 eligible products with valid image_url.
    imaged_eligible = [p for p in eligible_products if _has_valid_image_url(p, strict_no_example=include_hm_catalog)]
    if (
        (include_hm_catalog or len(imaged_eligible) < 3)
        and request.catalog_status.sql_server in ('ok', 'error')
        and (include_hm_catalog or request.catalog_status.external == 'ok')
        and not filters.sources
        and not filters.categories
    ):
        csv_list, _ = csv_candidates(request.preferences)
        existing_keys = {p.namespaced_id for p in eligible_products}
        for cp in csv_list:
            if (
                cp.namespaced_id not in existing_keys
                and cp.namespaced_id not in filters.exclude_product_keys
                and _has_valid_image_url(cp, strict_no_example=True)
            ):
                eligible_products.append(cp)
                existing_keys.add(cp.namespaced_id)
        for w in (
            'csv_reference_catalog_no_stock_or_purchase_links',
            'csv_prices_unknown_budget_not_verified',
            'hm_catalog_partial_local_images_100_of_105100',
        ):
            if w not in warnings:
                warnings.append(w)

    use_ml = is_ml_recommendation_enabled(engine_override)

    if use_ml:
        try:
            return _recommend_ml(eligible_products, shape, origin, request, analysis, warnings)
        except Exception as exc:
            # FEATURE_RECOMMENDATION_ML means callers requested the trained model.
            # Fail visibly instead of silently returning a heuristic result with a
            # misleading engine version. The heuristic engine remains available
            # only when its flag/explicit override is intentionally selected.
            logger.exception("AI 3.5 ML Recommendation failed; heuristic fallback is disabled.")
            raise RuntimeError("AI 3.5 Random Forest inference failed; no heuristic fallback was used.") from exc

    return _recommend_heuristic(eligible_products, shape, origin, request, analysis, warnings)
