"""Read-only H&M row/embedding mapping, with explicit provenance limits."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re
import unicodedata

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CSV_PATH = ROOT/'models/products.csv'
EMB_PATH = ROOT/'models/product_emb.npy'
LOCK = HERE/'catalog.lock.json'
FIELDS = {'product_types': 'product_type_name', 'colours': 'colour_group_name',
          'patterns': 'graphical_appearance_name', 'audiences': 'index_group_name'}
REQUIRED = {'article_id', 'product_code', 'prod_name', 'detail_desc', 'product_group_name', *FIELDS.values()}


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def load_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def save_json(path, data):
    with Path(path).open('x', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')


def category(value):
    return unicodedata.normalize('NFKC', str(value)).strip().casefold()


def words(value):
    return ' '.join(re.sub(r'[^\w]+', ' ', category(value)).split())


class Catalog:
    def __init__(self, csv_path=CSV_PATH, embedding_path=EMB_PATH, *, lock_path=LOCK):
        self.csv_path, self.embedding_path = Path(csv_path), Path(embedding_path)
        with self.csv_path.open(encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f)
            self.columns = reader.fieldnames or []
            self.rows = list(reader)  # Original CSV order; never sort/reset/filter in place.
        if not REQUIRED <= set(self.columns) or not self.rows:
            raise ValueError('Catalog lacks required columns or rows')
        if any(set(r) != set(self.columns) or any(v is None for v in r.values()) for r in self.rows):
            raise ValueError('Malformed CSV row/column count')
        self.ids = [r['article_id'] for r in self.rows]
        if len(set(self.ids)) != len(self.ids) or any(not re.fullmatch(r'\d{10}', p) for p in self.ids):
            raise ValueError('Expected unique ten-digit article_id strings, including leading zeros')
        self.lookup = {p: i for i, p in enumerate(self.ids)}
        self.embeddings = np.load(self.embedding_path, mmap_mode='r', allow_pickle=False)
        if (self.embeddings.ndim != 2 or len(self.embeddings) != len(self.rows)
                or self.embeddings.shape[1] < 1 or not np.issubdtype(self.embeddings.dtype, np.floating)):
            raise ValueError('Embedding rows/dimensions/dtype do not match catalog')
        self.norms = np.empty(len(self.rows), dtype=np.float32)
        for start in range(0, len(self.rows), 4096):
            x = self.embeddings[start:start+4096]
            if not np.isfinite(x).all():
                raise ValueError('Nonfinite embeddings')
            self.norms[start:start+len(x)] = np.linalg.norm(x, axis=1)
        if not np.isfinite(self.norms).all() or not (self.norms > 0).all():
            raise ValueError('Nonfinite or zero vector norms cannot be used for cosine similarity')
        self.identity = {'csv_sha256': sha(self.csv_path), 'embedding_sha256': sha(self.embedding_path),
                         'rows': len(self.rows), 'embedding_shape': list(self.embeddings.shape),
                         'embedding_dtype': str(self.embeddings.dtype),
                         'ordered_ids_sha256': hashlib.sha256(('\n'.join(self.ids)+'\n').encode()).hexdigest()}
        self.lock = load_json(lock_path) if lock_path is not None else None
        if self.lock is not None and self.lock.get('identity') != self.identity:
            raise ValueError('Catalog mapping lock mismatch: source, row order or embeddings changed; stop')
        if self.lock is not None and self.lock.get('ordered_article_ids') != self.ids:
            raise ValueError('Ordered article-ID ledger differs from the CSV mapping')
        self.normalized = {field: np.array([category(r[field]) for r in self.rows], dtype=object)
                           for field in set(FIELDS.values()) | {'product_group_name'}}
        self.descriptions = [' '+words(r['detail_desc'])+' ' for r in self.rows]
        self.vocabularies = {key: sorted({r[field] for r in self.rows}) for key, field in FIELDS.items()}

    def terms_mask(self, terms):
        normalized = [' '+words(term)+' ' for term in terms]
        return np.fromiter((any(term in d for term in normalized) for d in self.descriptions), dtype=bool, count=len(self.rows))

    def category_mask(self, field, values):
        return np.isin(self.normalized[field], [category(x) for x in values])

    def similarities(self, product_ids):
        indices = [self.lookup[p] for p in product_ids]
        normalized = np.asarray(self.embeddings[indices])/self.norms[indices, None]
        centroid = normalized.mean(axis=0)
        magnitude = np.linalg.norm(centroid)
        if not np.isfinite(magnitude) or magnitude <= 1e-8:
            raise ValueError('Liked-item centroid is degenerate')
        return np.clip((self.embeddings @ (centroid/magnitude))/self.norms, -1, 1)

    def audit(self, notebook=ROOT/'notebooks/01-fashionnet.ipynb', samples=32):
        count = len(self.rows)
        columns = {k: {'unique': len({r[k] for r in self.rows}),
                       'missing': sum(not r[k].strip() for r in self.rows)} for k in self.columns}
        # Sanity check, NOT proof of row identity or an accuracy evaluation.
        queries = np.random.default_rng(42).choice(count, min(samples, count), replace=False)
        q = np.asarray(self.embeddings[queries])/self.norms[queries, None]
        scores = (self.embeddings @ q.T)/self.norms[:, None]
        scores[queries, np.arange(len(queries))] = -np.inf
        neighbours = scores.argmax(axis=0)
        agreement = {}
        for field in FIELDS.values():
            if field == 'index_group_name':
                continue
            counts = Counter(r[field] for r in self.rows)
            agreement[field] = {'nearest_neighbour_agreement': float(np.mean([self.rows[int(i)][field] == self.rows[int(j)][field]
                                                                             for i, j in zip(queries, neighbours)])),
                                'independent_random_pair_expected_agreement': sum((n/count)**2 for n in counts.values())}
        document = load_json(notebook)
        sources = {str(i): ''.join(c.get('source', [])) for i, c in enumerate(document['cells']) if c.get('cell_type') == 'code'}
        # Keep actual export code as evidence without notebook image/base64 outputs.
        evidence = {i: s for i, s in sources.items() if any(t in s for t in ('products.csv', 'product_emb.npy', 'X = torch.from_numpy'))}
        return {'identity': self.identity, 'columns': columns, 'unique_product_ids': len(self.lookup),
                'embedding_norm_min_median_max': [float(self.norms.min()), float(np.median(self.norms)), float(self.norms.max())],
                'nonfinite_or_zero_embedding_vectors': 0, 'mapping': 'CSV data row i <-> embedding[i]; headers excluded; zero based',
                'alignment_status': 'supported_by_sequential_export_code_and_checks_not_independently_recomputed_from_original_images',
                'notebook': str(notebook), 'notebook_sha256': sha(notebook), 'export_code_cells': evidence,
                'neighbour_sanity': {'samples': len(queries), 'seed': 42, 'agreement': agreement,
                                     'is_identity_proof_or_model_accuracy': False},
                'limitations': [
                    'Equal lengths alone cannot prove semantic image/product alignment.',
                    'Notebook writes products from df order and embeddings from sequential X indices; no original row-ID sidecar was exported.',
                    'Notebook may reuse imgs.npy by shape only. Original H&M images/imgs.npy are unavailable here for independent recomputation.',
                    'The new lock preserves this exact pair and ID order from now on; it does not retroactively prove original export identity.',
                    'CSV task names include collapsed Other categories, not the complete original article taxonomy.',
                    'No price, local image path, image URL, stock or current availability fields are present.',
                ]}
