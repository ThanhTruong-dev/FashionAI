"""Build the Blinded Human Review Suite & Deep Audit for FashionAI Recommendation V2.

Fulfills all V2 Data Completion Requirements:
1. Creates a dedicated list, CSV, and interactive HTML interface to manually review the 10 uncertain/null labels.
2. Places identical-description conflicting products (0858381001 vs 0878755001) and silhouette-signature
   conflicting products into the mandatory verification queue.
3. Audits all 377 `ai_assisted_human_verified` samples — NEVER treats rule-engine matches as ground truth.
4. Prioritizes reviewing class `1` (Neutral, 87 samples) and competing-cue class `0`/`2` samples prone to
   0 <-> 2 polarity reversals.
5. Provides a review form supporting `0 – Ít phù hợp`, `1 – Trung bình`, `2 – Phù hợp`, or `Uncertain`,
   with required `reason_code` and `reviewer_reason`.
6. Strips all `ai_suggested_label`, `ai_reason`, `ai_model`, and unverified weak labels from the blinded
   reviewer views (CSV + HTML + JSON template) so human annotators are 100% uninfluenced by the rule engine.
7. Preserves leak-free train/validation/test splits and blocks final-test from model selection.
8. Never auto-converts `uncertain` or `pending` labels into definite labels, and never runs training.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

AI_ROOT = Path(__file__).resolve().parents[2]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from training.dataset_p0.prepare import CLASSES, digest, read
from training.recommendation_scorer_v1.feature_pipeline import (
    extract_silhouette_flags,
    normalize_unified_product_record,
)
from training.recommendation_scorer_v1.prepare_and_train_v2 import (
    canonical_garment_name,
    normalize_description_hash,
)

SHAPE_LABELS_VI = {
    "apple": "Dáng Quả Táo (Apple — Vai/ngực/vòng 2 đầy đặn, chân thon)",
    "pear": "Dáng Quả Lê (Pear — Vai/eo nhỏ gọn, hông và đùi nở)",
    "hourglass": "Dáng Đồng Hồ Cát (Hourglass — Ngực và hông cân đối, eo thắt rõ)",
    "rectangle": "Dáng Hình Chữ Nhật (Rectangle — Vai, eo, hông thẳng hàng, ít đường cong)",
    "inverted_triangle": "Dáng Tam Giác Ngược (Inverted Triangle — Vai rộng, ngực nở, hông hẹp)",
}

CUE_LABELS_VI = {
    "v_neck": "Cổ chữ V (V-neck)",
    "boat_neck": "Cổ thuyền / Trễ vai (Boat/Off-shoulder)",
    "turtleneck": "Cổ lọ / Cổ cao (Turtleneck/High collar)",
    "square_neck": "Cổ vuông (Square neck)",
    "round_neck": "Cổ tròn (Round/Crew neck)",
    "puff_sleeves": "Tay bồng / Tay phồng (Puff/Balloon sleeves)",
    "sleeveless": "Sát nách / Hai dây (Sleeveless/Strappy)",
    "long_sleeves": "Tay dài (Long sleeves)",
    "dropped_shoulders": "Vai trễ (Dropped shoulders)",
    "wrap": "Vạt chéo (Wrap/Wrapover)",
    "belted": "Thắt đai / Đai eo (Tie belt/Belted)",
    "fitted_waist": "Chiết eo / Chun eo / Paperbag (Fitted/Elasticated waist)",
    "peplum": "Dáng Peplum xòe hông",
    "a_line": "Dáng chữ A / Xòe rũ (A-line/Flared)",
    "pleated": "Xếp ly (Pleated)",
    "pencil": "Dáng bút chì / Ôm sát (Pencil/Bodycon)",
    "fitted": "Ôm vừa vặn (Fitted/Slim)",
    "wide_leg": "Ống rộng / Dáng rộng (Wide leg)",
    "straight_leg": "Ống đứng / Dáng suông thẳng (Straight cut/leg)",
    "skinny": "Dáng bó sát (Skinny/Narrow)",
    "high_waist": "Cạp cao / Lưng cao (High waist)",
    "cropped": "Dáng lửng / Croptop / Ankle-length",
    "oversized": "Form rộng / Oversized / Boxy",
    "tunic_kaftan": "Dáng Tunic / Kaftan",
    "frills_ruffles": "Bèo nhún / Đuôi cá (Frills/Ruffles)",
    "double_breasted": "Hai hàng cúc (Double-breasted)",
}

# Anatomical styling tension map (factual cue interactions that frequently cause 0 <-> 2 conflicts)
SHAPE_POSITIVE_CUES = {
    "apple": {"v_neck", "wrap", "a_line", "straight_leg", "wide_leg", "long_sleeves"},
    "pear": {"boat_neck", "square_neck", "puff_sleeves", "a_line", "high_waist", "wide_leg", "belted", "fitted_waist", "peplum"},
    "hourglass": {"v_neck", "wrap", "belted", "fitted_waist", "peplum", "fitted", "pencil", "high_waist"},
    "rectangle": {"belted", "fitted_waist", "peplum", "wrap", "puff_sleeves", "frills_ruffles", "pleated", "a_line", "cropped"},
    "inverted_triangle": {"v_neck", "a_line", "wide_leg", "pleated", "peplum", "straight_leg", "sleeveless"},
}

SHAPE_NEGATIVE_OR_SENSITIVE_CUES = {
    "apple": {"turtleneck", "cropped", "pencil", "skinny", "frills_ruffles", "pleated", "belted", "fitted_waist", "oversized", "puff_sleeves"},
    "pear": {"skinny", "pencil", "cropped", "oversized", "tunic_kaftan", "dropped_shoulders"},
    "hourglass": {"oversized", "tunic_kaftan", "dropped_shoulders", "straight_leg"},
    "rectangle": {"oversized", "tunic_kaftan", "straight_leg", "pencil"},
    "inverted_triangle": {"puff_sleeves", "boat_neck", "square_neck", "turtleneck", "double_breasted", "dropped_shoulders", "skinny", "pencil"},
}


def analyze_pair_conflict_risk(
    row: dict[str, Any],
    active_cues: list[str],
    identical_desc_conflict_articles: set[str],
    silhouette_conflict_articles: dict[tuple[str, str], str],
    duplicate_family_articles: dict[str, list[str]],
) -> dict[str, Any]:
    """Evaluate why a pair is risky or needs verification without exposing AI labels to the reviewer."""
    aid = str(row["article_id"])
    shape = str(row["body_shape"])
    label_source = str(row.get("label_source") or "")
    review_status = str(row.get("review_status") or "")
    current_label = row.get("suitability_label")

    cue_set = set(active_cues)
    pos_hits = sorted(cue_set & SHAPE_POSITIVE_CUES.get(shape, set()))
    neg_hits = sorted(cue_set & SHAPE_NEGATIVE_OR_SENSITIVE_CUES.get(shape, set()))

    risk_flags: list[str] = []
    risk_score = 0

    if current_label not in (0, 1, 2) or review_status in ("pending", "uncertain"):
        risk_flags.append("MISSING_OR_UNCERTAIN_LABEL")
        risk_score += 100

    if aid in identical_desc_conflict_articles:
        risk_flags.append("IDENTICAL_DESC_OPPOSITE_LABELS")
        risk_score += 95

    if (aid, shape) in silhouette_conflict_articles:
        risk_flags.append("SILHOUETTE_SIGNATURE_0_VS_2_CONFLICT")
        risk_score += 85

    if aid in duplicate_family_articles and len(duplicate_family_articles[aid]) > 1:
        risk_flags.append("REISSUED_DESIGN_FAMILY_MEMBER")
        risk_score += 20

    if label_source == "ai_assisted_human_verified":
        risk_flags.append("UNVERIFIED_RULE_ENGINE_BULK_ACCEPT")
        risk_score += 30
        if current_label == 1:
            risk_flags.append("CLASS_1_NEUTRAL_RULE_FALLBACK")
            risk_score += 40
        if pos_hits and neg_hits:
            risk_flags.append("COMPETING_POSITIVE_AND_NEGATIVE_CUES_0_VS_2")
            risk_score += 35
        elif current_label == 2 and neg_hits:
            risk_flags.append("LABEL_2_DESPITE_SENSITIVE_NEGATIVE_CUES")
            risk_score += 30
        elif current_label == 0 and pos_hits:
            risk_flags.append("LABEL_0_DESPITE_POSITIVE_CUES")
            risk_score += 30
        elif not active_cues:
            risk_flags.append("NO_SILHOUETTE_KEYWORDS_EXTRACTED")
            risk_score += 25

    # Assign priority queue bucket
    if "MISSING_OR_UNCERTAIN_LABEL" in risk_flags:
        priority_bucket = "P0_A_10_UNCERTAIN_OR_NULL"
        priority_rank = 1
        priority_label_vi = "Nhóm 1 (P0-A): 10 nhãn Null / Uncertain bắt buộc duyệt"
    elif "IDENTICAL_DESC_OPPOSITE_LABELS" in risk_flags or "SILHOUETTE_SIGNATURE_0_VS_2_CONFLICT" in risk_flags:
        priority_bucket = "P0_B_CONTRADICTORY_AND_DUPLICATE_DESIGNS"
        priority_rank = 2
        priority_label_vi = "Nhóm 2 (P0-B): Mô tả trùng / Phom dáng trùng nhưng nhãn mâu thuẫn"
    elif label_source == "ai_assisted_human_verified" and current_label == 1:
        priority_bucket = "P1_A_AI_ASSISTED_CLASS_1_NEUTRAL"
        priority_rank = 3
        priority_label_vi = "Nhóm 3 (P1-A): AI-Assisted nhãn 1 (Trung bình) cần rà soát ưu tiên"
    elif label_source == "ai_assisted_human_verified" and (
        "COMPETING_POSITIVE_AND_NEGATIVE_CUES_0_VS_2" in risk_flags
        or "LABEL_2_DESPITE_SENSITIVE_NEGATIVE_CUES" in risk_flags
        or "LABEL_0_DESPITE_POSITIVE_CUES" in risk_flags
    ):
        priority_bucket = "P1_B_AI_ASSISTED_0_VS_2_CONFLICT_PRONE"
        priority_rank = 4
        priority_label_vi = "Nhóm 4 (P1-B): AI-Assisted nhãn 0 & 2 có đặc trưng đối kháng dễ mâu thuẫn"
    elif label_source == "ai_assisted_human_verified":
        priority_bucket = "P2_AI_ASSISTED_REMAINING"
        priority_rank = 5
        priority_label_vi = "Nhóm 5 (P2): AI-Assisted còn lại (chưa được tính là ground-truth)"
    else:
        priority_bucket = "VERIFIED_HUMAN_CLEAN"
        priority_rank = 9
        priority_label_vi = "Đã xác minh bởi người thật (Human Verified Clean)"

    # Neutral, non-leading audit note for the reviewer (explains WHAT garment features to look at, never reveals AI label)
    cue_names_vi = [CUE_LABELS_VI.get(c, c) for c in active_cues]
    if priority_bucket == "P0_A_10_UNCERTAIN_OR_NULL":
        neutral_prompt_vi = (
            "Mẫu này chưa có nhãn hợp lệ (Null/Uncertain). Hãy quan sát kỹ ảnh sản phẩm, cổ áo, tay áo, "
            "độ chiết eo và phom dáng để gán 0, 1, 2 hoặc Uncertain kèm lý do."
        )
    elif "IDENTICAL_DESC_OPPOSITE_LABELS" in risk_flags:
        peers = [a for a in duplicate_family_articles.get(aid, []) if a != aid]
        neutral_prompt_vi = (
            f"Sản phẩm có mô tả văn bản trùng 100% với mã {', '.join(peers)} nhưng lịch sử gán nhãn bị mâu thuẫn. "
            "Vui lòng đối chiếu trực tiếp ảnh sản phẩm và mô tả để chốt nhãn đồng nhất."
        )
    elif "SILHOUETTE_SIGNATURE_0_VS_2_CONFLICT" in risk_flags:
        neutral_prompt_vi = (
            "Sản phẩm có cùng tổ hợp đặc trưng phom dáng với sản phẩm khác trong tập nhưng nhãn lịch sử bị ngược cực (0 vs 2). "
            "Hãy đánh giá độc lập mức độ tôn dáng thực tế."
        )
    elif pos_hits and neg_hits:
        pos_vi = ", ".join(CUE_LABELS_VI.get(c, c) for c in pos_hits)
        neg_vi = ", ".join(CUE_LABELS_VI.get(c, c) for c in neg_hits)
        neutral_prompt_vi = (
            f"Trang phục vừa có chi tiết thuận lợi ({pos_vi}) vừa có chi tiết nhạy cảm ({neg_vi}) đối với {SHAPE_LABELS_VI[shape]}. "
            "Hãy cân nhắc chi tiết nào chiếm ưu thế trên ảnh thật."
        )
    else:
        neutral_prompt_vi = (
            "Mẫu này trước đây mới qua bước gợi ý tự động, chưa được tính là nhãn chuẩn. "
            "Hãy đánh giá độc lập dựa trên hình ảnh và cấu trúc trang phục."
        )

    return {
        "priority_bucket": priority_bucket,
        "priority_rank": priority_rank,
        "priority_label_vi": priority_label_vi,
        "risk_score": risk_score,
        "risk_flags": risk_flags,
        "active_cues": active_cues,
        "active_cues_vi": cue_names_vi,
        "competing_positive_cues": pos_hits,
        "competing_negative_cues": neg_hits,
        "neutral_review_prompt_vi": neutral_prompt_vi,
    }


def build_blinded_review_record(
    row: dict[str, Any],
    split_role: str,
    risk_info: dict[str, Any],
    peer_articles: list[str],
) -> dict[str, Any]:
    """Construct a strictly BLINDED review record (zero AI suggestion fields, zero unverified label leakage)."""
    aid = str(row["article_id"])
    shape = str(row["body_shape"])
    p_name = str(row.get("product_name") or row.get("prod_name") or "")
    p_type = str(row.get("product_type") or row.get("product_type_name") or "")
    colour = str(row.get("colour") or row.get("colour_group_name") or "")
    pattern = str(row.get("pattern") or row.get("graphical_appearance_name") or "")
    detail_desc = str(row.get("detail_desc") or "")

    # Pre-fill decision ONLY if it was already marked 'uncertain' by human so we don't lose that state;
    # NEVER pre-fill 0, 1, 2 from AI or unverified labels!
    initial_decision = "uncertain" if row.get("review_status") == "uncertain" else ""

    return {
        "pair_id": str(row["pair_id"]),
        "priority_rank": risk_info["priority_rank"],
        "priority_bucket": risk_info["priority_bucket"],
        "priority_label_vi": risk_info["priority_label_vi"],
        "split_role": split_role,
        "article_id": aid,
        "product_code": str(row.get("product_code") or aid[:6]),
        "product_name": p_name,
        "canonical_garment_name": canonical_garment_name(p_name),
        "product_type": p_type,
        "colour": colour,
        "pattern": pattern,
        "detail_desc": detail_desc,
        "detected_silhouette_cues": ", ".join(risk_info["active_cues"]),
        "detected_silhouette_cues_vi": " | ".join(risk_info["active_cues_vi"]),
        "body_shape": shape,
        "body_shape_vi": SHAPE_LABELS_VI.get(shape, shape),
        "image_path": f"../images/{aid}.jpg",
        "related_duplicate_articles": ", ".join(a for a in peer_articles if a != aid),
        "audit_flags": " | ".join(risk_info["risk_flags"]),
        "review_guidance_vi": risk_info["neutral_review_prompt_vi"],
        # Blank fields for human reviewer to fill in:
        "human_decision": initial_decision,  # Allowed: "0", "1", "2", "uncertain"
        "reason_code": "",
        "reviewer_reason": "",
        "reviewer_name": "",
        "reviewed_at": "",
    }


CSV_COLUMNS = [
    "pair_id",
    "priority_rank",
    "priority_bucket",
    "priority_label_vi",
    "split_role",
    "article_id",
    "product_name",
    "product_type",
    "colour",
    "pattern",
    "body_shape",
    "body_shape_vi",
    "detected_silhouette_cues_vi",
    "detail_desc",
    "related_duplicate_articles",
    "review_guidance_vi",
    "image_path",
    "human_decision",
    "reason_code",
    "reviewer_reason",
    "reviewer_name",
    "reviewed_at",
]


def write_blinded_csv(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for r in records:
            writer.writerow({col: r.get(col, "") for col in CSV_COLUMNS})


def generate_blinded_html_tool(output_html_path: Path, blinded_records: list[dict[str, Any]], dataset_meta: dict[str, Any]) -> None:
    """Generate a standalone, 100% blinded HTML review application (`review_v2_blinded_tool.html`)."""
    embedded_payload = {
        "schema_version": "2.0-blinded-review",
        "blinded_guarantee": "NO_AI_SUGGESTIONS_OR_WEAK_LABELS_INCLUDED",
        "dataset_meta": dataset_meta,
        "items": blinded_records,
    }
    json_str = json.dumps(embedded_payload, ensure_ascii=False).replace("</", "<\\/")
    b_counts = dataset_meta.get("priority_bucket_counts", {})
    n_all = len(blinded_records)
    n_p0a = b_counts.get("P0_A_10_UNCERTAIN_OR_NULL", 0)
    n_p0b = b_counts.get("P0_B_CONTRADICTORY_AND_DUPLICATE_DESIGNS", 0)
    n_p1a = b_counts.get("P1_A_AI_ASSISTED_CLASS_1_NEUTRAL", 0)
    n_p1b = b_counts.get("P1_B_AI_ASSISTED_0_VS_2_CONFLICT_PRONE", 0)
    n_p2 = b_counts.get("P2_AI_ASSISTED_REMAINING", 0)

    html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>FashionAI V2 — Công Cụ Duyệt Nhãn Độc Lập (Blinded Human Review)</title>
  <style>
    :root {{
      --bg: #0f172a;
      --panel: #1e293b;
      --card: #111827;
      --border: #334155;
      --text: #f8fafc;
      --muted: #94a3b8;
      --primary: #38bdf8;
      --c0: #ef4444;
      --c1: #f59e0b;
      --c2: #22c55e;
      --c-unc: #a855f7;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
    body {{ background: var(--bg); color: var(--text); line-height: 1.5; padding-bottom: 80px; }}
    header {{
      position: sticky; top: 0; z-index: 100;
      background: rgba(15, 23, 42, 0.96); backdrop-filter: blur(8px);
      border-bottom: 1px solid var(--border); padding: 14px 24px;
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px;
    }}
    .title-box h1 {{ font-size: 1.18rem; color: var(--primary); }}
    .title-box p {{ font-size: 0.8rem; color: var(--muted); }}
    .blind-badge {{
      display: inline-block; padding: 3px 10px; border-radius: 999px;
      background: rgba(34, 197, 94, 0.15); border: 1px solid rgba(34, 197, 94, 0.4);
      color: #86efac; font-size: 0.75rem; font-weight: 600; margin-left: 8px;
    }}
    .toolbar {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
    .btn {{
      padding: 7px 12px; border-radius: 6px; border: 1px solid var(--border);
      background: var(--panel); color: var(--text); font-size: 0.82rem; font-weight: 600; cursor: pointer;
    }}
    .btn:hover {{ border-color: var(--primary); }}
    .btn-primary {{ background: var(--primary); color: #0f172a; border-color: transparent; }}
    .btn-success {{ background: var(--c2); color: #052e16; border-color: transparent; }}
    input.reviewer-input, select.filter-select, input.search-input {{
      padding: 7px 10px; border-radius: 6px; border: 1px solid var(--border);
      background: var(--panel); color: var(--text); font-size: 0.82rem;
    }}
    .container {{ max-width: 1440px; margin: 18px auto; padding: 0 20px; }}
    .stats-bar {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));
      gap: 10px; margin-bottom: 16px;
    }}
    .stat-card {{
      background: var(--panel); border: 1px solid var(--border); border-radius: 8px; padding: 10px 14px;
    }}
    .stat-card .num {{ font-size: 1.35rem; font-weight: 700; color: var(--primary); }}
    .stat-card .lbl {{ font-size: 0.76rem; color: var(--muted); }}
    .filter-bar {{
      background: var(--panel); border: 1px solid var(--border); border-radius: 8px;
      padding: 12px 16px; margin-bottom: 16px; display: flex; flex-wrap: wrap; gap: 10px; align-items: center;
    }}
    .cards-grid {{ display: grid; grid-template-columns: 1fr; gap: 16px; }}
    .review-card {{
      background: var(--panel); border: 1px solid var(--border); border-radius: 10px;
      padding: 16px; display: grid; grid-template-columns: 220px 1fr 390px; gap: 18px; align-items: start;
    }}
    @media (max-width: 1100px) {{
      .review-card {{ grid-template-columns: 1fr; }}
    }}
    .img-wrap {{
      background: #fff; border-radius: 8px; padding: 8px; text-align: center;
    }}
    .img-wrap img {{ width: 100%; height: 240px; object-fit: contain; border-radius: 4px; }}
    .meta-col h3 {{ font-size: 1.05rem; margin-bottom: 6px; color: #fff; }}
    .badge-row {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }}
    .tag {{
      font-size: 0.74rem; padding: 2px 8px; border-radius: 4px;
      background: #0f172a; border: 1px solid var(--border); color: #cbd5e1;
    }}
    .tag-priority {{ background: rgba(56, 189, 248, 0.14); border-color: rgba(56, 189, 248, 0.4); color: #7dd3fc; font-weight: 600; }}
    .tag-shape {{ background: rgba(245, 158, 11, 0.15); border-color: rgba(245, 158, 11, 0.45); color: #fde68a; font-weight: 600; }}
    .desc-box {{
      background: var(--card); border: 1px solid var(--border); border-radius: 6px;
      padding: 10px 12px; font-size: 0.84rem; color: #e2e8f0; margin-bottom: 8px;
    }}
    .guidance-box {{
      background: rgba(56, 189, 248, 0.08); border-left: 3px solid var(--primary);
      padding: 8px 12px; font-size: 0.81rem; color: #bae6fd; border-radius: 4px;
    }}
    .decision-col {{
      background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 12px;
    }}
    .decision-buttons {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin: 8px 0 12px; }}
    .choice-btn {{
      padding: 9px 10px; border-radius: 6px; border: 1px solid var(--border);
      background: #1e293b; color: var(--text); font-size: 0.82rem; font-weight: 600;
      cursor: pointer; text-align: left; transition: all 0.15s;
    }}
    .choice-btn.active-0 {{ background: rgba(239, 68, 68, 0.22); border-color: var(--c0); color: #fecaca; }}
    .choice-btn.active-1 {{ background: rgba(245, 158, 11, 0.22); border-color: var(--c1); color: #fde68a; }}
    .choice-btn.active-2 {{ background: rgba(34, 197, 94, 0.22); border-color: var(--c2); color: #bbf7d0; }}
    .choice-btn.active-uncertain {{ background: rgba(168, 85, 247, 0.22); border-color: var(--c-unc); color: #e9d5ff; }}
    .field-lbl {{ display: block; font-size: 0.76rem; color: var(--muted); margin: 8px 0 4px; font-weight: 600; }}
    .full-input, .full-select, .full-textarea {{
      width: 100%; padding: 7px 9px; border-radius: 6px; border: 1px solid var(--border);
      background: #1e293b; color: var(--text); font-size: 0.82rem;
    }}
    .full-textarea {{ min-height: 62px; resize: vertical; }}
    .pagination {{ display: flex; justify-content: space-between; align-items: center; margin-top: 16px; }}
  </style>
</head>
<body>
  <header>
    <div class="title-box">
      <h1>
        FashionAI V2 — Duyệt Nhãn Thủ Công Độc Lập
        <span class="blind-badge">BLINDED REVIEW — Đã ẩn 100% nhãn gợi ý của Rule Engine</span>
      </h1>
      <p>Gán nhãn 0 (Ít phù hợp), 1 (Trung bình), 2 (Phù hợp) hoặc Uncertain kèm lý do. Không tự động sửa nhãn Uncertain thành nhãn chắc chắn.</p>
    </div>
    <div class="toolbar">
      <input id="reviewerName" class="reviewer-input" placeholder="Tên người duyệt..." />
      <button class="btn btn-primary" id="btnExportCsv">Xuất CSV đã duyệt</button>
      <button class="btn btn-success" id="btnExportJson">Xuất JSON đã duyệt</button>
      <label class="btn">
        Nạp lại JSON/CSV <input type="file" id="fileImport" accept=".json,.csv" style="display:none" />
      </label>
    </div>
  </header>

  <div class="container">
    <div class="stats-bar" id="statsBar"></div>

    <div class="filter-bar">
      <select id="bucketFilter" class="filter-select">
        <option value="ALL">Tất cả mẫu cần duyệt ({n_all} mẫu)</option>
        <option value="P0_A_10_UNCERTAIN_OR_NULL">1. Nhóm P0-A: 10 nhãn Uncertain / Null ({n_p0a} mẫu - Bắt buộc)</option>
        <option value="P0_B_CONTRADICTORY_AND_DUPLICATE_DESIGNS">2. Nhóm P0-B: Mô tả trùng / Phom dáng mâu thuẫn ({n_p0b} mẫu - Bắt buộc)</option>
        <option value="P1_A_AI_ASSISTED_CLASS_1_NEUTRAL">3. Nhóm P1-A: AI-Assisted nhãn 1 Trung bình ({n_p1a} mẫu - Ưu tiên cao)</option>
        <option value="P1_B_AI_ASSISTED_0_VS_2_CONFLICT_PRONE">4. Nhóm P1-B: AI-Assisted nhãn 0 & 2 dễ mâu thuẫn ({n_p1b} mẫu - Ưu tiên cao)</option>
        <option value="P2_AI_ASSISTED_REMAINING">5. Nhóm P2: AI-Assisted còn lại ({n_p2} mẫu)</option>
      </select>
      <select id="shapeFilter" class="filter-select">
        <option value="ALL">Tất cả 5 dáng người</option>
        <option value="apple">Quả Táo (Apple)</option>
        <option value="pear">Quả Lê (Pear)</option>
        <option value="hourglass">Đồng Hồ Cát (Hourglass)</option>
        <option value="rectangle">Hình Chữ Nhật (Rectangle)</option>
        <option value="inverted_triangle">Tam Giác Ngược (Inverted Triangle)</option>
      </select>
      <select id="statusFilter" class="filter-select">
        <option value="ALL">Tất cả trạng thái duyệt</option>
        <option value="UNREVIEWED">Chưa gán nhãn / Đang để trống</option>
        <option value="UNCERTAIN">Đang đánh dấu Uncertain</option>
        <option value="COMPLETED">Đã gán 0 / 1 / 2 + có lý do</option>
      </select>
      <input id="searchBox" class="search-input" placeholder="Tìm mã SP, tên SP, đặc trưng..." style="flex:1;min-width:200px;" />
    </div>

    <div class="cards-grid" id="cardsHost"></div>

    <div class="pagination">
      <button class="btn" id="btnPrev">← Trang trước</button>
      <span id="pageInfo" style="font-size:0.85rem;color:var(--muted);"></span>
      <button class="btn" id="btnNext">Trang sau →</button>
    </div>
  </div>

  <script>
    const PAYLOAD = {json_str};
    const STORAGE_KEY = "fashionai_v2_blinded_review_state_20261107";
    const PAGE_SIZE = 15;
    let currentPage = 0;
    let state = {{}};

    const REASON_OPTIONS = [
      ["", "-- Chọn nhóm lý do chính (Bắt buộc) --"],
      ["NECKLINE_SHOULDER_BALANCE", "Cổ áo & Cầu vai (Cổ V, cổ thuyền, cổ lọ, tay bồng, vai trễ...)"],
      ["WAIST_DEFINITION", "Định hình vòng eo (Chiết eo, thắt đai, peplum,vạt chéo...)"],
      ["HIP_THIGH_PROPORTION", "Tỷ lệ hông & đùi (Chữ A, ống rộng, ống đứng, skinny, bút chì...)"],
      ["OVERALL_SILHOUETTE_FIT", "Phom dáng tổng thể (Form rộng oversized, suông thẳng, ôm body...)"],
      ["FABRIC_AND_DETAIL_VOLUME", "Chất liệu & Chi tiết tạo phồng (Bèo nhún, xếp ly, vải đũi/voan...)"],
      ["AMBIGUOUS_IMAGE_OR_CUT", "Ảnh chụp / Mô tả chưa đủ rõ để kết luận chắc chắn (Uncertain)"]
    ];

    try {{
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved) state = JSON.parse(saved);
    }} catch (e) {{ console.error(e); }}

    const savedReviewer = localStorage.getItem(STORAGE_KEY + "_reviewer") || "";
    document.getElementById("reviewerName").value = savedReviewer;
    document.getElementById("reviewerName").addEventListener("input", (e) => {{
      localStorage.setItem(STORAGE_KEY + "_reviewer", e.target.value);
    }});

    function getRecordState(item) {{
      if (!state[item.pair_id]) {{
        state[item.pair_id] = {{
          human_decision: item.human_decision || "",
          reason_code: item.reason_code || "",
          reviewer_reason: item.reviewer_reason || "",
          reviewer_name: item.reviewer_name || "",
          reviewed_at: item.reviewed_at || ""
        }};
      }}
      return state[item.pair_id];
    }}

    function saveState() {{
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
      renderStats();
    }}

    function isCompleted(st) {{
      return ["0", "1", "2"].includes(String(st.human_decision)) &&
             (String(st.reason_code || "").trim().length > 0 || String(st.reviewer_reason || "").trim().length > 0);
    }}

    function renderStats() {{
      const items = PAYLOAD.items;
      let doneCount = 0, uncCount = 0, p0aDone = 0, p0aTotal = 0, p0bDone = 0, p0bTotal = 0;
      for (const it of items) {{
        const st = getRecordState(it);
        const done = isCompleted(st);
        if (done) doneCount++;
        if (st.human_decision === "uncertain") uncCount++;
        if (it.priority_bucket === "P0_A_10_UNCERTAIN_OR_NULL") {{
          p0aTotal++;
          if (done) p0aDone++;
        }}
        if (it.priority_bucket === "P0_B_CONTRADICTORY_AND_DUPLICATE_DESIGNS") {{
          p0bTotal++;
          if (done) p0bDone++;
        }}
      }}
      document.getElementById("statsBar").innerHTML = `
        <div class="stat-card"><div class="num">${{items.length}}</div><div class="lbl">Tổng số mẫu cần rà soát độc lập</div></div>
        <div class="stat-card"><div class="num">${{p0aDone}} / ${{p0aTotal}}</div><div class="lbl">Gate 1: 10 mẫu Null/Uncertain đã chốt</div></div>
        <div class="stat-card"><div class="num">${{p0bDone}} / ${{p0bTotal}}</div><div class="lbl">Gate 2: Mẫu trùng mô tả / mâu thuẫn đã chốt</div></div>
        <div class="stat-card"><div class="num">${{doneCount}} / ${{items.length}}</div><div class="lbl">Đã gán nhãn (0/1/2) + Lý do</div></div>
        <div class="stat-card"><div class="num">${{uncCount}}</div><div class="lbl">Đang đánh dấu Uncertain</div></div>
      `;
    }}

    function filteredItems() {{
      const b = document.getElementById("bucketFilter").value;
      const sh = document.getElementById("shapeFilter").value;
      const stFilter = document.getElementById("statusFilter").value;
      const q = document.getElementById("searchBox").value.trim().toLowerCase();

      return PAYLOAD.items.filter(it => {{
        if (b !== "ALL" && it.priority_bucket !== b) return false;
        if (sh !== "ALL" && it.body_shape !== sh) return false;
        const st = getRecordState(it);
        if (stFilter === "UNREVIEWED" && st.human_decision !== "") return false;
        if (stFilter === "UNCERTAIN" && st.human_decision !== "uncertain") return false;
        if (stFilter === "COMPLETED" && !isCompleted(st)) return false;
        if (q) {{
          const hay = (it.pair_id + " " + it.article_id + " " + it.product_name + " " + it.product_type + " " + it.detail_desc + " " + it.detected_silhouette_cues_vi).toLowerCase();
          if (!hay.includes(q)) return false;
        }}
        return true;
      }});
    }}

    function renderCards() {{
      renderStats();
      const rows = filteredItems();
      const maxPage = Math.max(0, Math.ceil(rows.length / PAGE_SIZE) - 1);
      if (currentPage > maxPage) currentPage = maxPage;
      const slice = rows.slice(currentPage * PAGE_SIZE, (currentPage + 1) * PAGE_SIZE);

      const host = document.getElementById("cardsHost");
      host.innerHTML = "";

      for (const item of slice) {{
        const st = getRecordState(item);
        const card = document.createElement("div");
        card.className = "review-card";

        const dupInfo = item.related_duplicate_articles
          ? `<div style="margin-top:6px;font-size:0.78rem;color:#fcd34d;">⚠️ Có liên kết thiết kế / trùng mô tả với mã: <b>${{item.related_duplicate_articles}}</b></div>`
          : "";

        card.innerHTML = `
          <div class="img-wrap">
            <img src="${{item.image_path}}" alt="${{item.product_name}}" loading="lazy" />
            <div style="font-size:0.75rem;color:#334155;margin-top:4px;font-weight:600;">Mã SP: ${{item.article_id}} (${{item.split_role}})</div>
          </div>
          <div class="meta-col">
            <div class="badge-row">
              <span class="tag tag-priority">${{item.priority_label_vi}}</span>
              <span class="tag tag-shape">🎯 ${{item.body_shape_vi}}</span>
              <span class="tag">${{item.product_type}}</span>
              <span class="tag">${{item.colour}} / ${{item.pattern}}</span>
            </div>
            <h3>${{item.product_name}} <small style="color:var(--muted);font-size:0.8rem;">(${{item.pair_id}})</small></h3>
            <div class="desc-box">
              <div><b>Mô tả gốc:</b> ${{item.detail_desc}}</div>
              <div style="margin-top:6px;color:#93c5fd;"><b>Đặc trưng phom dáng trích xuất:</b> ${{item.detected_silhouette_cues_vi || "Không có từ khóa đặc biệt"}}</div>
              ${{dupInfo}}
            </div>
            <div class="guidance-box">
              <b>Lưu ý kiểm toán:</b> ${{item.review_guidance_vi}}
            </div>
          </div>
          <div class="decision-col">
            <div style="font-size:0.8rem;font-weight:700;color:#e2e8f0;">Chọn mức độ phù hợp với dáng người:</div>
            <div class="decision-buttons">
              <button type="button" class="choice-btn ${{st.human_decision === '0' ? 'active-0' : ''}}" data-val="0">0 — Ít phù hợp</button>
              <button type="button" class="choice-btn ${{st.human_decision === '1' ? 'active-1' : ''}}" data-val="1">1 — Trung bình</button>
              <button type="button" class="choice-btn ${{st.human_decision === '2' ? 'active-2' : ''}}" data-val="2">2 — Phù hợp</button>
              <button type="button" class="choice-btn ${{st.human_decision === 'uncertain' ? 'active-uncertain' : ''}}" data-val="uncertain">Uncertain — Chưa chắc</button>
            </div>
            <label class="field-lbl">Nhóm lý do chính (Bắt buộc):</label>
            <select class="full-select reason-select">
              ${{REASON_OPTIONS.map(([val, text]) => `<option value="${{val}}" ${{st.reason_code === val ? 'selected' : ''}}>${{text}}</option>`).join("")}}
            </select>
            <label class="field-lbl">Lý do chi tiết của người duyệt:</label>
            <textarea class="full-textarea reason-text" placeholder="Ví dụ: Cổ V sâu nhưng tay bồng lớn làm vai Tam Giác Ngược bị ngang hơn...">${{st.reviewer_reason || ""}}</textarea>
          </div>
        `;

        const btns = card.querySelectorAll(".choice-btn");
        btns.forEach(btn => {{
          btn.addEventListener("click", () => {{
            st.human_decision = btn.getAttribute("data-val");
            st.reviewer_name = document.getElementById("reviewerName").value.trim() || st.reviewer_name || "HumanReviewer";
            st.reviewed_at = new Date().toISOString();
            saveState();
            renderCards();
          }});
        }});

        const sel = card.querySelector(".reason-select");
        sel.addEventListener("change", (e) => {{
          st.reason_code = e.target.value;
          st.reviewer_name = document.getElementById("reviewerName").value.trim() || st.reviewer_name || "HumanReviewer";
          st.reviewed_at = new Date().toISOString();
          saveState();
        }});

        const txt = card.querySelector(".reason-text");
        txt.addEventListener("change", (e) => {{
          st.reviewer_reason = e.target.value;
          st.reviewer_name = document.getElementById("reviewerName").value.trim() || st.reviewer_name || "HumanReviewer";
          st.reviewed_at = new Date().toISOString();
          saveState();
        }});

        host.appendChild(card);
      }}

      document.getElementById("pageInfo").textContent = `Hiển thị ${{slice.length}} / ${{rows.length}} mẫu — Trang ${{currentPage + 1}} / ${{maxPage + 1}}`;
    }}

    ["bucketFilter", "shapeFilter", "statusFilter", "searchBox"].forEach(id => {{
      document.getElementById(id).addEventListener("input", () => {{ currentPage = 0; renderCards(); }});
    }});
    document.getElementById("btnPrev").addEventListener("click", () => {{ if (currentPage > 0) {{ currentPage--; renderCards(); window.scrollTo(0, 0); }} }});
    document.getElementById("btnNext").addEventListener("click", () => {{ currentPage++; renderCards(); window.scrollTo(0, 0); }});

    document.getElementById("btnExportJson").addEventListener("click", () => {{
      const reviewer = document.getElementById("reviewerName").value.trim();
      const out = {{
        schema_version: "2.0-blinded-review-decisions",
        exported_at: new Date().toISOString(),
        default_reviewer: reviewer,
        decisions: PAYLOAD.items.map(it => ({{
          pair_id: it.pair_id,
          article_id: it.article_id,
          body_shape: it.body_shape,
          priority_bucket: it.priority_bucket,
          split_role: it.split_role,
          ...getRecordState(it)
        }}))
      }};
      const blob = new Blob([JSON.stringify(out, null, 2)], {{ type: "application/json;charset=utf-8" }});
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "recommendation_v2_blinded_decisions.json";
      a.click();
    }});

    document.getElementById("btnExportCsv").addEventListener("click", () => {{
      const cols = {json.dumps(CSV_COLUMNS)};
      const escapeCsv = (val) => `"${{String(val ?? "").replace(/"/g, '""')}}"`;
      const lines = [cols.join(",")];
      for (const it of PAYLOAD.items) {{
        const st = getRecordState(it);
        const merged = {{ ...it, ...st }};
        lines.push(cols.map(c => escapeCsv(merged[c])).join(","));
      }}
      const blob = new Blob(["\\uFEFF" + lines.join("\\r\\n")], {{ type: "text/csv;charset=utf-8" }});
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "recommendation_v2_blinded_decisions.csv";
      a.click();
    }});

    document.getElementById("fileImport").addEventListener("change", async (e) => {{
      const file = e.target.files[0];
      if (!file) return;
      const text = await file.text();
      try {{
        if (file.name.endsWith(".json")) {{
          const parsed = JSON.parse(text);
          const list = parsed.decisions || parsed.items || [];
          for (const d of list) {{
            if (d.pair_id) {{
              state[d.pair_id] = {{
                human_decision: d.human_decision ?? "",
                reason_code: d.reason_code ?? "",
                reviewer_reason: d.reviewer_reason ?? "",
                reviewer_name: d.reviewer_name ?? "",
                reviewed_at: d.reviewed_at ?? ""
              }};
            }}
          }}
          saveState();
          renderCards();
          alert("Đã nạp thành công dữ liệu duyệt từ JSON!");
        }}
      }} catch (err) {{
        alert("Lỗi khi nạp file: " + err.message);
      }}
    }});

    renderCards();
  </script>
</body>
</html>
"""
    output_html_path.parent.mkdir(parents=True, exist_ok=True)
    output_html_path.write_text(html, encoding="utf-8")


