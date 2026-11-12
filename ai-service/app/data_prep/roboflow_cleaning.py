"""Reproducible raw-preserving curation of Roboflow reference labels.

No augmentation, shape inference, relabeling, downloads or model training.
Pose is optional quality triage only; uncertain images await human review.
"""

from collections import Counter, defaultdict
import copy
import hashlib
import html
import json
import os
from pathlib import Path
import re
import shutil
from urllib.parse import quote

import cv2
import numpy as np
from PIL import Image, ImageOps

from app.data_prep.body_shape_dataset import SHAPES
from app.services.pose_detector import SERVICE_ROOT
from app.utils.image_utils import load_image
from app.validation.outline_dataset import (
    dataset_root, image_fingerprint, local_path, read_json, sha256, utc_now, write_json,
)

DEFAULT_RAW = SERVICE_ROOT / "datasets/body_shape_classification/raw_roboflow"
DEFAULT_OUTPUT = DEFAULT_RAW.parent / "cleaned_v1"
DEFAULT_REVIEW = SERVICE_ROOT / "data_prep/body_shapes/roboflow_v3_content_review.json"
PURPOSE = "roboflow_reference_labels_cleaned_v1_not_measurement_verified"
SPLITS = ("train", "valid", "test")
RELATIONS = {"confirmed_duplicate", "partial_overlap", "shared_scene", "distinct_content"}
VERSION = 1


class Union:
    def __init__(self, keys):
        self.parent = {key: key for key in keys}

    def find(self, key):
        while self.parent[key] != key:
            self.parent[key] = self.parent[self.parent[key]]
            key = self.parent[key]
        return key

    def join(self, a, b):
        ra, rb = self.find(a), self.find(b)
        self.parent[max(ra, rb)] = min(ra, rb)

    def groups(self):
        groups = defaultdict(list)
        for key in self.parent:
            groups[self.find(key)].append(key)
        return [sorted(v) for _, v in sorted(groups.items())]


def roots(raw, output):
    raw, output = dataset_root(raw), dataset_root(output)
    if raw == output or raw.is_relative_to(output) or output.is_relative_to(raw):
        raise ValueError("Raw and cleaned output must be separate, non-nested directories.")
    return raw, output


def raw_snapshot(raw):
    """Include README and every other raw file, not just the selected photos."""
    snapshot = {}
    for path in sorted(raw.rglob("*")):
        if path.is_file():
            relative = path.relative_to(raw).as_posix()
            local_path(raw, relative)  # Reject symlink escapes before reading/copying.
            snapshot[relative] = sha256(path)
    return snapshot


def assert_raw_unchanged(raw, audit):
    if raw_snapshot(raw) != audit["raw_snapshot"]:
        raise ValueError("Raw files changed since audit. Refusing stale curation; create a new version.")


def source_family(path):
    return re.sub(r"\.rf\.[^.]+$", "", Path(path).stem)


def _phashes(image):
    hashes = []
    for current in (image, ImageOps.mirror(image)):
        small = np.asarray(current.convert("L").resize((32, 32), Image.Resampling.LANCZOS), dtype=np.float32)
        coefficients = cv2.dct(small)[:8, :8].flatten()
        bits = coefficients > np.median(coefficients[1:])
        bits[0] = False
        hashes.append(f"{sum(int(value) << i for i, value in enumerate(bits)):016x}")
    return hashes


def _dhash(image):
    small = np.asarray(image.convert("L").resize((9, 8), Image.Resampling.LANCZOS))
    return f"{sum(int(value) << i for i, value in enumerate((small[:, 1:] > small[:, :-1]).flatten())):016x}"


def validate_review(review, records, snapshot):
    if (not isinstance(review, dict) or review.get("schema_version") != 1
            or review.get("purpose") != "image_content_review_only_not_body_shape_ground_truth"
            or not review.get("reviewer")):
        raise ValueError("Invalid image-content review, which must not assert body-shape truth.")
    families = {r["family"] for r in records}
    for entry in [*review.get("relations", []), *review.get("flags", [])]:
        involved = {entry["family"]} if "family" in entry else {entry["a"], entry["b"]}
        if not involved <= families:
            raise ValueError("Content review references missing source families.")
        expected = {r["path"]: snapshot[r["path"]] for r in records if r["family"] in involved}
        if not expected or entry.get("bindings") != expected:
            raise ValueError("Stale/incomplete hash bindings in visual content review.")
        if not entry.get("note"):
            raise ValueError("Visual evidence needs a note.")
        if "a" in entry:
            if entry.get("type") not in RELATIONS or entry.get("preferred_keep") not in {*involved, None}:
                raise ValueError("Invalid content relation or preferred duplicate representative.")
        elif not entry.get("reason"):
            raise ValueError("Manual quality flag needs a reason.")


