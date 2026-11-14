"""Build offline V3 review. Reads existing data/rule; writes only this artifact folder."""
import base64
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT/'ai-service/datasets/recommendation_body_shape_v2_p0_20261107'


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write(name, value):
    (HERE/name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def main():
    if (HERE/'index.html').exists():
        raise RuntimeError('Existing build found; do not overwrite a review release')
    model = ROOT/'ai-service/models/recommendation_scorer_v1'
    source_rule = ROOT/'ai-service/datasets/recommendation_body_shape_v1/review_tool.html'
    protected = list(DATA.rglob('*'))+[source_rule, model/'model.joblib', model/'preprocessor.joblib', model/'metadata.json']
    protected = sorted({p for p in protected if p.is_file()})
    before = {p.relative_to(ROOT).as_posix(): digest(p) for p in protected}
    write('inputs-before.json', before)
    queue = read(DATA/'review_suite_v2/review_decisions_v2.template.json')['items']
    if len(queue) != 395 or len({r['pair_id'] for r in queue}) != 395:
        raise ValueError('Expected exactly 395 unique review pairs')
    all_rows = []
    for split in ['train', 'validation', 'legacy_test', 'pending_labels']:
        all_rows.extend({**r, 'original_split': split} for r in read(DATA/(split+'.json')))
    if len(all_rows) != 500 or len({r['pair_id'] for r in all_rows}) != 500:
        raise ValueError('Expected 500 source pairs without duplicated IDs')
    by_id = {r['pair_id']: r for r in all_rows}
    articles = {}
    for q in queue:
        aid = str(q['article_id'])
        if aid in articles:
            continue
        path = DATA/'images'/(aid+'.jpg')
        info = {'article_id': aid, 'image_status': 'missing', 'image_data': None,
                'width': None, 'height': None, 'image_sha256': None,
                'source_path': path.relative_to(ROOT).as_posix()}
        if path.exists():
            try:
                with Image.open(path) as im:
                    im.load()
                    info.update(image_status='decodable', width=im.width, height=im.height)
                info['image_sha256'] = digest(path)
                info['image_data'] = 'data:image/jpeg;base64,'+base64.b64encode(path.read_bytes()).decode('ascii')
            except Exception as e:
                info['image_status'] = 'decode_error'
                info['image_error'] = str(e)
        articles[aid] = info
    html = source_rule.read_text(encoding='utf-8')
    start = html.index('function evaluateStylingInBrowser(product)')
    end = html.index('// Initialize application', start)
    code = html[start:end].strip()
    if not code.endswith('}') or 'return res;' not in code:
        raise ValueError('Existing rule function could not be extracted exactly')
    (HERE/'styling-rule.snapshot.cjs').write_text(code+'\nmodule.exports = evaluateStylingInBrowser;\n',encoding='utf-8')
    fingerprint = hashlib.sha256(json.dumps({'queue': before[(DATA/'review_suite_v2/review_decisions_v2.template.json').relative_to(ROOT).as_posix()],
                                             'images': {aid: a['image_sha256'] for aid, a in articles.items()},
                                             'rule': hashlib.sha256(code.encode()).hexdigest()}, sort_keys=True).encode()).hexdigest()
    items = []
    for q in sorted(queue, key=lambda r: r['pair_id']):
        old = by_id[q['pair_id']]
        if str(old['article_id']) != str(q['article_id']) or old['body_shape'] != q['body_shape']:
            raise ValueError('Queue and dataset disagree')
        items.append({k: q.get(k, '') for k in ['pair_id','article_id','product_name','product_type','colour','pattern','detail_desc','body_shape','body_shape_vi']} |
                     {'original_split': old['original_split'], 'historical_label_source': old.get('label_source'),
                      'historical_ai_label_present': old.get('ai_suggested_label') in [0,1,2],
                      'independent_final_test_eligible': False,
                      'final_test_blockers': ['existing_dataset_used_in_model_development_or_exposure_unproven'],
                      'image_status': articles[str(q['article_id'])]['image_status']})
    payload = {'schema': 'fashionai-recommendation-review-v3', 'dataset_id': fingerprint,
               'items': items, 'all_pairs': [{k: r[k] for k in ['pair_id','article_id','body_shape']} for r in all_rows],
               'engine': {'id': 'fashionai-expert-styling-v1', 'type': 'existing_metadata_rule',
                          'source_path': source_rule.relative_to(ROOT).as_posix(), 'source_sha256': digest(source_rule),
                          'extracted_function_sha256': hashlib.sha256(code.encode()).hexdigest(),
                          'visual_analysis': False, 'confidence': None,
                          'warning': 'Rule đọc tên/mô tả, chưa kiểm chứng độ chính xác. Không có xác suất tin cậy.'}}
    write('data.json', payload)
    result = subprocess.run(['node', str(HERE/'infer_rules.cjs'), str(HERE/'data.json')], capture_output=True, text=True, encoding='utf-8', check=True)
    payload['suggestions'] = json.loads(result.stdout)
    write('data.json', payload)
    write('ai-suggestions.json', payload['suggestions'])
    html_payload = {**payload, 'articles': articles}
    embedded = json.dumps(html_payload, ensure_ascii=False, separators=(',',':')).replace('<','\\u003c')
    template = (HERE/'template.html').read_text(encoding='utf-8')
    for key, value in {'STYLE': (HERE/'style.css').read_text(encoding='utf-8'),
                       'PAYLOAD': embedded, 'CORE': (HERE/'review-core.js').read_text(encoding='utf-8'),
                       'APP': (HERE/'app.js').read_text(encoding='utf-8')}.items():
        template = template.replace('/*__'+key+'__*/', value)
    (HERE/'index.html').write_text(template, encoding='utf-8')
    after = {path: digest(ROOT/path) for path in before}
    changed = [path for path in before if before[path] != after[path]]
    write('input-integrity.json', {'files_checked': len(before), 'changed': changed, 'source_mutations_performed': False})
    write('build-summary.json', {'built_at_utc': datetime.now(timezone.utc).isoformat(),
                                 'dataset_id': fingerprint, 'review_pairs': len(items), 'review_articles': len(articles),
                                 'all_source_pairs': len(all_rows), 'image_status': dict(Counter(a['image_status'] for a in articles.values())),
                                 'suggestion_distribution': dict(Counter(str(s['label']) for s in payload['suggestions'].values())),
                                 'engine': payload['engine'], 'html_bytes': (HERE/'index.html').stat().st_size,
                                 'training_performed': False, 'review_decisions_auto_created': 0})
    if changed:
        raise RuntimeError('Source inputs changed during build; inspect integrity report')
    print('Built', HERE/'index.html', 'with', len(items), 'pairs; source files unchanged')


if __name__ == '__main__':
    main()
