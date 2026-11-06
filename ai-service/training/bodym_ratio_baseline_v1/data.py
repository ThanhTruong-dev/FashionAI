"""Image-only BodyM dataloader; measurements are targets, never model inputs."""
import json
import hashlib
import math
from pathlib import Path
import random
import numpy as np
from PIL import Image
import torch
from torch.utils.data import Dataset

BASE=Path(__file__).resolve().parents[2]
ROLES={'fit','validation','calibration'}


def read_rows(path):
    with Path(path).open(encoding='utf-8') as stream:return [json.loads(line) for line in stream]


def letterbox_tensor(path,*,flip=False,size=256):
    with Image.open(path) as source:
        source=source.convert('L')
        if flip:source=source.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        scale=size/max(source.size)
        resized=source.resize((round(source.width*scale),round(source.height*scale)),Image.Resampling.NEAREST)
        canvas=Image.new('L',(size,size),0)
        canvas.paste(resized,((size-resized.width)//2,(size-resized.height)//2))
        x=torch.from_numpy(np.array(canvas,dtype=np.float32)/255).unsqueeze(0).repeat(3,1,1)
    return (x-torch.tensor([.485,.456,.406])[:,None,None])/torch.tensor([.229,.224,.225])[:,None,None]


def fit_target_scaler(rows):
    fit=[r['targets_log'] for r in rows if r['split_role']=='fit' and r['filter_pass']]
    if not fit:raise ValueError('No fit subjects')
    values=np.asarray(fit,dtype=np.float64)
    return {'mean':values.mean(axis=0).tolist(),'std':values.std(axis=0,ddof=1).clip(1e-8).tolist(),
            'fitted_role':'fit','subject_count':len(fit),'targets':['log(waist/hip)','log(chest/hip)'],
            'metadata_model_inputs':[]}


class BodyMRatioDataset(Dataset):
    def __init__(self,manifest,role,*,scaler=None,augment=False,for_smoke=False,release=None):
        if role not in ROLES:raise ValueError('Only fit/validation/calibration from source train are allowed')
        if augment and role!='fit':raise ValueError('Augmentation is permitted only for fit')
        if not for_smoke:
            if release is None or not release.get('cohort_quality_review_sufficient_for_baseline',False):
                raise ValueError('Full training loader needs cohort-level QC release; do not require individual review of all images')
            if hashlib.sha256(Path(manifest).read_bytes()).hexdigest()!=release.get('manifest_sha256'):
                raise ValueError('QC release does not match this manifest')
        all_rows=read_rows(manifest)
        ids=[r['subject_id'] for r in all_rows]
        if len(ids)!=len(set(ids)):raise ValueError('Subject appears more than once in candidate manifest')
        self.rows=[r for r in all_rows if r['split_role']==role and r['filter_pass']]
        self.scaler=scaler
        self.augment=augment
        for row in self.rows:
            if row['source_split']!='train' or row['source_variant']!='mask' or row['hard_holds']:
                raise ValueError('Heldout or unresolved subject passed to dataloader')
            path=(BASE/row['image_path']).resolve()
            if not path.is_relative_to(BASE/'datasets/bodym_full_v1/images/train/mask'):
                raise ValueError('Image path outside selected source train variant')
            if row.get('metadata_model_inputs'):raise ValueError('Tabular metadata must not enter the model')

    def __len__(self):return len(self.rows)

    def __getitem__(self,index):
        row=self.rows[index]
        image=letterbox_tensor(BASE/row['image_path'],flip=self.augment and random.random()<.5)
        raw=torch.tensor(row['targets_log'],dtype=torch.float32)
        if not bool(torch.isfinite(raw).all()):raise ValueError('Invalid target ratio')
        target=(raw-torch.tensor(self.scaler['mean']))/torch.tensor(self.scaler['std']) if self.scaler else raw
        return {'image':image,'target':target,'target_log':raw,'subject_key':row['subject_key']}
