"""Optional isolated offline CatVTON runner; requires reviewed local official assets.

No weights or third-party code are bundled. Uses public CatVTONPipeline API:
https://github.com/Zheng-Chong/CatVTON (CC BY-NC-SA 4.0).
This worker has NOT been validated with real VTO weights on this CPU machine.
"""
import argparse
import json
import os
from pathlib import Path
import sys


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--folder', type=Path, required=True)
    parser.add_argument('--seed', type=int, required=True)
    parser.add_argument('--steps', type=int, required=True)
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[2]
    sys.path.insert(0,str(root))
    from app.services.virtual_tryon import local_path, readiness
    state=readiness(args.config)
    if not state['available']:
        raise RuntimeError('VTO preflight blocked: '+','.join(state['blockers']))
    folder=args.folder.resolve()
    if not folder.is_relative_to(root/'uploads/virtual_tryon') or not folder.name.startswith('_api_'):
        raise ValueError('Worker must use a request-owned temporary directory')
    config=json.loads(args.config.read_text(encoding='utf-8'))
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1',
                      HF_HUB_CACHE=str(local_path(config['hf_cache_dir'])))
    # Dependencies are imported only after offline/cache configuration.
    import torch
    from PIL import Image
    sys.path.insert(0,str(local_path(config['repo_dir'])))
    from model.pipeline import CatVTONPipeline
    dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    pipeline=CatVTONPipeline(base_ckpt=str(local_path(config['base_model_dir'])),
                            attn_ckpt=str(local_path(config['attention_dir'])), attn_ckpt_version='mix',
                            weight_dtype=dtype, device='cuda', skip_safety_check=False, use_tf32=False)
    with Image.open(folder/'person.png') as person, Image.open(folder/'garment.png') as garment, Image.open(folder/'mask.png') as mask:
        generator=torch.Generator(device='cuda').manual_seed(args.seed)
        output=pipeline(image=person.convert('RGB'), condition_image=garment.convert('RGB'), mask=mask.convert('L'),
                        width=768,height=1024,num_inference_steps=args.steps,guidance_scale=2.5,generator=generator)
        if len(output) != 1:
            raise RuntimeError('Unexpected number of generated images')
        output[0].save(folder/'output.png')


if __name__=='__main__':
    main()
