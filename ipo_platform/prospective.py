"""Capture a study census, publish reviewed forecasts, and verify GitHub asset receipts.

Capture/extraction never grants manual review. GitHub asset creation times, not
git author dates or the local clock, decide whether a publication was pre-listing.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import zipfile
from zoneinfo import ZoneInfo

from .contracts import fingerprint, instant, validate_snapshot
from .inference import load_model, predict

ROOT=Path(__file__).resolve().parents[1]
REPOSITORY='Harshit-2118/IPO-Analysis'
RELEASE='ipo-atlas-prospective-v1'
ARCHIVES={'nsearchives.nseindia.com','nsearchives.nseindia.in'}
HOSTS=ARCHIVES|{'www.nseindia.in','www.nseindia.com'}


def save(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf-8',newline='\n')


def norm(value):
    value=re.sub(r'[^a-z0-9]','',str(value).casefold())
    return re.sub(r'(limited|ltd)$','',value)


def official_bytes(url):
    parsed=urlparse(url)
    if parsed.scheme!='https' or parsed.hostname not in HOSTS:
        raise ValueError('Unsupported official-source host')
    transport=os.environ.get('IPO_SOURCE_TRANSPORT','urllib')
    if transport=='powershell':
        with tempfile.TemporaryDirectory(prefix='ipo-source-') as folder:
            content=Path(folder)/'source.bin';metadata=Path(folder)/'headers.json'
            result=subprocess.run(['pwsh','-NoProfile','-NonInteractive','-File',str(ROOT/'scripts/fetch-official.ps1'),
                                   '-Url',url,'-Output',str(content),'-Metadata',str(metadata)],capture_output=True,text=True,timeout=55)
            if result.returncode:raise ValueError('PowerShell official fetch failed: '+result.stderr.strip()[-2000:])
            data=content.read_bytes()
            if len(data)>40_000_000:raise ValueError('Source exceeds size limit')
            return data,json.loads(metadata.read_text(encoding='utf-8-sig'))
    if transport!='urllib':raise ValueError('Unknown official-source transport')
    request=Request(url,headers={'User-Agent':'IPO-Atlas research (+https://github.com/'+REPOSITORY+')','Accept':'application/json,application/pdf,*/*'})
    with urlopen(request,timeout=40) as response:
        if urlparse(response.geturl()).hostname not in HOSTS:raise ValueError('Source redirected outside NSE')
        content=response.read(40_000_001)
        headers=dict(response.headers.items())
    if len(content)>40_000_000:raise ValueError('Source exceeds size limit')
    return content,headers


def date_value(value):
    if not value or value=='-':return None
    for fmt in ['%d-%b-%Y','%Y-%m-%d']:
        try:return datetime.strptime(str(value).strip(),fmt).date().isoformat()
        except ValueError:pass
    raise ValueError('Unrecognized official date')


def feed_bytes(url,fetch):
    """Try NSE's two public website hosts, recording every attempt explicitly."""
    attempts=[]
    for host in ['www.nseindia.com','www.nseindia.in']:
        actual=urlparse(url)._replace(netloc=host).geturl()
        try:
            content,headers=fetch(actual)
            rows=json.loads(content)
            if not isinstance(rows,list):raise ValueError('Unexpected feed schema')
            attempts.append({'url':actual,'status':'downloaded'})
            return content,rows,actual,attempts
        except Exception as error:attempts.append({'url':actual,'status':'failed','error':str(error)})
    raise ValueError('Both official feed hosts failed: '+json.dumps(attempts))


def discover(feeds):
    """Retain the union, conflicting metadata, out-of-scope and unresolved records."""
    records={}
    for feed,rows in feeds.items():
        if not isinstance(rows,list):raise ValueError('Issue feed must be a JSON list')
        for row in rows:
            symbol=str(row.get('symbol','')).strip()
            opening=date_value(row.get('issueStartDate') or row.get('ipoStartDate'))
            if not re.fullmatch(r'[A-Z0-9&_-]{1,40}',symbol) or not opening:raise ValueError('Unrecognized issue identity')
            key=symbol+':'+opening
            security=row.get('securityType') or row.get('segment') or row.get('series')
            listing=date_value(row.get('listingDate'))
            value={'symbol':symbol,'company':row.get('companyName') or row.get('company'),'opening_date':opening,
                   'closing_date':date_value(row.get('issueEndDate') or row.get('ipoEndDate')),
                   'listing_date':listing,'security_type':security,'source_feed':feed}
            records.setdefault(key,{'candidate_key':key,'observations':[]})['observations'].append(value)
    for record in records.values():
        observations=record['observations']
        types={r['security_type'] for r in observations if r['security_type']}
        listings={r['listing_date'] for r in observations if r['listing_date']}
        record['symbol']=observations[0]['symbol'];record['company']=observations[0]['company']
        record['opening_date']=observations[0]['opening_date']
        record['listing_date']=next(iter(listings)) if len(listings)==1 else None
        record['decision']='pending_review' if types=={'Equity'} else 'out_of_scope' if types and 'Equity' not in types else 'unresolved_security_type'
        if len(listings)>1 or len(types)>1:record['decision']='conflicting_feed_metadata'
        record['forecast_status']='no_forecast_recorded'
    return sorted(records.values(),key=lambda r:r['candidate_key'])


