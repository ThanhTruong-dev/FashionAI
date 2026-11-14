"""Read-only CSV fallback and embedding content scores; never invent stock, prices, or fake image URLs."""
from functools import lru_cache
import os
from pathlib import Path
import re
from typing import Optional
import numpy as np
from experiments.recommendation_v1.catalog import Catalog
from experiments.recommendation_v1.product_sources import UnifiedProduct

ROOT = Path(__file__).resolve().parents[2]
HM_IMAGE_DIRS = (
    ROOT / 'datasets' / 'recommendation_body_shape_v1' / 'images',
    ROOT / 'datasets' / 'recommendation_body_shape_v2_p0_20261107' / 'images',
)
ADULT_GARMENT_GROUPS = (
    'Garment Upper body',
    'Garment Lower body',
    'Garment Full body',
)
EXCLUDED_AUDIENCE_GROUPS = ('Baby/Children',)
_ARTICLE_ID_RE = re.compile(r'^\d{6,12}$')


@lru_cache(maxsize=1)
def get_catalog():
    return Catalog()


@lru_cache(maxsize=1)
def get_local_hm_image_ids() -> frozenset[str]:
    """Return article_ids that have a verified, non-empty JPEG file on local disk."""
    found: set[str] = set()
    for img_dir in HM_IMAGE_DIRS:
        if not img_dir.is_dir():
            continue
        for path in img_dir.glob('*.jpg'):
            stem = path.stem.strip()
            if _ARTICLE_ID_RE.match(stem) and path.is_file() and path.stat().st_size > 0:
                found.add(stem)
    return frozenset(found)


def resolve_hm_image_path(article_id: str) -> Optional[Path]:
    """Resolve an H&M article_id to an existing local JPEG path, or None if missing."""
    clean_id = str(article_id or '').strip()
    if not _ARTICLE_ID_RE.match(clean_id):
        return None
    for img_dir in HM_IMAGE_DIRS:
        candidate = img_dir / f'{clean_id}.jpg'
        if candidate.is_file() and candidate.stat().st_size > 0:
            return candidate
    return None


def resolve_hm_image_url(article_id: str) -> Optional[str]:
    """Return a real HTTP URL served by AI Service ONLY when the local H&M image exists on disk."""
    if resolve_hm_image_path(article_id) is None:
        return None
    clean_id = str(article_id).strip()
    public_base = os.getenv('AI_PUBLIC_BASE_URL', 'http://localhost:8000').rstrip('/')
    return f'{public_base}/v1/hm-images/{clean_id}.jpg'


@lru_cache(maxsize=1)
def get_hm_catalog_image_audit() -> dict:
    """Summarize H&M catalog counts, adult filtering, and local image availability."""
    catalog = get_catalog()
    local_ids = get_local_hm_image_ids()
    adult_mask = (
        catalog.category_mask('product_group_name', list(ADULT_GARMENT_GROUPS))
        & ~catalog.category_mask('index_group_name', list(EXCLUDED_AUDIENCE_GROUPS))
    )
    baby_mask = catalog.category_mask('index_group_name', list(EXCLUDED_AUDIENCE_GROUPS))
    imaged_in_catalog = sum(1 for aid in catalog.ids if aid in local_ids)
    return {
        'total_csv_products': len(catalog.rows),
        'baby_children_excluded': int(baby_mask.sum()),
        'adult_garment_products': int(adult_mask.sum()),
        'local_images_available': imaged_in_catalog,
        'missing_local_images': len(catalog.rows) - imaged_in_catalog,
    }


def _infer_hm_styles_and_occasions(row: dict) -> tuple[list[str], list[str]]:
    """Infer canonical bilingual styles and occasions for H&M catalog rows so they share the SQL Server schema."""
    ptype = str(row.get('product_type_name') or '').strip().lower()
    section = str(row.get('section_name') or '').strip().lower()
    index_name = str(row.get('index_name') or '').strip().lower()
    pattern = str(row.get('graphical_appearance_name') or '').strip().lower()
    desc = str(row.get('detail_desc') or '').strip().lower()
    combined = f'{ptype} {section} {index_name} {pattern} {desc}'

    styles: list[str] = []
    occasions: list[str] = []

    if any(k in combined for k in ('tailoring', 'blazer', 'shirt', 'trousers', 'suit', 'office', 'smart')):
        styles.extend(['Thanh lịch', 'Công sở', 'Elegant', 'Smart Casual'])
        occasions.extend(['Đi làm', 'Công sở', 'Work', 'Office'])
    if any(k in combined for k in ('dress', 'skirt', 'blouse', 'lace', 'flounce', 'satin', 'chiffon', 'v-neck', 'wrapover')):
        styles.extend(['Nữ tính', 'Thanh lịch', 'Feminine', 'Elegant'])
        occasions.extend(['Dạo phố', 'Dự tiệc', 'Hẹn hò', 'Party', 'Date'])
    if any(k in combined for k in ('t-shirt', 'sweater', 'cardigan', 'hoodie', 'shorts', 'jeans', 'denim', 'jersey', 'casual', 'everyday', 'divided')):
        styles.extend(['Năng động', 'Trẻ trung', 'Tối giản', 'Casual', 'Minimalist'])
        occasions.extend(['Dạo phố', 'Hằng ngày', 'Casual', 'Everyday'])

    if not styles:
        styles.extend(['Thanh lịch', 'Trẻ trung', 'Casual'])
    if not occasions:
        occasions.extend(['Dạo phố', 'Đi làm', 'Casual'])

    dedup_styles = list(dict.fromkeys(styles))
    dedup_occasions = list(dict.fromkeys(occasions))
    return dedup_styles, dedup_occasions


