"""Comprehensive Independent Evaluation of ResNet18 V1 vs ResNet18 V2.

Evaluates both models across 4 benchmark subsets:
1. Validation Set (32 images, cleaned_v1/valid)
2. Canonical Hold-out Test Set (31 images, cleaned_v1/test)
3. Extended Clean Candidate Set (106 images from body_shape_audit_344.csv)
4. Brand New Unseen Independent Test Set (40 images, 8 per class, never used anywhere)

Calculates:
- Accuracy
- Macro-F1
- Per-class Precision / Recall / F1
- Confusion Matrix
- Unknown rate under calibrated threshold (< 0.40 confidence)
"""
import json
import os
import sys
from pathlib import Path
import numpy as np
from PIL import Image
import torch
import torch.nn as nn
from torchvision.models import resnet18
import torchvision.transforms as transforms
import pandas as pd

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

MODEL_V1_PATH = ROOT / "models/body_shape_baseline/resnet18_v1/best.pt"
MODEL_V2_PATH = ROOT / "models/body_shape_baseline/resnet18_v2/best.pt"

CLASSES = ["apple", "pear", "hourglass", "rectangle", "inverted_triangle"]
CLASS_TO_IDX = {c: i for i, c in enumerate(CLASSES)}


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


def load_model(checkpoint_path):
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    model = resnet18(weights=None)
    model.fc = nn.Linear(model.fc.in_features, len(CLASSES))
    model.load_state_dict(checkpoint["model_state_dict"], strict=True)
    model.eval()
    return model


def compute_metrics(y_true, y_pred, confidences, unknown_threshold=0.40):
    classes_count = len(CLASSES)
    total = len(y_true)

    # 1. Standard Unfiltered Metrics (matching training history exactly)
    cm_raw = np.zeros((classes_count, classes_count), dtype=int)
    for t, p in zip(y_true, y_pred):
        cm_raw[t, p] += 1

    accuracy_raw = float(np.trace(cm_raw) / total) if total > 0 else 0.0

    f1s_raw = []
    per_class_raw = {}
    for i, c in enumerate(CLASSES):
        tp = cm_raw[i, i]
        fp = cm_raw[:, i].sum() - tp
        fn = cm_raw[i, :].sum() - tp
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec) / (prec + rec) if (prec + rec) > 0 else 0.0
        f1s_raw.append(f1)
        per_class_raw[c] = {"precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4), "support": int(cm_raw[i, :].sum())}

    macro_f1_raw = float(np.mean(f1s_raw))

    # 2. Thresholded Metrics (with unknown abstention)
    cm_thresh = np.zeros((classes_count, classes_count), dtype=int)
    unknown_count = 0
    for t, p, c in zip(y_true, y_pred, confidences):
        if c < unknown_threshold:
            unknown_count += 1
        else:
            cm_thresh[t, p] += 1

    f1s_thresh = []
    for i, c in enumerate(CLASSES):
        tp = cm_thresh[i, i]
        fp = cm_thresh[:, i].sum() - tp
        fn = cm_thresh[i, :].sum() - tp
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec) / (prec + rec) if (prec + rec) > 0 else 0.0
        f1s_thresh.append(f1)

    macro_f1_thresh = float(np.mean(f1s_thresh))
    unknown_rate = unknown_count / total if total > 0 else 0.0

    return {
        "total_samples": total,
        "accuracy": round(accuracy_raw, 4),
        "macro_f1": round(macro_f1_raw, 4),
        "macro_f1_raw": round(macro_f1_raw, 4),
        "macro_f1_thresholded": round(macro_f1_thresh, 4),
        "unknown_count": unknown_count,
        "unknown_rate": round(unknown_rate, 4),
        "per_class": per_class_raw,
        "confusion_matrix": cm_raw.tolist()
    }


def evaluate_dataset(model, samples, transform):
    y_true = []
    y_pred = []
    confs = []

    softmax = nn.Softmax(dim=1)
    with torch.no_grad():
        for path, label_idx in samples:
            try:
                with Image.open(path) as img:
                    img = img.convert("RGB")
                    tensor = transform(img).unsqueeze(0)
                    logits = model(tensor)
                    probs = softmax(logits)[0]
                    pred_idx = int(probs.argmax().item())
                    conf = float(probs[pred_idx].item())

                    y_true.append(label_idx)
                    y_pred.append(pred_idx)
                    confs.append(conf)
            except Exception as e:
                continue

    return compute_metrics(y_true, y_pred, confs)


def collect_samples_from_folder(folder: Path):
    samples = []
    for c in CLASSES:
        cdir = folder / c
        if cdir.exists():
            for f in sorted(cdir.glob("*.*")):
                if f.suffix.lower() in [".jpg", ".jpeg", ".png", ".webp"]:
                    samples.append((str(f), CLASS_TO_IDX[c]))
    return samples


def collect_samples_106():
    csv_path = ROOT / "datasets/body_shape_classification/body_shape_audit_344.csv"
    df = pd.read_csv(csv_path)
    clean106 = df[df["phan_loai"] == "RGB thật (Ứng viên sạch)"]
    samples = []
    for _, r in clean106.iterrows():
        p = str(r["duong_dan_tuyet_doi"])
        lbl = r["nhan_tham_khao"]
        if lbl in CLASS_TO_IDX and os.path.exists(p):
            samples.append((p, CLASS_TO_IDX[lbl]))
    return samples


