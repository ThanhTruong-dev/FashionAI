"""Batch RGB diagnostic CLI. Uses the existing single-image pipeline unchanged."""
import argparse
import json
from pathlib import Path
import torch
from experiments.rgb_bodym_v1.batch import run_batch, DEFAULT_BATCH_OUTPUT


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folders',type=Path,nargs='+',help='One or more RGB folders; nonrecursive')
    parser.add_argument('--review-file',type=Path,help='Per-image reviewed view/clothing with matching SHA256')
    parser.add_argument('--reuse-previous',action='store_true',help='Reuse only matching historical rejections')
    parser.add_argument('--output-dir',type=Path,default=DEFAULT_BATCH_OUTPUT)
    args=parser.parse_args(argv);torch.set_num_threads(4)
    try:
        stats,out=run_batch(args.folders,output_root=args.output_dir,review_file=args.review_file,reuse_previous=args.reuse_previous)
    except (ValueError,OSError,RuntimeError) as exc:
        parser.exit(1,f'Error: {exc}\n')
    print(json.dumps(stats,ensure_ascii=False,indent=2))
    print('HTML: '+str(out/'inspection.html'))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
