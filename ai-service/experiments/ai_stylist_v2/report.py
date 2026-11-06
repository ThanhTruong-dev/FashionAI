"""HTML for reference predictions and attributable styling points, not accuracy."""
from collections import Counter
from html import escape
from pathlib import Path

from experiments.ai_stylist_v1.report import json_detail, link, page
from experiments.recommendation_v1.catalog import save_json


def product_table(rec):
    rows = []
    for p in rec['items']:
        a, influence = p['attributes'], p['shape_influence']
        reasons = ''.join('<li>'+escape(r['text_vi'])+'</li>' for r in p['reasons'])
        before = influence['rank_without_shape_in_top10']
        previous = str(before) if before is not None else 'Không nằm trong Top 10 khi tắt dáng'
        selection = p.get('selection_score')
        selection_text = f'{selection:.6f}' if selection is not None else 'Chưa áp dụng'
        rows.append(f'''<tr><td>{p['rank']}</td><td><b>{escape(p['name'])}</b><br><code>{escape(p['product_id'])}</code>
        <small><br>{escape(a.get('product_type_name') or '')} · {escape(a.get('colour_group_name') or '')} · {escape(a.get('graphical_appearance_name') or '')}</small>
        {json_detail('Thông tin nguồn', {'attributes': a, 'CSV_row': p['catalog_row'], 'embedding_row': p['embedding_row']})}</td>
        <td>Điểm gốc: {p['ranking_score']:.4f}<br>Điểm chọn: {selection_text}
        {json_detail('Thành phần điểm gốc', p['score_breakdown'])}{json_detail('Đa dạng hóa và độ giống ứng viên trước', p.get('diversity'))}</td>
        <td>Điểm thô do dáng: <b>{influence['additional_raw_points']:.6f}</b><br>Hạng khi tắt dáng: {escape(previous)}
        {json_detail('Quy tắc khớp', influence['matched_rules'])}</td><td><ul>{reasons}</ul></td></tr>''')
    return '<div class="table"><table><thead><tr><th>#</th><th>Sản phẩm thật</th><th>Điểm gốc / điểm chọn</th><th>Ảnh hưởng dáng tham khảo</th><th>Lý do</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table></div>'