def collect(output, *, fetch=official_bytes, now=None):
    fixed_now=now
    clock=lambda:fixed_now or datetime.now(timezone.utc)
    now=clock();output=Path(output);output.mkdir(parents=True,exist_ok=True)
    stamp=now.strftime('%d-%m-%Y')
    study=json.loads((ROOT/'docs/prospective/PROTOCOL.json').read_text(encoding='utf-8'))
    first_year=instant(study['starts_at']).year
    urls={
        'current':'https://www.nseindia.in/api/ipo-current-issue',
        'upcoming':'https://www.nseindia.in/api/all-upcoming-issues?category=ipo',
        'past':'https://www.nseindia.in/api/public-past-issues?from_date=01-01-'+str(first_year)+'&to_date='+stamp,
        'advertisements':'https://www.nseindia.in/api/public-issue-advertisement?from_date=01-01-2020&to_date='+stamp}
    manifest={'kind':'source_capture','observed_at':now.isoformat(),'repository':REPOSITORY,
              'transport':os.environ.get('IPO_SOURCE_TRANSPORT','urllib'),
              'run_id':os.environ.get('GITHUB_RUN_ID'),'commit':os.environ.get('GITHUB_SHA'),
              'sources':[],'captures':[],'errors':[],'manual_review_granted':False}
    feeds={};advertisements=[]
    for name,url in urls.items():
        try:
            content,rows,actual_url,attempts=feed_bytes(url,fetch)
            if name=='past' and not rows:raise ValueError('Empty historical register: coverage cannot be inferred')
            file='feeds/'+name+'.json';(output/'feeds').mkdir(exist_ok=True);(output/file).write_bytes(content)
            observed=clock().isoformat()
            manifest['sources'].append({'name':name,'url':actual_url,'file':file,'sha256':hashlib.sha256(content).hexdigest(),'observed_at':observed,'attempts':attempts})
            if name=='advertisements':advertisements=rows
            else:feeds[name]=rows
        except Exception as error:manifest['errors'].append({'feed':name,'error':str(error)})
    try:candidates=discover(feeds)
    except ValueError as error:manifest['errors'].append({'feed':'normalization','error':str(error)});candidates=[]
    for candidate in candidates:
        matches=[a for a in advertisements if norm(a.get('issuerName'))==norm(candidate['company'])]
        classifications={(a.get('boardType'),a.get('issueType')) for a in matches}
        candidate['classification']='confirmed_NSE_mainboard_IPO' if classifications=={('Main Board','IPO')} else 'not_confirmed'
        # Capture pending/unlisted candidates only. Historical reconstruction stays separate.
        listing=candidate['listing_date']
        if candidate['decision']!='pending_review' or (listing and listing<=now.astimezone(ZoneInfo('Asia/Kolkata')).date().isoformat()):continue
        links=sorted({r['attFilename'] for a in matches for k,rows in a.items() if k.startswith('record')
                      for r in rows if r.get('advertisementType')=='Basis Advertisement' and r.get('attFilename')})
        candidate['basis_links']=links
        if not links:candidate['forecast_status']='final_basis_notice_unavailable'
        for url in links:
            try:
                parsed=urlparse(url)
                if parsed.scheme!='https' or parsed.hostname not in ARCHIVES or Path(parsed.path).suffix.lower() not in {'.pdf','.zip'}:
                    raise ValueError('Unsupported primary notice URL')
                content,headers=fetch(url);digest=hashlib.sha256(content).hexdigest()
                suffix=Path(parsed.path).suffix.lower();file='notices/'+digest+suffix
                if suffix=='.pdf' and not content.startswith(b'%PDF-'):raise ValueError('Notice is not a PDF')
                if suffix=='.zip' and not zipfile.is_zipfile(io.BytesIO(content)):raise ValueError('Notice is not a ZIP')
                (output/'notices').mkdir(exist_ok=True);(output/file).write_bytes(content)
                manifest['captures'].append({'candidate_key':candidate['candidate_key'],'source_url':url,'source_sha256':digest,
                    'observed_at':clock().isoformat(),'file':file,'review_status':'pending_manual_review'})
                candidate['forecast_status']='captured_pending_manual_review'
            except Exception as error:manifest['errors'].append({'candidate_key':candidate['candidate_key'],'url':url,'error':str(error)})
    manifest['candidates']=candidates
    manifest['observed_at']=clock().isoformat()
    manifest['status']='complete_capture' if not manifest['errors'] else 'incomplete_capture'
    manifest['universe_complete']=False
    manifest['manifest_hash']=fingerprint(manifest)
    save(output/'capture.json',manifest)
    return manifest


