"""Separate experiment: preserve v1 gates; only repair observed background gaps."""
from html import escape
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
from PIL import Image, ImageDraw

from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from app.services.pose_detector import SERVICE_ROOT
from experiments.rgb_bodym_v1.pipeline import run_pipeline,write_json,digest,MODEL_DIR
from experiments.rgb_bodym_v1.debug import font,annotate,arm_events
from experiments.rgb_arm_separation_v1.evidence import observed_gap_proposal,arm_evidence,RULES,RULE_PATH

DECLARATION_UNKNOWNS={'view_unconfirmed','clothing_unconfirmed'}


def evaluate_cached(image,pose,segmentation,view,clothing):
    return BodyOutlineAnalyzer(SimpleNamespace(analyze=lambda _:pose),
                               SimpleNamespace(segment=lambda _:segmentation)).analyze(image,view=view,clothing=clothing)


class EvidenceArmAnalyzer:
    def __init__(self,pose_detector=None,segmenter=None):
        base=BodyOutlineAnalyzer(pose_detector,segmenter)
        self.pose_detector,self.segmenter=base.pose_detector,base.segmenter
        self.state={}

    def analyze(self,image,*,view='unknown',clothing='unknown'):
        pose=self.pose_detector.analyze(image);seg=self.segmenter.segment(image)
        before,mask=evaluate_cached(image,pose,seg,view,clothing)
        self.state={'before':before,'original':mask}
        if mask is None:
            before['arm_separation_experiment']={'status':'unavailable','reason':'no_unique_person_mask','weights_changed':False}
            return before,mask
        original=np.asarray(mask)
        if original.shape!=(image.height,image.width) or not np.isin(original,[0,1]).all() or not original.any():
            before['arm_separation_experiment']={'status':'unavailable','reason':'invalid_mask','weights_changed':False}
            return before,mask
        original=original.astype(bool)
        processed,info,candidate,separated,removed=observed_gap_proposal(np.asarray(image),original,pose,before)
        self.state.update(original=original,proposed=processed.copy(),candidate=candidate,
                          separated=separated,removed_proposal=removed)
        after=before;committed=False
        pre_codes={r['code'] for r in before['reasons']}
        # A bad segmentation bridge may itself trigger outline_unstable. A
        # proposal is allowed to be tested, but EVERY legacy gate is rerun.
        # No pre-existing error is manually removed from the final report.
        if info['status']=='proposal':
            protected=np.zeros(original.shape,dtype=np.uint8)
            for p in pose['persons'][0]['keypoints']:
                if p.get('reliable'):
                    cv2.circle(protected,(round(p['x']),round(p['y'])),RULES['foreground_guard_radius_px'],1,-1)
            if np.any(removed & protected.astype(bool)):
                info.update(status='unresolved',reason='proposal_touches_protected_joint_core')
            else:
                new_seg={**seg,'instances':[{**seg['instances'][0],'mask':processed}]}
                trial,_=evaluate_cached(image,pose,new_seg,view,clothing)
                post_evidence,_,_=arm_evidence(processed,pose,trial)
                critical=[e for e in post_evidence['row_events'] if e['region'] in ('waist_proxy','hip_proxy')]
                post_codes={r['code'] for r in trial['reasons']}-DECLARATION_UNKNOWNS
                all_gaps=bool(critical) and all(e['background_gap_px'] is not None and e['background_gap_px']>=RULES['gap_width_min_px'] for e in critical)
                info['postcheck']={'legacy_non_declaration_reasons':sorted(post_codes),
                                   'every_critical_arm_row_has_observed_gap':all_gaps}
                if not post_codes and all_gaps:
                    committed=True;after=trial;info.update(status='background_gap_repaired',reason=None)
                else:
                    info.update(status='unresolved',reason='postcheck_waist_hip_not_reliable; transaction_rolled_back')
        if not committed:
            processed=original.copy()
        post_info,_,post_separated=arm_evidence(processed,pose,after)
        self.state.update(processed=processed,torso_debug=processed & ~post_separated,
                          separated_after=post_separated,removed_committed=original & ~processed)
        info.update(committed=committed,committed_changed_pixels=int((original & ~processed).sum()),
                    evidence_after=post_info,legacy_gates_reused_unchanged=True,
                    model_input_mask='full_person_with_arms_not_torso_only',torso_debug_never_model_input=True,
                    distribution_match_to_BodyM_verified=False)
        if 'arms_touch_analysis_band' in pre_codes and not committed:
            after['reasons'].append({'code':'arm_body_boundary_unobserved_or_ambiguous',
                                    'message':'Không có khe nền RGB đủ bằng chứng qua toàn dải eo/hông; không dựng đường viền bị che.'})
        if 'arms_occlude_torso' in pre_codes:
            after['reasons'].append({'code':'arm_occludes_torso_no_hidden_contour_completion',
                                    'message':'Tay che vùng thân; keypoint và mask không cung cấp đường viền thật phía sau tay.'})
        if after['reasons']:
            after.update(status='cannot_estimate',ratios=None,widths_px=None)
        after['warnings'].append({'code':'arm_experiment_and_RGB_domain_unvalidated',
                                  'message':'Arms-down và sửa mask chưa được kiểm chứng với BodyM/RGB có số đo; khoảng BodyM không bảo đảm độ phủ.'})
        after['arm_separation_experiment']=info
        return after,processed


