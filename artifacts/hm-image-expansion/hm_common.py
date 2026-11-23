"""Read-only H&M helpers. All derived writes stay under this artifact directory."""
import csv
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import warnings

from PIL import Image, ImageOps

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CATALOG = ROOT/'ai-service/models/products.csv'
GARMENTS = {'Garment Upper body','Garment Lower body','Garment Full body'}
IMAGE_EXTS = {'.jpg','.jpeg','.png','.webp','.bmp','.gif','.tif','.tiff'}
ID_RE = re.compile(r'^\d{10}$')


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024), b''):
            h.update(b)
    return h.hexdigest()


def read_csv(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def read_jsonl(path):
    with Path(path).open(encoding='utf-8-sig') as f:
        return [json.loads(line) for line in f if line.strip()]


def output(path):
    p = Path(path).resolve()
    if not p.is_relative_to(HERE):
        raise ValueError('Writes must stay inside artifacts/hm-image-expansion/')
    return p


def new_dir(path):
    p = output(path)
    p.mkdir(parents=True,exist_ok=False)
    return p


def write_json(path, data):
    with output(path).open('x',encoding='utf-8') as f:
        json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)


def write_jsonl(path, rows):
    with output(path).open('x',encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r,ensure_ascii=False,allow_nan=False)+'\n')


def write_csv(path, rows, fields):
    with output(path).open('x',encoding='utf-8-sig',newline='') as f:
        w = csv.DictWriter(f,fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def catalog(path=CATALOG):
    rows = read_csv(path)
    ids = [r.get('article_id','') for r in rows]
    if not rows or any(not ID_RE.fullmatch(a) for a in ids) or len(ids)!=len(set(ids)):
        raise ValueError('Catalog must contain unique 10-digit article_id strings; do not drop leading zeros')
    return rows, dict(zip(ids,rows))


def scope(row):
    if row['index_group_name']=='Baby/Children':
        return 'baby_children'
    if row['product_group_name'] in GARMENTS:
        return 'adult_garment_metadata_scope'
    return 'other_non_garment_or_unknown'


def style_hint(row):
    # Planning metadata only: not a human-verified style or a suitability label.
    text = (' '.join(str(row.get(k,'')) for k in ['prod_name','detail_desc','section_name'])).lower()
    if any(x in text for x in ['sports','training','running','yoga']): return 'sport_keyword'
    if any(x in text for x in ['blazer','tailored','suit','office']): return 'tailoring_keyword'
    if any(x in text for x in ['lace','satin','sequins','party']): return 'occasion_keyword'
    if any(x in text for x in ['denim','hood','jersey','sweat']): return 'casual_keyword'
    return 'unclassified_style'


def safe_relative(raw):
    if not raw or '\\' in raw or ':' in raw or '\x00' in raw:
        raise ValueError('Unsafe relative source path')
    p = PurePosixPath(raw)
    if p.is_absolute() or any(x in ['..','.'] for x in raw.split('/')) or '' in raw.split('/'):
        raise ValueError('Unsafe relative source path')
    return p.as_posix()


def inspect_image(source):
    """Verify decoder and pixels. This does not prove semantic article identity or photo quality."""
    with warnings.catch_warnings():
        warnings.simplefilter('error',Image.DecompressionBombWarning)
        with Image.open(source) as im:
            if im.width*im.height > 40_000_000:
                raise ValueError('Image exceeds 40 million pixels')
            im.load()
            fmt = im.format
            image = ImageOps.exif_transpose(im).convert('RGB')
            prefix = f'{image.width}x{image.height}:RGB:'.encode()
            pixel = hashlib.sha256(prefix+image.tobytes()).hexdigest()
            small = image.convert('L').resize((9,8),Image.Resampling.LANCZOS)
            vals = list(small.get_flattened_data() if hasattr(small,'get_flattened_data') else small.getdata())
            dh = 0
            for y in range(8):
                for x in range(8): dh=(dh<<1)|(vals[y*9+x]>vals[y*9+x+1])
            flags = []
            if min(image.size)<128: flags.append('small_dimension_below_128_review_only')
            if max(image.size)/min(image.size)>4: flags.append('extreme_aspect_ratio_review_only')
            thumb=image.resize((32,32))
            thumb_pixels=thumb.get_flattened_data() if hasattr(thumb,'get_flattened_data') else thumb.getdata()
            if len(set(thumb_pixels))<4: flags.append('near_uniform_content_review_only')
            return {'width':image.width,'height':image.height,'format':fmt,'pixel_sha256':pixel,
                    'dhash64':f'{dh:016x}','quality_flags':flags}
