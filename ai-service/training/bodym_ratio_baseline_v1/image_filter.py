"""Image-only geometric triage, not official camera labels or anatomical validation.

Thresholds are frozen before the random QA sample. No BodyM height/weight/gender,
measurement ratios, shape labels, testA or testB enter any image decision.
"""
import math
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

FILTER_CONFIG = {
    'version': 'bodym_image_geometry_v2_0',
    'main_area_share_min': .98, 'frame_margin_fraction_min': .01,
    'upper_three_runs_min': .15, 'lower_two_runs_min': .25,
    'analysis_band_three_runs_min': .40, 'feet_two_runs_min': .40,
    'symmetry_iou_min': .65, 'torso_center_drift_max_fraction_height': .05,
    'internal_hole_area_max_fraction_foreground': .005,
    'frontal_projection_aspect_min': .25,
    'boundary_review_symmetry_below': .72, 'boundary_review_margin_below': .02,
    'boundary_review_arm_separation_below': .55,
    'camera_semantics_officially_verified': False,
    'meaning': 'Provisional frontal-like projection / full-body-like mask; not proof of true front, clothing, person count or anatomy',
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def row_runs(row, minimum):
    transitions = np.diff(np.pad(row.astype(np.int8), (1,1)))
    starts, ends = np.flatnonzero(transitions == 1), np.flatnonzero(transitions == -1)
    return [(int(a),int(b)) for a,b in zip(starts,ends) if b-a >= minimum]


def features(path, *, source_split, source_variant):
    require(source_split == 'train' and source_variant in ('mask','mask_left'), 'Only source train image analysis allowed')
    with Image.open(path) as image:
        mask = (np.asarray(image.convert('L')) > 0).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    require(count > 1, 'Empty mask')
    main = 1+int(np.argmax(stats[1:,cv2.CC_STAT_AREA]))
    x,y,w,h,area = map(int,stats[main])
    main_mask = (labels[y:y+h,x:x+w] == main).astype(np.uint8)
    H,W = mask.shape
    min_run = max(2, round(w*.008))
    def run_fraction(low,high,number):
        fractions = np.linspace(low,high,17)
        successes=[]
        for fraction in fractions:
            runs=row_runs(main_mask[min(h-1,round(fraction*(h-1)))],min_run)
            if len(runs)==number:
                if number==3:
                    widths=[b-a for a,b in runs]
                    okay=widths[1] >= max(widths[0],widths[2]) and runs[0][1]<runs[1][0] and runs[1][1]<runs[2][0]
                else:
                    widths=[b-a for a,b in runs]
                    okay=min(widths)/max(widths) >= .25
            else:okay=False
            successes.append(okay)
        return sum(successes)/len(successes)
    centers=[]
    for fraction in np.linspace(.28,.53,17):
        runs=row_runs(main_mask[min(h-1,round(fraction*(h-1)))],min_run)
        if runs:
            a,b=max(runs,key=lambda run:run[1]-run[0])
            centers.append((a+b)/2)
    axis=float(np.median(centers))
    reflected=cv2.warpAffine(main_mask,np.array([[-1,0,2*axis],[0,1,0]],dtype=np.float32),(w,h),flags=cv2.INTER_NEAREST)
    intersection=int(np.logical_and(main_mask,reflected).sum())
    union=int(np.logical_or(main_mask,reflected).sum())
    # Background components disconnected from all image edges are interior holes.
    n_bg, bg_labels, bg_stats, _=cv2.connectedComponentsWithStats(1-main_mask,connectivity=8)
    border_ids=set(np.concatenate((bg_labels[0],bg_labels[-1],bg_labels[:,0],bg_labels[:,-1])).tolist())
    holes=sum(int(bg_stats[i,cv2.CC_STAT_AREA]) for i in range(1,n_bg) if i not in border_ids)
    return {'upper_three_run_fraction':run_fraction(.25,.52,3),
            'analysis_band_three_run_fraction':run_fraction(.36,.52,3),
            'lower_two_run_fraction':run_fraction(.65,.90,2),
            'feet_two_run_fraction':run_fraction(.88,.96,2),
            'symmetry_iou':intersection/union if union else 0.,
            'torso_center_drift_fraction_height':(max(centers)-min(centers))/h,
            'internal_hole_fraction_foreground':holes/area,
            'main_area_share':area/int(mask.sum()),
            'main_frame_margin_fraction':min(x/W,y/H,(W-x-w)/W,(H-y-h)/H),
            'main_bbox_xywh':[x,y,w,h], 'bbox_width_height':w/h,
            'pixel_width':W,'pixel_height':H}


def classify_feature_geometry(f):
    c=FILTER_CONFIG
    frontal=(f['upper_three_run_fraction']>=c['upper_three_runs_min'] and
             f['lower_two_run_fraction']>=c['lower_two_runs_min'] and
             f['bbox_width_height']>=c['frontal_projection_aspect_min'])
    side=(f['upper_three_run_fraction']<=.1 and f['lower_two_run_fraction']<=.2 and f['bbox_width_height']<=.4)
    estimated_view='frontal_projection_like' if frontal else ('side_projection_like' if side else 'uncertain')
    flags=[]
    if not frontal:flags.append('frontal_projection_evidence_insufficient')
    conditions=[('main_area_share','>=','main_area_share_min','fragmented_mask'),
                ('main_frame_margin_fraction','>=','frame_margin_fraction_min','main_mask_near_frame'),
                ('analysis_band_three_run_fraction','>=','analysis_band_three_runs_min','arm_torso_separation_insufficient'),
                ('feet_two_run_fraction','>=','feet_two_runs_min','lower_body_evidence_insufficient'),
                ('symmetry_iou','>=','symmetry_iou_min','large_projection_asymmetry'),
                ('torso_center_drift_fraction_height','<=','torso_center_drift_max_fraction_height','torso_center_drift'),
                ('internal_hole_fraction_foreground','<=','internal_hole_area_max_fraction_foreground','large_internal_mask_holes')]
    for metric,operator,threshold,flag in conditions:
        passed=f[metric]>=c[threshold] if operator=='>=' else f[metric]<=c[threshold]
        if not passed:flags.append(flag)
    boundary=[]
    if not flags:
        if f['symmetry_iou']<c['boundary_review_symmetry_below']:boundary.append('symmetry_near_limit')
        if f['main_frame_margin_fraction']<c['boundary_review_margin_below']:boundary.append('small_frame_margin')
        if f['analysis_band_three_run_fraction']<c['boundary_review_arm_separation_below']:boundary.append('limited_arm_gap_evidence')
    return {'estimated_view':estimated_view,'filter_pass':not flags,'quality_flags':flags,'boundary_review_flags':boundary,
            'official_view':'unknown','camera_front_back_distinction_verified':False,
            'view_evidence_level':'image_geometry_estimate_not_official_mapping'}
