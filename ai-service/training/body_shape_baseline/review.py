"""Read saved predictions and evidence, never load or execute a classifier.

Produces a separate offline review report. Frozen datasets/model runs are inputs.
Confidence is the saved uncalibrated softmax, not anatomical correctness.
"""

from collections import Counter
import html
import json
import math
import os
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageDraw, ImageFont, ImageOps

from app.data_prep.roboflow_cleaning import DEFAULT_OUTPUT, DEFAULT_RAW, verify_cleaned
from app.services.pose_detector import SERVICE_ROOT
from app.validation.outline_dataset import dataset_root, local_path, read_json, sha256, utc_now, write_json

RUN = SERVICE_ROOT / "models/body_shape_baseline/resnet18_v1"
OUTPUT = SERVICE_ROOT / "models/body_shape_baseline/review_v1"
NOTES = Path(__file__).with_name("review_observations_v1.json")
TEMPLATE = Path(__file__).with_name("review_template.html")
REASONS = {
    "confirmed_content_label_conflict": "Cùng nội dung nhưng khác nhãn: cần hồ sơ nguồn/nhãn",
    "filename_family_label_conflict": "Tên nguồn có nhiều nhãn",
    "suspected_shared_source": "Nghi cùng nguồn: xem cặp, giữ chung nhóm",
    "frame_contact_possible": "BBox gần mép; chưa chứng minh người bị cắt",
    "pose_insufficient_keypoints": "Pose thiếu mốc; cần xem ảnh thật",
    "pose_multiple_people": "Pose báo nhiều người; có thể là nền/gương/false positive",
    "head_visibility_uncertain": "Không chắc đầu có đủ trong ảnh",
    "body_cropped": "Hồ sơ trước đánh dấu thiếu toàn thân",
    "nonfrontal_view_needs_review": "Hồ sơ trước đánh dấu không chính diện",
    "collage_multiple_people": "Hồ sơ trước đánh dấu ảnh ghép/nhiều người",
    "person_small_in_frame_needs_review": "Người nhỏ trong khung",
    "multiple_people_in_background": "Có người khác ở nền",
}


def snapshot(root):
    return {p.relative_to(root).as_posix(): sha256(p) for p in sorted(root.rglob("*")) if p.is_file()}


def read_predictions(predictions, saved, classes):
    """Independently check saved probabilities, mapping and confusion arithmetic."""
    matrix = [[0 for _ in classes] for _ in classes]
    seen = set()
    rows = []
    for p in predictions:
        if p["image"] in seen:
            raise ValueError("Duplicate prediction image.")
        seen.add(p["image"])
        probs = p["probabilities"]
        if set(probs) != set(classes) or any(not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 <= v <= 1 for v in probs.values()):
            raise ValueError("Invalid saved probabilities.")
        if not math.isclose(sum(probs.values()), 1., abs_tol=1e-5):
            raise ValueError("Probabilities do not sum to one.")
        ranked = sorted(probs.items(), key=lambda pair: (-pair[1], classes.index(pair[0])))
        truth, predicted = p["reference_label"], p["predicted_reference_label"]
        if truth not in classes or predicted != ranked[0][0]:
            raise ValueError("Prediction label/mapping inconsistent with probabilities.")
        matrix[classes.index(truth)][classes.index(predicted)] += 1
        rows.append({**p, "correct": truth == predicted, "confidence": probs[predicted],
                     "margin": ranked[0][1] - ranked[1][1], "reference_probability": probs[truth],
                     "top3": [{"label": k, "probability": v} for k, v in ranked[:3]],
                     "high_confidence_mismatch": truth != predicted and probs[predicted] >= .9})
    if not rows or len(rows) != saved["samples"] or matrix != saved["confusion_matrix"] or classes != saved["class_order"]:
        raise ValueError("Saved confusion matrix/sample count mismatch.")
    accuracy = sum(matrix[i][i] for i in range(len(classes))) / len(rows)
    macro = sum(2 * matrix[i][i] / (sum(matrix[i]) + sum(row[i] for row in matrix))
                if sum(matrix[i]) + sum(row[i] for row in matrix) else 0 for i in range(len(classes))) / len(classes)
    if not math.isclose(accuracy, saved["accuracy"]) or not math.isclose(macro, saved["macro_f1"]):
        raise ValueError("Saved metrics arithmetic mismatch.")
    return rows


