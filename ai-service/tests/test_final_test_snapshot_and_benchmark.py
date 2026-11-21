"""
test_final_test_snapshot_and_benchmark.py
=========================================
Unit tests cho:
1. create_final_test_snapshot.py
2. sync_final_test_and_benchmark.py
3. benchmark_final_test_harness.py
"""

import json
import unittest
from pathlib import Path

from training.recommendation_scorer_v1.create_final_test_snapshot import (
    SNAPSHOT_DIR,
)
from training.recommendation_scorer_v1.sync_final_test_and_benchmark import (
    SNAPSHOT_V2_DIR,
)
from training.recommendation_scorer_v1.benchmark_final_test_harness import (
    dry_run_check,
)


class TestFinalTestSnapshotAndBenchmark(unittest.TestCase):
    def test_snapshot_v1_manifest_and_files(self):
        manifest_path = SNAPSHOT_DIR / "snapshot_manifest.json"
        self.assertTrue(manifest_path.exists(), "Manifest file must exist")

        with manifest_path.open("r", encoding="utf-8") as f:
            manifest = json.load(f)

        counts = manifest.get("sample_counts", {})
        self.assertEqual(counts.get("total_candidates"), 100)
        self.assertEqual(counts.get("strictly_verified_ground_truth"), 5)
        self.assertEqual(counts.get("unverified_draft_reviewed"), 95)

    def test_snapshot_v2_100_verified_manifest_and_results(self):
        manifest_v2_path = SNAPSHOT_V2_DIR / "snapshot_manifest_v2.json"
        self.assertTrue(manifest_v2_path.exists(), "Manifest V2 must exist")

        with manifest_v2_path.open("r", encoding="utf-8") as f:
            manifest_v2 = json.load(f)

        self.assertEqual(manifest_v2.get("sample_count"), 100)
        shape_counts = manifest_v2.get("body_shape_coverage", {})
        for shape in ["apple", "pear", "hourglass", "rectangle", "inverted_triangle"]:
            self.assertEqual(shape_counts.get(shape), 20)

        ground_truth_path = SNAPSHOT_V2_DIR / "final_test_100_verified_ground_truth.json"
        self.assertTrue(ground_truth_path.exists())
        with ground_truth_path.open("r", encoding="utf-8") as f:
            items = json.load(f)
        self.assertEqual(len(items), 100)
        self.assertTrue(all(x.get("human_verified") is True for x in items))
        self.assertTrue(all(x.get("human_label_0_1_2") in [0, 1, 2] for x in items))

        benchmark_results_path = SNAPSHOT_V2_DIR / "final_benchmark_results.json"
        self.assertTrue(benchmark_results_path.exists())
        with benchmark_results_path.open("r", encoding="utf-8") as f:
            bench = json.load(f)
        models = bench.get("models", {})
        self.assertIn("RandomForest_V1_Production", models)
        self.assertIn("LogisticRegression_V2_Balanced", models)
        self.assertIn("GradientBoosting_V2_Weighted", models)

    def test_benchmark_harness_dry_run(self):
        result = dry_run_check()
        self.assertTrue(result)


if __name__ == "__main__":
    unittest.main()