def _sift_candidates(raw, representatives):
    """All-to-all source matching; geometry candidates are never auto-deduplicated."""
    cv2.setNumThreads(2)
    sift = cv2.SIFT_create(nfeatures=500)
    arrays, owners, points, cache = [], [], [], {}
    for index, record in enumerate(representatives):
        image = load_image(local_path(raw, record["path"]))
        gray = np.asarray(image.convert("L").resize((320, 320), Image.Resampling.LANCZOS))
        keypoints, descriptors = sift.detectAndCompute(gray, None)
        cache[index] = (gray, keypoints, descriptors)
        if descriptors is not None:
            arrays.append(descriptors)
            owners.extend([index] * len(descriptors))
            points.extend(point.pt for point in keypoints)
    if not arrays or len(owners) < 8:
        return []
    all_points, owners = np.asarray(points, dtype=np.float32), np.asarray(owners)
    cv2.setRNGSeed(42)
    matcher = cv2.FlannBasedMatcher(dict(algorithm=1, trees=4), dict(checks=64))
    matcher.add([np.concatenate(arrays)])
    # Builds a nearest-neighbour feature index only; no AI weights are trained.
    matcher.train()
    candidates = {}
    for index, record in enumerate(representatives):
        gray, normal_points, normal_descriptors = cache[index]
        for flipped in (False, True):
            if flipped:
                keypoints, descriptors = sift.detectAndCompute(np.ascontiguousarray(gray[:, ::-1]), None)
            else:
                keypoints, descriptors = normal_points, normal_descriptors
            if descriptors is None or len(descriptors) < 8:
                continue
            grouped = defaultdict(list)
            for matches in matcher.knnMatch(descriptors, k=min(8, len(owners))):
                external = [m for m in matches if int(owners[m.trainIdx]) != index]
                if len(external) >= 2 and external[0].distance < .72 * external[1].distance:
                    match = external[0]
                    grouped[int(owners[match.trainIdx])].append(match)
            for target, matches in grouped.items():
                if len(matches) < 8:
                    continue
                src = np.asarray([keypoints[m.queryIdx].pt for m in matches], dtype=np.float32)
                dst = np.asarray([all_points[m.trainIdx] for m in matches], dtype=np.float32)
                matrix, mask = cv2.findHomography(src, dst, cv2.RANSAC, 3.)
                if matrix is None or mask is None:
                    continue
                keep = mask.ravel().astype(bool)
                inliers = int(keep.sum())
                if inliers < 8 or inliers / len(matches) < .5:
                    continue
                coverage = [float(np.prod(np.ptp(v[keep], axis=0)) / 320**2) for v in (src, dst)]
                if min(coverage) < .05:
                    continue
                other = representatives[target]
                a, b = sorted((record["family"], other["family"]))
                evidence = {"a": a, "b": b, "type": "suspected_shared_source", "method": "sift_ransac",
                            "paths": [record["path"], other["path"]], "inliers": inliers,
                            "matches": len(matches), "coverage": coverage, "mirrored_query": flipped,
                            "review_status": "pending", "auto_delete": False}
                prior = candidates.get((a, b))
                if prior is None or inliers > prior["inliers"]:
                    candidates[a, b] = evidence
    return list(candidates.values())


