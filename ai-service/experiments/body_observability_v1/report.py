"""Local review UI: region evidence and mask, never trusted shape conclusions."""
from collections import Counter
from html import escape
from pathlib import Path
from urllib.parse import quote

from experiments.rgb_bodym_v1.pipeline import write_json

REGION_NAMES = {'shoulder_proxy': 'Vai (proxy)', 'waist_proxy': 'Eo (proxy)', 'hip_proxy': 'Hông (proxy)'}


def write_report(records, folder):
    folder = Path(folder)
    summary = {'input_count': len(records), 'observability_counts': dict(Counter(r['check']['status'] for r in records)),
               'shape_debug_available': sum(r['debug_rgb'] is not None for r in records),
               'trusted_shape_conclusions': 0, 'mobilenet_invoked': 0, 'training': False,
               'accuracy_or_mae_computed': False, 'thresholds_tuned_on_test_images': False,
               'reason_counts_overlap': dict(Counter(code for r in records for code in {x['code'] for x in r['check']['reasons']})),
               'suitable_meaning': 'provisional visible CLOTHED contour support, not fitted clothes or true anatomy',
               'report': str(folder/'index.html')}
    # Always list all three states even when the batch has zero examples of a state.
    for state in ('suitable', 'unsuitable', 'uncertain'):
        summary['observability_counts'].setdefault(state, 0)
    write_json(folder/'summary.json', summary)
    write_json(folder/'results.json', records)
    cards = []
    for r in records:
        target, check = Path(r['output_folder']), r['check']
        images = []
        for file, title in [('rgb.png', 'Ảnh RGB'), ('segmentation.png', 'Segmentation'), ('mask_debug.png', 'Mask + vùng quan sát'),
                            ('observability_debug.png', 'RGB + keypoint tay + vùng proxy')]:
            if (target/file).is_file():
                path = quote((target/file).relative_to(folder).as_posix())
                images.append(f'<figure><a href="{path}"><img src="{path}" loading="lazy" alt="{escape(title)}"></a><figcaption>{escape(title)}</figcaption></figure>')
        regions = ''.join(f'<tr><td>{REGION_NAMES[name]}</td><td>{b["status"]}</td><td>{escape(b["arm_relationship"])}</td><td>{escape(", ".join(b["reasons"]) or "Đường viền quan sát được về kỹ thuật")}</td></tr>'
                          for name, b in check['regions'].items())
        reasons = ''.join(f'<li><code>{escape(e["code"])}</code>{" — "+REGION_NAMES.get(e["region"],e["region"]) if e["region"] else ""}: {escape(e["message"])}</li>' for e in check['reasons'])
        debug = '<p>Không có dự đoán RGB debug.</p>'
        if r['debug_rgb']:
            f = r['debug_rgb']['previous_final']
            debug = f'<details><summary>ResNet18 — chỉ debug, không phải kết luận</summary><p>{escape(f.get("tentative_rgb_top_class", "unknown"))} / softmax chưa hiệu chỉnh {f.get("uncalibrated_softmax", 0):.2%}. Điểm này không tham gia kiểm tra khả năng quan sát.</p></details>'
        result_link = quote((target/'result.json').relative_to(folder).as_posix())
        candidate = r['shape_result']['research_candidate']
        cards.append(f'''<article data-state="{check['status']}"><h2>{escape(Path(r['source']).name)} — <span class="{check['status']}">{check['status']}</span></h2>
        <p><b>Kết quả hình thể: unknown; chưa có kết luận đáng tin cậy.</b> {"Ứng viên nghiên cứu riêng: "+escape(candidate)+" (chưa xác thực)." if candidate else "Dự đoán RGB chỉ được giữ ở phần debug."}</p>
        <div class="images">{''.join(images)}</div><ul>{reasons or '<li>Ba dải đường viền có hỗ trợ kỹ thuật; chưa xác nhận trang phục ôm hay đường viền cơ thể thật.</li>'}</ul>
        <table><thead><tr><th>Vùng</th><th>Trạng thái vùng</th><th>Tay / thân</th><th>Dấu hiệu</th></tr></thead><tbody>{regions}</tbody></table>
        {debug}<p><a href="{result_link}">JSON: vùng, sự kiện tay, lý do và provenance</a></p></article>''')
    counts = summary['observability_counts']
    html = f'''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>FashionAI — kiểm tra khả năng quan sát</title><style>
    body{{font:16px/1.5 system-ui,sans-serif;background:#edf2f7;color:#1a2d42;max-width:1540px;margin:auto;padding:22px}}header,article{{background:white;border-radius:12px;padding:22px;margin-bottom:18px}}
    h1{{font-size:28px}}h2{{font-size:21px}}.notice{{border-left:5px solid #bd8316;background:#fff3da;padding:14px}}.images{{display:flex;flex-wrap:wrap;gap:10px}}
    figure{{margin:0;width:260px}}img{{height:265px;max-width:260px;object-fit:contain;background:#e6ebf0}}figcaption{{font-size:13px}}th,td{{text-align:left;padding:9px;border-bottom:1px solid #dce5ed;vertical-align:top}}
    table{{width:100%;font-size:13px;overflow-wrap:anywhere}}button{{padding:8px;margin:4px;cursor:pointer}}.suitable{{color:#087747}}.uncertain{{color:#936211}}.unsuitable{{color:#b32d39}}code{{font-size:13px}}
    @media(max-width:700px){{table{{display:block;overflow-x:auto}}}}
    </style><header><h1>Kiểm tra tự động khả năng quan sát — thử nghiệm riêng</h1>
    <p>{len(records)} ảnh: <b>suitable {counts['suitable']} · unsuitable {counts['unsuitable']} · uncertain {counts['uncertain']}</b>.</p>
    <div class="notice"><b>Không phải bộ nhận diện trang phục rộng đã được kiểm chứng.</b>
    suitable chỉ cho biết ba dải đường viền người mặc đồ có hỗ trợ về kỹ thuật; không xác nhận cơ thể thật hoặc độ ôm trang phục.
    unsuitable/uncertain không công bố nhãn dáng người; RGB có thể xem trong debug. Softmax không được dùng làm bằng chứng kiểm tra.
    Nếu đây là 15 ảnh AI, chỉ dùng để kiểm tra kỹ thuật; không tính Accuracy/MAE hoặc chọn ngưỡng.</div>
    <p>Vàng: vai, xanh lá: eo proxy, xanh dương: hông. Điểm đỏ: tay và thân cùng đoạn mask, chưa chứng minh đường viền bị che ở đâu.
    Không xóa tay, không vẽ eo/hông bị che. Chưa tự cho MobileNetV3 chạy.</p>
    <p><a href="summary.json">Thống kê</a> · <a href="results.json">Kết quả</a> · <a href="run_config.json">Cấu hình đã khóa</a></p>
    <div><button data-filter="all">Tất cả</button><button data-filter="suitable">suitable</button><button data-filter="uncertain">uncertain</button><button data-filter="unsuitable">unsuitable</button></div></header>
    {''.join(cards)}<script>document.querySelectorAll('[data-filter]').forEach(b=>b.addEventListener('click',()=>{{
    document.querySelectorAll('article').forEach(a=>a.hidden=b.dataset.filter!=='all'&&a.dataset.state!==b.dataset.filter)}}));</script></html>'''
    (folder/'index.html').write_text(html, encoding='utf-8')
    return summary
