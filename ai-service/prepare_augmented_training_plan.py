"""Prepares the cleanly vetted, proportion-preserving augmented training dataset enriched_v2.

Strict Quality Guidelines:
1. Baseline: 144 verified clean train images from cleaned_v1/train.
2. Ingests audit_109_decisions.csv:
   - 32 'eligible_train' images are included directly.
   - 18 'exclude_uncertain' images are excluded.
   - 59 'needs_user_confirmation' images:
     * If user_reviewed_decisions.json exists, apply user choices (keep / change / exclude).
     * Otherwise, kept in review queue (NOT used for training until reviewed).
3. Proportion-preserving safe augmentation up to 200 images per class (total 1,000 train images):
   - Bilateral horizontal flip (preserves all lateral ratios perfectly).
   - Uniform isotropic scaling (+-4%) with slight horizontal shift (+-2%).
   - Photometric jitter (brightness 0.92-1.08, contrast 0.95-1.05).
   - NEVER vertical stretch/compression or non-uniform scaling (which distorts body shape).
4. Validation: 32 independent validation images cleanly copied from cleaned_v1/valid.
5. Zero leakage: Test set is strictly untouched and never referenced.
"""
import csv
import json
import os
import shutil
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from PIL import Image, ImageEnhance, ImageOps
import numpy as np

ROOT = Path("ai-service").resolve()
DATASETS_DIR = ROOT / "datasets/body_shape_classification"
ENRICHED_DIR = DATASETS_DIR / "enriched_v2"

CLEANED_TRAIN_DIR = DATASETS_DIR / "cleaned_v1/train"
CLEANED_VALID_DIR = DATASETS_DIR / "cleaned_v1/valid"
AUDIT_CSV = DATASETS_DIR / "audit_109_decisions.csv"
USER_DECISIONS_JSON = DATASETS_DIR / "user_reviewed_decisions.json"

CLASSES = ["apple", "pear", "hourglass", "rectangle", "inverted_triangle"]
TARGET_PER_CLASS = 200

