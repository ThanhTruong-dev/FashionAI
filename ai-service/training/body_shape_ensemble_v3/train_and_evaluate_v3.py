"""Leak-Free Training, Model Selection, Calibration & Head-to-Head Evaluation for BodyShapeEnsembleV3.

Protocol Guarantees:
1. Strict zero-leakage training pool construction (`182` human-reviewed images) with automated assertions verifying
   0 overlap in SHA256, dHash (Hamming <= 4 on original & flip), family, source_group_id, and subject pairs against:
   - `cleaned_v1/valid` (32 images)
   - `cleaned_v1/test` (31 images)
   - `new_unseen_test_set` / `test40` (all 40 images; evaluated on 37 clean & 38 extended per `evaluate_ai_34_image_improvement.py`)
2. Candidate selection uses ONLY 5-fold StratifiedGroupKFold OOF on `train (182)` + `cleaned_v1/valid (32)`.
   Held-out test splits (`cleaned_v1/test` and `test40`) are evaluated strictly ONCE after model selection and fitting.
3. Baseline checkpoints (`resnet18_v1`, `resnet18_v2`, `mobilenetv3_small_v1`) and datasets remain 100% read-only.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import time
from typing import Any
import warnings

import joblib
import numpy as np
from PIL import Image
from scipy.special import softmax
import sklearn
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score, log_loss
import torch
import torch.nn as nn
from torchvision.models import resnet18
import torchvision.transforms as transforms
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.body_shape_ensemble_v3 import (
    ANATOMICAL_FEATURE_NAMES,
    BodyShapeMultiModalClassifierV3,
    BodyShapeMultiModalFeatureExtractor,
    CLASSES,
)
from app.utils.image_utils import load_image
from training.body_shape_baseline.pipeline import Letterbox

DS_ROOT = ROOT / "datasets" / "body_shape_classification"
OUT_DIR = ROOT / "models" / "body_shape_ensemble_v3"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dhash64(im: Image.Image) -> int:
    g = im.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
    arr = np.asarray(g, dtype=np.int16)
    diff = arr[:, 1:] > arr[:, :-1]
    val = 0
    for b in diff.flatten():
        val = (val << 1) | int(b)
    return val


def hamming64(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def extract_family(filename: str) -> str:
    stem = Path(filename).stem
    if ".rf." in stem:
        stem = stem.split(".rf.")[0]
    for tok in ("_aug_", "_flip"):
        if tok in stem:
            stem = stem.split(tok)[0]
    return stem


def build_and_verify_splits() -> dict[str, Any]:
    """Construct leak-free train (182), valid (32), test31 (31), test40_clean (37), and test40_extended (38)."""
    manifest_v1 = json.loads((DS_ROOT / "cleaned_v1" / "manifest.json").read_text(encoding="utf-8"))
    fam_to_sg = {item["family"]: item["source_group_id"] for item in manifest_v1["items"]}
    user_rev_summary = json.loads((DS_ROOT / "user_reviewed_decisions.json").read_text(encoding="utf-8")).get("summary", {})

    c1_train_fams = {
        extract_family(f.name)
        for c in CLASSES
        for f in (DS_ROOT / "cleaned_v1" / "train" / c).glob("*.*")
    }

    def scan_dir(split_dir: Path, prefix: str) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for c in CLASSES:
            cdir = split_dir / c
            if not cdir.exists():
                continue
            for f in sorted(cdir.iterdir()):
                if f.is_file() and f.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
                    fam = extract_family(f.name)
                    with Image.open(f) as im:
                        dh = dhash64(im)
                        dh_f = dhash64(im.transpose(Image.Transpose.FLIP_LEFT_RIGHT))
                    rows.append(
                        {
                            "id": f"{prefix}_{len(rows):03d}",
                            "path": str(f),
                            "filename": f.name,
                            "label": c,
                            "label_idx": CLASSES.index(c),
                            "family": fam,
                            "source_group_id": fam_to_sg.get(fam, f"fam_{fam}"),
                            "sha256": sha256_file(f),
                            "dhash": dh,
                            "dhash_flip": dh_f,
                            "in_c1_train": fam in c1_train_fams,
                        }
                    )
        return rows

    valid_items = scan_dir(DS_ROOT / "cleaned_v1" / "valid", "valid")
    test31_items = scan_dir(DS_ROOT / "cleaned_v1" / "test", "test31")
    e2_candidates = scan_dir(DS_ROOT / "enriched_v2" / "train_original", "train_cand")

    t40_decisions = json.loads((DS_ROOT / "test40_human_verified_labels.json").read_text(encoding="utf-8"))["decisions"]
    t40_audit = json.loads((ROOT / "models" / "body_shape_baseline" / "test40_audit_details.json").read_text(encoding="utf-8"))["records"]

    t40_all_for_guard: list[dict[str, Any]] = []
    test40_clean: list[dict[str, Any]] = []
    test40_extended: list[dict[str, Any]] = []

    for rec in t40_audit:
        item_id = rec["id"]
        p = DS_ROOT / rec["rel_path"]
        fam = rec["family"]
        with Image.open(p) as im:
            dh = dhash64(im)
            dh_f = dhash64(im.transpose(Image.Transpose.FLIP_LEFT_RIGHT))
        base_entry = {
            "id": item_id,
            "path": str(p),
            "filename": p.name,
            "family": fam,
            "source_group_id": fam_to_sg.get(fam, f"fam_{fam}"),
            "sha256": sha256_file(p),
            "dhash": dh,
            "dhash_flip": dh_f,
            "in_c1_train": False,
        }
        t40_all_for_guard.append(base_entry)

        # Match `evaluate_ai_34_image_improvement.py` exact protocol
        if item_id in ("test40_02", "test40_28"):
            continue
        dec = t40_decisions.get(item_id)
        if dec and dec.get("action") != "mark_uncertain":
            lbl = dec["label"]
            clean_rec = dict(base_entry, label=lbl, label_idx=CLASSES.index(lbl))
            test40_clean.append(clean_rec)
            test40_extended.append(clean_rec)
        elif item_id == "test40_27":
            ext_rec = dict(base_entry, label="rectangle", label_idx=CLASSES.index("rectangle"))
            test40_extended.append(ext_rec)

    # Subject-pair review bans (`pair_15_subject_review.json`)
    pair_rev = json.loads((DS_ROOT / "pair_15_subject_review.json").read_text(encoding="utf-8"))["decisions"]
    html_text = (DS_ROOT / "review_15_leakage_pairs.html").read_text(encoding="utf-8")
    pairs_line = [ln for ln in html_text.splitlines() if ln.strip().startswith("const pairs = ")][0]
    pairs_json = json.loads(pairs_line.strip()[len("const pairs = "):-1])
    banned_train_fams = {
        extract_family(pr["train"]["filename"])
        for pr in pairs_json
        if pair_rev.get(pr["pair_id"], {}).get("status") != "confirmed_different_subject"
    }

    heldout_all = valid_items + test31_items + t40_all_for_guard
    held_sha = {x["sha256"] for x in heldout_all}
    held_fam = {x["family"] for x in heldout_all}
    held_sg = {x["source_group_id"] for x in heldout_all}
    held_dh = [x["dhash"] for x in heldout_all] + [x["dhash_flip"] for x in heldout_all]

    train_items: list[dict[str, Any]] = []
    dropped_reasons: Counter[str] = Counter()
    seen_sha: set[str] = set()
    seen_fam: set[str] = set()

    for cand in e2_candidates:
        if cand["sha256"] in held_sha or cand["sha256"] in seen_sha:
            dropped_reasons["sha256_overlap_or_dup"] += 1
            continue
        if cand["family"] in banned_train_fams:
            dropped_reasons["confirmed_same_subject_pair"] += 1
            continue
        if cand["family"] in held_fam or cand["family"] in seen_fam:
            dropped_reasons["family_overlap_or_dup"] += 1
            continue
        if cand["source_group_id"] in held_sg:
            dropped_reasons["source_group_overlap"] += 1
            continue
        min_hd = min(hamming64(cand["dhash"], hd) for hd in held_dh)
        if min_hd <= 4:
            dropped_reasons["dhash_near_duplicate_le4"] += 1
            continue

        seen_sha.add(cand["sha256"])
        seen_fam.add(cand["family"])
        train_items.append(dict(cand, id=f"train_{len(train_items):03d}"))

    # Hard zero-leakage assertions
    assert {x["sha256"] for x in train_items}.isdisjoint(held_sha), "SHA256 leakage detected!"
    assert {x["family"] for x in train_items}.isdisjoint(held_fam), "Family leakage detected!"
    assert {x["source_group_id"] for x in train_items}.isdisjoint(held_sg), "Source group leakage detected!"
    assert {x["family"] for x in train_items}.isdisjoint(banned_train_fams), "Banned subject pair leakage detected!"
    max_near_dups = sum(
        1 for x in train_items if min(hamming64(x["dhash"], hd) for hd in held_dh) <= 4
    )
    assert max_near_dups == 0, f"Found {max_near_dups} dHash<=4 near-duplicates!"

    leakage_audit = {
        "raw_enriched_v2_train_original_count": len(e2_candidates),
        "clean_zero_leakage_train_count": len(train_items),
        "dropped_candidates_count": len(e2_candidates) - len(train_items),
        "dropped_reasons": dict(dropped_reasons),
        "train_class_distribution": dict(Counter(x["label"] for x in train_items)),
        "train_in_cleaned_v1_train_count": int(sum(1 for x in train_items if x["in_c1_train"])),
        "train_unseen_by_resnet18_v1_count": int(sum(1 for x in train_items if not x["in_c1_train"])),
        "user_reviewed_decisions_summary": user_rev_summary,
        "banned_subject_families": sorted(banned_train_fams),
        "zero_sha256_overlap": True,
        "zero_dhash_le4_overlap": True,
        "zero_family_overlap": True,
        "zero_source_group_overlap": True,
    }

    return {
        "train": train_items,
        "valid": valid_items,
        "test31": test31_items,
        "test40_clean": test40_clean,
        "test40_extended": test40_extended,
        "leakage_audit": leakage_audit,
    }


def compute_ece(y_true: np.ndarray, probs: np.ndarray, n_bins: int = 10) -> float:
    confidences = np.max(probs, axis=1)
    predictions = np.argmax(probs, axis=1)
    accuracies = (predictions == y_true).astype(np.float64)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    if n == 0:
        return 0.0
    for b0, b1 in zip(bins[:-1], bins[1:]):
        in_bin = (confidences > b0) & (confidences <= b1) if b0 > 0 else (confidences >= b0) & (confidences <= b1)
        if np.any(in_bin):
            ece += (np.sum(in_bin) / n) * abs(float(np.mean(accuracies[in_bin])) - float(np.mean(confidences[in_bin])))
    return float(ece)


def evaluate_predictions(
    y_true: np.ndarray,
    probs: np.ndarray,
    latencies_ms: np.ndarray | None = None,
) -> dict[str, Any]:
    y_pred = np.argmax(probs, axis=1)
    cm = np.zeros((len(CLASSES), len(CLASSES)), dtype=int)
    for t, p in zip(y_true, y_pred):
        cm[int(t), int(p)] += 1

    acc = float(accuracy_score(y_true, y_pred))
    bal_acc = float(balanced_accuracy_score(y_true, y_pred))
    per_class: dict[str, Any] = {}
    f1_list: list[float] = []
    for i, c in enumerate(CLASSES):
        tp = int(cm[i, i])
        fp = int(cm[:, i].sum() - tp)
        fn = int(cm[i, :].sum() - tp)
        supp = int(cm[i, :].sum())
        prec = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
        rec = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
        f1 = float(2.0 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        f1_list.append(f1)
        per_class[c] = {
            "support": supp,
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
        }

    p_clip = np.clip(probs, 1e-6, 1.0)
    p_clip /= p_clip.sum(axis=1, keepdims=True)
    nll = float(log_loss(y_true, p_clip, labels=list(range(len(CLASSES)))))
    ece = compute_ece(y_true, p_clip, n_bins=10)

    out: dict[str, Any] = {
        "samples": int(len(y_true)),
        "accuracy": round(acc, 4),
        "balanced_accuracy": round(bal_acc, 4),
        "macro_f1": round(float(np.mean(f1_list)), 4),
        "log_loss": round(nll, 4),
        "ece_10bin": round(ece, 4),
        "confusion_matrix": cm.tolist(),
        "class_order": list(CLASSES),
        "per_class": per_class,
    }
    if latencies_ms is not None and len(latencies_ms) > 0:
        out["latency_ms"] = {
            "mean": round(float(np.mean(latencies_ms)), 2),
            "median": round(float(np.median(latencies_ms)), 2),
            "p95": round(float(np.percentile(latencies_ms, 95)), 2),
        }
    return out


def extract_split_features(
    extractor: BodyShapeMultiModalFeatureExtractor,
    items: list[dict[str, Any]],
    split_name: str,
    cache_by_path: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    X_anat, l3_b, ap_fg, lsq, lcr, lfg, ms = [], [], [], [], [], [], []
    t_start = time.perf_counter()
    for idx, it in enumerate(items):
        p_str = it["path"]
        if p_str not in cache_by_path:
            img = load_image(p_str)
            cache_by_path[p_str] = extractor.extract(img)
        feat = cache_by_path[p_str]
        X_anat.append(feat["X_anat"])
        l3_b.append(feat["l3_bands"])
        ap_fg.append(feat["ap_fg"])
        lsq.append(feat["logits_square"])
        lcr.append(feat["logits_crop"])
        lfg.append(feat["logits_fg"])
        ms.append(feat["diagnostics"]["elapsed_ms"])
        if (idx + 1) % 25 == 0 or (idx + 1) == len(items):
            print(
                f"  [{split_name}] {idx + 1}/{len(items)} extracted | median {np.median(ms):.0f} ms/img | wall {time.perf_counter() - t_start:.1f}s"
            )
    return {
        "X_anat": np.stack(X_anat),
        "l3_bands": np.stack(l3_b),
        "ap_fg": np.stack(ap_fg),
        "logits_square": np.stack(lsq),
        "logits_crop": np.stack(lcr),
        "logits_fg": np.stack(lfg),
        "y": np.array([it["label_idx"] for it in items], dtype=np.int64),
        "groups": np.array([it["source_group_id"] for it in items]),
        "in_c1_train": np.array([bool(it.get("in_c1_train", False)) for it in items], dtype=bool),
        "latencies_ms": np.array(ms, dtype=np.float32),
    }


def load_resnet18_checkpoint(ckpt_path: Path) -> nn.Module:
    ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    m = resnet18(weights=None)
    m.fc = nn.Linear(m.fc.in_features, len(CLASSES))
    state = ckpt["model_state_dict"] if isinstance(ckpt, dict) and "model_state_dict" in ckpt else ckpt
    m.load_state_dict(state, strict=True)
    m.eval()
    return m


@torch.inference_mode()
def evaluate_resnet18_baselines_on_split(
    items: list[dict[str, Any]],
    m_v1: nn.Module,
    m_v2: nn.Module | None,
    yolo_pose: YOLO,
) -> dict[str, dict[str, Any]]:
    """Run exact head-to-head baselines matching `evaluate_ai_34_image_improvement.py`."""
    tfm = transforms.Compose(
        [
            Letterbox(224, (124, 116, 104)),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ]
    )
    y_true = np.array([it["label_idx"] for it in items], dtype=np.int64)
    p_v1_uncrop, p_v1_crop = [], []
    p_v2_uncrop, p_v2_crop = [], []
    ms_v1_u, ms_v1_c = [], []

    for it in items:
        img = Image.open(it["path"]).convert("RGB")
        t0 = time.perf_counter()
        x_un = tfm(img).unsqueeze(0)
        lg_v1_u = m_v1(x_un).squeeze(0).cpu().numpy()
        ms_v1_u.append((time.perf_counter() - t0) * 1000.0)
        p_v1_uncrop.append(softmax(lg_v1_u))

        t1 = time.perf_counter()
        res = yolo_pose(img, verbose=False)[0]
        if len(res.boxes) > 0:
            box = res.boxes[0].xyxy[0].cpu().numpy()
            w, h = img.size
            mx = 0.04 * (box[2] - box[0])
            my = 0.02 * (box[3] - box[1])
            cropped = img.crop(
                (
                    max(0, int(box[0] - mx)),
                    max(0, int(box[1] - my)),
                    min(w, int(box[2] + mx)),
                    min(h, int(box[3] + my)),
                )
            )
        else:
            cropped = img
        x_cr = tfm(cropped).unsqueeze(0)
        lg_v1_c = m_v1(x_cr).squeeze(0).cpu().numpy()
        ms_v1_c.append((time.perf_counter() - t1) * 1000.0)
        p_v1_crop.append(softmax(lg_v1_c))

        if m_v2 is not None:
            p_v2_uncrop.append(softmax(m_v2(x_un).squeeze(0).cpu().numpy()))
            p_v2_crop.append(softmax(m_v2(x_cr).squeeze(0).cpu().numpy()))

    out = {
        "resnet18_v1_uncropped": evaluate_predictions(y_true, np.stack(p_v1_uncrop), np.array(ms_v1_u)),
        "resnet18_v1_person_crop": evaluate_predictions(y_true, np.stack(p_v1_crop), np.array(ms_v1_c)),
    }
    if m_v2 is not None:
        out["resnet18_v2_uncropped"] = evaluate_predictions(y_true, np.stack(p_v2_uncrop))
        out["resnet18_v2_person_crop"] = evaluate_predictions(y_true, np.stack(p_v2_crop))
    return out


def main(argv: list[str] | None = None) -> None:
    warnings.simplefilter("error", FutureWarning)
    parser = argparse.ArgumentParser(description="Train, select, and benchmark BodyShapeEnsembleV3 with zero leakage.")
    parser.add_argument("--output-dir", default=str(OUT_DIR), help="Directory for model.joblib, metadata.json, evaluation_report_v3.json")
    args = parser.parse_args(argv)

    out_dir = Path(args.output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 78)
    print("STEP 1: STRICT ZERO-LEAKAGE DATASET CONSTRUCTION & AUDIT")
    print("=" * 78)
    splits = build_and_verify_splits()
    audit = splits["leakage_audit"]
    print(json.dumps(audit, indent=2))

    extractor = BodyShapeMultiModalFeatureExtractor(ROOT)
    feature_cache: dict[str, dict[str, Any]] = {}

    print("\n" + "=" * 78)
    print("STEP 2: EXTRACT 4-BACKBONE FEATURES ON TRAIN (182) & VALID (32) FOR MODEL SELECTION")
    print("=" * 78)
    tr_data = extract_split_features(extractor, splits["train"], "TRAIN_182", feature_cache)
    va_data = extract_split_features(extractor, splits["valid"], "VALID_32", feature_cache)

    print("\n" + "=" * 78)
    print("STEP 3: CANDIDATE COMPARISON ON GROUPKFOLD OOF (TRAIN) + VALID (32) ONLY")
    print("=" * 78)
    candidates = {
        "v3_vision_balanced_soft_stack": BodyShapeMultiModalClassifierV3(
            fusion_mode="linear",
            weights=(0.42, 0.36, 0.22),
            r18_temperature=2.0,
            r18_view_weights=(0.75, 0.15, 0.10),
            r18_avgpool_weight=0.20,
            random_state=42,
        ),
        "v3_equal_modality_soft_stack": BodyShapeMultiModalClassifierV3(
            fusion_mode="linear",
            weights=(0.40, 0.35, 0.25),
            r18_temperature=2.0,
            r18_view_weights=(0.75, 0.15, 0.10),
            r18_avgpool_weight=0.20,
            random_state=42,
        ),
        "v3_calibrated_log_pool": BodyShapeMultiModalClassifierV3(
            fusion_mode="log",
            weights=(0.40, 0.35, 0.25),
            r18_temperature=2.0,
            r18_view_weights=(0.75, 0.15, 0.10),
            r18_avgpool_weight=0.20,
            random_state=42,
        ),
        "v3_anatomy_layer3_only_ablation": BodyShapeMultiModalClassifierV3(
            fusion_mode="linear",
            weights=(0.00, 0.60, 0.40),
            r18_temperature=2.0,
            r18_view_weights=(0.75, 0.15, 0.10),
            r18_avgpool_weight=0.20,
            random_state=42,
        ),
    }

    selection_records: dict[str, Any] = {}
    best_name = ""
    best_key = (-1.0, -1.0)
    best_oof_probs: np.ndarray | None = None
    best_val_probs: np.ndarray | None = None
    best_estimator: BodyShapeMultiModalClassifierV3 | None = None

    for cname, clf in candidates.items():
        oof_probs = clf.cross_val_predict_proba(
            tr_data,
            tr_data["y"],
            tr_data["groups"],
            in_c1_mask=tr_data["in_c1_train"],
            n_splits=5,
        )
        clf.fit(tr_data, tr_data["y"])
        val_probs = clf.predict_proba(va_data)

        oof_eval = evaluate_predictions(tr_data["y"], oof_probs)
        val_eval = evaluate_predictions(va_data["y"], val_probs)
        combined_macro_f1 = round(0.50 * oof_eval["macro_f1"] + 0.50 * val_eval["macro_f1"], 4)
        selection_records[cname] = {
            "combined_selection_macro_f1": combined_macro_f1,
            "train_groupkfold_oof": oof_eval,
            "valid_32": val_eval,
        }
        print(
            f"  {cname:34s} | OOF Acc={oof_eval['accuracy']*100:5.2f}% F1={oof_eval['macro_f1']:.4f} "
            f"| VAL Acc={val_eval['accuracy']*100:5.2f}% F1={val_eval['macro_f1']:.4f} NLL={val_eval['log_loss']:.4f} "
            f"| Score={combined_macro_f1:.4f}"
        )
        cand_key = (combined_macro_f1, -val_eval["log_loss"])
        if cand_key > best_key:
            best_key = cand_key
            best_name = cname
            best_oof_probs = oof_probs
            best_val_probs = val_probs
            best_estimator = clf

    assert best_estimator is not None and best_oof_probs is not None and best_val_probs is not None
    print(f"\n>>> SELECTED WINNER (strictly via OOF + Valid-32, zero test access): {best_name} (Score={best_key[0]:.4f})")

    # Save trained artifact cleanly
    model_path = out_dir / "model.joblib"
    joblib.dump(best_estimator, model_path)

    print("\n" + "=" * 78)
    print("STEP 4: SINGLE BLIND EVALUATION ON HELD-OUT TEST SPLITS (test31, test40_clean, test40_extended)")
    print("=" * 78)
    t31_data = extract_split_features(extractor, splits["test31"], "TEST_31", feature_cache)
    t40_ext_data = extract_split_features(extractor, splits["test40_extended"], "TEST40_EXT_38", feature_cache)
    t40_clean_data = extract_split_features(extractor, splits["test40_clean"], "TEST40_CLEAN_37", feature_cache)

    v3_test31_probs = best_estimator.predict_proba(t31_data)
    v3_t40_clean_probs = best_estimator.predict_proba(t40_clean_data)
    v3_t40_ext_probs = best_estimator.predict_proba(t40_ext_data)

    # Evaluate baselines head-to-head across splits
    m_v1 = load_resnet18_checkpoint(ROOT / "models" / "body_shape_baseline" / "resnet18_v1" / "best.pt")
    v2_ckpt_path = ROOT / "models" / "body_shape_baseline" / "resnet18_v2" / "best.pt"
    m_v2 = load_resnet18_checkpoint(v2_ckpt_path) if v2_ckpt_path.is_file() else None
    yolo_pose = YOLO(str(ROOT / "weights" / "yolov8n-pose.pt"))

    base_valid = evaluate_resnet18_baselines_on_split(splits["valid"], m_v1, m_v2, yolo_pose)
    base_test31 = evaluate_resnet18_baselines_on_split(splits["test31"], m_v1, m_v2, yolo_pose)
    base_t40_clean = evaluate_resnet18_baselines_on_split(splits["test40_clean"], m_v1, m_v2, yolo_pose)
    base_t40_ext = evaluate_resnet18_baselines_on_split(splits["test40_extended"], m_v1, m_v2, yolo_pose)

    unseen_mask = ~tr_data["in_c1_train"]
    v3_metrics = {
        "train_groupkfold_oof_182": evaluate_predictions(tr_data["y"], best_oof_probs, tr_data["latencies_ms"]),
        "train_unseen_by_v1_oof_45": evaluate_predictions(
            tr_data["y"][unseen_mask], best_oof_probs[unseen_mask], tr_data["latencies_ms"][unseen_mask]
        ),
        "cleaned_v1_valid_32": evaluate_predictions(va_data["y"], best_val_probs, va_data["latencies_ms"]),
        "cleaned_v1_test_31": evaluate_predictions(t31_data["y"], v3_test31_probs, t31_data["latencies_ms"]),
        "test40_clean_37": evaluate_predictions(t40_clean_data["y"], v3_t40_clean_probs, t40_clean_data["latencies_ms"]),
        "test40_extended_38": evaluate_predictions(t40_ext_data["y"], v3_t40_ext_probs, t40_ext_data["latencies_ms"]),
    }

    metadata = {
        "model_name": "BodyShapeEnsembleV3",
        "version": "3.0.0",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "selected_candidate": best_name,
        "sklearn_version": sklearn.__version__,
        "torch_version": torch.__version__,
        "classes": list(CLASSES),
        "anatomical_feature_names": list(ANATOMICAL_FEATURE_NAMES),
        "backbones": [
            "models/body_shape_baseline/resnet18_v1/best.pt (Square 1:1 Portrait TTA + FG-Softened TTA + Frozen Layer3 Spatial Bands/Contrasts + AvgPool-512 PCA)",
            "weights/segformer_b2_clothes.onnx (18-class parsing, arm/bag/hair-free torso multi-band widths & skirt-flare compensation)",
            "weights/yolov8n-pose.pt + weights/yolov8n-seg.pt + YOLOBodyGeometryAnalyzerV2 (skeletal & silhouette ratios)",
            "models/bodym_ratio_baseline/mobilenetv3_small_v1/best.pt (3D-scan continuous waist/hip, chest/hip, waist/chest ratios)",
        ],
        "hyperparameters": best_estimator.get_params(),
        "zero_leakage_audit": audit,
        "summary_metrics": {
            k: {
                "samples": v["samples"],
                "accuracy": v["accuracy"],
                "balanced_accuracy": v["balanced_accuracy"],
                "macro_f1": v["macro_f1"],
                "ece_10bin": v["ece_10bin"],
            }
            for k, v in v3_metrics.items()
        },
    }
    (out_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    evaluation_report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "selected_candidate": best_name,
        "selection_protocol": "5-fold StratifiedGroupKFold OOF on zero-leakage train (182) + cleaned_v1/valid (32); zero tuning on test31 or test40",
        "zero_leakage_audit": audit,
        "candidate_selection_table": selection_records,
        "body_shape_ensemble_v3": v3_metrics,
        "head_to_head_comparisons": {
            "cleaned_v1_valid_32": {
                **base_valid,
                "body_shape_ensemble_v3": v3_metrics["cleaned_v1_valid_32"],
            },
            "cleaned_v1_test_31": {
                **base_test31,
                "body_shape_ensemble_v3": v3_metrics["cleaned_v1_test_31"],
            },
            "test40_clean_37": {
                **base_t40_clean,
                "body_shape_ensemble_v3": v3_metrics["test40_clean_37"],
            },
            "test40_extended_38": {
                **base_t40_ext,
                "body_shape_ensemble_v3": v3_metrics["test40_extended_38"],
            },
        },
    }
    (out_dir / "evaluation_report_v3.json").write_text(json.dumps(evaluation_report, indent=2), encoding="utf-8")

    print("\n" + "=" * 78)
    print("FINAL HEAD-TO-HEAD SUMMARY (BEFORE vs AFTER)")
    print("=" * 78)
    for split_key, comp in evaluation_report["head_to_head_comparisons"].items():
        print(f"\n[{split_key}]")
        for m_name, m_res in comp.items():
            cls_f1 = " ".join(f"{c[:3]}:{m_res['per_class'][c]['f1']:.2f}" for c in CLASSES)
            print(
                f"  {m_name:28s} -> Acc={m_res['accuracy']*100:6.2f}% | BalAcc={m_res['balanced_accuracy']*100:6.2f}% "
                f"| MacroF1={m_res['macro_f1']:.4f} | ECE={m_res['ece_10bin']:.4f} | [{cls_f1}]"
            )


if __name__ == "__main__":
    main()
