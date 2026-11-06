import json
import sys
from collections import Counter
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path("ai-service")
d = json.load(open(ROOT / "datasets/body_shape_classification/test40_human_verified_labels.json"))
audit = json.load(open(ROOT / "models/body_shape_baseline/test40_audit_details.json"))
audit_map = {r['id']: r for r in audit['records']}

decs = d['decisions']
actions = Counter([v['action'] for v in decs.values()])
print(f"Tổng số mục đã được đánh giá: {len(decs)} / 40")
print(f"Phân loại hành động: {dict(actions)}\n")

print(f"1. GIỮ NGUYÊN NHÃN GỐC (confirm_correct): {actions['confirm_correct']} ảnh")
confirmed = {k: v for k, v in decs.items() if v['action'] == 'confirm_correct'}
shape_counts = Counter([v['label'] for v in confirmed.values()])
print(f"   Phân bố các dáng giữ nguyên: {dict(shape_counts)}")

print(f"\n2. CHỈNH SỬA SANG DÁNG KHÁC (correct_to): {actions['correct_to']} ảnh")
corrected = {k: v for k, v in decs.items() if v['action'] == 'correct_to'}
for k, v in corrected.items():
    orig = audit_map[k]['source_label']
    new_lbl = v['label']
    fam = audit_map[k]['family']
    print(f"   - {k} ({fam}): {orig} -> {new_lbl}")

print(f"\n3. ĐÁNH DẤU UNCERTAIN (mark_uncertain): {actions['mark_uncertain']} ảnh")
uncertain = {k: v for k, v in decs.items() if v['action'] == 'mark_uncertain'}
for k, v in uncertain.items():
    orig = audit_map[k]['source_label']
    fam = audit_map[k]['family']
    print(f"   - {k} ({fam}): gốc {orig} -> UNCERTAIN")

all_ids = [f"test40_{i:02d}" for i in range(1, 41)]
missing = [i for i in all_ids if i not in decs]
print(f"\n4. MỤC CHƯA ĐƯỢC ĐÁNH GIÁ: {len(missing)} ảnh")
for m in missing:
    fam = audit_map[m]['family']
    orig = audit_map[m]['source_label']
    print(f"   - {m} ({fam}): nhãn gốc {orig} (CHƯA ĐÁNH GIÁ)")
