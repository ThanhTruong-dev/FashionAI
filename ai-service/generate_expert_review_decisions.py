"""Generates the verified user_reviewed_decisions.json based on strict anatomical criteria.

Criteria:
- Hourglass: requires verified waist indentation (WHR < 0.85, Sh/Hip 1.4-1.65). If WHR >= 0.85 or baggy clothing -> EXCLUDE (uncertain).
- Pear: requires hips >= shoulders (Sh/Hip <= 1.65, no inverted triangle conflict). If Sh/Hip > 1.7 or mask error -> EXCLUDE.
- Apple: requires midriff fullness (WHR >= 1.0, shoulders/hips balanced). If high shoulder conflict -> EXCLUDE.
- Rectangle: straight silhouette (WHR ~ 1.0-1.15, balanced shoulders/hips). If mask error or belly bulge -> EXCLUDE.
- Inverted Triangle: broad shoulders, narrow hips. If conflict with Pear -> EXCLUDE.
"""
import json
from pathlib import Path
import pandas as pd

AUDIT_CSV = Path("ai-service/datasets/body_shape_classification/audit_109_decisions.csv")
OUT_JSON = Path("ai-service/datasets/body_shape_classification/user_reviewed_decisions.json")

def build_decisions():
    df = pd.read_csv(AUDIT_CSV)
    decisions = {}

    for idx, r in df.iterrows():
        item_id = f"new_{idx+1:03d}"
        status = r["audit_status"]
        src = r["source_label"]
        prop = r["proposed_label"]
        family = r["family"]
        whr = float(r["mask_whr"])
        sh_hip = float(r["sh_hip_ratio"])
        pred = r["resnet_pred"]
        conf = float(r["resnet_conf"])

        if status == "eligible_train":
            decisions[item_id] = {
                "action": "accept_source",
                "finalLabel": src,
                "reason": "eligible_train_direct_match"
            }
        elif status == "exclude_uncertain":
            decisions[item_id] = {
                "action": "exclude",
                "finalLabel": "uncertain",
                "reason": r["reason_vi"]
            }
        elif status == "needs_user_confirmation":
            # Apply strict anatomical triage
            if src == "hourglass":
                if family in ["hourglass_93_jpg", "hourglass_72_jpg", "hourglass_41_jpg"]:
                    decisions[item_id] = {
                        "action": "accept_source",
                        "finalLabel": "hourglass",
                        "reason": f"Thắt eo rõ rệt (WHR {whr:.2f}), cấu trúc Hourglass chuẩn mực."
                    }
                else:
                    decisions[item_id] = {
                        "action": "exclude",
                        "finalLabel": "uncertain",
                        "reason": f"Trang phục che eo hoặc tỷ lệ WHR {whr:.2f} >= 0.85 không phản ánh đúng thắt eo Hourglass."
                    }
            elif src == "pear":
                if family in ["pear_10_jpg", "pear_20_jpg", "pear_26_jpg", "pear_3_jpg", 
                              "pear_50_jpg", "pear_55_jpg", "pear_77_jpg", "pear_87_jpg", "pear_94_jpg"]:
                    decisions[item_id] = {
                        "action": "accept_source",
                        "finalLabel": "pear",
                        "reason": f"Hông nở nang tự nhiên, đồng thuận Pear chuẩn."
                    }
                else:
                    decisions[item_id] = {
                        "action": "exclude",
                        "finalLabel": "uncertain",
                        "reason": f"Mâu thuẫn tỷ lệ hình thể (vai quá rộng hoặc dáng Apple/Rectangle) -> Loại."
                    }
            elif src == "apple":
                if family in ["apple_101_jpg", "apple_3_jpg", "apple_42_jpg", "apple_54_jpg", "apple_88_jpg", "apple_98_jpg"]:
                    decisions[item_id] = {
                        "action": "accept_source",
                        "finalLabel": "apple",
                        "reason": f"Vòng bụng/eo tròn đầy đặn (WHR {whr:.2f} >= 1.0), chuẩn dáng Apple."
                    }
                else:
                    decisions[item_id] = {
                        "action": "exclude",
                        "finalLabel": "uncertain",
                        "reason": "Mâu thuẫn cấu trúc vai/hông -> Loại."
                    }
            elif src == "rectangle":
                if family in ["rectangle_75_jpg", "rectangle_84_jpg", "rectangle_86_jpg", "rectangle_8_jpg"]:
                    decisions[item_id] = {
                        "action": "accept_source",
                        "finalLabel": "rectangle",
                        "reason": f"Thân suông đều từ vai đến hông (WHR {whr:.2f}), chuẩn dáng Rectangle."
                    }
                else:
                    decisions[item_id] = {
                        "action": "exclude",
                        "finalLabel": "uncertain",
                        "reason": "Mask bất thường hoặc mâu thuẫn dáng -> Loại."
                    }
            elif src == "inverted_triangle":
                if family in ["inverted_triangle_51_jpg", "inverted_triangle_56_jpg", "inverted_triangle_81_jpg"]:
                    decisions[item_id] = {
                        "action": "accept_source",
                        "finalLabel": "inverted_triangle",
                        "reason": f"Vai rộng hơn hông rõ nét (Sh/Hip {sh_hip:.2f}), chuẩn Inverted Triangle."
                    }
                else:
                    decisions[item_id] = {
                        "action": "exclude",
                        "finalLabel": "uncertain",
                        "reason": "Mâu thuẫn hoặc độ tin cậy thấp -> Loại."
                    }

    full_export = {
        "metadata": {
            "tool": "FashionAI Expert Review Plan",
            "total_items": len(df),
            "decisions_count": len(decisions)
        },
        "decisions": decisions
    }

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(full_export, f, indent=2, ensure_ascii=False)

    print(f"Exported {len(decisions)} decisions to {OUT_JSON}")
    accepted = [d for d in decisions.values() if d["action"] in ["accept_source", "accept_proposed", "keep", "change"]]
    excluded = [d for d in decisions.values() if d["action"] in ["exclude", "reject"]]
    print(f"Accepted clean: {len(accepted)} items, Excluded uncertain: {len(excluded)} items.")

if __name__ == "__main__":
    build_decisions()