def audit_raw(raw=DEFAULT_RAW, output=DEFAULT_OUTPUT, review_path=DEFAULT_REVIEW, *, progress=print):
    raw, output = roots(raw, output)
    if output.exists() and any(output.iterdir()):
        raise ValueError("Output must be new/empty for audit; never overwrite an existing cleaned version.")
    snapshot = raw_snapshot(raw)
    records, errors = [], []
    for relative, digest in snapshot.items():
        parts = Path(relative).parts
        if len(parts) != 3 or parts[0] not in SPLITS or parts[1] not in SHAPES:
            if relative not in {"README.dataset.txt", "README.roboflow.txt"}:
                raise ValueError(f"Unrecognized raw file layout: {relative}")
            continue
        if Path(relative).suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            raise ValueError(f"Unsupported raw image: {relative}")
        record = {"path": relative, "old_split": parts[0], "reference_label": parts[1],
                  "family": source_family(relative), "file_sha256": digest}
        try:
            with Image.open(local_path(raw, relative)) as source:
                source.verify()
            record["fingerprint"] = image_fingerprint(local_path(raw, relative))
            if record["fingerprint"]["file_sha256"] != digest:
                raise ValueError("Image changed while being audited.")
            image = load_image(local_path(raw, relative))
            record["phash"] = _phashes(image)
            record["dhash"] = [record["fingerprint"]["dhash"], _dhash(ImageOps.mirror(image))]
        except (ValueError, OSError) as exc:
            record["decode_error"] = str(exc)
            errors.append({"path": relative, "error": str(exc)})
        records.append(record)
        if len(records) % 100 == 0:
            progress(f"Audit decoded {len(records)} images", flush=True)
    if not records:
        raise ValueError("No source images.")
    review = read_json(review_path)
    validate_review(review, records, snapshot)
    families = defaultdict(list)
    for record in records:
        families[record["family"]].append(record)
    representatives = []
    for family, members in sorted(families.items()):
        usable = [r for r in members if "decode_error" not in r]
        if usable:
            # A stable existing variant, NOT an assertion that it is unaugmented.
            representatives.append(min(usable, key=lambda r: (r["old_split"] == "train", r["path"])))
    exact, near = [], {}
    valid = [r for r in records if "decode_error" not in r]
    for i, a in enumerate(valid):
        for b in valid[i + 1:]:
            if a["family"] == b["family"]:
                continue
            key = tuple(sorted((a["family"], b["family"])))
            if a["fingerprint"]["pixels_sha256"] == b["fingerprint"]["pixels_sha256"]:
                exact.append({"a": key[0], "b": key[1], "type": "confirmed_duplicate", "method": "identical_decoded_pixels",
                              "paths": [a["path"], b["path"]], "preferred_keep": None})
                continue
            p = min((int(x, 16) ^ int(y, 16)).bit_count() for x in a["phash"] for y in b["phash"])
            d = min((int(x, 16) ^ int(y, 16)).bit_count() for x in a["dhash"] for y in b["dhash"])
            if p <= 8 or d <= 5:
                prior = near.get(key)
                evidence = {"a": key[0], "b": key[1], "type": "suspected_shared_source", "method": "perceptual_hash",
                            "paths": [a["path"], b["path"]], "phash_distance": p, "dhash_distance": d,
                            "review_status": "pending", "auto_delete": False}
                if prior is None or (p, d) < (prior["phash_distance"], prior["dhash_distance"]):
                    near[key] = evidence
    progress(f"SIFT scan on {len(representatives)} source representatives", flush=True)
    sift = _sift_candidates(raw, representatives)
    result = {"schema_version": VERSION, "purpose": PURPOSE, "created_at": utc_now(),
              "raw_root": str(raw), "raw_snapshot": snapshot, "records": records,
              "review": review, "review_sha256": sha256(review_path), "decode_errors": errors,
              "representatives": {r["family"]: r["path"] for r in representatives},
              "relations": [*exact, *near.values(), *sift, *review.get("relations", [])],
              "methods": {"phash_max_distance": 8, "dhash_max_distance": 5,
                          "sift": "500 features; 320px; NN ratio .72; RANSAC 3px; >=8 inliers; fraction >=.5; coverage >=.05",
                          "selection": "one existing deterministic representative per filename family; original unaugmented image unavailable"}}
    assert_raw_unchanged(raw, result)
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "audit.json", result)
    progress(f"Audit saved: {output / 'audit.json'}", flush=True)
    return result


def load_audit(output):
    output = dataset_root(output)
    audit = read_json(output / "audit.json")
    if audit.get("purpose") != PURPOSE or audit.get("schema_version") != VERSION:
        raise ValueError("Invalid cleaning audit.")
    raw, _ = roots(Path(audit["raw_root"]), output)
    assert_raw_unchanged(raw, audit)
    return raw, output, audit


def pose_reasons(report, size):
    """Quality candidates only. Never decides a body-shape class."""
    reasons = []
    status = report.get("status")
    if status != "pose_ready":
        reasons.append({"code": f"pose_{status}", "evidence": "Detector quality signal, needs human review."})
    if report.get("person_count") == 1:
        person = report["persons"][0]
        points = person["keypoints"]
        if not any(p.get("reliable") for p in points[:5]):
            reasons.append({"code": "head_visibility_uncertain", "evidence": "No reliable COCO facial landmark; may be cropped/occluded."})
        x1, y1, x2, y2 = person["bbox_xyxy"]
        w, h = size
        if min(x1 / w, y1 / h, (w - x2) / w, (h - y2) / h) <= .005:
            reasons.append({"code": "frame_contact_possible", "evidence": "Detection touches 0.5% frame margin; review, not a clipping verdict."})
    return reasons


