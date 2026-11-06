"""Evidence-first five-shape metadata and identity-grouped split preparation.

Reuses the Model 2.2 inventory's safe paths, image loader and fingerprints.
Never calls YOLO, derives a body label, copies images, or trains a model.
"""

from collections import Counter, defaultdict
import hashlib
import math
from pathlib import Path
import re

from app.services.pose_detector import SERVICE_ROOT
from app.validation.outline_dataset import (
    dataset_root, image_fingerprint, local_path, parse_timestamp, read_json,
    sha256, utc_now, write_json,
)

DEFAULT_DATASET = SERVICE_ROOT / "datasets" / "body_shape_classification"
TEMPLATES = SERVICE_ROOT / "data_prep" / "body_shapes"
SHAPES = ("pear", "apple", "hourglass", "rectangle", "inverted_triangle")
LABELS = (*SHAPES, "unknown")
SPLITS = ("train", "validation", "test")
MEASUREMENTS = ("bust_circumference", "waist_circumference", "high_hip_circumference",
                "hip_circumference", "shoulder_breadth")
PURPOSE = "body_shape_finetuning_preparation"
ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,96}")
_UNBOUND = object()


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _identifier(value):
    return isinstance(value, str) and ID_PATTERN.fullmatch(value) is not None


def _bound_file(root, relative, expected_hash=_UNBOUND):
    path = local_path(root, relative)
    _require(path.is_file() and path.stat().st_size > 0, f"Missing/empty evidence: {relative}")
    if expected_hash is not _UNBOUND:
        _require(isinstance(expected_hash, str) and sha256(path) == expected_hash,
                 f"Evidence hash mismatch: {relative}")
    return path


def load_manifest(root):
    data = read_json(root / "manifest.json")
    _require(isinstance(data, dict) and data.get("schema_version") == 1
             and data.get("purpose") == PURPOSE and isinstance(data.get("items"), list)
             and isinstance(data.get("near_duplicate_decisions"), list), "Invalid body-shape manifest.")
    return data


def initialize(root=DEFAULT_DATASET):
    root = dataset_root(root)
    if (root / "manifest.json").exists():
        load_manifest(root)  # Never reuse or overwrite the Model 2.2 validation dataset.
    for name in ("images/real", "images/synthetic_3d", "evidence", "permissions", "assets", "splits", "reports"):
        local_path(root, name).mkdir(parents=True, exist_ok=True)
    if not (root / "protocol.json").exists():
        write_json(root / "protocol.json", read_json(TEMPLATES / "protocol.template.json"))
    if not (root / "manifest.json").exists():
        write_json(root / "manifest.json", {
            "schema_version": 1, "purpose": PURPOSE, "protocol_path": "protocol.json",
            "near_duplicate_decisions": [], "items": [],
        })
    return root


def add_item(root, image_id, image_path, *, domain="unknown", subject_id="", leakage_group_id=""):
    root = dataset_root(root)
    _require(_identifier(image_id), "Invalid image_id: use letters, digits, _ or -.")
    _require(domain in {"unknown", "real", "synthetic_3d"}, "Invalid image domain.")
    _require(not subject_id or _identifier(subject_id), "Invalid subject_id.")
    _require(not leakage_group_id or _identifier(leakage_group_id), "Invalid leakage_group_id.")
    path = local_path(root, image_path)
    _require(path.is_relative_to(local_path(root, "images")), "Image must already be inside dataset images/.")
    info = image_fingerprint(path)
    original_hash = sha256(root / "manifest.json")
    manifest = load_manifest(root)
    _require(not any(i.get("image_id") == image_id for i in manifest["items"] if isinstance(i, dict)),
             "image_id already exists.")
    _require(not any(i.get("image_path") == path.relative_to(root).as_posix()
                     for i in manifest["items"] if isinstance(i, dict)), "Image path already registered.")
    item = read_json(TEMPLATES / "metadata.template.json")
    item.update(image_id=image_id, image_path=path.relative_to(root).as_posix(), domain=domain,
                subject_id=subject_id, leakage_group_id=leakage_group_id, fingerprint=info)
    manifest["items"].append(item)
    _require(sha256(root / "manifest.json") == original_hash, "Manifest changed; retry registration.")
    write_json(root / "manifest.json", manifest, overwrite=True)
    return item


