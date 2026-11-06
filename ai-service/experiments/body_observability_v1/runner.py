"""Fresh YOLO observations; optional RGB scores remain debug data only."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import numpy as np
from PIL import Image

from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from app.services.pose_detector import SERVICE_ROOT
from app.utils.image_utils import draw_pose, load_image
from experiments.body_observability_v1.checker import HERE, POLICY, analyze_observability, publication
from experiments.body_observability_v1.report import write_report
from experiments.rgb_bodym_v1.batch import discover_images
from experiments.rgb_bodym_v1.debug import annotate
from experiments.rgb_bodym_v1.pipeline import digest, read_json, save_segmentation_overlay, write_json
from experiments.rgb_shape_flexible_v1.pipeline import RGBShapePredictor, valid_unique_mask
from experiments.rgb_shape_flexible_v1.policy import decide_shape

DEFAULT_OUTPUT = SERVICE_ROOT/'uploads/body_observability_v1'


def saved_debug_index():
    """Debug provenance only. Scores never enter analyze_observability()."""
    index = {}
    identity = read_json(SERVICE_ROOT/'models/body_shape_baseline/resnet18_v1/model_selection.json')['checkpoint_sha256']
    for path in sorted((SERVICE_ROOT/'uploads/rgb_shape_flexible_v1').glob('*/results.json')):
        for r in read_json(path):
            pred = r.get('rgb_prediction')
            if pred and pred.get('model', {}).get('sha256') == identity:
                index[(r['source'], r.get('source_sha256'))] = {
                    'prediction': pred, 'previous_final': r['final'], 'source_results_json': str(path),
                    'source_results_sha256': digest(path), 'role': 'DEBUG_ONLY_not_checker_input'}
    return index


def run_batch(images, *, analyzer=None, run_rgb_debug=False, output_root=DEFAULT_OUTPUT):
    base = Path(output_root).resolve()
    if not any(base.is_relative_to(p.resolve()) for p in (DEFAULT_OUTPUT, HERE)):
        raise ValueError('Outputs must stay in this separate experiment or uploads/body_observability_v1')
    sources = sorted({Path(p).resolve() for p in images})
    if not sources or any(p.is_relative_to(SERVICE_ROOT/'datasets') for p in sources):
        raise ValueError('Use RGB inputs outside original datasets and heldouts')
    folder = base/f'{datetime.now(timezone.utc):%Y%m%dT%H%M%S}_{uuid4().hex[:8]}'
    folder.mkdir(parents=True, exist_ok=False)
    engine_paths = [
        HERE/'rules.json', HERE/'checker.py', HERE/'runner.py', HERE/'report.py',
        SERVICE_ROOT/'app/services/body_measurement.py', SERVICE_ROOT/'app/services/pose_detector.py',
        SERVICE_ROOT/'app/services/person_segmenter.py', SERVICE_ROOT/'app/utils/image_utils.py',
        SERVICE_ROOT/'app/utils/validators.py', SERVICE_ROOT/'experiments/rgb_shape_flexible_v1/policy.py',
        SERVICE_ROOT/'experiments/rgb_shape_flexible_v1/rules.json',
        SERVICE_ROOT/'experiments/rgb_shape_flexible_v1/pipeline.py',
        SERVICE_ROOT/'experiments/rgb_arm_separation_v1/evidence.py',
        SERVICE_ROOT/'experiments/rgb_arm_separation_v1/rules.json',
        SERVICE_ROOT/'weights/yolov8n-pose.pt', SERVICE_ROOT/'weights/yolov8n-seg.pt',
        SERVICE_ROOT/'models/body_shape_baseline/resnet18_v1/best.pt',
        SERVICE_ROOT/'models/bodym_ratio_baseline/mobilenetv3_small_v1/best.pt',
    ]
    frozen = {str(p.relative_to(SERVICE_ROOT)): digest(p) for p in engine_paths+sources if p.is_relative_to(SERVICE_ROOT)}
    write_json(folder/'run_config.json', {'policy': POLICY, 'engine_and_input_hashes_before': frozen,
                                        'numeric_threshold_selection': 'existing rules; no test15 tuning',
                                        'device': 'cpu', 'fresh_yolo': True, 'run_rgb_debug': run_rgb_debug,
                                        'mobile_net_invoked': False, 'training': False, 'testA_testB_used': False})
    analyzer = analyzer if analyzer is not None else BodyOutlineAnalyzer()
    debug_index, rgb_model = saved_debug_index(), None
    records = []
    for i, source in enumerate(sources, 1):
        print(f'[{i}/{len(sources)}] {source.name}', flush=True)
        rgb = load_image(source)
        target = folder/f'{i:02d}_{source.stem[:55]}'
        target.mkdir(exist_ok=False)
        pose = analyzer.pose_detector.analyze(rgb)
        seg = analyzer.segmenter.segment(rgb)
        # Crucially, neither predictions nor file names/manifest scenarios enter the checker.
        check = analyze_observability(rgb, pose, seg)
        debug = debug_index.get((str(source), digest(source)))
        if debug is None and run_rgb_debug and check['rgb_minimum_quality']['eligible']:
            if rgb_model is None:
                rgb_model = RGBShapePredictor()
            pred = rgb_model.predict(rgb, target)
            debug = {'prediction': pred, 'previous_final': decide_shape(check['rgb_minimum_quality'], pred),
                     'role': 'DEBUG_ONLY_not_checker_input', 'fresh_inference': True}
        shape = publication(check, debug)
        mask = valid_unique_mask(seg, rgb)
        rgb.save(target/'rgb.png')
        draw_pose(rgb, pose).save(target/'pose.png')
        save_segmentation_overlay(rgb, mask, target/'segmentation.png')
        if mask is not None:
            Image.fromarray(mask.astype(np.uint8)*255).save(target/'person_mask.png')
        # Reuse the existing band/keypoint renderer; preview pixels are never model input.
        events = [dict(e, relationship='central_run_overlap', arm_x_center=e['arm_x'])
                  for band in check['regions'].values() for e in band.get('arm_events', []) if e['background_gap_px'] == 0]
        marked = annotate(rgb, {'pose': pose, 'analysis_regions': check['regions']}, {'events': events})
        marked.save(target/'observability_debug.png')
        if mask is not None:
            annotate(Image.fromarray(mask.astype(np.uint8)*255).convert('RGB'),
                     {'pose': pose, 'analysis_regions': check['regions']}, {'events': events}).save(target/'mask_debug.png')
        record = {'source': str(source), 'source_sha256': digest(source), 'output_folder': str(target),
                  'check': check, 'shape_result': shape, 'debug_rgb': debug,
                  'pose': pose, 'segmentation': {k: v for k, v in seg.items() if k != 'instances'},
                  'segmentation_instances': [{k: v for k, v in p.items() if k != 'mask'} for p in seg['instances']],
                  'mobilenet_invoked': False, 'old_ratio_pipeline_changed': False}
        write_json(target/'result.json', record)
        records.append(record)
    summary = write_report(records, folder)
    changed = [p for p, checksum in frozen.items() if digest(SERVICE_ROOT/p) != checksum]
    write_json(folder/'integrity.json', {'protected_files_checked': len(frozen), 'changed_files': changed,
                                        'training': False, 'ratio_admission_overridden': False})
    if changed:
        raise ValueError('An engine/input file changed during the run: '+str(changed))
    return summary, folder