def write_report(r, folder):
    folder = Path(folder)
    c, rec = r['classification'], r['recommendations']
    confidence = 'Không có' if c['confidence'] is None else f"{c['confidence']*100:.2f}% softmax, không phải Accuracy"
    figures = []
    for name, caption in [('rgb.png', 'Ảnh RGB'), ('pose.png', 'YOLO Pose'), ('segmentation.png', 'Segmentation'),
                          ('silhouette_256.png', 'Silhouette; không đồng nghĩa tỷ lệ đã đủ tin cậy')]:
        if name in r['assets']:
            figures.append(f'<figure><img src="{link(r["assets"][name], folder)}" alt="{escape(caption)}"><figcaption>{escape(caption)}</figcaption></figure>')
    notices = ''.join('<li>'+escape(s)+'</li>' for s in c['warning_messages_vi'])
    summary = rec['shape_influence_summary']
    html = page('FashionAI v2 — RGB → dáng tham khảo → trang phục', f'''
    <header><h1>FashionAI — Nhận diện tham khảo và gợi ý trang phục</h1><p>Ảnh: <b>{escape(Path(r['source']).name)}</b> · Trạng thái ảnh: <code>{escape(c['image_status'])}</code>.</p>
    <p>Dáng dự đoán: <b>{escape(c['predicted_shape'])}</b> · Confidence: {escape(confidence)} · Mức hỗ trợ: <b>{escape(c['reliability_level'])}</b>.</p>
    <div class="notice">Đây là dự đoán tham khảo từ RGB, chưa được kiểm chứng là dáng người thật.
    high/medium/low là mức hỗ trợ kỹ thuật chưa hiệu chỉnh; không phải tỷ lệ dự đoán đúng. Quần áo và che khuất có thể làm model nhầm.</div>
    <p>Recommendation thực sự nhận: <code>{escape(rec['request']['body_shape'])}</code>, reliability <b>{escape(rec['request']['reliability_level'])}</b>.
    Ngân sách dáng: <b>{rec['body_shape_policy']['effective_budget']:.6f}</b>. Chế độ: <code>{escape(r['recommendation_handoff']['mode'])}</code>.</p>
    <p><a href="result.json">JSON đầy đủ</a> · <a href="{link(r['legacy_v1_result'], folder)}">Trace v1 giữ nguyên</a></p></header>
    <section><h2>Ảnh và điều kiện quan sát</h2><div class="images">{''.join(figures)}</div>
    <p>Khả năng quan sát đường viền: <code>{escape(r['observability']['status'])}</code>. Quần áo ôm: <b>chưa xác minh</b>.
    Tay hoặc đường viền chưa rõ có thể làm giảm mức hỗ trợ; không tự chặn phân loại RGB khi ảnh vẫn đủ thông tin cơ bản.</p>
    {json_detail('Xử lý ảnh và bằng chứng quan sát hình thể', {'image_processing': r['image_processing'], 'shape_information': c.get('shape_information', {'visibility': 'unknown', 'basis': 'not_verified'}), 'capture_review': r.get('capture_review')})}
    {json_detail('Lý do unknown và cảnh báo ảnh', {'unknown_reasons': c['unknown_reasons'], 'input': r['image_processing']['reasons'], 'observability': r['observability']['reasons']})}
    <details><summary>Cảnh báo đầy đủ</summary><ul>{notices}</ul></details></section>
    <section><h2>Top {rec['returned_count']} sản phẩm H&amp;M</h2>
    <p>{summary['returned_products_with_shape_bonus']} sản phẩm có điểm cộng theo dáng. Top 10 đổi thứ tự hoặc thành viên khi bật dáng: <b>{summary['top10_changed_order_or_membership']}</b>.</p>
    <p>So sánh giữ nguyên sở thích/bộ lọc, chỉ tắt điểm dáng. Điểm dáng được cộng vào điểm thô trước chuẩn hóa; điểm 0–100 không phải xác suất phù hợp.
    Sở thích có ưu tiên cao hơn tổng mọi điểm phụ. Khi mô tả không khớp quy tắc, điểm dáng của sản phẩm bằng 0.</p>
    <p>Thứ tự cuối có xét độ giống sản phẩm trong cùng mức khớp sở thích. Điểm gốc được giữ nguyên nên không nhất thiết giảm dần theo hạng chọn.
    Độ giống embedding chỉ là tín hiệu thử nghiệm, không xác nhận hai ảnh sản phẩm trùng hay món đồ không phù hợp.</p>
    {json_detail('Độ đa dạng trước/sau, tập ứng viên và giới hạn', rec.get('diversity_summary'))}
    {json_detail('Yêu cầu và chính sách', {'request': rec['request'], 'policy': rec['body_shape_policy'], 'counterfactual': summary})}
    {product_table(rec)}<p>Dataset không có giá, URL ảnh hoặc tồn kho. Chỉ hiển thị thông tin gốc; không bịa ảnh sản phẩm.</p></section>
    <section><h2>Nhánh tỷ lệ độc lập</h2><p>MobileNetV3: <code>{escape(r['ratio_analysis']['status'])}</code>. Không chuyển hai tỷ lệ thành 5 dáng, không trộn điểm với ResNet18.</p>
    {json_detail('Tỷ lệ hoặc lý do bỏ qua', r['ratio_analysis'])}</section>
    <section><h2>Thử ảnh khác</h2><pre>.\\.venv\\Scripts\\python.exe -X utf8 -B .\\test_ai_stylist_v2.py --pick-image --open-report</pre>
    <p>Hộp thoại chọn ảnh chạy bằng Python local. HTML là kết quả đã xử lý, không phải API upload. Không tính Accuracy từ bộ ảnh demo chưa có nhãn thật.</p></section>''')
    with (folder/'index.html').open('x', encoding='utf-8') as f:
        f.write(html)