def queue_priority(codes):
    """Priority is a work queue, never an automatic exclusion or label decision."""
    codes = set(codes)
    if codes & {"confirmed_content_label_conflict", "filename_family_label_conflict"}:
        return "P0", "Giải quyết mâu thuẫn bằng hồ sơ nguồn; không chọn nhãn theo model."
    if "suspected_shared_source" in codes:
        return "P1", "Đối chiếu cặp/nhóm trước khi đưa vào phiên bản dataset sau."
    if codes & {"collage_multiple_people", "body_cropped", "nonfrontal_view_needs_review",
                "person_small_in_frame_needs_review", "multiple_people_in_background", "pose_multiple_people"}:
        return "P2", "Xác định người chính, ảnh ghép/gương/nền, góc chụp và toàn thân."
    if codes == {"frame_contact_possible"}:
        return "P4", "Có thể cờ mép quá nhạy: kiểm tra toàn thân, quần áo và hồ sơ nhãn trước khi cân nhắc giữ."
    return "P3", "Kiểm tra mốc bị che/cắt, ánh sáng, tư thế và độ rõ đường viền."


def observations(path, manifest):
    data = read_json(path)
    if data.get("purpose") != "assistant_visual_triage_only_not_ground_truth":
        raise ValueError("Visual observations must not assert label truth.")
    families = {}
    for item in manifest:
        families.setdefault(item["family"], {})[item["raw_path"]] = item["raw_sha256"]
    result = {}
    for entry in data["observations"]:
        family = entry["family"]
        if family in result or not entry.get("bindings") or any(families.get(family, {}).get(p) != h for p, h in entry["bindings"].items()):
            raise ValueError("Duplicate or stale visual observation binding.")
        if entry.get("label_change") is not None or entry.get("measurement_verified") is not False:
            raise ValueError("Review may not relabel/verify body measurements.")
        result[family] = entry
    return data, result


def image_link(path, output):
    return quote(Path(os.path.relpath(path, output)).as_posix(), safe="/.")


def prepare_output(path, forbidden):
    target = dataset_root(path)
    for root in forbidden:
        root = Path(root).resolve()
        if target.is_relative_to(root) or root.is_relative_to(target):
            raise ValueError("Report must be separate from frozen datasets and model run.")
    target.mkdir(parents=True, exist_ok=False)
    return target


def compose_records(root, raw, run, output, manifest, queue, predictions, notes):
    by_clean = {i["cleaned_path"]: i for i in manifest if i["cleaned_path"]}
    by_raw = {i["raw_path"]: i for i in manifest}
    records = []
    for number, p in enumerate(predictions, 1):
        item = by_clean.get(p["image"])
        if not item or item["status"] != "included_reference_label" or item["reserved_split"] != "test":
            raise ValueError("Prediction not in frozen included test manifest.")
        if item["source_group_id"] != p["source_group_id"] or item["reference_label"] != p["reference_label"]:
            raise ValueError("Saved prediction provenance does not match manifest.")
        path = local_path(root, p["image"])
        records.append({**p, "id": f"T{number:03}", "kind": "test", "family": item["family"],
                        "raw_path": item["raw_path"], "raw_sha256": item["raw_sha256"],
                        "image_path": str(path), "image_url": image_link(path, output), "reserved_split": "test",
                        "priority": "P1" if p["high_confidence_mismatch"] else "P2" if not p["correct"] else "P4",
                        "recommendation": "So với nhãn tham khảo; không đủ căn cứ đổi nhãn hoặc kết luận dáng thật.",
                        "reason_codes": [], "reason_details": [], "evidence": []})
    for number, queued in enumerate(queue["items"], 1):
        item = by_raw.get(queued["raw_path"])
        if item != queued or item["status"] != "pending_review" or item["cleaned_path"] is not None:
            raise ValueError("Review queue does not match frozen manifest.")
        codes = sorted({r["code"] for r in item["reasons"]})
        priority, recommendation = queue_priority(codes)
        evidence_paths = {p for r in item["reasons"] for p in r.get("evidence_paths", [])}
        for relation in queue["relations"]:
            if item["family"] in (relation["a"], relation["b"]):
                evidence_paths.update(relation.get("paths", []))
        path = local_path(raw, item["raw_path"])
        records.append({"id": f"Q{number:03}", "kind": "queue", "family": item["family"],
                        "reference_label": item["reference_label"], "predicted_reference_label": None,
                        "confidence": None, "margin": None, "correct": None, "high_confidence_mismatch": False,
                        "source_group_id": item["source_group_id"], "raw_path": item["raw_path"],
                        "raw_sha256": item["raw_sha256"], "image_path": str(path), "image_url": image_link(path, output),
                        "reserved_split": item["reserved_split"], "priority": priority,
                        "recommendation": recommendation, "reason_codes": codes, "reason_details": item["reasons"],
                        "evidence": [{"raw_path": p, "url": image_link(local_path(raw, p), output)} for p in sorted(evidence_paths)]})
    for row in records:
        note = notes.get(row["family"])
        row["visual_note"] = note["note"] if note else "Chưa có nhận xét riêng; ảnh đã được lướt trên contact sheet, cần xem bản lớn."
        row["visual_flags"] = note["flags"] if note else []
        row["label_verified_by_measurement"] = False
        row["label_change"] = None
        row["reason_text"] = [REASONS.get(c, c) for c in row["reason_codes"]]
        if sha256(Path(row["image_path"])) != row["raw_sha256"]:
            raise ValueError("Reviewed image bytes changed.")
    return records


