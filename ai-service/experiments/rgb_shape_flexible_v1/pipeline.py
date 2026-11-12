"""Separate RGB classification and optional silhouette regression experiment.

Unmodified local models; no training, downloads, score fusion or ratio-to-label.
"""
from datetime import datetime, timezone
from pathlib import Path
import shutil
from types import SimpleNamespace
from uuid import uuid4

import numpy as np
import torch

from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from app.services.pose_detector import SERVICE_ROOT
from app.utils.image_utils import draw_pose, load_image
from experiments.rgb_bodym_v1.pipeline import (
    BodyMRatioPredictor, digest, prepare_silhouette, read_json, save_segmentation_overlay, write_json,
)
from experiments.rgb_shape_flexible_v1.policy import RULES, assess_rgb, decide_shape
from training.body_shape_baseline.pipeline import CLASSES, Letterbox, image_transform, restore_model

HERE = Path(__file__).resolve().parent
DEFAULT_OUTPUT = SERVICE_ROOT/'uploads/rgb_shape_flexible_v1'
RGB_MODEL = SERVICE_ROOT/'models/body_shape_baseline/resnet18_v1'
LIMITATIONS = [
    'ResNet18 học nhãn tham khảo chưa xác minh bằng số đo; có dấu hiệu overfitting và lệch theo quần áo/nền.',
    'Softmax chưa hiệu chỉnh; điểm cao và nhãn ứng viên không chứng minh dáng người thật.',
    'Bộ lọc RGB và ngưỡng unknown là giả thuyết kỹ thuật, chưa được kiểm chứng cho mọi tư thế/che khuất.',
    'YOLO Pose không thể tự xác nhận mọi trường hợp che khuất hoặc quần áo rộng; cần xem ảnh khi nghi ngờ.',
    'MobileNetV3 học silhouette BodyM; sai số và độ phủ khoảng dự đoán trên RGB chưa được xác thực.',
    'Hai nhánh độc lập: không cộng điểm, không suy 5 dáng từ hai tỷ lệ, không tự sửa đường viền bị che.',
    'Không có số đo/nhãn thật cho bộ RGB thử này; không tính MAE hoặc độ chính xác.',
]


class RGBShapePredictor:
    def __init__(self, model_dir=RGB_MODEL):
        root = Path(model_dir).resolve()
        checkpoint = root/'best.pt'
        if digest(checkpoint) != read_json(root/'model_selection.json')['checkpoint_sha256']:
            raise ValueError('ResNet18 checkpoint differs from sealed model')
        self.model, data = restore_model(checkpoint, 'cpu')
        mapping = read_json(root/'label_mapping.json')
        saved_config = read_json(root/'config.json')
        # The run appended benchmark device/batch/thread choices after saving best.pt.
        # These do not define inference; all training/preprocessing fields must match.
        runtime_only = {'selected_device', 'batch_size', 'threads'}
        if (mapping['classes'] != list(CLASSES) or mapping['class_to_idx'] != data['class_to_idx']
                or {k: v for k, v in data['config'].items() if k not in runtime_only}
                != {k: v for k, v in saved_config.items() if k not in runtime_only}):
            raise ValueError('ResNet18 label mapping or preprocessing config mismatch')
        self.model.eval().requires_grad_(False)
        self.config = data['config']
        self.transform = image_transform(self.config, training=False)
        self.metadata = {'checkpoint': str(checkpoint), 'sha256': digest(checkpoint), 'device': 'cpu',
                         'classes': list(CLASSES), 'input': 'whole EXIF-corrected RGB, no person crop',
                         'preprocessing': {k: self.config[k] for k in ('image_size', 'padding_rgb', 'mean', 'std')},
                         'transform': 'training.body_shape_baseline.pipeline.image_transform(training=False)',
                         'reference_labels_only': True, 'rgb_pose_robustness_validated': False,
                         'confidence_calibrated': False}

    @torch.inference_mode()
    def predict(self, image, output, person_box=None):
        image_to_feed = image
        if person_box is not None and len(person_box) == 4:
            x1, y1, x2, y2 = person_box
            if np.isfinite([x1, y1, x2, y2]).all() and x2 > x1 and y2 > y1:
                w, h = image.size
                bw, bh = x2 - x1, y2 - y1
                # Safe margin: 4% horizontal, 2% vertical (preserves full body contour and limb boundaries)
                mx = 0.04 * bw
                my = 0.02 * bh
                cx1 = max(0, int(x1 - mx))
                cy1 = max(0, int(y1 - my))
                cx2 = min(w, int(x2 + mx))
                cy2 = min(h, int(y2 + my))
                if cx2 > cx1 and cy2 > cy1:
                    image_to_feed = image.crop((cx1, cy1, cx2, cy2))
        tensor = self.transform(image_to_feed)
        logits = self.model(tensor.unsqueeze(0))[0]
        if logits.shape != (5,) or not torch.isfinite(logits).all():
            raise ValueError('Invalid ResNet18 output')
        scores = logits.softmax(dim=0).cpu().tolist()
        Letterbox(self.config['image_size'], self.config['padding_rgb'])(image_to_feed).save(output/'rgb_resnet_input.png')
        return {'scores': dict(zip(CLASSES, scores)), 'logits': logits.cpu().tolist(), 'model': self.metadata,
                'score_meaning': 'uncalibrated softmax over reference labels, not probability of true anatomy'}


