"""Build a dated study view from hash-bound, independently published reports."""
import hashlib
import json
from pathlib import Path
from .contracts import fingerprint,instant

ROOT=Path(__file__).resolve().parents[1]


def load_study_snapshot(folder=ROOT/'data/prospective'):
    publication=json.loads((folder/'publications.json').read_text(encoding='utf-8'))
    if publication['repository']!='Harshit-2118/IPO-Analysis' or publication['release_tag']!='ipo-atlas-prospective-v1':
        raise ValueError('Wrong study publication archive')
    values={}
    for name in ['latest_capture.json','latest_monitor.json']:
        content=(folder/name).read_bytes();asset=publication['files'][name]
        if 'sha256:'+hashlib.sha256(content).hexdigest()!=asset['digest']:raise ValueError('Published study snapshot changed: '+name)
        values[name]=json.loads(content)
    capture,report=values['latest_capture.json'],values['latest_monitor.json']
    if fingerprint({k:v for k,v in capture.items() if k!='manifest_hash'})!=capture['manifest_hash']:
        raise ValueError('Capture manifest integrity failure')
    if capture['run_id']!=str(publication['latest_successful_run']) or capture['status']!='complete_capture':
        raise ValueError('Latest successful capture receipt mismatch')
    if instant(capture['observed_at'])>instant(publication['files']['latest_capture.json']['created_at']):
        raise ValueError('Capture postdates independent publication')
    if report['resolved_count']==0 and any(report[k] is not None for k in ['mae_pp','rmse_pp','direction_accuracy']):
        raise ValueError('Performance claimed without resolved outcomes')
    if not 0<=report['resolved_count']<=report['forecast_count']:raise ValueError('Impossible forecast/outcome counts')
    status={**report,'status':'source_collection_active_waiting_for_final_inputs',
            'current_capture_status':capture['status'],'current_observed_candidates':len(capture['candidates']),
            'archived_incomplete_capture_count':len(publication['prior_incomplete_census_assets']),
            'scheduler':'17 1,13 * * * (UTC; default branch active)',
            'publication_verified_at':publication['verified_at'],'latest_run_url':publication['latest_run_url'],
            'release_url':publication['release_url']}
    return status,capture,publication
