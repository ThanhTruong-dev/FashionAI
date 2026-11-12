"""Software-only fixtures: simulated human entries never become project metrics.

Temporary image/label/rating fixtures are deleted. Products come from the REAL
read-only H&M catalog; no classifier, retraining or external images are used.
"""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from app.validation.quality_assessment import (
    HERE, compare_human_references, prepare_comparison, prepare_reference_form,
    read_references, save_report, score_human_references, score_recommendations,
)
from app.validation.outline_dataset import read_json, sha256, write_json
from experiments.ai_stylist_v2.recommendation import ReferenceRecommendationEngine


class QualityAssessmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = ReferenceRecommendationEngine()
        cls.catalog = cls.engine.base.catalog
        cls.request = {'body_shape': 'rectangle', 'body_shape_source': 'predicted',
            'body_shape_confidence': .8, 'reliability_level': 'medium', 'body_observability': 'suitable',
            'preferences': {'product_types': ['Dress', 'Blouse'], 'colours': ['White']}, 'top_k': 10}
        cls.rec = cls.engine.recommend(cls.request)

    def setUp(self):
        HERE.mkdir(parents=True, exist_ok=True)
        self.temp = TemporaryDirectory(dir=HERE, prefix='_quality_unit_')
        self.base = Path(self.temp.name)
        self.images = []
        for i, colour in enumerate(('red', 'blue')):
            p = self.base/f'fixture_{i}.png'
            Image.new('RGB', (60, 120), colour).save(p)
            self.images.append(p)
        self.references_folder = self.base/'references'
        prepare_reference_form(self.images, self.references_folder)
        self.references = self.references_folder/'reference_inputs.json'
        self.before, self.after = self.base/'before.json', self.base/'after.json'
        self.results(self.before, ['apple', 'unknown'])
        self.results(self.after, ['rectangle', 'pear'])

    def tearDown(self):
        self.assertTrue(self.base.resolve().is_relative_to(HERE.resolve()))
        self.temp.cleanup()

    def results(self, path, predictions):
        rows = []
        for image, predicted in zip(self.images, predictions):
            rows.append({'result': {'experiment': 'ai_stylist_v2', 'source': str(image), 'source_sha256': sha256(image),
                'predicted_shape': predicted, 'confidence': .8 if predicted != 'unknown' else None,
                'recommendations': deepcopy(self.rec)}})
        write_json(path, {'cases': rows})

    def manual_references(self):
        doc = read_json(self.references)
        for i, row in enumerate(doc['images']):
            row.update(domain='real', subject_id=f'fixture_person_{i}', permission_confirmed=True,
                permission_reference='SIMULATED_UNIT_PERMISSION_ONLY', review_status='reviewed',
                reviewer='fixture_reviewer', reviewed_at='2026-01-01T00:00:00Z',
                reference_label=['apple', 'pear'][i], reference_basis='SIMULATED_SOFTWARE_TEST_ONLY',
                independent_of_model=True, notes='Not a real human label; temporary test entry.')
        path = self.base/'manual_references.json'
        write_json(path, doc)
        return path

    def comparison(self, refs=None):
        folder = self.base/'comparison'
        prepare_comparison(self.before, self.after, folder, refs, self.catalog)
        return folder/'comparison.json', folder/'ratings.template.json'

    def ratings(self, template, **scores):
        data = read_json(template)
        data['reviewer'] = 'fixture_judge'
        row = data['cases'][0]
        row.update(status='reviewed', reviewed_at='2026-01-01T00:00:00Z')
        for v in ('A', 'B'):
            row['scores'][v].update(scores.get(v, {}))
        path = self.base/'ratings.json'
        write_json(path, data)
        return path

    def test_reference_form_starts_empty_without_model_labels(self):
        doc = read_json(self.references)
        self.assertFalse(doc['labels_prepopulated_from_model'])
        self.assertTrue(all(r['reference_label'] is None and r['domain'] == 'unknown' for r in doc['images']))
        self.assertIn('review.html', str(self.references_folder/'review.html'))
        self.assertNotIn('predicted_shape', (self.references_folder/'review.html').read_text(encoding='utf-8'))

    def test_pending_references_produce_no_accuracy_or_agreement(self):
        r = score_human_references(self.before, self.references)
        self.assertEqual(r['manual_reference_metrics']['samples'], 0)
        self.assertIsNone(r['manual_reference_metrics']['reference_agreement'])
        self.assertIsNone(r['trusted_anatomical_accuracy'])

    def test_valid_manual_references_count_wrong_and_unknown_without_promotion(self):
        refs = self.manual_references()
        r = score_human_references(self.before, refs)
        m = r['manual_reference_metrics']
        self.assertEqual(m['samples'], 2)
        self.assertEqual(m['reference_agreement'], .5)
        self.assertEqual(m['per_class']['apple']['correct'], 1)
        self.assertEqual(m['per_class']['pear']['unknown'], 1)
        self.assertIsNone(m['per_class']['hourglass']['f1'])
        self.assertIsNone(m['macro_f1_all_five_classes'])
        self.assertIsNone(r['trusted_anatomical_accuracy'])

    def test_nonreal_permission_or_ai_derived_reference_is_not_scored(self):
        original = read_json(self.manual_references())
        for field, value in [('domain', 'synthetic_ai'), ('permission_confirmed', False), ('independent_of_model', False), ('subject_id', '')]:
            doc = deepcopy(original)
            for row in doc['images']: row[field] = value
            path = self.base/f'reject_{field}.json'
            write_json(path, doc)
            self.assertEqual(score_human_references(self.before, path)['manual_reference_metrics']['samples'], 0)

    def test_invalid_reference_labels_and_stale_images_fail(self):
        doc = read_json(self.references)
        doc['images'][0]['reference_label'] = 'AI_says_this_is_correct'
        path = self.base/'invalid.json'; write_json(path, doc)
        with self.assertRaises(ValueError): read_references(path)
        self.images[0].write_bytes(b'corrupted software fixture')
        with self.assertRaises(ValueError): read_references(self.references)

    def test_duplicate_reference_and_conflicting_subject_are_not_inflated(self):
        doc = read_json(self.manual_references())
        for row in doc['images']: row['subject_id'] = 'same_fixture_person'
        path = self.base/'conflict.json'; write_json(path, doc)
        self.assertEqual(len(read_references(path)[1]), 0)
        doc['images'].append(deepcopy(doc['images'][0]))
        path2 = self.base/'duplicate.json'; write_json(path2, doc)
        with self.assertRaises(ValueError): read_references(path2)

    def test_duplicate_result_images_rejected(self):
        doc = read_json(self.before); doc['cases'].append(deepcopy(doc['cases'][0]))
        path = self.base/'duplicates.json'; write_json(path, doc)
        with self.assertRaises(ValueError): score_human_references(path, self.references)

    def test_comparison_uses_exact_same_images_and_context(self):
        for change in ('missing_image', 'preferences', 'capture'):
            doc = read_json(self.after)
            if change == 'missing_image': doc['cases'].pop()
            elif change == 'preferences': doc['cases'][0]['result']['recommendations']['request']['preferences'] = {'colours': ['Black']}
            else: doc['cases'][0]['result']['capture_review'] = {'shape_visibility': 'insufficient'}
            path = self.base/f'{change}.json'; write_json(path, doc)
            with self.assertRaises(ValueError):
                prepare_comparison(self.before, path, self.base/f'out_{change}', catalog=self.catalog)

    def test_catalog_item_tampering_rejected(self):
        doc = read_json(self.after)
        doc['cases'][0]['result']['recommendations']['items'][0]['name'] = 'fabricated item'
        path = self.base/'tampered.json'; write_json(path, doc)
        with self.assertRaises(ValueError): prepare_comparison(self.before, path, self.base/'bad_out', catalog=self.catalog)

    def test_recommendation_form_contains_blank_scores_and_no_true_shape_from_ai(self):
        comp, ratings = self.comparison()
        data = read_json(comp)
        self.assertTrue(all(c['human_reference_shape'] is None for c in data['cases']))
        self.assertTrue(all(x is None for c in read_json(ratings)['cases'] for v in c['scores'].values() for x in v.values()))
        report = score_recommendations(comp, [ratings])
        self.assertEqual(report['status'], 'not_evaluated_no_human_ratings')
        self.assertIsNone(report['dimensions']['diversity']['mean_after'])

    def test_paired_rating_delta_maps_hidden_versions_and_uses_same_reviewer(self):
        comp, template = self.comparison()
        doc = read_json(comp); row = doc['cases'][0]
        scores = {v: {'diversity': 2 if origin == 'before' else 4} for v, origin in row['variant_origin'].items()}
        ratings = self.ratings(template, **scores)
        result = score_recommendations(comp, [ratings])
        self.assertEqual(result['dimensions']['diversity']['rated_pairs'], 1)
        self.assertEqual(result['dimensions']['diversity']['mean_difference_after_minus_before'], 2)
        self.assertIsNone(result['dimensions']['shape_fit']['mean_before'])

    def test_shape_fit_cannot_be_rated_against_ai_prediction(self):
        comp, template = self.comparison()
        ratings = self.ratings(template, A={'shape_fit': 5}, B={'shape_fit': 4})
        with self.assertRaises(ValueError): score_recommendations(comp, [ratings])

    def test_shape_rating_allowed_only_with_separate_human_reference(self):
        comp, template = self.comparison(self.manual_references())
        ratings = self.ratings(template, A={'shape_fit': 3}, B={'shape_fit': 4})
        self.assertEqual(score_recommendations(comp, [ratings])['dimensions']['shape_fit']['rated_pairs'], 1)

    def test_unpaired_or_na_scores_never_become_zero(self):
        comp, template = self.comparison()
        ratings = self.ratings(template, A={'diversity': 5})
        report = score_recommendations(comp, [ratings])
        self.assertEqual(report['dimensions']['diversity']['rated_pairs'], 0)
        self.assertIsNone(report['dimensions']['diversity']['mean_after'])
        self.assertEqual(report['status'], 'not_evaluated_no_paired_scores')

    def test_invalid_rating_values_and_duplicate_submission_rejected(self):
        comp, template = self.comparison()
        original = read_json(template)
        for value in (0, 6, True, 2.5):
            doc = deepcopy(original); doc['reviewer'] = 'fixture_judge'
            row = doc['cases'][0]; row.update(status='reviewed', reviewed_at='2026-01-01T00:00:00Z')
            row['scores']['A']['diversity'] = value
            path = self.base/f'value_{value}.json'; write_json(path, doc)
            with self.assertRaises(ValueError): score_recommendations(comp, [path])
        ratings = self.ratings(template, A={'diversity': 4}, B={'diversity': 5})
        with self.assertRaises(ValueError): score_recommendations(comp, [ratings, ratings])

    def test_stale_comparison_results_or_ratings_refused(self):
        comp, template = self.comparison()
        doc = read_json(self.before); doc['cases'][0]['result']['confidence'] = .7
        write_json(self.before, doc, overwrite=True)
        with self.assertRaises(ValueError): score_recommendations(comp, [template])

    def test_comparison_of_manual_references_has_same_cohort_and_no_true_accuracy(self):
        result = compare_human_references(self.before, self.after, self.manual_references(), self.catalog)
        self.assertEqual(result['paired_images'], 2)
        self.assertEqual(result['agreement_difference_after_minus_before'], 0.)
        self.assertIsNone(result['trusted_anatomical_accuracy'])

    def test_output_safety_no_overwrite_or_model_writes(self):
        with self.assertRaises(ValueError): prepare_reference_form(self.images, self.references_folder)
        with self.assertRaises(ValueError): save_report(self.catalog.csv_path, {})


if __name__ == '__main__':
    unittest.main()
