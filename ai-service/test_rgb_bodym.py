"""Standalone RGB-to-BodyM experiment; no training, API or shape classification."""
import argparse
from pathlib import Path
import torch

from experiments.rgb_bodym_v1.pipeline import run_pipeline, DEFAULT_OUTPUT


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image',type=Path)
    parser.add_argument('--view',choices=['unknown','front','side','back'],default='unknown',
                        help='Operator declaration only; unknown/non-front blocks predictions')
    parser.add_argument('--clothing',choices=['unknown','fitted','loose'],default='unknown',
                        help='Operator declaration only; unknown/loose blocks predictions')
    parser.add_argument('--output-dir',type=Path,default=DEFAULT_OUTPUT)
    args=parser.parse_args(argv)
    torch.set_num_threads(4)
    try:
        result,folder=run_pipeline(args.image,output_root=args.output_dir,view=args.view,clothing=args.clothing)
    except (ValueError,OSError,RuntimeError) as exc:
        parser.exit(1,f'Error: {exc}\n')
    print(f'Status: {result["status"]}')
    print(f'Silhouette created: {result["silhouette_created"]}; MobileNet invoked: {result["mobilenet_invoked"]}')
    for reason in result['reasons']:
        print(f'Reason: {reason["code"]} - {reason["message"]}')
    for warning in result['warnings']:
        print(f'Warning: {warning["code"]} - {warning["message"]}')
    if result['ratios']:
        for name,value in result['ratios'].items():
            print(f'{name}: {value:.6f} (experimental; RGB accuracy unknown)')
        if result['intervals']:
            print('Intervals are BodyM source references only; RGB coverage unknown.')
    print(f'Output: {folder}')
    print(f'JSON: {folder/"result.json"}')
    return 0 if result['mobilenet_invoked'] else 2


if __name__=='__main__':
    raise SystemExit(main())
