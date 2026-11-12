"""Check metrics, conformal rank and stage freezing before expensive training."""
import unittest
import numpy as np
import torch
from torch import nn
from data import read_rows
from metrics import regression_metrics, conformal_thresholds, interval_audit
from model import build_regressor
from train import HERE, PREFLIGHT, configure_stage, training_mode, original_ratios, read


class TrainingChecks(unittest.TestCase):
    def test_original_scale_metric_definition(self):
        actual = [[1., 1.], [1., 1.]]
        predicted = [[.8, 1.1], [1.4, .7]]
        m = regression_metrics(actual, predicted)
        self.assertAlmostEqual(m['waist_hip']['MAE'], .3)
        self.assertAlmostEqual(m['waist_hip']['RMSE'], np.sqrt(.1))
        self.assertAlmostEqual(m['waist_hip']['bias'], .1)
        self.assertAlmostEqual(m['waist_hip']['P90_absolute_error'], .38)
        self.assertAlmostEqual(m['chest_hip']['MAE'], .2)
        self.assertAlmostEqual(m['mean_MAE'], .25)
        with self.assertRaises(ValueError):
            regression_metrics([[1., 1.]], [[float('nan'), 1.]])

    def test_inverse_scaling_to_ratio(self):
        scaler = {'mean':[np.log(.8),np.log(1.1)],'std':[.1,.2]}
        np.testing.assert_allclose(original_ratios([[0.,0.]],scaler),[[.8,1.1]])
        np.testing.assert_allclose(original_ratios([[1.,-1.]],scaler),[[.8*np.exp(.1),1.1*np.exp(-.2)]])

    def test_conformal_finite_sample_rank_and_independent_audit(self):
        actual = np.ones((87,2))
        residuals = np.arange(1,88)[:,None] * np.array([[.001,.002]])
        thresholds = conformal_thresholds(actual,actual+residuals,.1)
        self.assertEqual(thresholds['order_statistic_rank_1_based'],80)
        np.testing.assert_allclose(thresholds['absolute_error_quantiles'],[.080,.160])
        audit, lower, upper, covered = interval_audit([[1.,1.],[1.,1.]],[[1.,1.],[1.2,1.3]],thresholds)
        self.assertEqual(audit['waist_hip']['covered'],1)
        self.assertEqual(audit['chest_hip']['coverage'],.5)
        self.assertEqual(audit['joint_both_coverage_descriptive_only'],.5)
        with self.assertRaises(ValueError):
            conformal_thresholds([[1.,1.]],[[1.,1.]],.01)

    def test_freezing_and_batchnorm_policy(self):
        config = read(HERE/'train_config_v1.json')
        model = build_regressor()
        configure_stage(model,'head',config)
        self.assertFalse(any(p.requires_grad for p in model.features.parameters()))
        self.assertTrue(all(p.requires_grad for p in model.classifier.parameters()))
        configure_stage(model,'partial_backbone',config)
        self.assertFalse(any(p.requires_grad for p in model.features[:8].parameters()))
        self.assertTrue(all(p.requires_grad for p in model.features[8:].parameters()))
        training_mode(model)
        self.assertTrue(model.classifier.training)
        self.assertTrue(all(not m.training for m in model.modules() if isinstance(m,nn.modules.batchnorm._BatchNorm)))

    def test_locked_counts_and_calibration_subsplit(self):
        import random
        config = read(HERE/'train_config_v1.json')
        self.assertEqual(config['max_epochs'],30)
        self.assertEqual(config['model_input_fields'],['image'])
        rows = read_rows(PREFLIGHT/'baseline_manifest.jsonl')
        keys = sorted(r['subject_key'] for r in rows if r['split_role']=='calibration')
        random.Random(config['calibration_seed']).shuffle(keys)
        fit,audit = keys[:87],keys[87:]
        self.assertEqual((len(fit),len(audit)),(87,88))
        self.assertFalse(set(fit)&set(audit))
        self.assertTrue(all(r['source_split']=='train' for r in rows))


if __name__=='__main__':
    torch.set_num_threads(4)
    unittest.main(verbosity=2)
