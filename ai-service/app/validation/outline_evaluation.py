"""Pilot metrics, reference comparison and explicit insufficient-evidence gates."""

from collections import Counter, defaultdict
import math
import importlib.metadata
from pathlib import Path
import statistics

import numpy as np
from PIL import Image

from app.services.pose_detector import SERVICE_ROOT
from app.validation.outline_dataset import (
    LEVELS, TEMPLATES, check_dataset, dataset_root, local_path, manual_levels, public_inventory,
    parse_timestamp, read_json, sha256, utc_now, write_json,
)

MODEL_FILES = (
    "app/services/pose_detector.py","app/services/person_segmenter.py",
    "app/services/body_measurement.py","app/services/body_outline_analyzer.py",
    "app/utils/validators.py","app/utils/image_utils.py",
    "weights/yolov8n-pose.pt","weights/yolov8n-seg.pt",
)


def model_fingerprints():
    fingerprint = {name:sha256(SERVICE_ROOT/name) for name in MODEL_FILES}
    fingerprint.update({"runtime:"+name:importlib.metadata.version(name)
                        for name in ("ultralytics","torch","torchvision","numpy","Pillow","opencv-python")})
    return fingerprint


def verify_outline_result(result,image_size,capture):
    if result.get("status") not in {"estimated_visible_outline","cannot_estimate"}:
        raise ValueError("Unexpected Model 2.2 status.")
    if result.get("body_shape") is not None or result.get("body_measurements") is not None:
        raise ValueError("Unexpected body label/measurement; only visible outline proxies are allowed.")
    image = result.get("image",{})
    if (image.get("width"),image.get("height")) != tuple(image_size):
        raise ValueError("Model output dimensions do not match the corrected source image.")
    declarations = result.get("capture_declarations",{})
    if declarations.get("view") != capture["view"] or declarations.get("clothing") != capture["clothing_fit"]:
        raise ValueError("Model result capture declarations do not match the frozen metadata.")
    if result["status"]=="cannot_estimate":
        if result.get("ratios") is not None or result.get("widths_px") is not None:
            raise ValueError("Refused estimates must not expose accepted ratios/widths.")
        return
    try:
        widths = [result["widths_px"][name]["median_width_px"] for name in LEVELS]
        if not all(isinstance(v,(int,float)) and math.isfinite(v) and v>0 for v in widths):
            raise ValueError("Invalid accepted widths.")
        s,w,h = widths
        expected = {"shoulder_proxy_to_hip_proxy":s/h,"waist_proxy_to_hip_proxy":w/h,"waist_proxy_to_shoulder_proxy":w/s}
        for name,value in expected.items():
            if not math.isclose(result["ratios"][name],value,rel_tol=1e-6,abs_tol=1e-9):
                raise ValueError("Ratios are inconsistent with the recorded pixel widths.")
        for name in LEVELS:
            y = result["analysis_regions"][name]["center_y"]
            if not isinstance(y,(int,float)) or not math.isfinite(y) or not 0<=y<image_size[1]:
                raise ValueError("Invalid accepted band coordinate.")
    except (KeyError,TypeError) as exc:
        raise ValueError("Incomplete accepted outline result.") from exc


