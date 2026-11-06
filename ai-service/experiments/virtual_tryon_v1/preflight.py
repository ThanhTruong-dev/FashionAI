"""Actual environment/input preflight; never fabricates a generated preview."""
import argparse
from datetime import datetime,timezone
import importlib.metadata
import json
from pathlib import Path
import shutil
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))

from app.services.virtual_tryon import readiness,validate_mask
from app.utils.image_utils import load_image


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--person',type=Path)
    parser.add_argument('--garment',type=Path)
    parser.add_argument('--mask',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    output=args.output.resolve()
    if not output.is_relative_to(ROOT/'validation/virtual_tryon_v1'):
        parser.error('Use a new report under validation/virtual_tryon_v1')
    state=readiness()
    import torch
    state.update(created_at=datetime.now(timezone.utc).isoformat(),torch_version=torch.__version__,
                 disk_free_gib=round(shutil.disk_usage(ROOT).free/1024**3,2),
                 generated_image=False,model_downloaded=False,inference_attempted=False,
                 selected_research_candidate='CatVTON SD1.5; explicit garment replacement mask',
                 official_source='https://github.com/Zheng-Chong/CatVTON',
                 quality_metrics={'ssim':None,'lpips':None,'fid':None,'human_ratings':None})
    images=[]
    try:
        if not all((args.person,args.garment,args.mask)):
            state['blockers'].append('person_garment_and_reviewed_mask_inputs_required')
        else:
            for path in (args.person,args.garment,args.mask):
                path=path.resolve()
                if not path.is_relative_to(ROOT):
                    raise ValueError('Inputs must remain inside ai-service')
                images.append(load_image(path))
            state['mask_coverage']=validate_mask(images[0],images[2])
            state['input_sizes']=[list(im.size) for im in images]
    except ValueError as exc:
        state['blockers'].append('invalid_inputs: '+str(exc))
    finally:
        for im in images:
            im.close()
    state['available']=not state['blockers']
    state['status']='blocked' if state['blockers'] else 'configured_unverified'
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x',encoding='utf-8') as stream:
        json.dump(state,stream,ensure_ascii=False,indent=2)
    print(json.dumps(state,ensure_ascii=False,indent=2))
    return 0 if state['available'] else 2


if __name__=='__main__':
    raise SystemExit(main())