def write_batch_report(rows, controls, folder):
    folder = Path(folder)
    known = [x for x in rows if x['result']['predicted_shape'] != 'unknown']
    summary = {
        'runs': len(rows), 'unique_image_paths': len({x['result']['source'] for x in rows}),
        'reference_predictions': len(known), 'unknown': len(rows)-len(known),
        'reference_shape_recommendation_runs': sum(x['result']['recommendations']['body_shape_policy']['effective_budget'] > 0 for x in rows),
        'preferences_only_runs': sum(x['result']['recommendations']['body_shape_policy']['effective_budget'] == 0 for x in rows),
        'runs_with_actual_shape_bonus_in_top10': sum(x['result']['recommendations']['shape_influence_summary']['returned_products_with_shape_bonus'] > 0 for x in rows),
        'runs_with_top10_changed': sum(x['result']['recommendations']['shape_influence_summary']['top10_changed_order_or_membership'] for x in rows),
        'reliability_counts': dict(Counter(x['result']['reliability_level'] for x in known)),
        'image_status_counts': dict(Counter(x['result']['classification']['image_status'] for x in rows)),
        'all_returned_top10': all(x['result']['recommendations']['returned_count'] == 10 for x in rows),
        'runs_with_diversity': sum(x['result']['recommendations'].get('diversity_summary') is not None for x in rows),
        'groups': {}, 'accuracy_computed': False, 'training': False,
    }
    for group in sorted({x['group'] for x in rows}):
        subset = [x for x in rows if x['group'] == group]
        summary['groups'][group] = {'runs': len(subset), 'reference_predictions': sum(x['result']['predicted_shape'] != 'unknown' for x in subset),
                                    'unknown': sum(x['result']['predicted_shape'] == 'unknown' for x in subset)}
    save_json(folder/'results.json', {'summary': summary, 'cases': rows})
    save_json(folder/'five_shape_controls.json', {'meaning': 'Functional controls with supplied labels and identical preferences, NOT image predictions or accuracy', 'cases': controls})
    lines = []
    for row in rows:
        r = row['result']
        confidence = '-' if r['confidence'] is None else f"{r['confidence']:.4f}"
        s = r['recommendations']['shape_influence_summary']
        lines.append(f'''<tr><td><a href="{link(Path(row['folder'])/'index.html', folder)}">{escape(Path(r['source']).name)}</a><br><small>{escape(row['group'])}</small></td>
        <td>{escape(r['classification']['image_status'])}</td><td>{escape(r['predicted_shape'])}</td><td>{confidence}<br>{escape(r['reliability_level'])}</td>
        <td>{escape(r['recommendations']['request']['body_shape'])}<br>{s['effective_budget']:.6f}</td>
        <td>{s['returned_products_with_shape_bonus']}</td><td>{s['top10_changed_order_or_membership']}</td></tr>''')
    control_html = []
    for c in controls:
        rec = c['result']
        s = rec['shape_influence_summary']
        control_html.append(f'''<section><h2>Kiểm thử quy tắc: {escape(c['shape'])}</h2><p>Cùng sở thích; nhãn được cấp cố định chỉ để kiểm tra chức năng.
        Không phải kết quả từ ảnh. Điểm dáng tối đa: {s['effective_budget']:.6f}; {s['returned_products_with_shape_bonus']} sản phẩm có điểm dáng;
        đổi thứ tự/thành viên Top 10: {s['top10_changed_order_or_membership']}.</p>{product_table(rec)}</section>''')
    html = page('FashionAI v2 — Báo cáo end-to-end', f'''<header><h1>FashionAI — Demo 3.4 → 3.5</h1>
    <p>{summary['runs']} ảnh/lượt thử: <b>{summary['reference_predictions']}</b> dự đoán tham khảo, <b>{summary['unknown']}</b> unknown.
    <b>{summary['reference_shape_recommendation_runs']}</b> lượt bật quy tắc dáng; <b>{summary['preferences_only_runs']}</b> lượt chỉ sở thích.</p>
    <p>{summary['runs_with_actual_shape_bonus_in_top10']} lượt có sản phẩm nhận điểm dáng; {summary['runs_with_top10_changed']} lượt thay đổi Top 10 so với tắt dáng.</p>
    <div class="notice">Kiểm thử chức năng, không phải Accuracy. Nhãn và mức hỗ trợ là tham khảo chưa kiểm chứng.
    Ảnh tổng hợp AI không có nhãn/số đo thật. Không khẳng định model chính xác hơn sau thay đổi chính sách.</div>
    <p><a href="results.json">JSON từng ảnh</a> · <a href="five_shape_controls.json">Kiểm thử 5 quy tắc</a> · <a href="run_config.json">Cấu hình</a> · <a href="integrity.json">Checksum</a></p></header>
    <section><div class="table"><table><thead><tr><th>Ảnh (bấm để xem)</th><th>Trạng thái</th><th>Dự đoán</th><th>Softmax / mức hỗ trợ</th><th>Nhãn vào engine / ngân sách</th><th>Sản phẩm có điểm dáng</th><th>Top 10 thay đổi</th></tr></thead>
    <tbody>{''.join(lines)}</tbody></table></div>{json_detail('Thống kê', summary)}</section>{''.join(control_html)}''')
    with (folder/'index.html').open('x', encoding='utf-8') as f:
        f.write(html)
    return summary
