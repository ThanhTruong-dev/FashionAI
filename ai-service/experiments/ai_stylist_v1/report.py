"""Local HTML results, linked to existing trace images; no product assets invented."""
from collections import Counter
from html import escape
import json
import os
from pathlib import Path
from urllib.parse import quote

from experiments.recommendation_v1.catalog import save_json

STYLE = '''body{font:16px/1.55 system-ui,sans-serif;background:#eef2f6;color:#172c42;max-width:1400px;margin:auto;padding:22px}
header,section{background:white;border-radius:12px;padding:22px;margin-bottom:18px}h1{font-size:28px}h2{font-size:22px}
.notice{padding:14px;background:#fff1d3;border-left:5px solid #ad7608}a{color:#165ca3}code,pre{overflow-wrap:anywhere}
.images{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px}figure{margin:0}img{width:100%;height:360px;object-fit:contain;background:#dce4ea;border-radius:8px}
figcaption{color:#42576e;font-size:14px}table{width:100%;border-collapse:collapse}td,th{text-align:left;vertical-align:top;padding:12px;border-bottom:1px solid #dce4ea;overflow-wrap:anywhere}
td:first-child{white-space:nowrap}.table{overflow:auto}small{color:#52667b}pre{white-space:pre-wrap;font-size:13px}details{margin-top:10px}
ul{padding-left:20px}@media(max-width:650px){body{padding:8px}header,section{padding:15px}img{height:300px}}'''


def link(path, folder):
    return quote(os.path.relpath(Path(path).resolve(), Path(folder).resolve()).replace('\\', '/'), safe='/')


def page(title, body):
    return ('<!doctype html><html lang="vi"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{escape(title)}</title><style>{STYLE}</style></head><body>{body}</body></html>')


def json_detail(title, data):
    return f'<details><summary>{escape(title)}</summary><pre>{escape(json.dumps(data, ensure_ascii=False, indent=2))}</pre></details>'


def write_report(result, folder):
    folder = Path(folder)
    body, processing = result['body_shape'], result['image_processing']
    old = body['legacy_final']
    confidence = old.get('uncalibrated_softmax')
    confidence_text = f'{confidence*100:.2f}% (softmax chưa hiệu chỉnh)' if confidence is not None else 'Không chạy / không có'
    candidate = body['research_candidate'] or 'Không có'
    images = []
    for name, label in [('rgb.png', 'Ảnh RGB đã chỉnh hướng EXIF'), ('pose.png', 'YOLO Pose'),
                        ('segmentation.png', 'YOLO Segmentation'), ('silhouette_256.png', 'Silhouette, không đồng nghĩa đã chạy MobileNetV3')]:
        if name in result['assets']:
            images.append(f'<figure><img src="{link(result["assets"][name], folder)}" alt="{escape(label)}"><figcaption>{escape(label)}</figcaption></figure>')
    if not images:
        images.append('<p>Không đọc được ảnh đầu vào; xem lý do bên dưới. Gợi ý vẫn dựa trên sở thích.</p>')
    products = []
    for item in result['recommendations']['items']:
        attrs = item['attributes']
        reasons = ''.join('<li>'+escape(r['text_vi'])+'</li>' for r in item['reasons'])
        properties = '<br>'.join(escape(k)+': '+escape(attrs.get(v) or 'Không có trong nguồn') for k, v in
                                [('Loại', 'product_type_name'), ('Màu', 'colour_group_name'), ('Họa tiết', 'graphical_appearance_name')])
        products.append(f'''<tr><td>{item['rank']}</td><td><b>{escape(item['name'])}</b><br><code>{escape(item['product_id'])}</code>
        <details><summary>Thông tin nguồn</summary><p>{escape(attrs.get('detail_desc') or 'Thiếu mô tả')}</p>
        <small>Dòng CSV {item['catalog_row']} = embedding {item['embedding_row']} (từ 0).</small></details></td>
        <td>{properties}</td><td>{item['ranking_score']:.3f}{json_detail('Thành phần điểm', item['score_breakdown'])}</td><td><ul>{reasons}</ul></td></tr>''')
    bridge = result['recommendation_handoff']
    ratio = result['ratio_analysis']
    warnings = ''.join('<li>'+escape(s)+'</li>' for s in result['limitations'])
    reasons = ''.join('<li>'+escape(r.get('message', r['code']))+'</li>' for r in result['observability']['reasons'])
    html = page('FashionAI — Ảnh → gợi ý trang phục', f'''
    <header><h1>FashionAI — Ảnh → phân tích → gợi ý Top 10</h1><p>Ảnh: <b>{escape(Path(result['source']).name)}</b></p>
    <p>Trạng thái ảnh: <code>{escape(processing['status'])}</code> · Tổng xử lý: {result['elapsed_seconds']:.2f} giây.</p>
    <div class="notice"><b>Nhãn dùng để gợi ý: {escape(bridge['effective_shape'])}.</b>
    Chế độ: <code>{escape(bridge['mode'])}</code>. Nhãn ứng viên/debug chưa được coi là nhãn xác nhận.
    Nếu ảnh bị từ chối, các sản phẩm phía dưới vẫn có thể được gợi ý theo sở thích; đây không phải xác nhận ảnh hợp lệ.</div>
    <p><a href="result.json">JSON đầy đủ</a></p></header>
    <section><h2>Ảnh và phân tích</h2><div class="images">{''.join(images)}</div>
    <p>RGB có chạy: <b>{processing['rgb_invoked']}</b> · Nhãn công bố: <b>{escape(body['label'])}</b> · Đã xác nhận: <b>{body['trusted']}</b>.</p>
    <p>Ứng viên ResNet18 (nghiên cứu): <b>{escape(candidate)}</b>. Điểm cao nhất: {escape(confidence_text)}.</p>
    <p>Quan sát đường viền: <code>{escape(result['observability']['status'])}</code>. Đây không phải bộ xác nhận quần áo ôm hay hình thể thật.</p>
    <ul>{reasons}</ul>{json_detail('Lý do quyết định ảnh và chuyển nhãn', {'image_reasons': processing['reasons'], 'handoff': bridge})}
    {json_detail('Các điểm ResNet18 — chỉ để kiểm tra', body['debug_prediction'])}</section>
    <section><h2>Nhánh tỷ lệ MobileNetV3</h2><p>Trạng thái: <code>{escape(ratio['status'])}</code>.
    Không suy ra 5 dáng từ hai tỷ lệ; không cộng điểm với ResNet18.</p>{json_detail('Tỷ lệ hoặc lý do bỏ qua', ratio)}</section>
    <section><h2>{result['recommendations']['returned_count']} sản phẩm H&amp;M</h2>
    <p>Điểm là thứ hạng theo yêu cầu, không phải xác suất phù hợp. Không có ảnh, giá hoặc tồn kho sản phẩm trong CSV.</p>
    {json_detail('Sở thích, bộ lọc và chính sách xếp hạng', result['recommendations']['request'])}
    <div class="table"><table><thead><tr><th>#</th><th>Sản phẩm</th><th>Thuộc tính</th><th>Điểm</th><th>Lý do</th></tr></thead><tbody>{''.join(products)}</tbody></table></div>
    {json_detail('Cảnh báo gợi ý', result['recommendations']['warnings'])}</section>
    <section><h2>Thử ảnh khác trên laptop</h2><p>Chạy lệnh sau từ thư mục <code>ai-service</code> để chọn ảnh bằng hộp thoại và mở báo cáo mới:</p>
    <pre>.\\.venv\\Scripts\\python.exe -X utf8 -B .\\test_ai_stylist.py --pick-image --open-report</pre>
    <p>Trang HTML này hiển thị kết quả đã chạy. Việc chọn và xử lý ảnh mới được thực hiện bằng chương trình Python trên máy; không gửi ảnh lên máy chủ.</p></section>
    <section><h2>Giới hạn</h2><ul>{warnings}</ul></section>''')
    with (folder/'index.html').open('x', encoding='utf-8') as stream:
        stream.write(html)


