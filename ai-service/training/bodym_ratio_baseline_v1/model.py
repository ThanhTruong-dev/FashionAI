"""MobileNetV3-Small ImageNet initialization with two log-ratio regression outputs."""
import hashlib
import json
from pathlib import Path
import urllib.request
import torch
from torch import nn
from torchvision.models import mobilenet_v3_small,MobileNet_V3_Small_Weights

HERE=Path(__file__).resolve().parent
ASSETS=HERE/'assets'


def pretrained_path():
    weights=MobileNet_V3_Small_Weights.IMAGENET1K_V1
    return ASSETS/weights.url.rsplit('/',1)[-1]


def acquire_pretrained():
    url=MobileNet_V3_Small_Weights.IMAGENET1K_V1.url
    if url!='https://download.pytorch.org/models/mobilenet_v3_small-047dcff4.pth':
        raise ValueError('Unexpected official weights URL; review before download')
    path=pretrained_path()
    ASSETS.mkdir(exist_ok=True)
    if path.exists():
        data=path.read_bytes()
    else:
        with urllib.request.urlopen(url,timeout=60) as response:
            if response.status!=200 or response.url!=url:raise ValueError('Unexpected weights response')
            data=response.read(15*1024**2+1)
            if len(data)>15*1024**2 or len(data)!=int(response.headers['Content-Length']):raise ValueError('Unexpected weights length')
        sha=hashlib.sha256(data).hexdigest()
        if not sha.startswith('047dcff4'):raise ValueError('Official weights SHA256 prefix mismatch')
        with path.open('xb') as stream:stream.write(data)
    sha=hashlib.sha256(data).hexdigest()
    if not sha.startswith('047dcff4'):raise ValueError('Weights checksum mismatch')
    metadata={'url':url,'bytes':len(data),'sha256':sha,'hash_prefix_verified':'047dcff4',
              'use':'ImageNet initialization only, not a FashionAI trained checkpoint'}
    meta_path=ASSETS/'imagenet_weights_source.json'
    if not meta_path.exists():
        with meta_path.open('x',encoding='utf-8') as stream:json.dump(metadata,stream,indent=2)
    print(json.dumps(metadata,indent=2))
    return path


def build_regressor():
    path=pretrained_path()
    if not path.exists():raise FileNotFoundError('Run model.py --download once for official pretrained weights')
    if not hashlib.sha256(path.read_bytes()).hexdigest().startswith('047dcff4'):
        raise ValueError('ImageNet checkpoint integrity failed')
    model=mobilenet_v3_small(weights=None)
    model.load_state_dict(torch.load(path,map_location='cpu',weights_only=True),strict=True)
    inputs=model.classifier[0].in_features
    model.classifier=nn.Sequential(nn.Linear(inputs,128),nn.Hardswish(),nn.Dropout(.1),nn.Linear(128,2))
    model.regression_targets=('log(waist/hip)','log(chest/hip)')
    return model


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--download',action='store_true')
    args=parser.parse_args()
    if not args.download:parser.error('Use --download to acquire only the official ImageNet initialization')
    acquire_pretrained()
