"""Publication receipts, frozen inference, manual review and missingness controls."""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from ipo_platform.contracts import CONTRACT, FEATURES, fingerprint, validate_snapshot
from ipo_platform.inference import load_model
from ipo_platform.prospective import (ROOT,REPOSITORY,RELEASE,discover,collect,prepare_forecast,
    verify_forecast_publication,published_asset,summarize,monitor,same_computation,feed_bytes,official_bytes)


def fixture():
    protocol=json.loads((ROOT/'docs/prospective/PROTOCOL.json').read_text(encoding='utf-8'))
    model=load_model(ROOT/'platform_data/verified_model.json')
    now=datetime(2027,1,10,10,tzinfo=timezone.utc)
    observed='2027-01-09T10:00:00+00:00';source=b'%PDF-test-fixture-only';digest=hashlib.sha256(source).hexdigest()
    url='https://nsearchives.nseindia.in/corporate/test-only.pdf'
    snapshot={'contract':CONTRACT,'isin':'INE000A01010','symbol':'STUDY','revision':1,
              'opening_at':'2027-01-01T00:00:00+05:30','listing_at':'2027-01-12T00:00:00+05:30',
              'features':{name:{'value':100,'unit':'INR' if name=='Issue_Price' else 'INR_crore' if name=='Issue_Amount_Cr' else 'multiple',
                  'source_url':url,'source_sha256':digest,'source_page':1,'published_at':observed,'observed_at':observed,
                  'review_status':'reviewed','timing_evidence':'contemporaneous_capture'} for name in FEATURES}}
    review={'reviewer':'fixture-reviewer','note':'Test fixture manual review, never a real forecast','reviewed_at':'2027-01-09T11:00:00+00:00'}
    capture={'kind':'source_capture','repository':REPOSITORY,'observed_at':observed,
             'candidates':[{'candidate_key':'STUDY:2027-01-01','decision':'pending_review','classification':'confirmed_NSE_mainboard_IPO','listing_date':'2027-01-12'}],
             'captures':[{'candidate_key':'STUDY:2027-01-01','source_url':url,'source_sha256':digest,'observed_at':observed,'file':'notices/test.pdf'}]}
    capture['manifest_hash']=fingerprint(capture)
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w') as archive:
        archive.writestr('capture.json',json.dumps(capture));archive.writestr('notices/test.pdf',source)
    content=buffer.getvalue()
    receipt={'asset_id':123,'created_at':'2027-01-09T12:00:00+00:00','digest':'sha256:'+hashlib.sha256(content).hexdigest(),
             'url':'https://github.com/'+REPOSITORY+'/releases/download/'+RELEASE+'/fixture.zip','release_tag':RELEASE,'repository':REPOSITORY}
    return {'snapshot':snapshot,'manual_review':review},model,protocol,content,receipt,now


