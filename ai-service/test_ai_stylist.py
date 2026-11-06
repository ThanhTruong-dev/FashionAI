"""Local image -> existing RGB pipeline -> H&M recommendations; no API or training."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys
import webbrowser

import torch

from experiments.ai_stylist_v1.pipeline import HERE, StylistSession, new_run, preference_request
from experiments.ai_stylist_v1.report import write_batch_report
from experiments.recommendation_v1.catalog import ROOT, load_json, save_json, sha


def pick_image():
    # Optional built-in native chooser: no web service, installation or GUI opened
    # unless explicitly selected. Cancel leaves no output folder behind.
    import tkinter as tk
    from tkinter import filedialog
    window = tk.Tk()
    window.withdraw()
    try:
        name = filedialog.askopenfilename(title='FashionAI — Chọn ảnh RGB toàn thân',
                                         filetypes=[('Ảnh RGB', '*.jpg *.jpeg *.png *.webp'), ('Tất cả', '*.*')])
    finally:
        window.destroy()
    return Path(name).resolve() if name else None


def smoke_cases():
    taste = load_json(HERE/'preferences.example.json')
    return [
        ('whole_body_preferences', ROOT/'uploads/body.jpg', taste),
        ('ambiguous_prediction', ROOT/'uploads/body_test_01.jpg', taste),
        ('no_person', ROOT/'uploads/pose_test_inputs/no_person.png', taste),
        ('multiple_people', ROOT/'uploads/pose_test_inputs/bus.jpg', taste),
        ('no_preferences', ROOT/'uploads/body.jpg', {}),
        ('technical_suitable_AI_image', ROOT/'uploads/FashionAI_15_anh_test/images/02_tay_hoi_dang.jpg', taste),
    ]


def protected_runtime_files():
    files = [p for base in ('app', 'training', 'experiments') for p in (ROOT/base).rglob('*')
             if p.is_file() and p.suffix in {'.py', '.json'} and '__pycache__' not in p.parts
             and 'protected_inputs_before.json' != p.name and not p.name.endswith('_before.json')]
    files.extend(ROOT/p for p in [
        'test_ai_stylist.py', 'models/products.csv', 'models/product_emb.npy',
        'models/body_shape_baseline/resnet18_v1/best.pt',
        'models/bodym_ratio_baseline/mobilenetv3_small_v1/best.pt',
        'weights/yolov8n-pose.pt', 'weights/yolov8n-seg.pt'])
    return sorted(set(files))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path, nargs='?', help='JPEG/PNG/WEBP whole-body RGB path')
    parser.add_argument('--preferences', type=Path, help='Taste-only JSON; optional')
    parser.add_argument('--pick-image', action='store_true', help='Select input using a local file dialog')
    parser.add_argument('--smoke', action='store_true', help='Six existing local input scenarios; no accuracy claims')
    parser.add_argument('--open-report', action='store_true', help='Open completed HTML in default browser')
    args = parser.parse_args(argv)
    if sum([args.image is not None, args.pick_image, args.smoke]) != 1:
        parser.error('Choose exactly one: image path, --pick-image, or --smoke')
    if args.smoke and args.preferences:
        parser.error('--smoke uses its own per-case tastes; do not add --preferences')
    try:
        image = pick_image() if args.pick_image else args.image
        if args.pick_image and image is None:
            print('Đã hủy chọn ảnh; không chạy AI.')
            return 0
        taste = preference_request(load_json(args.preferences)) if args.preferences else {}
        cases = smoke_cases() if args.smoke else [('image', image.resolve(), taste)]
        if args.smoke and any(not p.is_file() for _, p, _ in cases):
            raise ValueError('Smoke inputs missing; use a single explicit RGB path instead')
        if any(p.is_relative_to(ROOT/'datasets') for _, p, _ in cases):
            raise ValueError('Original datasets and heldouts are excluded; choose RGB uploads')
        torch.set_num_threads(4)
        folder = new_run()
        frozen = {str(p): sha(p) for p in protected_runtime_files()}
        if args.preferences:
            frozen[str(args.preferences.resolve())] = sha(args.preferences)
        for _, p, _ in cases:
            if p.is_file():
                frozen[str(p)] = sha(p)
        save_json(folder/'run_config.json', {
            'created_at_utc': datetime.now(timezone.utc).isoformat(),
            'python': sys.version, 'torch': torch.__version__, 'device': 'cpu', 'threads': 4,
            'cases': [{'name': n, 'source': str(p), 'tastes': t} for n, p, t in cases],
            'frozen_inputs_and_sources': frozen, 'training': False, 'testA_testB_used': False,
            'shape_handoff': 'only trusted published shape; current prototypes -> unknown preferences fallback',
            'user_shape_override': False, 'legacy_pipeline_modified': False,
        })
        session = StylistSession()
        rows = []
        for i, (name, p, t) in enumerate(cases, 1):
            print(f'[{i}/{len(cases)}] {name}: {p.name}', flush=True)
            target = folder/f'{i:02d}_{name}'
            result = session.run(p, target, t)
            rows.append({'name': name, 'folder': str(target), 'result': result})
            print('  image:', result['image_processing']['status'], '| recommendations:',
                  result['recommendations']['returned_count'], '| mode:', result['recommendation_handoff']['mode'], flush=True)
        summary = write_batch_report(rows, folder)
        changed = [p for p, digest in frozen.items() if not Path(p).is_file() or sha(p) != digest]
        save_json(folder/'integrity.json', {'changed_protected_files': changed, 'checked_files': len(frozen),
                                          'inputs_models_and_old_pipelines_unchanged': not changed})
        if changed:
            raise ValueError('Protected files changed during run: '+str(changed))
    except (ValueError, OSError, RuntimeError, ImportError) as exc:
        parser.exit(1, f'Error: {exc}\n')
    print('RGB processed:', summary['rgb_processed'], '| recommendations:', summary['recommendations'])
    report = folder/'index.html' if args.smoke else Path(rows[0]['folder'])/'index.html'
    print('HTML:', report)
    print('JSON:', folder/'results.json')
    if args.open_report:
        webbrowser.open(report.resolve().as_uri())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