def pack(directory, destination):
    """Zip only study files. No credentials, executable paths or local ledger state."""
    directory=Path(directory);destination=Path(destination)
    with zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(directory.rglob('*')):
            if path.is_file():archive.write(path,path.relative_to(directory).as_posix())
    return hashlib.sha256(destination.read_bytes()).hexdigest()


def github_json(endpoint):
    headers={'Accept':'application/vnd.github+json','User-Agent':'IPO-Atlas-study'}
    if os.environ.get('GH_TOKEN'):headers['Authorization']='Bearer '+os.environ['GH_TOKEN']
    request=Request('https://api.github.com/repos/'+REPOSITORY+'/'+endpoint,headers=headers)
    with urlopen(request,timeout=40) as response:return json.load(response)


def release_assets(api=github_json):
    release=api('releases/tags/'+RELEASE)
    # Paginate; never lose older study publications beyond the first API page.
    assets=[];page=1
    while True:
        batch=api('releases/'+str(release['id'])+'/assets?per_page=100&page='+str(page));assets.extend(batch)
        if len(batch)<100:break
        page+=1
    return assets


def published_asset(asset_id, *, api=github_json, download=None, assets=None):
    if isinstance(asset_id,bool) or not str(asset_id).isdigit():raise ValueError('Numeric release asset ID required')
    assets=release_assets(api) if assets is None else assets
    asset=next((a for a in assets if a['id']==int(asset_id)),None)
    if asset is None or asset.get('state')!='uploaded':raise ValueError('Asset is not in the registered study release')
    if download is None:
        def download(url):
            parsed=urlparse(url)
            if parsed.scheme!='https' or parsed.hostname!='github.com':raise ValueError('Unsupported public asset URL')
            with urlopen(url,timeout=60) as response:
                content=response.read(100_000_001)
            if len(content)>100_000_000:raise ValueError('Study publication exceeds size limit')
            return content
    content=download(asset['browser_download_url'])
    digest='sha256:'+hashlib.sha256(content).hexdigest()
    if asset.get('digest')!=digest:raise ValueError('Publication bytes do not match GitHub asset digest')
    return content,{'asset_id':asset['id'],'created_at':asset['created_at'],'digest':digest,
                    'url':asset['browser_download_url'],'release_tag':RELEASE,'repository':REPOSITORY}


def same_computation(expected,actual):
    """Permit only insignificant floating-point roundoff, never artifact hash changes."""
    if isinstance(expected,float):
        return not isinstance(actual,bool) and isinstance(actual,(int,float)) and math.isfinite(actual) and math.isclose(expected,actual,rel_tol=0,abs_tol=1e-8)
    if isinstance(expected,dict):return isinstance(actual,dict) and expected.keys()==actual.keys() and all(same_computation(v,actual[k]) for k,v in expected.items())
    if isinstance(expected,list):return isinstance(actual,list) and len(expected)==len(actual) and all(same_computation(a,b) for a,b in zip(expected,actual))
    return type(expected)==type(actual) and expected==actual


