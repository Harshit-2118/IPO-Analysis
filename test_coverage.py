"""Explicit register denominator, alias reconciliation and immutable research cohorts."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
import pandas as pd
from ipo_platform.coverage import ROOT,FOLDER,load_coverage,evaluate_coverage,legacy_provenance
from ipo_platform.extract_notice import category_counts,opening_date,subscription_summary


class CoverageTests(unittest.TestCase):
    def test_every_official_register_row_has_a_decision(self):
        data,manifest,census=load_coverage()
        self.assertEqual(len(census),206);self.assertEqual(len(data),79)
        self.assertEqual(sum(r['status'].startswith('reviewed_') for r in census),105)
        self.assertEqual(sum(r['classification']=='NSE Main Board IPO' and bool(r['listing_date']) for r in census),110)
        self.assertEqual(sum(r['status']=='excluded_source_or_reconciliation' for r in census),5)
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
        self.assertEqual(report['metrics'][1]['intervals'][1]['n'],105)
        self.assertEqual(report['metrics'][1]['intervals'][1]['covered'],93)

    def test_recovered_scans_and_historical_isin_are_explicit(self):
        data,_,census=load_coverage()
        row=data.loc[data.symbol.eq('CORDELIA')].iloc[0]
        self.assertEqual(row.ISIN,'INE0LZF01013')
        mapping=next(r for r in census if r.get('canonical_symbol')=='CORDELIA')
        self.assertEqual(mapping['current_isin'],'INE0LZF01039')
        reviews=json.loads((FOLDER/'source_reviews.json').read_text(encoding='utf-8'))
        htel=next(r for r in reviews['accepted'] if r['symbol']=='HTEL')
        self.assertTrue(htel['source_member'].endswith('.pdf'))
        self.assertEqual(len(htel['source_member_sha256']),64)
        self.assertEqual(len(reviews['unresolved']),5)

    def test_original_coverage_rows_remain_byte_for_byte_intact(self):
        for name,lines,expected in [('features.csv',73,'0aa8cd7b80918de14297ddfa0f90bdf3e8e33ac8dc4593006a5060a3ac6a55d9'),
                                    ('outcomes.csv',73,'2ee962ebb4eaf1dd9d95c78d55f22662c95849616707e51b56f09ac9fd50664c'),
                                    ('subscription_counts.csv',461,'9ad292737faa0998f5c04e0f2282fdd6fce28ceb76e03469c14eee8844ba0c1a')]:
            original=b''.join((FOLDER/name).read_bytes().splitlines(keepends=True)[:lines])
            self.assertEqual(hashlib.sha256(original).hexdigest(),expected)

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

    def test_opening_date_orders_and_repeated_equivalent_dates(self):
        value=opening_date('BID/OFFER OPENED ON WEDNESDAY, 21 OCTOBER, 2026. BID/OFFER OPENED ON: OCTOBER 21, 2026')
        self.assertEqual(value.isoformat(),'2026-10-21')
        with self.assertRaisesRegex(ValueError,'ambiguous'):
            opening_date('BID/ISSUE OPENED ON: JULY 30, 2026. BID/ISSUE OPENED ON: 31 JULY, 2026')
        with self.assertRaises(ValueError):opening_date('ANCHOR INVESTOR BID/OFFER PERIOD OPENED AND CLOSED ON: JULY 29, 2026')

    def test_enclosing_layout_does_not_hide_one_reconciled_summary(self):
        rows=[['Category','Equity shares applied','Shares reserved as per Prospectus','Times subscribed'],
              ['QIB','200','100','2'],['Non Institutional','100','100','1'],['Retail','100','100','1'],['Total','400','300','1.33']]
        enclosure=[['Category and shares reserved subscribed'],['unstructured layout text']]
        result=subscription_summary([(1,(0,0,10,10),enclosure),(1,(1,1,5,5),rows)],'FIXTURE')
        self.assertEqual(result[1],(1,1,5,5));self.assertEqual(result[3][2]['applied_shares'],400)
        with self.assertRaisesRegex(ValueError,'found 2'):
            subscription_summary([(1,(0,0,5,5),rows),(2,(0,0,5,5),rows)],'FIXTURE')
        broken=[*rows[:-1],['Total','401','300','1.34']]
        with self.assertRaisesRegex(ValueError,'found 0'):
            subscription_summary([(1,(0,0,5,5),broken)],'FIXTURE')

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
