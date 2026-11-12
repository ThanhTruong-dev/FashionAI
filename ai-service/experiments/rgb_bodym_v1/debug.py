"""Render exact existing arm gates, without changing gates or model inputs."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from app.services.body_measurement import _central_run, _segment_row_interval, _arm_run_relationship
from app.services.pose_detector import SERVICE_ROOT
from experiments.rgb_bodym_v1.pipeline import read_json, write_json, digest

COLORS={'shoulder_proxy':'#ffcc33','waist_proxy':'#24cc91','hip_proxy':'#67b7ff'}
LABELS={'shoulder_proxy':'Shoulder proxy','waist_proxy':'Waist proxy','hip_proxy':'Hip proxy'}


def font(size=16):
    path=Path('C:/Windows/Fonts/arial.ttf')
    return ImageFont.truetype(str(path),size) if path.is_file() else ImageFont.load_default(size=size)


def arm_events(quality,mask):
    """Replay every row/limb (saved evidence intentionally only stores examples)."""
    a=np.asarray(mask,dtype=bool)
    people=quality.get('pose',{}).get('persons',[])
    if len(people)!=1:
        return {'events':[],'regions':{},'counts_match_saved':None,'applicable':False}
    points={p['name']:p for p in people[0]['keypoints']}
    needed=[f'{s}_{j}' for s in ('left','right') for j in ('shoulder','hip','elbow','wrist')]
    if any(n not in points or not points[n].get('reliable') for n in needed):
        return {'events':[],'regions':{},'counts_match_saved':None,'applicable':False}
    ls,rs,lh,rh=(points[n] for n in ('left_shoulder','right_shoulder','left_hip','right_hip'))
    sx,sy=(ls['x']+rs['x'])/2,(ls['y']+rs['y'])/2
    hx,hy=(lh['x']+rh['x'])/2,(lh['y']+rh['y'])/2
    if hy<=sy:
        return {'events':[],'regions':{},'counts_match_saved':None,'applicable':False}
    near=quality['method']['rules']['arm_near_band_distance_px']
    events=[];summaries={};matches=[]
    for name,region in quality.get('analysis_regions',{}).items():
        counts=Counter();by_limb=Counter()
        for y in range(region['y_min'],region['y_max']+1):
            if not 0<=y<a.shape[0]:
                continue
            run=_central_run(a[y],sx+(hx-sx)*(y-sy)/(hy-sy))
            if run is None:
                continue
            for side in ('left','right'):
                for limb,j0,j1,start in [('upper_arm','shoulder','elbow',.30),('forearm','elbow','wrist',0.)]:
                    interval=_segment_row_interval(points[f'{side}_{j0}'],points[f'{side}_{j1}'],y,start)
                    if interval is None:
                        continue
                    event=_arm_run_relationship(a[y],run,interval,near)
                    event.update(region=name,side=side,limb=limb,row_y=y,arm_x_center=float(sum(interval)/2))
                    events.append(event);counts[event['relationship']]+=1
                    if event['relationship']=='central_run_overlap':
                        by_limb[f'{side}_{limb}']+=1
        saved=region.get('arm_checks',{}).get('counts',{})
        same=dict(counts)==saved;matches.append(same)
        summaries[name]={'center_y':region['center_y'],'rows_inclusive':[region['y_min'],region['y_max']],
                         'counts':dict(counts),'overlap_by_limb':dict(by_limb),'saved_counts':saved,'counts_match_saved':same}
    return {'events':events,'regions':summaries,'counts_match_saved':all(matches) if matches else None,
            'applicable':bool(summaries),'total_overlaps':sum(e['relationship']=='central_run_overlap' for e in events),
            'units':'row-limb intersections, not independent images or people',
            'anatomical_locations_verified':False,'thresholds_changed':False}


def annotate(image,quality,diagnosis):
    out=image.convert('RGBA')
    overlay=Image.new('RGBA',out.size,(0,0,0,0));d=ImageDraw.Draw(overlay)
    for name,r in quality.get('analysis_regions',{}).items():
        color=COLORS.get(name,'white')
        d.rectangle((0,r['y_min'],out.width-1,r['y_max']),fill=Image.new('RGBA',(1,1),color).getpixel((0,0))[:3]+(45,))
        d.line((0,r['y_min'],out.width-1,r['y_min']),fill=color,width=2)
        d.line((0,r['y_max'],out.width-1,r['y_max']),fill=color,width=2)
    out=Image.alpha_composite(out,overlay).convert('RGB');d=ImageDraw.Draw(out)
    for person in quality.get('pose',{}).get('persons',[]):
        points={p['name']:p for p in person['keypoints']}
        for side in ('left','right'):
            names=[f'{side}_{j}' for j in ('shoulder','elbow','wrist')]
            if not all(n in points and points[n].get('reliable') for n in names):
                continue
            xy=[(points[n]['x'],points[n]['y']) for n in names]
            d.line(xy,fill='#ff9d28',width=3)
            for name,(x,y) in zip(names,xy):
                d.ellipse((x-4,y-4,x+4,y+4),fill='#ffcf33',outline='black',width=1)
                tag=side[0].upper()+' '+name.split('_',1)[1]
                d.text((x+6,y-16),tag,font=font(12),fill='#ffcf33',stroke_width=1,stroke_fill='black')
    for name,r in quality.get('analysis_regions',{}).items():
        label=f"{LABELS.get(name,name)} y={r['y_min']}..{r['y_max']}"
        d.text((7,r['y_min']-21),label,font=font(14),fill=COLORS.get(name,'white'),stroke_width=1,stroke_fill='black')
    for e in diagnosis['events']:
        if e['relationship']!='central_run_overlap':
            continue
        x,y=e['arm_x_center'],e['row_y']
        d.ellipse((x-3,y-3,x+3,y+3),fill='#ff355f',outline='white',width=1)
    return out


def render_debug(result_folder,output):
    source=Path(result_folder).resolve();output=Path(output).resolve()
    if not output.is_relative_to(SERVICE_ROOT):
        raise ValueError('Debug output must stay under ai-service')
    if output.is_relative_to(SERVICE_ROOT/'datasets'):
        raise ValueError('Do not place debug previews in original datasets')
    if not source.is_relative_to(SERVICE_ROOT):
        raise ValueError('Use a local pipeline result under ai-service')
    result=read_json(source/'result.json')
    if not (source/'person_mask_native.png').is_file():
        return None
    with Image.open(source/'person_mask_native.png') as im:
        mask=np.asarray(im.convert('L'))>0
    with Image.open(source/'rgb_exif_corrected.png') as im:
        rgb=im.convert('RGB').copy()
    if mask.shape!=(rgb.height,rgb.width):
        raise ValueError('Cached mask/image mismatch; do not infer debug coordinates')
    q=result['quality'];diagnosis=arm_events(q,mask)
    if diagnosis['counts_match_saved'] is False:
        raise ValueError('Debug replay differs from saved decision; investigate before reporting')
    output.mkdir(parents=True,exist_ok=False)
    diagnosis.update(source_result=str(source/'result.json'),source_result_sha256=digest(source/'result.json'),
                     coordinates='EXIF-corrected native image pixels',preview_only=True,
                     waist_location='60% shoulder-to-hip joint height; proxy, NOT verified anatomical waist',
                     left_right='anatomical labels from YOLO, not viewer left/right')
    write_json(output/'arm_diagnosis.json',diagnosis)
    native=Image.fromarray(mask.astype(np.uint8)*255).convert('RGB')
    marked=[annotate(rgb,q,diagnosis),annotate(native,q,diagnosis)]
    full=Image.new('RGB',(rgb.width*2,rgb.height+70),'#101e2b');draw=ImageDraw.Draw(full)
    full.paste(marked[0],(0,70));full.paste(marked[1],(rgb.width,70))
    draw.text((10,8),'RGB / arm keypoints + analysis bands',font=font(18),fill='white')
    draw.text((rgb.width+10,8),'Native mask / red dots = central run overlap',font=font(16),fill='white')
    draw.text((10,37),'Shoulder/waist/hip are proxy bands; diagnostic previews are NEVER model inputs.',font=font(15),fill='#ffd27a')
    full.save(output/'debug_full.png')
    crops=[]
    for name in ('waist_proxy','hip_proxy'):
        r=q.get('analysis_regions',{}).get(name)
        if r is None:
            continue
        first=next((e for e in diagnosis['events'] if e['region']==name and e['relationship']=='central_run_overlap'),None)
        y0=max(0,r['y_min']-40);y1=min(rgb.height,r['y_max']+41)
        if first:
            lo,hi=first['central_run_x'];x0=max(0,lo-32);x1=min(rgb.width,hi+33)
        else:
            x0,x1=0,rgb.width
        w,h=(x1-x0)*2,(y1-y0)*2
        canvas=Image.new('RGB',(2*w,h+70),'#101e2b');d=ImageDraw.Draw(canvas)
        for i,image in enumerate(marked):
            canvas.paste(image.crop((x0,y0,x1,y1)).resize((w,h),Image.Resampling.NEAREST),(i*w,70))
        d.text((8,8),f'{LABELS[name]}: source crop ({x0},{y0})..({x1},{y1}), zoom 2x',font=font(16),fill='white')
        d.text((8,33),'Red: arm centerline and torso in SAME foreground run. No anatomical torso boundary inferred.',font=font(13),fill='#ffd27a')
        filename='debug_'+name.split('_')[0]+'.png';canvas.save(output/filename);crops.append(filename)
    return {'folder':str(output),'full':str(output/'debug_full.png'),'crops':crops,
            'diagnosis':str(output/'arm_diagnosis.json'),'total_overlaps':diagnosis.get('total_overlaps',0),
            'counts_match_saved':diagnosis['counts_match_saved']}


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('result_folder',type=Path)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    output=args.output or SERVICE_ROOT/'uploads/rgb_bodym_debug'/f'{datetime.now(timezone.utc):%Y%m%dT%H%M%S}_{uuid4().hex[:8]}'
    info=render_debug(args.result_folder,output)
    print(info if info else 'No unique mask available for debug')
