"""Record actual visual inspection, keep conservative cohort, no full training."""
from collections import Counter
from datetime import datetime,timezone
from html import escape
import json
import re
from prepare_v2 import BASE,OUT,read,lines,save,jsonl,image_href,digest


def focus_page(rows):
    source=(OUT/'review.html').read_text(encoding='utf-8')
    keys={r['key'] for r in rows}
    blocks=re.findall(r'<article\b[^>]*>.*?</article>',source,flags=re.S)
    chosen=[]
    for row in rows:
        candidates=[block for block in blocks if f'data-image-key="{escape(row["key"])}"' in block]
        if not candidates:raise ValueError('Missing review image '+row['key'])
        block=candidates[0]
        block=block.replace('<article ',f'<article id="{row["display_id"]}" ',1)
        block=block.replace('<div class="images">',f'<p class="notice">{escape(row["reason_to_review"])}</p><div class="images">',1)
        chosen.append(block)
    style=re.search(r'<style>.*?</style>',source,flags=re.S)[0]
    links=' · '.join(f'<a href="#{r["display_id"]}">{r["display_id"]}</a>' for r in rows)
    html=f'''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
      <title>BodyM · Chỉ 13 ảnh cần xác nhận nếu muốn đưa lại</title>{style}<main><header>
      <h1>Chỉ các ca cần xem thêm: R31 và B01–B12</h1>
      <p>Không cần duyệt toàn bộ 1.889 ảnh. Cohort baseline bảo thủ đã tạm giữ ngoài
      130 ca sát ngưỡng và R31; còn 1.758 ảnh. Trang này giúp xác nhận nếu muốn đưa lại các ảnh này.</p>
      <p>12 B là mẫu ưu tiên trong nhóm 130, không phải yêu cầu duyệt cả nhóm.
      Kết quả duyệt 12 ảnh cũng không tự chấp nhận 118 ảnh còn lại.</p>
      <p>{links}</p><p><a href="review.html">Các mẫu ngẫu nhiên và 48 cặp đầy đủ</a> ·
      <a href="REPORT_VI.md">Báo cáo preflight</a> · <a href="baseline_release.json">Phạm vi cohort</a></p>
      <label>Người rà soát<input id="reviewer" placeholder="Tên hoặc mã người rà"></label>
      <button id="export">Xuất kết quả duyệt các ảnh này</button><p id="progress"></p>
      <p>Hướng là quan sát hình chiếu; mapping camera chính thức vẫn unknown. Không tạo nhãn 5 dáng.</p></header>
      {''.join(chosen)}<script>
      const storageKey='fashionai_bodym_preflight_v2_image_reviews';let state={{}};
      try{{state=JSON.parse(localStorage.getItem(storageKey)||'{{}}');}}catch(error){{}}
      const cards=[...document.querySelectorAll('article[data-image-key]')];const keys=new Set(cards.map(card=>card.dataset.imageKey));
      function persist(){{try{{localStorage.setItem(storageKey,JSON.stringify(state));}}catch(error){{}}
      const n=Object.entries(state).filter(([key,row])=>keys.has(key)&&row.quality_decision!=='unreviewed').length;
      document.getElementById('progress').textContent=`Đã ghi quyết định ${{n}} / 13 ảnh cần xem thêm.`;}}
      for(const card of cards)for(const input of card.querySelectorAll('[data-field]')){{const key=card.dataset.imageKey;
      if(state[key]&&state[key][input.dataset.field])input.value=state[key][input.dataset.field];
      input.addEventListener('change',()=>{{state[key]={{subject_key:card.dataset.subject,image_key:key,
      quality_decision:card.querySelector('[data-field="quality_decision"]').value,
      observed_projection:card.querySelector('[data-field="observed_projection"]').value,note:card.querySelector('[data-field="note"]').value}};persist();}});}}
      persist();document.getElementById('export').addEventListener('click',()=>{{const value={{created_at:new Date().toISOString(),
      reviewer:document.getElementById('reviewer').value.trim(),scope:'targeted_image_observations_only',
      official_camera_mapping_verified:false,annotations:Object.entries(state).filter(([key,row])=>keys.has(key)).map(([key,row])=>row)}};
      const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{{type:'application/json'}}));
      const a=document.createElement('a');a.href=url;a.download='bodym_preflight_v2_targeted_reviews.json';a.click();
      setTimeout(()=>URL.revokeObjectURL(url),1000);}});</script></main></html>'''
    with (OUT/'review_focused.html').open('x',encoding='utf-8') as stream:stream.write(html)


