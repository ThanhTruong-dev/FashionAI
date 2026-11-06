"""Batch evaluation script for FashionAI 3.4 Body Shape Classification.

Evaluates ResNet18 baseline on a list of images with verified ground-truth labels.
Supports inputs from:
1. JSON export from review_344_images.html (human reviewed labels)
2. CSV audit file (datasets/body_shape_classification/body_shape_audit_344.csv)
3. Custom JSON or CSV ground-truth file
"""
import argparse
import csv
import json
import os
from pathlib import Path
import sys

import numpy as np
from PIL import Image
import torch

# Ensure ai-service root in path
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from training.body_shape_baseline.pipeline import (
    CLASSES,
    Letterbox,
    configuration,
    metrics,
    restore_model,
)
from torchvision import transforms

DEFAULT_MODEL = ROOT / "models/body_shape_baseline/resnet18_v1/best.pt"
DEFAULT_CONFIG = ROOT / "training/body_shape_baseline/config.json"
DEFAULT_AUDIT_CSV = ROOT / "datasets/body_shape_classification/body_shape_audit_344.csv"


def build_transform(config):
    return transforms.Compose([
        Letterbox(config["image_size"], config["padding_rgb"]),
        transforms.ToTensor(),
        transforms.Normalize(config["mean"], config["std"]),
    ])