def admit(asset_id,protocol,*,assets=None,publications=None):
    cache={} if publications is None else publications
    def read(asset):
        if int(asset) not in cache:cache[int(asset)]=published_asset(asset,assets=assets)
        return cache[int(asset)]
    content,receipt=read(asset_id);bundle=json.loads(content)
    capture,source_receipt=read(bundle['source_receipt']['asset_id'])
    if source_receipt!=bundle['source_receipt']:raise ValueError('Source receipt changed')
    reconstructed=prepare_forecast({'snapshot':bundle['snapshot'],'manual_review':bundle['manual_review']},
        load_model(ROOT/'platform_data/verified_model.json'),protocol,capture,source_receipt,now=instant(bundle['recorded_at']))
    if not same_computation(reconstructed['prediction'],bundle['prediction']) or not same_computation(reconstructed['baselines'],bundle['baselines']):raise ValueError('Published prediction does not match frozen inference')
    return verify_forecast_publication(bundle,receipt,protocol)


def summarize(forecasts,outcomes,candidates,*,now,protocol):
    """Score first admitted forecasts only; unresolved outcomes never become zero gain."""
    first={};duplicate=[]
    for forecast in sorted(forecasts,key=lambda r:instant(r['receipt']['created_at'])):
        key=forecast['candidate_key']
        if key in first:duplicate.append({'candidate_key':key,'asset_id':forecast['receipt']['asset_id']});continue
        first[key]=forecast
    resolved=[(r,outcomes[k]) for k,r in first.items() if k in outcomes]
    errors=[abs(r['prediction']['prediction_pp']-y) for r,y in resolved]
    intervals=[]
    for level in protocol['nominal_levels']:
        bands=[(next(b for b in r['prediction']['intervals'] if b['level']==level),y) for r,y in resolved]
        intervals.append({'level':level,'n':len(bands),'covered':sum(b['lower_pp']<=y<=b['upper_pp'] for b,y in bands),
                          'coverage':sum(b['lower_pp']<=y<=b['upper_pp'] for b,y in bands)/len(bands) if bands else None,
                          'mean_width_pp':sum(b['upper_pp']-b['lower_pp'] for b,y in bands)/len(bands) if bands else None,
                          'interval_score_pp':sum(b['upper_pp']-b['lower_pp']+2/(1-level)*(max(b['lower_pp']-y,0)+max(y-b['upper_pp'],0)) for b,y in bands)/len(bands) if bands else None})
    eligible={c['candidate_key']:c for c in candidates if c['decision']=='pending_review' and c.get('classification')=='confirmed_NSE_mainboard_IPO'
              and (not c['listing_date'] or instant(protocol['starts_at']).date().isoformat()<=c['listing_date']<=instant(protocol['ends_at']).astimezone(ZoneInfo('Asia/Kolkata')).date().isoformat())}
    strata=[]
    groups={}
    for r,y in resolved:
        month=instant(r['snapshot']['listing_at']).astimezone(__import__('zoneinfo').ZoneInfo('Asia/Kolkata')).strftime('%Y-%m')
        groups.setdefault('month:'+month,[]).append((r,y))
        groups.setdefault('outside_development_range:'+str(bool(r['prediction']['outside_source_range'])),[]).append((r,y))
    for name,group in groups.items():
        strata.append({'stratum':name,'n':len(group),'mae_pp':sum(abs(r['prediction']['prediction_pp']-y) for r,y in group)/len(group),
                       'interval_coverage':{str(level):sum(next(b for b in r['prediction']['intervals'] if b['level']==level)['lower_pp']<=y<=next(b for b in r['prediction']['intervals'] if b['level']==level)['upper_pp'] for r,y in group)/len(group) for level in protocol['nominal_levels']}})
    return {'study_id':protocol['study_id'],'asof':now.isoformat(),'universe_complete':False,'forecast_count':len(first),
            'resolved_count':len(resolved),'unresolved_count':len(first)-len(resolved),'mae_pp':sum(errors)/len(errors) if errors else None,
            'rmse_pp':math.sqrt(sum(e*e for e in errors)/len(errors)) if errors else None,
            'direction_accuracy':sum((r['prediction']['prediction_pp']>0)==(y>0) for r,y in resolved)/len(resolved) if resolved else None,
            'baseline_mae_pp':{name:sum(abs(r['baselines'][name]-y) for r,y in resolved)/len(resolved) if resolved else None for name in protocol['baselines']},
            'paired_mae_improvement_pp':{name:sum(abs(r['baselines'][name]-y)-abs(r['prediction']['prediction_pp']-y) for r,y in resolved)/len(resolved) if resolved else None for name in protocol['baselines']},
            'strata':strata,
            'intervals':intervals,'eligible_observed_candidates':len(eligible),
            'missing_forecasts':[{'candidate_key':key,'status':'deadline_missed' if c['listing_date'] and instant(c['listing_date']+'T00:00:00+05:30')<=now else 'awaiting_final_facts_review_or_listing_date'} for key,c in eligible.items() if key not in first],
            'duplicate_publications_ignored':duplicate,
            'promotion_status':'insufficient_evidence' if now<=instant(protocol['ends_at']) or len(resolved)<50 else 'study_complete_requires_independent_review'}


