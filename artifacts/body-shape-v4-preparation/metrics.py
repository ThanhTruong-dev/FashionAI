"""Five-class image and subject metrics. Standard library; usable offline."""
import random
from collections import defaultdict
from common import CLASSES


def classification_metrics(targets, predictions):
    if not targets or len(targets) != len(predictions):
        raise ValueError('Need nonempty equally sized targets and predictions')
    cm = [[0]*len(CLASSES) for _ in CLASSES]
    for t, p in zip(targets, predictions):
        if t not in range(len(CLASSES)) or p not in range(len(CLASSES)):
            raise ValueError('Invalid class index')
        cm[t][p] += 1
    per_class = {}
    for i, name in enumerate(CLASSES):
        tp = cm[i][i]
        support = sum(cm[i])
        predicted = sum(row[i] for row in cm)
        precision = tp/predicted if predicted else 0.0
        recall = tp/support if support else 0.0
        f1 = 2*tp/(support+predicted) if support+predicted else 0.0
        per_class[name] = {'precision': precision, 'recall': recall, 'f1': f1, 'support': support}
    return {'accuracy': sum(cm[i][i] for i in range(len(CLASSES)))/len(targets),
            'macro_f1': sum(r['f1'] for r in per_class.values())/len(CLASSES),
            'confusion_matrix': cm, 'class_order': CLASSES, 'rows_true_columns_predicted': True,
            'per_class': per_class, 'missing_classes': [k for k, r in per_class.items() if not r['support']]}


def subject_metrics(rows):
    grouped = defaultdict(list)
    for r in rows:
        grouped[r['person_key']].append(r)
    targets, pred = [], []
    for rs in grouped.values():
        if len({r['target'] for r in rs}) != 1:
            raise ValueError('Inconsistent person labels')
        probs = [sum(r['probabilities'][i] for r in rs)/len(rs) for i in range(len(CLASSES))]
        targets.append(rs[0]['target'])
        pred.append(max(range(len(CLASSES)), key=lambda i: probs[i]))
    return classification_metrics(targets, pred)


def cluster_bootstrap(rows, repeats=1000, seed=20261107):
    # Resample subjects, retain all images of each sampled subject.
    grouped = defaultdict(list)
    for r in rows:
        grouped[r['person_key']].append(r)
    keys = sorted(grouped)
    if len(keys) < 2:
        return {'status': 'insufficient_subjects'}
    rng = random.Random(seed)
    values = defaultdict(list)
    for _ in range(repeats):
        batch = [r for k in rng.choices(keys, k=len(keys)) for r in grouped[k]]
        m = classification_metrics([r['target'] for r in batch], [r['prediction'] for r in batch])
        for metric in ['accuracy', 'macro_f1']:
            values[metric].append(m[metric])
    return {k: {'lower_95': sorted(v)[int(.025*(repeats-1))],
                'upper_95': sorted(v)[int(.975*(repeats-1))],
                'unit': 'subject_cluster_resampled_image_metrics'} for k, v in values.items()}
