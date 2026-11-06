"""Integrated 3.4 -> 3.5 reference demo; old v1 remains directly runnable."""
from pathlib import Path
from uuid import uuid4
import time

from experiments.ai_stylist_v1.pipeline import StylistSession, DEFAULT_OUTPUT as OLD_OUTPUT, preference_request
from experiments.ai_stylist_v2.classification import HERE, reference_prediction
from experiments.ai_stylist_v2.capture_review import validate_capture_review
from experiments.ai_stylist_v2.recommendation import ReferenceRecommendationEngine
from experiments.recommendation_v1.catalog import ROOT, save_json

DEFAULT_OUTPUT = ROOT/'uploads/ai_stylist_v2'


class ReferenceStylistSession:
    def __init__(self, legacy_session=None):
        self.legacy = legacy_session if legacy_session is not None else StylistSession()
        self.engine = ReferenceRecommendationEngine(self.legacy.engine)

    def run(self, source, folder, preferences=None, *, legacy_folder=None, rgb_trace_folder=None, capture_review=None):
        start = time.perf_counter()
        folder = Path(folder).resolve()
        if not any(folder.is_relative_to(p.resolve()) for p in (HERE, DEFAULT_OUTPUT)):
            raise ValueError('New outputs must stay in the ai_stylist_v2 experiment or uploads folder')
        if folder.exists():
            raise ValueError('Use a new output folder; no overwrite')
        capture_review = validate_capture_review(source, capture_review)
        taste = preference_request(preferences)
        # Call the existing integrated v1 unchanged. It supplies exact model
        # transforms, one-pass YOLO, observability, traces and ratio safety gates.
        trace = Path(legacy_folder) if legacy_folder is not None else OLD_OUTPUT/('v2_'+folder.name+'_'+uuid4().hex[:8])
        legacy_kwargs = {'legacy_folder': rgb_trace_folder}
        if capture_review is not None:
            legacy_kwargs['capture_review'] = capture_review
        previous = self.legacy.run(source, trace, taste, **legacy_kwargs)
        prediction = reference_prediction(previous)
        known = prediction['predicted_shape'] != 'unknown'
        request = dict(taste, body_shape=prediction['predicted_shape'],
                       body_shape_source='predicted' if known else 'unknown',
                       body_shape_confidence=prediction['confidence'] if known else None,
                       reliability_level=prediction['reliability_level'],
                       body_observability=previous['observability']['status'], top_k=10)
        recommendations = self.engine.recommend(request)
        if known and (recommendations['request']['body_shape'] != prediction['predicted_shape']
                      or recommendations['body_shape_policy']['effective_budget'] <= 0):
            raise ValueError('Reference shape did not reach recommendation with a positive budget')
        folder.mkdir(parents=True, exist_ok=False)
        result = {
            'schema_version': 2, 'experiment': 'ai_stylist_v2',
            'source': previous['source'], 'source_sha256': previous['source_sha256'],
            'predicted_shape': prediction['predicted_shape'], 'confidence': prediction['confidence'],
            'reliability_level': prediction['reliability_level'], 'warnings': prediction['warnings'],
            'classification': prediction,
            'image_processing': dict(previous['image_processing'], status=prediction['image_status'],
                                     reasons=prediction['unknown_reasons']),
            'capture_review': capture_review,
            'quality_distinction': {
                'rgb_processing_eligible': bool((previous['image_processing'].get('quality') or {}).get('eligible')),
                'shape_information': prediction['shape_information'],
                'processing_does_not_verify_body_shape': True,
            },
            'observability': previous['observability'], 'ratio_analysis': previous['ratio_analysis'],
            'recommendation_handoff': {
                'mode': 'reference_shape_and_preferences' if known else 'preferences_only',
                'body_shape': prediction['predicted_shape'], 'reliability_level': prediction['reliability_level'],
                'shape_is_verified': False, 'reference_prediction_used': known,
                'ratios_used_for_shape': False, 'confidence_modified': False,
            },
            'recommendations': recommendations, 'assets': previous['assets'],
            'legacy_v1_result': str(trace/'result.json'),
            'legacy_rgb_result': previous['legacy_result_json'],
            'legacy_v1_comparison': {'shape_used': previous['recommendation_handoff']['effective_shape'],
                                     'image_status': previous['image_processing']['status'],
                                     'image_reasons_for_debug_only': previous['image_processing'].get('reasons', [])},
            'elapsed_seconds': time.perf_counter()-start,
            'status': 'completed' if recommendations['returned_count'] == 10 else 'insufficient_product_matches',
            'training': False, 'api_integrated': False, 'testA_testB_used': False,
        }
        save_json(folder/'result.json', result)
        from experiments.ai_stylist_v2.report import write_report
        write_report(result, folder)
        return result