def monitor(output,protocol):
    from verify_2026_sources import extract_price
    now=datetime.now(timezone.utc);assets=release_assets();forecasts=[];candidates={};failures=[];outcomes={};price_sources=[];publications={};daily_prices={}
    for asset in sorted(assets,key=lambda a:a['created_at']):
        try:
            if asset['name'].startswith('census-') and asset['name'].endswith('.json'):
                content,receipt=published_asset(asset['id'],assets=assets);capture=json.loads(content)
                if fingerprint({k:v for k,v in capture.items() if k!='manifest_hash'})!=capture['manifest_hash']:raise ValueError('Published census integrity failure')
                for candidate in capture['candidates']:candidates[candidate['candidate_key']]=candidate
                for error in capture['errors']:failures.append({'capture_asset':asset['id'],**error})
            elif asset['name'].startswith('forecast-') and asset['name'].endswith('.json'):
                forecasts.append(admit(asset['id'],protocol,assets=assets,publications=publications))
        except Exception as error:failures.append({'asset_id':asset['id'],'error':str(error)})
    for forecast in forecasts:
        snapshot=forecast['snapshot'];listing=instant(snapshot['listing_at'])
        from datetime import timedelta
        if now<listing+timedelta(hours=16):continue
        stamp=listing.astimezone(__import__('zoneinfo').ZoneInfo('Asia/Kolkata')).strftime('%Y%m%d')
        url='https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_'+stamp+'_F_0000.csv.zip'
        try:
            issue=snapshot['features']['Issue_Price']['value']
            if stamp not in daily_prices:
                previous=sorted([a for a in assets if a['name'].startswith('outcome-'+stamp+'-') and a['name'].endswith('.zip')],key=lambda a:a['created_at'])
                if previous:
                    content,receipt=published_asset(previous[0]['id'],assets=assets)
                    if instant(receipt['created_at'])<listing+timedelta(hours=16):raise ValueError('Outcome archive was published before the closing-price gate')
                    evidence={'archive_asset_id':receipt['asset_id'],'archive_asset_url':receipt['url'],'observed_at':receipt['created_at']}
                else:
                    content,_=official_bytes(url)
                    digest=hashlib.sha256(content).hexdigest()
                    evidence={'archive_name':'outcome-'+stamp+'-'+digest[:16]+'.zip','observed_at':datetime.now(timezone.utc).isoformat()}
                daily_prices[stamp]=(content,evidence)
            content,evidence=daily_prices[stamp]
            row={'symbol':snapshot['symbol'],'ISIN':snapshot['isin'],'Issue_Price':issue,'Listing Date':stamp[:4]+'-'+stamp[4:6]+'-'+stamp[6:]}
            price=extract_price(content,row)
            if abs(price['issue_reference_price']-issue)>.01:raise ValueError('Issue/reference price mismatch')
            if 'archive_name' in evidence:
                directory=Path(output).parent/'outcomes';directory.mkdir(parents=True,exist_ok=True)
                (directory/evidence['archive_name']).write_bytes(content)
            outcomes[forecast['candidate_key']]=(price['listing_close']/issue-1)*100
            price_sources.append({**row,**price,'url':url,'sha256':hashlib.sha256(content).hexdigest(),**evidence})
        except Exception as error:failures.append({'candidate_key':forecast['candidate_key'],'error':str(error)})
    report=summarize(forecasts,outcomes,list(candidates.values()),now=now,protocol=protocol)
    report.update({'failures':failures,'outcome_sources':price_sources,'forecasts':forecasts,'candidate_count':len(candidates)})
    save(output,report)
    return report