def quality_scan(output=DEFAULT_OUTPUT, *, detector=None, progress=print):
    raw, output, audit = load_audit(output)
    if (output / "quality.json").exists():
        raise ValueError("quality.json already exists; do not overwrite reviewed evidence.")
    if detector is None:
        import torch
        from app.services.pose_detector import PoseDetector
        torch.set_num_threads(2)
        detector = PoseDetector(device="cpu")
    items = {}
    for index, (family, relative) in enumerate(sorted(audit["representatives"].items())):
        try:
            image = load_image(local_path(raw, relative))
            report = detector.analyze(image)
            items[family] = {"raw_path": relative, "file_sha256": audit["raw_snapshot"][relative],
                             "report": report, "flags": pose_reasons(report, image.size)}
        except (ValueError, OSError, RuntimeError) as exc:
            items[family] = {"raw_path": relative, "file_sha256": audit["raw_snapshot"][relative],
                             "flags": [{"code": "quality_inference_error", "evidence": str(exc)}]}
        if (index + 1) % 25 == 0:
            progress(f"Pose quality triage {index + 1}/{len(audit['representatives'])}", flush=True)
    result = {"schema_version": VERSION, "purpose": "quality_triage_only_not_body_shape_labels",
              "created_at": utc_now(), "audit_sha256": sha256(output / "audit.json"),
              "model_sha256": sha256(detector.weights) if getattr(detector, "weights", None) else None,
              "code_sha256": sha256(SERVICE_ROOT / "app/services/pose_detector.py"), "items": items,
              "limitations": "Pose-ready does not prove a single uncropped person, frontal view, fitted clothing or correct reference label."}
    assert_raw_unchanged(raw, audit)
    write_json(output / "quality.json", result)
    return result


def curation_plan(audit, quality):
    """Partition all raw images; near matches are quarantined, never deduplicated."""
    families = defaultdict(list)
    for record in audit["records"]:
        families[record["family"]].append(record)
    lineage, duplicates = Union(families), Union(families)
    reasons = {family: [] for family in families}
    reviewed_pairs = {tuple(sorted((r["a"], r["b"]))) for r in audit["review"].get("relations", [])}
    unresolved = []
    for edge in audit["relations"]:
        a, b = edge["a"], edge["b"]
        if a not in families or b not in families:
            raise ValueError("Invalid source relation.")
        lineage.join(a, b)
        if edge["type"] == "confirmed_duplicate":
            duplicates.join(a, b)
        elif edge["type"] == "suspected_shared_source" and tuple(sorted((a, b))) not in reviewed_pairs:
            unresolved.append(edge)
            for family in (a, b):
                reasons[family].append({"code": "suspected_shared_source", "other_family": b if family == a else a,
                                        "method": edge["method"], "evidence_paths": edge["paths"]})
    for entry in audit["review"].get("flags", []):
        reasons[entry["family"]].append({"code": entry["reason"], "evidence": entry["note"], "method": "visual_review"})
    for family in families:
        relative = audit["representatives"].get(family)
        if relative is None:
            reasons[family].append({"code": "no_decodable_representative"})
            continue
        item = quality.get("items", {}).get(family)
        if (not item or item.get("raw_path") != relative
                or item.get("file_sha256") != audit["raw_snapshot"][relative]):
            raise ValueError("Missing/stale quality evidence for a representative.")
        reasons[family].extend(item["flags"])
        if len({r["reference_label"] for r in families[family]}) > 1:
            reasons[family].append({"code": "filename_family_label_conflict"})
    removed, conflicts = {}, []
    for component in duplicates.groups():
        if len(component) < 2:
            continue
        labels = {r["reference_label"] for family in component for r in families[family]}
        if len(labels) > 1:
            conflicts.append({"families": component, "labels": sorted(labels)})
            for family in component:
                reasons[family].append({"code": "confirmed_content_label_conflict", "families": component,
                                        "labels": sorted(labels), "action": "human_review_no_relabel"})
            continue
        preferences = [edge.get("preferred_keep") for edge in audit["relations"]
                       if edge["type"] == "confirmed_duplicate" and edge["a"] in component and edge["b"] in component
                       and edge.get("preferred_keep") in component]
        def rank(family):
            path = audit["representatives"].get(family, "")
            return (not bool(path), family not in preferences, bool(reasons[family]),
                    next((r["old_split"] == "train" for r in families[family] if r["path"] == path), True), family)
        keep = min(component, key=rank)
        removed.update({family: keep for family in component if family != keep})
    groups = lineage.groups()
    group_ids = {family: "source_" + hashlib.sha256("|".join(component).encode()).hexdigest()[:16]
                 for component in groups for family in component}
    items = []
    for record in audit["records"]:
        family = record["family"]
        representative = audit["representatives"].get(family)
        if family in removed:
            status = "excluded_confirmed_duplicate"
        elif record.get("decode_error"):
            status = "pending_review"
        elif record["path"] != representative:
            status = "excluded_existing_augmentation_variant"
        elif reasons[family]:
            status = "pending_review"
        else:
            status = "included_reference_label"
        items.append({"raw_path": record["path"], "raw_sha256": record["file_sha256"],
                      "family": family, "source_group_id": group_ids[family], "old_split": record["old_split"],
                      "reference_label": record["reference_label"], "label_verified_by_measurement": False,
                      "label_status": "original_reference_only", "subject_id": None,
                      "status": status, "reasons": reasons[family], "duplicate_of_family": removed.get(family),
                      "inherited_augmentation_possible": record["old_split"] == "train",
                      "representative_selection": "stable_existing_variant_not_asserted_original"})
    return {"items": items, "source_components": groups, "source_group_ids": group_ids,
            "duplicate_families_removed": removed, "label_conflicts": conflicts,
            "unresolved_relations": unresolved, "family_reasons": reasons}