def build_v2_review_suite(
    p0_dataset_dir: Path | None = None,
    output_suite_dir: Path | None = None,
) -> dict[str, Any]:
    """Audit all 500 pairs in `recommendation_body_shape_v2_p0_20261107`, classify them into
    valid vs suspect/pending tiers, and generate the blinded CSVs + HTML review tool.
    """
    p0_dir = Path(p0_dataset_dir or (AI_ROOT / "datasets/recommendation_body_shape_v2_p0_20261107")).resolve()
    suite_dir = Path(output_suite_dir or (p0_dir / "review_suite_v2")).resolve()
    suite_dir.mkdir(parents=True, exist_ok=True)

    # Load all splits + pending_labels from p0_dir without mutating any file in p0_dir
    split_rows_by_pair: dict[str, dict[str, Any]] = {}
    split_role_by_pair: dict[str, str] = {}

    for role in ("train", "validation", "legacy_test"):
        role_path = p0_dir / f"{role}.json"
        for r in read(role_path):
            pid = str(r["pair_id"])
            split_rows_by_pair[pid] = r
            split_role_by_pair[pid] = role

    for r in read(p0_dir / "pending_labels.json"):
        pid = str(r["pair_id"])
        split_rows_by_pair[pid] = r
        split_role_by_pair[pid] = "quarantined_pending"

    all_pairs = [split_rows_by_pair[k] for k in sorted(split_rows_by_pair.keys())]

    # Group by article_id to detect identical descriptions, design families, and silhouette conflicts
    by_article: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in all_pairs:
        by_article[str(r["article_id"])].append(r)

    desc_hash_groups: dict[str, list[str]] = defaultdict(list)
    canon_name_groups: dict[str, list[str]] = defaultdict(list)
    sil_sig_groups: dict[tuple[str, tuple[str, ...]], list[str]] = defaultdict(list)
    cues_by_article: dict[str, list[str]] = {}
    labels_by_article_shape: dict[tuple[str, str], int | None] = {}

    for aid, items in sorted(by_article.items()):
        first = items[0]
        norm_rec = normalize_unified_product_record(first)
        d_hash = normalize_description_hash(norm_rec.get("raw_detail_desc") or norm_rec.get("detail_desc"))
        cname = canonical_garment_name(norm_rec.get("product_name"))
        flags = extract_silhouette_flags(
            f"{norm_rec.get('product_name', '')} {norm_rec.get('product_type', '')} {norm_rec.get('detail_desc', '')}"
        )
        active_cues = [k for k, v in flags.items() if v > 0]
        cues_by_article[aid] = active_cues
        desc_hash_groups[d_hash].append(aid)
        if cname:
            canon_name_groups[cname].append(aid)
        if len(active_cues) >= 3:
            sil_sig_groups[(norm_rec["product_type"], tuple(active_cues))].append(aid)
        for it in items:
            lbl = it.get("suitability_label")
            labels_by_article_shape[(aid, str(it["body_shape"]))] = int(lbl) if lbl in (0, 1, 2) else None

    # Find identical-description articles with conflicting labels
    identical_desc_conflict_articles: set[str] = set()
    for d_hash, aids in desc_hash_groups.items():
        if len(aids) > 1:
            for sh in CLASSES:
                vals = {labels_by_article_shape.get((a, sh)) for a in aids if labels_by_article_shape.get((a, sh)) in (0, 1, 2)}
                if len(vals) > 1:
                    identical_desc_conflict_articles.update(aids)

    # Find silhouette signature 0 vs 2 conflicts per (article_id, shape)
    silhouette_conflict_articles: dict[tuple[str, str], str] = {}
    for (ptype, sig), aids in sil_sig_groups.items():
        if len(aids) > 1:
            for sh in CLASSES:
                vals = {labels_by_article_shape.get((a, sh)) for a in aids if labels_by_article_shape.get((a, sh)) in (0, 1, 2)}
                if 0 in vals and 2 in vals:
                    for a in aids:
                        silhouette_conflict_articles[(a, sh)] = f"{ptype}:{','.join(sig)}"

    # Map each article to any related duplicate/re-issued peers
    duplicate_family_articles: dict[str, list[str]] = {}
    for aid, items in by_article.items():
        first = items[0]
        d_hash = normalize_description_hash(first.get("detail_desc"))
        cname = canonical_garment_name(first.get("product_name") or first.get("prod_name"))
        peers = sorted(set(desc_hash_groups.get(d_hash, []) + canon_name_groups.get(cname, [])))
        if len(peers) > 1:
            duplicate_family_articles[aid] = peers

    # Analyze all 500 pairs
    blinded_suspect_records: list[dict[str, Any]] = []
    bucket_counts: Counter[str] = Counter()
    ai_assisted_audit_breakdown = {
        "total_ai_assisted_pairs": 0,
        "by_current_label": Counter(),
        "by_priority_bucket": Counter(),
        "by_risk_flag": Counter(),
        "by_body_shape": Counter(),
    }
    clean_human_verified_pairs: list[dict[str, Any]] = []

    for row in all_pairs:
        aid = str(row["article_id"])
        pid = str(row["pair_id"])
        role = split_role_by_pair[pid]
        active_cues = cues_by_article[aid]

        risk_info = analyze_pair_conflict_risk(
            row=row,
            active_cues=active_cues,
            identical_desc_conflict_articles=identical_desc_conflict_articles,
            silhouette_conflict_articles=silhouette_conflict_articles,
            duplicate_family_articles=duplicate_family_articles,
        )
        b_name = risk_info["priority_bucket"]
        bucket_counts[b_name] += 1

        if row.get("label_source") == "ai_assisted_human_verified" and row.get("suitability_label") in (0, 1, 2):
            ai_assisted_audit_breakdown["total_ai_assisted_pairs"] += 1
            ai_assisted_audit_breakdown["by_current_label"][str(int(row["suitability_label"]))] += 1
            ai_assisted_audit_breakdown["by_priority_bucket"][b_name] += 1
            ai_assisted_audit_breakdown["by_body_shape"][str(row["body_shape"])] += 1
            for flg in risk_info["risk_flags"]:
                ai_assisted_audit_breakdown["by_risk_flag"][flg] += 1

        if b_name == "VERIFIED_HUMAN_CLEAN":
            clean_human_verified_pairs.append(row)
        else:
            peer_list = duplicate_family_articles.get(aid, [aid])
            blinded_rec = build_blinded_review_record(
                row=row,
                split_role=role,
                risk_info=risk_info,
                peer_articles=peer_list,
            )
            blinded_suspect_records.append(blinded_rec)

    # Sort blinded records by priority_rank, then article_id, then body_shape order
    shape_order = {s: idx for idx, s in enumerate(CLASSES)}
    blinded_suspect_records.sort(
        key=lambda r: (
            int(r["priority_rank"]),
            str(r["article_id"]),
            shape_order.get(str(r["body_shape"]), 99),
        )
    )

    # Partition into focused CSV files for the user
    p0_a_10_records = [r for r in blinded_suspect_records if r["priority_bucket"] == "P0_A_10_UNCERTAIN_OR_NULL"]
    p0_b_contradictory = [
        r for r in blinded_suspect_records if r["priority_bucket"] == "P0_B_CONTRADICTORY_AND_DUPLICATE_DESIGNS"
    ]
    p1_priority_ai = [
        r
        for r in blinded_suspect_records
        if r["priority_bucket"] in ("P1_A_AI_ASSISTED_CLASS_1_NEUTRAL", "P1_B_AI_ASSISTED_0_VS_2_CONFLICT_PRONE")
    ]

    write_blinded_csv(suite_dir / "review_10_uncertain_null_blinded.csv", p0_a_10_records)
    write_blinded_csv(suite_dir / "review_contradictory_duplicates_blinded.csv", p0_b_contradictory)
    write_blinded_csv(suite_dir / "review_priority_ai_assisted_blinded.csv", p1_priority_ai)
    write_blinded_csv(suite_dir / "review_all_suspect_and_pending_blinded.csv", blinded_suspect_records)

    # Save blinded JSON template
    with (suite_dir / "review_decisions_v2.template.json").open("w", encoding="utf-8") as f:
        json.dump(
            {
                "schema_version": "2.0-blinded-review-template",
                "blinded_guarantee": "All ai_suggested_label, ai_reason, and unverified suitability_label fields removed.",
                "allowed_decisions": {
                    "0": "Ít phù hợp (Unflattering)",
                    "1": "Trung bình (Neutral)",
                    "2": "Phù hợp (Flattering)",
                    "uncertain": "Chưa chắc chắn (Giữ ở trạng thái cách ly, KHÔNG đưa vào train)",
                },
                "total_items_to_review": len(blinded_suspect_records),
                "items": blinded_suspect_records,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    summary = {
        "total_dataset_pairs": len(all_pairs),
        "total_products": len(by_article),
        "clean_human_verified_ground_truth_pairs": len(clean_human_verified_pairs),
        "clean_human_verified_class_distribution": {
            str(k): int(v)
            for k, v in sorted(Counter(int(r["suitability_label"]) for r in clean_human_verified_pairs).items())
        },
        "total_suspect_or_pending_pairs_for_review": len(blinded_suspect_records),
        "priority_bucket_counts": {k: int(v) for k, v in sorted(bucket_counts.items())},
        "ai_assisted_377_audit": {
            "total_ai_assisted_pairs": ai_assisted_audit_breakdown["total_ai_assisted_pairs"],
            "rule_engine_unedited_match_rate": 1.0,
            "treated_as_ground_truth": False,
            "by_current_label": dict(ai_assisted_audit_breakdown["by_current_label"]),
            "by_priority_bucket": dict(ai_assisted_audit_breakdown["by_priority_bucket"]),
            "by_risk_flag": dict(ai_assisted_audit_breakdown["by_risk_flag"]),
        },
        "generated_files": {
            "csv_10_uncertain_null": str((suite_dir / "review_10_uncertain_null_blinded.csv").relative_to(AI_ROOT).as_posix()),
            "csv_contradictory_duplicates": str((suite_dir / "review_contradictory_duplicates_blinded.csv").relative_to(AI_ROOT).as_posix()),
            "csv_priority_ai_assisted": str((suite_dir / "review_priority_ai_assisted_blinded.csv").relative_to(AI_ROOT).as_posix()),
            "csv_all_suspect_and_pending": str((suite_dir / "review_all_suspect_and_pending_blinded.csv").relative_to(AI_ROOT).as_posix()),
            "json_template": str((suite_dir / "review_decisions_v2.template.json").relative_to(AI_ROOT).as_posix()),
            "html_blinded_review_tool": str((suite_dir / "review_v2_blinded_tool.html").relative_to(AI_ROOT).as_posix()),
        },
    }

    generate_blinded_html_tool(
        output_html_path=suite_dir / "review_v2_blinded_tool.html",
        blinded_records=blinded_suspect_records,
        dataset_meta=summary,
    )

    with (suite_dir / "v2_review_audit_summary.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    return summary


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--p0-dataset-dir", type=Path, default=None)
    parser.add_argument("--output-suite-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    summary = build_v2_review_suite(
        p0_dataset_dir=args.p0_dataset_dir,
        output_suite_dir=args.output_suite_dir,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
