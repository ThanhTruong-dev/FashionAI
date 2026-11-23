import sys
import json
import argparse
from datetime import datetime, timezone
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from PIL import Image
import torch
import torch.nn as nn
from torchvision.models import resnet18
import torchvision.transforms as transforms
from ultralytics import YOLO

CLASSES = ['apple', 'pear', 'hourglass', 'rectangle', 'inverted_triangle']

class Letterbox:
    def __init__(self, size=224, fill=(124, 116, 104)):
        self.size = size
        self.fill = tuple(fill)

    def __call__(self, img):
        w, h = img.size
        scale = self.size / max(w, h)
        new_w, new_h = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
        resized = img.resize((new_w, new_h), Image.Resampling.BILINEAR)
        canvas = Image.new("RGB", (self.size, self.size), self.fill)
        canvas.paste(resized, ((self.size - new_w) // 2, (self.size - new_h) // 2))
        return canvas

def load_m(p):
    ckpt = torch.load(p, map_location='cpu', weights_only=False)
    m = resnet18(weights=None)
    m.fc = nn.Linear(m.fc.in_features, len(CLASSES))
    m.load_state_dict(ckpt['model_state_dict'], strict=True)
    m.eval()
    return m

def compute_detailed_metrics(y_true, y_pred):
    cm = np.zeros((len(CLASSES), len(CLASSES)), dtype=int)
    for t, p in zip(y_true, y_pred):
        cm[t, p] += 1
    total = len(y_true)
    acc = float(np.trace(cm) / total) if total > 0 else 0.0
    f1s = []
    stats = {}
    for i, c in enumerate(CLASSES):
        tp = int(cm[i, i])
        fp = int(cm[:, i].sum() - tp)
        fn = int(cm[i, :].sum() - tp)
        supp = int(cm[i, :].sum())
        prec = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
        rec = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
        f1 = float(2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        f1s.append(f1)
        stats[c] = {
            "tp": tp, "fp": fp, "fn": fn, "support": supp,
            "precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4)
        }
    return {
        "total": total,
        "accuracy": round(acc, 4),
        "macro_f1": round(float(np.mean(f1s)), 4),
        "confusion_matrix": cm.tolist(),
        "per_class": stats
    }

def main(argv=None):
    parser = argparse.ArgumentParser(description='Diagnostic crop evaluation; preserves prior reports and checkpoints.')
    parser.add_argument('--output', required=True, help='New report path under artifacts/local-test')
    args = parser.parse_args(argv)
    out_file = Path(args.output).resolve()
    if not out_file.is_relative_to((ROOT.parent / 'artifacts/local-test').resolve()):
        raise ValueError('Write diagnostic reports only under artifacts/local-test')
    if out_file.exists():
        raise FileExistsError('Refusing to overwrite an existing evaluation report')
    m1 = load_m(ROOT / 'models/body_shape_baseline/resnet18_v1/best.pt')
    user_data = json.load(open(ROOT / 'datasets/body_shape_classification/test40_human_verified_labels.json', encoding='utf-8'))['decisions']
    audit_data = json.load(open(ROOT / 'models/body_shape_baseline/test40_audit_details.json', encoding='utf-8'))['records']
    yolo_pose = YOLO(str(ROOT / 'weights/yolov8n-pose.pt'))

    t_transform = transforms.Compose([
        Letterbox(224, (124, 116, 104)),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
    ])

    # 1. Clean subset (37 images)
    clean_items = []
    # 2. Extended subset (38 images, including test40_27 rectangle)
    extended_items = []

    for r in audit_data:
        item_id = r['id']
        p = ROOT / 'datasets/body_shape_classification' / r['rel_path']
        if item_id == 'test40_02': # uncertain (áo phao che kín eo)
            continue
        if item_id == 'test40_28': # leaked subject
            continue
        
        dec = user_data.get(item_id)
        if dec and dec['action'] != 'mark_uncertain':
            label_clean = dec['label']
            clean_items.append((p, CLASSES.index(label_clean), item_id, r['family']))
            extended_items.append((p, CLASSES.index(label_clean), item_id, r['family']))
        elif item_id == 'test40_27':
            extended_items.append((p, CLASSES.index('rectangle'), item_id, r['family']))

    print(f"Clean samples: {len(clean_items)}, Extended samples: {len(extended_items)}")

    # Evaluate BEFORE (No crop)
    y_true_clean = [x[1] for x in clean_items]
    y_pred_before_clean = []
    y_pred_after_clean = []

    y_true_ext = [x[1] for x in extended_items]
    y_pred_before_ext = []
    y_pred_after_ext = []
    predictions_by_id = {}

    for p, true_idx, item_id, family in extended_items:
        img = Image.open(p).convert('RGB')
        
        # Before: uncropped
        t_orig = t_transform(img).unsqueeze(0)
        with torch.no_grad():
            p_before = m1(t_orig).argmax(1).item()
        y_pred_before_ext.append(p_before)

        # After: YOLO person crop
        res = yolo_pose(img, verbose=False)[0]
        if len(res.boxes) > 0:
            box = res.boxes[0].xyxy[0].cpu().numpy()
            w, h = img.size
            mx = 0.04 * (box[2] - box[0])
            my = 0.02 * (box[3] - box[1])
            x1 = max(0, int(box[0] - mx))
            y1 = max(0, int(box[1] - my))
            x2 = min(w, int(box[2] + mx))
            y2 = min(h, int(box[3] + my))
            cropped = img.crop((x1, y1, x2, y2))
        else:
            cropped = img
        t_crop = t_transform(cropped).unsqueeze(0)
        with torch.no_grad():
            p_after = m1(t_crop).argmax(1).item()
        y_pred_after_ext.append(p_after)
        predictions_by_id[item_id] = (p_before, p_after)

    # The unreviewed item is in the middle, not at the end. Align by stable ID.
    y_pred_before_clean = [predictions_by_id[item[2]][0] for item in clean_items]
    y_pred_after_clean = [predictions_by_id[item[2]][1] for item in clean_items]

    metrics_before_clean = compute_detailed_metrics(y_true_clean, y_pred_before_clean)
    metrics_after_clean = compute_detailed_metrics(y_true_clean, y_pred_after_clean)

    metrics_before_ext = compute_detailed_metrics(y_true_ext, y_pred_before_ext)
    metrics_after_ext = compute_detailed_metrics(y_true_ext, y_pred_after_ext)

    report_data = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "clean_37_samples": {
            "before_crop": metrics_before_clean,
            "after_crop": metrics_after_clean,
            "improvement": {
                "accuracy_diff": round(metrics_after_clean["accuracy"] - metrics_before_clean["accuracy"], 4),
                "macro_f1_diff": round(metrics_after_clean["macro_f1"] - metrics_before_clean["macro_f1"], 4),
            }
        },
        "extended_38_samples": {
            "before_crop": metrics_before_ext,
            "after_crop": metrics_after_ext,
            "improvement": {
                "accuracy_diff": round(metrics_after_ext["accuracy"] - metrics_before_ext["accuracy"], 4),
                "macro_f1_diff": round(metrics_after_ext["macro_f1"] - metrics_before_ext["macro_f1"], 4),
            }
        }
    }

    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "x", encoding="utf-8") as f:
        json.dump(report_data, f, indent=2)

    print("\n" + "=" * 70)
    print("KẾT QUẢ ĐÁNH GIÁ TRƯỚC VÀ SAU CẢI THIỆN PIPELINE (PERSON CROP)")
    print("=" * 70)
    print(f"TẬP TEST SẠCH 37 ẢNH:")
    print(f"  - Trước (Uncropped): Accuracy = {metrics_before_clean['accuracy']*100:.2f}% | Macro-F1 = {metrics_before_clean['macro_f1']:.4f}")
    print(f"  - Sau (Person Crop): Accuracy = {metrics_after_clean['accuracy']*100:.2f}% | Macro-F1 = {metrics_after_clean['macro_f1']:.4f}")
    print(f"  >>> Chênh lệch: Accuracy +{report_data['clean_37_samples']['improvement']['accuracy_diff']*100:.2f}% | Macro-F1 +{report_data['clean_37_samples']['improvement']['macro_f1_diff']:.4f}")

    print(f"\nTẬP TEST MỞ RỘNG 38 ẢNH:")
    print(f"  - Trước (Uncropped): Accuracy = {metrics_before_ext['accuracy']*100:.2f}% | Macro-F1 = {metrics_before_ext['macro_f1']:.4f}")
    print(f"  - Sau (Person Crop): Accuracy = {metrics_after_ext['accuracy']*100:.2f}% | Macro-F1 = {metrics_after_ext['macro_f1']:.4f}")
    print(f"  >>> Chênh lệch: Accuracy +{report_data['extended_38_samples']['improvement']['accuracy_diff']*100:.2f}% | Macro-F1 +{report_data['extended_38_samples']['improvement']['macro_f1_diff']:.4f}")

    print("\nCHI TIẾT F1 TỪNG DÁNG TRÊN TẬP SẠCH 37 ẢNH:")
    print(f"{'Dáng người':<18} | {'Support':<7} | {'F1 Trước':<10} | {'F1 Sau':<10} | {'Chênh lệch':<10}")
    print("-" * 65)
    for c in CLASSES:
        f1_b = metrics_before_clean['per_class'][c]['f1']
        f1_a = metrics_after_clean['per_class'][c]['f1']
        supp = metrics_before_clean['per_class'][c]['support']
        diff = f1_a - f1_b
        print(f"{c:<18} | {supp:<7} | {f1_b:<10.4f} | {f1_a:<10.4f} | {diff:+10.4f}")

if __name__ == "__main__":
    main()