def effective_audit(audit, output):
    """Optional hash-bound extra visual review, without rewriting inference history."""
    path = output / "review_additions.json"
    if not path.exists():
        return audit, None
    additions = read_json(path)
    validate_review(additions, audit["records"], audit["raw_snapshot"])
    result = copy.deepcopy(audit)
    result["review"]["relations"].extend(additions.get("relations", []))
    result["review"]["flags"].extend(additions.get("flags", []))
    result["relations"].extend(additions.get("relations", []))
    return result, sha256(path)


def assign_components(plan, *, seed=42, ratios=(.7, .15, .15)):
    """Greedy group allocation, separately balancing kept and pending label strata."""
    if len(ratios) != 3 or any(not 0 < r < 1 for r in ratios) or abs(sum(ratios) - 1) > 1e-8:
        raise ValueError("Three positive ratios must sum to one.")
    records = [i for i in plan["items"] if i["status"] in {"included_reference_label", "pending_review"}]
    grouped = defaultdict(list)
    for item in records:
        grouped[item["source_group_id"]].append(item)
    if len(grouped) < 3:
        raise ValueError("At least three non-duplicate source components required.")
    def stratum(item):
        return ("kept:" if item["status"] == "included_reference_label" else "pending:") + item["reference_label"]
    totals = Counter(stratum(i) for i in records)
    counts = {split: Counter() for split in SPLITS}
    assignments = {}
    groups = sorted(grouped.items(), key=lambda pair: (-len(pair[1]), hashlib.sha256(f"{seed}:{pair[0]}".encode()).hexdigest()))
    for index, (group, items) in enumerate(groups):
        labels = Counter(stratum(i) for i in items)
        empty = [s for s in SPLITS if not counts[s]]
        choices = empty if len(groups) - index == len(empty) else SPLITS
        def score(split):
            ratio = ratios[SPLITS.index(split)]
            cost = 0.
            for label, addition in labels.items():
                target, before = max(1., ratio * totals[label]), counts[split][label]
                cost += ((before + addition - target)**2 - (before - target)**2) / target
            target, before = max(1., ratio * len(records)), sum(counts[split].values())
            cost += ((before + len(items) - target)**2 - (before - target)**2) / target
            return cost, SPLITS.index(split)
        split = min(choices, key=score)
        assignments[group] = split
        counts[split].update(labels)
    # Components containing only excluded duplicates inherit their kept component.
    for item in plan["items"]:
        item["reserved_split"] = assignments.get(item["source_group_id"])
    return assignments


