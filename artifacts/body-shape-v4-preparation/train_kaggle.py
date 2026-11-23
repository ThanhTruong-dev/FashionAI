"""ResNet18 GPU training, opt-in only. Default is a CPU/data preflight.

No torch import, model loading, download or training occurs during preflight.
Run directory must be new; existing checkpoints are never overwritten.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import sys
import os

from common import CLASSES, new_dir, read_json, read_jsonl, sha256, write_json
from prepare_splits import coverage, person_key, validate


def preflight(manifest, root, policy):
    rows = read_jsonl(manifest)
    errors = validate(rows, root, True)
    if policy.get('status') != 'approved' or not policy.get('approved_by') or not policy.get('approved_at'):
        errors.append({'reason': 'protocol_policy_not_approved'})
    domain = policy.get('train_domain')
    if domain not in ['silhouette', 'real_clothed']:
        errors.append({'reason': 'invalid_training_domain'})
    if any(r.get('protocol_version') != policy.get('protocol_version') for r in rows):
        errors.append({'reason': 'protocol_version_mismatch'})
    selected = [r for r in rows if r.get('domain') == domain]
    c = coverage(selected)
    minimum = policy.get('minimum_subjects_per_class', {})
    for split in ['train', 'validation', 'test']:
        n = minimum.get(split)
        if not isinstance(n, int) or isinstance(n, bool) or n < 1:
            errors.append({'reason': 'missing_positive_minimum', 'split': split})
            continue
        for label, count in c[split]['subjects_per_class'].items():
            if count < n:
                errors.append({'reason': 'insufficient_independent_subjects', 'split': split,
                               'class': label, 'actual': count, 'required': n})
    return rows, selected, {'ready': not errors, 'errors': errors, 'coverage': c,
                            'training_performed': False}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--manifest', required=True)
    p.add_argument('--data-root', required=True)
    p.add_argument('--policy', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--train', action='store_true', help='Explicit execution; omit for preflight')
    p.add_argument('--imagenet-weights', help='Local torchvision ResNet18 ImageNet state dict; no network')
    p.add_argument('--epochs', type=int, default=30)
    p.add_argument('--batch-size', type=int, default=32)
    p.add_argument('--seed', type=int, default=20261107)
    args = p.parse_args()
    policy = read_json(args.policy)
    _, rows, report = preflight(args.manifest, args.data_root, policy)
    out = new_dir(args.output)
    write_json(out/'preflight.json', report)
    if not report['ready']:
        print('BLOCKED: data/protocol gates failed. See', out/'preflight.json')
        return 2
    if not args.train:
        print('Preflight passed. Training was not requested or performed.')
        return 0
    if not args.imagenet_weights or args.epochs < 1 or args.batch_size < 1:
        raise ValueError('Need local pretrained weights, positive epochs and batch size')
    os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG', ':4096:8')
    import numpy as np
    import torch
    from torch import nn
    from torch.utils.data import DataLoader
    from torchvision.models import resnet18
    from model_data import ShapeDataset
    from metrics import subject_metrics
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA GPU required; no silent CPU training')
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    torch.use_deterministic_algorithms(True)
    if len(rows) == 0:
        raise ValueError('Empty data')
    device = torch.device('cuda:0')
    domain = policy['train_domain']
    train = [r for r in rows if r['split'] == 'train']
    valid = [r for r in rows if r['split'] == 'validation']
    # Test data is never loaded by training/checkpoint selection.
    generator = torch.Generator().manual_seed(args.seed)
    loader = DataLoader(ShapeDataset(train, args.data_root, True, domain),
                        batch_size=args.batch_size, shuffle=True, num_workers=0, generator=generator)
    vl = DataLoader(ShapeDataset(valid, args.data_root, False, domain),
                    batch_size=args.batch_size, shuffle=False, num_workers=0)
    model = resnet18(weights=None)
    model.load_state_dict(torch.load(args.imagenet_weights, map_location='cpu', weights_only=True), strict=True)
    model.fc = nn.Linear(model.fc.in_features, len(CLASSES))
    model.to(device)
    # Inverse image count per subject: repeated captures do not dominate loss.
    person_counts = Counter(person_key(r) for r in train)
    lossfn = nn.CrossEntropyLoss(reduction='none')
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-4, weight_decay=1e-4)
    history, best, best_path, stale = [], -1.0, None, 0
    provenance = {'classes': CLASSES, 'architecture': 'resnet18', 'train_domain': domain,
                  'manifest_sha256': sha256(args.manifest), 'policy_sha256': sha256(args.policy),
                  'imagenet_sha256': sha256(args.imagenet_weights), 'seed': args.seed,
                  'torch': str(torch.__version__), 'numpy': str(np.__version__),
                  'python': sys.version, 'gpu': torch.cuda.get_device_name(0),
                  'preprocessing': 'exif_RGB_letterbox224_imagenet_normalization_v1',
                  'created_at_utc': datetime.now(timezone.utc).isoformat(),
                  'training_person_keys': sorted({person_key(r) for r in train}),
                  'validation_person_keys': sorted({person_key(r) for r in valid}),
                  'development_pixel_hashes': sorted({r['pixel_sha256'] for r in train+valid}),
                  'development_file_hashes': sorted({r['file_sha256'] for r in train+valid})}
    for epoch in range(1, args.epochs+1):
        model.train()
        total_loss = 0.0
        for x, y, idx in loader:
            x, y = x.to(device), y.to(device)
            weights = torch.tensor([1/person_counts[person_key(train[int(i)])] for i in idx], device=device)
            optimizer.zero_grad(set_to_none=True)
            loss = (lossfn(model(x), y)*weights).mean()
            loss.backward()
            optimizer.step()
            total_loss += float(loss.detach())*len(y)
        model.eval()
        predictions = []
        with torch.no_grad():
            for x, y, idx in vl:
                probs = model(x.to(device)).softmax(1).cpu().tolist()
                for i, t, pr in zip(idx.tolist(), y.tolist(), probs):
                    predictions.append({'person_key': person_key(valid[i]), 'target': t, 'probabilities': pr})
        metric = subject_metrics(predictions)
        score = metric['macro_f1']
        history.append({'epoch': epoch, 'training_loss': total_loss/len(train),
                        'validation_subject_metrics': metric})
        print(f'Epoch {epoch}: validation subject Macro-F1={score:.4f}', flush=True)
        if score > best:
            best, stale = score, 0
            best_path = out/f'epoch-{epoch:03d}.pt'
            # Exclusive file creation: never overwrite any checkpoint.
            with best_path.open('xb') as f:
                torch.save({'state_dict': {k: v.detach().cpu() for k, v in model.state_dict().items()},
                            'epoch': epoch, 'validation_macro_f1': score, **provenance}, f)
        else:
            stale += 1
        if stale >= 7:
            break
    write_json(out/'history.json', history)
    write_json(out/'run.json', {**provenance, 'best_checkpoint': best_path.name,
                               'best_validation_subject_macro_f1': best, 'training_performed': True})
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
