"""Bounded deterministic diversity, preserving explicit preference priority.

This selects from an unchanged v1-ranked pool. It never changes source data,
model embeddings, raw relevance scores, filters or body-shape rule matches.
"""
from collections import Counter
from copy import deepcopy
import math
from pathlib import Path

import numpy as np

from experiments.recommendation_v1.catalog import load_json, words

CONFIG_PATH = Path(__file__).with_name('diversity.json')


def load_config():
    config = load_json(CONFIG_PATH)
    size = config.get('candidate_pool_size')
    floor = config.get('embedding_similarity_floor')
    penalties = [config.get(k) for k in ('maximum_embedding_penalty', 'same_normalized_name_penalty')]
    if type(size) is not int or not 1 <= size <= 100:
        raise ValueError('Diversity candidate pool must contain 1..100 products')
    if type(floor) not in (int, float) or not math.isfinite(floor) or not 0 <= floor < 1:
        raise ValueError('Diversity cosine floor must be finite in [0,1)')
    if any(type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= .1 for v in penalties):
        raise ValueError('Diversity penalties must be finite and bounded to 0..0.1 raw points each')
    return config


def _diagnostics(indices, items, names, cosine, floor):
    pairs = [float(cosine[i, j]) for offset, i in enumerate(indices) for j in indices[offset+1:]]
    name_counts = Counter(names[i] for i in indices if names[i])
    types = Counter(items[i]['attributes'].get('product_type_name') or 'unknown' for i in indices)
    return {
        'max_pair_cosine': max(pairs) if pairs else None,
        'mean_pair_cosine': float(np.mean(pairs)) if pairs else None,
        'pairs_above_similarity_floor': sum(x > floor for x in pairs),
        'exact_normalized_name_repeats': sum(n-1 for n in name_counts.values()),
        'distinct_normalized_names': len(name_counts),
        'product_type_counts': dict(sorted(types.items())),
        'distinct_product_types': len(types),
    }


