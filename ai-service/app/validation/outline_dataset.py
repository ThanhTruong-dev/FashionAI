"""Dataset inventory, immutable evidence checks and explicit manual references."""

from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
from uuid import uuid4

import numpy as np
from PIL import Image

from app.services.pose_detector import SERVICE_ROOT
from app.utils.image_utils import load_image

DEFAULT_DATASET = SERVICE_ROOT/"datasets"/"model_2_2_validation"
TEMPLATES = SERVICE_ROOT/"validation"/"model_2_2"
LEVELS = ("shoulder_proxy","waist_proxy","hip_proxy")
ANCHORS = ("shoulder_left","shoulder_right","hip_left","hip_right")
GROUPS = ("eligible","arms_near","arms_occluded","view_tilt","loose_clothing","cropped_or_poor_image")


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda:stream.read(1024*1024),b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path):
    def reject_constant(value):
        raise ValueError(f"Non-finite JSON number: {value}")
    return json.loads(Path(path).read_text(encoding="utf-8-sig"),parse_constant=reject_constant)


def write_json(path,data,*,overwrite=False):
    path = Path(path).resolve()
    if not path.is_relative_to(SERVICE_ROOT):
        raise ValueError("Writes must stay inside ai-service.")
    if path.exists() and not overwrite:
        raise ValueError(f"Refusing to overwrite: {path}")
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary = path.with_name(path.name+f".{uuid4().hex}.tmp")
    try:
        temporary.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def dataset_root(path=DEFAULT_DATASET):
    root = Path(path).expanduser().resolve()
    if not root.is_relative_to(SERVICE_ROOT):
        raise ValueError("Dataset must be inside ai-service.")
    return root