def run_dataset(root,*,split="development",analyzer_factory=None):
    """Only explicit CLI run invokes the unchanged models; metadata never labels bodies."""
    from app.services.body_outline_analyzer import BodyOutlineAnalyzer
    from app.utils.body_outline_visualization import render_outline_report
    from app.utils.image_utils import load_image
    from uuid import uuid4

    root = dataset_root(root)
    initial_manifest_hash = sha256(root/"manifest.json")
    inventory = check_dataset(root)
    root = Path(inventory["root"])
    if inventory["errors"]:
        raise ValueError("Dataset preflight failed: "+"; ".join(inventory["errors"]))
    if any(not p["human_marked_distinct"] for p in inventory["near_duplicates"]):
        raise ValueError("Review near duplicates before inference; never auto-delete images.")
    selected = [r for r in inventory["records"] if split == "all" or r["item"]["split"] == split]
    if not selected:
        raise ValueError("No registered eligible real photos selected. No model has been loaded.")
    if any(r["item"]["manual_review"]["status"] != "reviewed" for r in selected):
        raise ValueError("Complete independent manual review before viewing model predictions.")
    manifest_hash = sha256(root/"manifest.json")
    if manifest_hash!=initial_manifest_hash:
        raise ValueError("Manifest changed during dataset inspection.")
    snapshot = read_json(root/"manifest.json")
    if sha256(root/"manifest.json") != manifest_hash:
        raise ValueError("Manifest changed while preparing the run.")
    fingerprints = model_fingerprints()
    criteria = read_json(TEMPLATES/"acceptance_criteria.json")
    analyzer = (analyzer_factory or BodyOutlineAnalyzer)()
    run_id = "run_"+utc_now().replace(":","").replace("-","").replace(".","")+"_"+uuid4().hex[:8]
    folder = root/"runs"/run_id
    folder.mkdir(parents=True,exist_ok=False)
    write_json(folder/"manifest.snapshot.json",snapshot)
    index = {"schema_version":1,"created_at":utc_now(),"split":split,"manifest_sha256":manifest_hash,
             "model_fingerprints":fingerprints,"criteria":criteria,
             "criteria_sha256":sha256(TEMPLATES/"acceptance_criteria.json"),"records":[]}
    for record in selected:
        item,info = record["item"],record["fingerprint"]
        entry = {"image_id":item["image_id"],"file_sha256":info["file_sha256"],
                 "pixels_sha256":info["pixels_sha256"],"status":"error","result_path":None,
                 "annotation_sha256":sha256(local_path(root,item["annotation_path"])) if record["annotation"] else None}
        try:
            if parse_timestamp(item["manual_review"]["reviewed_at"]) > parse_timestamp(index["created_at"]):
                raise ValueError("Manual review date is later than the run.")
            if record["annotation"] and parse_timestamp(record["annotation"]["reviewed_at"]) > parse_timestamp(index["created_at"]):
                raise ValueError("Manual annotation date is later than the run.")
            source = local_path(root,item["image_path"])
            if sha256(source) != info["file_sha256"]:
                raise ValueError("Image changed after dataset inspection.")
            image = load_image(source)
            report,mask = analyzer.analyze(image,view=item["capture"]["view"],clothing=item["capture"]["clothing_fit"])
            verify_outline_result(report,image.size,item["capture"])
            if sha256(source) != info["file_sha256"]:
                raise ValueError("Image changed during inference.")
            output = folder/item["image_id"]
            output.mkdir()
            preview,layout = render_outline_report(image,report,mask)
            preview.save(output/"annotated.jpg",quality=95)
            if mask is not None:
                Image.fromarray(np.asarray(mask,dtype=np.uint8)*255).save(output/"person_mask.png")
            report["image"]["source"] = str(source)
            report["annotated_layout"] = layout
            report["outputs"] = {"annotated_image":str(output/"annotated.jpg"),"json":str(output/"result.json"),
                                 "person_mask":str(output/"person_mask.png") if mask is not None else None}
            report["validation_provenance"] = {"image_id":item["image_id"],"file_sha256":info["file_sha256"],
                                                 "pixels_sha256":info["pixels_sha256"],"run_id":run_id}
            write_json(output/"result.json",report)
            entry.update(status=report["status"],result_path=f"{item['image_id']}/result.json")
        except (ValueError,OSError,RuntimeError) as exc:
            entry["error"] = str(exc)
        index["records"].append(entry)
    write_json(folder/"index.json",index)
    return folder


def wilson_interval(successes,total):
    if not total:
        return None
    z = 1.959963984540054
    p = successes/total
    denominator = 1+z*z/total
    center = (p+z*z/(2*total))/denominator
    half = z*math.sqrt(p*(1-p)/total+z*z/(4*total*total))/denominator
    return [max(0.,center-half),min(1.,center+half)]


def compare_reference(result,annotation):
    if result.get("status") != "estimated_visible_outline" or annotation.get("boundary_quality") != "clear":
        return None
    levels,torso = manual_levels(annotation["anchors"])
    widths = {name:annotation["sections"][name]["right_x"]-annotation["sections"][name]["left_x"]+1 for name in LEVELS}
    model_widths = {name:float(result["widths_px"][name]["median_width_px"]) for name in LEVELS}
    manual_ratios = {"shoulder_proxy_to_hip_proxy":widths["shoulder_proxy"]/widths["hip_proxy"],
                     "waist_proxy_to_hip_proxy":widths["waist_proxy"]/widths["hip_proxy"],
                     "waist_proxy_to_shoulder_proxy":widths["waist_proxy"]/widths["shoulder_proxy"]}
    errors = {name:abs(float(result["ratios"][name])-value)/value for name,value in manual_ratios.items()}
    level_errors = {name:abs(result["analysis_regions"][name]["center_y"]-levels[name])/torso for name in LEVELS}
    return {"manual_ratios":manual_ratios,"ratio_relative_errors":errors,
            "width_relative_errors":{name:abs(model_widths[name]-widths[name])/widths[name] for name in LEVELS},
            "level_errors_torso_fraction":level_errors,
            "note":"Manual center-row widths versus model band medians; not anatomical accuracy."}


