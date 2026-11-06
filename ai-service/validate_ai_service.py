"""Run all tests under tests/, record actual counts, never train project models.

Existing tests may use temporary synthetic code fixtures/temporary optimizer
checks. Such fixtures are deleted and never count as project training/evaluation.
Real HTTP integration is run separately by the two documented HTTP scripts.
"""
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import unittest
from uuid import uuid4

ROOT=Path(__file__).resolve().parent


def main():
    folder=ROOT/'validation/full_ai_tests'/f'{datetime.now(timezone.utc):%Y%m%dT%H%M%S}_{uuid4().hex[:8]}'
    folder.mkdir(parents=True,exist_ok=False)
    sys.path.insert(0,str(ROOT/'tests'))
    with (folder/'unittest.log').open('w',encoding='utf-8') as stream:
        suite=unittest.defaultTestLoader.discover(str(ROOT/'tests'),pattern='test_*.py')
        result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    summary=dict(tests_run=result.testsRun,failures=len(result.failures),errors=len(result.errors),
                 skipped=[{'test':str(test),'reason':reason} for test,reason in result.skipped],
                 successful=result.wasSuccessful(),
                 failed_tests=[{'test':str(test),'traceback':trace} for test,trace in result.failures+result.errors],
                 temporary_software_fixtures_are_not_model_quality_evidence=True,
                 project_training_performed=False)
    (folder/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True)
    print('RESULT:',folder,flush=True)
    return 0 if result.wasSuccessful() else 1


if __name__=='__main__':
    raise SystemExit(main())