_PREF_VI_TO_EN_MAP = {
    'product_types': {
        'váy': ['Dress', 'Skirt'],
        'đầm': ['Dress'],
        'váy / đầm': ['Dress'],
        'chân váy': ['Skirt'],
        'quần': ['Trousers', 'Shorts', 'Jeans'],
        'quần dài': ['Trousers'],
        'quần tây': ['Trousers'],
        'quần ống rộng': ['Trousers'],
        'quần short': ['Shorts'],
        'áo': ['Top', 'Blouse', 'Shirt', 'T-shirt', 'Sweater'],
        'áo sơ mi': ['Shirt', 'Blouse'],
        'sơ mi': ['Shirt'],
        'áo kiểu': ['Blouse', 'Top'],
        'áo thun': ['T-shirt', 'Top'],
        'áo len': ['Sweater', 'Cardigan'],
        'áo khoác': ['Blazer', 'Jacket', 'Coat', 'Cardigan'],
        'áo vest': ['Blazer'],
        'đồ bay': ['Jumpsuit/Playsuit'],
    },
    'colours': {
        'đen': ['Black'],
        'trắng': ['White', 'Off White'],
        'trắng kem': ['Off White', 'White', 'Light Beige'],
        'be': ['Beige', 'Light Beige'],
        'kem': ['Light Beige', 'Beige', 'Off White'],
        'vàng kem': ['Light Beige', 'Light Yellow', 'Beige'],
        'xanh': ['Blue', 'Dark Blue', 'Light Blue'],
        'xanh dương': ['Blue', 'Dark Blue', 'Light Blue'],
        'xanh navy': ['Dark Blue', 'Blue'],
        'xanh bò': ['Blue', 'Dark Blue', 'Light Blue'],
        'đỏ': ['Red', 'Dark Red'],
        'hồng': ['Pink', 'Light Pink'],
        'xanh lá': ['Green', 'Dark Green', 'Khaki green'],
        'vàng': ['Yellow', 'Light Yellow'],
        'nâu': ['Brown', 'Beige'],
        'xám': ['Grey', 'Light Grey', 'Dark Grey'],
        'tím': ['Purple', 'Lilac'],
        'cam': ['Orange', 'Light Orange'],
    },
    'patterns': {
        'trơn': ['Solid'],
        'kẻ sọc': ['Stripe'],
        'sọc': ['Stripe'],
        'caro': ['Check'],
        'kẻ caro': ['Check'],
        'hoa': ['All over pattern'],
        'hoa nhí': ['All over pattern'],
        'họa tiết': ['All over pattern'],
        'chấm bi': ['Dot'],
        'bò': ['Denim'],
        'mài nhẹ': ['Denim'],
    },
}


def _expand_hm_query_values(key: str, values: list[str]) -> list[str]:
    expanded = list(values)
    mapping = _PREF_VI_TO_EN_MAP.get(key, {})
    for val in values:
        norm = str(val or '').strip().lower()
        if norm in mapping:
            expanded.extend(mapping[norm])
    return list(dict.fromkeys(expanded))


def csv_candidates(preferences):
    catalog = get_catalog()
    local_image_ids = get_local_hm_image_ids()

    # Enforce adult garments only; strictly exclude Baby/Children and non-garment items.
    adult_scope = (
        catalog.category_mask('product_group_name', list(ADULT_GARMENT_GROUPS))
        & ~catalog.category_mask('index_group_name', list(EXCLUDED_AUDIENCE_GROUPS))
    )

    # Original row order remains intact. Preference matches define the embedding centroid.
    points = np.zeros(len(catalog.rows))
    for key in ('product_types', 'colours', 'patterns'):
        values = getattr(preferences, key)
        if values:
            field = {'product_types': 'product_type_name', 'colours': 'colour_group_name', 'patterns': 'graphical_appearance_name'}[key]
            points += catalog.category_mask(field, _expand_hm_query_values(key, values))
    terms = [*preferences.keywords, *preferences.styles, *preferences.occasions]
    if terms:
        points += catalog.terms_mask(terms)

    matched = np.flatnonzero((points > 0) & adult_scope)
    adult_indices = np.flatnonzero(adult_scope)
    seeds = matched[:100] if len(matched) else adult_indices[:100]
    similarity = catalog.similarities([catalog.ids[i] for i in seeds]) if len(seeds) else np.zeros(len(catalog.rows))

    has_image = np.array([1 if catalog.ids[i] in local_image_ids else 0 for i in adult_indices], dtype=np.int32)
    order = np.lexsort((
        adult_indices,
        -similarity[adult_indices],
        -points[adult_indices],
        -has_image,
    ))[:300]
    indices = adult_indices[order]

    products = []
    for i in indices:
        row = catalog.rows[int(i)]
        article_id = row['article_id']
        img_url = resolve_hm_image_url(article_id)
        if img_url is None:
            continue
        styles, occasions = _infer_hm_styles_and_occasions(row)
        products.append(UnifiedProduct(
            product_id=article_id,
            source='csv',
            name=row['prod_name'],
            category=row['product_group_name'],
            availability='available',
            # Availability here means eligible for recommendation, not purchasable.
            price=None,
            image_url=img_url,
            product_url=None,
            attributes={
                'product_type_name': row['product_type_name'],
                'colour_group_name': row['colour_group_name'],
                'graphical_appearance_name': row['graphical_appearance_name'],
                'index_group_name': row['index_group_name'],
                'detail_desc': row['detail_desc'],
                'styles': styles,
                'occasions': occasions,
            },
        ))
    return products, {catalog.ids[int(i)]: float(similarity[int(i)]) for i in indices if catalog.ids[int(i)] in local_image_ids}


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
