"""Offline review page for real source records, never a labeling approval UI."""
from collections import Counter, defaultdict
from html import escape
import json

from common import OUTPUT
import rules


def write_reports(subjects, image_rows, trial, summary):
    images = defaultdict(list)
    for row in image_rows:
        images[row['subject_key']].append(row)
    distribution = summary['rule_trial_distribution_not_population_estimate']
    count_table = ''.join(f'<tr><td>{label}</td><td>{distribution[label]}</td></tr>' for label in rules.LABELS)
    split_table = ''.join(f"<tr><td>{split}</td><td>{counts['subject_records']}</td><td>{counts['png_objects']}</td></tr>"
                          for split, counts in summary['all_original_split_counts'].items())
    cards = []
    for index, example in enumerate(trial, 1):
        owner = subjects[example['subject_key']]
        # Show both directory objects for the same source ID, without calling them a verified view/session pair.
        photo_id = sorted(owner['photo_ids'])[0]
        selected = [row for row in images[owner['subject_key']] if row['photo_id'] == photo_id]
        thumbnails = ''.join(f'''<figure><a href="{escape(row['local_path'])}" target="_blank" rel="noopener">
          <img loading="lazy" src="{escape(row['local_path'])}" alt="BodyM {escape(row['source_variant'])} {escape(photo_id)}"></a>
          <figcaption>{escape(row['source_variant'])} · hướng chưa xác minh<br><code>{escape(photo_id)}</code><br>
          {row['width']} × {row['height']} · <a href="{escape(row['url'])}">AWS nguồn</a></figcaption></figure>'''
                              for row in selected)
        reasons = ', '.join(example['unknown_reasons']) or 'Khớp một quy tắc ngoài vùng sát ngưỡng; chưa được duyệt.'
        label = example['experimental_label']
        metrics = ''.join(f'<li>{escape(name)}: {value:.4f}</li>' for name, value in example['ratios'].items())
        cards.append(f'''<article data-search="{escape(owner['subject_id'])} {example['gender_from_metadata']} {label}">
          <h2>{index:02d}. Nhãn thử: <span class="label">{label}</span> · chưa duyệt</h2>
          <p><code>{escape(owner['subject_key'])}</code> · gender nguồn: {escape(example['gender_from_metadata'])}</p>
          <div class="measure"><span>Vai (bề ngang): <b>{float(example['shoulder_breadth_cm']):.2f} cm</b></span>
          <span>Ngực (chu vi): <b>{float(example['chest_girth_cm']):.2f} cm</b></span>
          <span>Eo (chu vi): <b>{float(example['waist_girth_cm']):.2f} cm</b></span>
          <span>Hông (chu vi): <b>{float(example['hip_girth_cm']):.2f} cm</b></span></div>
          <p>{escape(reasons)} Cờ thống kê: {example['statistical_screen_only']};
          giữ chờ xử lý: {escape(', '.join(example['hard_holds'])) or 'không có cờ giữ tự động'}.</p>
          <div class="images">{thumbnails}</div><details><summary>Tỷ lệ đã tính từ số nguồn</summary><ul>{metrics}</ul></details>
          <p class="notice">approved_label = null · eligible_for_training = false.
          Không có confidence vì đây là luật giả thuyết, không phải model dự đoán.</p></article>''')
    html = f'''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
      <title>FashionAI · BodyM đầy đủ · Thử quy tắc trên 40 hồ sơ</title><style>
      *{{box-sizing:border-box}}body{{font:16px/1.5 system-ui,sans-serif;margin:0;background:#edf2f7;color:#17304a}}
      main{{max-width:1200px;margin:auto;padding:24px}}header,section,article{{background:white;border:1px solid #cdd9e4;border-radius:12px;margin-bottom:20px;padding:22px}}
      h1{{font-size:29px;line-height:1.25}}h2{{font-size:21px}}.notice{{background:#fff0cb;border-left:4px solid #b47800;padding:12px}}
      .label{{color:#825400}}a{{color:#075a9c}}code{{overflow-wrap:anywhere;font-size:13px}}table{{border-collapse:collapse;width:100%}}
      td,th{{padding:7px 12px;border-bottom:1px solid #d9e2eb;text-align:left}}.tables,.images{{display:grid;grid-template-columns:1fr 1fr;gap:20px}}
      .measure{{display:grid;grid-template-columns:1fr 1fr;gap:10px}}figure{{margin:0;background:#f5f7fa;border:1px solid #d5dfe8;border-radius:8px;padding:12px}}
      img{{width:100%;height:350px;object-fit:contain}}figcaption{{font-size:13px;overflow-wrap:anywhere}}input{{font:inherit;width:100%;padding:12px}}
      [hidden]{{display:none!important}}@media(max-width:650px){{.tables,.images,.measure{{grid-template-columns:1fr}}main{{padding:10px}}}}
      </style><main><header><h1>BodyM: ảnh + số đo nguồn, chưa phải dataset nhãn được duyệt</h1>
      <p>{summary['png_objects']:,} PNG · {summary['png_bytes']/1e6:.2f} MB · 8.978 photo_id · 2.505 hồ sơ nguồn.</p>
      <p class="notice">Chỉ thử quy tắc trên <b>40 hồ sơ train</b>: 20 subject pilot và 20 female bổ sung.
      Không chạy luật trên toàn bộ dataset; không chọn ngưỡng từ testA/testB. Các nhãn là giả thuyết,
      chưa xác nhận khoa học hoặc chấp nhận bởi con người. <b>0 nhãn được duyệt, chưa train.</b></p>
      <p>Ảnh là silhouette từ người thật. Tên mask/mask_left giữ nguyên; hướng/phiên chụp chưa có xác nhận chính thức.
      Hai ảnh hiển thị cùng photo_id chỉ là hai object nguồn, không tự coi là cặp chụp trước/nghiêng hợp lệ.</p>
      <p><a href="REPORT_VI.md">Báo cáo đầy đủ</a> · <a href="image_manifest.csv">Manifest ảnh CSV</a> ·
      <a href="subject_manifest.jsonl">Manifest subject</a> · <a href="review_queue.csv">Hàng chờ rà soát</a> ·
      <a href="rule_trial_40.json">40 kết quả thử</a> · <a href="provenance.json">Nguồn/giấy phép</a> ·
      <a href="../../data_prep/bodym_full_v1/README_VI.md">Cách dùng và quy tắc</a></p></header>
      <section><h2>Phân tập và phân bố nhãn thử trên mẫu</h2><div class="tables"><table><thead>
      <tr><th>Tập gốc</th><th>Hồ sơ</th><th>PNG</th></tr></thead><tbody>{split_table}</tbody></table>
      <table><thead><tr><th>Nhãn giả thuyết</th><th>Hồ sơ trong mẫu 40</th></tr></thead><tbody>{count_table}</tbody></table></div>
      <p>Không suy các số trên thành phân bố của toàn bộ BodyM. Male hoặc hồ sơ không rõ điều kiện trả unknown.
      Vai là bề ngang, ngực/eo/hông là chu vi; không dùng vai/vòng hông làm tỷ lệ gán nhãn.</p>
      <p>Cách ly ID/nội dung mơ hồ: {summary['identity_quarantined_subject_records']} hồ sơ;
      chênh chiều cao: {summary['height_discrepancy_subject_records']} hồ sơ; hợp cờ giữ:
      {summary['hard_hold_union_subject_records']} hồ sơ. {summary['candidate_subject_records_for_label_review']} hồ sơ
      có thể tiếp tục duyệt nhãn, gồm {summary['statistical_screened_records_retained_as_review_candidates']} hồ sơ có cờ thống kê được giữ lại.</p>
      <label>Lọc 40 ví dụ theo ID, nhãn hoặc gender: <input id="search" type="search" placeholder="pear, unknown, female, male, ID..."></label>
      <p id="visible">Đang hiển thị 40 / 40 hồ sơ.</p></section>{''.join(cards)}
      <footer><p>BodyM / Amazon, Nataniel Ruiz và cộng sự (3DV 2022), truy cập AWS 21/10/2026.
      Nghiên cứu phi thương mại theo khai báo CC BY-NC 4.0; URL license BY/NC trên nguồn còn mâu thuẫn.
      Chưa xác nhận quyền thương mại. File PNG gốc giữ nguyên; chỉ tạo catalog và nhãn thử chưa duyệt.</p></footer></main>
      <script>const search=document.getElementById('search');search.addEventListener('input',()=>{{
      let visible=0;const query=search.value.trim().toLowerCase();document.querySelectorAll('article[data-search]').forEach(card=>{{
      const tokens=card.dataset.search.toLowerCase().split(' ');card.hidden=(query==='male'||query==='female') ? !tokens.includes(query) : !card.dataset.search.toLowerCase().includes(query);
      if(!card.hidden)visible++;}});document.getElementById('visible').textContent=`Đang hiển thị ${{visible}} / 40 hồ sơ.`;}});</script></html>'''
    with (OUTPUT/'index.html').open('x', encoding='utf-8') as stream:
        stream.write(html)
    examples = '\n'.join(f"| {row['subject_id']} | {row['gender_from_metadata']} | {float(row['chest_girth_cm']):.2f} | "
                          f"{float(row['waist_girth_cm']):.2f} | {float(row['hip_girth_cm']):.2f} | {row['experimental_label']} | "
                          f"{', '.join(row['unknown_reasons']) or 'khớp luật, chưa duyệt'} |" for row in trial)
    distribution_md = '\n'.join(f'| {label} | {distribution[label]} |' for label in rules.LABELS)
    report = f'''# BodyM: catalog ảnh–số đo đầy đủ, chưa fine-tune

## Đã hoàn thành

- {summary['png_objects']:,} PNG, {summary['png_bytes']:,} byte ({summary['png_bytes']/1e6:.2f} MB thập phân),
  8.978 photo_id, 2.505 hồ sơ / 2.504 subject_id khác nhau. Dùng lại 80 ảnh pilot, GET mới 17.876.
- Giữ train/testA/testB, không chia lại theo ảnh, không sửa số đo, không chuyển file nguồn.
- Tái sử dụng audit/mapping/giấy phép pilot; không chạy lại các test hoặc model đã đạt.
  Chỉ kiểm tra mới: truyền tải, manifest, trùng pixel và tính toàn vẹn file cũ.
- downloads.jsonl giữ key, URL, HTTP, ETag, Last-Modified, byte, SHA256, kích thước,
  hash pixel giải mã. Manifest ảnh giữ đường dẫn, subject, số đo và trạng thái duyệt.
- {summary['unique_decoded_contents']:,} nội dung pixel riêng; {summary['exact_content_duplicate_groups']:,} nhóm trùng,
  {summary['redundant_png_content_copies']:,} bản nội dung dư. Không xóa ảnh, không đổi hồ sơ đo theo ảnh đại diện.
- {summary['cross_split_content_groups']} nhóm trùng pixel xuyên tập;
  {summary['cross_subject_content_groups']} nhóm xuyên khóa subject cần xác minh.
  Không quét gần trùng; không chứng minh mọi danh tính độc lập chỉ bằng hash.

## Giữ chờ xử lý, không mặc định loại cờ thống kê

- {summary['identity_quarantined_subject_records']} hồ sơ cách ly ID/nội dung, gồm ID testA/testB chưa giải quyết.
  source_split vẫn giữ nguyên; catalog_partition=quarantine chỉ là trạng thái logic.
- {summary['height_discrepancy_subject_records']} hồ sơ chiều cao metadata lệch mesh >5 cm;
  giữ cả hai giá trị, không chọn một số đúng.
- Hợp cờ giữ identity/chiều cao: {summary['hard_hold_union_subject_records']} hồ sơ.
- {summary['candidate_subject_records_for_label_review']} hồ sơ chưa có cờ giữ đó, **chỉ là ứng viên để duyệt nhãn**,
  không phải đã được xác thực hoặc sẵn train. Trong đó giữ {summary['statistical_screened_records_retained_as_review_candidates']} hồ sơ có cờ thống kê.
- Danh sách số đo/ID pilot có {summary['original_measurement_identity_review_records']} hồ sơ được tái sử dụng.
- {summary['image_foreground_touches_frame_files']} file có pixel mask chạm biên,
  {summary['empty_mask_files']} mask rỗng. Chạm biên chỉ là cờ rà soát, không chứng minh thân bị cắt.
- Hợp các cờ số đo/ID/biên ảnh: {summary['review_queue_union_subject_records']} hồ sơ trong review_queue.
  Không gọi con số này là số hồ sơ sai. Tất cả 2.505 hồ sơ vẫn chờ duyệt nhãn thủ công.

## Quy tắc chỉ chạy thử trên 40 hồ sơ train

Giữ ngưỡng từ protocol pilot; ngưỡng là giả thuyết của dự án, không phải chuẩn BodyM.
Thực thi so sánh C/W/H cùng là chu vi cm. Vai không tham gia luật. Chest chưa được
xác nhận tương đương bust; inverted_triangle chỉ là proxy ngực trội, chưa chứng minh vai rộng.
Quy tắc có vùng sát ranh 0,02; chỉ kiểm tra ranh điều kiện của luật đang khớp.
Male trả unknown vì chưa có protocol phù hợp. Hướng ảnh không được suy từ số đo;
kết quả thử số đo **không vượt qua** yêu cầu xác nhận view/protocol/ảnh để train.

| Nhãn thử | Số hồ sơ trong mẫu 40 |
|---|---:|
{distribution_md}

Đây là phân bố thử trên 20 subject pilot + 20 female train bổ sung, không phải ước
lượng phân bố cả dataset hoặc độ chính xác. Không đổi ngưỡng để cố tạo đủ lớp.
{summary['subjects_not_rule_evaluated']} hồ sơ còn lại không chạy luật; experimental_label=unknown,
label_status=not_evaluated_not_approved. Approved_label=null trên **toàn bộ dataset**.

| Subject ID nguồn | Gender | Ngực cm | Eo cm | Hông cm | Nhãn thử | Lý do |
|---|---|---:|---:|---:|---|---|
{examples}

## Mức độ phù hợp để train

Catalog đủ ảnh và liên kết nguồn, nhưng **0 nhãn được duyệt, 0 hồ sơ được bật train**.
Chưa đủ để fine-tune 5 dáng có nhãn đáng tin. Cần xác nhận định nghĩa phép đo và
hướng/phiên chụp, xử lý ID/chiều cao, chuyên gia thẩm định nhãn và kiểm tra ảnh.
Giữ nguyên testA/testB, không dùng chúng chọn ngưỡng. Cần đánh giá độc lập ảnh RGB
đời thường sau segmentation. Website vẫn chỉ nhận ảnh, không đưa số đo/height/weight
nguồn vào đầu vào classifier rồi tuyên bố chỉ cần ảnh. Chưa train model nào.

## Nguồn, giấy phép

- [AWS BodyM](https://registry.opendata.aws/bodym/), truy cập 21/10/2026.
- [Trang tác giả](https://adversarialbodysim.github.io/).
- [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).

BodyM / Amazon, Nataniel Ruiz và cộng sự, 3DV 2022. Dùng cho nghiên cứu phi thương
mại, ghi công, nguồn/giấy phép và thay đổi đã thực hiện. Tên giấy phép NC nhưng URL
nguồn trỏ BY 4.0, cần nhà phát hành xác nhận; chưa suy ra quyền thương mại cho dữ
liệu hoặc model. RGB gốc không phát hành; silhouette không giải quyết mọi khác biệt
với ảnh người dùng hay mọi quyền riêng tư/hình ảnh. Không ghép số đo với Roboflow.

Đọc provenance.json, rule_hypotheses.json và hướng dẫn code. File ảnh/CSV nguồn,
pilot, FashionNet, YOLO, ResNet18, backend, frontend và CSDL được giữ nguyên.
'''
    with (OUTPUT/'REPORT_VI.md').open('x', encoding='utf-8') as stream:
        stream.write(report)
