"""Run inference/API regressions only: no training, model export or dataset edits."""
import json
import logging
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'artifacts/local-test/recommendation-final'
OUTPUT.mkdir(parents=True, exist_ok=True)
sys.path[:0] = [str(ROOT / 'ai-service'), str(ROOT / 'ai-service/tests')]
os.environ['FEATURE_RECOMMENDATION_ML'] = 'false'
logging.basicConfig(filename=OUTPUT / 'expected-error-paths.log', encoding='utf-8', level=logging.WARNING)
modules = [
    'test_recommendation_attribute_contract', 'test_recommendation', 'test_product_sources',
    'test_unified_recommendation', 'test_recommendation_ml_integration', 'test_recommendation_diversity',
    'test_analyze_recommend_api', 'test_api', 'test_body_measurements_classification',
    'test_vision_api', 'test_vision_runtime_validation', 'test_virtual_tryon',
    'test_ai_stylist', 'test_ai_stylist_v2',
]
suite = unittest.defaultTestLoader.loadTestsFromNames(modules)
with (OUTPUT / 'regression.log').open('w', encoding='utf-8') as stream:
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
summary = {'modules': modules, 'tests': result.testsRun, 'failures': len(result.failures),
           'errors': len(result.errors), 'skipped': len(result.skipped), 'pass': result.wasSuccessful()}
(OUTPUT / 'regression-summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
print(json.dumps(summary, indent=2))
sys.exit(not result.wasSuccessful())