def _review_html(raw, output, plan):
    review_dir = output / "review"
    review_dir.mkdir(exist_ok=True)
    cards = []
    seen = set()
    for item in plan["items"]:
        if item["status"] != "pending_review" or item["family"] in seen:
            continue
        seen.add(item["family"])
        relative = Path(os.path.relpath(local_path(raw, item["raw_path"]), review_dir)).as_posix()
        reasons = ", ".join(sorted({r["code"] for r in item["reasons"]}))
        cards.append(f'<article><a href="{quote(relative)}"><img loading="lazy" src="{quote(relative)}"></a>'
                     f'<b>{html.escape(item["family"])}</b><p>Nhãn tham khảo: {html.escape(item["reference_label"])}</p>'
                     f'<p>{html.escape(reasons)}</p><small>{html.escape(item["raw_path"])}</small></article>')
    evidence = []
    for edge in plan["unresolved_relations"]:
        images = "".join(f'<a href="{quote(Path(os.path.relpath(local_path(raw, p), review_dir)).as_posix())}">'
                         f'<img loading="lazy" src="{quote(Path(os.path.relpath(local_path(raw, p), review_dir)).as_posix())}"></a>'
                         for p in edge["paths"])
        evidence.append(f'<article>{images}<pre>{html.escape(json.dumps(edge,ensure_ascii=False,indent=2))}</pre></article>')
    document = ('<!doctype html><html lang="vi"><meta charset="utf-8"><title>Rà soát cleaned_v1</title>'
                '<style>body{font:16px sans-serif;margin:24px;background:#eee}section{display:flex;flex-wrap:wrap;gap:16px}'
                'article{background:white;padding:12px;width:340px;overflow-wrap:anywhere}img{width:155px;height:190px;object-fit:contain}'
                'pre{white-space:pre-wrap;font-size:12px}</style><h1>Danh sách chờ rà soát</h1>'
                '<p>Nhãn gốc chưa được xác thực bằng số đo. YOLO chỉ sàng lọc chất lượng. Không sửa raw.</p>'
                '<p>Xem lý do, ảnh nguồn và bằng chứng từng cặp; không phải công cụ tự gán lại nhãn.</p><section>'
                + "".join(cards) + '</section><h2>Cặp nghi cùng nguồn — cần kiểm tra, chưa xác nhận bản sao</h2><section>'
                + "".join(evidence) + '</section></html>')
    (review_dir / "index.html").write_text(document, encoding="utf-8")