def _reviewers(entries):
    _require(isinstance(entries, list) and len(entries) >= 2, "Two independent reviewers required.")
    ids = set()
    for reviewer in entries:
        _require(isinstance(reviewer, dict) and _identifier(reviewer.get("reviewer_id")), "Invalid reviewer.")
        _require(reviewer["reviewer_id"] not in ids, "Reviewers must be different people.")
        ids.add(reviewer["reviewer_id"])
        parse_timestamp(reviewer.get("reviewed_at"))


def validate_protocol(root, manifest):
    path = _bound_file(root, manifest.get("protocol_path"))
    data = read_json(path)
    _require(isinstance(data, dict) and data.get("schema_version") == 1
             and data.get("protocol_id") == "fashionai_five_shapes" and _text(data.get("version")),
             "Invalid label protocol.")
    _require(data.get("status") in {"draft", "approved"}, "Protocol status must be draft or approved.")
    _require(set(data.get("class_definitions", {})) == set(SHAPES)
             and all(_text(v) for v in data["class_definitions"].values()), "Five class definitions required.")
    _require(data.get("measurement_names") == list(MEASUREMENTS), "Protocol measurement names mismatch.")
    if data["status"] == "approved":
        _require(_text(data.get("scope")) and _text(data.get("boundary_policy")), "Define scope and boundary policy.")
        _require(set(data.get("decision_rules", {})) == set(SHAPES)
                 and all(_text(v) for v in data["decision_rules"].values()),
                 "Approved protocol requires explicit, independently validated decision rules for all five classes.")
        _require(isinstance(data.get("source_references"), list) and data["source_references"]
                 and all(_text(v) for v in data["source_references"]), "Protocol sources required.")
        _bound_file(root, data.get("validation_evidence_path"), data.get("validation_evidence_sha256", ""))
        _reviewers(data.get("approvals"))
    return data


def _measurement_evidence(root, item):
    label = item["label"]
    path = _bound_file(root, label.get("evidence_path"), label.get("evidence_sha256", ""))
    evidence = read_json(path)
    expected = "measured_person" if item["domain"] == "real" else "measured_mesh"
    _require(isinstance(evidence, dict) and evidence.get("schema_version") == 1
             and evidence.get("kind") == expected and evidence.get("subject_id") == item["subject_id"]
             and evidence.get("units") == "cm", "Label evidence must be independent subject-bound measurements in cm.")
    _require(_identifier(evidence.get("assessor_id")), "Measurement assessor required.")
    parse_timestamp(evidence.get("measured_at"))
    _bound_file(root, evidence.get("method_document_path"), evidence.get("method_document_sha256", ""))
    values = evidence.get("measurements", {})
    _require(isinstance(values, dict) and set(values) == set(MEASUREMENTS), "Five independent measurements required.")
    for name, measurement in values.items():
        _require(isinstance(measurement, dict), f"Invalid measurement: {name}")
        value, uncertainty = measurement.get("value"), measurement.get("uncertainty")
        _require(type(value) in {int, float} and math.isfinite(value) and value > 0
                 and type(uncertainty) in {int, float} and math.isfinite(uncertainty)
                 and 0 <= uncertainty < value, f"Positive measurement and finite uncertainty required: {name}")
    if item["domain"] == "synthetic_3d":
        _require(evidence.get("mesh_sha256") == item["synthetic"]["mesh_sha256"], "Measurement must match source mesh.")


