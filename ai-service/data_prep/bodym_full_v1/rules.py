"""Unvalidated circumference-only research hypotheses, never approved labels.

Evaluate a bounded train sample only. Shoulder breadth, photos, BMI, height and
weight do not determine labels. Image view/protocol approval remain separate gates.
"""
import math

LABELS = ('hourglass', 'pear', 'apple', 'rectangle', 'inverted_triangle', 'unknown')
RULE_VERSION = 'bodym_circumference_hypotheses_v0_1'
MARGIN = .02
RULES = {
    'hourglass': [('chest_hip_relative_difference', '<=', .05), ('waist_min_chest_hip', '<=', .75)],
    'pear': [('hip_chest', '>=', 1.08), ('waist_hip', '<=', .85)],
    'apple': [('waist_max_chest_hip', '>=', .95)],
    'rectangle': [('chest_hip_relative_difference', '<=', .05), ('waist_min_chest_hip', '>=', .80),
                  ('waist_min_chest_hip', '<=', .90)],
    'inverted_triangle': [('chest_hip', '>=', 1.08), ('waist_chest', '<=', .85)],
}


def specification():
    return {'version': RULE_VERSION, 'scientifically_validated': False, 'enabled_for_bulk_labeling': False,
            'automatic_approval': False, 'scope': 'female_metadata_only_research_hypothesis',
            'male_population_status': 'not_validated_unknown', 'units': 'cm', 'boundary_margin': MARGIN,
            'rules': RULES, 'boundary_logic': 'Only boundaries of otherwise matching rules; <= margin returns unknown',
            'required_measures': ['chest_girth', 'waist_girth', 'hip_girth'],
            'excluded_as_label_inputs': ['shoulder_breadth', 'height', 'weight', 'BMI', 'photo', 'split'],
            'chest_bust_equivalence_verified': False,
            'inverted_triangle_note': 'Chest-dominant proxy only; cannot establish shoulder/hip width shape',
            'all_thresholds': 'Project hypotheses from the pilot protocol; not BodyM or scientific ground truth',
            'image_view_not_used_to_invent_measurement_label': True,
            'image_training_label_requires': ['validated_measurement_protocol', 'human_label_approval',
                                              'image_quality_and_view_review', 'resolved_identity_and_measurement_holds']}


def evaluate(chest, waist, hip, *, female_population=True, hard_holds=(), units='cm'):
    result = {'rule_version': RULE_VERSION, 'experimental_label': 'unknown', 'approved_label': None,
              'label_status': 'experimental_unreviewed', 'eligible_for_training': False,
              'ratios': {}, 'matching_rules': [], 'near_boundaries': [], 'unknown_reasons': []}
    if units != 'cm':
        result['unknown_reasons'].append('units_not_confirmed_cm')
    try:
        c, w, h = float(chest), float(waist), float(hip)
        if not all(math.isfinite(v) and v > 0 for v in (c, w, h)):
            raise ValueError('invalid measure')
    except (TypeError, ValueError, OverflowError):
        result['unknown_reasons'].append('invalid_or_missing_circumferences')
        return result
    result['ratios'] = {'chest_hip_relative_difference': abs(c-h)/max(c, h),
                        'waist_min_chest_hip': w/min(c, h), 'hip_chest': h/c, 'waist_hip': w/h,
                        'waist_max_chest_hip': w/max(c, h), 'chest_hip': c/h, 'waist_chest': w/c}
    if not female_population:
        result['unknown_reasons'].append('population_protocol_not_validated')
    if hard_holds:
        result['unknown_reasons'].append('unresolved_hard_holds')
    if result['unknown_reasons']:
        return result
    for label, conditions in RULES.items():
        matches = all(result['ratios'][metric] <= threshold if operator == '<=' else
                      result['ratios'][metric] >= threshold for metric, operator, threshold in conditions)
        if matches:
            result['matching_rules'].append(label)
            result['near_boundaries'].extend({'label': label, 'ratio': metric, 'value': result['ratios'][metric],
                                              'threshold': threshold, 'margin': MARGIN}
                                             for metric, _, threshold in conditions
                                             if abs(result['ratios'][metric]-threshold) <= MARGIN+1e-12)
    if len(result['matching_rules']) == 0:
        result['unknown_reasons'].append('no_rule_match')
    elif len(result['matching_rules']) > 1:
        result['unknown_reasons'].append('ambiguous_multiple_rules')
    elif result['near_boundaries']:
        result['unknown_reasons'].append('near_hypothesis_boundary')
    else:
        result['experimental_label'] = result['matching_rules'][0]
    return result
