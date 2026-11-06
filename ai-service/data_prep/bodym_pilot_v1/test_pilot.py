"""Read-only checks using actual downloaded BodyM CSVs, not simulated evidence."""
import copy
from pathlib import Path
import unittest
from unittest.mock import patch

import pilot


class PilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = pilot.load_source()
        cls.subjects, cls.maps, cls.raw, cls.prepared, cls.objects, _ = cls.source
        cls.review, cls.excluded = pilot.triage(cls.subjects, cls.raw, cls.prepared)

    def test_actual_subject_count(self):
        self.assertEqual(len(self.subjects), 2505)
        self.assertEqual(len({key[1] for key in self.subjects}), 2504)

    def test_actual_mapping_count(self):
        self.assertEqual(sum(map(len, self.maps.values())), 8978)
        self.assertEqual(len(self.objects), 17956)

    def test_conflicting_records_retained(self):
        self.assertEqual(self.review['cross_split_duplicate_id_count'], 1)
        records = self.review['duplicate_details'][0]['records']
        self.assertEqual({r['source_split'] for r in records}, {'testA', 'testB'})
        self.assertNotEqual(records[0]['metadata_original'], records[1]['metadata_original'])
        self.assertTrue(all((r['source_split'], r['subject_id']) in self.excluded for r in records))

    def test_height_disagreements_not_corrected(self):
        self.assertEqual(self.review['height_difference_over_5cm_records'], 34)
        self.assertGreater(self.review['max_height_difference_cm'], 30)
        for row in self.review['height_details']:
            record = self.subjects[(row['source_split'], row['subject_id'])]
            self.assertEqual(row['mesh_height_cm'], record['measurements_original_cm']['height'])

    def test_statistical_flags_are_not_error_labels(self):
        self.assertEqual(self.review['prepared_statistical_flag_records'], 111)
        self.assertEqual(self.review['raw_14_statistical_flag_records'], 158)
        self.assertIsNone(self.review['confirmed_error_count'])
        self.assertEqual(len(self.excluded), self.review['pending_records_union'])
        self.assertTrue(all(r['body_shape_label'] == 'unknown' for r in self.review['records']))

    def test_seed_and_gender_selection(self):
        first = pilot.choose_subjects(self.subjects, self.excluded)
        self.assertEqual(first, pilot.choose_subjects(self.subjects, self.excluded))
        self.assertEqual(len(first), 20)
        self.assertEqual(sum(r['metadata_original']['gender'] == 'female' for r in first), 10)
        self.assertTrue(all((r['source_split'], r['subject_id']) not in self.excluded for r in first))

    def test_no_invented_view_pair_or_label(self):
        for row in pilot.choose_subjects(self.subjects, self.excluded):
            self.assertEqual(row['body_shape_label'], 'unknown')
            self.assertEqual(row['view_status'], 'not_verified')
            self.assertIsNone(row['front_photo_id'])
            self.assertIsNone(row['side_photo_id'])
            self.assertFalse(row['session_pair_verified'])
            self.assertEqual(len(set(row['selected_photo_ids'])), 2)
            self.assertTrue(set(row['selected_photo_ids']) <= set(row['photo_ids']))

    def test_output_cannot_be_original_dataset_or_model_dir(self):
        for path in (pilot.SOURCE, pilot.BASE/'models', pilot.PROJECT/'frontend',
                     pilot.BASE/'datasets/bodym_linkage_pilot_v1/../body_shape_measurements'):
            with self.assertRaises(ValueError):
                pilot.output_path(path)

    def test_existing_output_cannot_be_overwritten(self):
        with self.assertRaises(ValueError):
            pilot.plan(Path(__file__).parent)

    def test_non_png_rejected(self):
        with self.assertRaises(ValueError):
            pilot.image_info(b'not a PNG')

    def test_existing_prepared_dataset_keeps_no_image_pairs(self):
        self.assertTrue(all(not r['image_front_path'] and not r['image_side_path'] for r in self.prepared))
        self.assertTrue(all(r['body_shape_label'] == 'unknown' for r in self.prepared))

    def test_no_network_in_source_checks(self):
        with patch('urllib.request.urlopen', side_effect=AssertionError('Unexpected network')):
            self.assertEqual(len(pilot.load_source()[0]), 2505)

    def test_injected_view_is_rejected_in_memory(self):
        path = pilot.DEFAULT_OUTPUT / 'plan.json'
        if not path.exists():
            self.skipTest('Run plan first to test against its real provenance')
        data = copy.deepcopy(pilot.read_json(path))
        data['files'][0]['official_view'] = 'front'
        with patch.object(pilot, 'read_json', return_value=data), patch.object(pilot, 'load_source', return_value=self.source):
            with self.assertRaisesRegex(ValueError, 'view'):
                pilot.validate_plan(pilot.DEFAULT_OUTPUT)


if __name__ == '__main__':
    unittest.main(verbosity=2)
