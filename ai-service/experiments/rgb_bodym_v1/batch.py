"""Batch wrapper around run_pipeline; no gate/weight changes or accuracy claims."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from html import escape
import csv
import json
import os
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

import torch

from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from app.utils.image_utils import load_image
from experiments.rgb_bodym_v1.pipeline import (
    SERVICE_ROOT, MODEL_DIR, DEFAULT_OUTPUT, run_pipeline, BodyMRatioPredictor,
    read_json, write_json, digest,
)
from experiments.rgb_bodym_v1.debug import render_debug

HERE=Path(__file__).resolve().parent
DEFAULT_BATCH_OUTPUT=SERVICE_ROOT/'uploads/rgb_bodym_batch_results'
EXTENSIONS={'.jpg','.jpeg','.png','.webp'}
CACHE_PROVENANCE=HERE/'smoke_20261021T140412_3336c96d/protected_inputs_before.json'
ENGINE_FILES=[
    'app/services/body_outline_analyzer.py','app/services/body_measurement.py',
    'app/services/pose_detector.py','app/services/person_segmenter.py',
    'app/utils/image_utils.py','app/utils/validators.py',
    'weights/yolov8n-pose.pt','weights/yolov8n-seg.pt',
    'training/bodym_ratio_baseline_v1/data.py',
]


def discover_images(folders):
    found=set()
    for folder in folders:
        root=Path(folder).expanduser().resolve()
        if not root.is_dir():
            raise ValueError('Input is not a directory: '+str(root))
        if root.is_relative_to(SERVICE_ROOT/'datasets'):
            raise ValueError('Use a dedicated RGB folder, not original datasets/heldouts')
        for p in root.iterdir():
            if p.is_file() and p.suffix.lower() in EXTENSIONS:
                resolved=p.resolve()
                if resolved.is_relative_to(SERVICE_ROOT/'datasets'):
                    raise ValueError('Input link resolves inside original datasets/heldouts')
                found.add(resolved)
    return sorted(found,key=lambda p:str(p).casefold())


def capture_metadata(path,images):
    if path is None:
        return {}
    path=Path(path).resolve();doc=read_json(path)
    if doc.get('schema_version')!=1 or not isinstance(doc.get('images'),list):
        raise ValueError('Expected schema_version=1 and images list')
    allowed=set(images);lookup={}
    for row in doc['images']:
        image=(path.parent/row['image_path']).resolve()
        if image not in allowed:
            raise ValueError('Review contains image outside selected input folders: '+str(image))
        if image in lookup:
            raise ValueError('Duplicate review entry: '+str(image))
        if row.get('sha256')!=digest(image):
            raise ValueError('Review/image checksum mismatch; do not apply declarations')
        view,clothing=row.get('view','unknown'),row.get('clothing','unknown')
        if view not in {'unknown','front','back','side'} or clothing not in {'unknown','fitted','loose'}:
            raise ValueError('Invalid capture declaration')
        if (view!='unknown' or clothing!='unknown') and (row.get('review_status')!='reviewed' or not row.get('reviewer','').strip()):
            raise ValueError('Non-unknown declarations need reviewed status and named reviewer')
        lookup[image]=dict(row,view=view,clothing=clothing)
    return lookup


def cache_index():
    """Only reuse historical REJECTIONS if core/weights and copied input match."""
    if not CACHE_PROVENANCE.is_file():
        return {},'historical_provenance_missing'
    known=read_json(CACHE_PROVENANCE)
    if any(name not in known or digest(SERVICE_ROOT/name)!=known[name] for name in ENGINE_FILES):
        return {},'core_or_weights_differ_from_historical_results'
    cache={}
    for path in sorted(DEFAULT_OUTPUT.glob('*/result.json')):
        r=read_json(path)
        if r.get('status')!='cannot_estimate' or r.get('mobilenet_invoked') or r.get('ratios') is not None:
            continue
        originals=list(path.parent.glob('source_original.*'))
        if len(originals)!=1:
            continue
        pose=r.get('quality',{}).get('pose',{})
        seg=r.get('quality',{}).get('segmentation',{})
        if pose.get('thresholds')!={'detection':.25,'keypoint':.5} or pose.get('inference',{}).get('image_size')!=640:
            continue
        if seg.get('inference',{}).get('detection_threshold')!=.5 or seg.get('inference',{}).get('image_size')!=640:
            continue
        capture=r.get('capture_declarations',{})
        key=(digest(originals[0]),capture.get('view'),capture.get('clothing'))
        cache[key]=(r,path.parent)
    return cache,'historical_rejections_with_same_core_weights_input_and_declarations_only'


def statistics(entries):
    counts=Counter(e['status'] for e in entries)
    accepted=counts['experimental_prediction'];rejected=counts['cannot_estimate']
    denominator=accepted+rejected
    reasons=Counter(code for e in entries for code in set(e.get('reason_codes',[])))
    groups=defaultdict(list)
    for e in entries:
        groups[e['sha256']].append(e['image_path'])
    return {'input_files':len(entries),'accepted':accepted,'rejected':rejected,'input_errors':counts['input_error'],
            'decodable_and_processed':denominator,'accepted_fraction_of_processed':accepted/denominator if denominator else None,
            'accepted_fraction_of_all_files':accepted/len(entries) if entries else None,
            'reason_image_counts':dict(reasons),'reasons_may_overlap':True,
            'content_gate_rejections_excluding_unknown_declarations':sum(bool(set(e.get('reason_codes',[]))-{'view_unconfirmed','clothing_unconfirmed'}) for e in entries if e['status']=='cannot_estimate'),
            'only_missing_capture_declarations':sum(bool(e.get('reason_codes')) and set(e['reason_codes'])<={'view_unconfirmed','clothing_unconfirmed'} for e in entries if e['status']=='cannot_estimate'),
            'unique_input_byte_checksums':len(groups),'duplicate_byte_groups':[g for g in groups.values() if len(g)>1],
            'cache_reused':sum(e.get('cache_reused',False) for e in entries),
            'not_subject_independent_or_representative':True,'ratio_prediction_accuracy_measured':False,
            'MAE_computed':False,'training_performed':False,'thresholds_changed':False,'testA_testB_used':False}


def html_report(out,entries,stats):
    def href(path):
        return escape(quote(os.path.relpath(path,out).replace('\\','/'),safe='/'))
    cards=[]
    for index,e in enumerate(entries,1):
        figures=[]
        folder=Path(e['result_folder']) if e.get('result_folder') else None
        if folder:
            for filename,label in [('rgb_exif_corrected.png','RGB sau EXIF'),('segmentation.png','Segmentation'),('silhouette_256.png','Silhouette ứng viên')]:
                path=folder/filename
                if path.is_file():
                    figures.append(f'<figure><a href="{href(path)}"><img loading="lazy" src="{href(path)}" alt="{escape(label)}"></a><figcaption>{escape(label)}</figcaption></figure>')
        debug=e.get('debug')
        extra=''
        if debug:
            full=Path(debug['full'])
            figures.append(f'<figure><a href="{href(full)}"><img loading="lazy" src="{href(full)}" alt="Dải proxy và vị trí tay gây từ chối"></a><figcaption>Debug: chấm đỏ = giao cẳng tay/thân</figcaption></figure>')
            extra=' · '.join(f'<a href="{href(Path(debug["folder"])/name)}">{escape(name)}</a>' for name in debug['crops'])
            extra+=f' · <a href="{href(Path(debug["diagnosis"]))}">Chi tiết từng hàng ảnh</a>'
        r=e.get('ratios')
        values=(f'Eo/hông={r["waist_hip"]:.5f}; ngực/hông={r["chest_hip"]:.5f}. Kết quả nghiên cứu, chưa xác thực trên RGB.' if r else 'Không trả tỷ lệ; MobileNet không được gọi cho ảnh từ chối.')
        interval_text=''
        if e.get('intervals'):
            v=e['intervals']['values']
            interval_text='<p>Khoảng tham khảo từ BodyM: '+escape('; '.join(f'{k}=[{x["lower"]:.5f}, {x["upper"]:.5f}]' for k,x in v.items()))+'. Độ phủ trên RGB chưa được xác minh.</p>'
        links=f'<a href="{href(folder/"result.json")}">JSON pipeline</a>' if folder else ''
        reason='; '.join(e.get('reason_codes',[])) or e.get('error','Không có lý do từ chối')
        cards.append(f'<section id="image-{index}"><h2>{index}. {escape(Path(e["image_path"]).name)} — {escape(e["status"])}</h2><p><code>{escape(e["image_path"])}</code></p><p>{escape(reason)}</p><p>{escape(values)}</p>{interval_text}<p>view={escape(e["view"])}; clothing={escape(e["clothing"])}; dùng lại kết quả={e.get("cache_reused",False)}. {links}</p><div class="images">{"".join(figures)}</div><p>{extra}</p></section>')
    fraction=stats['accepted_fraction_of_processed']
    rate='không có mẫu' if fraction is None else f'{fraction*100:.1f}%'
    reasons=''.join(f'<tr><td>{escape(k)}</td><td>{v}</td></tr>' for k,v in stats['reason_image_counts'].items())
    page=f'''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FashionAI — batch RGB</title>
    <style>body{{font:16px/1.5 system-ui;background:#edf2f7;color:#15334b;margin:0}}main{{max-width:1450px;margin:auto;padding:20px}}header,section{{background:white;padding:20px;border-radius:10px;margin-bottom:20px}}h2,code{{overflow-wrap:anywhere}}.images{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}}figure{{margin:0}}img{{width:100%;height:350px;object-fit:contain;background:#ddd}}figcaption{{font-size:14px}}table{{border-collapse:collapse}}td,th{{border:1px solid #bbc;padding:6px}}.notice{{background:#fff0c9;padding:12px}}@media(max-width:750px){{.images{{grid-template-columns:1fr 1fr}}}}</style>
    <main><header><h1>Batch kiểm tra RGB → silhouette → hai tỷ lệ</h1><p>{stats['input_files']} file; đạt {stats['accepted']}; từ chối {stats['rejected']}; lỗi đọc ảnh {stats['input_errors']}. Tỷ lệ đạt trên ảnh đã xử lý: {rate}.</p>
    <p class="notice">Đây là tỷ lệ qua bộ lọc trong bộ thử cục bộ, KHÔNG phải Accuracy hoặc MAE. Không có số đo RGB thật để đánh giá. Mặc định view/clothing chưa xác nhận; không tự coi ảnh chính diện hay ôm vừa. Nhiều ảnh có thể từ cùng người hoặc là crop/control.</p>
    <p>Giữ nguyên toàn bộ bộ lọc, model và preprocessing. Với ảnh đạt điều kiện, chạy nguyên checkpoint MobileNet; khoảng BodyM không bảo đảm độ phủ RGB.</p><p><a href="summary.json">Thống kê JSON</a> · <a href="results.csv">Bảng CSV</a> · <a href="review_template.json">Mẫu ghi nhận view/clothing từng ảnh</a></p>
    <details><summary>Số ảnh theo lý do (các lý do có thể chồng nhau)</summary><table><tr><th>Lý do</th><th>Ảnh</th></tr>{reasons}</table></details></header>{''.join(cards)}</main></html>'''
    with (out/'inspection.html').open('x',encoding='utf-8') as stream:
        stream.write(page)


def run_batch(folders,*,output_root=DEFAULT_BATCH_OUTPUT,review_file=None,reuse_previous=False,
              analyzer_factory=BodyOutlineAnalyzer,predictor_factory=BodyMRatioPredictor):
    images=discover_images(folders)
    if not images:
        raise ValueError('No JPEG/PNG/WEBP images in the selected folder(s); scan is nonrecursive')
    metadata=capture_metadata(review_file,images)
    root=Path(output_root).expanduser().resolve()
    if not root.is_relative_to(SERVICE_ROOT):
        raise ValueError('Batch output must stay under ai-service')
    if root.is_relative_to(SERVICE_ROOT/'datasets'):
        raise ValueError('Do not place batch outputs in original datasets')
    out=root/f'{datetime.now(timezone.utc):%Y%m%dT%H%M%S}_{uuid4().hex[:8]}'
    out.mkdir(parents=True,exist_ok=False)
    protected={name:digest(SERVICE_ROOT/name) for name in ENGINE_FILES}
    for p in MODEL_DIR.iterdir():
        if p.is_file():
            protected[str(p.relative_to(SERVICE_ROOT)).replace('\\','/')]=digest(p)
    for p in images:
        if p.is_relative_to(SERVICE_ROOT):
            protected[str(p.relative_to(SERVICE_ROOT)).replace('\\','/')]=digest(p)
    write_json(out/'protected_inputs_before.json',protected)
    cache,cache_policy=cache_index() if reuse_previous else ({},'disabled')
    analyzer=None;predictor=None;entries=[];template=[]
    def shared_predictor():
        nonlocal predictor
        if predictor is None:
            predictor=predictor_factory()
        return predictor
    for number,path in enumerate(images,1):
        sha=digest(path);capture=metadata.get(path,{})
        view,clothing=capture.get('view','unknown'),capture.get('clothing','unknown')
        template.append({'image_path':str(path),'sha256':sha,'view':'unknown','clothing':'unknown',
                         'review_status':'unreviewed','reviewer':'','notes':''})
        entry={'image_path':str(path),'sha256':sha,'view':view,'clothing':clothing,
               'capture_review':capture,'cache_reused':False,'ratios':None,'intervals':None,
               'debug':None,'result_folder':None,'model_invoked':False}
        try:
            load_image(path)
        except (ValueError,OSError) as exc:
            entry.update(status='input_error',reason_codes=[],error=str(exc))
            entries.append(entry)
            continue
        hit=cache.get((sha,view,clothing))
        if hit:
            result,folder=hit;entry['cache_reused']=True
        else:
            if analyzer is None:
                analyzer=analyzer_factory()
            try:
                result,folder=run_pipeline(path,output_root=out/'pipeline_results',view=view,clothing=clothing,
                                           analyzer=analyzer,predictor_factory=shared_predictor,compare_bodym=False)
            except (ValueError,OSError,RuntimeError) as exc:
                write_json(out/'batch_aborted.json',{'image_path':str(path),'error':str(exc),'completed_entries':entries,
                           'source_data_changed':False,'note':'Pipeline/model failure; not counted as a rejected input. Fix only after diagnosis.'})
                raise
        entry.update(status=result['status'],reason_codes=[r['code'] for r in result['reasons']],
                     warning_codes=[r['code'] for r in result['warnings']],result_folder=str(folder),
                     pose_person_count=result['quality']['pose']['person_count'],
                     segmentation_person_count=result['quality']['segmentation']['person_count'],
                     ratios=result['ratios'],intervals=result['intervals'],model_invoked=result['mobilenet_invoked'])
        entry['debug']=render_debug(folder,out/'debug'/f'{number:03d}_{path.stem[:40]}')
        entries.append(entry)
        print(f'{number}/{len(images)} {path.name}: {entry["status"]} cached={entry["cache_reused"]}',flush=True)
    stats=statistics(entries)
    stats.update(cache_policy=cache_policy,input_directories=[str(Path(p).resolve()) for p in folders],
                 review_file=str(Path(review_file).resolve()) if review_file else None,
                 note='No human RGB measurement ground truth supplied; no regression accuracy calculation')
    write_json(out/'summary.json',stats);write_json(out/'results.json',entries)
    write_json(out/'review_template.json',{'schema_version':1,'declarations_are_observations_not_verified_anatomical_truth':True,'images':template})
    fields=['image_path','sha256','status','view','clothing','reason_codes','warning_codes','model_invoked','waist_hip','chest_hip','cache_reused','result_folder','error']
    with (out/'results.csv').open('x',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
        for e in entries:
            row={k:e.get(k,'') for k in fields}
            row.update(reason_codes=';'.join(e.get('reason_codes',[])),warning_codes=';'.join(e.get('warning_codes',[])),
                       waist_hip=e['ratios']['waist_hip'] if e['ratios'] else '',chest_hip=e['ratios']['chest_hip'] if e['ratios'] else '')
            writer.writerow(row)
    html_report(out,entries,stats)
    changed=[name for name,sha in protected.items() if digest(SERVICE_ROOT/name)!=sha]
    write_json(out/'integrity.json',{'protected_files_checked':len(protected),'changed':changed,'thresholds_changed':False,'training_performed':False})
    if changed:
        raise RuntimeError('Protected input changed: '+str(changed))
    return stats,out