def build_summary(inventory,observations,criteria,*,model_snapshot_matches=True):
    """Observations must already pass image/run hash checks before metrics are counted."""
    counts = Counter(o["status"] for o in observations)
    reasons = Counter(code for o in observations for code in o.get("reasons",[]))
    groups = defaultdict(Counter)
    for observation in observations:
        groups[observation["group"]][observation["status"]] += 1
    held = [o for o in observations if o["split"] == "holdout" and o["reviewed"]]
    eligible = [o for o in held if o["expected"] == "estimate"]
    negative = [o for o in held if o["expected"] == "reject"]
    successful = [o for o in eligible if o["status"] == "estimated_visible_outline"]
    unsafe = [o for o in negative if o["status"] == "estimated_visible_outline"]
    comparisons = [o["comparison"] for o in successful if o.get("comparison")]
    ratio_errors = [error for c in comparisons for error in c["ratio_relative_errors"].values()]
    level_errors = [error for c in comparisons for error in c["level_errors_torso_fraction"].values()]
    success_rate = len(successful)/len(eligible) if eligible else None
    gates = []

    def gate(name,passed,detail):
        gates.append({"name":name,"passed":bool(passed),"detail":detail})

    n = inventory["valid_real_images"]
    gate("real_image_count",criteria["minimum_images"] <= n <= criteria["maximum_images"],f"{n} active images")
    gate("dataset_checks",not inventory["errors"],inventory["errors"])
    gate("unique_subjects",inventory["subjects"] >= criteria["minimum_subjects"],inventory["subjects"])
    gate("duplicate_review",all(p["human_marked_distinct"] for p in inventory["near_duplicates"]),inventory["near_duplicates"])
    records = inventory["records"]
    gate("all_independently_reviewed",bool(records) and all(r["item"]["manual_review"].get("status")=="reviewed"
         and r["item"]["manual_review"].get("expected")!="uncertain" for r in records),"Pending/uncertain reviews do not count as ground truth")
    gate("model_snapshot_current",model_snapshot_matches,"Do not mix changed model/code with historical results")
    gate("complete_run_coverage",n>0 and {o["image_id"] for o in observations}=={r["image_id"] for r in records},f"{len(observations)}/{n} results")
    gate("no_inference_errors",bool(observations) and counts["error"]==0,"Errors are separate from cannot_estimate")
    gate("holdout_eligible_count",len(eligible)>=criteria["minimum_holdout_eligible"],len(eligible))
    gate("holdout_negative_count",len(negative)>=criteria["minimum_holdout_reject"],len(negative))
    hold_records = [r for r in records if r["item"].get("split")=="holdout"]
    second_review = bool(hold_records) and all(r["item"]["manual_review"].get("second_review")=="agree"
        and r["item"]["manual_review"].get("second_reviewer_id")
        and r["item"]["manual_review"]["second_reviewer_id"]!=r["item"]["manual_review"].get("reviewer_id") for r in hold_records)
    gate("independent_second_holdout_review",not criteria["require_second_review_holdout"] or second_review,"Agreement must be entered by humans")
    gate("holdout_success_coverage",success_rate is not None and success_rate>=criteria["minimum_holdout_eligible_success_rate"],success_rate)
    gate("holdout_unsafe_accepts",bool(negative) and len(unsafe)<=criteria["maximum_holdout_unsafe_accepts"],len(unsafe))
    gate("referenced_holdout_successes",len(comparisons)>=criteria["minimum_holdout_referenced_successes"],len(comparisons))
    gate("all_accepted_holdout_referenced",bool(successful) and len(comparisons)==len(successful),
         f"{len(comparisons)}/{len(successful)} accepted eligible holdout images have clear manual references")
    gate("median_ratio_error",bool(ratio_errors) and statistics.median(ratio_errors)<=criteria["maximum_median_ratio_relative_error"],statistics.median(ratio_errors) if ratio_errors else None)
    gate("maximum_ratio_error",bool(ratio_errors) and max(ratio_errors)<=criteria["maximum_ratio_relative_error"],max(ratio_errors) if ratio_errors else None)
    gate("manual_level_agreement",bool(level_errors) and statistics.mean(level_errors)<=criteria["maximum_mean_level_error_torso_fraction"],statistics.mean(level_errors) if level_errors else None)
    passed = all(g["passed"] for g in gates)
    return {"created_at":utc_now(),"inventory":public_inventory(inventory),"model_status_counts":dict(counts),
            "reason_counts":dict(reasons),"by_group":{k:dict(v) for k,v in groups.items()},
            "holdout":{"eligible":len(eligible),"expected_reject":len(negative),"eligible_successes":len(successful),
                       "eligible_success_rate":success_rate,"eligible_success_wilson_95":wilson_interval(len(successful),len(eligible)),
                       "unsafe_accepts":len(unsafe),"unsafe_accept_rate":len(unsafe)/len(negative) if negative else None,
                       "unsafe_accept_wilson_95":wilson_interval(len(unsafe),len(negative)),
                       "false_rejections":sum(o["status"]=="cannot_estimate" for o in eligible),
                       "reference_comparisons":len(comparisons),"ratio_errors":ratio_errors,"level_errors_torso_fraction":level_errors},
            "pilot_acceptance":"passed_provisional_targets" if passed else "not_ready",
            "gates":gates,"criteria":criteria,"observations":observations,
            "ready_to_train_body_shape_classifier":False,
            "limitations":["Small pilot; intervals assume independent samples and are optimistic with repeated subjects.",
                           "No 5-body-shape labels or classifier training dataset exist.",
                           "Success rate alone is not accuracy. Accepted cases require independent manual references.",
                           "Authenticity, permission and reviewer independence are operator declarations, not model verification."]}


