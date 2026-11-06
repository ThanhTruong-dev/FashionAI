"""Reuse v1 ranking verbatim, replace only its reference-shape budget hook."""
from copy import deepcopy

from experiments.ai_stylist_v2.classification import POLICY
from experiments.ai_stylist_v2.diversity import diversify, load_config
from experiments.recommendation_v1.engine import RecommendationEngine, SHAPES


class _PolicyRanker(RecommendationEngine):
    """Per-request policy, sharing read-only catalog/rule masks, no mutable context."""
    def __init__(self, base, policy):
        for name in ('catalog', 'rules_path', 'rules', 'rules_sha256', 'scope', 'rule_masks'):
            setattr(self, name, getattr(base, name))
        self.reference_policy = policy

    def _shape_policy(self, request):
        super()._shape_policy(request)  # preserve v1 field/range validation
        return deepcopy(self.reference_policy)


class ReferenceRecommendationEngine:
    def __init__(self, base=None):
        self.base = base if base is not None else RecommendationEngine()
        self.diversity_config = load_config()
        factors = POLICY['reliability_budget_multipliers']
        if not (0 < factors['low'] < factors['medium'] < factors['high'] <= 1):
            raise ValueError('Invalid reliability attenuation factors')
        # The existing engine checks that ALL secondary bonuses together stay
        # below the smallest explicit preference point. We only attenuate them.

    def recommend(self, request):
        if not isinstance(request, dict):
            raise ValueError('Request must be an object')
        legacy = deepcopy(request)
        requested_count = legacy.get('top_k', 10)
        if type(requested_count) is not int or not 1 <= requested_count <= 100:
            raise ValueError('top_k must be an integer from 1 to 100')
        level = legacy.pop('reliability_level', 'low')
        if level not in POLICY['reliability_budget_multipliers']:
            raise ValueError('reliability_level must be high, medium or low')
        base_policy = self.base._shape_policy(legacy)
        shape, source, confidence = (base_policy[k] for k in ('body_shape', 'source', 'confidence'))
        if source not in {'predicted', 'unknown'}:
            raise ValueError('Reference image predictions cannot be marked user_selected')
        known = shape in SHAPES and source == 'predicted'
        if known and (confidence is None or confidence <= 0 or base_policy['observability'] == 'unsuitable'):
            raise ValueError('Reference shape needs a nonzero unchanged confidence and eligible RGB input')
        factor = POLICY['reliability_budget_multipliers'][level] if known else 0.
        budget = self.base.rules['shape_budget_predicted_max']*factor*confidence if known else 0.
        policy = dict(base_policy, reliability_level=level, reliability_multiplier=factor,
                      effective_budget=budget, reason='reference_shape_attenuated_by_reliability' if known else 'unknown_shape_preferences_only',
                      shape_is_verified=False, reliability_is_calibrated=False,
                      softmax_used_as_accuracy=False)
        # Sorting, source attributes, embedding retrieval, deduplication, hard
        # filters, preference scores and rules.json are ALL inherited unchanged.
        # Use the unchanged ranker to form a bounded family-distinct pool, then
        # diversify both policies identically before attributing shape effects.
        pool_size = max(requested_count, self.diversity_config['candidate_pool_size'])
        pool_request = dict(legacy, top_k=pool_size)
        result = diversify(_PolicyRanker(self.base, policy).recommend(pool_request),
                           self.base.catalog, requested_count, self.diversity_config)
        result['request'] = dict(legacy, top_k=requested_count, reliability_level=level)
        result['version'] = 'recommendation_reference_v2'
        result['base_engine_version'] = self.base.rules['version']
        result['warnings'].append('Dáng là dự đoán tham khảo chưa xác minh. Mức tin cậy chỉ điều chỉnh trọng số phong cách; softmax không phải độ chính xác.')
        counterfactual = dict(legacy, body_shape='unknown', body_shape_source='unknown', body_shape_confidence=None)
        plain = diversify(self.base.recommend(dict(counterfactual, top_k=pool_size)),
                          self.base.catalog, requested_count, self.diversity_config)
        before = {item['product_id']: item['rank'] for item in plain['items']}
        for item in result['items']:
            matched = [r['code'] for r in item['reasons'] if r['code'].startswith('shape_rule_')]
            item['shape_influence'] = {
                'predicted_shape': shape, 'reliability_level': level,
                'additional_raw_points': item['score_breakdown']['shape_points'],
                'matched_rules': matched, 'rank_without_shape_in_top10': before.get(item['product_id']),
                'comparison_scope': 'same preferences/filters/liked products AND diversity policy/pool limit; only body-shape budget set to zero',
                'not_in_previous_top10': item['product_id'] not in before,
                'meaning': 'Raw additive styling points, not a probability or anatomical validation',
            }
        old_ids, new_ids = list(before), [p['product_id'] for p in result['items']]
        result['shape_influence_summary'] = {
            'shape_rules_enabled': budget > 0, 'effective_budget': budget,
            'returned_products_with_shape_bonus': sum(p['score_breakdown']['shape_points'] > 0 for p in result['items']),
            'top10_changed_order_or_membership': old_ids != new_ids,
            'new_top10_members': [p for p in new_ids if p not in before],
            'top10_without_shape': old_ids,
            'no_match_is_allowed': True,
            'normalized_scores_not_compared_as_probability': True,
            'same_diversity_policy_for_counterfactual': True,
            'diversity_without_shape': plain['diversity_summary'],
        }
        return result
