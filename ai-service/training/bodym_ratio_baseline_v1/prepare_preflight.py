"""Input gate before BodyM regression. No training if image/view evidence is absent.

Reuse the completed EDA/candidates. Write only NEW local review/preflight artifacts;
never infer camera view from a directory name or approve an image automatically.
"""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from html import escape
import importlib.metadata
import json
import math
import os
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = HERE/'preflight_v1'
DATA = BASE/'datasets/bodym_full_v1'
STUDY = BASE/'analysis/bodym_ratio_study_v1/results'
sys.path.insert(0, str(STUDY.parent))
from analyze import digest, protected_inputs


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def read_lines(path):
    with Path(path).open(encoding='utf-8') as stream:
        return [json.loads(line) for line in stream]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def save(name, value):
    with (OUT/name).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)


def image_link(local_path):
    path = DATA/local_path
    require(path.resolve().is_relative_to(DATA/'images/train'), 'Only source train images allowed')
    return os.path.relpath(path, OUT).replace('\\', '/')


def representative_sample(candidates, subjects, stats):
    buckets = defaultdict(list)
    for row in candidates:
        source = subjects[row['subject_key']]
        m = source['measurements_original_cm']
        gender = source['metadata_original']['gender']
        wh = float(m['waist'])/float(m['hip'])
        ch = float(m['chest'])/float(m['hip'])
        cut = stats[gender]['metrics']['waist_hip']
        quartile = sum(wh > cut[name] for name in ('p25','median','p75'))
        buckets[(gender,quartile)].append((ch,row))
    selected = []
    for (gender, quartile), rows in sorted(buckets.items()):
        rows.sort(key=lambda entry:(entry[0],entry[1]['subject_key']))
        require(len(rows) >= 6, 'Insufficient subjects for representative review sample')
        for i in range(6):
            row = rows[round(i*(len(rows)-1)/5)][1]
            selected.append((row,gender,quartile+1))
    require(len(selected)==48 and len({r['subject_key'] for r,_,_ in selected})==48, 'Expected 48 distinct sample subjects')
    return selected