def write_batch_report(rows, folder):
    folder = Path(folder)
    summary = {'cases': len(rows), 'rgb_processed': sum(r['result']['image_processing']['rgb_invoked'] for r in rows),
               'image_status_counts': dict(Counter(r['result']['image_processing']['status'] for r in rows)),
               'handoff_counts': dict(Counter(r['result']['recommendation_handoff']['mode'] for r in rows)),
               'recommendations': sum(r['result']['recommendations']['returned_count'] for r in rows),
               'all_returned_top10': all(r['result']['recommendations']['returned_count'] == 10 for r in rows),
               'accuracy_computed': False, 'training': False}
    save_json(folder/'results.json', {'summary': summary, 'cases': rows})
    lines = []
    for row in rows:
        r = row['result']
        lines.append(f'''<tr><td><a href="{link(Path(row['folder'])/'index.html', folder)}">{escape(row['name'])}</a></td>
        <td>{escape(Path(r['source']).name)}</td><td>{escape(r['image_processing']['status'])}</td>
        <td>{escape(r['body_shape']['research_candidate'] or 'unknown')}</td><td>{escape(r['observability']['status'])}</td>
        <td>{escape(r['recommendation_handoff']['effective_shape'])}</td><td>{r['recommendations']['returned_count']}</td></tr>''')
    text = page('FashionAI — Tổng hợp thử nghiệm', f'''<header><h1>FashionAI — Kết quả toàn pipeline</h1>
    <p>{summary['cases']} lượt thử · {summary['rgb_processed']} lượt chạy ResNet18 · {summary['recommendations']} gợi ý sản phẩm.</p>
    <div class="notice">Nhãn ứng viên nghiên cứu không phải nhãn đã xác nhận. Không tính Accuracy/MAE từ các ảnh này.
    Không có ảnh sản phẩm hoặc giá được tạo thêm.</div><p><a href="results.json">JSON</a> · <a href="run_config.json">Cấu hình và checksum</a> · <a href="integrity.json">Kiểm tra nguồn không đổi</a></p></header>
    <section><p>Bấm tên lượt thử để xem ảnh, kết quả phân tích và Top 10 cạnh nhau.</p><div class="table"><table><thead><tr>
    <th>Lượt thử</th><th>Ảnh</th><th>Trạng thái ảnh</th><th>Ứng viên/debug</th><th>Quan sát</th><th>Nhãn dùng gợi ý</th><th>Sản phẩm</th>
    </tr></thead><tbody>{''.join(lines)}</tbody></table></div></section>''')
    with (folder/'index.html').open('x', encoding='utf-8') as stream:
        stream.write(text)
    return summary
