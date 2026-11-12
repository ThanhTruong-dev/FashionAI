"""
Generate supplementary test audit candidates for FashionAI AI 3.5.
Selects 20 products across diverse categories (5 Tops, 5 Bottoms, 2 Skirts, 4 Outerwear, 4 Dresses)
from outside the 8 original test products.
"""
import json
from pathlib import Path
from collections import defaultdict

DATASET_PATH = Path("ai-service/datasets/recommendation_body_shape_v1/recommendation_body_shape_reviewed_2026-11-05 (1).json")
METADATA_PATH = Path("ai-service/models/recommendation_scorer_v1/metadata.json")
OUTPUT_PATH = Path("ai-service/datasets/recommendation_body_shape_v1/supplementary_test_audit_candidates.json")

def main():
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    pairs = data["pairs"]

    with open(METADATA_PATH, "r", encoding="utf-8") as f:
        meta = json.load(f)
    test_8_aids = set(meta.get("independent_test_article_ids", []))

    # Group pairs by article_id
    by_article = defaultdict(list)
    for p in pairs:
        by_article[p["article_id"]].append(p)

    # Filter out test_8
    non_test_articles = {aid: plist for aid, plist in by_article.items() if aid not in test_8_aids}

    # Group by normalized category
    def categorize(prod_type, cat):
        pt = (prod_type or "").lower()
        c = (cat or "").lower()
        if any(w in pt or w in c for w in ["dress"]):
            return "Dress"
        elif any(w in pt or w in c for w in ["jacket", "coat", "blazer", "cardigan", "hoodie", "sweater"]):
            return "Outerwear"
        elif any(w in pt or w in c for w in ["skirt"]):
            return "Skirt"
        elif any(w in pt or w in c for w in ["trouser", "pants", "jeans", "shorts", "leggings"]):
            return "Bottoms"
        else:
            return "Tops"

    classified = defaultdict(list)
    for aid, plist in non_test_articles.items():
        sample = plist[0]
        c = categorize(sample.get("product_type"), sample.get("category"))
        classified[c].append((aid, plist))

    print("Classified counts outside test_8:")
    for c, items in classified.items():
        print(f"  {c}: {len(items)} products")

    # Select target: 5 Tops, 5 Bottoms, 2 Skirt, 4 Outerwear, 4 Dress
    targets = {
        "Tops": 5,
        "Bottoms": 5,
        "Skirt": 2,
        "Outerwear": 4,
        "Dress": 4
    }

    selected_articles = []
    for c, count in targets.items():
        items = classified.get(c, [])
        # Pick items that have image_path and description
        valid_items = [it for it in items if it[1][0].get("detail_desc") and it[1][0].get("detail_desc") != "None"]
        if len(valid_items) < count:
            valid_items = items
        selected = valid_items[:count]
        for aid, plist in selected:
            sample = plist[0]
            selected_articles.append({
                "article_id": aid,
                "category_group": c,
                "product_type": sample.get("product_type"),
                "category": sample.get("category"),
                "colour": sample.get("colour"),
                "pattern": sample.get("pattern"),
                "detail_desc": sample.get("detail_desc"),
                "image_path": sample.get("image_path"),
                "current_pairs": [
                    {
                        "pair_id": p.get("pair_id"),
                        "body_shape": p.get("body_shape"),
                        "current_label": p.get("suitability_label"),
                        "current_source": p.get("label_source"),
                        "current_status": p.get("review_status"),
                        "notes": p.get("notes")
                    }
                    for p in plist
                ]
            })

    output_payload = {
        "title": "FashionAI AI 3.5 — Supplementary Independent Test Audit Candidates",
        "description": "20 products selected across 5 garment types (5 Tops, 5 Bottoms, 2 Skirts, 4 Outerwear, 4 Dresses) outside the 8 original Dress test products. To be manually evaluated by a human reviewer without AI bias before formal benchmark.",
        "total_products": len(selected_articles),
        "total_pairs_to_evaluate": len(selected_articles) * 5,
        "distribution": targets,
        "products": selected_articles
    }

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(output_payload, f, ensure_ascii=False, indent=2)

    print(f"\nSuccessfully wrote {len(selected_articles)} products ({len(selected_articles)*5} pairs) to {OUTPUT_PATH}")

if __name__ == "__main__":
    main()

