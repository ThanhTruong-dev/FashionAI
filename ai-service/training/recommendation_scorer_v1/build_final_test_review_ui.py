"""Build the self-contained Final-Test AI-Assisted Review UI HTML & test payload."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

AI_ROOT = Path(__file__).resolve().parents[2]
CANDIDATES_DIR = (
    AI_ROOT
    / "datasets"
    / "recommendation_body_shape_v2_clean_20261110"
    / "final_test_candidates"
)
REVIEW_UI_DIR = CANDIDATES_DIR / "review_ui"


def build_review_ui() -> dict[str, Any]:
    """Assemble self-contained `review_final_test.html` and `review_ui/data.json`."""
    pairs_path = CANDIDATES_DIR / "final_test_pairs_100.json"
    audit_init_path = CANDIDATES_DIR / "final_test_audit_log_initial.json"

    pairs = json.loads(pairs_path.read_text(encoding="utf-8"))
    audit_init = json.loads(audit_init_path.read_text(encoding="utf-8"))

    if len(pairs) != 100:
        raise ValueError(f"Expected 100 pairs, found {len(pairs)}")
    if len({r["pair_id"] for r in pairs}) != 100:
        raise ValueError("Duplicate pair_id found in final_test_pairs_100.json")

    # Safety assertion: ensure zero human ground truth or auto-verification exists
    for row in pairs:
        if row.get("human_verified") is not False:
            raise ValueError(f"human_verified must start False at {row['pair_id']}")
        if row.get("human_label_0_1_2") is not None or row.get("suitability_label") is not None:
            raise ValueError(f"human label must start None at {row['pair_id']}")
        if row.get("decision_status") != "pending":
            raise ValueError(f"decision_status must start 'pending' at {row['pair_id']}")

    payload = {
        "schema": "fashionai-final-test-payload-v1",
        "dataset_id": "final_test_candidates_20261110",
        "total": len(pairs),
        "items": pairs,
        "initial_audit_entries": audit_init.get("entries", []),
    }

    (REVIEW_UI_DIR / "data.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    template = (REVIEW_UI_DIR / "final-test-template.html").read_text(encoding="utf-8")
    css = (REVIEW_UI_DIR / "final-test-style.css").read_text(encoding="utf-8")
    core_js = (REVIEW_UI_DIR / "final-test-core.js").read_text(encoding="utf-8")
    app_js = (REVIEW_UI_DIR / "final-test-app.js").read_text(encoding="utf-8")

    # Escape `</` inside embedded JSON so script tags cannot terminate early.
    safe_payload_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

    html = (
        template.replace("/*__STYLE__*/", css)
        .replace("/*__PAYLOAD__*/", safe_payload_json)
        .replace("/*__CORE__*/", core_js)
        .replace("/*__APP__*/", app_js)
    )

    out_html = CANDIDATES_DIR / "review_final_test.html"
    out_html.write_text(html, encoding="utf-8")

    return {
        "html_path": str(out_html),
        "data_json_path": str(REVIEW_UI_DIR / "data.json"),
        "total_items": len(pairs),
        "ai_uncertain_count": sum(1 for r in pairs if r.get("ai_suggested_label") == "uncertain"),
        "human_verified_count": 0,
    }


if __name__ == "__main__":
    result = build_review_ui()
    print(json.dumps(result, ensure_ascii=False, indent=2))
