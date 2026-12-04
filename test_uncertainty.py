"""Temporal isolation, exact finite-sample ranks and portable calibrated inference."""
from copy import deepcopy
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from ipo_platform.uncertainty import conformal_radius, calibration_scores, intervals, interval_metrics
from ipo_platform.inference import load_model, predict
from ipo_platform.contracts import fingerprint
from ipo_platform.calibrated_model import run, validate_outcomes
from ipo_platform.cli import handler, ROOT
from ipo_platform.verified_data import load_extension, FOLDER
from ipo_platform.extract_notice import category_counts
from test_platform import snapshot
from ipo_platform.ledger import Ledger


class ConformalTests(unittest.TestCase):
    def test_exact_rank_and_insufficient_sample(self):
        self.assertEqual(conformal_radius(list(range(9)),.9)['rank'],9)
        self.assertEqual(conformal_radius(list(range(9)),.9)['radius_pp'],8)
        self.assertIsNone(conformal_radius(list(range(8)),.9)['radius_pp'])
        self.assertEqual(conformal_radius([5]*39,.8)['rank'],32)
        self.assertEqual(conformal_radius([5]*39,.9)['rank'],36)

    def test_invalid_scores_and_levels(self):
        for scores in [[],[-1],[float('nan')],[float('inf')],[True]]:
            with self.subTest(scores=scores),self.assertRaises(ValueError):conformal_radius(scores,.9)
        for level in [0,1,True,float('nan'),'.9']:
            with self.subTest(level=level),self.assertRaises(ValueError):conformal_radius([1],level)

    def test_calibration_identity_and_strict_availability(self):
        row={'id':'a','prediction_pp':1,'actual_pp':4,'label_available_at':'2025-12-01T00:00:00Z'}
        self.assertEqual(calibration_scores([row],'2026-01-01T00:00:00Z',set()),[3])
        for rows,cutoff,fit in [([row,row],'2026-01-01T00:00:00Z',set()),([row],'2026-01-01T00:00:00Z',{'a'}),([row],row['label_available_at'],set())]:
            with self.assertRaises(ValueError):calibration_scores(rows,cutoff,fit)

    def test_boundary_coverage_width_and_miss_penalty(self):
        result=interval_metrics([-2,0,3],[0,0,0],2,.8)
        self.assertEqual(result['covered'],2)
        self.assertEqual(result['mean_width_pp'],4)
        self.assertAlmostEqual(result['interval_score_pp'],(4+4+14)/3)
        self.assertIsNone(intervals(1,[conformal_radius([1],.9)])[0]['lower_pp'])


