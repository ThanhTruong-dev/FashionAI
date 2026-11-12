"""Offline, image-level manual review. Export observations, never edit source data."""
from html import escape
import json

from prepare_v2 import OUT,image_href


def create_page(comparisons,audit,boundary,summary):
    cards=[]
    def card(row,group,images=None):
        images=images or [row]
        focus=images[0]
        key=focus['key']
        figures=''.join(f'''<figure><a href="{escape(image_href(image['image_path']))}" target="_blank" rel="noopener">
          <img loading="lazy" src="{escape(image_href(image['image_path']))}" alt="Ảnh BodyM train {escape(image.get('source_variant','mask'))}"></a>
          <figcaption>{escape(image.get('source_variant','mask'))} · ước lượng: {escape(image['estimated_view'])}<br>
          <code>{escape(image['key'])}</code></figcaption></figure>''' for image in images)
        f=focus['features']
        flags=', '.join(row.get('boundary_review_flags',[])) or 'Không có cờ sát ngưỡng đã định nghĩa'
        label=row['display_id']
        return f'''<article data-group="{group}" data-image-key="{escape(key)}" data-subject="{escape(row['subject_key'])}">
          <h2>{label} · {escape(row['subject_key'])}</h2><p>Cờ kiểm tra thêm: {escape(flags)}</p>
          <p>Đối xứng={f['symmetry_iou']:.3f}; khoảng tay ở dải thân={f['analysis_band_three_run_fraction']:.3f};
          hai chân dưới={f['feet_two_run_fraction']:.3f}; lề ảnh={f['main_frame_margin_fraction']:.3f}.
          Điểm hình học không phải xác suất đúng.</p><div class="images">{figures}</div>
          <div class="form"><label>Ảnh mask đạt mục đích baseline?<select data-field="quality_decision">
          <option value="unreviewed">Chưa duyệt</option><option value="accepted">Đạt theo quan sát</option>
          <option value="rejected">Không đạt</option><option value="uncertain">Chưa rõ</option></select></label>
          <label>Hướng quan sát<select data-field="observed_projection"><option value="unreviewed">Chưa xem</option>
          <option value="frontal_like">Giống hình chiếu chính diện</option><option value="side_like">Giống nghiêng</option>
          <option value="uncertain">Không xác định</option></select></label>
          <label>Ghi chú<input data-field="note" placeholder="Đầu/chân, tay che thân, lỗ/mất mask, tư thế..."></label></div>
          <p class="notice">Hướng camera chính thức vẫn unknown; không tạo nhãn 5 dáng. Ghi chú gắn đúng object ảnh này.</p></article>'''
    for row in boundary:cards.append(card(row,'boundary'))
    for row in audit:cards.append(card(row,'random'))
    for row in comparisons:cards.append(card(row,'comparison',row['images']))
    links=''.join(f'<a href="{escape(name)}">{escape(name)}</a> · ' for values in summary['contact_sheets'].values() for name in values)
    html=f'''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
      <title>FashionAI · BodyM preflight v2 · Rà soát mẫu</title><style>
      *{{box-sizing:border-box}}body{{font:16px/1.5 system-ui,sans-serif;margin:0;background:#eef3f7;color:#17314a}}
      main{{max-width:1200px;margin:auto;padding:24px}}header,section,article{{background:white;border:1px solid #cbd8e3;border-radius:12px;padding:20px;margin-bottom:20px}}
      h1{{font-size:28px;line-height:1.2}}h2{{font-size:19px;overflow-wrap:anywhere}}.images,.form{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}
      figure{{margin:0;background:#f5f7fa;padding:12px;border:1px solid #d6e0e8;border-radius:8px}}img{{width:100%;height:390px;object-fit:contain}}
      figcaption,code{{font-size:13px;overflow-wrap:anywhere}}.notice{{background:#fff1ce;border-left:4px solid #a77000;padding:10px}}
      label{{display:block}}select,input,button{{font:inherit;width:100%;padding:10px;margin-top:5px}}button{{background:#17517e;color:white;border:0;border-radius:6px;cursor:pointer}}
      .form{{margin-top:16px}}.form label:last-child{{grid-column:1/-1}}a{{color:#075d9f}}[hidden]{{display:none!important}}
      @media(max-width:650px){{.images,.form{{grid-template-columns:1fr}}main{{padding:10px}}}}
      </style><main><header><h1>BodyM: rà soát mẫu trước baseline hồi quy</h1>
      <p>{summary['new_filter_passing_subjects_one_image_each']} ảnh/subject qua bộ lọc hình học.
      <b>Không mặc định mọi ảnh qua lọc đều chính xác.</b> Mẫu ngẫu nhiên {len(audit)} người, seed 20261021;
      {len(boundary)} ca sát ngưỡng B01… cần xem kỹ. Không yêu cầu duyệt toàn bộ dataset.</p>
      <p class="notice">mask và mask_left được đối chiếu trên đúng 48 subject cũ. Hướng hiển thị là ước lượng từ ảnh,
      chưa phải mapping chính thức. Chỉ ảnh mask được đề xuất cho đầu vào một ảnh.
      Source train được dùng; testA/testB không tham gia phát triển bộ lọc.</p>
      <p><a href="filter_summary.json">Thống kê lọc</a> · <a href="filtered_manifest.jsonl">Manifest sau lọc</a> ·
      <a href="random_audit_sample.json">Mẫu ngẫu nhiên</a> · <a href="targeted_review_sample.json">Đúng các ca B cần xem</a></p>
      <details><summary>Contact sheets để xem nhanh</summary><p>{links}</p></details>
      <label>Hiển thị<select id="group"><option value="boundary">Các ca B sát ngưỡng cần xem ({len(boundary)})</option>
      <option value="random">Mẫu ngẫu nhiên R ({len(audit)})</option><option value="comparison">Đối chiếu C mask/mask_left (48)</option>
      <option value="all">Tất cả các mẫu trên</option></select></label>
      <label>Người rà soát<input id="reviewer" placeholder="Tên hoặc mã người rà"></label>
      <button id="export">Xuất JSON kết quả duyệt ảnh</button><p id="progress" aria-live="polite"></p>
      <p>Ghi chú được lưu cục bộ nếu trình duyệt hỗ trợ; hãy xuất JSON để giữ lại. Không ghi đè dataset.</p></header>
      {''.join(cards)}<script>
      const storageKey='fashionai_bodym_preflight_v2_image_reviews';let state={{}};
      try{{state=JSON.parse(localStorage.getItem(storageKey)||'{{}}');}}catch(error){{state={{}};}}
      const cards=[...document.querySelectorAll('article[data-image-key]')];
      function update(){{let n=0;for(const row of Object.values(state))if(row.quality_decision!=='unreviewed')n++;
      document.getElementById('progress').textContent=`Đã ghi quyết định ${{n}} object ảnh trong các mẫu.`;
      try{{localStorage.setItem(storageKey,JSON.stringify(state));}}catch(error){{}}}}
      for(const card of cards)for(const input of card.querySelectorAll('[data-field]')){{
      const key=card.dataset.imageKey;const cached=state[key];if(cached&&cached[input.dataset.field])input.value=cached[input.dataset.field];
      input.addEventListener('change',()=>{{state[key]={{subject_key:card.dataset.subject,image_key:key,
      quality_decision:card.querySelector('[data-field="quality_decision"]').value,
      observed_projection:card.querySelector('[data-field="observed_projection"]').value,note:card.querySelector('[data-field="note"]').value}};update();}});}}
      function filter(){{const group=document.getElementById('group').value;for(const card of cards)card.hidden=group!=='all'&&card.dataset.group!==group;}}
      document.getElementById('group').addEventListener('change',filter);filter();update();
      document.getElementById('export').addEventListener('click',()=>{{const result={{created_at:new Date().toISOString(),
      reviewer:document.getElementById('reviewer').value.trim(),review_scope:'observed_image_quality_not_official_camera_mapping',
      filter_version:'bodym_image_geometry_v2_0',original_dataset_modified:false,annotations:Object.values(state)}};
      const url=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{{type:'application/json'}}));
      const link=document.createElement('a');link.href=url;link.download='bodym_preflight_v2_image_reviews.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}});
      </script></main></html>'''
    with (OUT/'review.html').open('x',encoding='utf-8') as stream:stream.write(html)
