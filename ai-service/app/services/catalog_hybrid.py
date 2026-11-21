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
    """Infer canonical bilingual styles and occasions for H&M catalog rows so they share the SQL Server & Frontend schema."""
    ptype = str(row.get('product_type_name') or '').strip().lower()
    pname = str(row.get('prod_name') or '').strip().lower()
    section = str(row.get('section_name') or '').strip().lower()
    index_name = str(row.get('index_name') or '').strip().lower()
    garment_grp = str(row.get('garment_group_name') or '').strip().lower()
    pattern = str(row.get('graphical_appearance_name') or '').strip().lower()
    colour = str(row.get('colour_group_name') or '').strip().lower()
    desc = str(row.get('detail_desc') or '').strip().lower()
    combined = f'{ptype} {pname} {section} {index_name} {garment_grp} {pattern} {colour} {desc}'

    styles: list[str] = []
    occasions: list[str] = []

    if any(k in combined for k in ('tailoring', 'tailored', 'blazer', 'shirt', 'trousers', 'suit', 'coat', 'trench', 'pencil', 'office', 'smart', 'collar', 'lapel', 'creased')):
        styles.extend(['Smart casual', 'Smart Casual', 'Classic', 'Thanh lịch', 'Công sở', 'Elegant'])
        occasions.extend(['Đi làm', 'Công sở', 'Work', 'Office'])

    if pattern in ('solid', 'melange', '') and any(k in combined for k in ('clean', 'simple', 'minimal', 'basic', 'straight', 'fine-knit', 'rib-knit', 'jersey', 't-shirt', 'vest top', 'linen', 'shirt', 'trousers', 'sweater', 'cardigan')):
        styles.extend(['Minimalist', 'Tối giản'])
        occasions.extend(['Đi chơi', 'Đi làm', 'Dạo phố', 'Hằng ngày', 'Casual'])

    if any(k in combined for k in ('dress', 'skirt', 'blouse', 'lace', 'flounce', 'ruffle', 'frill', 'satin', 'chiffon', 'v-neck', 'wrapover', 'wrap', 'sweetheart', 'puff', 'peplum', 'floral', 'pleat')):
        styles.extend(['Feminine', 'Nữ tính', 'Thanh lịch', 'Elegant'])
        occasions.extend(['Hẹn hò', 'Đi chơi', 'Dạo phố', 'Date'])

    if any(k in combined for k in ('satin', 'lace', 'sequin', 'velvet', 'chiffon', 'maxi', 'midi', 'cocktail', 'party', 'blazer', 'suit', 'jacquard', 'dress')):
        occasions.extend(['Sự kiện', 'Dự tiệc', 'Party', 'Formal'])

    if any(k in combined for k in ('divided', 'denim', 'jeans', 'hoodie', 'sweatshirt', 'oversized', 'cargo', 'biker', 'leather', 'graphic', 'cropped', 'bomber', 'utility', 'joggers')):
        styles.extend(['Streetwear', 'Đường phố', 'Cá tính', 'Trẻ trung'])
        occasions.extend(['Đi chơi', 'Dạo phố', 'Casual'])

    if any(k in combined for k in ('sport', 'athletic', 'active', 'running', 'gym', 'training', 'leggings', 'hoodie', 'sweatshirt', 'joggers', 'track', 'shorts', 'vest top', 'drawstring', 'fast-drying')):
        styles.extend(['Sporty', 'Thể thao', 'Năng động'])
        occasions.extend(['Đi chơi', 'Du lịch', 'Dạo phố', 'Casual'])

    if any(k in combined for k in ('vintage', 'retro', 'dot', 'polka', 'check', 'plaid', 'gingham', 'houndstooth', 'corduroy', 'tweed', 'crochet', 'paisley', 'broderie', 'puff-sleeved', 'square neck', 'smock', 'flared', 'bootcut')):
        styles.extend(['Vintage', 'Cổ điển', 'Retro'])
        occasions.extend(['Đi chơi', 'Hẹn hò', 'Du lịch'])

    if any(k in combined for k in ('linen', 'viscose', 'cotton', 'shorts', 'maxi', 'sundress', 'jumpsuit', 'playsuit', 'beach', 'resort', 'airy', 'lightweight', 'wide', 'skirt', 't-shirt', 'floral', 'stripe')):
        occasions.extend(['Du lịch', 'Đi chơi', 'Travel', 'Vacation'])

    if any(k in combined for k in ('t-shirt', 'sweater', 'cardigan', 'hoodie', 'shorts', 'jeans', 'denim', 'jersey', 'casual', 'everyday', 'divided')):
        styles.extend(['Năng động', 'Trẻ trung', 'Casual'])
        occasions.extend(['Đi chơi', 'Dạo phố', 'Hằng ngày', 'Casual', 'Everyday'])

    if not styles:
        styles.extend(['Classic', 'Smart casual', 'Thanh lịch', 'Trẻ trung', 'Casual'])
    if not occasions:
        occasions.extend(['Đi chơi', 'Đi làm', 'Dạo phố', 'Casual'])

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
    'styles': {
        'minimalist': ['solid', 'clean', 'straight', 'simple', 'jersey', 'fine-knit', 'shirt', 'linen'],
        'tối giản': ['solid', 'clean', 'straight', 'simple', 'jersey', 'fine-knit', 'shirt', 'linen'],
        'smart casual': ['tailored', 'blazer', 'shirt', 'trousers', 'collar', 'smart', 'suit', 'blouse'],
        'công sở': ['tailored', 'blazer', 'shirt', 'trousers', 'collar', 'suit', 'blouse'],
        'thanh lịch': ['tailored', 'blazer', 'dress', 'blouse', 'midi', 'satin', 'woven'],
        'elegant': ['tailored', 'blazer', 'dress', 'blouse', 'midi', 'satin', 'woven'],
        'classic': ['blazer', 'shirt', 'trousers', 'coat', 'trench', 'tailored', 'midi', 'collar'],
        'cổ điển': ['blazer', 'shirt', 'trousers', 'coat', 'check', 'tweed', 'midi', 'collar'],
        'streetwear': ['divided', 'denim', 'jeans', 'oversized', 'hoodie', 'sweatshirt', 'cargo', 'cropped', 'wide'],
        'đường phố': ['divided', 'denim', 'jeans', 'oversized', 'hoodie', 'sweatshirt', 'cargo', 'cropped'],
        'cá tính': ['divided', 'denim', 'leather', 'biker', 'oversized', 'cropped', 'cargo'],
        'vintage': ['vintage', 'retro', 'check', 'dot', 'corduroy', 'tweed', 'puff', 'smock', 'flared', 'paisley'],
        'retro': ['retro', 'vintage', 'check', 'dot', 'corduroy', 'flared', 'paisley'],
        'feminine': ['dress', 'skirt', 'blouse', 'lace', 'flounce', 'satin', 'chiffon', 'wrapover', 'v-neck', 'floral'],
        'nữ tính': ['dress', 'skirt', 'blouse', 'lace', 'flounce', 'satin', 'chiffon', 'wrapover', 'v-neck', 'floral'],
        'tiểu thư': ['dress', 'blouse', 'lace', 'flounce', 'puff', 'peplum', 'satin'],
        'sporty': ['sport', 'jersey', 'joggers', 'leggings', 'hoodie', 'sweatshirt', 'shorts', 'drawstring', 'fast-drying'],
        'thể thao': ['sport', 'jersey', 'joggers', 'leggings', 'hoodie', 'sweatshirt', 'shorts', 'fast-drying'],
        'năng động': ['sport', 't-shirt', 'jeans', 'shorts', 'jersey', 'hoodie', 'sneaker'],
    },
    'occasions': {
        'đi làm': ['tailored', 'blazer', 'shirt', 'trousers', 'blouse', 'pencil', 'collar', 'suit'],
        'công sở': ['tailored', 'blazer', 'shirt', 'trousers', 'blouse', 'pencil', 'collar', 'suit'],
        'work': ['tailored', 'blazer', 'shirt', 'trousers', 'blouse', 'pencil', 'collar', 'suit'],
        'office': ['tailored', 'blazer', 'shirt', 'trousers', 'blouse', 'pencil', 'collar', 'suit'],
        'đi chơi': ['t-shirt', 'jeans', 'denim', 'casual', 'shorts', 'skirt', 'dress', 'jersey', 'cardigan'],
        'dạo phố': ['t-shirt', 'jeans', 'denim', 'casual', 'shorts', 'skirt', 'dress', 'jersey', 'cardigan'],
        'casual': ['t-shirt', 'jeans', 'denim', 'casual', 'shorts', 'jersey', 'cardigan'],
        'sự kiện': ['satin', 'lace', 'sequin', 'chiffon', 'velvet', 'dress', 'blazer', 'midi', 'maxi', 'jacquard'],
        'dự tiệc': ['satin', 'lace', 'sequin', 'chiffon', 'velvet', 'dress', 'midi', 'maxi', 'jacquard'],
        'tiệc': ['satin', 'lace', 'sequin', 'chiffon', 'dress', 'midi', 'maxi'],
        'party': ['satin', 'lace', 'sequin', 'chiffon', 'velvet', 'dress', 'midi', 'maxi'],
        'du lịch': ['linen', 'airy', 'shorts', 'maxi', 'jumpsuit', 'playsuit', 'viscose', 'cotton', 'wide'],
        'đi biển': ['linen', 'airy', 'shorts', 'maxi', 'playsuit', 'viscose', 'sundress'],
        'travel': ['linen', 'airy', 'shorts', 'maxi', 'jumpsuit', 'playsuit', 'viscose', 'cotton'],
        'hẹn hò': ['dress', 'blouse', 'v-neck', 'wrapover', 'satin', 'lace', 'flounce', 'skirt', 'off-the-shoulder'],
        'date': ['dress', 'blouse', 'v-neck', 'wrapover', 'satin', 'lace', 'flounce', 'skirt'],
    },
    'keywords': {
        'cổ chữ v': ['v-neck', 'v neck'],
        'cổ v': ['v-neck', 'v neck'],
        'chữ a': ['a-line', 'flared'],
        'dáng xòe': ['a-line', 'flared'],
        'cạp cao': ['high waist', 'high-waisted'],
        'ống rộng': ['wide', 'wide-leg', 'palazzo'],
        'ống suông': ['straight', 'wide'],
        'vạt chéo': ['wrapover', 'wrap'],
        'tay bồng': ['puff', 'balloon'],
        'chiết eo': ['fitted waist', 'tie belt', 'waist seam'],
        'cổ vuông': ['square neck'],
        'xếp ly': ['pleated', 'pleats', 'draped'],
        'lụa': ['satin', 'silk'],
        'linen': ['linen'],
        'đũi': ['linen'],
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


def _compute_preference_points(catalog: Catalog, preferences) -> np.ndarray:
    points = np.zeros(len(catalog.rows))
    for key in ('product_types', 'colours', 'patterns'):
        values = getattr(preferences, key, None)
        if values:
            field = {'product_types': 'product_type_name', 'colours': 'colour_group_name', 'patterns': 'graphical_appearance_name'}[key]
            points += catalog.category_mask(field, _expand_hm_query_values(key, list(values)))
    terms = [
        *_expand_hm_query_values('keywords', list(getattr(preferences, 'keywords', None) or [])),
        *_expand_hm_query_values('styles', list(getattr(preferences, 'styles', None) or [])),
        *_expand_hm_query_values('occasions', list(getattr(preferences, 'occasions', None) or [])),
    ]
    if terms:
        points += catalog.terms_mask(terms)
    return points


def csv_candidates(preferences):
    catalog = get_catalog()
    local_image_ids = get_local_hm_image_ids()

    # Enforce adult garments only; strictly exclude Baby/Children and non-garment items.
    adult_scope = (
        catalog.category_mask('product_group_name', list(ADULT_GARMENT_GROUPS))
        & ~catalog.category_mask('index_group_name', list(EXCLUDED_AUDIENCE_GROUPS))
    )

    # Original row order remains intact. Preference matches (including bridged styles & occasions) define the embedding centroid.
    points = _compute_preference_points(catalog, preferences)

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
    pref_dict = preferences.model_dump()
    matching = [
        p.product_id
        for p in csv
        if p.product_id in catalog.lookup
        and _evaluate_preferences(p.attributes, pref_dict, product_name=p.name)[0] > 0
    ]
    seed_ids = matching[:100]
    if not seed_ids and any(pref_dict.values()):
        adult_scope = (
            catalog.category_mask('product_group_name', list(ADULT_GARMENT_GROUPS))
            & ~catalog.category_mask('index_group_name', list(EXCLUDED_AUDIENCE_GROUPS))
        )
        cat_points = _compute_preference_points(catalog, preferences)
        cat_matched = np.flatnonzero((cat_points > 0) & adult_scope)
        if len(cat_matched):
            seed_ids = [catalog.ids[int(i)] for i in cat_matched[:100]]
    sims = catalog.similarities((seed_ids or mapped)[:100])
    return {pid: float(sims[catalog.lookup[pid]]) for pid in mapped}
