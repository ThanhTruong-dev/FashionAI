"""Conservative RGB evidence for gaps, never pose-based completion of hidden torso.

Keypoints locate candidate areas, not anatomical borders. Removing an arm capsule
or inferring a waist/hip edge from joint coordinates is deliberately prohibited.
"""
from collections import Counter
from pathlib import Path
import math

import cv2
import numpy as np

from app.services.body_measurement import _central_run, _segment_row_interval
from experiments.rgb_bodym_v1.pipeline import read_json

RULE_PATH=Path(__file__).resolve().parent/'rules.json'
RULES=read_json(RULE_PATH)


def runs(row):
    changes=np.diff(np.pad(np.asarray(row,dtype=np.int8),(1,1)))
    return list(zip(np.flatnonzero(changes==1).tolist(),(np.flatnonzero(changes==-1)-1).tolist()))


def context(pose,quality):
    if len(pose.get('persons',[]))!=1:
        return None
    p={x['name']:x for x in pose['persons'][0].get('keypoints',[])}
    names=[f'{s}_{j}' for s in ('left','right') for j in ('shoulder','hip','elbow','wrist')]
    if any(n not in p or not p[n].get('reliable') or not all(math.isfinite(float(p[n][v])) for v in ('x','y')) for n in names):
        return None
    sx,sy=[sum(p[f'{s}_shoulder'][v] for s in ('left','right'))/2 for v in ('x','y')]
    hx,hy=[sum(p[f'{s}_hip'][v] for s in ('left','right'))/2 for v in ('x','y')]
    if hy<=sy or not quality.get('analysis_regions'):
        return None
    return p,sx,sy,hx,hy


def arm_at_row(points,side,y):
    found=[]
    for limb,j0,j1,start in [('upper_arm','shoulder','elbow',.30),('forearm','elbow','wrist',0.)]:
        interval=_segment_row_interval(points[f'{side}_{j0}'],points[f'{side}_{j1}'],y,start)
        if interval is not None:
            found.append((sum(interval)/2,limb))
    return found


def arm_evidence(mask,pose,quality):
    """Separate foreground islands by scanline evidence; ambiguous pixels stay unknown."""
    a=np.asarray(mask,dtype=bool);ctx=context(pose,quality)
    separated=np.zeros_like(a);candidate=np.zeros_like(a);records=[]
    if ctx is None:
        return {'available':False,'row_events':[],'class_counts':{}},candidate,separated
    points,sx,sy,hx,hy=ctx
    radius=RULES['foreground_guard_radius_px']
    for side in ('left','right'):
        for j0,j1 in [('shoulder','elbow'),('elbow','wrist')]:
            p0,p1=points[f'{side}_{j0}'],points[f'{side}_{j1}']
            cv2.line(candidate.view(np.uint8),(round(p0['x']),round(p0['y'])),(round(p1['x']),round(p1['y'])),1,2*radius+1)
    candidate &= a
    for name,region in quality['analysis_regions'].items():
        for y in range(region['y_min'],region['y_max']+1):
            if not 0<=y<a.shape[0]:continue
            center=sx+(hx-sx)*(y-sy)/(hy-sy)
            torso=_central_run(a[y],center)
            for side in ('left','right'):
                for x,limb in arm_at_row(points,side,y):
                    armrun=_central_run(a[y],x)
                    if torso is None or armrun is None:
                        label='mask_pose_support_uncertain';gap=None
                    elif armrun==torso:
                        label='arm_touches_same_silhouette_or_hidden_border';gap=0
                    else:
                        gap=max(torso[0]-armrun[1]-1,armrun[0]-torso[1]-1,0)
                        label='near_or_down_arm_with_observed_gap'
                        # Extraction for torso DEBUG only. Never delete these arms from model input.
                        if gap>=RULES['gap_width_min_px']:
                            separated[y,armrun[0]:armrun[1]+1]=True
                    records.append({'region':name,'row_y':y,'side':side,'limb':limb,'arm_x':float(x),
                                    'class':label,'background_gap_px':gap,
                                    'torso_run':list(torso) if torso else None,'arm_run':list(armrun) if armrun else None})
    codes={r['code'] for r in quality.get('reasons',[])}
    return {'available':True,'row_events':records,'class_counts':dict(Counter(r['class'] for r in records)),
            'likely_torso_occlusion':'arms_occlude_torso' in codes,
            'keypoint_radius_is_candidate_only_not_limb_width':True,
            'separated_arm_mask_scope':'observed scanline pieces only; not full anatomical arm parsing'},candidate,separated


