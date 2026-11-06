"""Image-evidence-only prototype. No classifier scores or clothing-type inputs."""
from dataclasses import asdict
from pathlib import Path

import numpy as np

from app.services.body_measurement import OutlineRules, _central_run, estimate_visible_outline
from app.utils.validators import keypoint_is_reliable
from experiments.rgb_arm_separation_v1.evidence import arm_evidence
from experiments.rgb_bodym_v1.pipeline import read_json
from experiments.rgb_shape_flexible_v1.pipeline import valid_unique_mask
from experiments.rgb_shape_flexible_v1.policy import assess_rgb

HERE = Path(__file__).resolve().parent
POLICY = read_json(HERE/'rules.json')
REGIONS = ('shoulder_proxy', 'waist_proxy', 'hip_proxy')
# These existing ratio-gate flags are geometric/mask evidence, not outfit labels.
# View/clothing declarations are deliberately NOT evidence for this checker.
GLOBAL_AMBIGUITIES = {
    'segmentation_low_detection_score', 'segmentation_pose_mismatch', 'segmentation_fragmented',
    'segmentation_fill_implausible', 'frame_clipped', 'resolution_too_low',
    'shoulders_tilted', 'hips_tilted', 'torso_leaning', 'possible_side_view_or_twist',
    'keypoints_outside_mask', 'pose_geometry_invalid',
    'keypoints_unreliable', 'arms_occlude_torso',
}
MESSAGES = {
    'rgb_minimum_evidence_missing': 'Chưa đủ bằng chứng tối thiểu về người/vùng thân/phần dưới cơ thể hoặc chất lượng ảnh.',
    'unique_mask_unavailable': 'Chưa có một mask người nhị phân hợp lệ, khớp ảnh.',
    'torso_anchors_unconfirmed': 'Chưa đủ bốn mốc vai/hông tin cậy để đặt vùng quan sát.',
    'arm_visibility_unconfirmed': 'Thiếu mốc tay đáng tin; không tự coi vùng thân là không bị che.',
    'mask_center_missing': 'Mask không hỗ trợ đường cắt qua tâm thân ở toàn bộ dải.',
    'outline_unstable': 'Đường viền thay đổi nhiều trong dải; chưa xác định là nếp vải, tay hay lỗi mask.',
    'outline_too_narrow': 'Đường viền có quá ít pixel để kiểm tra ổn định.',
    'outline_extent_ambiguous': 'Đường viền rộng so với khoảng chiếu khớp vai; chưa phân biệt trang phục, hình thể, tay hoặc phối cảnh.',
    'arm_shared_contour': 'Tay và thân nhập cùng đoạn mask: chưa thấy đường biên riêng, không kết luận là áo rộng.',
    'arm_projected_over_torso': 'Đường tay chiếu qua vùng giữa các mốc thân, có nguy cơ che khuất; chưa tái tạo được đường viền bị che.',
    'arms_occlude_torso': 'Bộ kiểm tra hiện có thấy đường tay chiếu qua vùng thân; có thể nằm giữa ba dải quan sát, cần giữ uncertain.',
    'arm_mask_support_uncertain': 'Mốc tay và mask chưa khớp đủ để xác nhận khoảng nền tách tay.',
    'analysis_band_outside_frame': 'Một phần dải quan sát nằm ngoài ảnh.',
}


