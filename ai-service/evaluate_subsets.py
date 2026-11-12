import sys
from pathlib import Path
import csv
import json

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from batch_evaluate_body_shape import (
    CLASSES,
    DEFAULT_CONFIG,
    DEFAULT_MODEL,
    run_batch_evaluation,
)

audit_path = ROOT / "datasets/body_shape_classification/body_shape_audit_344.csv"
with open(audit_path, encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

test_clean = [
    (Path(r["duong_dan_tuyet_doi"]), r["nhan_tham_khao"], r["id"])
    for r in rows
    if r["phan_loai"] == "RGB thật (Ứng viên sạch)" and r["tap_anh"] == "test"
]

queue_clean = [
    (Path(r["duong_dan_tuyet_doi"]), r["nhan_tham_khao"], r["id"])
    for r in rows
    if r["phan_loai"] == "RGB thật (Ứng viên sạch)" and r["tap_anh"] == "queue"
]

all_clean = test_clean + queue_clean

subsets = [
    ("Tập Test Sạch (26 ảnh)", test_clean),
    ("Tập Hàng Chờ Sạch Unseen (80 ảnh)", queue_clean),
    ("Toàn Bộ 106 Ứng Viên Sạch", all_clean),
]

summary_out = {}

for name, subset in subsets:
    res = run_batch_evaluation(subset, DEFAULT_MODEL, DEFAULT_CONFIG, device="cpu")
    print("=" * 65)
    print(f"KẾT QUẢ ĐÁNH GIÁ: {name}")
    print(f"Số lượng mẫu: {res['samples']}")
    print(f"Accuracy: {res['accuracy'] * 100:.2f}% | Macro-F1: {res['macro_f1']:.4f}")
    print("-" * 65)
    for c in CLASSES:
        sc = res["per_class"][c]
        prec = sc["precision"] * 100
        rec = sc["recall"] * 100
        f1 = sc["f1"]
        supp = sc["support"]
        print(f"{c:<18}: Prec={prec:5.1f}% | Rec={rec:5.1f}% | F1={f1:6.4f} | N={supp}")
    print("\nConfusion Matrix (Hàng: True, Cột: Pred):")
    hdr = " " * 8 + " ".join(f"{c[:6]:>6}" for c in CLASSES)
    print(hdr)
    for i, c in enumerate(CLASSES):
        row_str = " ".join(f"{res['confusion_matrix'][i][j]:>6}" for j in range(5))
        print(f"{c[:6]:<8}{row_str}")
    print()

    summary_out[name] = {
        "samples": res["samples"],
        "accuracy": res["accuracy"],
        "macro_f1": res["macro_f1"],
        "per_class": res["per_class"],
        "confusion_matrix": res["confusion_matrix"],
    }

out_json = ROOT / "experiments/body_shape_baseline_subsets_eval.json"
with open(out_json, "w", encoding="utf-8") as f:
    json.dump(summary_out, f, ensure_ascii=False, indent=2)
print(f"Đã lưu kết quả chi tiết tại: {out_json}")