def prepare_forecast(reviewed, model, protocol, capture_zip, receipt, *, now=None):
    now=now or datetime.now(timezone.utc)
    if not instant(protocol['starts_at'])<=now<=instant(protocol['ends_at']):raise ValueError('Outside registered study window')
    if model['artifact_hash']!=protocol['frozen_model_hash'] or model['version']!=protocol['frozen_model_version']:
        raise ValueError('Model differs from registered frozen artifact')
    if receipt.get('repository')!=REPOSITORY or receipt.get('release_tag')!=RELEASE or receipt.get('digest')!='sha256:'+hashlib.sha256(capture_zip).hexdigest():
        raise ValueError('Invalid independently retrieved source receipt')
    with zipfile.ZipFile(io.BytesIO(capture_zip)) as archive:
        # Read by name; never extract paths from an external archive.
        info=archive.getinfo('capture.json')
        if info.file_size>10_000_000:raise ValueError('Oversized source manifest')
        capture=json.loads(archive.read(info))
        if capture.get('kind')!='source_capture' or capture.get('repository')!=REPOSITORY:raise ValueError('Unsupported capture manifest')
        if fingerprint({k:v for k,v in capture.items() if k!='manifest_hash'})!=capture['manifest_hash']:
            raise ValueError('Capture manifest integrity failure')
        snapshot=json.loads(json.dumps(reviewed['snapshot']));snapshot['asof']=now.isoformat()
        local_listing=instant(snapshot['listing_at']).astimezone(ZoneInfo('Asia/Kolkata'))
        if (local_listing.hour,local_listing.minute,local_listing.second,local_listing.microsecond)!=(0,0,0,0):
            raise ValueError('Study deadline must be listing-date midnight in India')
        if local_listing.date()>instant(protocol['ends_at']).astimezone(ZoneInfo('Asia/Kolkata')).date():raise ValueError('Listing is beyond the registered study period')
        review=reviewed['manual_review']
        if not review.get('reviewer') or len(review.get('note','').strip())<20:raise ValueError('Substantive manual review required')
        if not instant(capture['observed_at'])<=instant(review['reviewed_at'])<=now:raise ValueError('Review predates observation or follows forecast')
        if instant(receipt['created_at'])>now or instant(receipt['created_at'])>=instant(snapshot['listing_at']):
            raise ValueError('Source was not independently published before listing')
        key=snapshot['symbol']+':'+instant(snapshot['opening_at']).astimezone(__import__('zoneinfo').ZoneInfo('Asia/Kolkata')).date().isoformat()
        candidate=next((r for r in capture['candidates'] if r['candidate_key']==key),None)
        if not candidate or candidate['decision']!='pending_review' or candidate['classification']!='confirmed_NSE_mainboard_IPO':
            raise ValueError('Candidate lacks an unambiguous in-scope official discovery')
        if candidate['listing_date'] and candidate['listing_date']!=instant(snapshot['listing_at']).astimezone(__import__('zoneinfo').ZoneInfo('Asia/Kolkata')).date().isoformat():
            raise ValueError('Reviewed listing date conflicts with discovery')
        for feature in snapshot['features'].values():
            matching=[r for r in capture['captures'] if r['candidate_key']==key and r['source_url']==feature['source_url']
                      and r['source_sha256']==feature['source_sha256'] and r['observed_at']==feature['observed_at']]
            if not matching:raise ValueError('Feature is not bound to the published source capture')
            info=archive.getinfo(matching[0]['file'])
            if info.file_size>40_000_000:raise ValueError('Oversized captured source')
            if hashlib.sha256(archive.read(info)).hexdigest()!=feature['source_sha256']:raise ValueError('Captured source bytes changed')
            if matching[0]['file'].endswith('.zip'):
                with zipfile.ZipFile(io.BytesIO(archive.read(info))) as notice:
                    member=notice.getinfo(feature.get('source_member',''))
                    if not member.filename.lower().endswith('.pdf') or member.file_size>40_000_000:raise ValueError('Invalid PDF member locator')
                    if hashlib.sha256(notice.read(member)).hexdigest()!=feature.get('source_member_sha256'):raise ValueError('PDF member fingerprint mismatch')
            if feature['review_status']!='reviewed' or feature['timing_evidence']!='contemporaneous_capture':raise ValueError('Historical or unreviewed inputs')
            if instant(feature['observed_at'])>instant(review['reviewed_at']):raise ValueError('Feature observed after review')
        validate_snapshot(snapshot,now=now,prospective=True)
    result=predict(model,{k:v['value'] for k,v in snapshot['features'].items()},0,asof=snapshot['asof'])
    bundle={'kind':'prospective_forecast_pending_publication','mode':'experimental','model_status':model['status'],'study_id':protocol['study_id'],'protocol_hash':fingerprint(protocol),
            'candidate_key':key,'snapshot':snapshot,'snapshot_hash':fingerprint(snapshot),'model_hash':model['artifact_hash'],
            'model_version':model['version'],'prediction':result,'manual_review':review,'source_receipt':receipt,
            'baselines':{'frozen_2024_training_median':model['historical_median'],'zero_listing_gain':0.0},
            'recorded_at':now.isoformat(),'commit':os.environ.get('GITHUB_SHA'),'run_id':os.environ.get('GITHUB_RUN_ID')}
    bundle['bundle_hash']=fingerprint(bundle)
    return bundle


