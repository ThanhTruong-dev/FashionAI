"""Temporary synthetic SOFTWARE fixtures only, never human evaluation evidence.

Reuse the existing dataset-test evidence harness to simulate schema completeness.
All simulated measurements/protocols are removed after each unit test and are
never registered in the actual datasets or exported as project accuracy.
"""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import test_body_shape_dataset as dataset_tests
from app.data_prep.body_shape_dataset import check_dataset, load_manifest
from app.validation.body_shape_rgb_evaluation import (
    CLASSES, HERE, RUN, audit_registry, classification_metrics, historical_reference_audit,
    prepare_review, score_saved_results, write_report,
)
from app.validation.outline_dataset import read_json, sha256, write_json


class RGBEvaluationTests(unittest.TestCase):
    def setUp(self):
        HERE.mkdir(parents=True, exist_ok=True)
        self.output_temp = TemporaryDirectory(prefix='_evaluation_unit_', dir=HERE)
        self.output = Path(self.output_temp.name).resolve()
        self.harness = dataset_tests.BodyShapeDataTests()
        self.harness.setUp()
        self.dataset = self.harness.root

    def tearDown(self):
        self.harness.tearDown()
        self.assertTrue(self.output.is_relative_to(HERE))
        self.output_temp.cleanup()

    def make_registered(self, *, verified=True, domain='real', pose='other'):
        image_id = self.harness.register(domain=domain)
        if verified:
            self.harness.approve_fixture_protocol()
            self.harness.verify_fixture_label(image_id, 'pear')
            self.harness.edit(image_id, lambda r: r['capture'].update(pose=pose))
        return image_id

    def results(self, image_id, prediction='pear', repeat=False):
        item = next(i for i in load_manifest(self.dataset)['items'] if i['image_id'] == image_id)
        source = self.dataset/item['image_path']
        row = {'result': {'experiment': 'ai_stylist_v2', 'source': str(source), 'source_sha256': sha256(source),
                         'predicted_shape': prediction, 'confidence': None if prediction == 'unknown' else .7}}
        document = {'cases': [row, deepcopy(row)] if repeat else [row]}
        path = self.output/'results.json'
        write_json(path, document)
        return path

    def reviewed(self, results, image_id, *, visibility='visible'):
        path = self.output/'review.json'
        prepare_review(results, path)
        data = read_json(path)
        item = next(i for i in load_manifest(self.dataset)['items'] if i['image_id'] == image_id)
        for row in data['images']:
            row.update(review_status='reviewed', reviewer='unit_reviewer', reviewed_at='2026-01-01T00:00:00Z',
                       registry_image_id=image_id, subject_id=item['subject_id'],
                       independence_review_status='confirmed', shape_visibility=visibility,
                       pose_detail='arms_down_CODE_TEST_ONLY',
                       notes='Synthetic software fixture visual observation, not a real-person claim.')
        write_json(path, data, overwrite=True)
        return path

    def test_empty_registry_reports_missing_classes_and_null_accuracy(self):
        result = audit_registry(self.dataset)
        self.assertEqual(result['trusted_real_registered_images'], 0)
        self.assertEqual(set(result['missing_trusted_classes']), set(CLASSES))
        self.assertIsNone(result['trusted_accuracy'])
        self.assertEqual(result['new_model_inferences'], 0)

    def test_historical_audit_reads_saved_metrics_without_new_inference(self):
        result = historical_reference_audit(RUN)
        if (RUN/'test_metrics.json').is_file():
            self.assertEqual(result['status'], 'historical_reference_labels_only')
            self.assertFalse(result['measurement_verified'])
            self.assertEqual(set(result['per_class']), set(CLASSES))
        else:
            self.assertEqual(result['status'], 'unavailable')
        self.assertEqual(result['new_model_inferences'], 0)

    def test_template_is_pending_checksum_bound_and_never_infers_truth(self):
        image_id = self.make_registered(verified=False)
        results = self.results(image_id)
        template = prepare_review(results, self.output/'review.json')
        row = template['images'][0]
        self.assertEqual(template['source_results_sha256'], sha256(results))
        self.assertEqual(row['review_status'], 'pending')
        self.assertEqual(row['pose_detail'], 'unknown')
        self.assertEqual(row['shape_visibility'], 'unknown')
        self.assertEqual(row['registry_image_id'], '')
        self.assertEqual(row['subject_id'], '')
        self.assertFalse({'label', 'truth', 'domain', 'predicted_shape'} & row.keys())

    def test_pending_review_produces_functional_counts_but_no_accuracy(self):
        image_id = self.make_registered()
        results = self.results(image_id)
        path = self.output/'review.json'
        prepare_review(results, path)
        scored = score_saved_results(results, path, self.dataset)
        self.assertEqual(scored['functional_counts_not_accuracy']['reference_predictions'], 1)
        self.assertEqual(scored['trusted_real_metrics']['samples'], 0)
        self.assertIsNone(scored['trusted_real_metrics']['accuracy'])
        self.assertEqual(scored['exclusion_counts'], {'capture_review_pending': 1})

    def test_verified_real_other_pose_is_not_excluded_by_training_pose_gate(self):
        image_id = self.make_registered(pose='other')
        self.assertFalse(check_dataset(self.dataset)['records'][0]['supervised_eligible'])
        results = self.results(image_id)
        review = self.reviewed(results, image_id, visibility='partial')
        scored = score_saved_results(results, review, self.dataset)
        self.assertEqual(scored['trusted_real_metrics']['samples'], 1)
        self.assertEqual(scored['trusted_subjects'], 1)
        self.assertEqual(scored['trusted_real_metrics']['per_class']['pear']['support'], 1)
        self.assertIn('arms_down_CODE_TEST_ONLY', scored['reviewed_metadata_strata']['pose_detail'])

    def test_unknown_prediction_counts_as_abstention_and_false_negative(self):
        image_id = self.make_registered()
        results = self.results(image_id, prediction='unknown')
        scored = score_saved_results(results, self.reviewed(results, image_id), self.dataset)
        m = scored['trusted_real_metrics']
        self.assertEqual(m['samples'], 1)
        self.assertEqual(m['accuracy'], 0)
        self.assertEqual(m['coverage'], 0)
        self.assertEqual(m['abstentions'], 1)
        self.assertEqual(m['per_class']['pear']['recall'], 0)
        self.assertEqual(m['per_class']['pear']['f1'], 0)
        self.assertIsNone(m['selective_accuracy_accepted_only'])
        self.assertEqual(len(m['confusion_matrix']), 5)
        self.assertTrue(all(len(row) == 6 for row in m['confusion_matrix']))

    def test_missing_classes_are_not_evaluated_not_fabricated_zero_or_full_accuracy(self):
        m = classification_metrics([('pear', 'pear')])
        self.assertEqual(m['per_class']['pear']['support'], 1)
        self.assertEqual(m['per_class']['apple']['status'], 'not_evaluated')
        self.assertIsNone(m['per_class']['apple']['f1'])
        self.assertIsNone(m['macro_f1_all_five_classes'])
        self.assertEqual(m['macro_f1_evaluated_classes_only'], 1)

    def test_unverified_original_label_cannot_score(self):
        image_id = self.make_registered(verified=False)
        results = self.results(image_id)
        scored = score_saved_results(results, self.reviewed(results, image_id), self.dataset)
        self.assertEqual(scored['trusted_real_metrics']['samples'], 0)
        self.assertIn('no_verified_real_registry_label', scored['exclusion_counts'])

    def test_synthetic_3d_never_counts_as_real_rgb_accuracy(self):
        image_id = self.make_registered(domain='synthetic_3d')
        results = self.results(image_id)
        scored = score_saved_results(results, self.reviewed(results, image_id), self.dataset)
        self.assertEqual(scored['trusted_real_metrics']['samples'], 0)
        self.assertIn('no_verified_real_registry_label', scored['exclusion_counts'])

    def test_subject_mismatch_and_unconfirmed_independence_excluded(self):
        image_id = self.make_registered()
        results = self.results(image_id)
        review = self.reviewed(results, image_id)
        document = read_json(review)
        document['images'][0]['subject_id'] = 'different_person'
        write_json(review, document, overwrite=True)
        scored = score_saved_results(results, review, self.dataset)
        self.assertIn('registry_subject_or_image_hash_mismatch', scored['exclusion_counts'])
        document['images'][0]['subject_id'] = load_manifest(self.dataset)['items'][0]['subject_id']
        document['images'][0]['independence_review_status'] = 'pending'
        write_json(review, document, overwrite=True)
        scored = score_saved_results(results, review, self.dataset)
        self.assertIn('subject_source_holdout_independence_not_confirmed', scored['exclusion_counts'])

    def test_insufficient_information_is_a_separate_abstention_task(self):
        image_id = self.make_registered()
        results = self.results(image_id, 'unknown')
        scored = score_saved_results(results, self.reviewed(results, image_id, visibility='insufficient'), self.dataset)
        self.assertEqual(scored['trusted_real_metrics']['samples'], 0)
        self.assertEqual(scored['expected_abstention_cases'], [{'index': 0, 'abstained': True}])

    def test_empty_registry_can_check_insufficient_capture_without_anatomical_accuracy(self):
        image_id = self.make_registered(verified=False)
        results = self.results(image_id, 'unknown')
        review = self.reviewed(results, image_id, visibility='insufficient')
        # Remove ONLY the temporary software fixture's registry entry. The
        # reviewed image remains hash-bound but has no anatomical label at all.
        manifest = load_manifest(self.dataset)
        manifest['items'] = []
        write_json(self.dataset/'manifest.json', manifest, overwrite=True)
        document = read_json(review)
        document['images'][0].update(registry_image_id='', subject_id='', independence_review_status='pending')
        write_json(review, document, overwrite=True)
        scored = score_saved_results(results, review, self.dataset)
        self.assertEqual(scored['trusted_real_metrics']['samples'], 0)
        self.assertIsNone(scored['trusted_real_metrics']['accuracy'])
        quality = scored['reviewed_insufficient_information_check']
        self.assertEqual(quality['cases'], 1)
        self.assertEqual(quality['unknown_returned'], 1)
        self.assertEqual(quality['abstention_fraction'], 1)

    def test_reference_on_reviewed_insufficient_image_is_reported_without_fake_accuracy(self):
        image_id = self.make_registered(verified=False)
        results = self.results(image_id, 'pear')
        review = self.reviewed(results, image_id, visibility='insufficient')
        scored = score_saved_results(results, review, self.dataset)
        self.assertEqual(scored['expected_abstention_cases'], [{'index': 0, 'abstained': False}])
        self.assertEqual(scored['reviewed_insufficient_information_check']['abstention_fraction'], 0)
        self.assertEqual(scored['trusted_real_metrics']['samples'], 0)
        self.assertIsNone(scored['trusted_real_metrics']['accuracy'])

    def test_duplicate_insufficient_photo_cannot_inflate_quality_review_count(self):
        image_id = self.make_registered(verified=False)
        results = self.results(image_id, 'unknown', repeat=True)
        review = self.reviewed(results, image_id, visibility='insufficient')
        scored = score_saved_results(results, review, self.dataset)
        self.assertEqual(scored['reviewed_insufficient_information_check']['cases'], 0)
        self.assertEqual(scored['exclusion_counts']['duplicate_evaluation_image_select_one_frozen_result'], 2)

    def test_reviewed_quality_requires_valid_metadata_notes_and_timestamp(self):
        image_id = self.make_registered(verified=False)
        results = self.results(image_id, 'unknown')
        review = self.reviewed(results, image_id, visibility='insufficient')
        original = read_json(review)
        for field, value in (('notes', ''), ('reviewed_at', ''), ('occlusion', 'invalid'),
                             ('shape_visibility', 'invalid')):
            document = deepcopy(original)
            document['images'][0][field] = value
            write_json(review, document, overwrite=True)
            with self.subTest(field=field), self.assertRaises(ValueError):
                score_saved_results(results, review, self.dataset)

    def test_changed_results_or_source_image_refuse_stale_review(self):
        image_id = self.make_registered()
        results = self.results(image_id)
        review = self.reviewed(results, image_id)
        document = read_json(results)
        document['cases'][0]['result']['confidence'] = .8
        write_json(results, document, overwrite=True)
        with self.assertRaisesRegex(ValueError, 'changed results'):
            score_saved_results(results, review, self.dataset)
        source = Path(document['cases'][0]['result']['source'])
        source.write_bytes(b'corrupted unit fixture')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            prepare_review(results, self.output/'other_review.json')

    def test_duplicate_photo_cannot_inflate_metric_sample_count(self):
        image_id = self.make_registered()
        results = self.results(image_id, repeat=True)
        scored = score_saved_results(results, self.reviewed(results, image_id), self.dataset)
        self.assertEqual(scored['functional_counts_not_accuracy']['runs'], 2)
        self.assertEqual(scored['trusted_real_metrics']['samples'], 0)
        self.assertEqual(scored['exclusion_counts']['duplicate_evaluation_image_select_one_frozen_result'], 2)

    def test_output_safety_no_overwrite_or_dataset_output(self):
        path = self.output/'report.json'
        write_report(path, {'unit_test_only': True})
        with self.assertRaises(ValueError):
            write_report(path, {})
        with self.assertRaises(ValueError):
            write_report(self.dataset/'new_report.json', {})


if __name__ == '__main__':
    unittest.main()