def _validate_item(root, item, protocol):
    _require(item.get("domain") in {"real", "synthetic_3d"}, "Declare domain real or synthetic_3d.")
    _require(_identifier(item.get("subject_id")) and _identifier(item.get("leakage_group_id")),
             "Pseudonymous subject_id and leakage_group_id required.")
    source = item.get("source", {})
    _require(isinstance(source, dict) and source.get("rights_status") == "confirmed"
             and _text(source.get("reference")) and _text(source.get("license_or_permission")),
             "Confirmed usage rights, source and permission/license notes required.")
    _bound_file(root, source.get("evidence_path"), source.get("evidence_sha256", ""))
    if item["domain"] == "synthetic_3d":
        synthetic = item.get("synthetic", {})
        _require(isinstance(synthetic, dict) and all(_text(synthetic.get(k)) for k in ("generator", "version"))
                 and _identifier(synthetic.get("family_id")), "Generator/version and independent mesh family_id required.")
        _bound_file(root, synthetic.get("mesh_path"), synthetic.get("mesh_sha256", ""))
        _bound_file(root, synthetic.get("parameters_path"), synthetic.get("parameters_sha256", ""))
        _bound_file(root, synthetic.get("render_settings_path"), synthetic.get("render_settings_sha256", ""))
    capture = item.get("capture", {})
    choices = {"view": {"front", "side", "back", "oblique", "unknown"},
               "pose": {"standing_neutral", "other", "unknown"},
               "full_body": {"yes", "no", "unknown"},
               "occlusion": {"none", "partial", "severe", "unknown"},
               "clothing_fit": {"fitted", "loose", "unknown"}}
    _require(isinstance(capture, dict) and all(capture.get(k) in v for k, v in choices.items()),
             "Invalid capture metadata.")
    label = item.get("label", {})
    _require(isinstance(label, dict) and label.get("value") in LABELS
             and label.get("status") in {"pending", "verified", "unknown", "disputed"}, "Invalid label/status.")
    if label["status"] in {"unknown", "disputed"}:
        _require(label["value"] == "unknown" and _text(label.get("rationale")),
                 "Unknown/disputed labels require unknown value and a reason.")
    if label["status"] == "verified":
        _require(label["value"] in SHAPES, "unknown is a rejection state, not a verified sixth shape.")
        _require(protocol["status"] == "approved" and label.get("protocol_version") == protocol["version"],
                 "Verified label requires the approved protocol version.")
        _measurement_evidence(root, item)
        _reviewers(label.get("reviewers"))
        _require(all(r.get("decision") == label["value"] and _text(r.get("rationale")) for r in label["reviewers"])
                 and _text(label.get("rationale")), "Reviewers must agree with evidence-based rationale.")
    review = item.get("visual_review", {})
    _require(isinstance(review, dict) and review.get("status") in {"pending", "reviewed"}
             and review.get("observability") in {"clear", "uncertain", "unusable"}, "Invalid visual review.")
    if review["status"] == "reviewed":
        _require(_identifier(review.get("reviewer_id")) and _text(review.get("reason")), "Visual review identity/reason required.")
        parse_timestamp(review.get("reviewed_at"))
    clear_capture = capture == {"view": "front", "pose": "standing_neutral", "full_body": "yes",
                                 "occlusion": "none", "clothing_fit": "fitted"}
    return (label["status"] == "verified" and review["status"] == "reviewed"
            and review["observability"] == "clear" and clear_capture)


def identity_groups(records):
    """Union subject, declared lineage and synthetic family; never group by label."""
    parent = {r["item"]["image_id"]: r["item"]["image_id"] for r in records}

    def find(key):
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    seen = {}
    for record in records:
        item = record["item"]
        tokens = [("subject", item["subject_id"]), ("lineage", item["leakage_group_id"])]
        if item["domain"] == "synthetic_3d":
            tokens.append(("mesh_family", item["synthetic"]["family_id"]))
            tokens.append(("mesh_hash", item["synthetic"]["mesh_sha256"]))
        for token in tokens:
            if token in seen:
                parent[find(item["image_id"])] = find(seen[token])
            else:
                seen[token] = item["image_id"]
    groups = defaultdict(list)
    for record in records:
        groups[find(record["item"]["image_id"])].append(record)
    return sorted(groups.values(), key=lambda group: min(r["item"]["image_id"] for r in group))


def _pair_decision(manifest, a, b):
    ids = {a["item"]["image_id"], b["item"]["image_id"]}
    for decision in manifest["near_duplicate_decisions"]:
        if not isinstance(decision, dict) or set(decision.get("image_ids", [])) != ids:
            continue
        _require(decision.get("decision") == "distinct_people" and _identifier(decision.get("reviewer_id"))
                 and _text(decision.get("reason")), "Near-duplicate decision requires distinct_people, reviewer and reason.")
        parse_timestamp(decision.get("reviewed_at"))
        _require(decision.get("file_sha256") == {r["item"]["image_id"]: r["fingerprint"]["file_sha256"] for r in (a, b)},
                 "Stale near-duplicate decision.")
        return True
    return False


