"""Read-only composition of existing RGB analysis and Recommendation Engine v1.

No model/trust overrides, retraining, new shape rules or ratio-to-label conversion.
"""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
import time

from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from app.utils.image_utils import load_image
from experiments.body_observability_v1.checker import analyze_observability, publication
from experiments.recommendation_v1.catalog import ROOT, save_json, sha
from experiments.recommendation_v1.engine import RecommendationEngine, SHAPES
from experiments.rgb_shape_flexible_v1 import pipeline as flexible
from experiments.ai_stylist_v2.capture_review import validate_capture_review

HERE = Path(__file__).resolve().parent
DEFAULT_OUTPUT = ROOT/'uploads/ai_stylist_v1'
PREFERENCE_FIELDS = {'preferences', 'filters', 'liked_product_ids', 'exclude_product_ids'}


def preference_request(value=None):
    """Users supply tastes, never a classifier label, confidence or trust override."""
    value = {} if value is None else value
    if not isinstance(value, dict) or set(value)-PREFERENCE_FIELDS:
        raise ValueError('Preference JSON accepts only: '+', '.join(sorted(PREFERENCE_FIELDS)))
    return deepcopy(value)


def recommendation_handoff(final, published, check):
    """Fail closed. Current prototype publication always keeps trusted=False.

    Keep the adapter explicit for a future validated publication contract; this
    experiment supplies no option to promote a research/debug label to trusted.
    """
    label = published.get('label', 'unknown')
    usable = (final.get('status') == 'research_rgb_candidate'
              and label in SHAPES and label == final.get('label')
              and published.get('trusted') is True and check.get('status') == 'suitable')
    reasons = []
    if final.get('status') in {'input_rejected', 'input_error'}:
        reasons.append(final['status'])
    elif final.get('status') != 'research_rgb_candidate':
        reasons.append('rgb_prediction_unknown')
    if check.get('status') != 'suitable':
        reasons.append('observability_'+check.get('status', 'not_assessed'))
    if published.get('trusted') is not True:
        reasons.append('shape_not_verified_for_recommendation')
    if label not in SHAPES or label != final.get('label'):
        reasons.append('no_consistent_published_shape')
    request = {'body_shape': label if usable else 'unknown',
               'body_shape_source': 'predicted' if usable else 'unknown',
               'body_shape_confidence': final.get('uncalibrated_softmax') if usable else None,
               'body_observability': check.get('status', 'not_assessed'), 'top_k': 10}
    return {'mode': 'shape_and_preferences' if usable else 'preferences_only',
            'effective_shape': request['body_shape'], 'shape_rules_enabled': usable,
            'reasons': [] if usable else reasons, 'request_fields': request,
            'debug_label_promoted': False, 'score_fusion': False,
            'ratios_used_for_shape': False}


def output_path(folder):
    folder = Path(folder).resolve()
    if not any(folder.is_relative_to(base.resolve()) for base in (HERE, DEFAULT_OUTPUT)):
        raise ValueError('Use only experiments/ai_stylist_v1 or uploads/ai_stylist_v1 for new outputs')
    return folder


def new_run():
    folder = DEFAULT_OUTPUT/f'{datetime.now(timezone.utc):%Y%m%dT%H%M%S}_{uuid4().hex[:8]}'
    folder.mkdir(parents=True, exist_ok=False)
    return folder


