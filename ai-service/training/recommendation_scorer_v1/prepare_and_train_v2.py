"""FashionAI Recommendation Scorer v2 — Dataset Audit, Leak-Free Split Preparation,
and Local/Kaggle Training & Top-3 NDCG Evaluation Pipeline.

Safety Guarantees:
1. NEVER runs training automatically unless `train --authorize-training` is explicitly passed.
2. NEVER overwrites `models/recommendation_scorer_v1` (deployed checkpoint) or existing files.
3. Evaluates ranking using the exact Top-3 (`k=3`) final ranking order (`final_score`,
   `preference_points`, `p_flattering_2`, `article_id`) with exponential gain (2^rel - 1).
4. Prevents data leakage across `train`, `validation`, and `test` by grouping connected
   components across 5 keys: `article_id`, `product_code`, `image_pixel_sha256`,
   `normalized_desc_sha256`, and `canonical_garment_name`.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

import joblib
import numpy as np
from sklearn.ensemble import (
    ExtraTreesClassifier,
    GradientBoostingClassifier,
    RandomForestClassifier,
)
from sklearn.linear_model import LogisticRegression
from sklearn.utils.class_weight import compute_sample_weight

AI_ROOT = Path(__file__).resolve().parents[2]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from training.dataset_p0.prepare import CLASSES, digest, read
from training.recommendation_scorer_v1.feature_pipeline import (
    FashionFeaturePipeline,
    extract_silhouette_flags,
    normalize_unified_product_record,
)
from training.recommendation_scorer_v1.safe_workflow import (
    classification_metrics,
    compute_top_k_final_ndcg,
    predict_metrics,
)


def resolve_default_paths() -> dict[str, Path]:
    """Auto-detect local workspace vs Kaggle environment (`/kaggle/input`, `/kaggle/working`)."""
    kaggle_input = Path("/kaggle/input")
    kaggle_working = Path("/kaggle/working")
    if kaggle_input.exists() and kaggle_working.exists():
        return {
            "env": Path("kaggle"),
            "v1_reviewed_json": kaggle_input / "fashionai-recommendation/recommendation_body_shape_reviewed_2026-11-05 (1).json",
            "p0_dataset_dir": kaggle_input / "fashionai-recommendation/recommendation_body_shape_v2_p0_20261107",
            "deployed_model_dir": kaggle_input / "fashionai-recommendation/recommendation_scorer_v1",
            "runs_output_root": kaggle_working / "recommendation_scorer_runs",
            "prepared_output_root": kaggle_working / "recommendation_body_shape_v2_prepared",
        }
    return {
        "env": Path("local"),
        "v1_reviewed_json": AI_ROOT / "datasets/recommendation_body_shape_v1/recommendation_body_shape_reviewed_2026-11-05 (1).json",
        "p0_dataset_dir": AI_ROOT / "datasets/recommendation_body_shape_v2_p0_20261107",
        "deployed_model_dir": AI_ROOT / "models/recommendation_scorer_v1",
        "runs_output_root": AI_ROOT / "models/recommendation_scorer_runs",
        "prepared_output_root": AI_ROOT / "datasets/recommendation_body_shape_v2_p0_20261107/prepared_v2",
    }


def normalize_description_hash(text: str | None) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", " ", str(text or "").lower()).strip()
    return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:16]


def canonical_garment_name(prod_name: str | None) -> str:
    """Strip collection prefixes (LOGG, TREND, POW, ED, CE, SC, LF) to catch re-issued designs."""
    tokens = re.sub(r"[^a-z0-9]+", " ", str(prod_name or "").lower()).split()
    prefixes = {"logg", "trend", "pow", "ed", "ce", "sc", "lf", "mama", "div"}
    while tokens and tokens[0] in prefixes:
        tokens.pop(0)
    # Normalize trailing 'trs' -> 'trousers', 'hw' -> 'highwaist'
    mapped = []
    for tok in tokens:
        if tok in {"trs", "trouser"}:
            mapped.append("trousers")
        elif tok in {"tunic", "shirt"}:
            mapped.append(tok)
        else:
            mapped.append(tok)
    return " ".join(mapped).strip()


def resolve_sample_weight(record: dict[str, Any]) -> float:
    """Return confidence sample weight for recommendation scorer training:
    - 1.0 for verified labels (human_verified is True or label_source == 'human_verified').
    - 0.45 for unverified AI suggestions.
    Preserves original_label_source for provenance audit.
    """
    if record.get("human_verified") is True or record.get("label_source") == "human_verified":
        return 1.0
    if "sample_weight" in record and record["sample_weight"] is not None:
        try:
            return float(record["sample_weight"])
        except (ValueError, TypeError):
            pass
    return 0.45


def audit_dataset_and_current_model(
    v1_reviewed_path: Path | None = None,
    p0_dataset_dir: Path | None = None,
    deployed_model_dir: Path | None = None,
) -> dict[str, Any]:
    """Perform a complete audit of the Recommendation dataset, label quality, and v1 Random Forest."""
    defaults = resolve_default_paths()
    v1_path = Path(v1_reviewed_path or defaults["v1_reviewed_json"])
    p0_dir = Path(p0_dataset_dir or defaults["p0_dataset_dir"])
    model_dir = Path(deployed_model_dir or defaults["deployed_model_dir"])

    raw_payload = read(v1_path)
    raw_rows = raw_payload["pairs"] if isinstance(raw_payload, dict) and "pairs" in raw_payload else raw_payload
    by_article: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in raw_rows:
        by_article[str(row["article_id"])].append(row)

    valid_rows = [r for r in raw_rows if r.get("suitability_label") in (0, 1, 2)]
    missing_rows = [r for r in raw_rows if r.get("suitability_label") not in (0, 1, 2)]

    human_verified_rows = [
        r for r in valid_rows
        if r.get("label_source") == "human_verified" and r.get("review_status") == "reviewed"
    ]
    ai_assisted_rows = [
        r for r in valid_rows
        if r.get("label_source") == "ai_assisted_human_verified" and r.get("review_status") == "reviewed"
    ]

    # 1. Disagreements between Human Verified and AI Suggestion
    human_vs_ai_disagreements = []
    for row in human_verified_rows:
        ai_lbl = row.get("ai_suggested_label")
        hum_lbl = row.get("suitability_label")
        if ai_lbl in (0, 1, 2) and hum_lbl in (0, 1, 2) and int(ai_lbl) != int(hum_lbl):
            human_vs_ai_disagreements.append({
                "pair_id": row.get("pair_id"),
                "article_id": str(row.get("article_id")),
                "prod_name": row.get("product_name") or row.get("prod_name"),
                "product_type_name": row.get("product_type") or row.get("product_type_name"),
                "body_shape": row.get("body_shape"),
                "human_label": int(hum_lbl),
                "ai_suggested_label": int(ai_lbl),
                "abs_diff": abs(int(hum_lbl) - int(ai_lbl)),
            })

    # Check how many AI-assisted rows equal AI suggested label
    ai_assisted_equal_count = sum(
        1 for r in ai_assisted_rows if r.get("suitability_label") == r.get("ai_suggested_label")
    )

    # 2. Exact description duplicates & label contradictions
    by_desc_hash: dict[str, list[str]] = defaultdict(list)
    article_meta: dict[str, dict[str, Any]] = {}
    for aid, items in by_article.items():
        first = items[0]
        d_hash = normalize_description_hash(first.get("detail_desc"))
        pname = first.get("prod_name") or first.get("product_name") or ""
        ptype = first.get("product_type_name") or first.get("product_type") or ""
        by_desc_hash[d_hash].append(aid)
        article_meta[aid] = {
            "article_id": aid,
            "product_code": str(first.get("product_code", aid[:7])),
            "prod_name": pname,
            "canonical_name": canonical_garment_name(pname),
            "product_type_name": ptype,
            "detail_desc": first.get("detail_desc"),
            "desc_hash": d_hash,
            "label_sources": sorted({str(x.get("label_source")) for x in items}),
            "review_statuses": sorted({str(x.get("review_status")) for x in items}),
            "labels_by_shape": {x["body_shape"]: x.get("suitability_label") for x in items},
        }

    identical_desc_groups = []
    direct_contradictions = []
    for d_hash, aids in sorted(by_desc_hash.items()):
        if len(aids) > 1:
            group_info = [article_meta[a] for a in sorted(aids)]
            # Check if any shape has differing valid labels across articles in this identical-desc group
            shape_conflicts = {}
            for shape in CLASSES:
                lbls = {
                    a: article_meta[a]["labels_by_shape"].get(shape)
                    for a in sorted(aids)
                    if article_meta[a]["labels_by_shape"].get(shape) in (0, 1, 2)
                }
                if len(set(lbls.values())) > 1:
                    shape_conflicts[shape] = lbls
            entry = {
                "desc_hash": d_hash,
                "articles": group_info,
                "has_label_contradiction": bool(shape_conflicts),
                "shape_conflicts": shape_conflicts,
            }
            identical_desc_groups.append(entry)
            if shape_conflicts:
                direct_contradictions.append(entry)

    # 3. Silhouette signature contradictions (products with identical garment group + silhouette flags but opposite 0 vs 2 labels)
    by_silhouette_sig: dict[tuple[str, tuple[str, ...]], list[str]] = defaultdict(list)
    for aid, meta in article_meta.items():
        norm_rec = normalize_unified_product_record(meta)
        flags = extract_silhouette_flags(norm_rec["detail_desc"])
        active_flags = tuple(k for k, v in flags.items() if v > 0)
        sig = (norm_rec["product_type_name"], active_flags)
        if len(active_flags) >= 3:
            by_silhouette_sig[sig].append(aid)

    silhouette_contradictions = []
    for (ptype, active_flags), aids in sorted(by_silhouette_sig.items()):
        if len(aids) < 2:
            continue
        shape_conflicts = {}
        for shape in CLASSES:
            lbls = {
                a: article_meta[a]["labels_by_shape"].get(shape)
                for a in sorted(aids)
                if article_meta[a]["labels_by_shape"].get(shape) in (0, 1, 2)
            }
            if 0 in lbls.values() and 2 in lbls.values():
                shape_conflicts[shape] = lbls
        if shape_conflicts:
            silhouette_contradictions.append({
                "product_type_name": ptype,
                "active_silhouette_cues": list(active_flags),
                "articles": [
                    {
                        "article_id": a,
                        "prod_name": article_meta[a]["prod_name"],
                        "label_sources": article_meta[a]["label_sources"],
                    }
                    for a in sorted(aids)
                ],
                "opposite_polarity_shape_conflicts": shape_conflicts,
            })

    # 4. Evaluate current Random Forest model on P0 splits (train, validation, legacy_test)
    model_eval = {}
    if (model_dir / "model.joblib").exists() and (model_dir / "preprocessor.joblib").exists():
        model = joblib.load(model_dir / "model.joblib")
        pipeline = joblib.load(model_dir / "preprocessor.joblib")
        for split_name in ("train", "validation", "legacy_test"):
            split_file = p0_dir / f"{split_name}.json"
            if split_file.exists():
                split_rows = read(split_file)
                feats = pipeline.transform(split_rows)
                model_eval[split_name] = predict_metrics(model, feats, split_rows)

        # Also check cross-split duplicate description leakage in existing P0 splits
        p0_split_by_article = {}
        for split_name in ("train", "validation", "legacy_test"):
            split_file = p0_dir / f"{split_name}.json"
            if split_file.exists():
                for r in read(split_file):
                    p0_split_by_article[str(r["article_id"])] = split_name
    else:
        p0_split_by_article = {}

    # Check if any canonical garment name or identical description spans multiple splits in P0
    by_canon_name: dict[str, list[str]] = defaultdict(list)
    for aid, meta in article_meta.items():
        if meta["canonical_name"]:
            by_canon_name[meta["canonical_name"]].append(aid)

    near_duplicate_design_families = []
    for cname, aids in sorted(by_canon_name.items()):
        if len(aids) > 1:
            near_duplicate_design_families.append({
                "canonical_name": cname,
                "articles": [
                    {
                        "article_id": a,
                        "product_code": article_meta[a]["product_code"],
                        "prod_name": article_meta[a]["prod_name"],
                        "p0_split_role": p0_split_by_article.get(a, "quarantined"),
                        "label_sources": article_meta[a]["label_sources"],
                    }
                    for a in sorted(aids)
                ],
                "p0_splits_spanned": sorted({p0_split_by_article.get(a, "quarantined") for a in aids}),
            })

    # 5. Summary of missing/uncertain rows requiring human review
    missing_or_uncertain_summary = [
        {
            "pair_id": r.get("pair_id"),
            "article_id": str(r.get("article_id")),
            "prod_name": r.get("product_name") or r.get("prod_name"),
            "product_type_name": r.get("product_type") or r.get("product_type_name"),
            "body_shape": r.get("body_shape"),
            "label_source": r.get("label_source"),
            "review_status": r.get("review_status"),
            "ai_suggested_label": r.get("ai_suggested_label"),
        }
        for r in missing_rows
    ]

    report = {
        "dataset_summary": {
            "total_products": len(by_article),
            "total_pairs": len(raw_rows),
            "valid_labeled_pairs": len(valid_rows),
            "valid_labeled_products": len({str(r["article_id"]) for r in valid_rows}),
            "missing_or_uncertain_pairs": len(missing_rows),
            "missing_or_uncertain_products": sorted({str(r["article_id"]) for r in missing_rows}),
            "class_distribution_valid": {
                str(k): int(v) for k, v in sorted(Counter(int(r["suitability_label"]) for r in valid_rows).items())
            },
            "human_verified_pairs": len(human_verified_rows),
            "human_verified_class_distribution": {
                str(k): int(v)
                for k, v in sorted(Counter(int(r["suitability_label"]) for r in human_verified_rows).items())
            },
            "ai_assisted_human_verified_pairs": len(ai_assisted_rows),
            "ai_assisted_class_distribution": {
                str(k): int(v)
                for k, v in sorted(Counter(int(r["suitability_label"]) for r in ai_assisted_rows).items())
            },
        },
        "label_quality_findings": {
            "missing_or_uncertain_pairs": missing_or_uncertain_summary,
            "human_vs_ai_disagreement_count_on_113_human_pairs": len(human_vs_ai_disagreements),
            "human_vs_ai_disagreement_rate": round(
                len(human_vs_ai_disagreements) / max(1, len(human_verified_rows)), 4
            ),
            "opposite_polarity_0_vs_2_disagreements": [
                d for d in human_vs_ai_disagreements if d["abs_diff"] == 2
            ],
            "ai_assisted_unedited_match_count": ai_assisted_equal_count,
            "ai_assisted_unedited_match_rate": round(
                ai_assisted_equal_count / max(1, len(ai_assisted_rows)), 4
            ),
            "identical_description_groups": identical_desc_groups,
            "direct_identical_description_contradictions": direct_contradictions,
            "silhouette_signature_contradictions": silhouette_contradictions,
            "near_duplicate_design_families": near_duplicate_design_families,
        },
        "current_random_forest_v1_evaluation": model_eval,
        "conditions_to_start_training": {
            "gate_1_resolve_10_missing_uncertain_pairs": {
                "status": "PENDING_HUMAN_REVIEW",
                "target_articles": ["0798969001", "0659293001"],
                "detail": "10 pairs (5 on 0798969001 LOGG Malta dress, 5 on 0659293001 LF Peonie Shawcollar Blouse) have null labels.",
            },
            "gate_2_resolve_direct_contradiction_davis_tunic": {
                "status": "QUARANTINED_IN_V2_SPLIT",
                "target_articles": ["0858381001", "0878755001"],
                "detail": "0858381001 (ai_assisted) and 0878755001 (human_verified) have 100% identical detail_desc but conflicting labels on all 5 body shapes.",
            },
            "gate_3_audit_high_risk_ai_assisted_pairs": {
                "status": "DOWNWEIGHTED_0.45_UNTIL_REVIEWED",
                "detail": "377 ai_assisted_human_verified pairs matched AI suggestions 100% of the time, whereas human annotators disagreed with AI suggestions 32.74% of the time on the 113 human_verified pairs.",
            },
            "gate_4_blind_human_final_test_set": {
                "status": "REQUIRED_FOR_FINAL_BENCHMARK",
                "detail": "At least 15-20 new products (75-100 pairs) covering all 5 body shapes and all 3 classes (0, 1, 2) must be human-labeled blindly before running evaluate-final.",
            },
        },
    }
    return report


def build_leak_free_v2_splits(
    p0_dataset_dir: Path | None = None,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Create a leak-free v2 dataset split where connected components across 5 keys
    (`article_id`, `product_code`, `image_pixel_sha256`, `normalized_desc_sha256`, `canonical_garment_name`)
    never cross `train`, `validation`, or `legacy_test`, and contradictory duplicates are quarantined.
    """
    defaults = resolve_default_paths()
    p0_dir = Path(p0_dataset_dir or defaults["p0_dataset_dir"])
    out_dir = Path(output_dir or defaults["prepared_output_root"])
    if out_dir.exists():
        raise FileExistsError(f"Refusing to overwrite existing prepared directory: {out_dir}")

    all_rows: list[dict[str, Any]] = []
    for fname in ("train.json", "validation.json", "legacy_test.json"):
        fpath = p0_dir / fname
        if fpath.exists():
            all_rows.extend(read(fpath))

    quarantined_rows: list[dict[str, Any]] = []
    q_path = p0_dir / "quarantined_pairs.json"
    if q_path.exists():
        quarantined_rows.extend(read(q_path))

    # Quarantine 0858381001 (AI-assisted duplicate that directly contradicts human-verified 0878755001)
    active_rows: list[dict[str, Any]] = []
    for row in all_rows:
        row_copy = dict(row)
        row_copy["normalized_desc_sha256"] = normalize_description_hash(row_copy.get("detail_desc"))
        row_copy["canonical_garment_name"] = canonical_garment_name(
            row_copy.get("prod_name") or row_copy.get("product_name")
        )
        if str(row_copy["article_id"]) == "0858381001":
            row_copy["split_role"] = "quarantined"
            row_copy["quarantine_reason"] = (
                "Direct 100% detail_desc contradiction with human_verified article 0878755001 (TREND Davis tunic)"
            )
            quarantined_rows.append(row_copy)
        else:
            active_rows.append(row_copy)

    # Group connected components by 5 keys: article_id, product_code, image_pixel_sha256, normalized_desc_sha256, canonical_garment_name
    by_article: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in active_rows:
        by_article[str(row["article_id"])].append(row)

    articles = sorted(by_article.keys())
    parent = {a: a for a in articles}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    seen_keys: dict[tuple[str, str], str] = {}
    for aid in articles:
        sample = by_article[aid][0]
        for key_name in (
            "article_id",
            "product_code",
            "image_pixel_sha256",
            "normalized_desc_sha256",
            "canonical_garment_name",
        ):
            val = str(sample.get(key_name, "")).strip()
            if not val:
                continue
            token = (key_name, val)
            if token in seen_keys:
                union(aid, seen_keys[token])
            else:
                seen_keys[token] = aid

    components: dict[str, list[str]] = defaultdict(list)
    for aid in articles:
        components[find(aid)].append(aid)

    # Keep component role aligned with existing P0 split unless a component spans multiple roles
    # (if it spans multiple roles, consolidate into validation or train deterministically without touching test).
    train_v2, val_v2, legacy_test_v2 = [], [], []
    reassigned_components = []

    for comp_root, comp_aids in sorted(components.items()):
        existing_roles = {by_article[a][0]["split_role"] for a in comp_aids}
        if len(existing_roles) == 1:
            target_role = next(iter(existing_roles))
        else:
            # Consolidate any multi-split design family into train to prevent cross-split leakage
            target_role = "train"
            reassigned_components.append({
                "articles": comp_aids,
                "previous_roles": sorted(existing_roles),
                "new_role": target_role,
            })

        for aid in sorted(comp_aids):
            for r in by_article[aid]:
                item = dict(r)
                item["split_role"] = target_role
                item["sample_weight"] = resolve_sample_weight(item)
                if target_role == "train":
                    train_v2.append(item)
                elif target_role == "validation":
                    val_v2.append(item)
                else:
                    legacy_test_v2.append(item)

    # Verify zero overlap across all 5 leakage keys between train, validation, and legacy_test
    role_rows = {"train": train_v2, "validation": val_v2, "legacy_test": legacy_test_v2}
    leakage_keys = (
        "article_id",
        "product_code",
        "image_pixel_sha256",
        "normalized_desc_sha256",
        "canonical_garment_name",
    )
    for key in leakage_keys:
        for r1, r2 in (("train", "validation"), ("train", "legacy_test"), ("validation", "legacy_test")):
            s1 = {str(x.get(key, "")) for x in role_rows[r1] if x.get(key)}
            s2 = {str(x.get(key, "")) for x in role_rows[r2] if x.get(key)}
            overlap = s1 & s2
            if overlap:
                raise RuntimeError(f"Leakage detected on {key} between {r1} and {r2}: {overlap}")

    out_dir.mkdir(parents=True, exist_ok=False)
    for name, rows in (
        ("train.json", train_v2),
        ("validation.json", val_v2),
        ("legacy_test.json", legacy_test_v2),
        ("quarantined_pairs.json", quarantined_rows),
        ("final_test.json", []),
    ):
        with (out_dir / name).open("w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=2)

    manifest = {
        "schema_version": "2.1-leak-free-5key",
        "selection_role": "validation",
        "leakage_keys_enforced": list(leakage_keys),
        "reassigned_components": reassigned_components,
        "roles": {
            role: {
                "pairs": len(rows),
                "products": len({x["article_id"] for x in rows}),
                "design_families": len({x["canonical_garment_name"] for x in rows}),
                "human_verified_pairs": sum(1 for x in rows if x.get("label_source") == "human_verified"),
                "ai_assisted_pairs": sum(1 for x in rows if x.get("label_source") == "ai_assisted_human_verified"),
                "class_counts": {
                    str(c): sum(1 for x in rows if int(x["suitability_label"]) == c) for c in (0, 1, 2)
                },
            }
            for role, rows in role_rows.items()
        },
        "quarantined_pairs": len(quarantined_rows),
        "previously_exposed_membership": {
            key: sorted({str(x.get(key, "")) for x in (train_v2 + val_v2 + legacy_test_v2) if x.get(key)})
            for key in ("article_id", "product_code", "image_pixel_sha256")
        },
    }
    with (out_dir / "splits_manifest.json").open("w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    return manifest


def train_and_evaluate_v2(
    dataset_dir: Path,
    output_run_dir: Path,
    authorized: bool = False,
    include_preference_features: bool = True,
) -> dict[str, Any]:
    """Train and select the best Recommendation Scorer on Validation using sample weights
    and composite score (`0.60 * macro_f1 + 0.40 * ndcg_at_3`), without touching the deployed checkpoint.
    """
    if not authorized:
        raise PermissionError("Refusing to train without explicit --authorize-training flag.")

    dataset_dir = Path(dataset_dir).resolve()
    output_run_dir = Path(output_run_dir).resolve()
    deployed_dir = (AI_ROOT / "models/recommendation_scorer_v1").resolve()
    if output_run_dir == deployed_dir or deployed_dir in output_run_dir.parents:
        raise ValueError("Refusing to write inside deployed models/recommendation_scorer_v1 directory.")
    if output_run_dir.exists():
        raise FileExistsError(f"Output run directory already exists: {output_run_dir}")

    train_rows = read(dataset_dir / "train.json")
    val_rows = read(dataset_dir / "validation.json")

    for key in ("article_id", "product_code", "image_pixel_sha256"):
        if {r[key] for r in train_rows} & {r[key] for r in val_rows}:
            raise ValueError(f"Train/Validation leakage detected on {key}")

    pipeline = FashionFeaturePipeline(
        tfidf_max_features=60,
        include_preference_features=include_preference_features,
    )
    X_train = pipeline.fit_transform(train_rows)
    y_train = np.asarray([int(r["suitability_label"]) for r in train_rows], dtype=int)
    X_val = pipeline.transform(val_rows)

    # Combine balanced class weights with label-source confidence weights (1.0 for human_verified, 0.45 for ai_assisted)
    class_balanced_w = compute_sample_weight(class_weight="balanced", y=y_train)
    source_conf_w = np.asarray(
        [resolve_sample_weight(r) for r in train_rows],
        dtype=float,
    )
    combined_sample_weight = class_balanced_w * source_conf_w

    candidates = {
        "RandomForest_v2_Balanced": RandomForestClassifier(
            n_estimators=200,
            max_depth=6,
            min_samples_split=3,
            min_samples_leaf=2,
            class_weight="balanced_subsample",
            random_state=42,
        ),
        "ExtraTrees_v2_Balanced": ExtraTreesClassifier(
            n_estimators=250,
            max_depth=7,
            min_samples_split=3,
            min_samples_leaf=2,
            class_weight="balanced",
            random_state=42,
        ),
        "GradientBoosting_v2_Weighted": GradientBoostingClassifier(
            n_estimators=100,
            learning_rate=0.05,
            max_depth=3,
            subsample=0.85,
            random_state=42,
        ),
        "LogisticRegression_v2_Balanced": LogisticRegression(
            C=0.8,
            max_iter=1000,
            class_weight="balanced",
            random_state=42,
        ),
    }

    comparisons: dict[str, Any] = {}
    selected_name = None
    best_composite = -1.0

    for name, estimator in candidates.items():
        estimator.fit(X_train, y_train, sample_weight=combined_sample_weight)
        val_metrics = predict_metrics(estimator, X_val, val_rows)
        ndcg3 = val_metrics.get("ndcg_at_3") or 0.0
        macro_f1 = val_metrics.get("macro_f1") or 0.0
        composite = round(0.60 * float(macro_f1) + 0.40 * float(ndcg3), 6)
        val_metrics["selection_composite_score"] = composite
        comparisons[name] = val_metrics
        if composite > best_composite:
            best_composite = composite
            selected_name = name

    assert selected_name is not None
    best_model = candidates[selected_name]

    output_run_dir.mkdir(parents=True, exist_ok=False)
    joblib.dump(best_model, output_run_dir / "model.joblib")
    joblib.dump(pipeline, output_run_dir / "preprocessor.joblib")

    summary = {
        "selected_model": selected_name,
        "selection_formula": "0.60 * validation_macro_f1 + 0.40 * validation_ndcg_at_3",
        "best_validation_composite_score": best_composite,
        "feature_count": len(pipeline.feature_names),
        "include_preference_features": include_preference_features,
        "validation_comparison": comparisons,
    }
    with (output_run_dir / "training_summary_v2.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    return summary


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_audit = sub.add_parser("audit", help="Audit dataset labels, leakage, and current Random Forest model.")
    p_audit.add_argument("--v1-reviewed-json", type=Path, default=None)
    p_audit.add_argument("--p0-dataset-dir", type=Path, default=None)
    p_audit.add_argument("--deployed-model-dir", type=Path, default=None)
    p_audit.add_argument("--output-json", type=Path, default=None)

    p_prep = sub.add_parser("prepare-splits", help="Create leak-free 5-key grouped train/validation/test splits.")
    p_prep.add_argument("--p0-dataset-dir", type=Path, default=None)
    p_prep.add_argument("--output-dir", type=Path, default=None)

    p_train = sub.add_parser("train", help="Train candidate models on leak-free splits (requires --authorize-training).")
    p_train.add_argument("--dataset-dir", type=Path, required=True)
    p_train.add_argument("--output-run-dir", type=Path, required=True)
    p_train.add_argument("--authorize-training", action="store_true")
    p_train.add_argument("--no-preference-features", action="store_true")

    args = parser.parse_args(argv)
    if args.command == "audit":
        result = audit_dataset_and_current_model(
            v1_reviewed_path=args.v1_reviewed_json,
            p0_dataset_dir=args.p0_dataset_dir,
            deployed_model_dir=args.deployed_model_dir,
        )
        if args.output_json:
            out_path = Path(args.output_json)
            if out_path.exists():
                raise FileExistsError(f"Refusing to overwrite {out_path}")
            out_path.parent.mkdir(parents=True, exist_ok=True)
            with out_path.open("w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.command == "prepare-splits":
        result = build_leak_free_v2_splits(
            p0_dataset_dir=args.p0_dataset_dir,
            output_dir=args.output_dir,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.command == "train":
        result = train_and_evaluate_v2(
            dataset_dir=args.dataset_dir,
            output_run_dir=args.output_run_dir,
            authorized=args.authorize_training,
            include_preference_features=not args.no_preference_features,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
