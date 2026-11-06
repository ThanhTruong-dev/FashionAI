"""Upload adapter to ai_stylist_v2: one cached session, temporary traces only."""
from contextlib import ExitStack, contextmanager
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

from app.models.model_loader import load_reference_stylist_session
from app.utils.image_utils import MAX_UPLOAD_BYTES, load_image

ROOT = Path(__file__).resolve().parents[2]
TEMP_BASES = tuple(ROOT/'uploads'/name for name in
                   ('ai_stylist_v2', 'ai_stylist_v1', 'rgb_shape_flexible_v1'))
MIME_EXTENSIONS = {'image/jpeg': '.jpg', 'image/png': '.png', 'image/webp': '.webp'}
MAX_PREFERENCES_BYTES = 16 * 1024


class UploadInputError(ValueError):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


class ModelUnavailableError(RuntimeError):
    pass


@contextmanager
def temporary_workspace(base):
    base = Path(base).resolve()
    if not base.is_relative_to(ROOT/'uploads'):
        raise ValueError('Temporary files must stay under ai-service/uploads')
    base.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='_api_', dir=base) as name:
        path = Path(name).resolve()
        # Verify the absolute deletion target before TemporaryDirectory cleanup.
        if not path.is_relative_to(base):
            raise RuntimeError('Temporary workspace escaped its expected root')
        yield path


def parse_preferences(raw):
    if raw is None or not raw.strip():
        return {}
    if len(raw.encode('utf-8')) > MAX_PREFERENCES_BYTES:
        raise UploadInputError(422, 'preferences_too_large', 'JSON sở thích vượt quá 16 KiB.')
    try:
        value = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise UploadInputError(422, 'invalid_preferences_json', 'Sở thích phải là chuỗi JSON hợp lệ.') from exc
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise UploadInputError(422, 'invalid_preferences', 'Sở thích phải là JSON object.')
    return value


def public_result(result):
    """Whitelist fields; omit server paths, trace filenames and input hashes."""
    rec, classification = result['recommendations'], result['classification']
    product_fields = ('rank', 'product_id', 'name', 'attributes', 'ranking_score',
                      'score_breakdown', 'reasons', 'shape_influence', 'selection_score', 'diversity')
    return {
        'status': result['status'],
        'image_processing': {
            **{k: result['image_processing'][k] for k in ('status', 'rgb_invoked')},
            # v2 retains old softmax abstention flags for CLI debugging. Public
            # reasons describe the FINAL v2 decision, not those old thresholds.
            'reasons': classification['unknown_reasons'],
        },
        'predicted_shape': result['predicted_shape'], 'confidence': result['confidence'],
        'reliability_level': result['reliability_level'],
        'prediction_kind': classification['prediction_status'], 'shape_verified': False,
        'confidence_is_accuracy': False, 'warnings': classification['warning_messages_vi'],
        'warning_codes': result['warnings'], 'unknown_reasons': classification['unknown_reasons'],
        'recommendation_mode': result['recommendation_handoff']['mode'],
        'recommendations': {
            **{k: rec[k] for k in ('status', 'requested_count', 'returned_count', 'body_shape_policy',
                                  'shape_influence_summary', 'warnings')},
            'items': [{k: item[k] for k in product_fields if k in item} for item in rec['items']],
            'diversity_summary': rec.get('diversity_summary'),
        },
    }


class AnalyzeRecommendService:
    def __init__(self, session_factory=load_reference_stylist_session, temp_bases=TEMP_BASES):
        self._session_factory, self._session = session_factory, None
        self._lock = Lock()
        self.temp_bases = temp_bases

    def analyze(self, stream, content_type, raw_preferences=None):
        if content_type not in MIME_EXTENSIONS:
            raise UploadInputError(415, 'unsupported_image_type', 'Chỉ nhận image/jpeg, image/png hoặc image/webp.')
        taste = parse_preferences(raw_preferences)
        with ExitStack() as stack:
            image_dir = stack.enter_context(temporary_workspace(self.temp_bases[0]))
            # Never use the client filename as a filesystem path.
            source = image_dir/('input'+MIME_EXTENSIONS[content_type])
            total = 0
            with source.open('xb') as out:
                while chunk := stream.read(64 * 1024):
                    total += len(chunk)
                    if total > MAX_UPLOAD_BYTES:
                        raise UploadInputError(413, 'image_too_large', 'Ảnh vượt quá giới hạn 10 MiB.')
                    out.write(chunk)
            if not total:
                raise UploadInputError(422, 'empty_image', 'File ảnh rỗng.')
            try:
                load_image(source).close()
            except (ValueError, OSError) as exc:
                raise UploadInputError(422, 'invalid_image', 'Nội dung ảnh không hợp lệ; chỉ nhận JPEG/PNG/WEBP tĩnh, tối đa 20 triệu pixel.') from exc
            # Own ALL three trace groups produced by the reused pipeline.
            old_dir = stack.enter_context(temporary_workspace(self.temp_bases[1]))
            rgb_dir = stack.enter_context(temporary_workspace(self.temp_bases[2]))
            with self._lock:
                if self._session is None:
                    try:
                        self._session = self._session_factory()
                    except Exception as exc:
                        raise ModelUnavailableError('Cannot initialize model/catalog session') from exc
                from experiments.ai_stylist_v1.pipeline import preference_request
                try:
                    taste = preference_request(taste)
                    self._session.engine.base.recommend(dict(taste, body_shape='unknown', body_shape_source='unknown', top_k=10))
                except (ValueError, TypeError) as exc:
                    raise UploadInputError(422, 'invalid_preferences', str(exc)) from exc
                # Serialize lazy model initialization and inference: no YOLO or
                # checkpoint-cache races between HTTP requests in this worker.
                result = self._session.run(source, image_dir/'result', taste,
                                           legacy_folder=old_dir/'result', rgb_trace_folder=rgb_dir/'result')
                return public_result(result)

    def close(self):
        with self._lock:
            self._session = None
