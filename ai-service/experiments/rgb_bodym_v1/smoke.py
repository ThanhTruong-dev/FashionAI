"""Reuse the existing body.jpg run, test local negatives and source-domain regressor.

Does not download/train, change gates, infer rejected RGB ratios or open heldouts.
Run from ai-service: python -B -m experiments.rgb_bodym_v1.smoke
"""
from datetime import datetime, timezone
from html import escape
import json
import os
from pathlib import Path
from uuid import uuid4

import numpy as np
from PIL import Image
import torch

from app.services.body_measurement import estimate_visible_outline
from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from experiments.rgb_bodym_v1.pipeline import (
    SERVICE_ROOT, MODEL_DIR, DEFAULT_OUTPUT, BodyMRatioPredictor, read_json, write_json,
    digest, run_pipeline, letterbox_tensor,
)

HERE=Path(__file__).resolve().parent


def page(out, cases):
    cards=[]
    for case in cases:
        folder=Path(case['folder'])
        figures=[]
        for filename,label in [('rgb_exif_corrected.png','RGB gốc (đã chỉnh EXIF)'),
                               ('pose.png','YOLO Pose'),('segmentation.png','YOLO Segmentation'),
                               ('silhouette_256.png','Silhouette ứng viên; ảnh từ chối KHÔNG được đưa vào mạng')]:
            path=folder/filename
            if path.is_file():
                href=escape(os.path.relpath(path,out).replace('\\','/'))
                figures.append(f'<figure><a href="{href}"><img src="{href}" alt="{escape(label)}"></a><figcaption>{escape(label)}</figcaption></figure>')
        href=escape(os.path.relpath(folder/'result.json',out).replace('\\','/'))
        reasons=', '.join(case['reasons'])
        cards.append(f'<section><h2>{escape(case["case"])}: {escape(case["status"])}</h2><p>Lý do: {escape(reasons)}</p><p>MobileNet được gọi: {case["mobilenet_invoked"]}. <a href="{href}">JSON kết quả</a></p><div>{"".join(figures)}</div></section>')
    comparison=escape(os.path.relpath(Path(cases[0]['folder'])/'silhouette_comparison.jpg',out).replace('\\','/'))
    html=f'''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>FashionAI: smoke RGB → BodyM</title><style>body{{font:16px/1.5 system-ui;margin:20px;background:#eef2f7;color:#163047}}
    main{{max-width:1400px;margin:auto}}section{{padding:18px;background:white;border-radius:10px;margin-bottom:20px}}
    section div{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}}figure{{margin:0}}img{{width:100%;height:350px;object-fit:contain;background:#ddd}}
    figcaption{{font-size:14px}}.wide{{height:auto;max-height:400px}}code{{overflow-wrap:anywhere}}@media(max-width:700px){{section div{{grid-template-columns:1fr 1fr}}}}</style><main>
    <h1>Pipeline thử nghiệm RGB → silhouette → tỷ lệ BodyM</h1>
    <p>Đây là kết quả smoke thực tế trên ảnh đã có. Không có ảnh RGB nào trong lần này vượt mọi kiểm tra; không trả tỷ lệ cho ảnh bị từ chối.</p>
    <p>Unit test đã kiểm tra nhánh thành công bằng hình học giả lập và checkpoint thật; việc đó chỉ chứng minh phần mềm nối đúng, không kiểm chứng độ chính xác trên người thật.</p>
    {''.join(cards)}<section><h2>So sánh định dạng với 8 ảnh BodyM fit</h2><a href="{comparison}"><img class="wide" src="{comparison}" alt="RGB silhouette beside BodyM fit examples"></a>
    <p>Cùng màu 0/255 và preprocessing chưa làm quần áo, tư thế, camera, tỷ lệ khung và framing trở thành tương đương.</p></section>
    <p><a href="summary.json">Thống kê smoke</a> · <a href="integrity.json">Kiểm tra không đổi file cũ</a> · <a href="counterfactual_capture_check.json">Tay vẫn chặn khi giả định front/fitted</a></p></main></html>'''
    with (out/'inspection.html').open('x',encoding='utf-8') as stream:
        stream.write(html)


