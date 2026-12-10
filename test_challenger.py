"""Source integrity, exact historical price joins and chronological label isolation."""
import hashlib
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
import zipfile
import numpy as np
import pandas as pd
from ipo_platform.challenger import experiment,select,ROOT
from ipo_platform.verified_data import load_training,load_extension
from ipo_platform.coverage import load_coverage
from verify_2026_sources import EVIDENCE,extract_price
from evaluate_2026 import validate_outcomes
from predictive_analysis import TARGET


class ChallengerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        original,_=load_extension();additional,_=load_training()
        cls.history=pd.concat([original,additional],ignore_index=True)
        frozen=validate_outcomes(pd.read_csv(EVIDENCE/'features.csv'),pd.read_csv(EVIDENCE/'outcomes.csv'),json.loads((EVIDENCE/'price_sources.json').read_text()))
        coverage,_,_=load_coverage()
        cls.evaluation=pd.concat([frozen,coverage],ignore_index=True)
        from ipo_platform.definition_review import eligible_phases
        cls.history,cls.evaluation,cls.definition_audit=eligible_phases(cls.history,cls.evaluation)
        cls.model,cls.report=experiment(cls.history,cls.evaluation)

    def test_new_cohort_is_fully_accounted_for(self):
        data,manifest=load_training()
        self.assertEqual(manifest['candidate_n'],313)
        self.assertEqual(len(data),91)
        self.assertEqual(manifest['year_counts'],{'2023':34,'2024':25,'2025':32})
        self.assertEqual(self.model['training_n'],81)
        self.assertEqual(self.model['calibration_n'],65)
        self.assertEqual(len(self.evaluation),95)
        self.assertFalse(manifest['universe_complete'])

    def test_definition_concerns_are_excluded_from_every_challenger_phase(self):
        self.assertEqual(self.definition_audit['flagged_n'],17)
        self.assertEqual(self.definition_audit['historical_excluded_n'],7)
        self.assertEqual(self.definition_audit['evaluation_excluded_n'],10)
        flagged={r['isin'] for r in self.definition_audit['flags']}
        self.assertTrue(set(self.history.ISIN).isdisjoint(flagged))
        self.assertTrue(set(self.evaluation.ISIN).isdisjoint(flagged))

    def test_2026_labels_cannot_change_selection_weights_or_intervals(self):
        changed=self.evaluation.copy();changed[TARGET]=10000-changed[TARGET]*7
        model,report=experiment(self.history,changed)
        self.assertEqual(model,self.model)
        self.assertEqual(report['selection'],self.report['selection'])
        self.assertEqual([r['prediction_pp'] for r in report['predictions']],[r['prediction_pp'] for r in self.report['predictions']])
        self.assertNotEqual(report['point'],self.report['point'])

    def test_2025_labels_only_affect_calibration(self):
        changed=self.history.copy();mask=changed['Listing Date'].dt.year.eq(2025)
        changed.loc[mask,TARGET]+=1000
        model,report=experiment(changed,self.evaluation)
        for key in ['training_fingerprint','coefficients','intercept','mean','scale','selected_model']:
            self.assertEqual(model[key],self.model[key])
        self.assertEqual(report['selection'],self.report['selection'])
        self.assertNotEqual(model['calibration'],self.model['calibration'])

    def test_quarters_use_only_available_training_labels(self):
        selection=self.report['selection']
        self.assertEqual(selection['scored_folds'],3)
        self.assertEqual(selection['selected'],'huber')
        for fold in selection['folds']:
            self.assertLess(pd.Timestamp(fold['last_training_label']),pd.Timestamp(fold['cutoff_utc']))
            self.assertGreaterEqual(fold['train_n'],30)
            self.assertGreaterEqual(fold['validation_n'],5)
        sparse=self.history.loc[self.history['Listing Date'].dt.year.eq(2024)]
        self.assertEqual(select(sparse)['status'],'insufficient_folds_fixed_fallback')
        self.assertEqual(select(sparse)['selected'],'ridge_10')

    def test_future_calibration_or_duplicate_identity_is_rejected(self):
        changed=self.history.copy()
        changed.loc[changed['Listing Date'].dt.year.eq(2025),'label_available_at']=pd.Timestamp('2027-01-01',tz='UTC')
        with self.assertRaisesRegex(ValueError,'Calibration crosses'):experiment(changed,self.evaluation)
        duplicate=pd.concat([self.history,self.history.iloc[:1]],ignore_index=True)
        with self.assertRaisesRegex(ValueError,'Overlapping'):experiment(duplicate,self.evaluation)

    def test_changed_review_receipt_is_rejected(self):
        source=ROOT/'data/verified_training'
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)
            for file in source.iterdir():shutil.copyfile(file,target/file.name)
            (target/'review.json').write_text('{}',encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'snapshot changed'):load_training(target)


class HistoricalPriceTests(unittest.TestCase):
    def test_definition_gate_and_independently_classified_offer_wording(self):
        from ipo_platform.extract_notice import initial_offer,validate_gross_definition
        validate_gross_definition('Valid bids are required. Summary before technical rejections:')
        with self.assertRaisesRegex(ValueError,'ambiguous'):
            validate_gross_definition('Summary prior to rejections considering only valid bids')
        with self.assertRaisesRegex(ValueError,'not established'):
            validate_gross_definition('Final accepted subscriptions after rejections')
        text='PUBLIC OFFERING OF UP TO 1,250,000 EQUITY SHARES'
        with self.assertRaisesRegex(ValueError,'Initial-offer'):initial_offer(text)
        self.assertEqual(initial_offer(text,True).start(),0)
        with self.assertRaises(ValueError):initial_offer('PUBLIC OFFERING OF DEBT SECURITIES',True)

    def archive(self,**updates):
        rows=[{'ISIN':'INE123456789','SYMBOL':'FIXTURE','SERIES':'EQ','PREVCLOSE':100,'OPEN':110,'CLOSE':115,'TIMESTAMP':'30-NOV-2023',**updates}]
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,'w') as z:z.writestr('official.csv',pd.DataFrame(rows).to_csv(index=False))
        return stream.getvalue()

    def test_old_schema_reconciles_issue_price_and_trade_date(self):
        row={'symbol':'FIXTURE','ISIN':'INE123456789','Listing Date':'2023-11-30','Issue_Price':100}
        price=extract_price(self.archive(),row)
        self.assertEqual(price['listing_close'],115)
        for updates,message in [({'TIMESTAMP':'29-NOV-2023'},'Wrong trading date'),({'PREVCLOSE':99},'reference price mismatch'),
                                ({'ISIN':'OTHER'},'Missing or ambiguous'),({'SERIES':'SM'},'Missing or ambiguous'),
                                ({'CLOSE':np.nan},'Invalid official listing price')]:
            with self.subTest(updates=updates):
                with self.assertRaisesRegex(ValueError,message):extract_price(self.archive(**updates),row)


if __name__=='__main__':unittest.main()
