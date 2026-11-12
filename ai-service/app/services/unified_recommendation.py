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
    'a_line': 'phom xòe chữ A cân bằng tỷ lệ',
    'high_waist': 'cạp cao hack chân thon',
    'wrapover': 'vạt chéo tôn eo',
    'peplum': 'chiết eo xòe hông peplum',
    'fit_flare': 'ôm ngực xòe thân dưới',
    'wide_leg': 'ống rộng suông rủ cân bằng hông',
    'flare_pants': 'ống loe nhẹ',
    'slit': 'chi tiết xẻ tà thanh thoát',
    'ruched': 'xếp ly che bụng',
    'cinched_waist': 'chiết eo thắt gọn',
    'belted': 'thắt lưng tạo điểm nhấn tỷ lệ',
    'straight_cut': 'phom suông thẳng',
    'pleated': 'xếp ly duyên dáng',
    'square_neck': 'cổ vuông mở rộng vai'
}

SHAPE_VI_MAP = {
    'apple': 'Quả Táo',
    'pear': 'Quả Lê',
    'hourglass': 'Đồng Hồ Cát',
    'rectangle': 'Chữ Nhật',
    'inverted_triangle': 'Tam Giác Ngược',
    'unknown': 'Chưa xác định'
}


def normalized(value):
    return unicodedata.normalize('NFKC', value or '').strip().casefold()


def words(value):
    return ' '.join(re.sub(r'[^\w]+', ' ', normalized(value)).split())


def contains(description, keyword):
    return bool(words(keyword)) and f' {words(keyword)} ' in f' {words(description)} '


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


def _evaluate_preferences(attrs: Dict[str, Any], prefs: Dict[str, Any]) -> tuple[float, list[str]]:
    points, reasons = 0.0, []
    for dimension, desired in prefs.items():
        actual = attrs.get(FIELDS.get(dimension, 'detail_desc'))
        if dimension == 'keywords':
            hit = any(contains(actual, value) for value in desired)
        else:
            values = actual if isinstance(actual, list) else [actual]
            hit = bool({normalized(v) for v in desired} & {normalized(v) for v in values if v})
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
    items = []
    from app.services.catalog_hybrid import embedding_scores
    similarities = embedding_scores(eligible_products, request.preferences)

    for product in eligible_products:
        attrs = product.attributes or {}
        prod_dict = {
            "product_id": product.product_id,
            "product_name": product.name,
            "product_type": attrs.get("product_type_name") or product.category or "",
            "detail_desc": attrs.get("detail_desc") or product.name or "",
            "colour": attrs.get("colour_group_name") or "",
            "pattern": attrs.get("graphical_appearance_name") or "",
            "attributes": attrs
        }

        scored = scorer.score_single_product(prod_dict, shape)
        suit_score = scored["suitability_score"]
        pred_lbl = scored["predicted_label"]
        probs = scored["probabilities"]
        active_cues = scored.get("active_silhouette_cues", [])
        is_unknown = scored.get("is_unknown_shape", False)
        is_limited = scored.get("is_metadata_limited", False)

        pref_points, pref_reasons = _evaluate_preferences(attrs, prefs)

        # Build transparent natural Vietnamese explanation
        if is_unknown or shape == 'unknown':
            head_reason = "Chưa xác định dáng người. AI 3.5 xếp hạng dựa trên thông tin sản phẩm và sở thích người dùng."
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
            "p_flattering": round(probs.get("p_flattering_2", 0.0), 4),
            "p_neutral": round(probs.get("p_neutral_1", 0.0), 4),
            "p_unflattering": round(probs.get("p_unflattering_0", 0.0), 4),
            "preference_points": float(pref_points)
        }

        # Scaled score in 0-100 range for display compatibility
        scaled_score = round(suit_score * 100, 2)
        similarity = similarities.get(product.product_id, 0.0) if product.source == 'csv' else 0.0
        embedding_points = max(0.0, similarity) * 10
        scaled_score = round(0.85 * scaled_score + min(pref_points, 5) + embedding_points, 4)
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

    # Primary sort: ML suitability descending, tie-break: preferences points descending, product_id, product_key
    items.sort(key=lambda p: (
        -p['score'],
        -p['score_breakdown']['preference_points'],
        p['product_id'],
        p['product_key']
    ))

    chosen = [dict(p, rank=i + 1) for i, p in enumerate(items[:3])]

    ml_warnings = list(warnings)
    ml_warnings.append('ml_model_random_forest_v1_active')
    ml_warnings.append('csv_embedding_content_similarity_active' if similarities else 'no_matching_embeddings_for_sql_products')
    if shape == 'unknown':
        ml_warnings.append('body_shape_unknown_neutral_scoring_applied')

    return dict(
        api_version='1.0',
        engine_version='recommendation_3.5_ml_rf_v1',
        status='ok' if len(chosen) == 3 else 'insufficient_matches',
        requested_count=3,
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

    items.sort(key=lambda p: (-p['score'], p['product_id'], p['product_key']))
    chosen = [dict(p, rank=i + 1) for i, p in enumerate(items[:3])]

    heuristic_warnings = ['heuristic_score_not_probability', 'styling_rules_not_verified', 'no_external_embeddings_used'] + warnings

    return dict(
        api_version='1.0',
        engine_version='recommendation_3.5_unified_v1',
        status='ok' if len(chosen) == 3 else 'insufficient_matches',
        requested_count=3,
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


def recommend(request: RecommendationRequest, analysis=None, engine_override: Optional[str] = None):
    warnings = []
    products = [UnifiedProduct(**p.model_dump(mode='json')) for p in request.products]
    merged = merge_products(products)
    if len(merged) != len(products):
        warnings.append('duplicate_product_keys_first_wins')
    if not merged and request.catalog_status.sql_server == 'ok' and not request.filters.sources:
        from app.services.catalog_hybrid import csv_candidates
        merged, _ = csv_candidates(request.preferences)
        warnings.extend(['csv_reference_catalog_no_stock_or_purchase_links', 'csv_prices_unknown_budget_not_verified'])

    failed = {k for k, v in request.catalog_status.model_dump().items() if v == 'error'}
    warnings.extend(f'{source}_catalog_error' for source in sorted(failed))

    for source in ('sql_server', 'external'):
        if getattr(request.catalog_status, source) == 'not_requested' and any(p.source == source for p in merged):
            warnings.append(f'{source}_products_supplied_despite_not_requested')

    shape = analysis['predicted_shape'] if analysis else request.body_shape
    origin = (analysis.get('body_shape_source', 'predicted') if analysis else 'user_selected') if shape != 'unknown' else 'unknown'
    filters = request.filters

    # Hard filtering based on catalog errors, availability, and user filters
    eligible_products = []
    for product in merged:
        if product.source in failed or product.availability != 'available':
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