def create_page(examples, negatives):
    cards = []
    for item in examples:
        figures = ''.join(f'''<figure><a href="{escape(img['path'])}" target="_blank" rel="noopener">
          <img loading="lazy" src="{escape(img['path'])}" alt="BodyM {escape(img['variant'])}, hướng chưa xác minh"></a>
          <figcaption>{escape(img['variant'])} · hướng chưa xác minh<br><code>{escape(img['key'])}</code></figcaption></figure>'''
                          for img in item['images'])
        cards.append(f'''<article data-key="{escape(item['subject_key'])}" data-gender="{item['gender']}">
          <h2>{item['index']:02d} · {item['gender']} · nhóm W/H Q{item['waist_hip_quartile']}</h2>
          <p><code>{escape(item['subject_key'])}</code></p><p>W/H={item['waist_hip']:.4f}; C/H={item['chest_hip']:.4f}.
          Đây là tỷ lệ số đo nguồn, không phải dự đoán model hoặc nhãn dáng.</p>
          <p>Kiểm tra cấu trúc ứng viên đã đạt; tay che thân, tư thế, trang phục và hướng chưa được duyệt.</p>
          <div class="images">{figures}</div><div class="review">
          <label>Hướng quan sát của ảnh mask<select data-field="observed_view"><option value="unreviewed">Chưa rà soát</option>
          <option value="frontal_like">Giống hình chiếu chính diện (chưa xác nhận camera)</option><option value="side_like">Giống nghiêng</option>
          <option value="uncertain">Không xác định được</option></select></label>
          <label>Chất lượng ảnh mask<select data-field="quality"><option value="unreviewed">Chưa rà soát</option>
          <option value="appears_suitable">Quan sát thấy phù hợp, cần lưu bằng chứng</option><option value="reject">Không phù hợp</option>
          <option value="uncertain">Chưa đủ căn cứ</option></select></label>
          <label>Ghi chú / căn cứ xác minh<input data-field="evidence" placeholder="Mô tả tay, đầu–chân, phần mất mask, tài liệu hướng..."></label>
          </div><p class="notice">Quan sát này không tự chuyển thành ảnh được chấp nhận train hoặc camera view chính thức.</p></article>''')
    negative_cards = ''.join(f'''<figure><a href="{escape(row['path'])}" target="_blank" rel="noopener">
      <img loading="lazy" src="{escape(row['path'])}" alt="Ví dụ ảnh mang cờ cấu trúc"></a>
      <figcaption><code>{escape(row['key'])}</code><br>{escape(', '.join(row['flags']))}</figcaption></figure>'''
                           for row in negatives)
    embedded = json.dumps(examples, ensure_ascii=False).replace('<','\\u003c')
    html = '''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
      <title>FashionAI · Cổng kiểm tra ảnh BodyM trước train</title><style>
      *{box-sizing:border-box}body{font:16px/1.5 system-ui,sans-serif;background:#edf2f7;color:#183249;margin:0}
      main{max-width:1180px;margin:auto;padding:24px}header,section,article{background:white;border:1px solid #cbd8e3;border-radius:12px;padding:22px;margin-bottom:20px}
      h1{font-size:28px;line-height:1.25}h2{font-size:21px}.notice{background:#fff0cd;border-left:4px solid #a16b00;padding:12px}
      .images,.review,.negative{display:grid;grid-template-columns:1fr 1fr;gap:16px}figure{margin:0;background:#f6f8fa;padding:12px;border:1px solid #d8e1e8;border-radius:8px}
      img{width:100%;height:350px;object-fit:contain}figcaption,code{font-size:13px;overflow-wrap:anywhere}a{color:#075d9f}
      select,input,button{font:inherit;padding:10px;width:100%;margin-top:6px}button{cursor:pointer;background:#164f7d;color:white;border:0;border-radius:6px}
      label{display:block}.review{margin-top:16px}.review label:last-child{grid-column:1/-1}[hidden]{display:none!important}
      @media(max-width:650px){.images,.review,.negative{grid-template-columns:1fr}main{padding:10px}}
      </style><main><header><h1>Kiểm tra ảnh BodyM trước MobileNetV3</h1>
      <p class="notice"><b>TRAIN CHƯA ĐƯỢC BẬT.</b> 1.981 ảnh ứng viên không đồng nghĩa 1.981 ảnh đã được duyệt.
      Mapping số đo/ảnh đã có; hướng chụp và mức phù hợp của ảnh vẫn thiếu bản ghi xác minh.</p>
      <p>Mẫu 48 subject: 24 female + 24 male, trải các nhóm W/H và C/H theo thống kê train đã có.
      Không dùng nhãn 5 dáng, testA hoặc testB để chọn mẫu. Bên phải chỉ là object mask_left cùng photo_id để đối chiếu,
      không tự coi là cặp trước/nghiêng hoặc cùng phiên chụp đã được xác nhận.</p>
      <p>Silhouette có thể không phân biệt trước/sau. Mask liền khối có thể vẫn mất vùng cơ thể hoặc bao gồm trang phục.
      Chọn đúng loại ảnh nhất quán cần căn cứ hướng và protocol chất lượng, không chỉ tên thư mục.</p>
      <p><a href="preflight.json">Kết quả cổng dữ liệu</a> · <a href="smoke_preprocessing.json">Smoke tiền xử lý CPU</a> ·
      <a href="REPORT_VI.md">Báo cáo</a> · <a href="review_sample.json">Danh sách mẫu</a> ·
      <a href="https://registry.opendata.aws/bodym/">Nguồn AWS</a></p>
      <label>Người rà soát<input id="reviewer" placeholder="Tên hoặc mã người rà"></label>
      <label>Lọc nhóm<select id="filter"><option value="all">Toàn bộ 48 mẫu</option><option value="female">Female (24)</option><option value="male">Male (24)</option></select></label>
      <button id="export">Xuất ghi chú rà soát ra JSON mới</button><p id="progress">Chưa có ghi chú.</p>
      <p>Ghi chú chỉ giữ trong trang đang mở đến khi xuất. Không ghi đè dataset hoặc tự cấp quyền train.</p></header>'''
    html += ''.join(cards)
    html += '<section><h2>8 ảnh đối chứng mang cờ từ phân tích đã có</h2><p>Để nhận biết nguy cơ cắt khung và mất đoạn mask; không dùng các ảnh này làm dữ liệu train đã duyệt.</p><div class="negative">'+negative_cards+'</div></section>'
    html += '<script>const samples='+embedded+''';
      const cards=[...document.querySelectorAll('article[data-key]')];
      function reviews(){return cards.map(card=>{const fields={};card.querySelectorAll('[data-field]').forEach(input=>fields[input.dataset.field]=input.value);
      return {subject_key:card.dataset.key,...fields};}).filter(row=>row.observed_view!=='unreviewed'||row.quality!=='unreviewed'||row.evidence.trim());}
      function progress(){document.getElementById('progress').textContent=`Đã ghi chú ${reviews().length} / 48 subject; chưa tự duyệt ảnh train.`;}
      document.querySelectorAll('[data-field]').forEach(input=>input.addEventListener('change',progress));
      document.getElementById('filter').addEventListener('change',event=>cards.forEach(card=>card.hidden=event.target.value!=='all'&&card.dataset.gender!==event.target.value));
      document.getElementById('export').addEventListener('click',()=>{
      const value={created_at:new Date().toISOString(),reviewer:document.getElementById('reviewer').value.trim(),
      scope:'manual_observations_only_not_training_approval',source_sample_count:samples.length,approved_for_training:false,
      official_camera_view_verified:false,annotations:reviews()};
      const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:'application/json'}));
      const link=document.createElement('a');link.href=url;link.download='bodym_view_quality_observations.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
      });</script></main></html>'''
    with (OUT/'review.html').open('x',encoding='utf-8') as stream:
        stream.write(html)