def save_debug(image,analyzer,folder):
    state=analyzer.state
    if state.get('original') is None:return
    original=np.asarray(state['original'],dtype=bool)
    if original.shape!=(image.height,image.width):return
    layers={'mask_original.png':original,'arm_candidate_NOT_verified.png':state.get('candidate',np.zeros_like(original)),
            'arm_evidenced_scanline_parts.png':state.get('separated_after',np.zeros_like(original)),
            'mask_after_full_person.png':state.get('processed',original),
            'torso_analysis_DEBUG_ONLY.png':state.get('torso_debug',original),
            'removed_background_committed.png':state.get('removed_committed',np.zeros_like(original)),
            'removed_background_proposal_ONLY.png':state.get('removed_proposal',np.zeros_like(original))}
    for name,a in layers.items():Image.fromarray(np.asarray(a,dtype=np.uint8)*255).save(folder/name)
    h=image.height;w=image.width
    panels=[('RGB',image.copy()),('Original person mask',Image.fromarray(original.astype(np.uint8)*255).convert('RGB'))]
    candidate=np.asarray(layers['arm_candidate_NOT_verified.png'])
    pixels=np.asarray(image).copy();pixels[candidate]=(pixels[candidate]*.35+np.array([255,180,0])*.65).astype(np.uint8)
    removed=np.asarray(layers['removed_background_committed.png']);pixels[removed]=[20,230,130]
    panels.append(('Yellow: candidate only / green: removed BG',Image.fromarray(pixels)))
    panels.append(('After: full person INCLUDING arms',Image.fromarray(np.asarray(layers['mask_after_full_person.png'],dtype=np.uint8)*255).convert('RGB')))
    canvas=Image.new('RGB',(4*w,h+95),'#101d2b');d=ImageDraw.Draw(canvas)
    for i,(title,panel) in enumerate(panels):
        canvas.paste(panel,(i*w,95));d.text((i*w+8,12),title,font=font(16),fill='white')
    d.text((8,43),'Never erase yellow keypoint capsules. Never invent an occluded waist/hip border.',font=font(16),fill='#ffd27a')
    d.text((8,68),'Torso-only mask is DEBUG ONLY; MobileNet, if allowed, sees full person. RGB accuracy/coverage unknown.',font=font(16),fill='white')
    canvas.save(folder/'arm_comparison.png')
    q=state['before'];padded=Image.new('RGB',(w,h+50),'#101d2b')
    padded.paste(annotate(image,q,arm_events(q,original)),(0,50))
    ImageDraw.Draw(padded).text((8,12),'Original bands and arm-mask intersections',font=font(17),fill='white')
    padded.save(folder/'original_arm_bands.png')


