"""Run separate experimental RGB classification + optional BodyM ratios; never train."""
import argparse
from pathlib import Path

import torch

from app.services.body_outline_analyzer import BodyOutlineAnalyzer
from experiments.rgb_bodym_v1.batch import capture_metadata, discover_images
from experiments.rgb_bodym_v1.pipeline import BodyMRatioPredictor, digest, write_json
from experiments.rgb_shape_flexible_v1.pipeline import DEFAULT_OUTPUT, RGBShapePredictor, new_run, run_image
from experiments.rgb_shape_flexible_v1.policy import RULES
from experiments.rgb_shape_flexible_v1.report import write_report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path, nargs='?')
    parser.add_argument('--folder', type=Path, action='append', default=[], help='Non-recursive; repeat for multiple folders')
    parser.add_argument('--review', type=Path, help='Existing checksum-bound capture observations JSON')
    parser.add_argument('--view', choices=['unknown', 'front', 'side', 'back'], default='unknown')
    parser.add_argument('--clothing', choices=['unknown', 'fitted', 'loose'], default='unknown')
    parser.add_argument('--occlusion', choices=['unknown', 'none_or_minor', 'severe'], default='unknown')
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    if bool(args.image) == bool(args.folder):
        parser.error('Choose one image OR one or more --folder arguments')
    torch.set_num_threads(4)
    try:
        images = [args.image.resolve()] if args.image else discover_images(args.folder)
        if not images:
            raise ValueError('No supported images found')
        captures = capture_metadata(args.review, images)
        for entry in captures.values():
            if entry.get('occlusion', 'unknown') not in {'unknown', 'none_or_minor', 'severe'}:
                raise ValueError('Invalid occlusion observation')
            if entry.get('occlusion', 'unknown') != 'unknown' and (entry.get('review_status') != 'reviewed' or not entry.get('reviewer', '').strip()):
                raise ValueError('Occlusion observation needs reviewed status and a named reviewer')
        if args.folder and (args.view != 'unknown' or args.clothing != 'unknown' or args.occlusion != 'unknown'):
            raise ValueError('For a batch use per-image --review observations; do not declare every image fitted/front')
        root = new_run(args.output)
        from app.services.pose_detector import SERVICE_ROOT
        engine_files = [
            'test_rgb_shape_flexible.py', 'experiments/rgb_shape_flexible_v1/pipeline.py',
            'experiments/rgb_shape_flexible_v1/policy.py', 'experiments/rgb_shape_flexible_v1/report.py',
            'experiments/rgb_shape_flexible_v1/rules.json', 'training/body_shape_baseline/pipeline.py',
            'experiments/rgb_bodym_v1/pipeline.py', 'app/services/body_measurement.py',
            'app/services/pose_detector.py', 'app/services/person_segmenter.py',
            'training/bodym_ratio_baseline_v1/data.py',
            'models/body_shape_baseline/resnet18_v1/best.pt',
            'models/bodym_ratio_baseline/mobilenetv3_small_v1/best.pt',
            'weights/yolov8n-pose.pt', 'weights/yolov8n-seg.pt',
        ]
        frozen = {name: digest(SERVICE_ROOT/name) for name in engine_files}
        write_json(root/'run_config.json', {'rules': RULES, 'device': 'cpu', 'threads': 4,
                                           'inputs': [str(p) for p in images],
                                           'review_sha256': digest(args.review) if args.review else None,
                                           'engine_and_weight_hashes': frozen, 'training': False,
                                           'score_fusion': False, 'testA_testB_used': False})
        analyzer = BodyOutlineAnalyzer()
        rgb_model, ratio_model = None, None

        def rgb_factory():
            nonlocal rgb_model
            if rgb_model is None:
                rgb_model = RGBShapePredictor()
            return rgb_model

        def ratio_factory():
            nonlocal ratio_model
            if ratio_model is None:
                ratio_model = BodyMRatioPredictor()
            return ratio_model

        rows = []
        for i, path in enumerate(images, 1):
            observation = captures.get(path, {})
            print(f'[{i}/{len(images)}] {path.name}', flush=True)
            try:
                # Decode errors are per input. Model/inference errors stop the run, not silently suppressed.
                from app.utils.image_utils import load_image
                load_image(path)
            except (ValueError, OSError) as exc:
                rows.append({'source': str(path), 'source_sha256': digest(path) if path.is_file() else None,
                             'rgb_invoked': False, 'final': {'status': 'input_error', 'label': 'unknown', 'reasons': [str(exc)]}})
                continue
            result = run_image(path, root/f'{i:03d}_{path.stem[:50]}', analyzer=analyzer,
                               rgb_factory=rgb_factory, ratio_factory=ratio_factory,
                               view=observation.get('view', args.view), clothing=observation.get('clothing', args.clothing),
                               occlusion=observation.get('occlusion', args.occlusion))
            if observation:
                write_json(Path(result['output_folder'])/'capture_review.json', observation)
            rows.append(result)
        summary = write_report(rows, root)
        if any(digest(SERVICE_ROOT/name) != checksum for name, checksum in frozen.items()):
            raise ValueError('An inference source or model changed during this run')
        write_json(root/'integrity.json', {'engine_and_weights_unchanged_during_run': True, 'checked_files': len(frozen)})
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f'Error: {exc}\n')
    print('RGB processed:', summary['rgb_processed'])
    print('Additional RGB vs old ratio rejection:', summary['additional_rgb_processed_when_old_ratio_rejected'])
    print('Final statuses:', summary['final_status_counts'])
    print('MobileNetV3 processed:', summary['mobilenet_processed'])
    print('HTML:', root/'index.html')
    print('JSON:', root/'results.json')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
