"""P0 safety regressions; fake estimators only, no real model is fitted."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

from training.dataset_p0.prepare import letterbox_original
from training.recommendation_scorer_v1.feature_pipeline import (
    FashionFeaturePipeline,
    normalize_unified_product_record,
)
from training.recommendation_scorer_v1.safe_workflow import (
    classification_metrics,
    compute_top_k_final_ndcg,
    run_directory,
    select_on_validation,
    train,
    validate_final_test,
)


def row(role, label, suffix):
    return {'split_role': role, 'suitability_label': label, 'article_id': 'article_' + suffix,
            'product_code': 'family_' + suffix, 'image_pixel_sha256': 'pixels_' + suffix,
            'body_shape': 'apple'}


class FakePipeline:
    def __init__(self):
        self.fitted = None
        self.transformed = []

    def fit(self, records):
        self.fitted = list(records)

    def transform(self, records):
        self.transformed.append(list(records))
        return np.asarray([[item['suitability_label']] for item in records])


class FakeEstimator:
    classes_ = np.array([0, 1, 2])

    def __init__(self, offset=0):
        self.offset = offset
        self.fitted = None

    def fit(self, features, labels):
        self.fitted = labels.tolist()

    def predict(self, features):
        return (features[:, 0] + self.offset) % 3

    def predict_proba(self, features):
        return np.eye(3)[self.predict(features)]


class P0WorkflowTests(unittest.TestCase):
    def test_letterbox_keeps_proportion_and_never_overwrites(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            original = root / 'original.png'; output = root / 'derived.png'
            Image.new('RGB', (80, 40), (255, 0, 0)).save(original)
            before = original.read_bytes()
            details = letterbox_original(original, output)
            self.assertEqual(details['resized_wh'], [224, 112])
            with Image.open(output) as image:
                self.assertEqual(image.size, (224, 224))
                self.assertEqual(image.getpixel((100, 55)), (124, 116, 104))
                self.assertEqual(image.getpixel((100, 56)), (255, 0, 0))
                self.assertEqual(image.getpixel((100, 167)), (255, 0, 0))
                self.assertEqual(image.getpixel((100, 168)), (124, 116, 104))
            self.assertEqual(original.read_bytes(), before)
            with self.assertRaises(FileExistsError):
                letterbox_original(original, output)

    def test_selection_fits_preprocessing_on_train_and_selects_on_validation(self):
        training = [row('train', i, f't{i}') for i in range(3)]
        validation = [row('validation', i, f'v{i}') for i in range(3)]
        pipeline = FakePipeline(); wrong = FakeEstimator(1); correct = FakeEstimator()
        selected, _, comparison = select_on_validation(training, validation, pipeline,
                                                       {'wrong': wrong, 'correct': correct})
        self.assertEqual(selected, 'correct')
        self.assertEqual(pipeline.fitted, training)
        self.assertEqual(pipeline.transformed, [training, validation])
        self.assertEqual(correct.fitted, [0, 1, 2])
        self.assertEqual(comparison['correct']['macro_f1'], 1)

    def test_test_role_cannot_be_supplied_as_validation(self):
        pipeline = FakePipeline()
        with self.assertRaises(ValueError):
            select_on_validation([row('train', i, f't{i}') for i in range(3)],
                                 [row('legacy_test', 2, 'test')], pipeline, {'fake': FakeEstimator()})
        self.assertIsNone(pipeline.fitted)

    def test_product_family_leakage_rejected_before_fitting(self):
        training = [row('train', i, f't{i}') for i in range(3)]
        validation = [row('validation', 1, 'v')]
        validation[0]['product_code'] = training[0]['product_code']
        pipeline = FakePipeline()
        with self.assertRaises(ValueError):
            select_on_validation(training, validation, pipeline, {'fake': FakeEstimator()})
        self.assertIsNone(pipeline.fitted)

    def test_macro_f1_has_fixed_three_classes_even_when_one_present(self):
        metrics = classification_metrics([2, 2], [2, 2])
        self.assertAlmostEqual(metrics['macro_f1'], 1 / 3)
        self.assertEqual(metrics['confusion_matrix'], [[0, 0, 0], [0, 0, 0], [0, 0, 2]])

    def test_training_requires_explicit_authorization_before_reading_files(self):
        with self.assertRaises(PermissionError):
            train('does-not-exist', 'does-not-exist')

    def test_deployed_output_cannot_be_reused(self):
        with self.assertRaises(ValueError):
            run_directory('models/recommendation_scorer_v1')

    def test_empty_independent_test_rejected(self):
        with self.assertRaises(ValueError):
            validate_final_test([], {'development_membership': {}})

    def test_final_test_rejects_ai_assisted_labels(self):
        sample = row('final_test', 2, 'fresh')
        sample.update(independent_final_test=True, label_source='ai_assisted_human_verified')
        with self.assertRaises(ValueError):
            validate_final_test([sample], {'development_membership': {}})

    def test_final_test_rejects_previously_exposed_legacy_products(self):
        samples = []
        for label in range(3):
            for shape in ['apple', 'pear', 'hourglass', 'rectangle', 'inverted_triangle']:
                sample = row('final_test', label, str(label))
                sample.update(body_shape=shape, independent_final_test=True, label_source='human_verified',
                              review_status='reviewed', review_blinded_to_model=True,
                              previously_used_for_training_or_tuning=False, source_provenance='new source record', reviewer='reviewer')
                samples.append(sample)
        with self.assertRaises(ValueError):
            validate_final_test(samples, {'development_membership': {},
                                         'previously_exposed_membership': {'article_id': ['article_1']}})

    def test_top3_final_ndcg_respects_preference_and_tie_breakers(self):
        rows = [
            {'article_id': '003', 'body_shape': 'apple', 'preference_points': 0.0},
            {'article_id': '001', 'body_shape': 'apple', 'preference_points': 4.5},
            {'article_id': '002', 'body_shape': 'apple', 'preference_points': 1.0},
            {'article_id': '004', 'body_shape': 'apple', 'preference_points': 0.0},
        ]
        # Equal model probabilities -> preference_points and article_id determine Top 3 order: 001, 002, 003
        truth = [0, 2, 1, 0]
        p1 = [0.2, 0.2, 0.2, 0.2]
        p2 = [0.7, 0.7, 0.7, 0.7]
        res = compute_top_k_final_ndcg(truth, rows, p_neutral_1=p1, p_flattering_2=p2, k=3)
        self.assertEqual(res['top3_articles_by_shape']['apple'], ['001', '002', '003'])
        self.assertAlmostEqual(res['ndcg_at_3_by_shape']['apple'], 1.0, places=6)

    def test_unified_hm_and_sql_server_feature_normalization(self):
        sql_row = {
            'product_id': 'SQL_101',
            'name': 'Đầm cổ chữ V vạt chéo thắt đai eo dáng xòe chữ A',
            'category_name': 'Váy / Đầm',
            'color': 'Đen',
            'description': 'Đầm voan cổ chữ V vạt chéo có thắt đai eo tôn dáng',
            'body_shape': 'apple',
            'preferences': {'product_types': ['Dress'], 'colours': ['Black']},
        }
        norm = normalize_unified_product_record(sql_row)
        self.assertEqual(norm['product_type'], 'Dress')
        self.assertEqual(norm['colour'], 'Black')
        self.assertIn('v neck', norm['detail_desc'])
        self.assertIn('wrapover wrap', norm['detail_desc'])
        pipe = FashionFeaturePipeline(tfidf_max_features=10, include_preference_features=True)
        X = pipe.fit_transform([sql_row])
        self.assertEqual(X.shape[0], 1)
        self.assertEqual(X[0, -6], 1.0)  # pref_product_type_match
        self.assertEqual(X[0, -5], 1.0)  # pref_colour_match

    def test_v2_blinded_review_suite_hides_ai_suggestions_and_keeps_uncertain_unassigned(self):
        from training.recommendation_scorer_v1.build_v2_review_suite import AI_ROOT
        suite_dir = AI_ROOT / 'datasets/recommendation_body_shape_v2_p0_20261107/review_suite_v2'
        summary_path = suite_dir / 'v2_review_audit_summary.json'
        self.assertTrue(summary_path.exists())
        import json
        summary = json.loads(summary_path.read_text(encoding='utf-8'))
        self.assertFalse(summary['ai_assisted_377_audit']['treated_as_ground_truth'])
        self.assertEqual(summary['priority_bucket_counts']['P0_A_10_UNCERTAIN_OR_NULL'], 10)
        self.assertEqual(summary['clean_human_verified_ground_truth_pairs'], 105)
        self.assertEqual(summary['total_suspect_or_pending_pairs_for_review'], 395)

        for fname in (
            'review_10_uncertain_null_blinded.csv',
            'review_contradictory_duplicates_blinded.csv',
            'review_priority_ai_assisted_blinded.csv',
            'review_v2_blinded_tool.html',
        ):
            content = (suite_dir / fname).read_text(encoding='utf-8-sig')
            self.assertNotIn('ai_suggested_label', content)
            self.assertNotIn('ai_reason', content)
            self.assertNotIn('fashionai-expert-styling-v1', content)


if __name__ == '__main__':
    unittest.main()