def check_dataset(root=DEFAULT_DATASET):
    root = dataset_root(root)
    manifest_hash = sha256(root / "manifest.json")
    manifest = load_manifest(root)
    protocol_path = local_path(root, manifest.get("protocol_path"))
    protocol_hash = sha256(protocol_path)
    protocol = validate_protocol(root, manifest)
    errors, warnings, records, fingerprints = [], [], [], {}
    image_ids, image_paths = set(), set()
    included = 0
    for item in manifest["items"]:
        image_id = item.get("image_id", "<missing>") if isinstance(item, dict) else "<invalid>"
        try:
            _require(isinstance(item, dict) and type(item.get("include")) is bool, "Item/include must be object/boolean.")
            _require(_identifier(image_id) and image_id not in image_ids, "Missing/invalid/duplicate image_id.")
            image_ids.add(image_id)
            if not item["include"]:
                continue
            included += 1
            path = local_path(root, item.get("image_path"))
            _require(path.is_relative_to(local_path(root, "images")) and path not in image_paths,
                     "Image path must be unique and inside images/.")
            image_paths.add(path)
            info = image_fingerprint(path)
            fingerprints[image_id] = info
            _require(item.get("fingerprint") == info, "Source image changed since registration; do not silently relink labels.")
            eligible = _validate_item(root, item, protocol)
            records.append({"item": item, "fingerprint": info, "supervised_eligible": eligible})
        except (ValueError, OSError, TypeError, KeyError, AttributeError) as exc:
            errors.append(f"{image_id}: {exc}")
    groups = identity_groups(records)
    membership = {r["item"]["image_id"]: n for n, group in enumerate(groups) for r in group}
    exact, near = [], []
    # Include image-valid records even when their rights/labels are incomplete.
    ids = sorted(fingerprints)
    record_by_id = {r["item"]["image_id"]: r for r in records}
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            fa, fb = fingerprints[a], fingerprints[b]
            if fa["file_sha256"] == fb["file_sha256"] or fa["pixels_sha256"] == fb["pixels_sha256"]:
                exact.append([a, b])
                errors.append(f"Exact duplicate images: {a}, {b}. Exclude one explicitly; no files deleted.")
            elif (int(fa["dhash"], 16) ^ int(fb["dhash"], 16)).bit_count() <= 5:
                pair = {"image_ids": [a, b], "resolved": False}
                if a in membership and b in membership:
                    try:
                        pair["resolved"] = membership[a] == membership[b] or _pair_decision(manifest, record_by_id[a], record_by_id[b])
                    except (ValueError, TypeError, KeyError) as exc:
                        errors.append(f"Near duplicate {a}, {b}: {exc}")
                near.append(pair)
                if not pair["resolved"]:
                    errors.append(f"Review near duplicate {a}, {b}: share lineage if related, otherwise record a hash-bound distinct_people decision.")
    subject_labels = defaultdict(set)
    for r in records:
        label = r["item"]["label"]
        if label["status"] == "verified":
            subject_labels[r["item"]["subject_id"]].add((label["value"], label["evidence_sha256"]))
    for subject, labels in subject_labels.items():
        if len(labels) > 1:
            errors.append(f"Conflicting verified label/evidence for subject {subject}; resolve measurement session before splitting.")
    unregistered = sorted(p.relative_to(root).as_posix() for p in local_path(root, "images").rglob("*")
                          if p.is_file() and p.resolve() not in image_paths)
    if not included:
        warnings.append("Dataset is empty: no human or synthetic validation/training evidence.")
    if protocol["status"] != "approved":
        warnings.append("Label protocol is draft; no verified supervised labels may be used.")
    pending = sum(not r["supervised_eligible"] for r in records)
    if pending:
        warnings.append(f"{pending} valid inventory images are pending/unknown/disputed or visually unsuitable; excluded from supervised counts.")
    if unregistered:
        warnings.append(f"{len(unregistered)} unregistered files under images/; not counted as dataset samples.")
    if sha256(root / "manifest.json") != manifest_hash or sha256(protocol_path) != protocol_hash:
        errors.append("Metadata/protocol changed during inventory; retry after saving files.")
    return {
        "root": str(root), "registered_items": len(manifest["items"]), "included_images": included,
        "manifest_sha256": manifest_hash, "protocol_sha256": protocol_hash,
        "valid_inventory_images": len(records), "subjects": len({r["item"]["subject_id"] for r in records}),
        "independent_groups": len(groups), "domains": dict(Counter(r["item"]["domain"] for r in records)),
        "declared_label_counts": {label: sum(r["item"]["label"]["value"] == label for r in records) for label in LABELS},
        "verified_label_counts": {label: sum(r["item"]["label"]["value"] == label
                                            and r["item"]["label"]["status"] == "verified" for r in records) for label in SHAPES},
        "label_status_counts": dict(Counter(r["item"]["label"]["status"] for r in records)),
        "supervised_eligible_images": sum(r["supervised_eligible"] for r in records),
        "protocol_status": protocol["status"], "errors": errors, "warnings": warnings,
        "exact_duplicates": exact, "near_duplicates": near, "unregistered_files": unregistered,
        "training_readiness": "not_assessed_data_preparation_only", "records": records,
    }


