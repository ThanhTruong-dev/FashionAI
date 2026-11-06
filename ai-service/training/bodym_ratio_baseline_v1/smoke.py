"""Exactly one CPU optimizer step on a real fit batch; discard model afterwards."""
import json
import random
import time
from pathlib import Path
import numpy as np
import torch
from torch.utils.data import DataLoader
from data import BodyMRatioDataset,fit_target_scaler,read_rows
from model import build_regressor,pretrained_path

HERE=Path(__file__).resolve().parent
OUT=HERE/'preflight_v2'


def save(name,value):
    with (OUT/name).open('x',encoding='utf-8') as stream:json.dump(value,stream,ensure_ascii=False,indent=2,allow_nan=False)


def main(manifest=None,tag=''):
    random.seed(20261021);np.random.seed(20261021);torch.manual_seed(20261021)
    torch.set_num_threads(4)
    manifest=Path(manifest) if manifest else OUT/'filtered_manifest.jsonl'
    rows=read_rows(manifest)
    scaler=fit_target_scaler(rows)
    save(tag+'target_scaler_fit_only.json',scaler)
    dataset=BodyMRatioDataset(manifest,'fit',scaler=scaler,augment=True,for_smoke=True)
    batch=next(iter(DataLoader(dataset,batch_size=4,shuffle=False,num_workers=0)))
    x,y=batch['image'],batch['target']
    assert x.shape==(4,3,256,256) and y.shape==(4,2)
    assert torch.isfinite(x).all() and torch.isfinite(y).all()
    model=build_regressor().to('cpu');model.train()
    optimizer=torch.optim.AdamW(model.parameters(),lr=1e-4,weight_decay=1e-4)
    head_before=model.classifier[-1].weight.detach().clone()
    backbone_before=model.features[0][0].weight.detach().clone()
    started=time.perf_counter()
    optimizer.zero_grad(set_to_none=True)
    prediction=model(x)
    assert prediction.shape==y.shape and torch.isfinite(prediction).all()
    loss=torch.nn.functional.huber_loss(prediction,y,delta=1.)
    loss.backward()
    gradients=[p.grad for p in model.parameters() if p.grad is not None]
    assert gradients and all(torch.isfinite(g).all() for g in gradients)
    assert any(bool((g!=0).any()) for g in gradients)
    backbone_gradient=model.features[0][0].weight.grad
    assert backbone_gradient is not None and torch.isfinite(backbone_gradient).all()
    optimizer.step()
    assert not torch.equal(head_before,model.classifier[-1].weight)
    assert not torch.equal(backbone_before,model.features[0][0].weight)
    result={'passed':True,'device':'cpu','cpu_threads':4,'batch_size':4,'input_shape':list(x.shape),
            'output_shape':list(prediction.shape),'targets':list(model.regression_targets),
            'ImageNet_pretrained_loaded':True,'pretrained_path':str(pretrained_path()),
            'backbone_and_head_gradients_finite':True,'backbone_and_head_updated_in_memory':True,
            'loss_on_smoke_batch_not_validation_metric':float(loss.detach()),
            'forward_backward_optimizer_seconds':round(time.perf_counter()-started,4),
            'fit_subject_pool':len(dataset),'fit_batch_subject_keys':batch['subject_key'],
            'scaler_fitted_on_fit_only':True,'model_input_fields':['image'],
            'height_weight_gender_used_as_model_input':False,'optimizer_steps':1,'full_training_epochs':0,
            'validation_or_calibration_evaluated':False,'trained_checkpoint_saved':False,
            'note':'One code smoke step only; model discarded, no baseline performance measured'}
    result['manifest']=str(manifest)
    save(tag+'smoke_forward_backward.json',result)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',type=Path)
    parser.add_argument('--tag',default='')
    args=parser.parse_args()
    if '/' in args.tag or '\\' in args.tag:parser.error('Tag must be a filename prefix')
    main(args.manifest,args.tag)
