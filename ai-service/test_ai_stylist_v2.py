"""Demo RGB -> ResNet18 reference shape -> H&M Top10; no training or API."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys
from uuid import uuid4
import webbrowser

import torch

from experiments.ai_stylist_v1.pipeline import preference_request
from experiments.rgb_bodym_v1.batch import capture_metadata
from experiments.ai_stylist_v2.capture_review import validate_capture_review
from experiments.ai_stylist_v2.classification import HERE, POLICY
from experiments.ai_stylist_v2.pipeline import DEFAULT_OUTPUT, ReferenceStylistSession
from experiments.ai_stylist_v2.report import write_batch_report
from experiments.recommendation_v1.catalog import ROOT, load_json, save_json, sha
from experiments.recommendation_v1.engine import SHAPES
from test_ai_stylist import pick_image, protected_runtime_files


def demo_cases():
    images = sorted((ROOT/'uploads/FashionAI_15_anh_test/images').glob('*.jpg'))
    if len(images) != 15:
        raise ValueError('Expected the existing 15-image synthetic software test set')
    cases = [('synthetic_AI_software_test', p) for p in images]
    cases.extend(('other_RGB_software_test', ROOT/'uploads'/name) for name in
                 ('body.jpg', 'body_test_01.jpg', 'test.jpg', 'test02.jpg', 'ao.jpg', 'ao1.png'))
    cases.extend(('pose_input_software_test', ROOT/'uploads/pose_test_inputs'/name) for name in
                 ('no_person.png', 'bus.jpg', 'single_person.jpg', 'upper_body.jpg'))
    if any(not p.is_file() for _, p in cases):
        raise ValueError('Some local demo inputs are missing; use an explicit image path instead')
    return cases


def shape_controls(engine, taste):
    return [{'shape': shape, 'result': engine.recommend(dict(taste, body_shape=shape, body_shape_source='predicted',
             body_shape_confidence=.8, reliability_level='medium', body_observability='suitable', top_k=10))}
            for shape in SHAPES]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path, nargs='?')
    parser.add_argument('--pick-image', action='store_true')
    parser.add_argument('--demo', action='store_true', help='15 synthetic + 10 other existing local images')
    parser.add_argument('--preferences', type=Path, help='Optional tastes/filters JSON; no body-shape overrides')
    parser.add_argument('--review', type=Path, help='Optional checksum-bound, reviewed capture observations; never body-shape labels')
    parser.add_argument('--open-report', action='store_true')
    args = parser.parse_args(argv)
    if sum([args.image is not None, args.pick_image, args.demo]) != 1:
        parser.error('Choose one image path, --pick-image or --demo')
    try:
        source = pick_image() if args.pick_image else args.image
        if args.pick_image and source is None:
            print('Đã hủy chọn ảnh; không chạy AI.')
            return 0
        preference_file = args.preferences or (HERE/'preferences.example.json' if args.demo else None)
        taste = preference_request(load_json(preference_file)) if preference_file else {}
        cases = demo_cases() if args.demo else [('RGB_input', source.resolve())]
        if any(p.resolve().is_relative_to(ROOT/'datasets') for _, p in cases):
            raise ValueError('Original datasets/heldouts are not demo inputs')
        captures = capture_metadata(args.review, [p.resolve() for _, p in cases])
        # Pending entries are an annotation template, not evidence for inference.
        captures = {p: validate_capture_review(p, row) for p, row in captures.items()
                    if row.get('review_status') == 'reviewed'}
        torch.set_num_threads(4)
        session = ReferenceStylistSession()
        # Validate tastes before loading YOLO/ResNet or creating output folders.
        session.engine.base.recommend(dict(taste, body_shape='unknown', body_shape_source='unknown', top_k=10))
        folder = DEFAULT_OUTPUT/f'{datetime.now(timezone.utc):%Y%m%dT%H%M%S}_{uuid4().hex[:8]}'
        folder.mkdir(parents=True, exist_ok=False)
        # Existing regression suites create/dispose temporary experiment folders.
        # They are not source files and must never enter a frozen source list.
        protected = {p for p in protected_runtime_files()
                     if not any(part.startswith('_') for part in p.relative_to(ROOT).parts[:-1])}
        protected.add(ROOT/'test_ai_stylist_v2.py')
        protected.update(p for _, p in cases if p.is_file())
        if preference_file:
            protected.add(preference_file.resolve())
        if args.review:
            protected.add(args.review.resolve())
        frozen = {str(p.resolve()): sha(p) for p in sorted(protected)}
        save_json(folder/'run_config.json', {'python': sys.version, 'torch': torch.__version__, 'device': 'cpu',
            'threads': 4, 'policy': POLICY, 'policy_frozen_before_inference': True, 'preferences': taste,
            'frozen_source_hashes': frozen, 'training': False, 'testA_testB_used': False,
            'capture_review': str(args.review.resolve()) if args.review else None,
            'capture_reviews_applied': len(captures), 'capture_reviews_are_shape_ground_truth': False,
            'existing_v1_default_behavior_preserved': True, 'optional_capture_review_propagation_added': True,
            'original_pose_and_silhouette_gates_changed': False,
            'weights_changed': False, 'accuracy_computed': False})
        rows = []
        for i, (group, p) in enumerate(cases, 1):
            target = folder/f'{i:02d}_{p.stem[:48]}'
            print(f'[{i}/{len(cases)}] {p.name}', flush=True)
            result = session.run(p, target, taste, capture_review=captures.get(p.resolve()))
            rows.append({'group': group, 'folder': str(target), 'result': result})
            rec = result['recommendations']
            print(' ', result['predicted_shape'], result['reliability_level'], '| budget:',
                  round(rec['body_shape_policy']['effective_budget'], 6), '| shape items:',
                  rec['shape_influence_summary']['returned_products_with_shape_bonus'], flush=True)
        controls = shape_controls(session.engine, taste) if args.demo else []
        summary = write_batch_report(rows, controls, folder)
        changed = [p for p, h in frozen.items() if not Path(p).is_file() or sha(p) != h]
        save_json(folder/'integrity.json', {'checked_files': len(frozen), 'changed_files': changed,
                                          'protected_inputs_unchanged': not changed})
        if changed:
            raise ValueError('A protected file changed during run: '+str(changed))
    except (OSError, ValueError, RuntimeError, ImportError) as exc:
        parser.exit(1, f'Error: {exc}\n')
    report = folder/'index.html' if args.demo else Path(rows[0]['folder'])/'index.html'
    print('Reference predictions:', summary['reference_predictions'], '| unknown:', summary['unknown'])
    print('Shape recommendations:', summary['reference_shape_recommendation_runs'], '| changed Top10:', summary['runs_with_top10_changed'])
    print('HTML:', report)
    print('JSON:', folder/'results.json')
    if args.open_report:
        webbrowser.open(report.resolve().as_uri())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