def main():
    print("=" * 80)
    print("FashionAI AI 3.4 · SO SÁNH ĐÁNH GIÁ ĐỘC LẬP: ResNet18 V1 vs ResNet18 V2")
    print("=" * 80)

    transform = transforms.Compose([
        Letterbox(224, (124, 116, 104)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])

    print("Loading models...")
    model_v1 = load_model(MODEL_V1_PATH)
    model_v2 = load_model(MODEL_V2_PATH)
    print("Models loaded successfully.")

    # Datasets
    subsets = {
        "1. Validation Chuẩn (32 ảnh)": collect_samples_from_folder(ROOT / "datasets/body_shape_classification/cleaned_v1/valid"),
        "2. Test Chuẩn cleaned_v1 (31 ảnh)": collect_samples_from_folder(ROOT / "datasets/body_shape_classification/cleaned_v1/test"),
        "3. Test Mở Rộng 106 Ứng Viên Sạch": collect_samples_106(),
        "4. Test MỚI ĐỘC LẬP (40 ảnh unseen)": collect_samples_from_folder(ROOT / "datasets/body_shape_classification/new_unseen_test_set"),
    }

    full_results = {}

    for name, samples in subsets.items():
        print(f"\n--- Đang đánh giá: {name} ({len(samples)} ảnh) ---")
        res_v1 = evaluate_dataset(model_v1, samples, transform)
        res_v2 = evaluate_dataset(model_v2, samples, transform)

        full_results[name] = {
            "v1": res_v1,
            "v2": res_v2
        }

        acc_diff = (res_v2['accuracy'] - res_v1['accuracy']) * 100
        f1_diff = (res_v2['macro_f1'] - res_v1['macro_f1']) * 100

        print(f"  ResNet18 V1: Accuracy = {res_v1['accuracy']*100:.2f}% | Macro-F1 = {res_v1['macro_f1']:.4f} | Unknown (<0.4): {res_v1['unknown_rate']*100:.1f}%")
        print(f"  ResNet18 V2: Accuracy = {res_v2['accuracy']*100:.2f}% | Macro-F1 = {res_v2['macro_f1']:.4f} | Unknown (<0.4): {res_v2['unknown_rate']*100:.1f}%")
        print(f"  >>> Chênh lệch (V2 - V1): Accuracy {acc_diff:+.2f}% | Macro-F1 {f1_diff:+.2f}%")

    # Output detailed comparative table
    print("\n" + "=" * 90)
    print("BẢNG TỔNG HỢP SO SÁNH HIỆU NĂNG RESNET18 V1 VÀ RESNET18 V2")
    print("=" * 90)
    print(f"{'Tập Kiểm Thử (Benchmark Subset)':38s} | {'V1 Acc':8s} | {'V2 Acc':8s} | {'Chênh Acc':10s} | {'V1 F1':8s} | {'V2 F1':8s} | {'Chênh F1':10s}")
    print("-" * 90)
    for name, data in full_results.items():
        v1 = data["v1"]
        v2 = data["v2"]
        acc_d = (v2['accuracy'] - v1['accuracy']) * 100
        f1_d = (v2['macro_f1'] - v1['macro_f1']) * 100
        print(f"{name:38s} | {v1['accuracy']*100:6.2f}% | {v2['accuracy']*100:6.2f}% | {acc_d:+8.2f}% | {v1['macro_f1']:6.4f} | {v2['macro_f1']:6.4f} | {f1_d:+8.2f}%")
    print("=" * 90)

    # Detailed per-class F1 on the New Unseen Test Set
    new_test_v1 = full_results["4. Test MỚI ĐỘC LẬP (40 ảnh unseen)"]["v1"]
    new_test_v2 = full_results["4. Test MỚI ĐỘC LẬP (40 ảnh unseen)"]["v2"]
    print("\nCHI TIẾT F1-SCORE TỪNG DÁNG TRÊN TẬP TEST MỚI ĐỘC LẬP (40 ẢNH UNSEEN):")
    print(f"{'Dáng người':18s} | {'V1 Precision':12s} | {'V1 Recall':10s} | {'V1 F1':8s} | {'V2 Precision':12s} | {'V2 Recall':10s} | {'V2 F1':8s}")
    print("-" * 85)
    for c in CLASSES:
        p1 = new_test_v1["per_class"][c]
        p2 = new_test_v2["per_class"][c]
        print(f"{c:18s} | {p1['precision']:12.4f} | {p1['recall']:10.4f} | {p1['f1']:8.4f} | {p2['precision']:12.4f} | {p2['recall']:10.4f} | {p2['f1']:8.4f}")
    print("-" * 85)

    print("\nMA TRẬN NHẦM LẪN (CONFUSION MATRIX) - TẬP TEST MỚI ĐỘC LẬP (40 ẢNH):")
    print("V1 Matrix:")
    print("      " + " ".join(f"{c[:4]:>5}" for c in CLASSES))
    for i, row in enumerate(new_test_v1["confusion_matrix"]):
        print(f"{CLASSES[i][:4]:>5} " + " ".join(f"{val:>5}" for val in row))

    print("\nV2 Matrix:")
    print("      " + " ".join(f"{c[:4]:>5}" for c in CLASSES))
    for i, row in enumerate(new_test_v2["confusion_matrix"]):
        print(f"{CLASSES[i][:4]:>5} " + " ".join(f"{val:>5}" for val in row))

    # Save to JSON
    out_json = ROOT / "models/body_shape_baseline/v1_vs_v2_evaluation_report.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(full_results, f, indent=2)
    print(f"\nBáo cáo chi tiết JSON đã được ghi vào: {out_json}")

if __name__ == "__main__":
    main()
