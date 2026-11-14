"""Evaluate frozen checkpoint on approved test photos or BodyM front masks.

Uses the identical training preprocessing. No optimizer, fitting or threshold tuning.
Real clothed photos need independently verified labels for accuracy/F1 claims.
"""
import argparse
from collections import Counter, defaultdict

from common import CLASSES, new_dir, read_jsonl, sha256, write_csv, write_json, write_jsonl
from prepare_splits import person_key, validate
from metrics import classification_metrics, subject_metrics, cluster_bootstrap


def leakage_errors(rows, checkpoint):
    seen_people = set(checkpoint['training_person_keys']) | set(checkpoint['validation_person_keys'])
    pixels = set(checkpoint['development_pixel_hashes'])
    files = set(checkpoint['development_file_hashes'])
    return [{'item_id': r['item_id'], 'reason': 'development_overlap'} for r in rows
            if person_key(r) in seen_people or r['pixel_sha256'] in pixels or r['file_sha256'] in files]


def metrics_for(rows):
    return {'image': classification_metrics([r['target'] for r in rows], [r['prediction'] for r in rows]),
            'subject_mean_probability': subject_metrics(rows),
            'image_metrics_subject_cluster_95ci': cluster_bootstrap(rows),
            'images': len(rows), 'subjects': len({r['person_key'] for r in rows})}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--manifest', required=True)
    p.add_argument('--data-root', required=True)
    p.add_argument('--checkpoint', required=True)
    p.add_argument('--domain', required=True, choices=['silhouette', 'real_clothed'])
    p.add_argument('--output', required=True)
    p.add_argument('--batch-size', type=int, default=32)
    args = p.parse_args()
    all_rows = read_jsonl(args.manifest)
    errors = validate(all_rows, args.data_root, True)
    rows = [r for r in all_rows if r['split'] == 'test' and r['domain'] == args.domain]
    if not rows:
        errors.append({'reason': 'no_approved_test_images_in_requested_domain'})
    if errors:
        raise ValueError(f'Evaluation blocked: {errors[:3]} ({len(errors)} total)')
    import torch
    from torch import nn
    from torch.utils.data import DataLoader
    from torchvision.models import resnet18
    from model_data import ShapeDataset
    ckpt = torch.load(args.checkpoint, map_location='cpu', weights_only=True)
    if ckpt['classes'] != CLASSES or ckpt['architecture'] != 'resnet18':
        raise ValueError('Checkpoint schema/class order mismatch')
    if ckpt['preprocessing'] != 'exif_RGB_letterbox224_imagenet_normalization_v1':
        raise ValueError('Unsupported checkpoint preprocessing')
    overlap = leakage_errors(rows, ckpt)
    if overlap:
        raise ValueError(f'Test overlaps development: {overlap[:3]}')
    model = resnet18(weights=None)
    model.fc = nn.Linear(model.fc.in_features, len(CLASSES))
    model.load_state_dict(ckpt['state_dict'], strict=True)
    device = torch.device('cuda:0' if torch.cuda.is_available() else 'cpu')
    model.to(device).eval()
    loader = DataLoader(ShapeDataset(rows, args.data_root, False, args.domain),
                        batch_size=args.batch_size, shuffle=False, num_workers=0)
    predictions = []
    with torch.no_grad():
        for x, y, idx in loader:
            probs = model(x.to(device)).softmax(1).cpu().tolist()
            for i, t, pr in zip(idx.tolist(), y.tolist(), probs):
                r = rows[i]
                predictions.append({'item_id': r['item_id'], 'person_key': person_key(r),
                                    'image_path': r['image_path'], 'target': t,
                                    'prediction': max(range(len(CLASSES)), key=lambda j: pr[j]),
                                    'probabilities': pr, 'domain': r['domain'],
                                    'source_split': r['source_split'],
                                    'clothing_group': r.get('clothing_group', 'unrecorded'),
                                    'capture_group': r.get('capture_group', 'unrecorded')})
    out = new_dir(args.output)
    write_jsonl(out/'predictions.jsonl', predictions)
    result = metrics_for(predictions)
    result.update(checkpoint_sha256=sha256(args.checkpoint), manifest_sha256=sha256(args.manifest),
                  train_domain=ckpt['train_domain'], test_domain=args.domain,
                  cross_domain_test=ckpt['train_domain'] != args.domain, training_performed=False,
                  confidence_note='Softmax scores are not calibrated correctness probabilities.')
    by_group = {}
    for key in ['source_split', 'clothing_group', 'capture_group']:
        groups = defaultdict(list)
        for r in predictions:
            groups[r[key]].append(r)
        by_group[key] = {k: metrics_for(rs) for k, rs in groups.items()}
    result['subgroups'] = by_group
    write_json(out/'metrics.json', result)
    cm = result['image']['confusion_matrix']
    write_csv(out/'confusion_matrix.csv', [{'true_label': c, **dict(zip(CLASSES, row))}
                                         for c, row in zip(CLASSES, cm)])
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8, 7))
    ax.imshow(cm, cmap='Blues')
    ax.set(xticks=range(5), yticks=range(5), xticklabels=CLASSES, yticklabels=CLASSES,
           xlabel='Predicted', ylabel='True', title=f'ResNet18: {args.domain}')
    plt.setp(ax.get_xticklabels(), rotation=35, ha='right')
    for i, row in enumerate(cm):
        for j, count in enumerate(row):
            ax.text(j, i, str(count), ha='center', va='center')
    fig.tight_layout()
    fig.savefig(out/'confusion_matrix.png', dpi=180)
    plt.close(fig)
    print('Evaluation saved:', out)


if __name__ == '__main__':
    main()
