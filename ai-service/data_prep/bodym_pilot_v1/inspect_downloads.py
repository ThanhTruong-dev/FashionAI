"""Add inspection notes to the NEW pilot only; never modify originals or label shapes."""
from collections import Counter, defaultdict
import hashlib
from html import escape

from PIL import Image
import pilot


def inspect(output):
    data = pilot.validate_plan(output)
    manifest = pilot.read_json(output / 'download_manifest.json')
    review = pilot.read_json(output / 'review_queue.json')
    byte_groups, pixel_groups = defaultdict(list), defaultdict(list)
    rows, edge_files = [], []
    for item in manifest['files']:
        path = output / item['local_path']
        pilot.require(pilot.digest(path) == item['sha256'], 'PNG checksum mismatch')
        with Image.open(path) as image:
            # Real downloads are binary 0/255 masks, background 0, foreground 255.
            pilot.require(image.mode == 'L' and set(image.tobytes()) == {0, 255}, 'Unexpected mask encoding')
            box = image.getbbox()
            touching = []
            if box[0] == 0:
                touching.append('left')
            if box[1] == 0:
                touching.append('top')
            if box[2] == image.width:
                touching.append('right')
            if box[3] == image.height:
                touching.append('bottom')
            # Hash size/mode and decoded pixels, independent of PNG compression.
            pixel_hash = hashlib.sha256(f'{image.mode}:{image.size}:'.encode()+image.tobytes()).hexdigest()
            row = {**item, 'foreground_bbox_ltrb': box, 'foreground_touches_edges': touching,
                   'decoded_pixels_sha256': pixel_hash,
                   'visual_appearance_only': 'front_like' if item['source_variant'] == 'mask' else 'side_like',
                   'appearance_basis': 'assistant inspected all 80 images in 4 contact-sheet panels on 2026-10-21',
                   'official_view': 'unknown', 'human_expert_review': 'pending',
                   'shape_label': 'unknown'}
        if touching:
            edge_files.append(row['key'])
        byte_groups[item['sha256']].append(row)
        pixel_groups[pixel_hash].append(row)
        rows.append(row)
    byte_duplicates = [group for group in byte_groups.values() if len(group) > 1]
    pixel_duplicates = [group for group in pixel_groups.values() if len(group) > 1]
    cross_subject_duplicates = [group for group in pixel_duplicates if len({(r['source_split'], r['subject_id']) for r in group}) > 1]
    # Explicit visual observations. These are triage notes, not measured ground truth.
    notes = {
        (2, 'mask_left', 1): 'Đầu silhouette chạm/cắt ở mép trên; cần kiểm tra ảnh gốc và mức mất toàn thân.',
        (4, 'mask_left', 0): 'Có mảng trắng rời bên cạnh bàn chân; cần rà artifact segmentation.',
        (8, 'mask_left', 0): 'Vùng tay phía trước có hình viền nhô ra; cần rà che khuất và segmentation.',
        (8, 'mask_left', 1): 'Vùng đầu/tay có chi tiết viền không đều; cần rà segmentation.',
        (9, 'mask_left', 0): 'Bàn chân sát/chạm mép dưới; cần kiểm tra phần cơ thể bị cắt.',
        (10, 'mask_left', 0): 'Bàn chân chạm mép dưới; cần kiểm tra phần cơ thể bị cắt.',
        (10, 'mask_left', 1): 'Bàn chân chạm mép dưới; cần kiểm tra phần cơ thể bị cắt.',
        (13, 'mask', 0): 'Trục đầu/thân hơi nghiêng khi quan sát; cần người kiểm tra tư thế trước khi dùng.',
        (17, 'mask_left', 0): 'Có mảng trắng rời bên cạnh bàn chân; cần rà artifact segmentation.',
        (17, 'mask_left', 1): 'Có mảng trắng rời bên cạnh bàn chân; cần rà artifact segmentation.',
    }
    row_lookup = {r['key']: r for r in rows}
    for index, record in enumerate(data['subjects'], 1):
        for photo_position, photo_id in enumerate(record['selected_photo_ids']):
            for variant in ('mask', 'mask_left'):
                key = f"{record['source_split']}/{variant}/{photo_id}.png"
                row_lookup[key]['visual_notes'] = notes.get((index, variant, photo_position), '')
    duplicate_keys = {r['key'] for group in pixel_duplicates for r in group}
    flagged = [r for r in rows if r['visual_notes'] or r['foreground_touches_edges'] or r['key'] in duplicate_keys]
    result = {
        'created_at': pilot.now(), 'source_file_count': len(rows), 'unique_byte_hashes': len(byte_groups),
        'unique_decoded_pixel_hashes': len(pixel_groups), 'byte_duplicate_groups': len(byte_duplicates),
        'decoded_pixel_duplicate_groups': len(pixel_duplicates),
        'cross_subject_decoded_pixel_duplicate_groups': len(cross_subject_duplicates),
        'byte_duplicate_details': [[r['key'] for r in group] for group in byte_duplicates],
        'decoded_pixel_duplicate_details': [[r['key'] for r in group] for group in pixel_duplicates],
        'foreground_touches_frame_count': len(edge_files), 'foreground_touches_frame_files': edge_files,
        'files_with_visual_notes': sum(bool(r['visual_notes']) for r in rows),
        'files_flagged_for_quality_or_redundancy_union': len(flagged),
        'subjects_with_quality_or_redundancy_flags': len({r['subject_id'] for r in flagged}),
        'visual_appearance_counts': dict(Counter(r['visual_appearance_only'] for r in rows)),
        'view_semantics_officially_verified': False, 'session_pairs_verified': False,
        'interpretation': 'Visual appearance only, not source view labels. Border pixels/artifacts/duplicates need review, not automatic deletion.',
        'records': rows, 'shape_labels_assigned': 0, 'images_deleted_or_modified': 0,
    }
    pilot.save_json(output / 'image_quality_review.json', result)
    table = ''.join(f"<tr><td><a href=\"{escape(r['local_path'])}\">{escape(r['key'])}</a></td>"
                    f"<td>{escape(', '.join(r['foreground_touches_edges'])) or '—'}</td>"
                    f"<td>{'Có' if r['key'] in duplicate_keys else '—'}</td>"
                    f"<td>{escape(r['visual_notes']) or '—'}</td></tr>" for r in flagged)
    addition = f'''<section><h2>Kiểm tra trực quan sau khi tải thật</h2>
      <p>Đã xem 80 silhouette: 40 ảnh mask có hình giống chính diện, 40 ảnh mask_left giống nghiêng.
      Đây là quan sát bằng mắt của trợ lý, <b>không phải xác nhận hướng/camera/phiên chụp từ nhà phát hành</b>.
      Cột official_view giữ unknown. Không suy bên trái/phải giải phẫu từ hình silhouette.</p>
      <p>{len(byte_duplicates)} nhóm trùng hệt byte, {len(pixel_duplicates)} nhóm trùng pixel giải mã;
      {len(pixel_groups)} nội dung pixel riêng trên 80 PNG. Không có nhóm trùng pixel giữa các subject khác nhau
      trong bộ thử. Các bản sao giữ nguyên để kiểm tra nguồn, không đếm thành ảnh độc lập khi train sau này.</p>
      <p>{len(edge_files)} ảnh có foreground chạm mép; {sum(bool(r['visual_notes']) for r in rows)} ảnh có ghi chú trực quan.
      Hợp cờ chất lượng/trùng ảnh: {len(flagged)} file thuộc {len({r['subject_id'] for r in flagged})} subject.
      Không kết luận phần còn lại đã đạt chất lượng; cần con người duyệt.</p>
      <p><a href="image_quality_review.json">Bằng chứng từng ảnh</a> · <a href="VISUAL_REVIEW_VI.md">Kết luận và giới hạn</a> ·
      <a href="index.html">Trang ghép ban đầu</a></p>
      <details><summary>Xem ảnh cần rà soát chất lượng/trùng</summary><div class="scroll"><table><thead>
      <tr><th>Ảnh gốc</th><th>Foreground chạm mép</th><th>Trùng pixel</th><th>Ghi chú quan sát</th></tr>
      </thead><tbody>{table}</tbody></table></div></details></section>'''
    html = (output / 'index.html').read_text(encoding='utf-8')
    html = html.replace('</header>', '</header>'+addition, 1)
    for item in rows:
        view = 'giống chính diện' if item['visual_appearance_only'] == 'front_like' else 'giống nghiêng'
        observation = f"<p class=\"badge\">Quan sát: {view}; chưa xác minh nguồn.</p>"
        if item['visual_notes']:
            observation += f"<p>{escape(item['visual_notes'])}</p>"
        if item['key'] in duplicate_keys:
            observation += '<p class="badge">Có bản trùng pixel trong bộ thử, cần giữ cùng nhóm subject.</p>'
        # Insert after the unique source URL for each image, inside its caption.
        anchor = f'<a href="{escape(item["url"])}">AWS gốc</a>'
        pilot.require(anchor in html, 'Missing HTML source anchor')
        html = html.replace(anchor, anchor+observation, 1)
    with (output / 'inspection.html').open('x', encoding='utf-8') as stream:
        stream.write(html)
    report = f'''# Kiểm tra ảnh BodyM thực tế sau tải

- 20 subject / 40 photo_id / 80 file PNG ghép theo ID nguồn; ảnh gốc giữ nguyên.
- Tất cả PNG đọc được, 720 × 960, grayscale L, pixel nhị phân 0/255.
- Đã xem cả 80 ảnh qua 4 contact sheet: mask có hình giống chính diện, mask_left
  giống nghiêng. Đây là **quan sát hình ảnh**, chưa được tài liệu chính thức xác nhận
  ý nghĩa thư mục/hướng camera/cặp phiên chụp. official_view vẫn unknown.
- {len(byte_duplicates)} nhóm trùng byte ({sum(len(g) for g in byte_duplicates)} file),
  {len(pixel_duplicates)} nhóm trùng pixel; {len(pixel_groups)} nội dung pixel riêng.
  Tất cả nhóm trùng đều trong cùng subject, không có trùng pixel xuyên subject ở mẫu này.
  Không gọi 80 PNG là 80 lần chụp độc lập; không xóa/sửa bất kỳ ảnh nào.
- {len(edge_files)} ảnh có foreground chạm biên (kiểm tra pixel, không tự suy phần cơ thể đã mất).
  Có quan sát đầu/chân sát hoặc cắt mép và mảng segmentation rời; cần người duyệt.
- {sum(bool(r['visual_notes']) for r in rows)} ảnh có ghi chú trực quan cụ thể; hợp cờ
  trùng/chạm mép/ghi chú là {len(flagged)} file ở {len({r['subject_id'] for r in flagged})} subject.
  Không phải con số ảnh đã xác nhận sai; phần không cờ chưa được chuyên gia duyệt.

Xem [trang HTML đầy đủ](inspection.html), [JSON bằng chứng](image_quality_review.json),
[bảng ghép](linked_images.csv), [báo cáo trước kiểm tra trực quan](REPORT_VI.md).
Không tự gán nhãn 5 dáng hoặc loại subject vì hình ảnh khó.

Trên toàn bộ 2.505 hồ sơ số đo, vẫn {review['pending_records_union']} hồ sơ / {review['pending_unique_subject_ids']} ID
trong hàng chờ: 1 ID trùng testA/testB (2 hồ sơ khác nhau), 34 chênh chiều cao >5 cm,
các đuôi phân bố 1,5 IQR. Các loại cờ giao nhau; không cộng số này với cờ ảnh để gọi là lỗi.
Chưa biết bao nhiêu sai số thật khi chưa có nguồn xác nhận.

Có thể tiếp tục catalog ảnh–số đo từ nguồn này. Chưa đủ cơ sở train 5 nhãn đáng tin:
cần xác nhận định nghĩa view/mesh measurements, xử lý hồ sơ mơ hồ và thẩm định giả
thuyết nhãn ở PROTOCOL_VI.md. Số đo chỉ dùng phát triển đích; sản phẩm vẫn chỉ nhận
ảnh, không yêu cầu người dùng nhập số đo. Cần kiểm chứng riêng chuyển từ silhouette
thật sang ảnh RGB và segmentation đời thường. Không train trong lần thử này.

Nguồn ảnh: AWS BodyM / Amazon, tải 21/10/2026; xem download_manifest.json cho URL và SHA256.
Khai báo CC BY-NC 4.0; mâu thuẫn URL BY/NC trên trang nguồn chưa giải quyết, dùng cho
nghiên cứu phi thương mại và cần xác nhận trước dùng thương mại. Ghi công đầy đủ và
nguồn/điều kiện trong [protocol](../../data_prep/bodym_pilot_v1/PROTOCOL_VI.md).
'''
    with (output / 'VISUAL_REVIEW_VI.md').open('x', encoding='utf-8') as stream:
        stream.write(report)
    print({k: v for k, v in result.items() if k not in ('records', 'byte_duplicate_details', 'decoded_pixel_duplicate_details')})


if __name__ == '__main__':
    inspect(pilot.DEFAULT_OUTPUT)
