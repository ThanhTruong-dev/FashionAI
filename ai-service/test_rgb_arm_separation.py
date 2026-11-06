"""Separate research trial; never overwrites or weakens the existing RGB pipeline."""
import argparse
from pathlib import Path
import torch
from experiments.rgb_arm_separation_v1.pipeline import run_experiment


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image',type=Path)
    parser.add_argument('--view',choices=['unknown','front','side','back'],default='unknown')
    parser.add_argument('--clothing',choices=['unknown','fitted','loose'],default='unknown')
    args=parser.parse_args(argv);torch.set_num_threads(4)
    try:result,folder=run_experiment(args.image,view=args.view,clothing=args.clothing)
    except (ValueError,OSError,RuntimeError) as exc:parser.exit(1,f'Error: {exc}\n')
    print('Status: '+result['status'])
    info=result['quality'].get('arm_separation_experiment',{})
    print('Arm processing: '+str(info.get('status')))
    print('Changed mask pixels: '+str(info.get('committed_changed_pixels',0)))
    for r in result['reasons']:print('Reason: '+r['code'])
    print('Ratios: '+str(result['ratios']))
    print('HTML: '+str(folder/'inspection.html'))
    print('JSON: '+str(folder/'experiment.json'))
    return 0 if result['mobilenet_invoked'] else 2


if __name__=='__main__':raise SystemExit(main())