def finalize():
    rows=lines(OUT/'filtered_manifest.jsonl')
    audit=read(OUT/'random_audit_sample.json')['rows']
    boundary=read(OUT/'targeted_review_sample.json')
    # These notes follow actual inspection of all 6 comparison and 5 random sheets.
    uncertain=next(r for r in audit if r['display_id']=='R31')
    uncertain_key=uncertain['key']
    assessments=[]
    for row in audit:
        assessments.append({'display_id':row['display_id'],'subject_key':row['subject_key'],'key':row['key'],
            'observed_projection':'frontal_projection_like',
            'quality_observation':'uncertain_pose' if row['key']==uncertain_key else 'no_obvious_major_mask_or_framing_issue_at_inspection_resolution',
            'notes':'Đầu/thân hơi lệch và hình chiếu bất đối xứng; giữ chờ xác nhận mức nghiêng.' if row['key']==uncertain_key else '',
            'reviewer_kind':'assistant_visual_contact_sheet_inspection_not_human_gold_annotation',
            'official_camera_view_verified':False,'clothing_or_anatomical_contour_verified':False})
    save('assistant_visual_audit.json',{'created_at':datetime.now(timezone.utc).isoformat(),
         'comparison_48_mask_observed_front_like':48,'comparison_48_mask_left_observed_side_like':48,
         'evidence_level':'96 actual images visually inspected in paired sheets; empirical projection pattern, not official camera mapping',
         'random_sample_seed':20261021,'random_sample_size':60,'no_obvious_major_quality_issue':59,'uncertain_pose':1,
         'nonboundary_members_in_random_sample':55,'final_core_members_in_random_sample':54,
         'final_core_members_no_obvious_issue':54,
         'quality_error_rate_or_population_accuracy_claimed':False,
         'limitations':['Image sample is not anatomical ground truth','Some small contour artifacts/clothing effects cannot be verified',
                        'Front/back camera direction cannot always be distinguished in binary silhouettes'],
         'assessments':assessments})
    core=[];deferred=[]
    for row in rows:
        row=dict(row)
        if row['boundary_review_flags'] or row['key']==uncertain_key:
            row['cohort_status']='deferred_from_initial_baseline'
            row['review_status']='needs_targeted_review_or_later_cohort_QC'
            if row['key']==uncertain_key:row['additional_review_flag']='assistant_visual_pose_uncertain'
            deferred.append(row)
        else:
            row['cohort_status']='conservative_research_baseline_candidate'
            row['review_status']='assistant_sample_checked' if any(r['key']==row['key'] for r in audit) else 'cohort_sample_QC_individual_not_reviewed'
            core.append(row)
    jsonl('baseline_manifest.jsonl',core)
    jsonl('deferred_manifest.jsonl',deferred)
    targeted=[{**uncertain,'reason_to_review':'R31: mức nghiêng đầu/thân và độ bất đối xứng cần xác nhận trước khi đưa lại.'}]
    targeted.extend({**r,'reason_to_review':'Ca sát giới hạn đối xứng/lề ảnh: '+', '.join(r['boundary_review_flags'])} for r in boundary)
    save('human_review_needed.json',{'needed_for_initial_conservative_cohort':False,'only_these_examples_for_potential_reinclusion':targeted,
                                   'number_to_view':len(targeted),'all_dataset_manual_review_required':False})
    role_counts=dict(Counter(r['split_role'] for r in core))
    release={'created_at':datetime.now(timezone.utc).isoformat(),'cohort_quality_review_sufficient_for_baseline':True,
             'scope':'research_baseline_on_consistent_empirically_frontal_like_mask_variant_only',
             'manifest':'baseline_manifest.jsonl','manifest_sha256':digest(OUT/'baseline_manifest.jsonl'),
             'subject_count':len(core),'image_count':len(core),'split_counts':role_counts,
             'filter_config_sha256':digest(OUT/'filter_config.json'),'source_variant':'mask',
             'estimated_projection':'frontal_projection_like','official_camera_mapping_verified':False,
             'individual_images_all_human_approved':False,
             'quality_basis':'Fixed image-only filter, empirical 48-pair comparison, random 60-sample visual inspection, conservative deferral of all 130 boundary cases plus R31',
             'pending_images_not_in_manifest':len(deferred),'human_review_required_for_this_core_to_start':False,
             'training_started':False,'full_training_authorized_or_run_by_this_script':False,
             'testA_testB_used_for_filter_or_model_selection':False,
             'does_not_establish_performance_on_real_clothed_RGB_uploads':True}
    save('baseline_release.json',release)
    focus_page(targeted)
    save('review_summary.json',{'core_subjects':len(core),'deferred_subjects':len(deferred),'role_counts':role_counts,
                              'statistical_flag_subjects_retained_in_core':sum(r['statistical_measurement_flags_retained'] for r in core),
                              'random_QA':{'no_obvious_major_issue':59,'uncertain':1,'total':60},
                              'optional_targeted_human_review_count':len(targeted),'full_training_performed':False})
    print(json.dumps(release,ensure_ascii=False,indent=2))


if __name__=='__main__':finalize()
