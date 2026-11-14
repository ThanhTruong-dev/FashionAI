import unittest
from training.recommendation_scorer_v1.prepare_and_train_v2 import resolve_sample_weight


class SampleWeightLogicTests(unittest.TestCase):
    def test_human_verified_true_gives_weight_1(self):
        item = {
            "human_verified": True,
            "original_label_source": "ai_suggested",
            "sample_weight": 0.45,
        }
        self.assertEqual(resolve_sample_weight(item), 1.0)

    def test_label_source_human_verified_gives_weight_1(self):
        item = {
            "label_source": "human_verified",
            "original_label_source": "ai_suggested",
        }
        self.assertEqual(resolve_sample_weight(item), 1.0)

    def test_unverified_ai_gives_weight_045(self):
        item = {
            "human_verified": False,
            "label_source": "ai_suggested",
        }
        self.assertEqual(resolve_sample_weight(item), 0.45)

    def test_unverified_without_human_flag_gives_045(self):
        item = {
            "label_source": "ai_suggested",
        }
        self.assertEqual(resolve_sample_weight(item), 0.45)

    def test_explicit_valid_sample_weight_when_not_human(self):
        item = {
            "human_verified": False,
            "label_source": "third_party",
            "sample_weight": 0.75,
        }
        self.assertEqual(resolve_sample_weight(item), 0.75)


if __name__ == "__main__":
    unittest.main()
