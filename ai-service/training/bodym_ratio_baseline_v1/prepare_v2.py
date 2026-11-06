"""Reuse BodyM audits; image-only filter and finite review samples, no training."""
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import hashlib
import json
import math
import os
from pathlib import Path
import random
import sys
import cv2
from PIL import Image,ImageDraw

from image_filter import FILTER_CONFIG,features,classify_feature_geometry,require

BASE=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=HERE/'preflight_v2'
DATA=BASE/'datasets/bodym_full_v1'
STUDY=BASE/'analysis/bodym_ratio_study_v1/results'
sys.path.insert(0,str(STUDY.parent))
from analyze import protected_inputs,digest


def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))


def lines(path):
    with Path(path).open(encoding='utf-8') as stream:return [json.loads(line) for line in stream]


def save(name,value):
    with (OUT/name).open('x',encoding='utf-8') as stream:
        json.dump(value,stream,ensure_ascii=False,indent=2,allow_nan=False)


def jsonl(name,rows):
    with (OUT/name).open('x',encoding='utf-8') as stream:
        for row in rows:stream.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+'\n')


def image_href(image_path):
    path=BASE/image_path
    require(path.resolve().is_relative_to(DATA/'images/train'),'Only train image links')
    return os.path.relpath(path,OUT).replace('\\','/')


def get_features(item):
    require(item['key'].startswith('train/mask/') or item['key'].startswith('train/mask_left/'),'Heldout image denied')
    f=features(DATA/item['local_path'],source_split='train',source_variant=item['source_variant'])
    return {'key':item['key'],'subject_key':item['subject_key'],'source_variant':item['source_variant'],
            'image_path':str((DATA/item['local_path']).relative_to(BASE)).replace('\\','/'),
            'features':f,**classify_feature_geometry(f)}


