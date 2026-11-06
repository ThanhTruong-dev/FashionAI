"""Publish unchanged RGB top-1 as a reference; never claim verified anatomy."""
import math
from pathlib import Path

from experiments.recommendation_v1.catalog import load_json
from training.body_shape_baseline.pipeline import CLASSES

HERE = Path(__file__).resolve().parent
POLICY = load_json(HERE/'policy.json')
POSSIBLE_OCCLUSION = {'arm_projected_over_torso', 'arms_occlude_torso', 'outline_extent_ambiguous',
                      'torso_anchors_unconfirmed', 'keypoints_unreliable'}
KNOWN_HIDDEN = {'declared_severe_occlusion',
                'declared_side_or_back_outside_validated_domain'}
LEVEL_ORDER = {'low': 0, 'medium': 1, 'high': 2}


def reliability_caps():
    caps = {}
    for field in ('uncertain_observability_maximum_level', 'possible_occlusion_maximum_level'):
        value = POLICY.get(field)
        if not isinstance(value, str) or value not in LEVEL_ORDER:
            raise ValueError('Invalid reliability cap: '+field)
        caps[field] = value
    return caps


def capped_level(current, cap):
    return min((current, cap), key=LEVEL_ORDER.__getitem__)


def reference_prediction(previous):
    """No filename, desired label, ratio or fitted-clothing guess enters top-1."""
    caps = reliability_caps()
    processing = previous['image_processing']
    quality = processing.get('quality') or {}
    obs = previous['observability']
    debug = previous['body_shape'].get('debug_prediction')
    review = previous.get('capture_review') or {}
    visibility = review.get('shape_visibility', 'unknown')
    warnings = list(quality.get('warnings', [])) + [
        'reference_prediction_not_verified_anatomy', 'softmax_is_not_real_accuracy',
        'reference_training_labels_unverified_and_model_overfitting_reported',
        'clothing_fit_and_true_body_contour_not_verified',
    ]
    warnings.extend('observability_'+r['code'] for r in obs.get('reasons', []))
    warnings.extend(quality.get('unknown_reasons', []))
    result = {'predicted_shape': 'unknown', 'confidence': None, 'reliability_level': 'low',
              'image_status': processing['status'], 'prediction_status': 'unknown',
              'verified_shape': None, 'shape_verified': False, 'confidence_calibrated': False,
              'reliability_calibrated': False, 'reliability_meaning': POLICY['meaning'],
              'warnings': sorted(set(warnings)), 'unknown_reasons': [], 'top2_gap': None,
              'top1_debug': None, 'clothing_fit': 'not_verified',
              'ratios_used': False, 'model_scores_modified': False,
              'shape_information': {'visibility': visibility,
                  'basis': 'reviewed_capture_observation' if review else 'not_verified',
                  'anatomical_shape_verified': False}}
    result['warning_messages_vi'] = [
        'Đây là dự đoán tham khảo, chưa xác nhận dáng người thật.',
        'Softmax và high/medium/low chưa được hiệu chỉnh thành xác suất dự đoán đúng.',
        'Nhãn train chưa xác minh bằng số đo; baseline đã có dấu hiệu overfitting.',
        'Chưa xác minh độ ôm trang phục hoặc đường viền cơ thể thật; quần áo rộng có thể làm model nhầm.',
    ]
    result['warning_messages_vi'].extend(r.get('message', 'Dấu hiệu đường viền chưa rõ: '+r['code'])
                                         for r in obs.get('reasons', []))
    if review.get('clothing') == 'loose':
        result['warnings'].append('reviewed_loose_clothing_not_proof_of_hidden_shape')
        result['warning_messages_vi'].append('Review ghi nhận trang phục rộng; điều này không tự chứng minh thiếu toàn bộ thông tin hình thể hoặc nhãn đúng.')
    if visibility in {'partial', 'insufficient'}:
        result['warnings'].append('reviewed_shape_visibility_'+visibility)
    if not quality.get('eligible') or not processing.get('rgb_invoked') or debug is None:
        result['unknown_reasons'] = list(processing.get('reasons') or ['no_eligible_rgb_prediction'])
        return result
    scores = debug.get('scores', {})
    if (not isinstance(scores, dict) or set(scores) != set(CLASSES)
            or any(type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= 1 for v in scores.values())
            or not math.isclose(sum(scores.values()), 1, abs_tol=1e-5)):
        raise ValueError('RGB prediction must use the five sealed labels and finite softmax probabilities')
    ordered = sorted(CLASSES, key=lambda label: -scores[label])
    top, gap = scores[ordered[0]], scores[ordered[0]]-scores[ordered[1]]
    result.update(confidence=top, top2_gap=gap, top1_debug=ordered[0])
    if visibility == 'insufficient':
        result.update(image_status='processed_unknown', unknown_reasons=['reviewed_shape_information_insufficient'])
        result['warning_messages_vi'].append('Review độc lập ghi nhận hình thể nhìn thấy không đủ thông tin; không dùng nhãn RGB để gợi ý theo dáng.')
        return result
    hidden = KNOWN_HIDDEN.intersection(quality.get('unknown_reasons', []))
    if hidden:
        result.update(image_status='processed_unknown', unknown_reasons=sorted(hidden))
        result['warning_messages_vi'].append('Có bằng chứng khai báo hình thể bị che hoặc góc chụp ngoài miền hỗ trợ; giữ unknown.')
        return result
    if gap <= POLICY['top1_tie_absolute_tolerance']:
        result.update(image_status='processed_unknown', unknown_reasons=['top1_not_unique'])
        result['warning_messages_vi'].append('Hai lớp cao nhất hòa điểm; không đủ cơ sở chọn một nhãn tham khảo duy nhất.')
        return result
    # Even a weak unique top-1 can be a LOW reference prediction. No score boost,
    # temperature scaling, threshold reduction or pose-gate change is performed.
    level = 'low'
    for name in ('medium', 'high'):
        rule = POLICY[name+'_support']
        if top >= rule['minimum_softmax'] and gap >= rule['minimum_top2_gap']:
            level = name
    if obs.get('status') != 'suitable':
        level = capped_level(level, caps['uncertain_observability_maximum_level'])
    flags = {r['code'] for r in obs.get('reasons', [])}
    if flags & POSSIBLE_OCCLUSION or quality.get('unknown_reasons') or visibility == 'partial':
        level = capped_level(level, caps['possible_occlusion_maximum_level'])
    if level == 'low':
        result['warnings'].append('weak_or_occluded_reference_prediction_use_small_styling_weight')
        result['warning_messages_vi'].append('Dự đoán yếu hoặc có dấu hiệu che khuất; chỉ dùng trọng số phong cách nhỏ, không coi là kết luận.')
    result.update(predicted_shape=ordered[0], reliability_level=level, image_status='processed_reference',
                  prediction_status='reference_prediction')
    return result