def analyze_observability(image, pose, segmentation):
    """Assess technical observability, NOT fitted clothing or true body shape.

    The only inputs are an EXIF-corrected RGB image and YOLO observations.
    Existing numerical gates are reused, never tuned on the test images.
    """
    rules = OutlineRules()
    quality = assess_rgb(image, pose, segmentation)
    report = {'version': POLICY['version'], 'status': 'uncertain', 'reasons': [], 'regions': {},
              'rgb_minimum_quality': quality, 'clothing_fit': 'not_inferred',
              'resnet_scores_used': False, 'body_shape': 'unknown', 'trusted_body_shape': False,
              'mask_changed_pixels': 0, 'hidden_contour_reconstructed': False,
              'numeric_rules': asdict(rules), 'policy': POLICY,
              'limitations': [
                  'Quan sát đường viền người mặc đồ không xác nhận đường viền cơ thể thật hoặc quần áo ôm.',
                  'Vai/hông là mốc khớp YOLO; eo là vị trí proxy 60% thân, không phải eo giải phẫu đã xác minh.',
                  'Sát tay, vải rộng, tóc, phối cảnh và mask lỗi có thể cho dấu hiệu giống nhau.',
                  'suitable chỉ là điều kiện kỹ thuật thử nghiệm, chưa chứng minh đủ thông tin để phân loại đúng.',
                  'Các trạng thái và ngưỡng chưa được kiểm chứng trên RGB thật có nhãn che khuất.',
              ]}

    def reason(code, region=None):
        item = {'code': code, 'region': region, 'message': MESSAGES.get(code, 'Dấu hiệu chưa đủ chắc chắn: '+code)}
        if not any(r['code'] == code and r['region'] == region for r in report['reasons']):
            report['reasons'].append(item)

    if not quality['eligible']:
        report['status'] = 'unsuitable'
        reason('rgb_minimum_evidence_missing')
        return report
    mask = valid_unique_mask(segmentation, image)
    if mask is None:
        reason('unique_mask_unavailable')
        return report
    person = pose['persons'][0]
    points = {p['name']: p for p in person['keypoints']}

    def usable(name):
        p = points.get(name, {})
        return p.get('reliable') is True and keypoint_is_reliable(
            p.get('x'), p.get('y'), p.get('confidence'), image.width, image.height, .5)

    if not all(usable(f'{s}_{j}') for s in ('left', 'right') for j in ('shoulder', 'hip')):
        reason('torso_anchors_unconfirmed')
        return report
    ls, rs, lh, rh = (points[n] for n in ('left_shoulder', 'right_shoulder', 'left_hip', 'right_hip'))
    sx, sy = (ls['x']+rs['x'])/2, (ls['y']+rs['y'])/2
    hx, hy = (lh['x']+rh['x'])/2, (lh['y']+rh['y'])/2
    torso, span = hy-sy, abs(ls['x']-rs['x'])
    if torso <= 0 or span <= 0:
        reason('pose_geometry_invalid')
        return report
    # Replay old diagnostics with UNKNOWN declarations. Never fabricate front/fitted.
    outline = estimate_visible_outline(pose, segmentation, image.size, view='unknown', clothing='unknown')
    report['existing_outline_codes_for_diagnostics'] = [r['code'] for r in outline['reasons']]
    report['existing_outline_diagnostics'] = outline['quality_diagnostics']
    for code in sorted({r['code'] for r in outline['reasons']} & GLOBAL_AMBIGUITIES):
        reason(code)
    half = max(2, round(rules.band_half_height_fraction*torso))
    levels = dict(zip(REGIONS, (sy+rules.shoulder_torso_offset*torso, sy+rules.waist_torso_fraction*torso, hy)))
    regions = {name: {'center_y': float(y), 'y_min': round(y)-half, 'y_max': round(y)+half,
                       'center_x': float(sx+(hx-sx)*(y-sy)/torso)} for name, y in levels.items()}
    arm_ready = all(usable(f'{s}_{j}') for s in ('left', 'right') for j in ('elbow', 'wrist'))
    region_quality = {'analysis_regions': regions, 'pose': pose}
    evidence, _, _ = arm_evidence(mask, pose, region_quality) if arm_ready else ({'available': False, 'row_events': []}, None, None)
    if not evidence['available']:
        reason('arm_visibility_unconfirmed')
    rgb = np.asarray(image)
    for name, band in regions.items():
        local = []
        runs, edge_deltas = [], []
        for y in range(band['y_min'], band['y_max']+1):
            if not 0 <= y < image.height:
                local.append('analysis_band_outside_frame')
                continue
            run = _central_run(mask[y], sx+(hx-sx)*(y-sy)/torso)
            if run is None:
                local.append('mask_center_missing')
                continue
            left, right = run
            runs.append({'row_y': y, 'left_x': left, 'right_x': right, 'width_px': right-left+1})
            # RGB contrast is a diagnostic, never a fitted-clothing decision/threshold.
            for x, outward in ((left, -1), (right, 1)):
                inside, outside = x-outward*2, x+outward*2
                if 0 <= inside < image.width and 0 <= outside < image.width:
                    edge_deltas.append(float(np.linalg.norm(rgb[y, inside].astype(float)-rgb[y, outside].astype(float))))
        band.update(status='uncertain', rows=runs, arm_relationship='unconfirmed', reasons=[])
        if runs:
            widths = np.array([r['width_px'] for r in runs], dtype=float)
            median = float(np.median(widths))
            spread = float(np.ptp(widths)/median)
            band.update(median_visible_width_px=median, band_relative_spread=spread,
                        visible_width_over_shoulder_joint_span=median/span,
                        rgb_edge_delta_diagnostic_only=float(np.median(edge_deltas)) if edge_deltas else None)
            if spread > rules.maximum_band_relative_spread:
                local.append('outline_unstable')
            if median < rules.minimum_cross_section_width_px:
                local.append('outline_too_narrow')
            if median/span > rules.maximum_outline_to_shoulder_joint_span:
                local.append('outline_extent_ambiguous')
        else:
            local.append('mask_center_missing')
        events = [e for e in evidence['row_events'] if e['region'] == name]
        shared = [e for e in events if e['background_gap_px'] == 0]
        unsupported = [e for e in events if e['background_gap_px'] is None]
        separated = [e for e in events if e['background_gap_px'] is not None and e['background_gap_px'] > 0]
        over_core = []
        for e in shared:
            t = (e['row_y']-sy)/torso
            bounds = sorted(((1-t)*ls['x']+t*lh['x'], (1-t)*rs['x']+t*rh['x']))
            if bounds[0]+rules.arm_near_band_distance_px < e['arm_x'] < bounds[1]-rules.arm_near_band_distance_px:
                over_core.append(e)
        if not evidence['available']:
            local.append('arm_visibility_unconfirmed')
        elif over_core:
            band['arm_relationship'] = 'projected_over_torso_possible_occlusion'
            local.extend(['arm_shared_contour', 'arm_projected_over_torso'])
        elif shared:
            band['arm_relationship'] = 'shared_contour_not_distinguishable'
            local.append('arm_shared_contour')
        elif unsupported:
            band['arm_relationship'] = 'mask_pose_support_uncertain'
            local.append('arm_mask_support_uncertain')
        elif separated:
            band['arm_relationship'] = 'near_or_down_with_observed_background_gap'
        else:
            band['arm_relationship'] = 'no_arm_projection_in_band'
        band['arm_events'] = events
        band['reasons'] = sorted(set(local))
        band['status'] = 'uncertain' if local else 'suitable'
        for code in band['reasons']:
            reason(code, name)
        report['regions'][name] = band
    report['status'] = 'uncertain' if report['reasons'] else 'suitable'
    return report


def publication(check, rgb_debug):
    """Gate public fields; retain optional RGB scores only in a separate debug field."""
    result = {'label': 'unknown', 'trusted': False, 'research_candidate': None,
              'reason': 'observability_'+check['status'], 'scores_fused': False}
    if check['status'] == 'suitable' and rgb_debug:
        previous = rgb_debug.get('previous_final', {})
        if previous.get('status') == 'research_rgb_candidate':
            result['research_candidate'] = previous['label']
            result['reason'] = 'technical_suitability_only_candidate_not_verified'
    return result
