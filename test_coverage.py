"""Explicit register denominator, alias reconciliation and immutable research cohorts."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
import pandas as pd
from ipo_platform.coverage import ROOT,FOLDER,load_coverage,evaluate_coverage,legacy_provenance
from ipo_platform.extract_notice import category_counts


class CoverageTests(unittest.TestCase):
    def test_every_official_register_row_has_a_decision(self):
        data,manifest,census=load_coverage()
        self.assertEqual(len(census),206);self.assertEqual(len(data),65)
        self.assertEqual(sum(r['status'].startswith('reviewed_') for r in census),91)
        self.assertEqual(sum(r['classification']=='NSE Main Board IPO' and bool(r['listing_date']) for r in census),110)
        self.assertEqual(sum(r['status']=='excluded_source_or_reconciliation' for r in census),19)
        self.assertFalse(manifest['universe_complete'])

    def test_symbol_alias_resolves_by_identity_without_duplicate_ipo(self):
        data,_,census=load_coverage()
        alias=next(r for r in census if r['register_symbol']=='AMIRCHAND')
        self.assertEqual(alias['canonical_symbol'],'AEROPLANE');self.assertEqual(alias['status'],'reviewed_frozen_26')
        leap=next(r for r in census if r['register_symbol']=='LEAP')
        self.assertEqual(leap['canonical_symbol'],'LEAPIND')
        self.assertIn(leap['isin'],set(data.ISIN))
        self.assertFalse(data.ISIN.duplicated().any())

    def test_missing_months_are_filled_without_changing_fit_or_calibration(self):
        path=ROOT/'platform_data/verified_model.json';before=hashlib.sha256(path.read_bytes()).hexdigest()
        report=evaluate_coverage()
        self.assertEqual(report['coverage_months'],12)
        self.assertTrue(all(m['reviewed_n']>0 for m in report['monthly']))
        self.assertEqual(before,hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual(report['metrics'][1]['intervals'][1]['n'],91)
        self.assertEqual(report['metrics'][1]['intervals'][1]['covered'],79)

    def test_changed_evidence_fails_before_analysis(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)
            for source in FOLDER.iterdir():shutil.copyfile(source,target/source.name)
            with (target/'features.csv').open('a',encoding='utf-8') as stream:stream.write('\nchanged')
            with self.assertRaisesRegex(ValueError,'evidence changed'):load_coverage(target)

    def test_legacy_raw_hashes_are_bound_without_fabricating_provider(self):
        rows=legacy_provenance()
        self.assertEqual(len(rows),747)
        self.assertTrue(all(r['original_provider_status']=='unverified_original_export' for r in rows))
        self.assertTrue(all(len(r['raw_sha256'])==64 for r in rows))
        self.assertTrue(any(r['primary_comparison_available'] for r in rows))
        self.assertFalse(any(r['definitions_equivalent'] for r in rows))

    def test_qib_named_anchor_is_distinct_from_excluding_anchor(self):
        rows=[['Category','Equity shares applied','Shares reserved as per Prospectus','Times subscribed'],
              ['Qualified Institutional Bidders (excluding Anchor)','200','100','2'],
              ['Qualified Institutional Bidders - Anchor','100','100','1'],
              ['Retail','100','100','1'],['Total','400','300','1.33']]
        counts,_,_=category_counts(rows,1,'FIXTURE')
        self.assertEqual([r['role'] for r in counts],['qib','anchor','retail','total'])

    def test_qualified_anchor_rows_reconcile_after_rendered_review(self):
        counts=pd.read_csv(FOLDER/'subscription_counts.csv')
        for symbol in ['DEEPA','SUNSHINE','TECHNOCRAF','RAMBHAJO']:
            subset=counts.loc[counts.symbol.eq(symbol)]
            self.assertEqual(subset.role.eq('anchor').sum(),1)
            self.assertEqual(subset.role.eq('qib').sum(),1)


if __name__=='__main__':unittest.main()