def public_inventory(inventory):
    return {k: v for k, v in inventory.items() if k != "records"}


def _stratum(record):
    item = record["item"]
    label = item["label"]["value"] if record["supervised_eligible"] else "unknown"
    return f"{item['domain']}:{label}"


def create_splits(root, output="splits/pilot_v1.json", *, seed=42, ratios=(.7, .15, .15)):
    """Deterministic approximate stratification of whole identity components.

    Includes unknown/pending images to reserve people before labeling; they never
    contribute supervised class counts. No copying, renaming or label generation.
    """
    root = dataset_root(root)
    _require(len(ratios) == 3 and all(type(r) in {int, float} and math.isfinite(r) and 0 < r < 1 for r in ratios)
             and abs(sum(ratios) - 1) < 1e-8, "Three positive split ratios must sum to 1.")
    inventory = check_dataset(root)
    _require(not inventory["errors"], "Fix inventory errors before splitting: " + "; ".join(inventory["errors"][:4]))
    groups = identity_groups(inventory["records"])
    _require(len(groups) >= 3, "At least three independent identity groups required for three non-empty splits.")
    manifest = load_manifest(root)
    before = inventory["manifest_sha256"]
    protocol_path = local_path(root, manifest["protocol_path"])
    protocol_hash = inventory["protocol_sha256"]
    totals = Counter(_stratum(r) for group in groups for r in group)
    def order(group):
        key = ",".join(sorted(r["item"]["image_id"] for r in group))
        return (-len(group), hashlib.sha256(f"{seed}:{key}".encode()).hexdigest())
    groups.sort(key=order)
    counts = {s: Counter() for s in SPLITS}
    assignments, group_assignments = {}, []
    for index, group in enumerate(groups):
        group_counts = Counter(_stratum(r) for r in group)
        empty = [s for s in SPLITS if not counts[s]]
        candidates = empty if len(groups) - index == len(empty) else SPLITS
        def cost(split):
            n = sum(counts[split].values())
            target = ratios[SPLITS.index(split)] * sum(totals.values())
            delta = ((n + len(group) - target) ** 2 - (n - target) ** 2) / max(target, 1)
            for label, count in group_counts.items():
                expected = ratios[SPLITS.index(split)] * totals[label]
                prior = counts[split][label]
                delta += ((prior + count - expected) ** 2 - (prior - expected) ** 2) / max(expected, 1)
            return delta, SPLITS.index(split)
        split = min(candidates, key=cost)
        counts[split].update(group_counts)
        image_ids = sorted(r["item"]["image_id"] for r in group)
        assignments.update({key: split for key in image_ids})
        group_assignments.append({"image_ids": image_ids, "split": split})
    plan = {
        "schema_version": 1, "purpose": PURPOSE, "created_at": utc_now(), "seed": seed,
        "ratios_requested": dict(zip(SPLITS, ratios)), "method": "identity_components_greedy_stratification_v1",
        "manifest_sha256": before, "protocol_sha256": protocol_hash,
        "images": {r["item"]["image_id"]: r["fingerprint"] for r in inventory["records"]},
        "assignments": assignments, "identity_groups": group_assignments,
        "note": "Assignments reserve unknown images too. Unknown is never a sixth supervised class. Scientific readiness is not assessed.",
    }
    _require(sha256(root / "manifest.json") == before and sha256(protocol_path) == protocol_hash,
             "Metadata/protocol changed during split creation; retry.")
    for r in inventory["records"]:
        _require(sha256(local_path(root, r["item"]["image_path"])) == r["fingerprint"]["file_sha256"],
                 "Image changed during split creation; retry.")
    audit = audit_splits(root, plan, inventory=inventory)
    _require(not audit["errors"], "Split validation failed: " + "; ".join(audit["errors"]))
    path = local_path(root, output)
    _require(path.is_relative_to(local_path(root, "splits")), "Split outputs must be new files under splits/.")
    write_json(path, plan)
    return path, audit