def build_cleaned(output=DEFAULT_OUTPUT, *, seed=42):
    raw, output, audit = load_audit(output)
    if (output / "manifest.json").exists() or any((output / split).exists() for split in SPLITS):
        raise ValueError("Cleaned images/manifest already exist; use a new version, never overwrite.")
    quality = read_json(output / "quality.json")
    if (quality.get("purpose") != "quality_triage_only_not_body_shape_labels"
            or quality.get("audit_sha256") != sha256(output / "audit.json")
            or quality.get("code_sha256") != sha256(SERVICE_ROOT / "app/services/pose_detector.py")):
        raise ValueError("Quality evidence is stale or invalid.")
    if quality.get("model_sha256") != sha256(SERVICE_ROOT / "weights/yolov8n-pose.pt"):
        raise ValueError("Quality evidence does not match local pose weights.")
    effective, additions_hash = effective_audit(audit, output)
    plan = curation_plan(effective, quality)
    assignments = assign_components(plan, seed=seed)
    for split in SPLITS:
        for label in SHAPES:
            local_path(output, f"{split}/{label}").mkdir(parents=True, exist_ok=False)
    copied = {}
    for item in plan["items"]:
        item["cleaned_path"] = None
        if item["status"] != "included_reference_label":
            continue
        destination = f"{item['reserved_split']}/{item['reference_label']}/{Path(item['raw_path']).name}"
        source, target = local_path(raw, item["raw_path"]), local_path(output, destination)
        if target.exists() or sha256(source) != item["raw_sha256"]:
            raise ValueError("Source changed or destination collision; no overwrite permitted.")
        shutil.copyfile(source, target)  # Independent bytes, never hard links to raw.
        if sha256(target) != item["raw_sha256"]:
            raise ValueError("Copy checksum mismatch.")
        item["cleaned_path"] = destination
        copied[destination] = item["raw_sha256"]
    assert_raw_unchanged(raw, audit)
    manifest = {"schema_version": VERSION, "purpose": PURPOSE, "created_at": utc_now(), "seed": seed,
                "audit_sha256": sha256(output / "audit.json"), "quality_sha256": sha256(output / "quality.json"),
                "review_additions_sha256": additions_hash,
                "label_policy": "Original folder label is reference only, never measurement-verified; no relabeling.",
                "augmentation_policy": "No augmentation performed. One existing variant per family; previously augmented raw variants cannot be restored to originals.",
                "items": plan["items"], "source_group_assignments": assignments}
    write_json(output / "manifest.json", manifest)
    write_json(output / "source_groups.json", {"groups": plan["source_components"], "family_to_group": plan["source_group_ids"],
                                               "assignments": assignments, "independent_people_verified": False})
    write_json(output / "review_queue.json", {"items": [i for i in plan["items"] if i["status"] == "pending_review"],
                                              "relations": plan["unresolved_relations"], "confirmed_label_conflicts": plan["label_conflicts"],
                                              "note": "Pending images are not copied into training/valid/test; raw remains intact."})
    write_json(output / "exclusions.json", {"items": [i for i in plan["items"] if i["status"].startswith("excluded_")],
                                            "duplicate_families_removed": plan["duplicate_families_removed"]})
    write_json(output / "checksums.json", {"raw": audit["raw_snapshot"], "copied": copied,
                                           "cleaning_code_sha256": sha256(Path(__file__)),
                                           "review_sha256": audit["review_sha256"]})
    _review_html(raw, output, plan)
    counts = {s: {label: 0 for label in SHAPES} for s in SPLITS}
    for item in manifest["items"]:
        if item["status"] == "included_reference_label":
            counts[item["reserved_split"]][item["reference_label"]] += 1
    statuses = dict(Counter(i["status"] for i in plan["items"]))
    kept = [i for i in plan["items"] if i["status"] == "included_reference_label"]
    pending = [i for i in plan["items"] if i["status"] == "pending_review"]
    issues = Counter()
    for item in pending:
        issues.update({r["code"] for r in item["reasons"]})
    summary = {"purpose": PURPOSE, "raw_images": len(audit["records"]), "filename_families": len(plan["family_reasons"]),
               "source_components_all": len(plan["source_components"]),
               "source_components_included": len({i["source_group_id"] for i in kept}),
               "independent_people_verified": False, "counts": counts, "included_images": len(kept),
               "included_by_label": dict(Counter(i["reference_label"] for i in kept)),
               "status_counts": statuses, "pending_review_representatives": len(pending),
               "pending_review_by_label": dict(Counter(i["reference_label"] for i in pending)),
               "pending_reason_counts_nonexclusive": dict(issues), "unresolved_relation_evidence_count": len(plan["unresolved_relations"]),
               "confirmed_label_conflict_groups": plan["label_conflicts"],
               "baseline_loader_ready": all(counts[s][label] > 0 for s in SPLITS for label in SHAPES),
               "baseline_recommendation": "experimental_reference_labels_only_subject_independence_not_proven",
               "official_finetuning_ready": False, "labels_measurement_verified": False,
               "remaining_risks": ["Source components are not verified person identities; undetected shared people/sessions remain possible.",
                                   "Pose pass cannot guarantee absence of collage, cropping, loose clothing or pose bias.",
                                   "Only uploader-declared licensing; individual photo provenance unverified.",
                                   "Inherited augmentation, stretch and weak reference labels remain; original images unavailable.",
                                   "Pending relationships are quarantined; future human decisions require a new version without silently moving evaluation groups."],
               "raw_unchanged": True}
    (output / "reports").mkdir(exist_ok=True)
    write_json(output / "reports/summary.json", summary)
    rows = ["# cleaned_v1 — nhãn tham khảo, chưa xác thực số đo", "", "| Lớp | Train | Valid | Test | Tổng |", "|---|---:|---:|---:|---:|"]
    rows += [f"| {label} | {counts['train'][label]} | {counts['valid'][label]} | {counts['test'][label]} | {sum(counts[s][label] for s in SPLITS)} |" for label in SHAPES]
    rows += ["", f"Raw: {len(audit['records'])}; giữ: {len(kept)}; chờ rà soát: {len(pending)}.",
             f"Trạng thái mỗi file raw (không chồng lấn): {statuses}",
             f"Nhóm nguồn trong bản dùng thử: {summary['source_components_included']}; chưa phải số người độc lập.",
             "", "Mở ../review/index.html để xem ảnh và bằng chứng. Không có nhãn mới được suy từ YOLO.",
             "Chưa sẵn sàng fine-tuning chính thức. Baseline chỉ kiểm tra kỹ thuật trên nhãn tham khảo.",
             "Ảnh raw không thay đổi; không tạo augmentation mới, không khôi phục được ảnh gốc từ phiên bản tăng cường sẵn có."]
    (output / "reports/summary.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    check = verify_cleaned(output)
    if check["errors"]:
        raise ValueError("Prepared dataset failed verification: " + "; ".join(check["errors"]))
    return summary


def verify_cleaned(output=DEFAULT_OUTPUT):
    """Read-only integrity/leakage check, not an accuracy or label-truth test."""
    raw, output, audit = load_audit(output)
    manifest = read_json(output / "manifest.json")
    checksums = read_json(output / "checksums.json")
    errors = []
    if manifest.get("purpose") != PURPOSE or manifest.get("audit_sha256") != sha256(output / "audit.json"):
        errors.append("Manifest/audit mismatch.")
    if manifest.get("quality_sha256") != sha256(output / "quality.json"):
        errors.append("Quality evidence changed.")
    quality = read_json(output / "quality.json")
    if (quality.get("purpose") != "quality_triage_only_not_body_shape_labels"
            or quality.get("audit_sha256") != sha256(output / "audit.json")
            or quality.get("code_sha256") != sha256(SERVICE_ROOT / "app/services/pose_detector.py")
            or quality.get("model_sha256") != sha256(SERVICE_ROOT / "weights/yolov8n-pose.pt")):
        errors.append("Quality/model provenance is stale.")
    effective, additions_hash = effective_audit(audit, output)
    if manifest.get("review_additions_sha256") != additions_hash:
        errors.append("Additional visual review changed since build.")
    expected = curation_plan(effective, quality)
    expected_assignments = assign_components(expected, seed=manifest["seed"])
    if manifest.get("source_group_assignments") != expected_assignments:
        errors.append("Source split assignments changed.")
    observed = {i["raw_path"]: i for i in manifest["items"]}
    if len(observed) != len(manifest["items"]) or set(observed) != {i["raw_path"] for i in expected["items"]}:
        errors.append("Manifest does not partition each raw image exactly once.")
    families, groups, copied = defaultdict(set), defaultdict(set), {}
    for prior in expected["items"]:
        item = observed.get(prior["raw_path"], {})
        if any(item.get(k) != value for k, value in prior.items()):
            errors.append(f"Curation metadata altered: {prior['raw_path']}")
        if item.get("status") != "included_reference_label":
            if item.get("cleaned_path"):
                errors.append("Pending/excluded image has a training path.")
            continue
        path = item.get("cleaned_path")
        try:
            target = local_path(output, path)
            parts = Path(path).parts
            if len(parts) != 3 or parts[0] not in SPLITS or parts[1] != item["reference_label"] or parts[0] != item.get("reserved_split"):
                raise ValueError("Invalid cleaned folder label/split.")
            if not target.is_file() or sha256(target) != item["raw_sha256"]:
                raise ValueError("Missing/modified copied image.")
            if os.path.samefile(target, local_path(raw, item["raw_path"])):
                raise ValueError("Cleaned image must be an independent copy, not a link to raw.")
            copied[path] = item["raw_sha256"]
            families[item["family"]].add(path)
            groups[item["source_group_id"]].add(parts[0])
        except (ValueError, TypeError, OSError) as exc:
            errors.append(f"{path}: {exc}")
    actual = {p.relative_to(output).as_posix() for s in SPLITS for p in local_path(output, s).rglob("*") if p.is_file()}
    if actual != set(copied) or copied != checksums.get("copied") or checksums.get("raw") != audit["raw_snapshot"]:
        errors.append("Unexpected images or checksum inventory mismatch.")
    if any(len(paths) > 1 for paths in families.values()):
        errors.append("Multiple variants from one filename family entered the prepared images.")
    if any(len(splits) > 1 for splits in groups.values()):
        errors.append("Known/suspected source component crosses split boundaries.")
    if checksums.get("cleaning_code_sha256") != sha256(Path(__file__)):
        errors.append("Cleaning code changed since build; use a new dataset version.")
    return {"errors": errors, "copied_images": len(copied), "source_groups": len(groups),
            "raw_files_verified": len(audit["raw_snapshot"]), "source_group_leakage_detected": any(len(s) > 1 for s in groups.values()),
            "measurement_verified_labels": False, "official_finetuning_ready": False}