def diversify(ranked, catalog, requested_count, config):
    """Rerank a bounded candidate list; never hard-delete suspected similarities.

    A lower explicit preference-point tier is considered only after every usable
    family in the higher tier. Within a tier, use raw relevance minus a bounded
    penalty for high saved-embedding cosine and repeated normalized names.
    """
    if type(requested_count) is not int or not 1 <= requested_count <= 100:
        raise ValueError('Requested product count must be an integer in 1..100')
    result = deepcopy(ranked)
    items = result['items']
    n = len(items)
    names = [words(p['name']) for p in items]
    rows = [catalog.lookup[p['product_id']] for p in items]
    if any(i != p['catalog_row'] or i != p['embedding_row'] for i, p in zip(rows, items)):
        raise ValueError('Diversity candidates must preserve catalog/embedding row identity')
    if rows:
        vectors = np.asarray(catalog.embeddings[rows], dtype=np.float64)
        norms = np.linalg.norm(vectors, axis=1)
        if not np.isfinite(vectors).all() or not np.isfinite(norms).all() or not (norms > 0).all():
            raise ValueError('Invalid saved embeddings for diversity candidates')
        vectors = vectors/norms[:, None]
        cosine = np.clip(vectors@vectors.T, -1., 1.)
    else:
        cosine = np.empty((0, 0))
    floor = config['embedding_similarity_floor']
    preference = [float(p['score_breakdown']['preference_points']) for p in items]
    raw = [sum(float(p['score_breakdown'][key]) for key in
               ('preference_points', 'similarity_points', 'shape_points')) for p in items]
    if any(not math.isfinite(x) for x in preference+raw):
        raise ValueError('Nonfinite ranking points cannot be diversified')

    chosen, selected_families, remaining = [], set(), set(range(n))
    while remaining and len(chosen) < requested_count:
        usable = [i for i in remaining if items[i]['product_code'] not in selected_families]
        if not usable:
            break
        best_preference = max(preference[i] for i in usable)
        tier = [i for i in usable if preference[i] == best_preference]
        details = {}
        for i in tier:
            max_cosine = max((float(cosine[i, j]) for j in chosen), default=None)
            repeated_name = bool(names[i]) and any(names[i] == names[j] for j in chosen)
            similarity_excess = max(0., ((max_cosine or 0.)-floor)/(1-floor))
            embedding_penalty = config['maximum_embedding_penalty']*similarity_excess
            name_penalty = config['same_normalized_name_penalty'] if repeated_name else 0.
            penalty = embedding_penalty+name_penalty
            details[i] = {
                'penalty': penalty, 'embedding_penalty': embedding_penalty, 'name_penalty': name_penalty,
                'max_cosine_to_previous_selection': max_cosine,
                'same_normalized_name_as_previous': repeated_name,
                'candidate_rank_before_diversity': items[i]['rank'],
                'selected_rank_after_diversity': len(chosen)+1,
                'heuristic_validated': False,
            }
        # Source rank and ID provide a stable tie-break; never use set iteration
        # order or a random draw to select equal-score products.
        winner = min(tier, key=lambda i: (-(raw[i]-details[i]['penalty']), items[i]['rank'], items[i]['product_id']))
        chosen.append(winner)
        remaining.remove(winner)
        selected_families.add(items[winner]['product_code'])
        p = items[winner]
        p['selection_score'] = raw[winner]-details[winner]['penalty']
        p['diversity'] = details[winner]
        p['rank'] = len(chosen)
        if details[winner]['penalty'] > 0 or details[winner]['candidate_rank_before_diversity'] != p['rank']:
            p['reasons'].append({
                'code': 'diversity_soft_selection',
                'text_vi': 'Chọn trong cùng mức khớp sở thích, có xét phạt mềm độ giống embedding/tên; đây là heuristic chưa kiểm chứng, không xác nhận sản phẩm trùng.',
                'evidence': deepcopy(details[winner]),
            })

    original_top = list(range(min(requested_count, n)))
    bounded = n == ranked['requested_count'] and ranked['eligible_products'] > n
    result['diversity_summary'] = {
        'version': config['version'], 'heuristic_validated': False,
        'candidate_pool_requested': ranked['requested_count'], 'candidate_pool_returned': n,
        'candidate_pool_may_be_bounded': bounded,
        'requested_count': requested_count, 'selected_count': len(chosen),
        'raw_ranking_scores_preserved': True,
        'preference_tiers_preserved': True, 'suspected_similarity_hard_deleted': False,
        'family_uniqueness_enforced': True,
        'selection_score_meaning': 'raw preference + liked-item similarity + body-shape points minus soft diversity penalty; not probability',
        'policy': deepcopy(config),
        'before': _diagnostics(original_top, items, names, cosine, floor),
        'after': _diagnostics(chosen, items, names, cosine, floor),
        'diagnostics_meaning': 'Descriptive saved-embedding/name/type statistics, not duplicate proof, recommendation quality or accuracy',
    }
    original_shortage = (f"Chỉ có {n} sản phẩm sau bộ lọc/loại trùng nhóm; không tự nới bộ lọc để đủ {ranked['requested_count']}.")
    result['warnings'] = [w for w in result['warnings'] if w != original_shortage]
    result['warnings'].append('Thứ tự chọn có xét đa dạng mềm trong nhóm cùng điểm sở thích; ranking_score giữ điểm liên quan gốc, selection_score ghi điểm chọn sau phạt. Không khẳng định chất lượng gợi ý tăng.')
    if bounded:
        result['warnings'].append('Đa dạng chỉ xét pool ứng viên giới hạn; có thể còn sản phẩm ít tương tự hơn ngoài pool. Không coi pool là toàn bộ catalog.')
    if len(chosen) < requested_count:
        result['warnings'].append(f'Chỉ có {len(chosen)} sản phẩm sau bộ lọc/loại trùng nhóm; không tự nới bộ lọc để đủ {requested_count}.')
    result['items'] = [items[i] for i in chosen]
    result.update(requested_count=requested_count, returned_count=len(chosen),
                  status='ok' if len(chosen) == requested_count else 'insufficient_matches')
    result['ranking'] = ('explicit preference tiers first; within a tier raw relevance minus bounded saved-embedding/name redundancy penalty; '
                         'original candidate rank/ID tie-break; one product family per result; raw ranking_score is preserved')
    return result