def verify_forecast_publication(bundle, receipt, protocol):
    if fingerprint({k:v for k,v in bundle.items() if k!='bundle_hash'})!=bundle['bundle_hash']:raise ValueError('Forecast integrity failure')
    if bundle['study_id']!=protocol['study_id'] or bundle['protocol_hash']!=fingerprint(protocol):raise ValueError('Unregistered study protocol')
    if bundle.get('mode')!='experimental' or bundle.get('model_status')!='research_only':raise ValueError('Unregistered forecast mode')
    if bundle['model_hash']!=protocol['frozen_model_hash']:raise ValueError('Unregistered model')
    if receipt.get('repository')!=REPOSITORY or receipt.get('release_tag')!=RELEASE:raise ValueError('Wrong publication repository')
    created=instant(receipt['created_at']);recorded=instant(bundle['recorded_at'])
    local_listing=instant(bundle['snapshot']['listing_at']).astimezone(ZoneInfo('Asia/Kolkata'))
    if (local_listing.hour,local_listing.minute,local_listing.second,local_listing.microsecond)!=(0,0,0,0):raise ValueError('Wrong registered listing deadline')
    if not instant(protocol['starts_at'])<=recorded<=created<=instant(protocol['ends_at']):raise ValueError('Publication chronology outside study')
    if created>=instant(bundle['snapshot']['listing_at']):raise ValueError('Forecast was independently published after its deadline')
    return {'candidate_key':bundle['candidate_key'],'status':'verified_pre_listing_publication','receipt':receipt,
            'bundle_hash':bundle['bundle_hash'],'prediction':bundle['prediction'],'baselines':bundle['baselines'],'snapshot':bundle['snapshot']}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='command',required=True)
    collect_parser=commands.add_parser('collect');collect_parser.add_argument('--output',type=Path,required=True)
    forecast=commands.add_parser('forecast');forecast.add_argument('--reviewed',type=Path,required=True);forecast.add_argument('--capture-asset',required=True);forecast.add_argument('--output',type=Path,required=True)
    verify=commands.add_parser('verify-publication');verify.add_argument('--asset',required=True);verify.add_argument('--output',type=Path,required=True)
    monitoring=commands.add_parser('monitor');monitoring.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();protocol=json.loads((ROOT/'docs/prospective/PROTOCOL.json').read_text(encoding='utf-8'))
    if args.command=='collect':
        capture=collect(args.output);archive=args.output.parent/('capture-'+str(os.environ.get('GITHUB_RUN_ID','local'))+'-'+capture['manifest_hash'][:16]+'.zip')
        census=args.output.parent/('census-'+str(os.environ.get('GITHUB_RUN_ID','local'))+'-'+capture['manifest_hash'][:16]+'.json')
        save(census,capture)
        pack(args.output,archive);print(json.dumps({'path':str(archive),'status':capture['status'],'candidates':len(capture['candidates'])}))
        if os.environ.get('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'],'a',encoding='utf-8') as f:f.write('publication_path='+str(archive)+'\ncensus_path='+str(census)+'\ncapture_status='+capture['status']+'\n')
    elif args.command=='forecast':
        reviewed=json.loads(args.reviewed.read_text(encoding='utf-8'))
        content,receipt=published_asset(args.capture_asset)
        model=load_model(ROOT/'platform_data/verified_model.json')
        bundle=prepare_forecast(reviewed,model,protocol,content,receipt)
        save(args.output,bundle)
    elif args.command=='verify-publication':
        result=admit(args.asset,protocol);save(args.output,result);print(json.dumps(result))
    else:
        report=monitor(args.output,protocol);print(json.dumps({k:report[k] for k in ['forecast_count','resolved_count','mae_pp','promotion_status']}))


if __name__=='__main__':main()
