"""Local HTML/CSV comparison; no external assets and no accuracy calculation."""
from collections import Counter
import csv
from html import escape
from pathlib import Path
from urllib.parse import quote

from experiments.rgb_bodym_v1.pipeline import read_json, write_json
from experiments.rgb_shape_flexible_v1.pipeline import LIMITATIONS

LABELS = {'apple': 'Quả táo', 'pear': 'Quả lê', 'hourglass': 'Đồng hồ cát',
          'rectangle': 'Chữ nhật', 'inverted_triangle': 'Tam giác ngược', 'unknown': 'Chưa đủ căn cứ'}
STATUS = {'research_rgb_candidate': 'Ứng viên RGB nghiên cứu', 'processed_unknown': 'Đã chạy RGB — unknown',
          'input_rejected': 'Từ chối đầu vào', 'input_error': 'Không đọc được ảnh'}


def write_report(rows, root):
    root = Path(root)
    processed = [r for r in rows if r.get('rgb_invoked')]
    old_ok = [r for r in rows if r.get('old_pipeline_comparison', {}).get('would_run_mobilenet')]
    added = [r for r in processed if not r['old_pipeline_comparison']['would_run_mobilenet']]
    ratio_ok = [r for r in rows if r.get('ratio_analysis', {}).get('silhouette_fed_to_model')]
    final_counts = dict(Counter(r['final']['status'] for r in rows))
    skips = Counter(code for r in rows for code in r.get('ratio_analysis', {}).get('skip_reasons', []))
    summary = {'input_files': len(rows), 'unique_input_hashes': len({r.get('source_sha256', r['source']) for r in rows}),
               'rgb_processed': len(processed), 'old_ratio_pipeline_eligible': len(old_ok),
               'additional_rgb_processed_when_old_ratio_rejected': len(added),
               'additional_sources': [r['source'] for r in added], 'mobilenet_processed': len(ratio_ok),
               'final_status_counts': final_counts, 'ratio_skip_reason_counts': dict(skips),
               'not_an_accuracy_comparison': True, 'independent_people_count_unknown': True,
               'true_measurements_available': False, 'thresholds_tuned_on_this_batch': False,
               'no_testA_testB_or_old_classifier_test_inference': True,
               'comparison': 'identical detections and declarations; legacy ratio admission vs new RGB admission',
               'limitations': LIMITATIONS}
    table = []
    for r in rows:
        f = r['final']
        ratio = r.get('ratio_analysis', {})
        pred = ratio.get('prediction') or {}
        table.append({'source': r['source'], 'rgb_invoked': r.get('rgb_invoked', False),
                      'rgb_top_class': f.get('tentative_rgb_top_class'),
                      'uncalibrated_softmax': f.get('uncalibrated_softmax'), 'top2_gap': f.get('top2_gap'),
                      'final_status': f['status'], 'final_label': f['label'], 'final_reasons': ';'.join(f['reasons']),
                      'ratios_status': ratio.get('status'), 'waist_hip': pred.get('ratios', {}).get('waist_hip'),
                      'chest_hip': pred.get('ratios', {}).get('chest_hip'),
                      'ratios_skip_reasons': ';'.join(ratio.get('skip_reasons', [])),
                      'old_ratio_eligible': r.get('old_pipeline_comparison', {}).get('would_run_mobilenet'),
                      'result_folder': r.get('output_folder')})
    with (root/'predictions.csv').open('x', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    write_json(root/'summary.json', summary)
    write_json(root/'results.json', rows)
    cards = []
    for r in rows:
        f, rgb = r['final'], r.get('rgb_prediction')
        ratio = r.get('ratio_analysis', {})
        folder = Path(r['output_folder']) if r.get('output_folder') else None
        images = []
        for filename, title in [('rgb.png', 'RGB gốc (đã xử lý EXIF)'), ('rgb_resnet_input.png', 'RGB → ResNet18 (224px)'),
                                ('pose.png', 'YOLO Pose'), ('segmentation.png', 'Segmentation'),
                                ('silhouette_256.png', 'Silhouette 256px — '+('đã chạy MobileNetV3' if ratio.get('silhouette_fed_to_model') else 'chỉ xem, chưa đưa vào model'))]:
            if folder is not None and (folder/filename).is_file():
                url = quote((folder/filename).relative_to(root).as_posix())
                images.append(f'<figure><a href="{url}"><img loading="lazy" src="{url}" alt="{escape(title)}"></a><figcaption>{escape(title)}</figcaption></figure>')
        if rgb:
            scores = ''.join(f'<tr><td>{escape(LABELS[k])} ({k})</td><td>{v:.2%}</td></tr>' for k, v in sorted(rgb['scores'].items(), key=lambda t: -t[1]))
            rgb_html = f'<table><caption>Softmax RGB chưa hiệu chỉnh</caption><tbody>{scores}</tbody></table>'
        else:
            rgb_html = '<p>Không chạy ResNet18.</p>'
        if ratio.get('prediction'):
            p = ratio['prediction']
            ratio_html = f'<p>Eo/hông: <b>{p["ratios"]["waist_hip"]:.4f}</b>; Ngực/hông: <b>{p["ratios"]["chest_hip"]:.4f}</b>.</p>'
            if p.get('intervals'):
                ratio_html += '<p>Khoảng dự đoán từ BodyM chỉ để tham khảo; độ phủ trên RGB chưa biết.</p>'
                ratio_html += '<pre>'+escape(str(p['intervals']['values']))+'</pre>'
        else:
            ratio_html = '<p><b>Bỏ qua tỷ lệ:</b> '+escape(', '.join(ratio.get('skip_reasons', [])) or 'không có dữ liệu')+'</p>'
        caution = r.get('rgb_quality', {}).get('warnings', [])
        link = '' if folder is None else f'<a href="{quote((folder/"result.json").relative_to(root).as_posix())}">JSON chi tiết</a>'
        note = ''
        if folder is not None and (folder/'capture_review.json').is_file():
            observation = read_json(folder/'capture_review.json')
            note = '<p><b>Ghi chú quan sát ảnh:</b> '+escape(observation.get('notes', ''))+'</p>'
        cards.append(f'''<article data-status="{escape(f['status'])}">
          <h2>{escape(Path(r['source']).name)} — {escape(STATUS[f['status']])}</h2>
          <p><b>Nhãn cuối thử nghiệm:</b> {escape(LABELS[f['label']])} ({escape(f['label'])}).
          <b>Lý do:</b> {escape(', '.join(f['reasons']) or 'qua ngưỡng kỹ thuật, vẫn chưa xác thực dáng thật')}.</p>
          <p>Khai báo quan sát: {escape(str(r.get('declarations', {})))}. {link}</p>{note}
          <div class="pictures">{''.join(images)}</div>
          <div class="branches"><section><h3>Nhánh RGB</h3>{rgb_html}<p>Điểm cao vẫn có thể sai. Không cộng điểm với MobileNetV3.</p></section>
          <section><h3>Nhánh tỷ lệ độc lập</h3>{ratio_html}<p>Không dùng hai tỷ lệ để suy ra nhãn 5 dáng.</p></section></div>
          <details><summary>Cảnh báo đầu vào</summary><p>{escape('; '.join(caution))}</p></details>
        </article>''')
    all_warnings = ''.join('<li>'+escape(s)+'</li>' for s in LIMITATIONS)
    html = f'''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>FashionAI — RGB và tỷ lệ độc lập</title><style>
    body{{font:16px/1.5 system-ui,sans-serif;background:#edf2f7;color:#142335;max-width:1500px;margin:auto;padding:24px}}
    h1{{font-size:28px}}h2{{font-size:21px}}article,header{{background:white;border-radius:12px;padding:22px;margin-bottom:20px}}
    .notice{{border-left:5px solid #cb8713;background:#fff5d9;padding:16px}}.pictures{{display:flex;flex-wrap:wrap;gap:12px}}
    figure{{margin:0;width:210px}}img{{height:270px;max-width:100%;object-fit:contain;background:#e4e8ed}}figcaption{{font-size:13px}}
    .branches{{display:grid;grid-template-columns:1fr 1fr;gap:24px}}td{{padding:4px 18px 4px 0}}caption{{text-align:left;font-weight:bold}}
    button{{padding:9px;margin:4px;cursor:pointer}}pre{{white-space:pre-wrap}}@media(max-width:700px){{.branches{{display:block}}}}
    </style><header><h1>FashionAI: phân loại RGB và tỷ lệ là hai nhánh độc lập</h1>
    <p>{len(rows)} tệp thử, chưa xác minh số người độc lập. RGB đã chạy: <b>{len(processed)}</b>;
    pipeline tỷ lệ cũ đủ điều kiện: <b>{len(old_ok)}</b>; thêm <b>{len(added)}</b> tệp chạy RGB khi nhánh cũ từ chối.
    MobileNetV3 thực sự chạy: <b>{len(ratio_ok)}</b>.</p>
    <p>Trạng thái: {escape(str(final_counts))}. Đây là khả năng xử lý phần mềm, không phải độ chính xác.</p>
    <div class="notice"><b>Nhận định nghiên cứu, chưa xác thực trên ảnh người dùng.</b><ul>{all_warnings}</ul></div>
    <p><a href="predictions.csv">Bảng CSV</a> · <a href="results.json">Kết quả JSON</a> · <a href="summary.json">Thống kê</a></p>
    <div id="filters"><button data-filter="all">Tất cả</button><button data-filter="research_rgb_candidate">Ứng viên RGB</button>
    <button data-filter="processed_unknown">Unknown</button><button data-filter="input_rejected">Từ chối đầu vào</button></div></header>
    {''.join(cards)}<script>document.querySelectorAll('[data-filter]').forEach(b=>b.addEventListener('click',()=>{{
    document.querySelectorAll('article').forEach(a=>a.hidden=b.dataset.filter!=='all'&&a.dataset.status!==b.dataset.filter);
    }}));</script></html>'''
    (root/'index.html').write_text(html, encoding='utf-8')
    return summary