def valid_unique_mask(segmentation, image):
    instances = segmentation.get('instances', [])
    if len(instances) != 1 or instances[0].get('mask') is None:
        return None
    a = np.asarray(instances[0]['mask'])
    if ((not np.issubdtype(a.dtype, np.number) and a.dtype != bool) or a.shape != (image.height, image.width)
            or not np.isfinite(a).all() or not np.isin(a, [0, 1]).all() or not a.any()):
        return None
    return a.astype(bool)


def validate_output(folder):
    folder = Path(folder).resolve()
    if not folder.is_relative_to(SERVICE_ROOT):
        raise ValueError('Outputs must stay under ai-service')
    if not any(folder.is_relative_to(base.resolve()) for base in (DEFAULT_OUTPUT, HERE)):
        raise ValueError('Use only this experiment folder or uploads/rgb_shape_flexible_v1 for outputs')
    return folder


def run_image(source, folder, *, analyzer=None, rgb_factory=RGBShapePredictor,
              ratio_factory=BodyMRatioPredictor, view='unknown', clothing='unknown', occlusion='unknown'):
    source, folder = Path(source).resolve(), validate_output(folder)
    if source.is_relative_to(SERVICE_ROOT/'datasets'):
        raise ValueError('Use a dedicated RGB input folder; original datasets and heldouts are excluded')
    if folder.exists():
        raise ValueError('Use a new output folder; no overwrite')
    image = load_image(source)
    folder.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(source, folder/('source_original'+source.suffix.lower()))
    image.save(folder/'rgb.png')
    analyzer = analyzer if analyzer is not None else BodyOutlineAnalyzer()
    # One pass through each YOLO model, reused for the legacy comparison and both branches.
    pose = analyzer.pose_detector.analyze(image)
    segmentation = analyzer.segmenter.segment(image)
    quality = assess_rgb(image, pose, segmentation, view=view, clothing=clothing, occlusion=occlusion)
    person_box = None
    if len(pose.get('persons', [])) == 1:
        person_box = pose['persons'][0].get('bbox_xyxy')
    rgb = rgb_factory().predict(image, folder, person_box=person_box) if quality['eligible'] else None
    final = decide_shape(quality, rgb)
    draw_pose(image, pose).save(folder/'pose.png')
    mask = valid_unique_mask(segmentation, image)
    save_segmentation_overlay(image, mask, folder/'segmentation.png')
    # Replay the same detections through the OLD analyzer without changing a gate.
    replay = BodyOutlineAnalyzer(SimpleNamespace(analyze=lambda _: pose),
                                 SimpleNamespace(segment=lambda _: segmentation))
    outline, _ = replay.analyze(image, view=view, clothing=clothing)
    old_eligible = outline['status'] == 'estimated_visible_outline' and not outline['reasons'] and mask is not None
    ratios = {'status': 'skipped', 'prediction': None, 'silhouette_created': False,
              'silhouette_fed_to_model': False, 'preprocessing': None,
              'skip_reasons': [r['code'] for r in outline['reasons']]}
    if mask is not None:
        tensor, preprocessing = prepare_silhouette(mask, image.size, folder)
        ratios.update(silhouette_created=True, preprocessing=preprocessing)
        if old_eligible and quality['eligible'] and occlusion != 'severe':
            ratios.update(status='experimental_ratios', prediction=ratio_factory().predict(tensor),
                          silhouette_fed_to_model=True, skip_reasons=[])
    elif 'segmentation_mask_invalid' not in ratios['skip_reasons']:
        ratios['skip_reasons'].append('no_valid_unique_person_mask')
    if not quality['eligible']:
        ratios['skip_reasons'].append('rgb_input_rejected')
    # Final decision above never sees ratios; a ratio gate cannot block RGB inference.
    report = {'schema_version': 1, 'experiment': RULES['version'], 'source': str(source),
              'source_sha256': digest(source), 'image_size_wh': list(image.size),
              'declarations': {'view': view, 'clothing': clothing, 'occlusion': occlusion,
                               'meaning': 'operator observations, not model-verified facts'},
              'rgb_invoked': rgb is not None, 'rgb_quality': quality, 'rgb_prediction': rgb,
              'final': final, 'ratio_analysis': ratios, 'outline_quality': outline,
              'old_pipeline_comparison': {'same_input_and_detections': True, 'same_declarations': True,
                                          'would_run_mobilenet': bool(old_eligible),
                                          'status': 'eligible_for_old_ratio_branch' if old_eligible else 'cannot_estimate',
                                          'reasons': [r['code'] for r in outline['reasons']],
                                          'scope': 'old all-or-nothing ratio gate; old pipeline has no RGB classifier'},
              'rules': RULES, 'limitations': LIMITATIONS, 'testA_testB_used': False,
              'score_fusion': False, 'body_measurements_cm': None, 'output_folder': str(folder)}
    write_json(folder/'result.json', report)
    return report


def new_run(output=DEFAULT_OUTPUT):
    root = validate_output(output)
    result = root/f'{datetime.now(timezone.utc):%Y%m%dT%H%M%S}_{uuid4().hex[:8]}'
    result.mkdir(parents=True, exist_ok=False)
    return result