def run_experiment(source,*,view='unknown',clothing='unknown',output_root=None,analyzer=None):
    from app.utils.image_utils import load_image
    output_root=output_root or SERVICE_ROOT/'uploads/rgb_arm_separation_v1'
    protected_paths=[p for p in (SERVICE_ROOT/'app/services').glob('*.py')]
    protected_paths += [p for p in (SERVICE_ROOT/'experiments/rgb_bodym_v1').glob('*.py')]
    protected_paths += [p for p in MODEL_DIR.iterdir() if p.is_file()]
    protected_paths += [SERVICE_ROOT/'weights/yolov8n-pose.pt',SERVICE_ROOT/'weights/yolov8n-seg.pt',Path(source).resolve()]
    protected={str(p.resolve()):digest(p) for p in protected_paths}
    analyzer=analyzer if analyzer is not None else EvidenceArmAnalyzer()
    result,folder=run_pipeline(source,output_root=output_root,view=view,clothing=clothing,analyzer=analyzer)
    write_json(folder/'protected_inputs_before.json',protected)
    image=load_image(source);save_debug(image,analyzer,folder)
    # Keep the original run_pipeline result, and a richer experiment-specific report.
    final={**result,'experiment':'separate_arm_evidence_v1','rules':RULES,'rules_sha256':digest(RULE_PATH),
           'scope':'two research ratios only, no five-shape classification or real-cm output',
           'foreground_arm_cut_from_model_input':False}
    write_json(folder/'experiment.json',final)
    changed=[name for name,sha in protected.items() if digest(name)!=sha]
    write_json(folder/'integrity.json',{'protected_files_checked':len(protected),'changed':changed,'models_retrained':False,
               'original_pipeline_overwritten':False,'testA_testB_used':False})
    if changed:raise RuntimeError('Protected file changed: '+str(changed))
    reason=', '.join(r['code'] for r in result['reasons'])
    visual_block=('<a href="arm_comparison.png"><img src="arm_comparison.png" alt="RGB, original mask, candidate arms, processed full-person mask"></a>'
                  if (folder/'arm_comparison.png').is_file() else '<p>Không có mask một người hợp lệ để so sánh.</p>')
    bands_block=('<a href="original_arm_bands.png"><img src="original_arm_bands.png" alt="Các dải proxy và giao tay trước xử lý"></a>'
                 if (folder/'original_arm_bands.png').is_file() else '<p>Không có dải phân tích hợp lệ.</p>')
    comparison_links=' · '.join(f'<a href="{name}">{label}</a>' for name,label in [
        ('silhouette_256.png','Silhouette ứng viên 256'),('silhouette_comparison.jpg','So sánh với BodyM fit')]
        if (folder/name).is_file())
    html=f'''<!doctype html><html lang="vi"><meta charset="utf-8"><title>FashionAI — thử tách tay có bằng chứng</title>
    <style>body{{font:16px/1.5 system-ui;margin:24px;background:#edf2f7;color:#15334b}}main{{max-width:1500px;margin:auto}}img{{max-width:100%;height:auto;background:#ddd}}section{{background:white;padding:20px;margin:20px 0}}code{{overflow-wrap:anywhere}}</style><main>
    <h1>Thử nghiệm riêng: tay gần / sát / che thân</h1><p>Status: <b>{escape(result['status'])}</b>. MobileNet được gọi: {result['mobilenet_invoked']}.</p>
    <p>{escape(reason)}</p><p>Không xóa vùng tay chỉ dựa vào keypoint. Chỉ thử bỏ pixel nền RGB có bằng chứng; đường viền bị che không được dựng lại.</p>
    <section><h2>Mask gốc — vùng tay ứng viên — mask sau</h2>{visual_block}
    <p>Vàng chỉ là vùng keypoint ứng viên, không phải nhãn pixel tay chắc chắn. Xanh là nền được sửa nếu có. Nếu không đủ bằng chứng, mask sau giữ nguyên.</p></section>
    <section><h2>Dải phân tích cũ</h2>{bands_block}</section>
    <section><h2>Đầu vào và BodyM</h2><p>Giữ toàn thân kèm tay, cùng hàm letterbox/normalization. Không dùng mask torso-only cho model đã train trên toàn người. Tư thế xuôi tay và sửa mask vẫn có thể khác phân bố BodyM; chưa có bảo đảm độ chính xác/calibration RGB.</p>
    <p>{comparison_links}</p></section>
    <p><a href="experiment.json">JSON thử nghiệm</a> · <a href="result.json">Kết quả pipeline</a> · <a href="integrity.json">Kiểm tra không đổi model/code cũ</a></p></main></html>'''
    with (folder/'inspection.html').open('x',encoding='utf-8') as stream:stream.write(html)
    return final,folder