class VerifiedModelTests(unittest.TestCase):
    def test_frozen_build_preserves_hash_under_fit_roundoff(self):
        from sklearn.linear_model import Ridge
        original=Ridge.fit
        def roundoff(estimator,*args,**kwargs):
            result=original(estimator,*args,**kwargs)
            estimator.coef_=estimator.coef_+1e-12
            return result
        with patch.object(Ridge,'fit',roundoff):
            reproduced,_,_=run(frozen=self.model)
        self.assertEqual(reproduced,self.model)

    def test_frozen_build_rejects_material_fit_drift(self):
        from sklearn.linear_model import Ridge
        original=Ridge.fit
        def changed(estimator,*args,**kwargs):
            result=original(estimator,*args,**kwargs)
            estimator.coef_=estimator.coef_+1e-3
            return result
        with patch.object(Ridge,'fit',changed),self.assertRaisesRegex(ValueError,'Fresh fit differs'):
            run(frozen=self.model)

    @classmethod
    def setUpClass(cls):
        cls.model=load_model(ROOT/'platform_data/verified_model.json')
        cls.cases=json.loads((ROOT/'platform_data/verified_parity_cases.json').read_text(encoding='utf-8'))

    def test_canonical_cohort_and_partitions(self):
        data,manifest=load_extension()
        self.assertEqual(len(data),62)
        self.assertEqual(manifest['excluded']+manifest['accepted']+manifest['identity_exclusions'],100)
        self.assertEqual(data['Listing Date'].dt.year.value_counts().to_dict(),{2025:39,2024:23})
        report=json.loads((ROOT/'docs/uncertainty/report.json').read_text(encoding='utf-8'))
        self.assertFalse(set(report['fit_ids'])&set(report['calibration_ids']))
        self.assertFalse((set(report['fit_ids'])|set(report['calibration_ids']))&set(report['test_ids']))

    def test_test_labels_cannot_change_fit_or_calibration(self):
        model,report,_=run()
        def changed(*args,**kwargs):
            result=validate_outcomes(*args,**kwargs).copy()
            result['Listing_Gain_Pct']+=1000
            return result
        with patch('ipo_platform.calibrated_model.validate_outcomes',side_effect=changed):
            alternate,alternate_report,_=run()
        self.assertEqual(model,alternate)
        self.assertNotEqual(report['point_metrics'],alternate_report['point_metrics'])

    def test_calibration_bound_to_fitted_parameters(self):
        model=deepcopy(self.model);model['intercept']+=1
        model['artifact_hash']=fingerprint({k:v for k,v in model.items() if k!='artifact_hash'})
        with tempfile.TemporaryDirectory() as directory:
            file=Path(directory)/'model.json';file.write_text(json.dumps(model),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'Calibration'):load_model(file)

    def test_points_and_bounds_reproduce_report(self):
        for case in self.cases:
            for band in case['intervals']:
                result=predict(self.model,case['features'],0,level=band['level'])
                self.assertAlmostEqual(result['prediction_pp'],case['expected'],places=8)
                self.assertEqual(result['interval'],band)

    def test_complete_inputs_level_and_asof_gates(self):
        case=self.cases[0];features=case['features']
        with self.assertRaises(ValueError):predict(self.model,{**features,'Total_Subscription':None},0)
        with self.assertRaises(ValueError):predict(self.model,features,0,level=.95)
        with self.assertRaises(ValueError):predict(self.model,features,0,asof=self.model['calibrated_until'])
        self.assertIn('Issue_Price',predict(self.model,{**features,'Issue_Price':1e8},0)['outside_source_range'])

    def test_api_points_bounds_and_all_reviewed_records(self):
        server=ThreadingHTTPServer(('127.0.0.1',0),handler(ROOT/'web',ROOT/'platform_data/verified_model.json'))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            connection=HTTPConnection('127.0.0.1',server.server_port)
            connection.request('POST','/api/predict',json.dumps({'features':self.cases[0]['features'],'level':.8}),{'Content-Type':'application/json'})
            response=connection.getresponse();self.assertEqual(response.status,200)
            result=json.loads(response.read());self.assertEqual(result['interval']['level'],.8)
            self.assertAlmostEqual(result['prediction_pp'],self.cases[0]['expected'],places=8)
            connection.request('GET','/api/ipos?cohort=verified');response=connection.getresponse()
            self.assertEqual(json.loads(response.read())['count'],153)
            connection.close()
        finally:server.shutdown();server.server_close();thread.join()

    def test_ledger_rejects_future_calibration(self):
        source=snapshot();model={**self.model,'calibrated_until':source['listing_at']}
        with tempfile.TemporaryDirectory() as folder:
            ledger=Ledger(Path(folder)/'ledger.sqlite')
            try:
                with self.assertRaisesRegex(ValueError,'Calibration outcomes'):ledger.forecast(source,1,model,experimental=True)
            finally:ledger.close()


class SourceParserTests(unittest.TestCase):
    def rows(self):
        return [['Category','Equity shares applied','Equity Shares available for allocation (as per Prospectus)','Times subscribed'],
                ['Qualified institutional buyers','20','10','2'],['Non institutional','30','10','3'],['Retail','40','10','4'],['Total','90','30','3']]

    def test_original_prospectus_denominator_header(self):
        rows,parts,total=category_counts(self.rows(),2,'EXAMPLE')
        self.assertEqual(total['reserved_shares'],30);self.assertEqual(len(parts),3)

    def test_derive_only_absent_grand_applied_count(self):
        rows=self.rows();rows[-1][1]='-';rows[-1][-1]='-'
        _,_,total=category_counts(rows,2,'EXAMPLE')
        self.assertEqual(total['applied_shares'],90);self.assertIsNone(total['reported_times'])
        self.assertIn('derived',total['origin'])

    def test_inconsistent_source_counts_rejected(self):
        rows=self.rows();rows[-1][1]='91'
        with self.assertRaises(ValueError):category_counts(rows,2,'EXAMPLE')


if __name__=='__main__':unittest.main()
