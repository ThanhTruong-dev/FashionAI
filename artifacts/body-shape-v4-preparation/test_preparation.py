"""Contract tests, no models or training. Symbolic rows below are unit fixtures only."""
import unittest
from common import CLASSES, review_errors
from prepare_splits import person_key, split_subjects, validate
from metrics import classification_metrics, subject_metrics
from model_data import Letterbox
from assemble_reviews import merge


class Contracts(unittest.TestCase):
    def test_unreviewed_record_is_blocked(self):
        errors = review_errors({'label': None, 'reviews': [], 'view': 'unknown'})
        self.assertIn('label_not_independently_verified', errors)
        self.assertIn('identity_verified', errors)
        self.assertIn('requires_two_distinct_reviewers', errors)

    def test_rule_only_never_approved(self):
        errors = review_errors({'label': 'pear', 'label_status': 'rule_generated', 'reviews': []})
        self.assertIn('label_not_independently_verified', errors)

    def test_same_reviewer_cannot_supply_both_votes(self):
        review = {'reviewer_id': 'unit-reviewer', 'label': 'pear'}
        errors = review_errors({'label': 'pear', 'reviews': [review, review]})
        self.assertIn('requires_two_distinct_reviewers', errors)

    def test_cross_split_identity_and_subject_leakage_are_blocked(self):
        a = {'item_id': 'unit-a', 'dataset': 'BodyM', 'subject_id': 'unit-person',
             'source_split': 'testA', 'split': 'validation', 'domain': 'silhouette'}
        b = {**a, 'item_id': 'unit-b', 'source_split': 'testB', 'split': 'test'}
        errors = validate([a, b], '.', True)
        reasons = {e.get('reason') for e in errors}
        self.assertIn('unresolved_cross_official_split_identity', reasons)
        self.assertIn('subject_leakage', reasons)
        self.assertTrue(any('official_test_promoted_to_development' in e.get('reasons', []) for e in errors))

    def test_split_stays_person_independent_preserves_official_test(self):
        # No image data or training labels are generated or persisted by this test.
        rows = []
        for c in CLASSES:
            for i in range(12):
                for capture in range(2):
                    rows.append({'item_id': f'{c}-{i}-{capture}', 'subject_id': f'unit-{c}-{i}',
                                 'dataset': 'BodyM', 'source_split': 'testA' if i == 11 else 'train',
                                 'domain': 'silhouette', 'label': c})
        result = split_subjects(rows, 7)
        self.assertEqual(result, split_subjects(rows, 7))
        for r in result:
            same = [s for s in result if person_key(s) == person_key(r)]
            self.assertEqual(len({s['split'] for s in same}), 1)
            if r['source_split'] == 'testA':
                self.assertEqual(r['split'], 'test')
            else:
                self.assertNotEqual(r['split'], 'test')

    def test_split_namespace_excludes_official_partition(self):
        a = {'dataset': 'BodyM', 'subject_id': 'unit-person', 'source_split': 'testA'}
        b = {**a, 'source_split': 'testB'}
        self.assertEqual(person_key(a), person_key(b))

    def test_metrics_fixed_five_class_macro(self):
        m = classification_metrics([0, 1, 2, 3, 4], [0, 1, 2, 3, 4])
        self.assertEqual(m['macro_f1'], 1)
        self.assertEqual(m['accuracy'], 1)
        m = classification_metrics([0, 0], [0, 1])
        self.assertAlmostEqual(m['macro_f1'], (2/3)/5)
        self.assertEqual(m['confusion_matrix'][0][1], 1)
        self.assertEqual(len(m['missing_classes']), 4)

    def test_subject_metric_does_not_weight_repeated_captures(self):
        r = {'person_key': 'unit-a', 'target': 0, 'probabilities': [.8, .05, .05, .05, .05]}
        b = {'person_key': 'unit-b', 'target': 1, 'probabilities': [.8, .05, .05, .05, .05]}
        self.assertEqual(subject_metrics([r]*10+[b])['accuracy'], .5)

    def test_disagreement_not_auto_resolved(self):
        candidate = {'item_id': 'unit', 'image_path': 'unit.png', 'file_sha256': 'hash'}
        a = {'decision': 'approve', 'label': 'apple', 'image_sha256': {'unit.png': 'hash'}}
        b = {**a, 'label': 'pear'}
        result, errors = merge(candidate, a, b, {'item_id': 'unit'})
        self.assertIn('labels_missing_or_disagree', errors)
        self.assertNotIn('label_status', result)

    def test_letterbox_shape_without_creating_image(self):
        # Existing real source image is used solely for a geometry check.
        from common import REPO
        from PIL import Image
        source = next((REPO/'ai-service/datasets/bodym_full_v1/images/train/mask').glob('*.png'))
        with Image.open(source) as im:
            self.assertEqual(im.size, (720, 960))
            self.assertEqual(Letterbox()(im).size, (224, 224))


if __name__ == '__main__':
    unittest.main()
