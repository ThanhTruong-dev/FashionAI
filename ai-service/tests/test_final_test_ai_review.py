import csv
import json
from pathlib import Path
import unittest

from PIL import Image

from training.recommendation_scorer_v1.prepare_and_train_v2 import (
    canonical_garment_name,
    normalize_description_hash,
)

AI_ROOT = Path(__file__).resolve().parents[1]
DATASET_DIR = AI_ROOT / "datasets" / "recommendation_body_shape_v2_clean_20261110"
CANDIDATES_DIR = DATASET_DIR / "final_test_candidates"
BACKUP_DIR = CANDIDATES_DIR / "backups_pre_ai_assist_20261112"


class FinalTestAiSuggestionsAndReviewTests(unittest.TestCase):
    def test_100_rows_preserve_exact_ids_and_order_without_duplicates(self):
        with (BACKUP_DIR / "final_test_review_form.csv").open("r", encoding="utf-8-sig", newline="") as f:
            orig_csv = list(csv.DictReader(f))
        with (CANDIDATES_DIR / "final_test_review_form.csv").open("r", encoding="utf-8-sig", newline="") as f:
            cur_csv = list(csv.DictReader(f))

        pairs = json.loads((CANDIDATES_DIR / "final_test_pairs_100.json").read_text(encoding="utf-8"))
        suggestions = json.loads((CANDIDATES_DIR / "ai_suggestions_100.json").read_text(encoding="utf-8"))["items"]

        self.assertEqual(len(orig_csv), 100)
        self.assertEqual(len(cur_csv), 100)
        self.assertEqual(len(pairs), 100)
        self.assertEqual(len(suggestions), 100)

        orig_ids = [r["pair_id"] for r in orig_csv]
        self.assertEqual(len(set(orig_ids)), 100)
        self.assertEqual([r["pair_id"] for r in cur_csv], orig_ids)
        self.assertEqual([r["pair_id"] for r in pairs], orig_ids)
        self.assertEqual([r["pair_id"] for r in suggestions], orig_ids)

    def test_human_labels_strictly_blank_and_unverified(self):
        with (CANDIDATES_DIR / "final_test_review_form.csv").open("r", encoding="utf-8-sig", newline="") as f:
            csv_rows = list(csv.DictReader(f))
        pairs = json.loads((CANDIDATES_DIR / "final_test_pairs_100.json").read_text(encoding="utf-8"))

        for row in csv_rows:
            self.assertEqual(row["human_label_0_1_2"], "")
            self.assertEqual(row["human_verified"], "false")
            self.assertEqual(row["decision_status"], "pending")
            self.assertIn(row["ai_suggested_label"], {"0", "1", "2", "uncertain"})
            self.assertIn(row["ai_confidence"], {"high", "medium", "uncertain"})
            self.assertGreater(len(row["ai_explanation"].strip()), 20)
            if row["ai_suggested_label"] == "uncertain":
                self.assertEqual(row["ai_confidence"], "uncertain")

        for p in pairs:
            self.assertIsNone(p["suitability_label"])
            self.assertIsNone(p["human_label_0_1_2"])
            self.assertIs(p["human_verified"], False)
            self.assertEqual(p["decision_status"], "pending")

    def test_uncertain_flagged_only_where_visual_evidence_insufficient(self):
        suggestions = json.loads((CANDIDATES_DIR / "ai_suggestions_100.json").read_text(encoding="utf-8"))["items"]
        uncertain_rows = [r for r in suggestions if r["ai_suggested_label"] == "uncertain"]
        self.assertEqual(len(uncertain_rows), 5)
        self.assertTrue(all(r["article_id"] == "0631607001" for r in uncertain_rows))
        self.assertTrue(all(r["ai_confidence"] == "uncertain" for r in uncertain_rows))

    def test_all_20_images_exist_and_zero_5key_leakage(self):
        products = json.loads((CANDIDATES_DIR / "final_test_products_20.json").read_text(encoding="utf-8"))
        self.assertEqual(len(products), 20)
        for p in products:
            img_path = CANDIDATES_DIR / p["image_path"]
            self.assertTrue(img_path.exists(), f"Missing image {img_path}")
            with Image.open(img_path) as im:
                im.verify()

        historical_files = [
            DATASET_DIR / "prepared_v2" / "train.json",
            DATASET_DIR / "prepared_v2" / "validation.json",
            DATASET_DIR / "prepared_v2" / "legacy_test.json",
            DATASET_DIR / "prepared_v2" / "quarantined_pairs.json",
        ]
        hist_rows = []
        for hf in historical_files:
            hist_rows.extend(json.loads(hf.read_text(encoding="utf-8")))

        hist_articles = {str(r["article_id"]) for r in hist_rows}
        hist_codes = {str(r.get("product_code") or "") for r in hist_rows}
        hist_img_hashes = {str(r.get("image_pixel_sha256") or "") for r in hist_rows}
        hist_desc_hashes = {normalize_description_hash(r.get("detail_desc", "")) for r in hist_rows}
        hist_names = {canonical_garment_name(r.get("prod_name") or r.get("product_name") or "") for r in hist_rows}

        for p in products:
            self.assertNotIn(str(p["article_id"]), hist_articles)
            self.assertNotIn(str(p["product_code"]), hist_codes)
            self.assertNotIn(str(p["image_pixel_sha256"]), hist_img_hashes)
            self.assertNotIn(normalize_description_hash(p["detail_desc"]), hist_desc_hashes)
            self.assertNotIn(canonical_garment_name(p["prod_name"]), hist_names)

    def test_review_ui_html_built_cleanly_with_100_items(self):
        html_path = CANDIDATES_DIR / "review_final_test.html"
        self.assertTrue(html_path.exists())
        text = html_path.read_text(encoding="utf-8")
        self.assertIn("FINAL_TEST_001_0859056001_apple", text)
        self.assertIn("FINAL_TEST_100_0903315001_inverted_triangle", text)
        self.assertNotIn("/*__PAYLOAD__*/", text)
        self.assertNotIn("/*__CORE__*/", text)
        self.assertNotIn("/*__APP__*/", text)
        self.assertNotIn("/*__STYLE__*/", text)


if __name__ == "__main__":
    unittest.main()