def main():
    torch.set_num_threads(4)
    now=datetime.now(timezone.utc)
    out=HERE/f'smoke_{now:%Y%m%dT%H%M%S}_{uuid4().hex[:8]}'
    out.mkdir(exist_ok=False)
    historical=read_json(SERVICE_ROOT/'training/bodym_ratio_baseline_v1/preflight_v2/protected_inputs_before.json')
    changed=[name for name,sha in historical.items() if digest(SERVICE_ROOT/name)!=sha]
    if changed:
        raise ValueError('Protected original input changed: '+str(changed))
    protected=dict(historical)
    extra=[SERVICE_ROOT/'weights/yolov8n-pose.pt',SERVICE_ROOT/'weights/yolov8n-seg.pt',
           SERVICE_ROOT/'app/services/body_measurement.py',SERVICE_ROOT/'app/services/body_outline_analyzer.py',
           SERVICE_ROOT/'app/services/person_segmenter.py',SERVICE_ROOT/'app/services/pose_detector.py',
           SERVICE_ROOT/'app/utils/image_utils.py',SERVICE_ROOT/'app/utils/validators.py']
    extra += [p for p in MODEL_DIR.iterdir() if p.is_file()]
    extra += [p for p in (SERVICE_ROOT/'training/bodym_ratio_baseline_v1').glob('*') if p.is_file()]
    extra += [SERVICE_ROOT/'uploads/body.jpg',*[p for p in (SERVICE_ROOT/'uploads/pose_test_inputs').iterdir() if p.is_file()]]
    for path in extra:
        protected[str(path.relative_to(SERVICE_ROOT)).replace('\\','/')]=digest(path)
    write_json(out/'protected_inputs_before.json',protected)
    previous=sorted(DEFAULT_OUTPUT.glob('body_*/result.json'))
    if not previous:
        raise ValueError('Run test_rgb_bodym.py uploads/body.jpg once; reuse its result here')
    previous=[path for path in previous if read_json(path)['capture_declarations']=={
        'view':'unknown','clothing':'unknown','source':'operator_declaration_not_model_verified'}]
    body_path=previous[-1]
    body=read_json(body_path)
    records=[('body.jpg',body,body_path.parent)]
    analyzer=BodyOutlineAnalyzer()
    for name in ['no_person.png','bus.jpg','upper_body.jpg']:
        result,folder=run_pipeline(SERVICE_ROOT/'uploads/pose_test_inputs'/name,analyzer=analyzer,compare_bodym=False)
        if result['status']!='cannot_estimate' or result['mobilenet_invoked'] or result['ratios'] is not None:
            raise RuntimeError('A local negative input passed unexpectedly: '+name)
        records.append((name,result,folder))
    # Counterfactual declarations are deliberately optimistic, NOT annotation truth.
    segmentation=dict(body['quality']['segmentation'])
    with Image.open(body_path.parent/'person_mask_native.png') as image:
        mask=np.asarray(image)>0
    segmentation['instances']=[{**body['quality']['segmentation']['instances'][0],'mask':mask}]
    quality=estimate_visible_outline(body['quality']['pose'],segmentation,(mask.shape[1],mask.shape[0]),view='front',clothing='fitted')
    codes=[r['code'] for r in quality['reasons']]
    if quality['status']!='cannot_estimate' or 'arms_touch_analysis_band' not in codes:
        raise RuntimeError('Expected actual arm interference was not preserved')
    write_json(out/'counterfactual_capture_check.json',{'kind':'counterfactual_declarations_NOT_verified_front_or_fitted',
               'source_rgb':str(SERVICE_ROOT/'uploads/body.jpg'),'actual_pose_and_mask_reused':True,
               'status':quality['status'],'reasons':quality['reasons'],'warnings':quality['warnings'],
               'mobilenet_invoked':False,'body_shape':None})
    # Independently exercise the regressor on ONE pre-existing source-fit silhouette.
    with (MODEL_DIR/'manifest_locked.jsonl').open(encoding='utf-8') as stream:
        source_fit=next(r for r in map(json.loads,stream) if r['split_role']=='fit' and r['source_split']=='train')
    predictor=BodyMRatioPredictor()
    result=predictor.predict(letterbox_tensor(SERVICE_ROOT/source_fit['image_path']))
    write_json(out/'source_domain_regressor_smoke.json',{'passed':True,'source_domain':'BodyM source train/fit silhouette, NOT real RGB pipeline validation',
               'source_subject':source_fit['subject_key'],'source_image':source_fit['image_path'],
               'result':result,'new_training':False,'RGB_prediction_accuracy_measured':False})
    cases=[{'case':name,'status':r['status'],'pose_person_count':r['quality']['pose']['person_count'],
            'segmentation_person_count':r['quality']['segmentation']['person_count'],
            'silhouette_created':r['silhouette_created'],'mobilenet_invoked':r['mobilenet_invoked'],
            'reasons':[x['code'] for x in r['reasons']],'folder':str(folder)} for name,r,folder in records]
    changed=[name for name,sha in protected.items() if digest(SERVICE_ROOT/name)!=sha]
    write_json(out/'integrity.json',{'protected_files_checked':len(protected),'changed':changed,'testA_testB_images_opened':0})
    if changed:
        raise RuntimeError('Protected files changed: '+str(changed))
    summary={'created_at_utc':now.isoformat(),'passed':True,'real_local_RGB_cases':cases,
             'RGB_cases_accepted_for_ratios':sum(r['mobilenet_invoked'] for _,r,_ in records),
             'source_domain_regressor_forward_passed':True,'synthetic_plumbing_unit_tests_are_not_real_RGB_validation':True,
             'counterfactual_front_fitted_still_blocked_by_arms':True,
             'unit_test_command':'python -B -m unittest discover -s tests -p test_rgb_bodym_pipeline.py -v (run separately)',
             'training_performed':False,'shape_labels_created':False,'testA_testB_used':False}
    write_json(out/'summary.json',summary)
    page(out,cases)
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    print('Inspection: '+str(out/'inspection.html'))


if __name__=='__main__':
    main()
