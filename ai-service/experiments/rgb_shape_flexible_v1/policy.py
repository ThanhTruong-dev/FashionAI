"""Observable RGB admission, separate from the unchanged silhouette gates.

These are conservative software heuristics, not validated pose/occlusion QA.
No wrist, elbow, arm-angle, leg-spread or strict front-view admission rule.
"""
from pathlib import Path

import cv2
import numpy as np

from experiments.rgb_bodym_v1.pipeline import read_json

RULES = read_json(Path(__file__).with_name('rules.json'))


def assess_rgb(image, pose, segmentation, *, view='unknown', clothing='unknown', occlusion='unknown'):
    if view not in {'unknown', 'front', 'side', 'back'}:
        raise ValueError('Invalid view declaration')
    if clothing not in {'unknown', 'fitted', 'loose'}:
        raise ValueError('Invalid clothing declaration')
    if occlusion not in {'unknown', 'none_or_minor', 'severe'}:
        raise ValueError('Invalid occlusion declaration')
    reasons, cautions, abstain = [], [], []
    metrics = {}
    if occlusion == 'severe':
        reasons.append('declared_severe_occlusion')
    persons = pose.get('persons', [])
    count = len(persons)
    if count != 1 or pose.get('person_count') != count:
        reasons.append('no_person' if count == 0 else 'ambiguous_people')
    if len(segmentation.get('instances', [])) > 1:
        reasons.append('segmentation_multiple_people_no_main_subject')
    if count == 1:
        person = persons[0]
        x1, y1, x2, y2 = person['bbox_xyxy']
        if not np.isfinite([x1, y1, x2, y2]).all() or x2 <= x1 or y2 <= y1:
            reasons.append('invalid_person_box')
        else:
            metrics['person_height_px'] = y2-y1
            if y2-y1 < RULES['minimum_person_height_px']:
                reasons.append('person_too_small')
            box = (max(0, int(x1)), max(0, int(y1)), min(image.width, int(np.ceil(x2))),
                   min(image.height, int(np.ceil(y2))))
            if box[2] <= box[0] or box[3] <= box[1]:
                reasons.append('person_outside_image')
            else:
                patch = image.crop(box).convert('L')
                patch.thumbnail((256, 256))
                gray = np.asarray(patch)
                contrast = float(np.percentile(gray, 95)-np.percentile(gray, 5))
                sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
                metrics.update(person_luminance_range=contrast, person_laplacian_variance=sharpness)
                if contrast < RULES['minimum_person_luminance_range']:
                    reasons.append('insufficient_visual_contrast')
                if sharpness < RULES['minimum_person_laplacian_variance_at_256']:
                    reasons.append('severe_blur_or_no_visual_detail')
        points = person.get('keypoints', [])

        def reliable(indices):
            return [p for p in points if p.get('index') in indices and p.get('reliable') is True
                    and p.get('x') is not None and p.get('y') is not None
                    and np.isfinite([p['x'], p['y']]).all()
                    and 0 <= p['x'] < image.width and 0 <= p['y'] < image.height]

        shoulders, hips, knees = reliable({5, 6}), reliable({11, 12}), reliable({13, 14})
        metrics['reliable_torso_joints'] = len(shoulders)+len(hips)
        if not shoulders or not hips or len(shoulders)+len(hips) < RULES['minimum_reliable_torso_joints']:
            reasons.append('insufficient_visible_torso_evidence')
        else:
            shoulder_y = float(np.mean([p['y'] for p in shoulders]))
            hip_y = float(np.mean([p['y'] for p in hips]))
            torso = hip_y-shoulder_y
            metrics['torso_height_px'] = torso
            if torso < RULES['minimum_torso_height_px']:
                reasons.append('insufficient_torso_resolution_or_geometry')
            if not any(p['y']-hip_y >= RULES['minimum_knee_below_hip_in_torso_units']*max(torso, 1)
                       for p in knees):
                reasons.append('insufficient_lower_body_evidence')
            if len(shoulders) != 2 or len(hips) != 2:
                abstain.append('torso_partially_unconfirmed')
        if len(reliable({15, 16})) < 2:
            cautions.append('feet_missing_or_uncertain_RGB_can_still_be_attempted')
        if person.get('confidence', 0) < RULES['low_pose_detection_score_unknown_below']:
            abstain.append('low_person_detection_evidence')
    if clothing == 'loose':
        abstain.append('loose_clothing_hides_shape')
    if view in {'side', 'back'}:
        abstain.append('declared_side_or_back_outside_validated_domain')
    if view == 'unknown':
        cautions.append('view_unconfirmed_no_fixed_pose_required_for_RGB')
    if clothing == 'unknown':
        cautions.append('clothing_fit_unconfirmed')
    if occlusion == 'unknown':
        cautions.append('severe_occlusion_not_reliably_verified_automatically')
    if not segmentation.get('instances'):
        cautions.append('segmentation_unavailable_RGB_admission_uses_pose')
    return {'eligible': not reasons, 'rejection_reasons': sorted(set(reasons)),
            'unknown_reasons': sorted(set(abstain)), 'warnings': cautions, 'metrics': metrics,
            'policy_version': RULES['version'], 'validated': False,
            'scope': 'minimal visible torso/lower-body evidence, not proof of anatomical visibility'}


def decide_shape(quality, prediction):
    """Never takes ratios, silhouette reasons or a second model score as input."""
    if not quality['eligible']:
        return {'status': 'input_rejected', 'label': 'unknown', 'reasons': quality['rejection_reasons']}
    scores = prediction['scores']
    values = np.asarray(list(scores.values()), dtype=float)
    if (len(values) != 5 or not np.isfinite(values).all() or (values < 0).any()
            or (values > 1).any() or not np.isclose(values.sum(), 1, atol=1e-5)):
        raise ValueError('Expected five finite softmax scores')
    ordered = sorted(scores, key=scores.get, reverse=True)
    top, gap = scores[ordered[0]], scores[ordered[0]]-scores[ordered[1]]
    reasons = list(quality['unknown_reasons'])
    if top < RULES['rgb_candidate_minimum_softmax']:
        reasons.append('ambiguous_rgb_softmax')
    if gap < RULES['rgb_candidate_minimum_top2_gap']:
        reasons.append('ambiguous_rgb_top2_gap')
    return {'status': 'processed_unknown' if reasons else 'research_rgb_candidate',
            'label': 'unknown' if reasons else ordered[0], 'reasons': reasons,
            'tentative_rgb_top_class': ordered[0], 'uncalibrated_softmax': top, 'top2_gap': gap,
            'confirmed_anatomical_shape': False,
            'meaning': 'reference-label RGB hypothesis only; even high softmax can be wrong',
            'abstention_thresholds_validated': False, 'ratios_used_to_decide': False}
