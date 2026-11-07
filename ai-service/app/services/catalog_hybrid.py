"""Read-only CSV fallback and embedding content scores; never invent stock or prices."""
from functools import lru_cache
import numpy as np
from experiments.recommendation_v1.catalog import Catalog
from experiments.recommendation_v1.product_sources import UnifiedProduct


@lru_cache(maxsize=1)
def get_catalog():
    return Catalog()


def csv_candidates(preferences):
    catalog = get_catalog()
    # Original row order remains intact. Preference matches define the embedding centroid.
    points = np.zeros(len(catalog.rows))
    for key in ('product_types', 'colours', 'patterns'):
        values = getattr(preferences, key)
        if values:
            field = {'product_types': 'product_type_name', 'colours': 'colour_group_name', 'patterns': 'graphical_appearance_name'}[key]
            points += catalog.category_mask(field, values)
    terms = [*preferences.keywords, *preferences.styles, *preferences.occasions]
    if terms:
        points += catalog.terms_mask(terms)
    matched = np.flatnonzero(points > 0)
    seeds = matched[:100] if len(matched) else np.arange(min(100, len(catalog.rows)))
    similarity = catalog.similarities([catalog.ids[i] for i in seeds])
    indices = np.lexsort((np.arange(len(points)), -similarity, -points))[:300]
    products = []
    for i in indices:
        row = catalog.rows[i]
        products.append(UnifiedProduct(
            product_id=row['article_id'], source='csv', name=row['prod_name'],
            category=row['product_group_name'], availability='available',
            # Availability here means eligible for recommendation, not purchasable.
            price=None, product_url=None, attributes={
                'product_type_name': row['product_type_name'],
                'colour_group_name': row['colour_group_name'],
                'graphical_appearance_name': row['graphical_appearance_name'],
                'detail_desc': row['detail_desc'], 'styles': [], 'occasions': [],
            }))
    return products, {catalog.ids[i]: float(similarity[i]) for i in indices}


def embedding_scores(products, preferences):
    csv = [p for p in products if p.source == 'csv']
    if not csv:
        return {}
    catalog = get_catalog()
    mapped = [p.product_id for p in csv if p.product_id in catalog.lookup]
    if not mapped:
        return {}
    from app.services.unified_recommendation import _evaluate_preferences
    matching = [p.product_id for p in csv if p.product_id in catalog.lookup and _evaluate_preferences(p.attributes, preferences.model_dump())[0] > 0]
    sims = catalog.similarities((matching or mapped)[:100])
    return {pid: float(sims[catalog.lookup[pid]]) for pid in mapped}