def _patch(lab,x,y,r):
    xi,yi=round(x),round(y)
    if yi-r<0 or xi-r<0 or yi+r>=lab.shape[0] or xi+r>=lab.shape[1]:return None
    return lab[yi-r:yi+r+1,xi-r:xi+r+1].reshape(-1,3)


def observed_gap_proposal(rgb,mask,pose,quality):
    """A bounded, conservative attempt to recover RGB-visible BACKGROUND corridors.

    No foreground limb is erased. Each candidate side must have a connected gap
    through EVERY critical row, contrasting arm/torso seeds and both gap edges.
    It must connect to original background above AND below the critical bands.
    """
    a=np.asarray(mask,dtype=bool)
    info,candidate,separated=arm_evidence(a,pose,quality)
    zeros=np.zeros_like(a)
    result={'method':RULES['version'],'evidence_before':info,'side_checks':[],
            'hidden_contour_reconstructed':False,'foreground_added_pixels':0,'changed_pixels':0,
            'arm_foreground_deletion_allowed':False,'candidate_arm_mask_is_not_a_removal_mask':True,
            'status':'not_needed' if not any(e['background_gap_px']==0 for e in info['row_events']) else 'unresolved'}
    if not info['available']:
        result.update(status='unavailable',reason='arm_keypoints_or_analysis_bands_missing')
        return a.copy(),result,candidate,separated,zeros
    if info['likely_torso_occlusion']:
        result.update(status='unresolved',reason='arm_occludes_torso_hidden_contour_not_recoverable')
        return a.copy(),result,candidate,separated,zeros
    touched=[e for e in info['row_events'] if e['background_gap_px']==0 and e['region'] in ('waist_proxy','hip_proxy')]
    if not touched:
        return a.copy(),result,candidate,separated,zeros
    points,sx,sy,hx,hy=context(pose,quality)
    pixels=np.asarray(rgb)
    if pixels.shape!=a.shape+(3,) or pixels.dtype!=np.uint8:
        raise ValueError('Expected RGB uint8 image aligned with binary mask')
    lab=cv2.cvtColor(pixels.astype(np.float32)/255.,cv2.COLOR_RGB2Lab)
    proposed=zeros.copy()
    for side in ('left','right'):
        side_events=[e for e in info['row_events'] if e['side']==side and e['region'] in ('waist_proxy','hip_proxy')]
        required=sorted({e['row_y'] for e in side_events})
        if not any(e['background_gap_px']==0 for e in side_events):continue
        side_diag={'side':side,'required_rows':required,'failed_rows':[],'rows_with_observed_gap':0,
                   'background_connected_above_and_below':False,'reasons':[]}
        if not required:
            side_diag['reasons'].append('no_critical_rows');result['side_checks'].append(side_diag);continue
        top=max(0,round(sy+.20*(hy-sy)));bottom=min(a.shape[0]-1,round(max(hy+12,points[f'{side}_wrist']['y']+12)))
        eligible=zeros.copy();row_gaps={};failures={}
        for y in range(top,bottom+1):
            failures[y]='arm_projection_missing'
            arm_positions=arm_at_row(points,side,y)
            if not arm_positions:continue
            center=sx+(hx-sx)*(y-sy)/(hy-sy)
            x=min(arm_positions,key=lambda z:abs(z[0]-center))[0]
            torso=_central_run(a[y],center);armrun=_central_run(a[y],x)
            failures[y]='torso_or_arm_mask_support_missing'
            if torso is None or armrun is None:continue
            outward=-1 if x<center else 1
            foreground_edge=min(torso[0],armrun[0]) if outward<0 else max(torso[1],armrun[1])
            offset=RULES['background_patch_offset_px'];width=RULES['background_patch_width_px'];ry=RULES['background_patch_half_height_px']
            bx0,bx1=(foreground_edge-offset-width,foreground_edge-offset) if outward<0 else (foreground_edge+offset+1,foreground_edge+offset+width+1)
            failures[y]='external_background_patch_outside_frame'
            if bx0<0 or bx1>a.shape[1] or y-ry<0 or y+ry>=a.shape[0]:continue
            failures[y]='external_patch_not_known_background'
            if a[y-ry:y+ry+1,bx0:bx1].any():continue
            bg=lab[y-ry:y+ry+1,bx0:bx1].reshape(-1,3);prototype=np.median(bg,axis=0)
            failures[y]='external_background_patch_not_uniform'
            if np.quantile(np.linalg.norm(bg-prototype,axis=1),.9)>RULES['background_patch_p90_spread_max']:continue
            armcore=_patch(lab,x,y,RULES['foreground_guard_radius_px']);torsocore=_patch(lab,center,y,RULES['foreground_guard_radius_px'])
            failures[y]='protected_foreground_seed_outside_frame'
            if armcore is None or torsocore is None:continue
            failures[y]='arm_or_torso_seed_not_distinct_from_background'
            if any(np.min(np.linalg.norm(core-prototype,axis=1))<RULES['foreground_seed_background_distance_min'] for core in (armcore,torsocore)):continue
            guard=RULES['foreground_guard_radius_px']+1
            left,right=sorted((round(x+(-outward)*guard),round(center+outward*guard)))
            failures[y]='no_room_between_protected_foreground_seeds'
            if left>=right:continue
            bg_row=np.zeros(a.shape[1],dtype=bool)
            distance=np.linalg.norm(lab[y]-prototype,axis=1)
            bg_row[left:right+1]=distance[left:right+1]<=RULES['lab_background_distance_max']
            valid=[];failures[y]='no_background_color_run_with_minimum_width'
            for lo,hi in runs(bg_row):
                if hi-lo+1<RULES['gap_width_min_px'] or lo<=0 or hi>=a.shape[1]-1:continue
                failures[y]='RGB_gap_edges_not_contrasting_or_not_mask_supported'
                if min(distance[lo-1],distance[hi+1])<RULES['gap_edge_background_distance_min']:continue
                if not a[y,lo-1] or not a[y,hi+1]:continue
                eligible[y,lo:hi+1]=True;valid.append((lo,hi))
            if valid:row_gaps[y]=valid;failures.pop(y,None)
        n,labels,stats,_=cv2.connectedComponentsWithStats(eligible.astype(np.uint8),connectivity=8)
        accepted_component=None
        for label in range(1,n):
            component=labels==label
            if not all(component[y].any() for y in required):continue
            original_bg=component & ~a
            if not original_bg[:min(required)].any() or not original_bg[max(required)+1:].any():continue
            accepted_component=component;break
        side_diag['rows_with_observed_gap']=sum(y in row_gaps for y in required)
        side_diag['failed_rows']=[y for y in required if y not in row_gaps]
        side_diag['required_row_failure_counts']=dict(Counter(failures.get(y,'outside_supported_arm_search') for y in side_diag['failed_rows']))
        if accepted_component is None:
            side_diag['reasons'].append('no_complete_visible_RGB_background_corridor; cannot infer hidden waist/hip border')
        else:
            side_diag['background_connected_above_and_below']=True
            proposed |= accepted_component & a
        result['side_checks'].append(side_diag)
    processed=a & ~proposed
    removed=int(proposed.sum());fraction=removed/max(1,int(a.sum()))
    result.update(changed_pixels=removed,changed_original_foreground_fraction=fraction,
                  status='proposal' if removed else 'unresolved',
                  reason=None if removed else 'arm_body_boundary_unobserved_or_ambiguous')
    if fraction>RULES['max_removed_original_foreground_fraction']:
        result.update(status='unresolved',reason='background_repair_area_exceeds_fixed_cap',changed_pixels=0)
        return a.copy(),result,candidate,separated,proposed
    assert not np.any(processed & ~a)
    return processed,result,candidate,separated,proposed
