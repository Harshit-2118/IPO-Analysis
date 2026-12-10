"""Audit an explicit official-register denominator; preserve frozen evaluation cohorts."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import pandas as pd
from predictive_analysis import FEATURES,TARGET,metrics
from evaluate_2026 import validate_outcomes
from verify_2026_sources import validate_features,require,EVIDENCE
from verify_exchange_reference import normalized_company
from .inference import load_model,predict
from .uncertainty import interval_metrics

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'data/coverage_2026'


def load_coverage(folder=FOLDER):
    manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    require(manifest['review_status']=='reviewed','Coverage expansion awaits completed rendered-table review')
    required={'features.csv','subscription_counts.csv','outcomes.csv','exclusions.csv','register.json','coverage_register.json',
              'classification_evidence.json','identity_snapshot.csv','candidate_registry.json','publication_metadata.json','price_sources.json','register_sources.json','source_reviews.json'}
    require(set(manifest['sha256'])==required,'Incomplete coverage evidence manifest')
    for name,digest in manifest['sha256'].items():
        require(hashlib.sha256((folder/name).read_bytes()).hexdigest()==digest,'Coverage evidence changed: '+name)
    features=pd.read_csv(folder/'features.csv');counts=pd.read_csv(folder/'subscription_counts.csv')
    require(set(features.source_sha256)==set(manifest['reviewed_source_hashes']),'Rendered review does not cover every source')
    metadata={v['symbol']:v for v in json.loads((folder/'publication_metadata.json').read_text(encoding='utf-8'))}
    validate_features(features,counts,metadata)
    reviews=json.loads((folder/'source_reviews.json').read_text(encoding='utf-8'))
    recovered={r['symbol']:r for r in reviews['accepted']}
    require(len(recovered)==len(reviews['accepted']),'Duplicate recovery receipt')
    for symbol,receipt in recovered.items():
        match=features.loc[features.symbol.eq(symbol)]
        require(len(match)==1 and match.iloc[0].source_sha256==receipt['source_sha256'],'Recovery receipt/source mismatch')
        if receipt.get('manual_features'):
            manual=receipt['manual_features']
            for key,value in manual.items():
                actual=match.iloc[0][key]
                require(abs(actual-value)<=1e-8 if isinstance(value,(int,float)) else actual==value,'Manual source feature changed: '+symbol+'/'+key)
            group=counts.loc[counts.symbol.eq(symbol)]
            recorded=pd.DataFrame(receipt['manual_counts'])
            require(group[['role','applied_shares','reserved_shares']].reset_index(drop=True).equals(recorded[['role','applied_shares','reserved_shares']]),'Manual source counts changed: '+symbol)
    identities=pd.read_csv(folder/'identity_snapshot.csv')
    registry=json.loads((folder/'candidate_registry.json').read_text(encoding='utf-8'));excluded=pd.read_csv(folder/'exclusions.csv')
    require(set(features.symbol).isdisjoint(excluded.symbol),'Accepted/excluded source candidates overlap')
    require(set(features.symbol)|set(excluded.symbol)=={r['symbol'] for r in registry},'Source candidate disappeared')
    reference=json.loads((folder/'register.json').read_text(encoding='utf-8'))
    census=json.loads((folder/'coverage_register.json').read_text(encoding='utf-8'))
    require(sorted(r['register_row'] for r in census)==list(range(len(reference))),'Official register rows were dropped or duplicated')
    classifications={r['register_row']:r for r in json.loads((folder/'classification_evidence.json').read_text(encoding='utf-8'))}
    for r in census:
        original=reference[r['register_row']]
        require(original['symbol']==r['register_symbol'] and original['securityType']==r['security_type'],'Register identity changed')
        if r['classification']=='NSE Main Board IPO':
            require({(m['board'],m['issue_type']) for m in classifications[r['register_row']]['matches']}=={('Main Board','IPO')},'Unproven issue classification')
        if r['status'].startswith('reviewed_'):
            require(r['classification']=='NSE Main Board IPO' and r['listing_date'] and r['isin'],'Reviewed record lacks census evidence')
    for row in features.to_dict('records'):
        identity_isin=row['ISIN']
        mapping=recovered.get(row['symbol'],{}).get('identity_mapping')
        if mapping:
            require(row['ISIN']==mapping['historical_isin'] and pd.Timestamp(row['Listing Date'])<pd.Timestamp(mapping['effective_date']),'Corporate-action mapping used outside historical interval')
            required_circulars={'https://nsearchives.nseindia.com/content/circulars/CMPT75889.pdf',
                                'https://nsearchives.nseindia.com/content/circulars/CML75908.pdf'}
            require(required_circulars<={s['url'] for s in mapping['official_sources']},'Missing dated identity evidence')
            require(all(len(s['sha256'])==64 for s in mapping['official_sources']),'Unhashed identity evidence')
            identity_isin=mapping['current_isin']
        identity=identities.loc[identities['ISIN NUMBER'].eq(identity_isin)]
        require(len(identity)==1,'Ambiguous source identity')
        official=identity.iloc[0]
        require(normalized_company(official['NAME OF COMPANY'])==normalized_company(row['Company']),'Official source company mismatch')
        require(pd.to_datetime(official['DATE OF LISTING'],format='%d-%b-%Y')==pd.Timestamp(row['Listing Date']),'Official source listing date mismatch')
        matched=[r for r in census if r['isin']==row['ISIN'] and r['status']=='reviewed_coverage_extension']
        require(len(matched)==1,'Source record lacks a unique reviewed register row')
        if mapping:
            require(matched[0].get('current_isin')==mapping['current_isin'],'Census corporate-action identity mismatch')
        source=reference[matched[0]['register_row']]
        require(pd.to_datetime(source['ipoStartDate'],format='%d-%b-%Y')==pd.Timestamp(row['Opening Date']),'Register/notice opening date mismatch')
        require(abs(float(source['issuePrice'])-row['Issue_Price'])<=.01,'Register/notice issue-price mismatch')
        for name in ['source_page','pricing_source_page','amount_source_page']:
            require(int(row[name])==row[name] and row[name]>=1,'Invalid source field page locator')
    joined=validate_outcomes(features,pd.read_csv(folder/'outcomes.csv'),json.loads((folder/'price_sources.json').read_text(encoding='utf-8')))
    require(joined['Listing Date'].dt.year.eq(2026).all(),'Coverage expansion period changed')
    frozen=pd.read_csv(EVIDENCE/'features.csv')
    require(set(joined.ISIN).isdisjoint(frozen.ISIN),'Symbol alias duplicated an existing reviewed security')
    require({r['isin'] for r in census if r['status']=='reviewed_frozen_26'}==set(frozen.ISIN),'Frozen cohort does not reconcile to the issue register')
    return joined,manifest,census


def evaluate_coverage():
    new,manifest,census=load_coverage()
    old=validate_outcomes(pd.read_csv(EVIDENCE/'features.csv'),pd.read_csv(EVIDENCE/'outcomes.csv'),json.loads((EVIDENCE/'price_sources.json').read_text(encoding='utf-8')))
    model=load_model(ROOT/'platform_data/verified_model.json')
    from .definition_review import load_review
    _,definition_flags,_=load_review()
    definition_ids={r['isin'] for r in definition_flags if r['year']==2026}
    cohorts=[(f'new_coverage_{len(new)}',new),(f'combined_reviewed_{len(old)+len(new)}',pd.concat([old,new],ignore_index=True))]
    results=[];predictions=[]
    for name,frame in cohorts:
        estimates=[predict(model,{key:r[key] for key in FEATURES},0,asof=r['prediction_asof_utc']) for r in frame.to_dict('records')]
        point=[p['prediction_pp'] for p in estimates]
        results.append({'cohort':name,'n':len(frame),'point':metrics(frame[TARGET],point),
                        'training_median':metrics(frame[TARGET],[model['historical_median']]*len(frame)),
                        'intervals':[interval_metrics(frame[TARGET].tolist(),point,b['radius_pp'],b['level']) for b in model['calibration']['levels']]})
        if name.startswith('new_'):
            for r,p in zip(frame.to_dict('records'),estimates):
                predictions.append({'id':r['ISIN'],'symbol':r['symbol'],'actual_pp':r[TARGET],'listing_date':r['Listing Date'].date().isoformat(),**p})
    monthly=[]
    for month in range(1,13):
        entries=[r for r in census if r['listing_date'] and int(r['listing_date'][5:7])==month and r['classification']=='NSE Main Board IPO']
        reviewed=[r for r in entries if r['status'].startswith('reviewed_')]
        monthly.append({'month':f'2026-{month:02d}','classified_register_n':len(entries),'reviewed_n':len(reviewed),
                        'excluded_or_unresolved_n':len(entries)-len(reviewed)})
    return {'status':'retrospective_coverage_audit_not_prospective','model_hash':model['artifact_hash'],'model_fit_or_calibration_changed':False,
            'register_counts':dict(Counter(r['status'] for r in census)),
            'classified_dated_mainboard_ipo_n':sum(r['classification']=='NSE Main Board IPO' and bool(r['listing_date']) for r in census),
            'reviewed_2026_n':sum(r['status'].startswith('reviewed_') for r in census),'additional_reviewed_n':len(new),
            'coverage_months':sum(r['reviewed_n']>0 for r in monthly),'monthly':monthly,'metrics':results,'predictions':predictions,
            'definition_caveat_n':len(definition_ids),'strict_definition_n':len(old)+len(new)-len(definition_ids),
            'definition_policy':'Historical cohort results preserved; later ambiguous valid-bid qualifiers are flagged and excluded from every challenger phase',
            'universe_complete':False,'scope':manifest['scope'],
            'limitations':['Closing-date query scope; NSE response retention and population completeness are not certified',
                           'Ten previously reviewed 2026 notices have later-identified gross-definition ambiguity; historical metrics retain them with this caveat',
                           'BSE-only and SME coverage is not included in this mainboard study',
                           'All coverage evaluation is retrospective; nominal coverage is not guaranteed under shift',
                           'Original legacy export provenance and exact first publication remain unverified']}


def legacy_provenance():
    legacy=pd.read_csv(ROOT/'OUTPUT/IPO_MASTER_DATABASE.csv')
    raw=pd.read_csv(ROOT/'docs/audit/raw_manifest.csv')
    hashes={}
    for row in raw.to_dict('records'):
        content=(ROOT/row['file']).read_bytes()
        actual=hashlib.sha256(content).hexdigest();canonical=hashlib.sha256(content.replace(b'\r\n',b'\n')).hexdigest()
        require(row['sha256'] in {actual,canonical},'Legacy raw source changed beyond checkout line endings')
        hashes[Path(row['file']).name]=canonical
    primary=pd.concat([pd.read_csv(ROOT/'data/verified_extension/features.csv'),
                       pd.read_csv(ROOT/'data/verified_training/features.csv')],ignore_index=True);rows=[]
    primary['key']=primary.Company.map(normalized_company)
    for row in legacy.to_dict('records'):
        match=primary.loc[primary['key'].eq(normalized_company(row['Company']))&primary['Listing Date'].eq(row['Listing Date'])]
        rows.append({'company':row['Company'],'listing_date':row['Listing Date'],'raw_file':'data/00_raw/'+row['Source_File'],
                     'raw_sha256':hashes[row['Source_File']],'original_provider_status':'unverified_original_export',
                     'hash_basis':'repository bytes with LF line endings; not proof of original provider',
                     'primary_comparison_available':len(match)==1,'primary_isin':match.iloc[0]['ISIN'] if len(match)==1 else None,
                     'primary_url':match.iloc[0]['source_url'] if len(match)==1 else None,
                     'definitions_equivalent':False})
    return rows


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--source-cache',type=Path)
    args=parser.parse_args();report=evaluate_coverage()
    if args.source_cache:
        from verify_2026_sources import extract_price
        from .prospective import official_bytes
        from urllib.parse import urlparse
        args.source_cache.mkdir(parents=True,exist_ok=True)
        def source_bytes(url,cache,expected):
            file=cache/(hashlib.sha256(url.encode()).hexdigest()[:20]+Path(urlparse(url).path).suffix)
            content=file.read_bytes() if file.exists() else official_bytes(url)[0]
            require(hashlib.sha256(content).hexdigest()==expected,'Source bytes changed: '+url)
            if not file.exists():file.write_bytes(content)
            return content
        data,_,_=load_coverage()
        for row in data.to_dict('records'):
            source_bytes(row['source_url'],args.source_cache,row['source_sha256'])
            price=extract_price(source_bytes(row['source_url_price'],args.source_cache,row['source_sha256_price']),{**row,'Listing Date':row['Listing Date'].date().isoformat()})
            require(abs(price['listing_close']-row['listing_close'])<=.001,'Source price changed')
    print(json.dumps({k:report[k] for k in ['reviewed_2026_n','additional_reviewed_n','classified_dated_mainboard_ipo_n','coverage_months','metrics']},indent=2))
