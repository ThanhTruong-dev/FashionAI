"""Standalone HTML/JSON product review. No fabricated product pictures/prices."""
from html import escape
import json
from pathlib import Path

from experiments.recommendation_v1.catalog import HERE, ROOT, load_json, save_json

LABELS = {'apple': 'Quả táo', 'pear': 'Quả lê', 'hourglass': 'Đồng hồ cát', 'rectangle': 'Chữ nhật',
          'inverted_triangle': 'Tam giác ngược', 'unknown': 'Chưa dùng dáng người'}


def write_report(scenarios, folder, checks, catalog):
    folder = Path(folder)
    audit = load_json(HERE/'catalog_audit.json')
    summary = {'catalog_products': len(catalog.rows), 'embedding_shape': list(catalog.embeddings.shape),
               'scenarios': len(scenarios), 'recommendations_returned': sum(x['result']['returned_count'] for x in scenarios),
               'training_run': False, 'api_or_website_integrated': False, 'checks': checks,
               'catalog_alignment_status': audit['alignment_status'],
               'scenario_counts': {s['scenario']: s['result']['returned_count'] for s in scenarios}}
    save_json(folder/'summary.json', summary)
    save_json(folder/'results.json', {'summary': summary, 'scenarios': scenarios})
    save_json(folder/'catalog_audit.json', audit)
    sections = []
    for number, scenario in enumerate(scenarios):
        result = scenario['result']
        rows = []
        for item in result['items']:
            attrs = item['attributes']
            reasons = ''.join('<li>'+escape(r['text_vi'])+'</li>' for r in item['reasons'])
            source = f"CSV row {item['catalog_row']} = embedding row {item['embedding_row']} (tính từ 0)"
            detail = escape(attrs.get('detail_desc') or 'Dataset thiếu mô tả cho sản phẩm này.')
            breakdown = escape(json.dumps(item['score_breakdown'], ensure_ascii=False, indent=2))
            rows.append(f'''<tr><td>{item['rank']}</td><td><b>{escape(item['name'])}</b><br><code>{item['product_id']}</code><br><small>Nhóm mẫu: {item['product_code']}</small></td>
            <td>{escape(attrs['product_type_name'] or 'Chưa có')}<br>Màu: {escape(attrs['colour_group_name'] or 'Chưa có')}<br>Họa tiết: {escape(attrs['graphical_appearance_name'] or 'Chưa có')}<br><small>{escape(attrs['index_group_name'] or '')}</small></td>
            <td class="score">{item['ranking_score']:.3f}<details><summary>Các thành phần điểm</summary><pre>{breakdown}</pre></details></td>
            <td><ul>{reasons}</ul><details><summary>Mô tả và ánh xạ nguồn</summary><p>{detail}</p><p>{escape(source)}</p></details></td></tr>''')
        policy = result['body_shape_policy']
        title = LABELS.get(scenario['scenario'], scenario['scenario'].replace('_', ' '))
        warnings = ''.join('<li>'+escape(s)+'</li>' for s in result['warnings'])
        request = escape(json.dumps(result['request'], ensure_ascii=False, indent=2))
        sections.append(f'''<section data-scenario="{number}" {'hidden' if number else ''}><h2>{escape(title)} — {result['returned_count']} sản phẩm</h2>
        <p>Ứng viên sau bộ lọc: {result['eligible_products']:,}. Điểm dáng người tối đa trước chuẩn hóa: <b>{policy['effective_budget']:.4f}</b>.
        Chính sách: <code>{escape(policy['reason'])}</code>.</p><details><summary>Sở thích và bộ lọc đầu vào</summary><pre>{request}</pre></details>
        <div class="table"><table><thead><tr><th>#</th><th>Sản phẩm H&amp;M</th><th>Thuộc tính nguồn</th><th>Điểm xếp hạng</th><th>Lý do gợi ý</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
        <details><summary>Giới hạn của lần gợi ý</summary><ul>{warnings}</ul></details></section>''')
    options = ''.join(f'<option value="{i}">{escape(LABELS.get(s["scenario"], s["scenario"].replace("_", " ")))}</option>' for i, s in enumerate(scenarios))
    html = f'''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>FashionAI — Recommendation Engine 3.5</title><style>
    body{{font:16px/1.5 system-ui,sans-serif;color:#172c42;background:#edf2f7;max-width:1500px;margin:auto;padding:24px}}
    header,section{{background:white;border-radius:12px;margin-bottom:18px;padding:24px}}h1{{font-size:29px}}h2{{font-size:23px}}
    .notice{{padding:14px;background:#fff2d6;border-left:5px solid #b67d0c}}select{{padding:9px;font:inherit;max-width:100%}}
    table{{width:100%;border-collapse:collapse;table-layout:fixed}}td,th{{padding:13px;text-align:left;vertical-align:top;border-bottom:1px solid #dce4ec;overflow-wrap:anywhere}}
    th:first-child{{width:28px}}th:nth-child(2){{width:200px}}th:nth-child(3){{width:180px}}th:nth-child(4){{width:140px}}
    .score{{font-variant-numeric:tabular-nums;font-weight:600}}small{{color:#50657b}}pre{{white-space:pre-wrap;font-size:12px;font-weight:400}}ul{{padding-left:20px}}li{{margin-bottom:6px}}
    details{{margin-top:10px}}a{{color:#165ba7}}@media(max-width:900px){{body{{padding:10px}}.table{{overflow:auto}}table{{min-width:1100px}}}}
    </style><header><h1>FashionAI — Top 10 từ dữ liệu H&amp;M</h1>
    <p>{summary['catalog_products']:,} sản phẩm trong CSV, embedding {summary['embedding_shape'][0]:,} × {summary['embedding_shape'][1]}.
    {len(scenarios)} kịch bản, {summary['recommendations_returned']} kết quả gợi ý.</p>
    <div class="notice"><b>Không có giá, ảnh hoặc tồn kho trong nguồn CSV này.</b> Báo cáo hiển thị thông tin sản phẩm thật trong dataset, không tạo URL ảnh hay giá bán.
    Điểm 0–100 là điểm xếp hạng trong từng yêu cầu, không phải phần trăm phù hợp hoặc độ chính xác; không so sánh trực tiếp điểm giữa các yêu cầu khác nhau.
    Quy tắc dáng người là tham khảo phong cách. Sở thích có trọng số cao hơn toàn bộ điểm phụ cộng lại.</div>
    <p>Phạm vi mặc định: quần áo thân trên, thân dưới, toàn thân; loại nhóm Baby/Children. Có thể lọc theo nhóm đối tượng trong dataset.</p>
    <p>Ánh xạ dòng được hỗ trợ bởi code xuất notebook và khóa checksum, chưa được tính lại từ ảnh H&amp;M gốc. Không train thêm model.</p>
    <p><a href="results.json">JSON đầy đủ</a> · <a href="summary.json">Kết quả kiểm tra</a> · <a href="catalog_audit.json">Bằng chứng ánh xạ</a> · <a href="vocabulary.json">Giá trị thuộc tính hợp lệ</a> · <a href="run_config.json">Cấu hình</a></p>
    <label for="scenario">Xem kịch bản:</label> <select id="scenario">{options}</select></header>{''.join(sections)}
    <script>document.querySelector('#scenario').addEventListener('change',e=>{{document.querySelectorAll('[data-scenario]').forEach(s=>s.hidden=s.dataset.scenario!==e.target.value)}});</script></html>'''
    (folder/'index.html').write_text(html, encoding='utf-8')
    return summary
