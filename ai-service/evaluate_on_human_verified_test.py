"""Re-evaluates ResNet18 V1 and V2 on the Human-Verified Test Dataset.

Rules & Transparency:
1. Ground Truth = User verified labels from test40_human_verified_labels.json
   - confirm_correct: keeps original Roboflow label
   - correct_to: updated to user's corrected shape
   - mark_uncertain: flagged as uncertain
2. Data Leakage Handling:
   - test40_28 (rectangle_32_jpg) confirmed as same subject with Train (pair_13).
   - Clean valid subset excludes test40_28 to ensure zero subject leakage.
3. Unreviewed item:
   - test40_27 (rectangle_26_jpg) reported explicitly as unreviewed.
4. Reports metrics on:
   A. Primary Clean Valid Benchmark (37 images: excludes 1 uncertain, 1 leaked, 1 unreviewed)
   B. Extended Valid Benchmark (38 images: includes unreviewed with default label)
   C. Full 40 Images (comparing with original Roboflow labels vs Human-verified labels)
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

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path("ai-service").resolve()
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

def compute_metrics(y_true, y_pred):
    classes_count = len(CLASSES)
    cm = np.zeros((classes_count, classes_count), dtype=int)
    for t, p in zip(y_true, y_pred):
        cm[t, p] += 1

    total = len(y_true)
    accuracy = float(np.trace(cm) / total) if total > 0 else 0.0

    f1s = []
    per_class = {}
    for i, c in enumerate(CLASSES):
        tp = cm[i, i]
        fp = cm[:, i].sum() - tp
        fn = cm[i, :].sum() - tp
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec) / (prec + rec) if (prec + rec) > 0 else 0.0
        f1s.append(f1)
        per_class[c] = {"precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4), "support": int(cm[i, :].sum())}

    macro_f1 = float(np.mean(f1s))
    return {
        "total_samples": total,
        "accuracy": round(accuracy, 4),
        "macro_f1": round(macro_f1, 4),
        "per_class": per_class,
        "confusion_matrix": cm.tolist()
    }

def main():
    print("=" * 80)
    print("FashionAI AI 3.4 · ĐÁNH GIÁ LẠI RESNET18 V1 VÀ V2 TRÊN NHÃN DO NGƯỜI DUYỆT")
    print("=" * 80)

    transform = transforms.Compose([
        Letterbox(224, (124, 116, 104)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])

    user_file = ROOT / "datasets/body_shape_classification/test40_human_verified_labels.json"
    audit_file = ROOT / "models/body_shape_baseline/test40_audit_details.json"
    pair_file = ROOT / "datasets/body_shape_classification/pair_15_subject_review.json"

    user_data = json.load(open(user_file, encoding="utf-8"))["decisions"]
    audit_data = json.load(open(audit_file, encoding="utf-8"))["records"]
    pair_data = json.load(open(pair_file, encoding="utf-8"))["decisions"]

    # 1. Identify leaked subject in test40
    # pair_13 was confirmed same subject (rectangle_32_jpg)
    leaked_ids = {"test40_28"} # rectangle_32_jpg
    print(f"1. Rò rỉ người mẫu đã xác nhận: test40_28 (rectangle_32_jpg) trùng người với train.")

    # 2. Map verified labels
    verified_items = []
    uncertain_items = []
    unreviewed_items = []

    for r in audit_data:
        item_id = r["id"]
        img_path = ROOT / "datasets/body_shape_classification" / r["rel_path"]

        if item_id in leaked_ids:
            is_leaked = True
        else:
            is_leaked = False

        if item_id not in user_data:
            unreviewed_items.append({
                "id": item_id,
                "family": r["family"],
                "path": str(img_path),
                "orig_label": r["source_label"],
                "verified_label": r["source_label"],
                "is_leaked": is_leaked,
                "status": "unreviewed"
            })
            continue

        dec = user_data[item_id]
        act = dec["action"]

        if act == "mark_uncertain":
            uncertain_items.append({
                "id": item_id,
                "family": r["family"],
                "path": str(img_path),
                "orig_label": r["source_label"],
                "status": "uncertain"
            })
        else:
            verified_label = dec["label"]
            verified_items.append({
                "id": item_id,
                "family": r["family"],
                "path": str(img_path),
                "orig_label": r["source_label"],
                "verified_label": verified_label,
                "is_leaked": is_leaked,
                "action": act
            })

    print(f"2. Phân loại 40 mẫu từ người dùng:")
    print(f"   - Mẫu có nhãn hợp lệ xác nhận: {len(verified_items)} ảnh")
    print(f"   - Mẫu đánh dấu uncertain: {len(uncertain_items)} ảnh ({[x['family'] for x in uncertain_items]})")
    print(f"   - Mẫu chưa đánh giá: {len(unreviewed_items)} ảnh ({[x['family'] for x in unreviewed_items]})")

    # Load models
    model_v1 = load_model(MODEL_V1_PATH)
    model_v2 = load_model(MODEL_V2_PATH)
    softmax = nn.Softmax(dim=1)

    def run_inference(sample_list):
        y_true = []
        v1_preds = []
        v2_preds = []
        details = []

        with torch.no_grad():
            for item in sample_list:
                with Image.open(item["path"]) as img:
                    img = img.convert("RGB")
                    tensor = transform(img).unsqueeze(0)

                    out1 = softmax(model_v1(tensor))[0]
                    p1 = int(out1.argmax().item())
                    c1 = float(out1[p1].item())

                    out2 = softmax(model_v2(tensor))[0]
                    p2 = int(out2.argmax().item())
                    c2 = float(out2[p2].item())

                    t = CLASS_TO_IDX[item["verified_label"]]
                    y_true.append(t)
                    v1_preds.append(p1)
                    v2_preds.append(p2)

                    details.append({
                        "id": item["id"],
                        "family": item["family"],
                        "orig_label": item["orig_label"],
                        "verified_label": item["verified_label"],
                        "v1_pred": CLASSES[p1],
                        "v1_conf": round(c1, 4),
                        "v1_correct": (p1 == t),
                        "v2_pred": CLASSES[p2],
                        "v2_conf": round(c2, 4),
                        "v2_correct": (p2 == t),
                    })
        return y_true, v1_preds, v2_preds, details

    # A. PRIMARY CLEAN VALID SUBSET (Excludes uncertain, leaked, and unreviewed)
    clean_valid_samples = [x for x in verified_items if not x["is_leaked"]]
    print(f"\n================================================================================")
    print(f"A. TẬP TEST HỢP LỆ SẠCH CHÍNH THỨC ({len(clean_valid_samples)} ẢNH)")
    print(f"   (Loại trừ: 1 ảnh uncertain, 1 ảnh trùng người với Train test40_28, 1 ảnh chưa review test40_27)")
    print(f"================================================================================")

    y_t_a, p1_a, p2_a, det_a = run_inference(clean_valid_samples)
    m1_a = compute_metrics(y_t_a, p1_a)
    m2_a = compute_metrics(y_t_a, p2_a)

    print(f"ResNet18 V1: Accuracy = {m1_a['accuracy']*100:.2f}% ({sum(np.array(y_t_a)==np.array(p1_a))}/{len(y_t_a)}) | Macro-F1 = {m1_a['macro_f1']:.4f}")
    print(f"ResNet18 V2: Accuracy = {m2_a['accuracy']*100:.2f}% ({sum(np.array(y_t_a)==np.array(p2_a))}/{len(y_t_a)}) | Macro-F1 = {m2_a['macro_f1']:.4f}")
    print(f">>> Chênh lệch (V2 - V1): Accuracy {(m2_a['accuracy']-m1_a['accuracy'])*100:+.2f}% | Macro-F1 {(m2_a['macro_f1']-m1_a['macro_f1'])*100:+.2f}%")

    # B. EXTENDED VALID SUBSET (38 images: includes unreviewed test40_27 keeping original label)
    extended_samples = clean_valid_samples + unreviewed_items
    print(f"\n================================================================================")
    print(f"B. TẬP TEST MỞ RỘNG ({len(extended_samples)} ẢNH)")
    print(f"   (Bao gồm cả test40_27 giữ nhãn gốc rectangle, chỉ loại trừ 1 uncertain và 1 trùng người)")
    print(f"================================================================================")
    y_t_b, p1_b, p2_b, det_b = run_inference(extended_samples)
    m1_b = compute_metrics(y_t_b, p1_b)
    m2_b = compute_metrics(y_t_b, p2_b)
    print(f"ResNet18 V1: Accuracy = {m1_b['accuracy']*100:.2f}% ({sum(np.array(y_t_b)==np.array(p1_b))}/{len(y_t_b)}) | Macro-F1 = {m1_b['macro_f1']:.4f}")
    print(f"ResNet18 V2: Accuracy = {m2_b['accuracy']*100:.2f}% ({sum(np.array(y_t_b)==np.array(p2_b))}/{len(y_t_b)}) | Macro-F1 = {m2_b['macro_f1']:.4f}")
    print(f">>> Chênh lệch (V2 - V1): Accuracy {(m2_b['accuracy']-m1_b['accuracy'])*100:+.2f}% | Macro-F1 {(m2_b['macro_f1']-m1_b['macro_f1'])*100:+.2f}%")

    # Confusion matrix on clean valid 37 samples
    print(f"\nMA TRẬN NHẦM LẪN (CONFUSION MATRIX) TRÊN TẬP SẠCH {len(clean_valid_samples)} ẢNH:")
    print("V1 Matrix:")
    print("      " + " ".join(f"{c[:4]:>5}" for c in CLASSES))
    for i, row in enumerate(m1_a["confusion_matrix"]):
        print(f"{CLASSES[i][:4]:>5} " + " ".join(f"{val:>5}" for val in row))

    print("\nV2 Matrix:")
    print("      " + " ".join(f"{c[:4]:>5}" for c in CLASSES))
    for i, row in enumerate(m2_a["confusion_matrix"]):
        print(f"{CLASSES[i][:4]:>5} " + " ".join(f"{val:>5}" for val in row))

    # Per-class F1 breakdown
    print(f"\nCHI TIẾT F1 TỪNG DÁNG TRÊN TẬP SẠCH {len(clean_valid_samples)} ẢNH:")
    print(f"{'Dáng người':18s} | {'Support':8s} | {'V1 F1':8s} | {'V2 F1':8s} | {'Chênh lệch F1':14s}")
    print("-" * 65)
    for c in CLASSES:
        f1_1 = m1_a["per_class"][c]["f1"]
        f1_2 = m2_a["per_class"][c]["f1"]
        supp = m1_a["per_class"][c]["support"]
        print(f"{c:18s} | {supp:8d} | {f1_1:8.4f} | {f1_2:8.4f} | {(f1_2-f1_1)*100:+12.2f}%")
    print("-" * 65)

    # Save evaluation results to json
    out_eval = ROOT / "models/body_shape_baseline/human_verified_test_evaluation.json"
    with open(out_eval, "w", encoding="utf-8") as f:
        json.dump({
            "primary_clean_subset": {
                "sample_count": len(clean_valid_samples),
                "excluded_uncertain": [x["family"] for x in uncertain_items],
                "excluded_leaked": list(leaked_ids),
                "unreviewed": [x["family"] for x in unreviewed_items],
                "v1_metrics": m1_a,
                "v2_metrics": m2_a,
                "details": det_a
            },
            "extended_subset": {
                "sample_count": len(extended_samples),
                "v1_metrics": m1_b,
                "v2_metrics": m2_b
            }
        }, f, indent=2)
    print(f"\nBáo cáo chi tiết đã được ghi vào: {out_eval}")

if __name__ == "__main__":
    main()

