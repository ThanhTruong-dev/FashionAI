"""Software checks only. Never fit/export a model or label a real product."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from app.schemas.recommendation import RecommendationRequest
from app.services.unified_recommendation import recommend, WEIGHTS
from training.recommendation_v1.pipeline import (
    FEATURES, ROOT, digest, features, metrics, pairwise_gradient, preflight, scoped, timestamp, train,
)
from unified_fixtures import mock_request


class RecommendationTrainingTests(unittest.TestCase):
    def fixture_manifest(self,base):
        # Clearly marked, temporary schema-validation fixture. The top-level
        # marker ensures this can NEVER pass the real training gate.
        file=base/'SOFTWARE_EVIDENCE_ONLY.txt'
        file.write_text('Code fixture only, no real reviewer, consent or relevance evidence.',encoding='utf-8')
        proof={'evidence_path':file.name,'evidence_sha256':digest(file)}
        data={'schema_version':1,'purpose':'human_recommendation_supervision','software_test_fixture':True,
              'protocol':dict(status='approved',approved_by='SOFTWARE_TEST_ONLY',approved_at='2026-01-01T00:00:00Z',rubric='CODE_FIXTURE',**proof),
              'product_snapshots':[dict(snapshot_id='snapshot',captured_at='2026-01-01T00:00:00Z',rights_confirmed=True,
                                       products=mock_request()['products'][:2],**proof)],'queries':[],'labels':[],
              'splits':{'train':['q1'],'validation':['q2'],'test':['q3']}}
        for i in (1,2,3):
            data['queries'].append(dict(query_id=f'q{i}',user_id=f'CODE_USER_{i}',occurred_at=f'2026-01-0{i+1}T00:00:00Z',
                snapshot_id='snapshot',candidate_keys=['sql_server:000','sql_server:001'],preferences={'colours':['Black']},consent_confirmed=True,**proof))
            for j,key in enumerate(('sql_server:000','sql_server:001')):
                data['labels'].append(dict(query_id=f'q{i}',product_key=key,relevance=j,origin='human_review',status='reviewed',
                                          reviewer_id='SOFTWARE_TEST_ONLY',reviewed_at='2026-01-05T00:00:00Z',**proof))
        return data

    def check_fixture(self,mutate):
        with tempfile.TemporaryDirectory(dir=ROOT/'validation') as tmp:
            base=Path(tmp)
            data=self.fixture_manifest(base)
            mutate(data)
            path=base/'manifest.json'
            path.write_text(json.dumps(data),encoding='utf-8')
            report,_=preflight(path)
            self.assertEqual(report['status'],'blocked')
            return report['errors']

    def test_user_and_time_leakage_blocked(self):
        def leak(data):
            data['queries'][1]['user_id']=data['queries'][0]['user_id']
            data['queries'][1]['occurred_at']=data['queries'][0]['occurred_at']
        errors=self.check_fixture(leak)
        self.assertIn('user_leakage_train_validation',errors)
        self.assertIn('time_leakage_train_validation',errors)

    def test_heuristic_judgment_rejected_even_with_reviewed_status(self):
        errors=self.check_fixture(lambda data:data['labels'][0].update(origin='heuristic'))
        self.assertTrue(any('Only reviewed human judgments' in e for e in errors))

    def test_unjudged_item_never_implicitly_becomes_negative(self):
        errors=self.check_fixture(lambda data:data['labels'].pop())
        self.assertIn('query_needs_complete_independent_differing_judgments_q3',errors)

    def test_changed_label_evidence_blocks(self):
        errors=self.check_fixture(lambda data:data['labels'][0].update(evidence_sha256='0'*64))
        self.assertTrue(any('Missing or changed evidence' in e for e in errors))

    def test_empty_template_blocks_without_training(self):
        report, _ = preflight(ROOT/'training/recommendation_v1/dataset.template.json')
        self.assertEqual(report['status'], 'blocked')
        self.assertEqual(report['reviewed_labels'], 0)
        self.assertFalse(report['training_performed'])

    def test_train_refuses_empty_template_before_creating_output(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'validation') as tmp:
            output = Path(tmp)/'never-created'
            with self.assertRaisesRegex(ValueError, 'Training blocked'):
                train(ROOT/'training/recommendation_v1/dataset.template.json', Path(tmp)/'missing-approval', output)
            self.assertFalse(output.exists())

    def test_software_fixture_and_heuristic_labels_not_trusted(self):
        data = json.loads((ROOT/'training/recommendation_v1/dataset.template.json').read_text(encoding='utf-8'))
        data.update(software_test_fixture=True, labels=[dict(query_id='no-query', product_key='fake',
                                                          relevance=3, origin='heuristic', status='reviewed')])
        with tempfile.TemporaryDirectory(dir=ROOT/'validation') as tmp:
            path=Path(tmp)/'manifest.json'
            path.write_text(json.dumps(data), encoding='utf-8')
            report, _=preflight(path)
        self.assertIn('not_a_real_supervision_dataset', report['errors'])
        self.assertEqual(report['reviewed_labels'], 0)

    def test_training_features_match_baseline_preference_points(self):
        payload = mock_request()
        payload['preferences'] = dict(product_types=['Dress'], colours=['Black'], patterns=['Solid'],
                                      keywords=['v-neck'], styles=['casual'], occasions=['daily'])
        request=RecommendationRequest.model_validate(payload)
        result=recommend(request)
        by_key={p['product_key']:p for p in result['items']}
        from training.recommendation_v1.pipeline import product_key
        for product in request.products:
            key=product_key(product)
            if key in by_key:
                points=float(features(product,request.preferences) @ np.asarray([WEIGHTS[k] for k in FEATURES]))
                self.assertEqual(points,by_key[key]['score_breakdown']['preference_points'])

    def test_metric_math_known_permutations_only(self):
        self.assertEqual(metrics([3,0,1],[0,2,1])['ndcg_at_10'],1.)
        self.assertLess(metrics([3,0,1],[1,2,0])['ndcg_at_10'],1.)
        self.assertEqual(metrics([0,0],[0,1])['recall_at_10'],0.)
        with self.assertRaises(ValueError):
            metrics([1,0],[0,0])

    def test_pairwise_gradient_finite_difference_no_optimizer_run(self):
        weights=np.asarray([.2,-.1])
        differences=np.asarray([[1.,-1.],[-1.,2.]])
        _,gradient=pairwise_gradient(weights,differences)
        for i in range(2):
            delta=np.eye(2)[i]*1e-5
            numerical=(pairwise_gradient(weights+delta,differences)[0]-pairwise_gradient(weights-delta,differences)[0])/2e-5
            self.assertAlmostEqual(gradient[i],numerical,places=6)

    def test_scope_and_timezone_required(self):
        with self.assertRaises(ValueError):
            scoped(ROOT.parent/'outside.json')
        with self.assertRaises(ValueError):
            timestamp('2026-11-01T12:00:00')


if __name__ == '__main__':
    unittest.main()