def sheet(rows,name,*,pairs=False):
    per_page=8 if pairs else 12
    names=[]
    for page in range(math.ceil(len(rows)/per_page)):
        canvas=Image.new('RGB',(1200,1120 if pairs else 1200),'#edf2f7')
        draw=ImageDraw.Draw(canvas)
        for offset,row in enumerate(rows[page*per_page:page*per_page+per_page]):
            images=row['images'] if pairs else [row]
            for variant,image_row in enumerate(images):
                x=((offset%2)*2+variant)*300 if pairs else (offset%4)*300
                y=(offset//2)*280 if pairs else (offset//4)*400
                with Image.open(BASE/image_row['image_path']) as image:
                    thumb=image.convert('RGB');thumb.thumbnail((280,235 if pairs else 350))
                    canvas.paste(thumb,(x+(300-thumb.width)//2,y+38))
                label=row.get('display_id',f'{page*per_page+offset+1:02d}')
                draw.text((x+6,y+3),f"{label} {image_row.get('source_variant','mask')}",fill='black')
                draw.text((x+6,y+19),image_row['key'].split('/')[-1][:25],fill='black')
        filename=f'{name}_{page+1:02d}.jpg'
        canvas.save(OUT/filename,quality=93);names.append(filename)
    return names


def prepare():
    require(not OUT.exists(),'Output v2 already exists; preserve it')
    OUT.mkdir()
    before=protected_inputs()
    for path in list((HERE/'preflight_v1').rglob('*'))+list(STUDY.glob('*')):
        if path.is_file():before[str(path.relative_to(BASE)).replace('\\','/')]=digest(path)
    save('protected_inputs_before.json',before)
    save('filter_config.json',FILTER_CONFIG)
    config_sha=digest(OUT/'filter_config.json')
    proposals=lines(STUDY/'one_image_proposals.jsonl')
    subjects={r['subject_key']:r for r in lines(DATA/'subject_manifest.jsonl') if r['source_split']=='train' and not r['hard_holds']}
    require(set(subjects)=={r['subject_key'] for r in proposals},'Reuse scope changed; do not silently include held records')
    images={r['key']:r for r in lines(DATA/'image_manifest.jsonl') if r['source_split']=='train' and r['subject_key'] in subjects}
    sample48=read(HERE/'preflight_v1/review_sample.json')
    comparison_inputs=[]
    for row in sample48:
        for item in row['images']:comparison_inputs.append(images[item['key']])
    cv2.setNumThreads(1)
    with ThreadPoolExecutor(max_workers=8) as pool:
        comparisons=list(pool.map(get_features,comparison_inputs))
    cached={r['key']:r for r in comparisons}
    comparison_pairs=[]
    for row in sample48:
        comparison_pairs.append({'display_id':f"C{row['index']:02d}",'subject_key':row['subject_key'],
                                 'images':[cached[item['key']] for item in row['images']]})
    save('comparison_48.json',comparison_pairs)
    comparison_sheets=sheet(comparison_pairs,'comparison',pairs=True)
    # Reuse the previous structural filter; only compute the new geometry on its passing mask objects.
    old_audit=lines(STUDY/'image_structural_audit.jsonl')
    clean=[images[r['key']] for r in old_audit if not r['quality_flags']]
    fresh=[r for r in clean if r['key'] not in cached]
    print(f'Reusing old audit: {len(clean)} clean mask objects, {len(fresh)} need only new geometric features.',flush=True)
    with ThreadPoolExecutor(max_workers=8) as pool:
        for index,row in enumerate(pool.map(get_features,fresh),1):
            cached[row['key']]=row
            if index%1000==0:print(f'New geometry {index}/{len(fresh)}',flush=True)
    feature_rows=[cached[r['key']] for r in clean]
    jsonl('image_geometry.jsonl',feature_rows)
    grouped=defaultdict(list)
    for row in feature_rows:grouped[row['subject_key']].append(row)
    role_lookup={key:role for role,keys in read(STUDY/'subject_split_proposal.json')['roles'].items() for key in keys}
    manifest=[]
    for subject_key,source in sorted(subjects.items()):
        candidates=[r for r in grouped[subject_key] if r['filter_pass']]
        candidates.sort(key=lambda r:(len(r['boundary_review_flags']),-r['features']['analysis_band_three_run_fraction'],
                                      -r['features']['symmetry_iou'],-r['features']['main_frame_margin_fraction'],r['key']))
        selected=candidates[0] if candidates else None
        m=source['measurements_original_cm']
        record={'subject_key':subject_key,'subject_id':source['subject_id'],'source_split':'train',
                'split_role':role_lookup[subject_key],'image_path':selected['image_path'] if selected else None,
                'key':selected['key'] if selected else None,'source_variant':'mask',
                'estimated_view':selected['estimated_view'] if selected else 'uncertain','official_view':'unknown',
                'view_evidence_level':'image_geometry_not_official_camera_mapping',
                'quality_flags':selected['quality_flags'] if selected else ['no_image_passes_image_only_geometry'],
                'boundary_review_flags':selected['boundary_review_flags'] if selected else [],
                'features':selected['features'] if selected else None,'filter_pass':selected is not None,
                'review_status':'not_individually_reviewed','human_approved':False,
                'statistical_measurement_flags_retained':source['statistical_screen_only'],
                'hard_holds':source['hard_holds'],'filter_config_sha256':config_sha,
                'target_measurements_cm':{'waist':m['waist'],'chest':m['chest'],'hip':m['hip']},
                'targets_log':[math.log(float(m['waist'])/float(m['hip'])),math.log(float(m['chest'])/float(m['hip']))],
                'model_input_fields':['image_tensor'],'metadata_model_inputs':[],
                'passing_photo_count':len(candidates),'training_run_started':False}
        manifest.append(record)
    passing=[r for r in manifest if r['filter_pass']]
    require(passing,'No passing candidates; stop after diagnostics')
    jsonl('candidate_manifest.jsonl',manifest)
    jsonl('filtered_manifest.jsonl',passing)
    rng=random.Random(20261021)
    audit=rng.sample(sorted(passing,key=lambda r:r['subject_key']),min(60,len(passing)))
    for index,row in enumerate(audit,1):row['display_id']=f'R{index:02d}'
    audit_keys={r['subject_key'] for r in audit}
    boundary=[r for r in passing if r['boundary_review_flags'] and r['subject_key'] not in audit_keys]
    boundary.sort(key=lambda r:(-len(r['boundary_review_flags']),r['features']['symmetry_iou'],r['key']))
    targeted=boundary[:12]
    for index,row in enumerate(targeted,1):row['display_id']=f'B{index:02d}'
    save('random_audit_sample.json',{'seed':20261021,'sampling':'simple_random_without_replacement_one_image_per_subject_after_fixed_filter',
                                   'cohort_manifest_sha256':digest(OUT/'filtered_manifest.jsonl'),'rows':audit})
    save('targeted_review_sample.json',targeted)
    audit_sheets=sheet(audit,'random_audit')
    boundary_sheets=sheet(targeted,'borderline')
    stats={'created_at':datetime.now(timezone.utc).isoformat(),'source_train_subjects_without_hard_holds':len(subjects),
           'previous_subject_candidates':sum(bool(r['candidate']) for r in proposals),'previous_clean_mask_objects':len(clean),
           'new_filter_passing_mask_objects':sum(r['filter_pass'] for r in feature_rows),
           'new_filter_passing_subjects_one_image_each':len(passing),'excluded_or_uncertain_subjects':len(subjects)-len(passing),
           'split_counts_preserving_previous_subject_roles':dict(Counter(r['split_role'] for r in passing)),
           'comparison_48_estimated_views':{variant:dict(Counter(r['estimated_view'] for r in comparisons if r['source_variant']==variant))
                                           for variant in ('mask','mask_left')},
           'new_filter_flag_counts':dict(Counter(flag for r in feature_rows for flag in r['quality_flags'])),
           'borderline_subjects_after_filter':sum(bool(r['boundary_review_flags']) for r in passing),
           'random_audit_subjects':len(audit),'targeted_review_subjects':len(targeted),
           'official_camera_mapping_verified':False,'testA_testB_images_opened':0,'shape_labels_assigned':0,
           'model_inputs':['image_tensor'],'training_performed':False,
           'contact_sheets':{'comparison':comparison_sheets,'random_audit':audit_sheets,'borderline':boundary_sheets}}
    save('filter_summary.json',stats)
    from review_v2 import create_page
    create_page(comparison_pairs,audit,targeted,stats)
    changed=[name for name,sha in before.items() if digest(BASE/name)!=sha]
    require(not changed,f'Existing source/code/models changed: {changed}')
    save('integrity.json',{'files_checked':len(before),'changed':changed,'original_dataset_images_opened_read_only':True})
    print(json.dumps(stats,ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':prepare()