def prepare_dataset():
    print("=" * 70)
    print("FashionAI · Chuẩn Bị Tập Dữ Liệu Huấn Luyện Sạch: enriched_v2")
    print("=" * 70)

    # 1. Clean enriched_v2 to avoid stale files
    if ENRICHED_DIR.exists():
        shutil.rmtree(ENRICHED_DIR)
    
    stage_train_orig = ENRICHED_DIR / "train_original"
    stage_train_aug = ENRICHED_DIR / "train"
    stage_valid = ENRICHED_DIR / "valid"

    for c in CLASSES:
        (stage_train_orig / c).mkdir(parents=True, exist_ok=True)
        (stage_train_aug / c).mkdir(parents=True, exist_ok=True)
        (stage_valid / c).mkdir(parents=True, exist_ok=True)

    # 2. Stage 144 baseline train images
    baseline_counts = {c: 0 for c in CLASSES}
    for c in CLASSES:
        src_dir = CLEANED_TRAIN_DIR / c
        if src_dir.exists():
            for f in src_dir.glob("*.*"):
                shutil.copy2(f, stage_train_orig / c / f.name)
                baseline_counts[c] += 1

    print(f"[1] Staged {sum(baseline_counts.values())} anh train goc tu cleaned_v1: {baseline_counts}")

    # 3. Check for user reviewed decisions
    user_decisions = {}
    if USER_DECISIONS_JSON.exists():
        try:
            with open(USER_DECISIONS_JSON, "r", encoding="utf-8") as f:
                raw_data = json.load(f)
                user_decisions = raw_data.get("decisions", raw_data)
            print(f"[2] Tim thay file user review: {len(user_decisions)} quyet dinh duoc nap.")
        except Exception as e:
            print(f"[!] Canh bao doc file user review: {e}")
    else:
        print("[2] Chua co file user_reviewed_decisions.json -> Chi dung 32 anh eligible_train, giu 59 anh cho review.")

    # 4. Ingest 109 candidates based on audit & user reviews
    added_counts = {c: 0 for c in CLASSES}
    excluded_count = 0
    pending_count = 0

    if AUDIT_CSV.exists():
        with open(AUDIT_CSV, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for idx, r in enumerate(reader):
                item_id = f"new_{idx+1:03d}"
                status = r["audit_status"]
                source_label = r["source_label"]
                proposed_label = r["proposed_label"]
                src_path = Path(r["path"])

                if not src_path.exists():
                    continue

                dest_label = None

                # Check if user made a specific decision for this item
                if item_id in user_decisions:
                    u_dec = user_decisions[item_id]
                    action = u_dec.get("action", "")
                    if action in ["accept_source", "keep"]:
                        dest_label = source_label
                    elif action in ["accept_proposed", "change"]:
                        dest_label = u_dec.get("finalLabel") or proposed_label
                    elif action in ["exclude", "reject"]:
                        dest_label = None
                        excluded_count += 1
                else:
                    # Default logic when not explicitly decided by user
                    if status == "eligible_train":
                        dest_label = source_label
                    elif status == "exclude_uncertain":
                        dest_label = None
                        excluded_count += 1
                    else: # needs_user_confirmation
                        dest_label = None
                        pending_count += 1

                if dest_label and dest_label in CLASSES:
                    dst = stage_train_orig / dest_label / src_path.name
                    if not dst.exists():
                        shutil.copy2(src_path, dst)
                        added_counts[dest_label] += 1

    print(f"[3] Ket qua them tu 109 ung vien:")
    print(f"    - Da them vao train: {sum(added_counts.values())} anh ({added_counts})")
    print(f"    - Bi loai (uncertain): {excluded_count} anh")
    print(f"    - Dang cho user review: {pending_count} anh")

    total_orig_counts = {c: baseline_counts[c] + added_counts[c] for c in CLASSES}
    tot_orig = sum(total_orig_counts.values())
    print(f"[4] Tong so anh goc sach san sang: {tot_orig} anh ({total_orig_counts})")

    # 5. Copy all original clean photos to augmented train folder
    for c in CLASSES:
        for f in (stage_train_orig / c).glob("*.*"):
            shutil.copy2(f, stage_train_aug / c / f.name)

    # 6. Generate Safe Proportion-Preserving Augmentations up to 200 per class
    print(f"[5] Tao augmentation ti le can bang (Moi lop ~{TARGET_PER_CLASS} anh)...")
    np.random.seed(42)
    aug_counts = {c: 0 for c in CLASSES}

    for c in CLASSES:
        orig_files = list((stage_train_orig / c).glob("*.*"))
        if not orig_files:
            continue
        needed = TARGET_PER_CLASS - total_orig_counts[c]
        gen_idx = 0

        while aug_counts[c] < needed:
            src_f = orig_files[gen_idx % len(orig_files)]
            gen_idx += 1

            try:
                with Image.open(src_f) as im:
                    im = im.convert("RGB")
                    w, h = im.size

                    mode = gen_idx % 3
                    if mode == 0:
                        # 1. Bilateral horizontal flip
                        aug_im = ImageOps.mirror(im)
                        suffix = "_flip"
                    elif mode == 1:
                        # 2. Uniform isotropic scale (preserves aspect ratio exactly) + slight shift
                        scale = 0.96 + 0.08 * np.random.rand() # 0.96 to 1.04
                        new_w, new_h = int(w * scale), int(h * scale)
                        scaled = im.resize((new_w, new_h), Image.Resampling.BILINEAR)
                        aug_im = Image.new("RGB", (w, h), (128, 128, 128))
                        paste_x = (w - new_w) // 2 + int(w * 0.02 * (np.random.rand() - 0.5))
                        paste_y = (h - new_h) // 2 + int(h * 0.02 * (np.random.rand() - 0.5))
                        aug_im.paste(scaled, (paste_x, paste_y))
                        suffix = "_isoscale"
                    else:
                        # 3. Photometric jitter (brightness / contrast)
                        bright = ImageEnhance.Brightness(im).enhance(0.92 + 0.16 * np.random.rand())
                        aug_im = ImageEnhance.Contrast(bright).enhance(0.94 + 0.12 * np.random.rand())
                        suffix = "_photometric"

                    aug_name = f"{src_f.stem}_aug{gen_idx:03d}{suffix}.jpg"
                    dst_aug = stage_train_aug / c / aug_name
                    aug_im.save(dst_aug, quality=92)
                    aug_counts[c] += 1
            except Exception as e:
                continue

    # 7. Copy validation set cleanly from cleaned_v1
    valid_counts = {c: 0 for c in CLASSES}
    for c in CLASSES:
        v_src = CLEANED_VALID_DIR / c
        if v_src.exists():
            for f in v_src.glob("*.*"):
                shutil.copy2(f, stage_valid / c / f.name)
                valid_counts[c] += 1

    # 8. Summary Table
    print("\n" + "=" * 90)
    print(f"{'Dáng Người (Class)':20s} | {'Train Cũ':10s} | {'Thêm Mới':10s} | {'Gốc Sạch':10s} | {'Augmented':10s} | {'Tổng Train':10s} | {'Valid':8s}")
    print("-" * 90)
    for c in CLASSES:
        print(f"{c:20s} | {baseline_counts[c]:10d} | {added_counts[c]:10d} | {total_orig_counts[c]:10d} | {aug_counts[c]:10d} | {total_orig_counts[c]+aug_counts[c]:10d} | {valid_counts[c]:8d}")
    print("-" * 90)
    print(f"{'TỔNG CỘNG':20s} | {sum(baseline_counts.values()):10d} | {sum(added_counts.values()):10d} | {tot_orig:10d} | {sum(aug_counts.values()):10d} | {sum(total_orig_counts.values())+sum(aug_counts.values()):10d} | {sum(valid_counts.values()):8d}")
    print("=" * 90)

    # 9. Save metadata json
    meta = {
        "dataset_name": "enriched_v2",
        "description": "Cleaned and audited dataset for ResNet18 V2",
        "baseline_train_count": sum(baseline_counts.values()),
        "added_candidates_count": sum(added_counts.values()),
        "total_original_train": tot_orig,
        "total_augmented_train": sum(total_orig_counts.values()) + sum(aug_counts.values()),
        "validation_count": sum(valid_counts.values()),
        "classes": CLASSES,
        "class_breakdown": {
            c: {
                "original": total_orig_counts[c],
                "augmented": aug_counts[c],
                "total_train": total_orig_counts[c] + aug_counts[c],
                "valid": valid_counts[c]
            }
            for c in CLASSES
        },
        "excluded_candidates_count": excluded_count,
        "pending_review_count": pending_count,
        "user_reviewed": bool(user_decisions)
    }
    with open(ENRICHED_DIR / "dataset_summary.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    print(f"\n[OK] enriched_v2 da san sang tai: {ENRICHED_DIR}")

if __name__ == "__main__":
    prepare_dataset()