def audit_splits(root, plan, *, inventory=None):
    root = dataset_root(root)
    inventory = check_dataset(root) if inventory is None else inventory
    errors, warnings = list(inventory["errors"]), []
    _require(isinstance(plan, dict) and plan.get("schema_version") == 1 and plan.get("purpose") == PURPOSE,
             "Invalid split plan.")
    assignments = plan.get("assignments", {})
    _require(isinstance(assignments, dict), "Invalid split assignments.")
    manifest = load_manifest(root)
    records = inventory["records"]
    if plan.get("manifest_sha256") != sha256(root / "manifest.json") or plan.get("protocol_sha256") != sha256(local_path(root, manifest["protocol_path"])):
        errors.append("Stale split: manifest/protocol changed; create a new version and freeze before training.")
    if plan.get("images") != {r["item"]["image_id"]: r["fingerprint"] for r in records}:
        errors.append("Stale split: source images changed or inventory no longer matches.")
    if set(assignments) != {r["item"]["image_id"] for r in records} or any(s not in SPLITS for s in assignments.values()):
        errors.append("Split assignments must cover each included valid image exactly once with a valid split.")
    for group in identity_groups(records):
        if len({assignments.get(r["item"]["image_id"]) for r in group}) != 1:
            errors.append("Identity/mesh-family leakage across train/validation/test: " + ", ".join(r["item"]["image_id"] for r in group))
    counts = {s: {"images": 0, "subjects": set(), "domains": Counter(), "supervised_labels": Counter(),
                  "real_supervised_labels": Counter()} for s in SPLITS}
    for r in records:
        item = r["item"]
        split = assignments.get(item["image_id"])
        if split not in counts:
            continue
        current = counts[split]
        current["images"] += 1
        current["subjects"].add(item["subject_id"])
        current["domains"][item["domain"]] += 1
        if r["supervised_eligible"]:
            current["supervised_labels"][item["label"]["value"]] += 1
            if item["domain"] == "real":
                current["real_supervised_labels"][item["label"]["value"]] += 1
    for split, current in counts.items():
        current["subjects"] = len(current["subjects"])
        for key in ("domains", "supervised_labels", "real_supervised_labels"):
            current[key] = dict(current[key])
        if not current["images"]:
            errors.append(f"Empty split: {split}.")
        missing = [label for label in SHAPES if not current["supervised_labels"].get(label)]
        if missing:
            warnings.append(f"{split}: no supervised eligible samples for {', '.join(missing)}.")
    for split in ("validation", "test"):
        missing = [label for label in SHAPES if not counts[split]["real_supervised_labels"].get(label)]
        if missing:
            warnings.append(f"{split}: real-photo evaluation is incomplete for {', '.join(missing)}; synthetic results do not establish real-photo accuracy.")
    return {"errors": errors, "warnings": warnings, "counts": counts,
            "split_integrity_passed": not errors, "training_readiness": "not_assessed_data_preparation_only"}