def report_dataset(root,run_folder=None):
    inventory = check_dataset(root)
    root = Path(inventory["root"])
    observations = []
    criteria = read_json(TEMPLATES/"acceptance_criteria.json")
    current = True
    if run_folder is not None:
        folder = Path(run_folder).resolve()
        if not folder.is_relative_to(root/"runs"):
            raise ValueError("Run must be inside this dataset's runs folder.")
        index = read_json(folder/"index.json")
        if index.get("schema_version") != 1:
            raise ValueError("Unknown run index schema.")
        criteria = index["criteria"]
        current = index["model_fingerprints"] == model_fingerprints()
        if index["manifest_sha256"] != sha256(root/"manifest.json"):
            raise ValueError("Manifest changed since this run; do not score changed capture/reviews against stale results.")
        records = {r["image_id"]:r for r in inventory["records"]}
        seen = set()
        for entry in index["records"]:
            image_id = entry["image_id"]
            if image_id in seen:
                inventory["errors"].append(f"Duplicate run entry: {image_id}")
                continue
            seen.add(image_id)
            if image_id not in records:
                inventory["errors"].append(f"Run image not active in manifest: {image_id}")
                continue
            record = records[image_id]
            item,info = record["item"],record["fingerprint"]
            if not info or entry["file_sha256"] != info["file_sha256"] or entry["pixels_sha256"] != info["pixels_sha256"]:
                inventory["errors"].append(f"Stale run/image hash: {image_id}")
                continue
            annotation_hash = sha256(local_path(root,item["annotation_path"])) if record["annotation"] else None
            if annotation_hash != entry.get("annotation_sha256"):
                inventory["errors"].append(f"Manual reference changed after run: {image_id}")
                continue
            if entry["status"] not in {"error","estimated_visible_outline","cannot_estimate"}:
                inventory["errors"].append(f"Unexpected status: {image_id}")
                continue
            observation = {"image_id":image_id,"status":entry["status"],"group":item["group"],"split":item["split"],
                           "reviewed":item["manual_review"]["status"]=="reviewed","expected":item["manual_review"]["expected"],
                           "comparison":None,"reasons":[]}
            if entry["status"] != "error":
                result = read_json(local_path(folder,entry["result_path"]))
                provenance = result.get("validation_provenance",{})
                if (result.get("status") != entry["status"] or provenance.get("image_id") != image_id
                        or provenance.get("file_sha256") != info["file_sha256"] or provenance.get("pixels_sha256") != info["pixels_sha256"]):
                    inventory["errors"].append(f"Invalid result provenance: {image_id}")
                    continue
                try:
                    verify_outline_result(result,(info["width"],info["height"]),item["capture"])
                except ValueError as exc:
                    inventory["errors"].append(f"Invalid model result: {image_id}: {exc}")
                    continue
                observation["reasons"] = [r["code"] for r in result.get("reasons",[])]
                if record["annotation"]:
                    observation["comparison"] = compare_reference(result,record["annotation"])
                    annotation = record["annotation"]
                    if annotation.get("person_mask_path") and result.get("outputs",{}).get("person_mask"):
                        model_mask_path = Path(result["outputs"]["person_mask"]).resolve()
                        if not model_mask_path.is_relative_to(folder):
                            raise ValueError("Model mask escapes its run.")
                        manual_mask_path = local_path(root,annotation["person_mask_path"])
                        with Image.open(model_mask_path) as im:
                            model_mask = np.asarray(im.convert("L"))>0
                        with Image.open(manual_mask_path) as im:
                            manual_mask = np.asarray(im.convert("L"))>0
                        if model_mask.shape != manual_mask.shape:
                            raise ValueError("Mask dimensions mismatch during evaluation.")
                        observation["optional_person_mask_iou"] = int((model_mask&manual_mask).sum())/max(1,int((model_mask|manual_mask).sum()))
            observations.append(observation)
    return build_summary(inventory,observations,criteria,model_snapshot_matches=current)
