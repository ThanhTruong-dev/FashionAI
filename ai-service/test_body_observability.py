"""Standalone observability research check; no outfit declarations required."""
import argparse
from pathlib import Path

import torch

from experiments.body_observability_v1.runner import run_batch
from experiments.rgb_bodym_v1.batch import discover_images


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path, nargs='?')
    parser.add_argument('--folder', type=Path, action='append', default=[])
    parser.add_argument('--run-rgb-debug', action='store_true', help='Optional ResNet18 debug only when no matching saved prediction exists')
    args = parser.parse_args(argv)
    if bool(args.image) == bool(args.folder):
        parser.error('Choose one image OR one or more --folder inputs')
    torch.set_num_threads(4)
    try:
        images = [args.image] if args.image else discover_images(args.folder)
        summary, output = run_batch(images, run_rgb_debug=args.run_rgb_debug)
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f'Error: {exc}\n')
    print('Observability:', summary['observability_counts'])
    print('Trusted body-shape conclusions:', summary['trusted_shape_conclusions'])
    print('HTML:', output/'index.html')
    print('JSON:', output/'results.json')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
