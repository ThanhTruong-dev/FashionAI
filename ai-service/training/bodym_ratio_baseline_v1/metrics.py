"""Original-scale regression metrics and finite-sample split-conformal intervals."""
import math
import numpy as np

TARGETS = ('waist_hip', 'chest_hip')


def regression_metrics(actual, predicted):
    actual, predicted = np.asarray(actual, dtype=np.float64), np.asarray(predicted, dtype=np.float64)
    if actual.shape != predicted.shape or actual.ndim != 2 or actual.shape[1] != 2 or len(actual) == 0:
        raise ValueError('Expected nonempty matching Nx2 ratios')
    if not np.isfinite(actual).all() or not np.isfinite(predicted).all():
        raise ValueError('Nonfinite prediction or target; stop')
    error = predicted - actual
    result = {'subject_count': len(actual), 'bias_definition': 'prediction minus source target', 'scale': 'original ratios'}
    for i, name in enumerate(TARGETS):
        e = error[:, i]
        result[name] = {'MAE': float(np.abs(e).mean()), 'RMSE': float(np.sqrt(np.mean(e**2))),
                        'bias': float(e.mean()), 'P90_absolute_error': float(np.quantile(np.abs(e), .9))}
    result['mean_MAE'] = float(np.abs(error).mean())
    return result


def conformal_thresholds(actual, predicted, alpha=.1):
    errors = np.abs(np.asarray(predicted, dtype=np.float64) - np.asarray(actual, dtype=np.float64))
    if errors.ndim != 2 or errors.shape[1] != 2 or not len(errors) or not np.isfinite(errors).all():
        raise ValueError('Expected finite calibration Nx2 errors')
    if not 0 < alpha < 1:
        raise ValueError('Invalid alpha')
    rank = math.ceil((len(errors) + 1) * (1 - alpha))
    if rank > len(errors):
        raise ValueError('Insufficient calibration sample for finite requested interval')
    return {'alpha': alpha, 'nominal_marginal_coverage': 1-alpha, 'n': len(errors), 'order_statistic_rank_1_based': rank,
            'absolute_error_quantiles': np.sort(errors, axis=0)[rank-1].tolist(),
            'scope': 'separate marginal intervals, not simultaneous 90% coverage of both targets'}


def interval_audit(actual, predicted, thresholds):
    actual, predicted = np.asarray(actual), np.asarray(predicted)
    regression_metrics(actual, predicted)  # validate shape and finite values
    q = np.asarray(thresholds['absolute_error_quantiles'])
    lower, upper = np.maximum(0., predicted - q), predicted + q
    covered = (actual >= lower) & (actual <= upper)
    result = {'subject_count': len(actual), 'joint_both_coverage_descriptive_only': float(covered.all(axis=1).mean())}
    for i, name in enumerate(TARGETS):
        n, k = len(actual), int(covered[:, i].sum())
        p, z = k/n, 1.959963984540054
        center = (p + z*z/(2*n)) / (1+z*z/n)
        half = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1+z*z/n)
        result[name] = {'covered': k, 'total': n, 'coverage': p,
                        'coverage_Wilson95': [center-half, center+half],
                        'mean_interval_width': float((upper[:, i]-lower[:, i]).mean()),
                        'half_width_q': float(q[i])}
    return result, lower, upper, covered