def contact_sheets(records, output):
    """Inspection derivatives only; preserve source bytes and aspect ratio."""
    directory = output / "contact_sheets"
    directory.mkdir()
    font_path = Path("C:/Windows/Fonts/arial.ttf")
    font = ImageFont.truetype(str(font_path), 15) if font_path.exists() else ImageFont.load_default(size=15)
    outputs = []
    for kind in ("test_wrong", "test_correct", "queue"):
        selected = [r for r in records if (r["kind"] == "queue" if kind == "queue" else
                    r["kind"] == "test" and r["correct"] == (kind == "test_correct"))]
        for start in range(0, len(selected), 24):
            batch = selected[start:start+24]
            width, height, columns = 320, 320, 4
            canvas = Image.new("RGB", (columns*width, math.ceil(len(batch)/columns)*height), "#e9edf3")
            draw = ImageDraw.Draw(canvas)
            for index, row in enumerate(batch):
                x, y = index % columns * width, index // columns * height
                with Image.open(row["image_path"]) as original:
                    im = ImageOps.exif_transpose(original).convert("RGB")
                    im.thumbnail((310, 245))
                    canvas.paste(im, (x+(width-im.width)//2, y))
                label = row["predicted_reference_label"] or "not inferred"
                confidence = f"p={row['confidence']:.3f}" if row["confidence"] is not None else row["priority"]
                draw.multiline_text((x+4, y+248), f"{row['id']} {row['family']}\n{row['reference_label']} -> {label}\n{confidence}", font=font, fill="#17233a")
            path = directory / f"{kind}_{start//24+1:02}.jpg"
            canvas.save(path, quality=90)
            outputs.append(path.relative_to(output).as_posix())
    return outputs


def table_rows(records):
    esc = lambda value: html.escape(str(value), quote=True)
    rows = []
    for r in records:
        result = "Sai nhãn tham khảo" if r["correct"] is False else "Khớp nhãn tham khảo" if r["correct"] is True else "Chờ rà soát — chưa suy luận"
        confidence = f"{r['confidence']:.2%}" if r["confidence"] is not None else "—"
        margin = f"{r['margin']:.2%}" if r["margin"] is not None else "—"
        probabilities = "".join(f"<li>{esc(p['label'])}: {p['probability']:.2%}</li>" for p in r.get("top3", []))
        details = "".join(f'<li><a href="{esc(e["url"])}" target="_blank" rel="noopener">{esc(e["raw_path"])}</a></li>' for e in r["evidence"])
        text = " ".join([*r["reason_text"], *r["visual_flags"]])
        rows.append(f'''<tr data-id="{r['id']}">
<td><a href="{esc(r['image_url'])}" target="_blank" rel="noopener"><img loading="lazy" width="145" height="190" src="{esc(r['image_url'])}" alt="{esc(r['family'])}"></a></td>
<td><b>{r['id']} · {esc(r['family'])}</b><p class="badge">{r['priority']} · {result}</p><small>{esc(r['source_group_id'])}<br>Split dành trước: {esc(r['reserved_split'])}</small><details><summary>Đường dẫn / SHA256</summary><small>{esc(r['raw_path'])}<br>{r['raw_sha256']}</small></details></td>
<td><b>{esc(r['reference_label'])}</b><br><small>Chưa xác minh bằng số đo</small><div class="prediction"><p>Dự đoán: <b>{esc(r['predicted_reference_label'] or 'Chưa chạy')}</b></p><p>Confidence: <b>{confidence}</b><br>Chênh top 1–2: {margin}</p><details><summary>Top 3</summary><ul>{probabilities}</ul></details></div></td>
<td><p>{esc(r['visual_note'])}</p><small>{esc(text)}</small><p>{esc(r['recommendation'])}</p><details><summary>Lý do gốc / bằng chứng liên quan ({len(r['evidence'])})</summary><pre>{esc(json.dumps(r['reason_details'], ensure_ascii=False, indent=2))}</pre><ul>{details}</ul></details></td>
<td class="manual"><label>Đánh giá chất lượng<select data-field="quality"><option value="unreviewed">Chưa đánh giá</option><option value="uncertain">Chưa đủ thông tin</option><option value="quality_issue">Có vấn đề chất lượng</option><option value="candidate_pending_label_evidence">Ứng viên, còn thiếu chứng cứ nhãn</option></select></label><label>Chứng cứ nhãn<select data-field="label_evidence"><option value="not_checked">Chưa kiểm tra</option><option value="source_required">Cần hồ sơ nguồn</option><option value="conflict_unresolved">Mâu thuẫn chưa giải quyết</option><option value="unknown">Không thể xác nhận</option></select></label><label>Nhận xét / tài liệu nguồn<textarea data-field="note" rows="4" placeholder="Nêu phần bị che/cắt, góc chụp, trang phục; không đoán nhãn mới."></textarea></label></td></tr>''')
    return "\n".join(rows)


def report_markdown(summary, records, history):
    rows = ["# Rà soát ResNet18 v1 — chỉ phân tích dự đoán đã lưu", "",
            "Mở `index.html` để lọc ảnh và xuất nhận xét riêng. Không đổi nhãn, không train/suy luận lại.",
            "Confidence là softmax chưa hiệu chuẩn, không phải xác suất đúng dáng người thật.", "",
            f"Test: {summary['correct']}/{summary['test_images']} khớp nhãn tham khảo; {summary['wrong']} không khớp; "
            f"Accuracy {summary['accuracy']:.2%}; Macro-F1 {summary['macro_f1']:.4f}.", "",
            "| Nhãn gốc → dự đoán | Số ảnh sai |", "|---|---:|"]
    rows += [f"| {a} → {b} | {n} |" for a, b, n in summary["confusions"]]
    rows += ["", f"{summary['high_confidence_mismatches']} ảnh sai có confidence ≥90%; ngưỡng này chỉ để xếp hàng rà soát, không được tối ưu trên test.",
             "inverted_triangle được dự đoán 12 lần, đúng 6: recall 100% nhưng precision 50%; apple recall chỉ 37,5%.", "",
             "## Bảng toàn bộ ảnh test", "", "| ID | Ảnh | Nhãn gốc | Dự đoán | Confidence | Khớp nhãn |", "|---|---|---|---|---:|---|"]
    rows += [f"| {r['id']} | {r['family']} | {r['reference_label']} | {r['predicted_reference_label']} | {r['confidence']:.2%} | {'Có' if r['correct'] else 'Không'} |" for r in records if r["kind"] == "test"]
    rows += ["", "## Hàng chờ 313 ảnh", "", "Ưu tiên là gợi ý công việc, không phải quyết định loại/giữ hoặc xác nhận nhãn.",
             "| Mức | Số ảnh (không chồng lấn) | Việc cần làm |", "|---|---:|---|"]
    descriptions = {"P0": "Mâu thuẫn nhãn — yêu cầu hồ sơ nguồn", "P1": "Nghi cùng nguồn — đối chiếu cặp/nhóm", "P2": "Nhiều người/ảnh ghép/cắt/nghiêng/người nhỏ", "P3": "Mốc/đầu không rõ, che khuất hoặc nhiều cờ", "P4": "Chỉ cờ sát mép — xem khả năng báo nhầm và chất lượng khác"}
    rows += [f"| {p} | {summary['queue_priority_counts'].get(p, 0)} | {text} |" for p, text in descriptions.items()]
    rows += ["", "| Cờ hiện có | Số ảnh có cờ (có thể chồng lấn) |", "|---|---:|"]
    rows += [f"| {code} | {n} |" for code, n in summary["queue_reason_counts"].items()]
    rows += ["", "Đếm theo ảnh có cờ: một ảnh có nhiều quan hệ nghi nguồn vẫn chỉ tính một lần cho cờ đó.",
             "Mọi ảnh chờ tiếp tục ở hàng chờ. Không có ảnh nào được đưa vào train bởi công cụ này.", "",
             "## Quan sát trực quan và nhãn", "",
             "Đã lướt 31 ảnh test và 313 ảnh chờ trên contact sheet; đây là sàng lọc thumbnail của trợ lý, chưa phải hội đồng người gán nhãn hoặc kiểm tra bản gốc đầy đủ.",
             "Xem `records.json` và nhận xét từng ảnh trong HTML. Chỉ một phần có ghi chú chi tiết, không coi ảnh không có ghi chú là đạt chất lượng.",
             "Cặp inverted_triangle_30_jpg / rectangle_52_jpg có hồ sơ mâu thuẫn nhãn hiện hữu; chưa biết nhãn nào đúng.",
             "Ảnh sai không tự chứng minh sai nhãn. Những trường hợp thiếu chứng cứ phải giữ unknown/unverified, kể cả dự đoán đúng confidence cao.", "",
             "## Cải thiện dataset và giảm overfitting — đề xuất, chưa thực hiện", "",
             "1. Xử lý P0/P1 trước. Ghi hồ sơ nguồn, quyền sử dụng, subject/session/asset ID; giữ toàn bộ họ ảnh/augmentation trong cùng split. Không chuyển ảnh chờ vào train chỉ vì Pose vượt ngưỡng.",
             "2. Hai người rà độc lập chất lượng, ban đầu ẩn dự đoán để giảm thiên kiến; bất đồng cần người thứ ba. Nhãn dáng thật cần protocol được duyệt và số đo/mesh có chứng cứ; không suy nhãn từ quần áo hoặc YOLO. Không đủ chứng cứ thì unknown.",
             "3. Thu thêm người/nguồn độc lập, ảnh gốc chưa stretch/augmentation; đa dạng trang phục/nền/góc chụp cân bằng giữa lớp. Thu nhiều trang phục/tư thế của cùng người nhưng giữ chung nhóm. Số ảnh tăng do augmentation không phải tăng số người.",
             "4. Giữ resnet18_v1 và test hiện tại như hồ sơ lịch sử. Vì đã xem chi tiết lỗi, coi bộ test này là bộ chẩn đoán đã tiếp xúc; không dùng để chọn siêu tham số, crop, ngưỡng unknown hay calibration.",
             "5. Với phiên bản sau, thử head/frozen features hoặc mở ít layer hơn, LR nhỏ, weight decay/dropout phù hợp, early stopping. Chỉ so sánh một ngân sách thử nghiệm định trước bằng validation hoặc cross-validation theo người/nguồn trên development data. Không có bảo đảm cải thiện từ báo cáo lỗi này.",
             "6. Giữ hình học bằng padding, chỉ augmentation train nhẹ (màu/ánh sáng/lật); tránh crop mất thân, stretch, bóp eo hoặc làm thay đổi nhãn. Thử nền gốc/che nền như ablation trên development set; chưa thể kết luận model thực sự dùng nền nếu chưa kiểm chứng.",
             "7. Sau khi chốt dữ liệu/model trên development set, dùng validation/calibration riêng để cân nhắc ngưỡng từ chối và hiệu chuẩn. Softmax ≥90% không đủ chứng minh nhãn hay dáng thật.", "",
             "## Bộ đánh giá độc lập mới (chưa thu thập)", "",
             "Đề xuất mục tiêu ban đầu 100–150 người độc lập (20–30 người/lớp đã có chứng cứ), cộng 20–30 trường hợp unknown/ảnh không đủ điều kiện riêng. Đây là mục tiêu thu thập, không phải tiêu chí đảm bảo độ tin cậy thống kê.",
             "Dữ liệu mới có quyền sử dụng, không lấy từ 313 ảnh chờ hoặc các nguồn v1 đã xem. Người/session/mesh family/chuỗi nguồn không trùng toàn bộ development và v1; rà trùng pixel/gần trùng/cùng nguồn trước khi khóa. Nếu không xác nhận độc lập thì cách ly nhóm, chưa coi là test ngoài.",
             "Chốt protocol, label mapping và tiêu chí đủ ảnh trước; nhãn người thật được xác minh bằng protocol và chứng cứ số đo độc lập. Lưu nguồn/sai số đo/đồng thuận người gán nhãn, tách ảnh chất lượng kém thành tập thử khả năng từ chối. Chưa có protocol định lượng được xác nhận thì chỉ báo hiệu năng trên nhãn tham khảo.",
             "Chọn model bằng development/validation, khóa checkpoint và manifest external_test_v2, người giữ test không tham gia chọn model. Đánh giá một lần, báo Macro-F1/Accuracy/F1 từng lớp, confusion matrix và độ bất định theo người; báo riêng coverage/từ chối cho unknown. Không mở khóa để thử tiếp sau khi thấy test.", "",
             "## Bằng chứng overfitting", "",
             f"Epoch chọn {summary['selected_epoch']}: train Accuracy {history[summary['selected_epoch']-1]['train']['accuracy']:.2%}, validation Accuracy {history[summary['selected_epoch']-1]['valid']['accuracy']:.2%}. "
             "Train tính với augmentation, validation không augmentation. Khoảng cách cho thấy nguy cơ tổng quát hóa kém; không chứng minh nguyên nhân là nhãn/nền nào.",
             "Chỉ có 31 ảnh test (5–8 ảnh/lớp); một ảnh thay đổi Accuracy khoảng 3,23 điểm phần trăm. Không điều chỉnh model sau khi xem lỗi.", "",
             "## Tài liệu phương pháp", "",
             "- [GroupShuffleSplit — scikit-learn](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GroupShuffleSplit.html): chia theo nhóm; phải chọn group bằng người/nguồn thực tế, không chỉ filename.",
             "- [Geirhos et al., Shortcut Learning in Deep Neural Networks](https://arxiv.org/abs/2004.07780): động lực kiểm tra các tín hiệu tương quan ngoài mục tiêu. Nguy cơ quần áo/nền ở bộ này là giả thuyết từ quan sát, chưa phải kết quả attribution.", ""]
    return "\n".join(rows)


def build(root=DEFAULT_OUTPUT, run=RUN, output=OUTPUT, notes=NOTES):
    root, run = dataset_root(root), dataset_root(run)
    raw = DEFAULT_RAW.resolve()
    check = verify_cleaned(root)
    if check["errors"]:
        raise ValueError("Dataset integrity check failed: " + "; ".join(check["errors"]))
    provenance = read_json(run / "provenance.json")
    dataset_before, run_before = snapshot(root), snapshot(run)
    protected_before = {p: sha256(SERVICE_ROOT/p) for p in provenance["protected_files"]}
    if dataset_before != provenance["dataset_files"] or protected_before != provenance["protected_files"]:
        raise ValueError("Dataset/protected inputs differ from training snapshot.")
    seal, lock, saved = (read_json(run / name) for name in ("model_selection.json", "test_evaluation_once.json", "test_metrics.json"))
    checkpoint_hash = sha256(run / "best.pt")
    if seal["status"] != "sealed_before_test" or lock["status"] != "completed" or lock["evaluation_count"] != 1 or any(d["checkpoint_sha256"] != checkpoint_hash for d in (seal, lock, saved)):
        raise ValueError("Model selection or saved one-pass evaluation is inconsistent.")
    classes = read_json(run / "label_mapping.json")["classes"]
    predictions = read_predictions(read_json(run / "test_predictions.json"), saved, classes)
    manifest, queue = read_json(root/"manifest.json")["items"], read_json(root/"review_queue.json")
    observation_file, note_map = observations(notes, manifest)
    output = prepare_output(output, (raw, root, run))
    records = compose_records(root, raw, run, output, manifest, queue, predictions, note_map)
    confusion = Counter((r["reference_label"], r["predicted_reference_label"]) for r in predictions if not r["correct"])
    summary = {"created_at": utc_now(), "purpose": "posthoc_review_only_no_inference_no_training_no_relabeling",
               "test_images": len(predictions), "correct": sum(r["correct"] for r in predictions),
               "wrong": sum(not r["correct"] for r in predictions), "accuracy": saved["accuracy"], "macro_f1": saved["macro_f1"],
               "high_confidence_mismatches": sum(r["high_confidence_mismatch"] for r in predictions),
               "confidence_interpretation": "saved_uncalibrated_softmax_not_anatomical_probability",
               "confusions": [[a,b,n] for (a,b),n in sorted(confusion.items(), key=lambda pair: (-pair[1], pair[0]))],
               "queue_images": len(queue["items"]), "queue_priority_counts": dict(sorted(Counter(r["priority"] for r in records if r["kind"] == "queue").items())),
               "queue_reason_counts": dict(Counter(c for r in records if r["kind"] == "queue" for c in r["reason_codes"]).most_common()),
               "queue_reference_label_counts": dict(Counter(i["reference_label"] for i in queue["items"])),
               "queue_relations": len(queue["relations"]), "selected_epoch": seal["epoch"],
               "existing_test_evaluation_count": lock["evaluation_count"], "new_model_inferences": 0,
               "dataset_label_changes": 0, "human_verified_labels": 0,
               "priority_policy": "P0 label conflicts; P1 suspected source; P2 content/framing/multiple people; P3 landmarks; P4 frame-only; disjoint, not exclusion decisions",
               "visual_review": observation_file["coverage"], "observation_sha256": sha256(notes),
               "checkpoint_sha256": checkpoint_hash}
    write_json(output/"records.json", records)
    write_json(output/"summary.json", summary)
    sheets = contact_sheets(records, output)
    history = read_json(run/"history.json")
    (output/"REPORT.md").write_text(report_markdown(summary, records, history), encoding="utf-8")
    safe_data = json.dumps({"records": records, "summary": summary}, ensure_ascii=False).replace("<", "\\u003c")
    template = TEMPLATE.read_text(encoding="utf-8")
    rendered = template.replace("{{ROWS}}", table_rows(records)).replace("{{DATA}}", safe_data)
    rendered = rendered.replace("{{CLASS_OPTIONS}}", "".join(f'<option value="{html.escape(c)}">{html.escape(c)}</option>' for c in classes))
    links = [("Báo cáo đầy đủ", "REPORT.md"), ("Bảng dữ liệu JSON", "records.json"),
             ("Confusion matrix đã lưu", image_link(run/"confusion_matrix.png", output)),
             ("Biểu đồ train/valid đã lưu", image_link(run/"training_curves.png", output))]
    rendered = rendered.replace("{{LINKS}}", " · ".join(f'<a href="{html.escape(url)}">{html.escape(label)}</a>' for label,url in links))
    rendered = rendered.replace("{{SHEETS}}", " · ".join(f'<a href="{url}">{Path(url).stem}</a>' for url in sheets))
    (output/"index.html").write_text(rendered, encoding="utf-8")
    # Full input snapshots before/after; raw independently rechecked by existing verifier.
    final = verify_cleaned(root)
    if final["errors"] or snapshot(root) != dataset_before or snapshot(run) != run_before or any(sha256(SERVICE_ROOT/p) != digest for p,digest in protected_before.items()):
        raise ValueError("Frozen inputs changed during report generation.")
    write_json(output/"integrity.json", {"checked_at": utc_now(), "raw_cleaned_and_model_run_unchanged": True,
               "protected_files_unchanged": True, "existing_test_evaluation_count": 1, "new_model_inferences": 0,
               "dataset_files_sha256": dataset_before, "model_run_files_sha256": run_before,
               "protected_files_sha256": protected_before, "review_code_sha256": sha256(Path(__file__)),
               "template_sha256": sha256(TEMPLATE), "observation_sha256": sha256(notes), "dataset_check": final})
    return {"output": str(output), **{k:summary[k] for k in ("test_images", "wrong", "queue_images", "queue_priority_counts")}}