def local_path(root,relative):
    if not isinstance(relative,str) or not relative or Path(relative).is_absolute():
        raise ValueError("Expected a non-empty relative dataset path.")
    path = (root/relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Dataset path escapes its root.")
    return path


def initialize(root):
    root = dataset_root(root)
    for name in ("images","annotations","annotations/masks","permissions","runs","reports"):
        (root/name).mkdir(parents=True,exist_ok=True)
    if not (root/"manifest.json").exists():
        write_json(root/"manifest.json",{"schema_version":1,"purpose":"model_2_2_validation_not_training","items":[]})
    return root


def load_manifest(root):
    manifest = read_json(root/"manifest.json")
    if (not isinstance(manifest,dict) or manifest.get("schema_version") != 1
            or manifest.get("purpose") != "model_2_2_validation_not_training"
            or not isinstance(manifest.get("items"),list)):
        raise ValueError("Invalid validation manifest schema/purpose.")
    return manifest


def add_item(root,image_id,image_path):
    root = dataset_root(root)
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",image_id):
        raise ValueError("image_id must use 1-64 letters, digits, underscores or hyphens.")
    path = local_path(root,image_path)
    if not path.is_relative_to(root/"images"):
        raise ValueError("Register an existing image inside the dataset images folder.")
    load_image(path)
    original_hash = sha256(root/"manifest.json")
    manifest = load_manifest(root)
    if any(i.get("image_id") == image_id for i in manifest["items"]):
        raise ValueError("image_id already exists.")
    item = read_json(TEMPLATES/"metadata.template.json")
    item.update(image_id=image_id,image_path=path.relative_to(root).as_posix(),
                annotation_path=f"annotations/{image_id}.json")
    manifest["items"].append(item)
    if sha256(root/"manifest.json") != original_hash:
        raise ValueError("Manifest changed while registering the image; retry.")
    write_json(root/"manifest.json",manifest,overwrite=True)
    return item


def image_fingerprint(path):
    original_hash = sha256(path)
    image = load_image(path)
    digest = hashlib.sha256(f"{image.width}x{image.height}:RGB:".encode()+image.tobytes()).hexdigest()
    small = np.asarray(image.convert("L").resize((9,8),Image.Resampling.LANCZOS))
    bits = (small[:,1:] > small[:,:-1]).flatten()
    dhash = sum(int(bit) << i for i,bit in enumerate(bits))
    if sha256(path)!=original_hash:
        raise ValueError("Image changed while being decoded.")
    return {"file_sha256":original_hash,"pixels_sha256":digest,"dhash":f"{dhash:016x}",
            "width":image.width,"height":image.height}


def manual_levels(anchors):
    if set(anchors) != set(ANCHORS):
        raise ValueError("Four independent manual shoulder/hip anchors required.")
    sy = (anchors["shoulder_left"][1]+anchors["shoulder_right"][1])/2
    hy = (anchors["hip_left"][1]+anchors["hip_right"][1])/2
    torso = hy-sy
    if torso <= 0:
        raise ValueError("Manual hip level must be below the shoulder level.")
    return {"shoulder_proxy":sy+.03*torso,"waist_proxy":sy+.60*torso,"hip_proxy":hy},torso


def parse_timestamp(value):
    if not isinstance(value,str):
        raise ValueError("Review date must be an ISO timestamp with timezone.")
    parsed = datetime.fromisoformat(value.replace("Z","+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Review date needs timezone, e.g. 2026-10-18T09:00:00Z.")
    return parsed


def validate_annotation(root,item,info):
    path = local_path(root,item["annotation_path"])
    annotation = read_json(path)
    if (annotation.get("schema_version") != 1 or annotation.get("protocol") != "visible_outline_proxy_v2"
            or annotation.get("reference_kind") != "visible_clothing_outline_not_anatomical_body"
            or annotation.get("image_id") != item["image_id"]
            or annotation.get("file_sha256") != info["file_sha256"]
            or annotation.get("image_size") != {"width":info["width"],"height":info["height"]}):
        raise ValueError("Manual reference schema/image/hash mismatch.")
    if not annotation.get("reviewer_id") or not annotation.get("reviewed_at"):
        raise ValueError("Manual reference needs reviewer_id and reviewed_at.")
    parse_timestamp(annotation["reviewed_at"])
    if annotation.get("boundary_quality") not in {"clear","uncertain"}:
        raise ValueError("Manual boundary quality must be clear or uncertain.")
    anchors = annotation.get("anchors",{})
    for point in anchors.values():
        if (not isinstance(point,list) or len(point)!=2 or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in point)
                or not 0<=point[0]<info["width"] or not 0<=point[1]<info["height"]):
            raise ValueError("Manual anchor outside the corrected source image.")
    levels,_ = manual_levels(anchors)
    if (anchors["shoulder_left"][0]>=anchors["shoulder_right"][0]
            or anchors["hip_left"][0]>=anchors["hip_right"][0]):
        raise ValueError("Manual left/right anchors refer to the left/right of the image.")
    for name,y in levels.items():
        section = annotation.get("sections",{}).get(name,{})
        values = [section.get(k) for k in ("y","left_x","right_x")]
        if not all(isinstance(v,(int,float)) and math.isfinite(v) for v in values):
            raise ValueError("Incomplete manual cross-section.")
        if abs(section["y"]-y)>.51 or not 0<=section["left_x"]<section["right_x"]<info["width"] or not 0<=y<info["height"]:
            raise ValueError("Manual section must use independent-anchor proxy level and in-image endpoints.")
    if annotation.get("person_mask_path"):
        mask_path = local_path(root,annotation["person_mask_path"])
        with Image.open(mask_path) as source:
            if source.size != (info["width"],info["height"]):
                raise ValueError("Manual mask must match corrected image dimensions.")
            mask = np.asarray(source.convert("L"))
        if not np.isin(mask,[0,1,255]).all() or not mask.any():
            raise ValueError("Manual mask must be non-empty binary foreground/background.")
    return annotation


def check_dataset(root):
    root = dataset_root(root)
    manifest = load_manifest(root)
    errors,warnings,records = [],[],[]
    ids,paths = set(),set()
    for item in manifest["items"]:
        image_id = item.get("image_id","<missing>") if isinstance(item,dict) else "<invalid>"
        if not isinstance(item,dict):
            errors.append(f"{image_id}: metadata must be an object")
            continue
        if type(item.get("include")) is not bool:
            errors.append(f"{image_id}: include must be true/false")
            continue
        if not item["include"]:
            continue
        if not isinstance(image_id,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",image_id) or image_id in ids:
            errors.append(f"{image_id}: missing/invalid/duplicate image_id")
            continue
        ids.add(image_id)
        record = {"image_id":image_id,"item":item,"annotation":None,"fingerprint":None,"valid_real":False}
        records.append(record)
        try:
            image_path = local_path(root,item.get("image_path"))
            if not image_path.is_relative_to(root/"images") or image_path in paths:
                raise ValueError("Image must have a unique path inside images/.")
            paths.add(image_path)
            record["fingerprint"] = image_fingerprint(image_path)
            if item.get("image_kind") != "real_photo":
                raise ValueError("Only operator-confirmed real_photo images belong in human validation.")
            source = item.get("source",{})
            if (source.get("kind") not in {"own_photo","licensed","permission_granted"}
                    or source.get("rights_status") != "confirmed"
                    or not source.get("reference") or not source.get("usage_note")):
                raise ValueError("Permission/source confirmation is incomplete; not eligible to run.")
            if source.get("evidence_path") and not local_path(root,source["evidence_path"]).is_file():
                raise ValueError("Permission evidence file is missing.")
            if not item.get("subject_id") or item.get("split") not in {"development","holdout"} or item.get("group") not in GROUPS:
                raise ValueError("subject_id, split or group incomplete.")
            capture = item.get("capture",{})
            choices = {"view":{"front","side","back","unknown"},"clothing_fit":{"fitted","loose","unknown"},
                       "full_body":{"yes","no","uncertain"},"occlusion":{"none","mild","severe","uncertain"},
                       "arms":{"clear","near_body","over_torso","uncertain"}}
            if any(capture.get(k) not in values for k,values in choices.items()) or not capture.get("pose") or not capture.get("clothing_type"):
                raise ValueError("Capture pose/occlusion/clothing metadata incomplete.")
            review = item.get("manual_review",{})
            if review.get("status") not in {"pending","reviewed"} or review.get("expected") not in {"estimate","reject","uncertain"}:
                raise ValueError("Invalid manual review status/expected outcome.")
            if review["status"] == "reviewed" and (not review.get("reviewer_id") or not review.get("reviewed_at") or not review.get("reason_notes")):
                raise ValueError("A reviewed image needs reviewer, date and independent reason notes.")
            if review["status"] == "reviewed":
                parse_timestamp(review["reviewed_at"])
            if review.get("second_review") not in {"pending","agree","disagree"}:
                raise ValueError("second_review must be pending, agree or disagree.")
            if review["status"] == "pending":
                warnings.append(f"{image_id}: manual_review_pending")
            annotation_path = item.get("annotation_path","")
            if annotation_path and local_path(root,annotation_path).exists():
                record["annotation"] = validate_annotation(root,item,record["fingerprint"])
            elif review.get("expected") == "estimate":
                warnings.append(f"{image_id}: manual_reference_missing")
            record["valid_real"] = True
        except (ValueError,OSError,KeyError,TypeError,AttributeError) as exc:
            errors.append(f"{image_id}: {exc}")
    duplicates,near = [],[]
    for index,a in enumerate(records):
        if a["fingerprint"] is None:
            continue
        for b in records[index+1:]:
            if b["fingerprint"] is None:
                continue
            fa,fb = a["fingerprint"],b["fingerprint"]
            pair = [a["image_id"],b["image_id"]]
            if fa["file_sha256"] == fb["file_sha256"] or fa["pixels_sha256"] == fb["pixels_sha256"]:
                duplicates.append({"images":pair,"kind":"identical_file" if fa["file_sha256"]==fb["file_sha256"] else "identical_decoded_pixels"})
            else:
                distance = (int(fa["dhash"],16)^int(fb["dhash"],16)).bit_count()
                if distance <= 5:
                    resolved = all(r["item"].get("duplicate_review") == "distinct" for r in (a,b))
                    near.append({"images":pair,"dhash_distance":distance,"human_marked_distinct":resolved})
    for pair in duplicates:
        errors.append(f"Duplicate active images: {pair['images']} ({pair['kind']})")
    for pair in near:
        if not pair["human_marked_distinct"]:
            warnings.append(f"Near duplicate needs visual review: {pair['images']}")
    subjects = defaultdict(set)
    for r in records:
        subjects[r["item"].get("subject_id")].add(r["item"].get("split"))
    leakage = sorted(str(s) for s,splits in subjects.items() if s and len(splits)>1)
    if leakage:
        errors.append(f"Subjects overlap development/holdout: {leakage}")
    registered = {r["item"].get("image_path") for r in records}
    unregistered = sorted(p.relative_to(root).as_posix() for p in (root/"images").rglob("*")
                          if p.is_file() and p.suffix.lower() in {".jpg",".jpeg",".png",".webp"}
                          and p.relative_to(root).as_posix() not in registered)
    if unregistered:
        warnings.append(f"Unregistered/excluded image files: {len(unregistered)}")
    if not records:
        warnings.append("Dataset is empty: no real-person validation evidence exists.")
    return {"root":str(root),"active_images":len(records),"valid_real_images":sum(r["valid_real"] for r in records),
            "errors":errors,"warnings":warnings,
            "duplicates":duplicates,"near_duplicates":near,"unregistered_images":unregistered,
            "groups":dict(Counter(r["item"].get("group","unknown") for r in records)),
            "splits":dict(Counter(r["item"].get("split","unknown") for r in records)),
            "subjects":len([s for s in subjects if s]),"records":records}


def public_inventory(inventory):
    return {k:v for k,v in inventory.items() if k != "records"}


def utc_now():
    return datetime.now(timezone.utc).isoformat()