class StylistSession:
    """Load each unchanged model at most once; use one YOLO pass per image."""
    def __init__(self, engine=None, analyzer=None, rgb_factory=flexible.RGBShapePredictor,
                 ratio_factory=flexible.BodyMRatioPredictor):
        self.engine = engine if engine is not None else RecommendationEngine()
        self.analyzer = analyzer
        self.rgb_factory, self.ratio_factory = rgb_factory, ratio_factory
        self._rgb_model, self._ratio_model = None, None

    def rgb_model(self):
        if self._rgb_model is None:
            self._rgb_model = self.rgb_factory()
        return self._rgb_model

    def ratio_model(self):
        if self._ratio_model is None:
            self._ratio_model = self.ratio_factory()
        return self._ratio_model

    def run(self, source, folder, preferences=None, *, legacy_folder=None, capture_review=None):
        start = time.perf_counter()
        source, folder = Path(source).resolve(), output_path(folder)
        if source.is_relative_to(ROOT/'datasets'):
            raise ValueError('Original datasets and heldouts are excluded; use dedicated RGB uploads')
        if folder.exists():
            raise ValueError('Use a new output folder; never overwrite reports')
        capture_review = validate_capture_review(source, capture_review)
        taste = preference_request(preferences)
        # Existing engine validates nested preferences/filters before inference.
        fallback = self.engine.recommend(dict(taste, body_shape='unknown', body_shape_source='unknown', top_k=10))
        folder.mkdir(parents=True, exist_ok=False)
        before = sha(source) if source.is_file() else None
        legacy = None
        assets = {}
        try:
            image = load_image(source)
        except (OSError, ValueError) as exc:
            # Input/decode errors alone allow taste-only suggestions. Model errors
            # below deliberately propagate; never disguise them as a bad photo.
            final = {'status': 'input_error', 'label': 'unknown', 'reasons': [str(exc)]}
            check = {'status': 'not_assessed', 'reasons': [], 'regions': {}}
            published = {'label': 'unknown', 'trusted': False, 'research_candidate': None,
                         'reason': 'input_error'}
        else:
            if self.analyzer is None:
                self.analyzer = BodyOutlineAnalyzer()
            captured = {}

            def pose_once(rgb):
                captured['pose'] = self.analyzer.pose_detector.analyze(rgb)
                return captured['pose']

            def segment_once(rgb):
                captured['segmentation'] = self.analyzer.segmenter.segment(rgb)
                return captured['segmentation']

            # Old output guard stays intact: create a NEW trace in its own allowed
            # uploads folder. The combined report links to it without copying data.
            legacy_folder = (Path(legacy_folder) if legacy_folder is not None else
                             flexible.DEFAULT_OUTPUT/('stylist_'+folder.name+'_'+uuid4().hex[:8]))
            replay = SimpleNamespace(pose_detector=SimpleNamespace(analyze=pose_once),
                                     segmenter=SimpleNamespace(segment=segment_once))
            legacy = flexible.run_image(source, legacy_folder, analyzer=replay,
                                        rgb_factory=self.rgb_model, ratio_factory=self.ratio_model,
                                        view=(capture_review or {}).get('view', 'unknown'),
                                        clothing=(capture_review or {}).get('clothing', 'unknown'),
                                        occlusion=(capture_review or {}).get('occlusion', 'unknown'))
            check = analyze_observability(image, captured['pose'], captured['segmentation'])
            final = legacy['final']
            published = publication(check, {'previous_final': final, 'prediction': legacy['rgb_prediction']})
            if sha(source) != before or legacy['source_sha256'] != before:
                raise ValueError('Input image changed during inference; discard this run')
            for name in ('rgb.png', 'pose.png', 'segmentation.png', 'person_mask_native.png',
                         'silhouette_256.png', 'rgb_resnet_input.png'):
                p = legacy_folder/name
                if p.is_file():
                    assets[name] = str(p.resolve())
        bridge = recommendation_handoff(final, published, check)
        request = dict(taste, **bridge['request_fields'])
        # Reuse validation result only if its COMPLETE request matches.
        recommendations = (fallback if request == fallback['request'] else self.engine.recommend(request))
        if not bridge['shape_rules_enabled'] and recommendations['body_shape_policy']['effective_budget'] != 0:
            raise ValueError('Untrusted body shape unexpectedly influenced ranking')
        report = {
            'schema_version': 1, 'experiment': 'ai_stylist_v1', 'source': str(source), 'source_sha256': before,
            'image_processing': {'status': final['status'], 'rgb_invoked': bool(legacy and legacy['rgb_invoked']),
                                 'reasons': final.get('reasons', []),
                                 'quality': legacy['rgb_quality'] if legacy else None},
            'body_shape': {'label': published['label'], 'trusted': published['trusted'],
                           'publication': published, 'legacy_final': final,
                           'research_candidate': (final['label'] if final['status'] == 'research_rgb_candidate' else None),
                           'debug_prediction': legacy['rgb_prediction'] if legacy else None,
                           'debug_used_for_ranking': False},
            'observability': check, 'recommendation_handoff': bridge,
            'ratio_analysis': legacy['ratio_analysis'] if legacy else
                              {'status': 'skipped', 'prediction': None, 'skip_reasons': ['input_error']},
            'recommendations': recommendations, 'assets': assets,
            'legacy_result_json': str(Path(legacy['output_folder'])/'result.json') if legacy else None,
            'status': ('completed_with_recommendations' if recommendations['returned_count'] == 10
                       else 'completed_with_insufficient_matches'),
            'elapsed_seconds': time.perf_counter()-start,
            'limitations': [
                'Nhãn ResNet18 là giả thuyết nghiên cứu, softmax chưa hiệu chỉnh; không xác nhận hình thể thật.',
                'publication hiện tại luôn trusted=false; gợi ý theo sở thích, không lấy nhãn debug làm nhãn đúng.',
                'suitable chỉ xác nhận điều kiện kỹ thuật thử nghiệm, không chứng minh trang phục ôm hoặc phân loại đúng.',
                'Tỷ lệ MobileNetV3 chỉ chạy khi qua cổng cũ; không chuyển tỷ lệ thành 5 nhãn hoặc cộng điểm model.',
                'Không có ảnh/giá/tồn kho H&M trong CSV; danh mục lịch sử không xác nhận khả năng mua hiện tại.',
                'Không có nhãn thật cho ảnh thử: không tính Accuracy/MAE hoặc khẳng định độ chính xác.',
                'Bộ lọc chặt có thể trả ít hơn 10; không tự nới bộ lọc để điền đủ kết quả.',
            ], 'training': False, 'api_integrated': False, 'testA_testB_used': False,
        }
        if capture_review is not None:
            report['capture_review'] = capture_review
        save_json(folder/'result.json', report)
        from experiments.ai_stylist_v1.report import write_report
        write_report(report, folder)
        return report
