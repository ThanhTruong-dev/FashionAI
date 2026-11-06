"""Aggregate SAVED predictions only. No model imports/inference or source writes."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
INPUT = ROOT/'uploads/FashionAI_15_anh_test'
RUNS = ROOT/'uploads/rgb_shape_flexible_v1'
LABELS = {'apple': 'Quả táo', 'pear': 'Quả lê', 'hourglass': 'Đồng hồ cát',
          'rectangle': 'Chữ nhật', 'inverted_triangle': 'Tam giác ngược', 'unknown': 'Unknown'}
REASONS = {
    'view_unconfirmed': 'Chưa xác nhận góc nhìn chính diện',
    'clothing_unconfirmed': 'Chưa xác nhận trang phục đủ ôm để phân tích đường viền',
    'arms_touch_analysis_band': 'Tay nằm trong đoạn mask liên tục của dải đo',
    'arms_occlude_torso': 'Có dấu hiệu tay che vùng thân',
    'frame_clipped': 'Người/mask chạm mép hoặc có dấu hiệu bị cắt',
    'keypoints_outside_mask': 'Có keypoint không được mask hỗ trợ',
    'possible_side_view_or_twist': 'Có dấu hiệu nghiêng hoặc xoay thân',
    'outline_unstable': 'Đường viền trong dải đo không ổn định',
    'outline_ambiguous': 'Đường viền khó phân biệt với tay/trang phục/mask lỗi',
    'ambiguous_rgb_softmax': 'Softmax lớp đầu thấp hơn ngưỡng kỹ thuật',
    'ambiguous_rgb_top2_gap': 'Chênh lệch hai lớp đầu thấp hơn ngưỡng kỹ thuật',
}


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def relative(path):
    return Path(path).resolve().relative_to(ROOT).as_posix()


def url(path):
    return quote(os.path.relpath(Path(path).resolve(), HERE).replace('\\', '/'), safe='/')


def dump(path, data):
    with path.open('x', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')


def main():
    outputs = ['index.html', 'REPORT_VI.md', 'summary.json', 'provenance.json']
    if any((HERE/name).exists() for name in outputs):
        raise ValueError('Report already exists; do not overwrite old analysis')
    manifest = read(INPUT/'manifest.json')
    expected = {(INPUT/x['file']).resolve(): x for x in manifest['images']}
    if len(expected) != 15 or any(x.get('synthetic') is not True or x.get('true_body_shape') is not None
                                  or x.get('real_measurements_available') is not False for x in expected.values()):
        raise ValueError('Expected exactly 15 synthetic, unlabelled inputs; check manifest')
    protected = {INPUT/'manifest.json', INPUT/'HUONG_DAN.txt', *expected}
    candidates = {p: [] for p in expected}
    stale = []
    for results in sorted(RUNS.glob('*/results.json')):
        for record in read(results):
            source = Path(record['source']).resolve()
            if source not in expected:
                continue
            protected.add(results)
            if not source.is_file() or sha(source) != record.get('source_sha256'):
                stale.append(relative(results))
                continue
            candidates[source].append((results, record))
    selected, duplicates = [], []
    for source in sorted(expected, key=lambda p: p.name):
        matches = candidates[source]
        if not matches:
            raise ValueError('Missing checksum-matched saved result: '+source.name)
        # UTC-named run folders: newest matching result wins; never merge different input hashes.
        results, r = matches[-1]
        duplicates.extend(relative(p) for p, _ in matches[:-1])
        folder = Path(r['output_folder']).resolve()
        if not folder.is_relative_to(results.parent) or read(folder/'result.json') != r:
            raise ValueError('Individual result does not match aggregate: '+source.name)
        protected.update([folder/'result.json', results.parent/'run_config.json', results.parent/'integrity.json'])
        config = read(results.parent/'run_config.json')
        protected.update(ROOT/p for p in config['engine_and_weight_hashes'])
        final, rgb, ratio = r['final'], r['rgb_prediction'], r['ratio_analysis']
        order = sorted(rgb['scores'], key=rgb['scores'].get, reverse=True)
        top, second = order[:2]
        if top != final['tentative_rgb_top_class'] or abs(rgb['scores'][top]-final['uncalibrated_softmax']) > 1e-7:
            raise ValueError('Stored softmax fields disagree: '+source.name)
        # Preserve original decisions; no calls to the admission/classification pipeline.
        row = {'filename': source.name, 'scene_from_manifest': expected[source]['scene'],
               'scenario_from_manifest_not_ground_truth': expected[source]['scenario'],
               'image_path': relative(source), 'source_sha256': r['source_sha256'],
               'predicted_top_class': top, 'uncalibrated_softmax': rgb['scores'][top],
               'runner_up': second, 'runner_up_softmax': rgb['scores'][second],
               'top2_gap': final['top2_gap'], 'final_status': final['status'], 'final_label': final['label'],
               'unknown_reasons': list(final['reasons']),
               'rgb_invoked': r['rgb_invoked'], 'declarations': r['declarations'],
               'rgb_warnings': r['rgb_quality']['warnings'], 'ratio_status': ratio['status'],
               'ratio_skip_reasons': list(ratio['skip_reasons']), 'silhouette_created': ratio['silhouette_created'],
               'silhouette_fed_to_model': ratio['silhouette_fed_to_model'],
               'mobilenet_prediction_present': ratio['prediction'] is not None,
               'saved_rules': r['rules'], 'source_results_json': relative(results),
               'source_result_json': relative(folder/'result.json'), 'output_folder': relative(folder)}
        selected.append(row)
    # All source data/model files are read only, including historical configs/decisions.
    before = {relative(p): sha(p) for p in sorted(protected)}
    historical_differences = []
    for row in selected:
        config = read((ROOT/row['source_results_json']).parent/'run_config.json')
        for p, old_hash in config['engine_and_weight_hashes'].items():
            if before[p] != old_hash:
                historical_differences.append(p)
    counts = Counter(row['final_status'] for row in selected)
    skip_counts = Counter(code for row in selected for code in row['ratio_skip_reasons'])
    summary = {'created_at_utc': datetime.now(timezone.utc).isoformat(), 'analysis': 'saved_results_only',
               'images': len(selected), 'rgb_processed': sum(r['rgb_invoked'] for r in selected),
               'final_status_counts': dict(counts), 'final_label_counts': dict(Counter(r['final_label'] for r in selected)),
               'silhouettes_created': sum(r['silhouette_created'] for r in selected),
               'mobilenet_processed': sum(r['silhouette_fed_to_model'] for r in selected),
               'ratio_skip_counts_overlap': dict(skip_counts), 'synthetic_images': True,
               'ground_truth_available': False, 'accuracy_computed': False, 'mae_computed': False,
               'inference_or_training_run': False, 'rows': selected}
    assert summary['images'] == 15 and summary['rgb_processed'] == 15
    assert counts == {'research_rgb_candidate': 14, 'processed_unknown': 1}
    assert summary['mobilenet_processed'] == 0 and all(not r['mobilenet_prediction_present'] for r in selected)
    assert all(r['declarations']['view'] == r['declarations']['clothing'] == 'unknown' for r in selected)
    table_lines = ['| Tên ảnh | ResNet18 top class | Confidence* | Trạng thái cuối | Lý do unknown |',
                   '| --- | --- | ---: | --- | --- |']
    html_rows = []
    for r in selected:
        status = 'unknown' if r['final_status'] == 'processed_unknown' else 'Ứng viên'
        unknown = '; '.join(REASONS.get(code, code) for code in r['unknown_reasons']) or '—'
        table_lines.append(f"| {r['filename']} | {r['predicted_top_class']} | {r['uncalibrated_softmax']:.2%} | {status} | {unknown} |")
        folder = ROOT/r['output_folder']
        # Existing PNGs are linked only; no regeneration, copying or modification.
        assets = [('pose.png', 'Pose'), ('segmentation.png', 'Segmentation'), ('silhouette_256.png', 'Silhouette (chỉ xem)')]
        links = ' · '.join(f'<a href="{url(folder/f)}">{label}</a>' for f, label in assets)
        links += f' · <a href="{url(ROOT/r["source_result_json"])}">result.json</a> · <a href="{url(ROOT/r["source_results_json"])}">results.json nguồn</a>'
        ratio_text = '<br>'.join(escape(REASONS.get(code, code)) for code in r['ratio_skip_reasons'])
        codes = escape(', '.join(r['ratio_skip_reasons']))
        special = 'wide' if r['scenario_from_manifest_not_ground_truth'] in {'oversized_clothing', 'loose_dress'} else 'other'
        html_rows.append(f'''<tr data-state="{r['final_status']}" data-clothing="{special}">
        <td class="image"><a href="{url(ROOT/r['image_path'])}"><img loading="lazy" src="{url(ROOT/r['image_path'])}" alt="{escape(r['filename'])}"></a>
        <p><b>{escape(r['filename'])}</b><br>{escape(r['scene_from_manifest'])}</p><small>{links}</small></td>
        <td><b>{escape(r['predicted_top_class'])}</b><br>{escape(LABELS[r['predicted_top_class']])}</td>
        <td class="number">{r['uncalibrated_softmax']:.2%}<br><small>Gap: {r['top2_gap']*100:.2f} điểm %</small></td>
        <td><span class="badge {'unknown' if status=='unknown' else ''}">{status}</span><br><small>{escape(r['final_status'])}</small></td>
        <td>{escape(unknown)}</td><td><b>Không chạy</b><br>{ratio_text}<details><summary>Mã lý do gốc</summary><code>{codes}</code></details></td></tr>''')
    diagnosis = '''## Vì sao áo/váy rộng vẫn có nhãn ứng viên?

Cả 15 kết quả đều lưu `clothing=unknown`, không phải `loose`; các `run_config.json` cũng không có metadata review (`review_sha256=null`). Code hiện tại chưa tự nhận biết độ ôm của quần áo: `unknown` chỉ thêm cảnh báo `clothing_fit_unconfirmed`; chỉ khi đã khai báo `loose` mới thêm lý do unknown `loose_clothing_hides_shape`. ResNet18 vẫn xuất softmax trên 5 lớp, và nhãn ứng viên được giữ khi qua ngưỡng kỹ thuật đã có (top ≥ 0,60, gap ≥ 0,15) mà không có lý do unknown khác.

- `14_ao_rong_oversize.jpg`: apple 69,00%, gap 39,59 điểm phần trăm.
- `15_vay_rong.jpg`: inverted_triangle 75,58%, gap 68,08 điểm phần trăm.

Đã xem trực tiếp hai ảnh: áo hoodie và váy xòe che đường viền eo/hông; đây là nhận xét khả năng quan sát, không phải nhãn dáng. Hai ảnh vẫn có ứng viên là khoảng trống của kiểm tra trang phục, không chứng minh model nhìn xuyên quần áo hoặc dự đoán đúng. ResNet18 có thể dùng tín hiệu quần áo/nền; bộ ảnh này không chứng minh chính xác model dựa vào tín hiệu nào. Ngay cả ảnh nghiêng rõ cũng có thể nhận ứng viên vì khai báo góc chụp vẫn là unknown. Không sửa kết quả đã lưu.

Bằng chứng code: [policy.py](../../experiments/rgb_shape_flexible_v1/policy.py) (`assess_rgb`, khối `clothing`, và `decide_shape`), [rules.json](../../experiments/rgb_shape_flexible_v1/rules.json), [CLI](../../test_rgb_shape_flexible.py) (mặc định view/clothing=unknown).

## Vì sao MobileNetV3 không chạy cả 15 ảnh?

15/15 ảnh đã tạo silhouette để xem, nhưng **0 ảnh được đưa vào MobileNetV3**. Cả 15 có `view_unconfirmed` và `clothing_unconfirmed`; nhánh tỷ lệ yêu cầu xác nhận góc chính diện và trang phục phù hợp. Không phải lỗi checkpoint hoặc thiếu silhouette theo kết quả đã lưu; model không được gọi do chưa qua bộ lọc.

Các cờ có thể trùng trên cùng ảnh: `arms_touch_analysis_band` 13/15; `arms_occlude_torso` 3/15; `frame_clipped`, `keypoints_outside_mask`, `possible_side_view_or_twist`, `outline_unstable`, `outline_ambiguous` mỗi loại 1/15. Không cộng các số này như số ảnh độc lập.

Riêng `02_tay_hoi_dang.jpg` chỉ có hai lý do chưa xác nhận view/clothing, không có lỗi tay trong báo cáo. `10_khoanh_tay.jpg` có tay che thân và đường viền không ổn định, không có mã tay chạm dải đo. Chưa thể mặc định ảnh 02 đủ điều kiện đo: thiếu xác nhận thực tế và vẫn có khác biệt giữa ảnh AI/RGB với silhouette BodyM. Không tự gắn front/fitted cho tất cả ảnh để chạy tỷ lệ.

Bằng chứng code: [body_measurement.py](../../app/services/body_measurement.py) (`estimate_visible_outline`, kiểm tra view/clothing), [pipeline.py](../../experiments/rgb_shape_flexible_v1/pipeline.py) (`old_eligible` và điều kiện gọi `ratio_factory`). Từng mã lý do và JSON nguồn nằm cạnh ảnh trong HTML.

## Đề xuất kiểm tra trang phục rộng — chưa triển khai

1. Giữ nguyên ngưỡng hiện tại. Trước mắt người kiểm tra ghi metadata `fitted/loose/unknown` theo phần eo/hông có quan sát được hay bị vải che; ảnh không rõ để unknown. Không suy độ ôm chỉ từ tên áo/váy hoặc chỉ từ mask. Metadata chỉ là đánh giá khả năng quan sát, không phải nhãn 5 dáng hay số đo thật. Code đã có nhánh unknown khi khai báo loose; báo cáo này không áp dụng lại hoặc sửa các kết quả cũ.
2. Chuẩn bị tập RGB có quyền sử dụng: nhiều người, nhiều kiểu trang phục/tư thế, ưu tiên cùng người chụp với đồ ôm và rộng. Người đánh giá ghi vùng eo/hông bị che, mức độ rộng và trường hợp không thể kết luận; giữ riêng ảnh AI như bộ test luồng. Chia theo người để tránh rò rỉ.
3. Nếu xây bộ kiểm tra tự động, dự đoán **khả năng quan sát vùng thân** với trạng thái cần review/unknown. YOLO Pose + mask chỉ hỗ trợ phát hiện dấu hiệu, không cung cấp đường viền cơ thể dưới lớp vải. Đánh giá trên nhãn kiểm duyệt độc lập trước khi cho bộ kiểm tra này chặn/cho qua kết quả RGB.
4. Đo riêng mức bỏ sót ảnh che hình thể và mức từ chối nhầm ảnh phù hợp theo từng kiểu trang phục/tư thế. Chọn chính sách trên validation có nhãn kiểm duyệt, khóa trước khi đánh giá tập người độc lập. Không chỉnh ngưỡng confidence theo 15 ảnh AI hoặc coi confidence là xác suất đúng.

Đây chỉ là đề xuất. Không train, chạy lại model, thay ngưỡng, sửa pipeline, ảnh, manifest hoặc kết quả cũ. Không tính Accuracy/MAE vì không có nhãn thật/số đo thật. 15 ảnh cắt từ bảng ảnh AI và phóng lên 768×768; không thể dùng như 15 người thật độc lập để đánh giá độ chính xác.
'''
    markdown = '''# Tổng hợp 15 ảnh AI — kết quả đã lưu

Đã đối chiếu 15/15 ảnh bằng SHA-256 với 15 file `results.json` tương ứng; mỗi ảnh lấy một kết quả khớp mới nhất. Không chạy inference hoặc huấn luyện. 15 RGB đã xử lý, 14 ứng viên, 1 unknown, 15 silhouette xem trước, 0 MobileNetV3.

[Mở HTML: ảnh và kết quả cạnh nhau](index.html) · [Dữ liệu tổng hợp + đường dẫn nguồn](summary.json) · [Checksum và kiểm tra bảo toàn](provenance.json).

*Confidence là softmax chưa hiệu chỉnh, không phải Accuracy hay xác suất dáng người thật đúng. Top class vẫn được hiển thị cho ảnh unknown; nhãn cuối của ảnh đó vẫn là unknown.*

'''+ '\n'.join(table_lines)+'\n\n'+diagnosis
    (HERE/'REPORT_VI.md').write_text(markdown, encoding='utf-8')
    html = '''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>FashionAI — tổng hợp 15 ảnh AI</title><style>
    body{font:16px/1.5 system-ui,sans-serif;background:#edf2f7;color:#172739;margin:0;padding:24px}main{max-width:1620px;margin:auto}
    header,.explain{background:white;padding:24px;border-radius:12px;margin-bottom:20px}h1{font-size:29px;margin-top:0}
    .notice{padding:14px;background:#fff2d5;border-left:5px solid #ba7b0c}.wrap{overflow-x:auto;background:white;border-radius:12px}
    table{border-collapse:collapse;width:100%;table-layout:fixed}caption{text-align:left;padding:16px}thead th{background:#183e62;color:white;padding:12px;text-align:left}
    td{vertical-align:top;border-bottom:1px solid #d7e0e9;padding:16px;overflow-wrap:anywhere}th:first-child{width:270px}th:last-child{width:250px}
    th:nth-child(2){width:160px}th:nth-child(3){width:110px}th:nth-child(4){width:160px}th:nth-child(5){width:200px}
    img{width:240px;height:240px;object-fit:contain;background:#f3f5f8}small{font-size:12px;color:#40536a}.number{font-variant-numeric:tabular-nums}
    .badge{display:inline-block;background:#e3edf8;color:#19436d;padding:4px 10px;border-radius:6px}.unknown{background:#fff0d6;color:#704d0e}
    tr[data-clothing=wide]{background:#fffaf0}button,input{font:inherit;padding:8px 12px;margin:5px;border:1px solid #9aaec3;border-radius:6px}button{cursor:pointer}
    details{margin-top:12px}a{color:#145bb4}code{font-size:12px}li{margin-bottom:8px}@media(max-width:800px){body{padding:10px}table{min-width:1260px}}
    </style><main><header><h1>FashionAI — một bảng cho 15 ảnh AI</h1>
    <p><b>15 RGB đã chạy · 14 ứng viên · 1 unknown · 15 silhouette xem trước · 0 MobileNetV3.</b></p>
    <p class="notice"><b>Không có nhãn dáng/số đo thật. Không tính Accuracy hoặc MAE.</b><br>
    Confidence là softmax chưa hiệu chỉnh, không phải xác suất dự đoán đúng. Ảnh AI được cắt từ một bảng và phóng lên 768×768; đây là kiểm tra luồng phần mềm.</p>
    <p><a href="REPORT_VI.md">Báo cáo và bảng Markdown</a> · <a href="summary.json">JSON tổng hợp</a> · <a href="provenance.json">Kiểm tra nguồn/checksum</a></p>
    <div><input id="search" placeholder="Tìm tên ảnh hoặc nhãn" aria-label="Tìm ảnh">
    <button data-filter="all">Tất cả 15</button><button data-filter="processed_unknown">Unknown</button>
    <button data-filter="research_rgb_candidate">Ứng viên</button><button data-filter="wide">Áo/váy rộng (manifest)</button></div>
    <p id="visible">Đang hiển thị 15/15 ảnh. Nhấn ảnh để xem lớn; các đường dẫn Pose/Segmentation/Silhouette mở kết quả gốc.</p></header>
    <div class="wrap"><table><caption>Top class ResNet18 và trạng thái cuối là hai thông tin riêng. Silhouette trong các liên kết chỉ để xem, chưa đưa vào MobileNetV3.</caption>
    <thead><tr><th>Ảnh và tên tệp</th><th>ResNet18 dự đoán</th><th>Confidence*</th><th>Trạng thái cuối</th><th>Lý do unknown</th><th>MobileNetV3 / lý do bỏ qua</th></tr></thead>
    <tbody>'''+''.join(html_rows)+'''</tbody></table></div><section class="explain"><h2>Vì sao áo/váy rộng vẫn là ứng viên?</h2>
    <p>Cả 15 lần chạy đều để <code>clothing=unknown</code>. Code chỉ cảnh báo khi chưa xác nhận độ ôm;
    chưa có bộ tự phát hiện trang phục rộng. Chỉ khai báo <code>loose</code> mới thêm lý do unknown về quần áo.
    Ảnh 14 có apple 69,00%; ảnh 15 có inverted_triangle 75,58%: cả hai qua ngưỡng softmax/gap kỹ thuật đang có.
    Điều này không chứng minh hình thể thật được nhìn thấy hoặc nhãn đúng. Báo cáo giữ nguyên nhãn gốc đã dự đoán.</p>
    <h2>Vì sao tỷ lệ bị bỏ qua?</h2><p>Cả 15 có <code>view_unconfirmed</code> và <code>clothing_unconfirmed</code>.
    13 ảnh còn có <code>arms_touch_analysis_band</code>; 3 ảnh có tay che thân. Các số đếm cờ có thể trùng nhau.
    Ảnh 02 chỉ bị chặn bởi hai thông tin chưa xác nhận, không có mã lỗi tay; ảnh 10 có tay che thân/đường viền không ổn định.
    MobileNetV3 không được gọi theo điều kiện pipeline; không phải tất cả đều thất bại vì tay hoặc model bị lỗi.</p>
    <h2>Đề xuất, chưa thay đổi code hoặc dữ liệu</h2><ol>
    <li>Ghi đánh giá khả năng quan sát eo/hông thành metadata fitted/loose/unknown; chưa rõ thì cần review. Không đoán từ tên loại áo/váy.</li>
    <li>Thu bộ RGB có quyền sử dụng, có nhiều trang phục/tư thế cho cùng người; gán nhãn che khuất/khả năng quan sát qua kiểm duyệt và chia tập theo người.</li>
    <li>Kiểm chứng bộ phát hiện ảnh không đủ thông tin trên validation và tập người độc lập; theo dõi bỏ sót lẫn từ chối nhầm. Không chỉnh ngưỡng theo 15 ảnh AI.</li>
    </ol><p>Chưa suy 5 nhãn từ tỷ lệ, chưa tự gán lại nhãn. Không train hoặc chạy lại model, không thay pipeline/dataset/website.</p></section></main>
    <script>let selected='all';function refresh(){const q=document.querySelector('#search').value.toLocaleLowerCase('vi');let n=0;
    document.querySelectorAll('tbody tr').forEach(r=>{const ok=(selected==='all'||r.dataset.state===selected||(selected==='wide'&&r.dataset.clothing==='wide'))&&r.textContent.toLocaleLowerCase('vi').includes(q);r.hidden=!ok;if(ok)n++});
    document.querySelector('#visible').textContent='Đang hiển thị '+n+'/15 ảnh. Nhấn ảnh để xem lớn.'}
    document.querySelector('#search').addEventListener('input',refresh);document.querySelectorAll('[data-filter]').forEach(b=>b.addEventListener('click',()=>{selected=b.dataset.filter;refresh()}));</script></html>'''
    (HERE/'index.html').write_text(html, encoding='utf-8')
    dump(HERE/'summary.json', summary)

    class AssetCheck(HTMLParser):
        def __init__(self):
            super().__init__(); self.rows = 0; self.links = []
        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == 'tr' and 'data-state' in attrs:
                self.rows += 1
            self.links.extend(attrs[k] for k in ('href', 'src') if k in attrs)
    parser = AssetCheck(); parser.feed(html)
    missing = []
    for link in parser.links:
        if not urlparse(link).scheme and link not in outputs and not (HERE/unquote(link)).is_file():
            missing.append(link)
    for source in expected:
        with Image.open(source) as im:
            im.verify()
    after = {p: sha(ROOT/p) for p in before}
    changed = [p for p in before if before[p] != after[p]]
    if changed or missing or parser.rows != 15:
        raise ValueError(f'Integrity/assets failed: {changed}, {missing}, rows={parser.rows}')
    dump(HERE/'provenance.json', {'source_hashes_before': before, 'source_hashes_after': after,
                                'protected_existing_files_checked': len(before), 'changed_existing_files': changed,
                                'matching_input_checksums': 15, 'individual_and_aggregate_results_agree': True,
                                'html_table_rows': parser.rows, 'html_asset_references_checked': len(parser.links),
                                'missing_assets': missing, 'image_decode_validation': '15/15 passed',
                                'historical_engine_hash_differences': sorted(set(historical_differences)),
                                'duplicate_saved_results_not_selected': duplicates, 'stale_results_excluded': stale,
                                'inference_run': False, 'training_run': False, 'accuracy_computed': False})
    print('Matched images:', len(selected))
    print('Final status counts:', dict(counts))
    print('Ratio skip reasons:', dict(skip_counts))
    print('Protected existing files unchanged:', len(before))
    print('HTML:', HERE/'index.html')


if __name__ == '__main__':
    main()