def smoke_preprocessing(examples, subjects):
    import time
    import numpy as np
    from PIL import Image
    import torch
    import torchvision
    started = time.monotonic()
    tensors, targets = [], []
    for row in examples:
        source = subjects[row['subject_key']]
        require(source['source_split']=='train' and not source['hard_holds'], 'Forbidden smoke input')
        path = DATA/row['candidate_local_path']
        with Image.open(path) as image:
            image = image.convert('L')
            resized_width, resized_height = round(image.width*256/max(image.size)),round(image.height*256/max(image.size))
            resized = image.resize((resized_width,resized_height),Image.Resampling.NEAREST)
            canvas = Image.new('L',(256,256),0)
            canvas.paste(resized,((256-resized_width)//2,(256-resized_height)//2))
            tensor = torch.from_numpy(np.array(canvas,dtype=np.float32)/255).unsqueeze(0).repeat(3,1,1)
            tensor = (tensor-torch.tensor([.485,.456,.406])[:,None,None])/torch.tensor([.229,.224,.225])[:,None,None]
            require((resized_width,resized_height)==(192,256),'Unexpected aspect-preserving resize')
        m=source['measurements_original_cm']
        target=torch.tensor([math.log(float(m['waist'])/float(m['hip'])),
                             math.log(float(m['chest'])/float(m['hip']))],dtype=torch.float32)
        tensors.append(tensor); targets.append(target)
    x,y=torch.stack(tensors),torch.stack(targets)
    require(x.shape==(48,3,256,256) and y.shape==(48,2),'Incorrect regression tensor shape')
    require(bool(torch.isfinite(x).all()) and bool(torch.isfinite(y).all()),'Non-finite preprocessing')
    # An input-only smoke test. No random/pretrained model, gradients, optimizer or checkpoint.
    result={'passed':True,'scope':'CPU_preprocessing_and_targets_only_not_finetuning_smoke',
            'real_subjects':48,'input_shape':list(x.shape),'target_shape':list(y.shape),
            'letterbox_resize':[192,256],'canvas':[256,256],'targets':['log(W/H)','log(C/H)'],
            'device':str(x.device),'torch':torch.__version__,'torchvision':torchvision.__version__,
            'finite':True,'elapsed_seconds':round(time.monotonic()-started,3),
            'model_loaded':False,'weights_downloaded':False,'optimizer_steps':0,'training_performed':False}
    save('smoke_preprocessing.json',result)
    return result


def main():
    require(not OUT.exists(),'Preflight output exists; choose an explicitly new version, do not overwrite')
    OUT.mkdir()
    before=protected_inputs()
    save('protected_inputs_before.json',before)
    proposals=read_lines(STUDY/'one_image_proposals.jsonl')
    subjects={r['subject_key']:r for r in read_lines(DATA/'subject_manifest.jsonl') if r['source_split']=='train'}
    candidates=[r for r in proposals if r['candidate']]
    require(len(candidates)==1981,'Candidate analysis changed; review new inputs before proceeding')
    require(all(not subjects[r['subject_key']]['hard_holds'] for r in candidates),'Candidate has a source hold')
    image_index={r['key']:r for r in read_lines(DATA/'image_manifest.jsonl') if r['source_split']=='train'}
    examples=[]
    for index,(row,gender,quartile) in enumerate(representative_sample(candidates,subjects,read(STUDY/'ratio_statistics.json')),1):
        c=row['candidate']; source=subjects[row['subject_key']];m=source['measurements_original_cm']
        require(image_index[c['key']]['subject_key']==row['subject_key'],'Source linkage mismatch')
        left_key=c['key'].replace('/mask/','/mask_left/')
        require(left_key in image_index,'Missing comparison variant')
        variants=[image_index[c['key']],image_index[left_key]]
        examples.append({'index':index,'subject_key':row['subject_key'],'gender':gender,'waist_hip_quartile':quartile,
              'waist_hip':float(m['waist'])/float(m['hip']),'chest_hip':float(m['chest'])/float(m['hip']),
              'candidate_local_path':c['local_path'], 'candidate_key':c['key'],
              'images':[{'path':image_link(img['local_path']),'variant':img['source_variant'],'key':img['key'],
                         'sha256':img['sha256']} for img in variants],
              'official_view':'unknown','approved_for_training':False})
    save('review_sample.json',examples)
    negatives=[]
    audit=read_lines(STUDY/'image_structural_audit.jsonl')
    for flag,quota in [('more_than_2pct_foreground_outside_main_component',4),('main_component_within_1pct_frame',4)]:
        rows=[r for r in audit if flag in r['quality_flags']]
        for row in sorted(rows,key=lambda r:r['key'])[:quota]:
            negatives.append({'key':row['key'],'path':image_link(row['local_path']),'flags':row['quality_flags']})
    save('negative_examples.json',negatives)
    create_page(examples,negatives)
    smoke=smoke_preprocessing(examples,subjects)
    versions={}
    for name in ['torch','torchvision','torch-directml']:
        try:versions[name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:versions[name]=None
    approved=[r for r in candidates if r.get('approved_for_training') and r.get('front_view_verified')]
    gate={'created_at':datetime.now(timezone.utc).isoformat(),'status':'STOP_BEFORE_TRAIN_VIEW_AND_QUALITY_EVIDENCE_MISSING',
          'reason_from_user_requirement':'Requirements 2–3: verify suitable images/view; stop before training if evidence is insufficient',
          'existing_structural_candidates':len(candidates),'view_and_quality_approved_subjects':len(approved),
          'sample_subjects':len(examples),'sample_pngs_for_comparison':96,'negative_example_pngs':len(negatives),
          'camera_directory_semantics_verified':False,
          'evidence':{'existing_flags':'All candidate front_view_verified and approved_for_training are false',
                      'author_documents':'Describe frontal/lateral silhouettes but do not connect folder/photo_id to camera view',
                      'visual_observations':'front-like projection observations do not establish camera direction or full-cohort quality'},
          'source_urls':['https://registry.opendata.aws/bodym/','https://adversarialbodysim.github.io/',
                         'https://adversarialbodysim.github.io/files/paper.pdf'],
          'environment':versions,'proposed_device':'cpu','DirectML_installed_or_environment_changed':False,
          'actual_train_subjects':0,'actual_train_images':0,'actual_epochs':0,'actual_train_seconds':0,
          'actual_validation_metrics':None,'actual_calibration_metrics':None,'checkpoint':None,
          'finetuning_smoke_performed':False,'input_smoke_passed':smoke['passed'],
          'pretrained_weights_downloaded':False,'new_training_split_frozen':False,
          'testA_testB_used_for_optimization':False,'shape_labels_assigned':0,'thresholds_changed':False,
          'training_performed':False}
    save('preflight.json',gate)
    report='''# BodyM MobileNetV3: dừng ở cổng dữ liệu trước train

Đã dùng lại ứng viên, audit và thống kê hiện có; không chạy lại phân tích quần thể.
Đã tạo review.html cho 48 subject train (24 female, 24 male), trải các nhóm tỷ lệ
nguồn, kèm 96 object mask/mask_left để đối chiếu và 8 ảnh đối chứng có cờ kỹ thuật.
Không dùng nhãn 5 dáng hoặc testA/testB để chọn mẫu. Trang cho xuất ghi chú quan sát
ra JSON mới; không tự ghi đè dataset hoặc chấp nhận ảnh train.

## Kết quả kiểm tra trước huấn luyện

- 1.981 subject có ảnh ứng viên cấu trúc; 0 subject có bản ghi xác minh hướng và
  phê duyệt chất lượng để train. Không biến các cờ false thành true bằng tên thư mục.
- Tài liệu AWS/trang tác giả/paper xác nhận BodyM có ảnh frontal và lateral nhưng
  chưa giải thích view theo thư mục hoặc photo_id; hình minh họa paper không đủ xác
  nhận toàn bộ 1.981 ảnh. Quan sát front-like không được ghi thành camera front chắc chắn.
- Cấu trúc mask liền và đủ lề không xác nhận tay không che eo, không mất vùng thân
  hoặc quần áo phù hợp; cần bản ghi rà soát có căn cứ cho tập thực sự dùng.
- Môi trường có torch 2.14.1+cpu, torchvision 0.29.1+cpu; DirectML chưa cài.
  Không thay môi trường FashionNet/YOLO, không cài DirectML.
- Smoke tiền xử lý CPU: 48 ảnh thật → [48,3,256,256], giữ tỷ lệ 192×256 + padding,
  target [48,2] là log(W/H),log(C/H), tất cả hữu hạn. Không dùng model ngẫu nhiên
  hoặc báo sai số giả; chưa có smoke fine-tuning, forward/backward hay optimizer.

## Vì sao chưa train?

Theo điều kiện 2–3 của yêu cầu hiện tại: nếu chưa đủ căn cứ xác định ảnh phù hợp thì
dừng trước train. Thiếu nằm ở bằng chứng view/chất lượng, chưa có lỗi CPU được xác nhận.
Chưa tải weights pretrained, tạo split train được duyệt, train hoặc đánh giá calibration.

| Hạng mục yêu cầu báo cáo | Kết quả thực tế |
|---|---|
| Subject / ảnh thực sự train | 0 / 0 |
| Epoch / thời gian train | 0 / 0 giây |
| Thiết bị train | Chưa train; CPU dành cho smoke tiền xử lý |
| Validation MAE/RMSE/bias/P90 | Chưa có |
| Calibration | Chưa thực hiện |
| Checkpoint | Chưa tạo |

## Cần bổ sung để có thể tiếp tục

1. Căn cứ hướng của loại ảnh chọn: tài liệu nguồn nối folder/photo_id với view,
   hoặc protocol view được kiểm chứng và ghi rõ phạm vi quan sát. Không tự đồng nhất
   mask=front hoặc dùng suy đoán trước/sau từ silhouette làm xác minh nguồn.
2. Bản ghi rà chất lượng của ảnh thực sự chọn (mỗi subject một ảnh nhất quán): đủ
   thân, không mất vùng mask, tư thế/trang phục/che khuất phù hợp; giữ trường hợp không rõ.
3. Sau khi có tập thực sự đủ điều kiện, mới khóa split theo subject và chạy smoke
   fine-tuning rồi baseline. Không lấy lại kế hoạch 2.005 subject trước lọc làm split được duyệt.

Những giới hạn sau này vẫn gồm mơ hồ chiều sâu từ một silhouette, khác biệt giữa
silhouette và ảnh RGB mặc đồ thông thường, protocol đo BodyM và giấy phép phi thương
mại còn cần làm rõ. Không có nhãn 5 dáng được gán hoặc ngưỡng nào được sửa.

Nguồn: https://registry.opendata.aws/bodym/ ; https://adversarialbodysim.github.io/ ;
https://adversarialbodysim.github.io/files/paper.pdf

Mở trang từ thư mục FashionAI:

```powershell
Invoke-Item .\\ai-service\\training\\bodym_ratio_baseline_v1\\preflight_v1\\review.html
```

Không sửa dataset gốc, FashionNet, YOLO, ResNet18 v1, frontend/backend/API/CSDL.
Đã dừng trước train theo cổng dữ liệu mà người dùng yêu cầu.
'''
    with (OUT/'REPORT_VI.md').open('x',encoding='utf-8') as stream:
        stream.write(report)
    changed=[name for name,sha in before.items() if digest(BASE/name)!=sha]
    require(not changed,f'Protected inputs changed: {changed}')
    save('integrity.json',{'existing_files_checked':len(before),'changed':changed,'training_performed':False})
    print(json.dumps(gate,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
