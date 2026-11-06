"""Explainable preference-first ranking; no training, API or model mutations."""
import math
from pathlib import Path

import numpy as np

from experiments.recommendation_v1.catalog import Catalog, FIELDS, HERE, category, load_json, sha, words

SHAPES = ('apple', 'pear', 'hourglass', 'rectangle', 'inverted_triangle')
DIMENSIONS = ('product_types', 'colours', 'patterns', 'keywords')
ATTRIBUTES = ('product_type_name', 'product_group_name', 'colour_group_name', 'graphical_appearance_name',
              'index_name', 'index_group_name', 'department_name', 'section_name', 'garment_group_name', 'detail_desc')


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


class RecommendationEngine:
    def __init__(self, catalog=None, rules_path=HERE/'rules.json'):
        self.catalog = catalog if catalog is not None else Catalog()
        if self.catalog.lock is None:
            raise ValueError('Ranking requires a checksum-bound catalog mapping lock')
        self.rules_path = Path(rules_path)
        self.rules = load_json(self.rules_path)
        self.rules_sha256 = sha(self.rules_path)
        self._validate_rules()
        c = self.catalog
        scope = self.rules['catalog_scope']
        self.scope = c.category_mask('product_group_name', scope['product_groups'])
        self.scope &= ~c.category_mask('index_group_name', scope['excluded_audiences'])
        self.rule_masks = {}
        for shape, rules in self.rules['shape_rules'].items():
            for rule in rules:
                self.rule_masks[rule['id']] = (c.category_mask('product_type_name', rule['product_types'])
                                               & c.terms_mask(rule['keywords']))

    def _validate_rules(self):
        rules = self.rules
        if set(rules['shape_rules']) != set(SHAPES) or set(rules['preference_weights']) != set(DIMENSIONS):
            raise ValueError('Expected five body shapes and four preference dimensions')
        weights = rules['preference_weights']
        if any(type(w) is not int or w <= 0 for w in weights.values()):
            raise ValueError('Preference weights must be positive integers to preserve preference priority')
        budget_keys = ('similarity_budget', 'shape_budget_user_selected', 'shape_budget_predicted_max')
        if any(not finite_number(rules[k]) or rules[k] < 0 for k in budget_keys):
            raise ValueError('Invalid ranking budgets')
        if rules['similarity_budget']+max(rules['shape_budget_user_selected'], rules['shape_budget_predicted_max']) >= min(weights.values()):
            raise ValueError('Secondary bonuses must not override one unit of explicit preference')
        threshold = rules['minimum_predicted_confidence_for_shape_bonus']
        if not finite_number(threshold) or not 0 <= threshold <= 1:
            raise ValueError('Invalid uncalibrated confidence attenuation threshold')
        identifiers = set()
        vocab = {category(x) for x in self.catalog.vocabularies['product_types']}
        for group in rules['shape_rules'].values():
            for rule in group:
                if rule['id'] in identifiers or not finite_number(rule['weight']) or rule['weight'] <= 0:
                    raise ValueError('Duplicate rule ID or invalid rule weight')
                identifiers.add(rule['id'])
                if not rule['keywords'] or any(not isinstance(t, str) or not words(t) for t in rule['keywords']):
                    raise ValueError('Rules need explicit description keywords')
                if not rule['product_types'] or any(category(t) not in vocab for t in rule['product_types']):
                    raise ValueError('Rule product type absent from source vocabulary')

    def _values(self, dimension, values):
        if not isinstance(values, list) or any(not isinstance(v, str) or not v.strip() for v in values):
            raise ValueError('Expected a list of nonblank strings: '+dimension)
        values = list(dict.fromkeys(values))
        if dimension != 'keywords':
            vocabulary = {category(v) for v in self.catalog.vocabularies[dimension]}
            unknown = [v for v in values if category(v) not in vocabulary]
            if unknown:
                raise ValueError(f'Unknown {dimension}: {unknown}; see vocabulary.json')
        elif any(not words(v) for v in values):
            raise ValueError('Keywords must contain words')
        return values

    def _ids(self, values):
        if not isinstance(values, list) or any(not isinstance(p, str) or p not in self.catalog.lookup for p in values):
            raise ValueError('Product IDs must be exact existing string article_id values, including leading zeros')
        return list(dict.fromkeys(values))

    def _shape_policy(self, request):
        shape = request.get('body_shape', 'unknown')
        source = request.get('body_shape_source', 'predicted')
        confidence = request.get('body_shape_confidence')
        visibility = request.get('body_observability', 'not_assessed')
        if shape not in (*SHAPES, 'unknown') or source not in {'predicted', 'user_selected', 'unknown'}:
            raise ValueError('Unknown body shape/source')
        if visibility not in {'suitable', 'unsuitable', 'uncertain', 'not_assessed'}:
            raise ValueError('Invalid body_observability')
        if confidence is not None and (not finite_number(confidence) or not 0 <= confidence <= 1):
            raise ValueError('Confidence must be finite in [0,1] or null')
        if shape == 'unknown' or source == 'unknown':
            budget, why = 0., 'unknown_shape_preferences_only'
        elif visibility in {'unsuitable', 'uncertain'}:
            budget, why = 0., 'observability_not_sufficient_for_shape_bonus'
        elif source == 'user_selected':
            budget, why = self.rules['shape_budget_user_selected'], 'user_selected_styling_reference'
        elif confidence is None or confidence < self.rules['minimum_predicted_confidence_for_shape_bonus']:
            budget, why = 0., 'missing_or_low_predicted_confidence_preferences_only'
        else:
            budget = self.rules['shape_budget_predicted_max']*confidence
            why = 'small_bonus_from_unverified_prediction_not_proof_of_anatomy'
        return {'body_shape': shape, 'source': source, 'confidence': confidence, 'observability': visibility,
                'effective_budget': float(budget), 'reason': why, 'shape_is_verified': False,
                'confidence_is_calibrated': False}

    def recommend(self, request):
        if not isinstance(request, dict):
            raise ValueError('Request must be a JSON object')
        allowed = {'body_shape', 'body_shape_source', 'body_shape_confidence', 'body_observability',
                   'preferences', 'filters', 'liked_product_ids', 'exclude_product_ids', 'top_k'}
        if set(request)-allowed:
            raise ValueError('Unsupported request fields: '+str(sorted(set(request)-allowed)))
        top_k = request.get('top_k', 10)
        if type(top_k) is not int or not 1 <= top_k <= 100:
            raise ValueError('top_k must be an integer from 1 to 100')
        preferences, filters = request.get('preferences', {}), request.get('filters', {})
        if not isinstance(preferences, dict) or set(preferences)-set(DIMENSIONS):
            raise ValueError('Invalid preference fields')
        filter_fields = set(FIELDS) | {'exclude_'+x for x in FIELDS}
        if not isinstance(filters, dict) or set(filters)-filter_fields:
            raise ValueError('Invalid filter fields')
        preference_values = {k: self._values(k, preferences.get(k, [])) for k in DIMENSIONS}
        liked = self._ids(request.get('liked_product_ids', []))
        excluded = self._ids(request.get('exclude_product_ids', []))
        policy = self._shape_policy(request)
        c, n = self.catalog, len(self.catalog.rows)
        eligible = self.scope.copy()
        for key, values in filters.items():
            exclude = key.startswith('exclude_')
            dimension = key[8:] if exclude else key
            values = self._values(dimension, values)
            if values:
                match = c.category_mask(FIELDS[dimension], values)
                eligible &= ~match if exclude else match
        for p in liked+excluded:
            eligible[c.lookup[p]] = False
        matches = {}
        preference_points = np.zeros(n)
        max_points = 0
        for dimension, values in preference_values.items():
            if not values:
                continue
            matches[dimension] = c.terms_mask(values) if dimension == 'keywords' else c.category_mask(FIELDS[dimension], values)
            weight = self.rules['preference_weights'][dimension]
            preference_points += matches[dimension]*weight
            max_points += weight
        similarity = c.similarities(liked) if liked else None
        similarity_budget = self.rules['similarity_budget'] if liked else 0.
        similarity_points = ((similarity+1)/2)*similarity_budget if liked else np.zeros(n)
        shape_rules = self.rules['shape_rules'].get(policy['body_shape'], []) if policy['effective_budget'] else []
        rule_total = sum(r['weight'] for r in shape_rules)
        shape_strength = np.zeros(n)
        for rule in shape_rules:
            shape_strength += self.rule_masks[rule['id']]*rule['weight']/rule_total
        shape_points = shape_strength*policy['effective_budget']
        raw = preference_points+similarity_points+shape_points
        denominator = max_points+similarity_budget+policy['effective_budget']
        scores = raw/(denominator or 1)*100
        candidates = np.flatnonzero(eligible)
        ordered = candidates[np.lexsort((np.asarray(c.ids, dtype=object)[candidates], -raw[candidates]))]
        chosen, seen = [], set()
        for index in ordered:
            i = int(index)
            family = c.rows[i]['product_code']
            if self.rules['one_result_per_product_code'] and family in seen:
                continue
            seen.add(family)
            chosen.append(i)
            if len(chosen) == top_k:
                break
        warnings = [
            'Điểm xếp hạng theo yêu cầu hiện tại, không phải xác suất phù hợp hay độ chính xác.',
            'Quy tắc dáng người là gợi ý phong cách chủ quan có thể sửa, không phải chuẩn khoa học.',
            'Danh mục H&M lịch sử không xác nhận giá, tồn kho hoặc khả năng mua hiện tại.',
            'Ánh xạ embedding được hỗ trợ bởi code xuất và khóa checksum; chưa tính lại từ ảnh H&M gốc.',
        ]
        if not max_points and not liked:
            warnings.append('Chưa có sở thích hay sản phẩm yêu thích; thứ tự dựa vào quy tắc tham khảo nếu có, sau đó mã sản phẩm. Không có dữ liệu độ phổ biến.')
        if len(chosen) < top_k:
            warnings.append(f'Chỉ có {len(chosen)} sản phẩm sau bộ lọc/loại trùng nhóm; không tự nới bộ lọc để đủ {top_k}.')
        items = []
        for i in chosen:
            row, reasons = c.rows[i], []
            for dimension, mask in matches.items():
                if not mask[i]:
                    continue
                if dimension == 'keywords':
                    hit = [v for v in preference_values[dimension] if ' '+words(v)+' ' in c.descriptions[i]]
                    evidence = {'column': 'detail_desc', 'value': row['detail_desc'], 'matched_keywords': hit}
                    text = 'Mô tả chứa từ khóa bạn thích: '+', '.join(hit)+'.'
                else:
                    column = FIELDS[dimension]
                    evidence = {'column': column, 'value': row[column]}
                    text = 'Khớp sở thích '+dimension+': '+row[column]+'.'
                reasons.append({'code': 'preference_'+dimension, 'text_vi': text, 'evidence': evidence})
            if liked:
                reasons.append({'code': 'liked_embedding_similarity',
                                'text_vi': 'Xếp hạng thêm theo cosine embedding FashionNet với sản phẩm bạn thích; không phải bằng chứng phù hợp dáng.',
                                'evidence': {'liked_product_ids': liked, 'cosine': float(similarity[i]), 'embedding_row': i}})
            for rule in shape_rules:
                if self.rule_masks[rule['id']][i]:
                    reasons.append({'code': 'shape_rule_'+rule['id'], 'text_vi': rule['reason_vi'],
                                    'evidence': {'product_type_name': row['product_type_name'], 'detail_desc': row['detail_desc'],
                                                 'matched_keywords': [v for v in rule['keywords'] if ' '+words(v)+' ' in c.descriptions[i]]}})
            if not reasons:
                reasons.append({'code': 'catalog_fallback', 'text_vi': 'Sản phẩm thật trong phạm vi danh mục; chưa có tín hiệu sở thích khớp để giải thích thêm.',
                                'evidence': {'column': 'article_id', 'value': row['article_id']}})
            items.append({'rank': len(items)+1, 'product_id': row['article_id'], 'product_code': row['product_code'],
                          'name': row['prod_name'], 'catalog_row': i, 'embedding_row': i,
                          'attributes': {k: row.get(k) or None for k in ATTRIBUTES}, 'ranking_score': float(scores[i]),
                          'score_breakdown': {'preference_points': float(preference_points[i]),
                                              'preference_max_points': max_points, 'similarity_points': float(similarity_points[i]),
                                              'shape_points': float(shape_points[i]), 'normalization_denominator': float(denominator or 1)},
                          'reasons': reasons, 'unavailable_fields': ['price', 'image_url', 'stock']})
        return {'version': self.rules['version'], 'rules_sha256': self.rules_sha256,
                'request': request, 'requested_count': top_k, 'returned_count': len(items),
                'eligible_products': int(eligible.sum()), 'status': 'ok' if len(items) == top_k else 'insufficient_matches',
                'body_shape_policy': policy, 'catalog_scope': self.rules['catalog_scope'],
                'ranking': 'explicit weighted preferences first; bounded optional cosine/shape bonuses; ID tie-break; one product family per result',
                'scoring_budgets': {'preference_weights': self.rules['preference_weights'],
                                    'similarity_budget': similarity_budget, 'shape_budget': policy['effective_budget']},
                'catalog_identity': c.identity, 'alignment_status': c.lock['alignment_status'],
                'warnings': warnings, 'items': items}