class ProspectiveTests(unittest.TestCase):
    def test_publication_reproduction_only_tolerates_numeric_roundoff(self):
        expected={'score':1.0,'hash':'exact','count':1}
        self.assertTrue(same_computation(expected,{**expected,'score':1.0+1e-10}))
        for change in [{'score':1.01},{'score':float('nan')},{'score':True},{'hash':'changed'},{'count':True}]:
            self.assertFalse(same_computation(expected,{**expected,**change}))

    def test_manual_review_produces_frozen_hypothetical_bundle_only(self):
        reviewed,model,protocol,content,receipt,now=fixture()
        bundle=prepare_forecast(reviewed,model,protocol,content,receipt,now=now)
        self.assertEqual(bundle['kind'],'prospective_forecast_pending_publication')
        self.assertEqual(len(bundle['prediction']['intervals']),2)
        self.assertEqual(bundle['baselines']['zero_listing_gain'],0)
        self.assertNotIn('asof',reviewed['snapshot'])

    def test_unreviewed_historical_or_unbound_features_rejected(self):
        for change in ['review','historical','source','observed']:
            reviewed,model,protocol,content,receipt,now=fixture()
            if change=='review':reviewed['manual_review']['note']=''
            elif change=='historical':reviewed['snapshot']['features'][FEATURES[0]]['timing_evidence']='archive_metadata'
            elif change=='source':reviewed['snapshot']['features'][FEATURES[0]]['source_sha256']='b'*64
            else:reviewed['manual_review']['reviewed_at']='2027-01-08T00:00:00+00:00'
            with self.subTest(change=change),self.assertRaises(ValueError):prepare_forecast(reviewed,model,protocol,content,receipt,now=now)

    def test_wrong_model_capture_bytes_or_late_source_rejected(self):
        for change in ['model','bytes','late']:
            reviewed,model,protocol,content,receipt,now=fixture()
            if change=='model':model['artifact_hash']='a'*64
            elif change=='bytes':content+=b'changed'
            else:receipt['created_at']='2027-01-12T00:00:00+00:00'
            with self.subTest(change=change),self.assertRaises(ValueError):prepare_forecast(reviewed,model,protocol,content,receipt,now=now)

    def test_study_start_end_and_listing_deadlines(self):
        for now in [datetime(2026,12,4,tzinfo=timezone.utc),datetime(2027,7,1,tzinfo=timezone.utc),datetime(2027,1,12,tzinfo=timezone.utc)]:
            reviewed,model,protocol,content,receipt,_=fixture()
            with self.subTest(now=now),self.assertRaises(ValueError):prepare_forecast(reviewed,model,protocol,content,receipt,now=now)

    def test_server_publication_time_controls_admission(self):
        reviewed,model,protocol,content,receipt,now=fixture()
        bundle=prepare_forecast(reviewed,model,protocol,content,receipt,now=now)
        published={**receipt,'created_at':'2027-01-10T10:00:10+00:00'}
        self.assertEqual(verify_forecast_publication(bundle,published,protocol)['status'],'verified_pre_listing_publication')
        with self.assertRaises(ValueError):verify_forecast_publication(bundle,{**published,'created_at':bundle['snapshot']['listing_at']},protocol)
        bundle['prediction']['prediction_pp']+=1
        with self.assertRaises(ValueError):verify_forecast_publication(bundle,published,protocol)

    def test_trading_open_time_cannot_replace_midnight_deadline(self):
        reviewed,model,protocol,content,receipt,now=fixture()
        reviewed['snapshot']['listing_at']='2027-01-12T09:15:00+05:30'
        with self.assertRaisesRegex(ValueError,'midnight'):prepare_forecast(reviewed,model,protocol,content,receipt,now=now)

    def test_github_asset_digest_and_release_membership(self):
        content=b'fixture bytes';asset={'id':123,'state':'uploaded','created_at':'2027-01-01T00:00:00Z','browser_download_url':'https://github.com/test',
                                       'digest':'sha256:'+hashlib.sha256(content).hexdigest()}
        api=lambda endpoint:{'id':4} if endpoint.startswith('releases/tags/') else [asset]
        self.assertEqual(published_asset(123,api=api,download=lambda url:content)[0],content)
        with self.assertRaises(ValueError):published_asset(123,api=api,download=lambda url:b'changed')
        with self.assertRaises(ValueError):published_asset(124,api=api,download=lambda url:content)

    def test_release_assets_are_paginated(self):
        asset={'id':123,'state':'uploaded','created_at':'2027-01-01T00:00:00Z','browser_download_url':'https://github.com/test','digest':'sha256:'+hashlib.sha256(b'x').hexdigest()}
        def api(endpoint):
            if endpoint.startswith('releases/tags/'):return {'id':4}
            return [{'id':i} for i in range(100)] if endpoint.endswith('page=1') else [asset]
        self.assertEqual(published_asset(123,api=api,download=lambda url:b'x')[0],b'x')

    def test_discovery_preserves_out_of_scope_and_conflicting_metadata(self):
        row={'symbol':'TEST','companyName':'Test Ltd','issueStartDate':'01-Jan-2027','issueEndDate':'03-Jan-2027','segment':'Equity'}
        records=discover({'current':[row],'upcoming':[{**row,'segment':'SME'},{**row,'symbol':'SME','segment':'SME'}]})
        self.assertEqual(len(records),2)
        self.assertEqual({r['decision'] for r in records},{'conflicting_feed_metadata','out_of_scope'})
        with self.assertRaises(ValueError):discover({'current':{}})

    def test_powershell_transport_preserves_bytes_and_passes_url_as_argument(self):
        from types import SimpleNamespace
        def run(args,**kwargs):
            Path(args[args.index('-Output')+1]).write_bytes(b'[]')
            Path(args[args.index('-Metadata')+1]).write_text('{"transport":"fixture"}',encoding='utf-8')
            self.assertEqual(args[args.index('-Url')+1],'https://www.nseindia.com/api/ipo-current-issue')
            self.assertNotIn('shell',kwargs)
            return SimpleNamespace(returncode=0,stderr='')
        with patch.dict('os.environ',{'IPO_SOURCE_TRANSPORT':'powershell'}),patch('ipo_platform.prospective.subprocess.run',side_effect=run):
            self.assertEqual(official_bytes('https://www.nseindia.com/api/ipo-current-issue'),(b'[]',{'transport':'fixture'}))
            with self.assertRaisesRegex(ValueError,'Unsupported official'):
                official_bytes('https://example.com/api/test')

    def test_failed_transport_cannot_publish_partial_bytes(self):
        from types import SimpleNamespace
        with patch.dict('os.environ',{'IPO_SOURCE_TRANSPORT':'powershell'}),patch('ipo_platform.prospective.subprocess.run',return_value=SimpleNamespace(returncode=1,stderr='fixture timeout')):
            with self.assertRaisesRegex(ValueError,'official fetch failed'):
                official_bytes('https://www.nseindia.com/api/ipo-current-issue')

    def test_official_feed_host_fallback_retains_failures_and_actual_url(self):
        def fetch(url):
            if 'www.nseindia.com' in url:raise TimeoutError('fixture timeout')
            return b'[]',{}
        content,rows,url,attempts=feed_bytes('https://www.nseindia.in/api/ipo-current-issue',fetch)
        self.assertEqual(rows,[])
        self.assertIn('www.nseindia.in',url)
        self.assertEqual([a['status'] for a in attempts],['failed','downloaded'])
        self.assertIn('fixture timeout',attempts[0]['error'])

    def test_malformed_success_is_not_a_complete_feed(self):
        calls=[]
        def fetch(url):
            calls.append(url)
            return b'{"error":"not a feed"}',{}
        with self.assertRaisesRegex(ValueError,'Both official feed hosts failed'):
            feed_bytes('https://www.nseindia.in/api/ipo-current-issue',fetch)
        self.assertEqual(len(calls),2)

    def test_outage_does_not_become_complete_empty_census(self):
        def failed(url):raise OSError('fixture outage')
        with tempfile.TemporaryDirectory() as folder:
            result=collect(folder,fetch=failed,now=datetime(2027,1,1,tzinfo=timezone.utc))
        self.assertEqual(result['status'],'incomplete_capture');self.assertEqual(len(result['errors']),4)
        self.assertFalse(result['universe_complete']);self.assertFalse(result['manual_review_granted'])

    def test_january_capture_keeps_prior_year_issue_queries(self):
        requests=[]
        row={'symbol':'FIXTURE','company':'Fixture Ltd','ipoStartDate':'28-Dec-2026','ipoEndDate':'30-Dec-2026','listingDate':'04-Jan-2027','securityType':'Equity'}
        def fetch(url):
            requests.append(url)
            return json.dumps([row] if 'public-past-issues?' in url else []).encode(),{}
        with tempfile.TemporaryDirectory() as folder:
            result=collect(folder,fetch=fetch,now=datetime(2027,1,1,tzinfo=timezone.utc))
        self.assertTrue(any('from_date=01-01-2026' in u and 'to_date=01-01-2027' in u for u in requests))
        self.assertEqual(result['candidates'][0]['candidate_key'],'FIXTURE:2026-12-28')

    def test_missing_deadline_uses_listing_midnight_in_india(self):
        reviewed,model,protocol,content,receipt,now=fixture()
        candidate={'candidate_key':'MISSING:2027-01-01','decision':'pending_review','classification':'confirmed_NSE_mainboard_IPO','listing_date':'2027-01-10'}
        report=summarize([],{},[candidate],now=datetime(2027,1,9,20,tzinfo=timezone.utc),protocol=protocol)
        self.assertEqual(report['missing_forecasts'][0]['status'],'deadline_missed')

    def test_empty_and_unresolved_evaluations_are_not_zero_error(self):
        reviewed,model,protocol,content,receipt,now=fixture()
        report=summarize([],{},[],now=now,protocol=protocol)
        self.assertIsNone(report['mae_pp']);self.assertIsNone(report['intervals'][0]['coverage'])
        bundle=prepare_forecast(reviewed,model,protocol,content,receipt,now=now)
        admitted=verify_forecast_publication(bundle,{**receipt,'created_at':'2027-01-10T10:00:10Z'},protocol)
        report=summarize([admitted],{},[],now=now,protocol=protocol)
        self.assertEqual(report['unresolved_count'],1);self.assertIsNone(report['mae_pp'])

    def test_first_publication_is_scored_once_and_missing_candidates_remain(self):
        reviewed,model,protocol,content,receipt,now=fixture()
        bundle=prepare_forecast(reviewed,model,protocol,content,receipt,now=now)
        admitted=verify_forecast_publication(bundle,{**receipt,'created_at':'2027-01-10T10:00:10Z'},protocol)
        duplicate=deepcopy(admitted);duplicate['receipt']['created_at']='2027-01-11T00:00:00Z'
        candidates=[{'candidate_key':'MISSING:2027-01-01','decision':'pending_review','classification':'confirmed_NSE_mainboard_IPO','listing_date':'2027-01-09'}]
        report=summarize([duplicate,admitted],{admitted['candidate_key']:0},candidates,now=now,protocol=protocol)
        self.assertEqual(report['resolved_count'],1);self.assertEqual(len(report['duplicate_publications_ignored']),1)
        self.assertEqual(report['missing_forecasts'][0]['status'],'deadline_missed')

    def test_archive_host_alias_is_explicit_and_page_bool_rejected(self):
        reviewed,*_=fixture();snapshot=reviewed['snapshot'];snapshot['asof']='2027-01-10T10:00:00Z'
        validate_snapshot(snapshot)
        snapshot['features'][FEATURES[0]]['source_page']=True
        with self.assertRaises(ValueError):validate_snapshot(snapshot)

    def test_outcomes_resolve_and_reuse_first_published_archive(self):
        reviewed,model,protocol,content,receipt,now=fixture()
        bundle=prepare_forecast(reviewed,model,protocol,content,receipt,now=now)
        admitted=verify_forecast_publication(bundle,{**receipt,'created_at':'2027-01-10T10:00:10Z'},protocol)
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w') as archive:
            archive.writestr('price.csv','ISIN,FinInstrmTp,SctySrs,TradDt,PrvsClsgPric,TckrSymb,OpnPric,ClsPric\nINE000A01010,STK,EQ,2027-01-12,100,STUDY,105,110\n')
        price=buffer.getvalue()
        assets=[{'id':1,'name':'forecast-fixture.json','created_at':'2027-01-10T10:00:10Z'}]
        class Clock(datetime):
            @classmethod
            def now(cls,tz=None):return datetime(2027,1,13,10,tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as folder,patch('ipo_platform.prospective.datetime',Clock),patch('ipo_platform.prospective.admit',return_value=admitted):
            with patch('ipo_platform.prospective.release_assets',return_value=assets),patch('ipo_platform.prospective.official_bytes',return_value=(price,{})):
                first=monitor(Path(folder)/'monitor.json',protocol)
            self.assertEqual(first['resolved_count'],1)
            self.assertAlmostEqual(first['outcome_sources'][0]['listing_close'],110)
            archived=list((Path(folder)/'outcomes').glob('*.zip'));self.assertEqual(len(archived),1)
            saved={'id':2,'name':archived[0].name,'created_at':'2027-01-12T12:00:00Z'}
            receipt={'asset_id':2,'url':'https://github.com/test','created_at':saved['created_at']}
            with patch('ipo_platform.prospective.release_assets',return_value=assets+[saved]),patch('ipo_platform.prospective.published_asset',return_value=(price,receipt)),patch('ipo_platform.prospective.official_bytes',side_effect=AssertionError('Frozen outcomes must not silently switch to a revised archive')):
                second=monitor(Path(folder)/'monitor-again.json',protocol)
            self.assertEqual(second['resolved_count'],1);self.assertEqual(first['mae_pp'],second['mae_pp'])
            self.assertEqual(second['outcome_sources'][0]['archive_asset_id'],2)


class StudySnapshotTests(unittest.TestCase):
    def test_published_startup_snapshot_has_candidates_but_no_invented_results(self):
        from ipo_platform.study_snapshot import load_study_snapshot
        status,capture,pub=load_study_snapshot()
        self.assertEqual(status['current_observed_candidates'],207)
        self.assertEqual(status['eligible_observed_candidates'],8)
        self.assertEqual(status['archived_incomplete_capture_count'],2)
        self.assertEqual(status['forecast_count'],0)
        self.assertIsNone(status['mae_pp'])

    def test_changed_published_report_is_rejected(self):
        from ipo_platform.study_snapshot import load_study_snapshot
        import shutil
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            for name in ['publications.json','latest_capture.json','latest_monitor.json']:
                shutil.copyfile(ROOT/'data/prospective'/name,folder/name)
            with (folder/'latest_monitor.json').open('a') as stream:stream.write(' ')
            with self.assertRaisesRegex(ValueError,'snapshot changed'):load_study_snapshot(folder)

    def test_zero_outcome_performance_is_rejected_even_with_a_new_digest(self):
        from ipo_platform.study_snapshot import load_study_snapshot
        import shutil
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            for name in ['publications.json','latest_capture.json','latest_monitor.json']:
                shutil.copyfile(ROOT/'data/prospective'/name,folder/name)
            path=folder/'latest_monitor.json';report=json.loads(path.read_text(encoding='utf-8'));report['mae_pp']=0
            path.write_text(json.dumps(report),encoding='utf-8')
            p=folder/'publications.json';publication=json.loads(p.read_text(encoding='utf-8'))
            publication['files']['latest_monitor.json']['digest']='sha256:'+hashlib.sha256(path.read_bytes()).hexdigest()
            p.write_text(json.dumps(publication),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'without resolved outcomes'):load_study_snapshot(folder)


if __name__=='__main__':unittest.main()