def load_dataset_from_input(input_path: Path):
    """Parses input file (JSON or CSV) and yields (image_path, true_label_str, image_id)."""
    samples = []
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    if input_path.suffix.lower() == ".json":
        with open(input_path, encoding="utf-8") as f:
            data = json.load(f)

        # Case 1: exported from review_344_images.html -> { "T001": { "id": "T001", "label": "apple", ... } }
        # Need to map ID to actual image path via audit CSV
        id_to_path = {}
        if DEFAULT_AUDIT_CSV.exists():
            with open(DEFAULT_AUDIT_CSV, encoding="utf-8-sig") as f:
                for row in csv.DictReader(f):
                    id_to_path[row["id"]] = row["duong_dan_tuyet_doi"]

        if isinstance(data, dict):
            for k, val in data.items():
                if isinstance(val, dict):
                    rec_id = val.get("id") or k
                    lbl = val.get("label")
                    if lbl and lbl in CLASSES:
                        img_p = id_to_path.get(rec_id)
                        if img_p and os.path.exists(img_p):
                            samples.append((Path(img_p), lbl, rec_id))
        elif isinstance(data, list):
            for item in data:
                img_p = item.get("image_path")
                lbl = item.get("label") or item.get("ground_truth")
                if img_p and lbl and lbl in CLASSES and os.path.exists(img_p):
                    samples.append((Path(img_p), lbl, item.get("id", "")))

    elif input_path.suffix.lower() == ".csv":
        with open(input_path, encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                # Prefer user-verified label if present, else reference label
                lbl = (
                    row.get("nhan_chuan_xac_thuc")
                    or row.get("nhan_tham_khao")
                    or row.get("ground_truth_shape")
                    or row.get("ground_truth")
                    or row.get("label")
                )
                img_p = row.get("duong_dan_tuyet_doi") or row.get("image_path")
                # Filter category if specified
                cat = row.get("phan_loai", "")
                if lbl and lbl in CLASSES and img_p and os.path.exists(img_p):
                    samples.append((Path(img_p), lbl, row.get("id", "")))

    return samples


def run_batch_evaluation(samples, model_path, config_path, device="cpu"):
    config = configuration(config_path)
    transform = build_transform(config)
    model, metadata = restore_model(model_path, device)
    model.eval()

    truth = []
    predictions = []
    probabilities_list = []
    results_detail = []

    class_to_idx = {name: i for i, name in enumerate(CLASSES)}

    print(f"\n--- Bắt đầu suy luận hàng loạt trên {len(samples)} ảnh (Device: {device}) ---")

    with torch.no_grad():
        for idx, (img_path, true_label, sample_id) in enumerate(samples):
            try:
                with Image.open(img_path) as img:
                    tensor = transform(img.convert("RGB")).unsqueeze(0).to(device)
                logits = model(tensor)
                probs = torch.softmax(logits, dim=1).cpu().numpy()[0]
                pred_idx = int(np.argmax(probs))
                pred_label = CLASSES[pred_idx]
                conf = float(probs[pred_idx])

                true_idx = class_to_idx[true_label]
                truth.append(true_idx)
                predictions.append(pred_idx)
                probabilities_list.append(probs.tolist())

                results_detail.append({
                    "id": sample_id,
                    "image": str(img_path),
                    "true_label": true_label,
                    "predicted_label": pred_label,
                    "confidence": conf,
                    "correct": pred_label == true_label,
                    "probabilities": {name: float(probs[i]) for i, name in enumerate(CLASSES)}
                })
            except Exception as exc:
                print(f"Lỗi đọc ảnh {img_path}: {exc}")

    eval_metrics = metrics(truth, predictions)
    eval_metrics["details"] = results_detail
    return eval_metrics


def print_evaluation_report(results):
    print("\n" + "="*70)
    print("           BÁO CÁO ĐÁNH GIÁ CHẤT LƯỢNG MÔ HÌNH RESNET18")
    print("="*70)
    print(f"Tổng số ảnh kiểm thử: {results['samples']}")
    print(f"Độ chính xác tổng thể (Overall Accuracy): {results['accuracy']*100:.2f}%")
    print(f"Macro-F1 Score:                           {results['macro_f1']:.4f}")
    print("-" * 70)
    print(f"{'Dáng người (Class)':<20} | {'Precision':<10} | {'Recall':<10} | {'F1-Score':<10} | {'Số mẫu':<8}")
    print("-" * 70)
    for name in CLASSES:
        sc = results["per_class"][name]
        print(f"{name:<20} | {sc['precision']*100:>9.2f}% | {sc['recall']*100:>9.2f}% | {sc['f1']:>10.4f} | {sc['support']:>8}")
    print("-" * 70)

    print("\nMa trận nhầm lẫn (Confusion Matrix):")
    print("Hàng ngang: Nhãn thật (Ground Truth)")
    print("Cột dọc:    Nhãn mô hình dự đoán (Prediction)\n")

    header = "True \\ Pred        " + "  ".join(f"{c[:8]:>8}" for c in CLASSES)
    print(header)
    print("-" * len(header))
    matrix = results["confusion_matrix"]
    for i, name in enumerate(CLASSES):
        row_str = "  ".join(f"{matrix[i][j]:>8}" for j in range(len(CLASSES)))
        print(f"{name:<18} {row_str}")
    print("="*70 + "\n")


def main():
    parser = argparse.ArgumentParser(description="Kiểm thử hàng loạt AI 3.4 với nhãn chuẩn")
    parser.add_argument("--input", type=Path, default=DEFAULT_AUDIT_CSV, help="File CSV hoặc JSON chứa danh sách ảnh và nhãn")
    parser.add_argument("--only-clean", action="store_true", help="Chỉ đánh giá trên nhóm RGB thật ứng viên sạch (khi dùng file audit CSV)")
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL, help="Đường dẫn checkpoint model ResNet18")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="File cấu hình model")
    parser.add_argument("--output", type=Path, help="Đường dẫn lưu kết quả JSON (tùy chọn)")
    args = parser.parse_args()

    all_samples = load_dataset_from_input(args.input)
    if not all_samples:
        print(f"Không tìm thấy mẫu hợp lệ nào trong {args.input}")
        sys.exit(1)

    # Filter only clean if requested and input is audit csv
    if args.only_clean and args.input == DEFAULT_AUDIT_CSV:
        # Load clean IDs
        clean_ids = set()
        with open(DEFAULT_AUDIT_CSV, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                if row.get("phan_loai") == "RGB thật (Ứng viên sạch)":
                    clean_ids.add(row["id"])
        all_samples = [s for s in all_samples if s[2] in clean_ids]
        print(f"Đã lọc còn {len(all_samples)} mẫu RGB thật (Ứng viên sạch).")

    device = "cuda" if torch.cuda.is_available() else "cpu"
    results = run_batch_evaluation(all_samples, args.model, args.config, device=device)
    print_evaluation_report(results)

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print(f"Đã lưu báo cáo chi tiết tại: {args.output.resolve()}")


if __name__ == "__main__":
    main()

