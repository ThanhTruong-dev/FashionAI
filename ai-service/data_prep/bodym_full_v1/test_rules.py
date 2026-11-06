"""Unit inputs below are mathematical fixtures, never BodyM validation evidence."""
import copy
import unittest
from unittest.mock import patch
import rules


class RulesTests(unittest.TestCase):
    def test_five_clear_mathematical_cases(self):
        cases = [(100, 65, 100, 'hourglass'), (90, 70, 110, 'pear'), (100, 110, 100, 'apple'),
                 (100, 85, 100, 'rectangle'), (110, 70, 90, 'inverted_triangle')]
        for c, w, h, label in cases:
            with self.subTest(label=label):
                self.assertEqual(rules.evaluate(c, w, h)['experimental_label'], label)

    def test_no_rule_for_transition(self):
        result = rules.evaluate(100, 77, 100)
        self.assertEqual(result['experimental_label'], 'unknown')
        self.assertIn('no_rule_match', result['unknown_reasons'])

    def test_near_boundary_returns_unknown(self):
        result = rules.evaluate(100, 74, 100)
        self.assertEqual(result['experimental_label'], 'unknown')
        self.assertIn('near_hypothesis_boundary', result['unknown_reasons'])

    def test_missing_nonpositive_and_nonfinite(self):
        for bad in (None, '', 0, -1, float('nan'), float('inf')):
            with self.subTest(value=bad):
                self.assertEqual(rules.evaluate(100, bad, 100)['experimental_label'], 'unknown')

    def test_unknown_units(self):
        self.assertEqual(rules.evaluate(100, 65, 100, units='unverified')['experimental_label'], 'unknown')

    def test_population_not_inferred(self):
        result = rules.evaluate(100, 65, 100, female_population=False)
        self.assertEqual(result['experimental_label'], 'unknown')
        self.assertIn('population_protocol_not_validated', result['unknown_reasons'])

    def test_hard_hold_blocks_candidate(self):
        self.assertEqual(rules.evaluate(100, 65, 100, hard_holds=['identity'])['experimental_label'], 'unknown')

    def test_never_auto_approve_even_clear_candidate(self):
        result = rules.evaluate(100, 65, 100)
        self.assertIsNone(result['approved_label'])
        self.assertFalse(result['eligible_for_training'])
        self.assertEqual(result['label_status'], 'experimental_unreviewed')

    def test_overlapping_config_is_unknown(self):
        modified = copy.deepcopy(rules.RULES)
        modified['pear'] = modified['hourglass']
        with patch.object(rules, 'RULES', modified):
            result = rules.evaluate(100, 65, 100)
        self.assertEqual(result['experimental_label'], 'unknown')
        self.assertIn('ambiguous_multiple_rules', result['unknown_reasons'])

    def test_scale_free_ratios(self):
        # Both inputs in cm, equal proportions, different overall size.
        a, b = rules.evaluate(100, 65, 100), rules.evaluate(120, 78, 120)
        self.assertEqual(a['experimental_label'], b['experimental_label'])
        self.assertEqual(a['ratios'], b['ratios'])

    def test_bulk_labeling_disabled(self):
        spec = rules.specification()
        self.assertFalse(spec['enabled_for_bulk_labeling'])
        self.assertFalse(spec['scientifically_validated'])
        self.assertNotIn('shoulder_breadth', spec['required_measures'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
