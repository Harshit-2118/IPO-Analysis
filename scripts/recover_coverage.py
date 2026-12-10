"""Publish reviewed scan transcriptions and a dated corporate-action identity link.

Requires the original source caches. Existing accepted rows are preserved verbatim.
Every manual value below was read from the rendered official basis notice.
"""
import hashlib
import json
from pathlib import Path
import sys
from datetime import datetime, time, timezone
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from verify_2026_sources import extract_price, require, validate_features

# symbol: opening, price, amount crore, category (gross applied, reserved, printed ratio).
MANUAL={
 'BCSSL':('2026-10-29',82,183.057,[('retail',278139316,7813442,35.60),('nii',127655892,1116206,114.37),('nii',432689530,2232412,193.82),('qib',168716002,4564560,36.96),('anchor',9037028,6597500,1.37),('total',1016237768,22324120,45.52)]),
 'BLEL':('2026-08-12',285,301.62,[('retail',204045192,3704106,55.09),('nii',96218304,529158,181.83),('nii',172644992,1058316,163.13),('qib',335662912,2116632,158.58),('anchor',4456348,3174946,1.40),('total',813027748,10583158,76.82)]),
 'PNGSREVA':('2026-02-24',386,379.515,[('retail',1409728,977216,1.44),('nii',714464,485333,1.47),('nii',1677688,970667,1.73),('qib',3238848,2969600,1.09),('anchor',5764352,4419200,1.30),('other',57568,9984,5.77),('total',12862648,9832000,1.31)]),
 'HTEL':('2026-08-24',53,135.734,[('retail',1586194341,8963572,176.96),('nii',723323096,1280510,564.87),('nii',880053307,2561021,343.63),('qib',1271039032,5122041,248.15),('anchor',10324972,7683060,1.34),('total',4470934748,25610204,174.58)]),
 'SHAHINVEST':('2026-09-28',167,90.1666,[('anchor',2395300,1619760,1.4788),('qib',30123150,1079840,27.8959),('nii',20688915,269960,76.6370),('nii',56936060,539920,105.4528),('retail',36510645,1889720,19.3207),('total',146654070,5399200,27.1622)]),
}


def recover():
    old=ROOT/'work/coverage-source';cache=ROOT/'work/v4-source';folder=ROOT/'data/coverage_2026'
    def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))
    def dump(name,value):(folder/name).write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n',encoding='utf-8',newline='\n')
    registry=read(folder/'candidate_registry.json');by_symbol={r['symbol']:r for r in registry}
    metadata={r['symbol']:r for r in read(old/'downloads.json')}
    new_features=[];new_counts=[];new_outcomes=[];new_metadata=[];reviews=[]
    for symbol in [*MANUAL,'AASTHA','CORDELIA']:
        item=by_symbol[symbol];meta=metadata[symbol]
        method='manual transcription from rendered scanned official basis notice'
        extra={}
        if symbol=='HTEL':
            meta={**next(r for r in read(cache/'recovery_downloads.json') if r['symbol']==symbol),'symbol':symbol}
            raw=(cache/'pdfs/HTEL-basis-0.zip').read_bytes()
            member='Business Standard English  HY TECH IPO.pdf'
            import zipfile,io
            with zipfile.ZipFile(io.BytesIO(raw)) as z:member_bytes=z.read(member)
            extra={'source_member':member,'source_member_sha256':hashlib.sha256(member_bytes).hexdigest(),
                   'diagnosis':'Original .pdf filename contained ZIP bytes; English member is a scanned newspaper notice'}
        else:raw=(old/'pdfs'/f'{symbol}.pdf').read_bytes()
        actual=hashlib.sha256(raw).hexdigest()
        require(actual==meta.get('sha256',actual),'Recovery primary hash mismatch: '+symbol)
        meta['sha256']=actual
        if symbol in MANUAL:
            opening,price,amount,categories=MANUAL[symbol]
            counts=[{'symbol':symbol,'role':role,'applied_shares':applied,'reserved_shares':reserved,'reported_times':ratio,'source_page':2,'origin':'reviewed scan transcription'} for role,applied,reserved,ratio in categories]
            parts=[r for r in counts if r['role']!='total'];total=next(r for r in counts if r['role']=='total')
            def ratio(roles):
                subset=[r for r in parts if r['role'] in roles]
                return sum(r['applied_shares'] for r in subset)/sum(r['reserved_shares'] for r in subset)
            modified=parsedate_to_datetime(meta['last_modified']).astimezone(timezone.utc)
            asof=datetime.combine(modified.astimezone(ZoneInfo('Asia/Kolkata')).date(),time(23,59,59),ZoneInfo('Asia/Kolkata'))
            feature={'symbol':symbol,'Company':item['company'],'ISIN':item['isin'],'Opening Date':opening,'Listing Date':item['listing_date'],
                     'Issue_Price':price,'Issue_Amount_Cr':amount,'QIB_Subscription':ratio({'qib','anchor'}),'QIB_Ex_Anchor_Sensitivity':ratio({'qib'}),
                     'NII_Subscription':ratio({'nii'}),'RII_Subscription':ratio({'retail'}),'Total_Subscription':total['applied_shares']/total['reserved_shares'],
                     'source_url':meta['url'],'source_sha256':actual,'source_last_modified_utc':modified.isoformat(),'prediction_asof_utc':asof.astimezone(timezone.utc).isoformat(),
                     'observed_at':meta['checked_utc'],'source_page':2,'pricing_source_page':1,'amount_source_page':1,
                     'definition':'gross pre-rejection bids; QIB includes anchor; total includes reservations'}
        else:
            result=read(cache/'extracted/recovered-AASTHA.json' if symbol=='AASTHA' else old/'extracted/CORDELIA.json')
            feature=result['feature'];counts=result['counts']
            method='Primary table extraction checked against rendered table'
            if symbol=='AASTHA':extra['initial_offer_classification']='Official advertisement register confirms Main Board IPO; headline says PUBLIC OFFERING rather than INITIAL PUBLIC OFFER'
            else:
                feature['ISIN']='INE0LZF01013'
                extra={'identity_mapping':{'historical_isin':'INE0LZF01013','current_isin':'INE0LZF01039','effective_date':'2026-08-25',
                       'reason':'Official clearing circular CMPT75889 explicitly records old ISIN; CML75908 corrects stock split effective date',
                       'official_sources':[r for r in read(cache/'auxiliary_sources.json') if r['name'].startswith('CORDELIA')]}}
                item['current_isin']=item['isin'];item['isin']=feature['ISIN']
        date=feature['Listing Date'];price_raw=(old/'prices'/f"{date.replace('-','')}.zip").read_bytes()
        price_sources={r['listing_date']:r for r in read(old/'price_downloads.json')};price_meta=price_sources[date]
        require(hashlib.sha256(price_raw).hexdigest()==price_meta['sha256'],'Recovery bhavcopy hash mismatch')
        outcome={**extract_price(price_raw,feature),'source_url':price_meta['url'],'source_sha256':price_meta['sha256']}
        new_features.append(feature);new_counts.extend(counts);new_outcomes.append(outcome);new_metadata.append(meta)
        reviews.append({'symbol':symbol,'source_sha256':actual,'review_date':'2026-12-10','method':method,
                        'subscription_page':2,'pricing_page':1,'amount_page':1,'opening_page':1 if symbol=='PNGSREVA' else 2,
                        'manual_features':feature if symbol in MANUAL else None,'manual_counts':counts if symbol in MANUAL else None,**extra})
    validate_features(pd.DataFrame(new_features),pd.DataFrame(new_counts),{r['symbol']:r for r in new_metadata})
    for name,rows in [('features.csv',new_features),('subscription_counts.csv',new_counts),('outcomes.csv',new_outcomes)]:
        existing=pd.read_csv(folder/name);require(set(existing.symbol).isdisjoint(r['symbol'] for r in rows),'Recovery already published')
        # Append in the original schema, preserving all original rows byte-for-byte.
        with (folder/name).open('a',encoding='utf-8',newline='') as output:pd.DataFrame(rows).reindex(columns=existing.columns).to_csv(output,index=False,header=False,lineterminator='\n')
    accepted={r['symbol'] for r in new_features}
    exclusions=pd.read_csv(folder/'exclusions.csv');exclusions=exclusions.loc[~exclusions.symbol.isin(accepted)].copy()
    reasons={
      'ACEVECTOR':'Final price is visible in rendered notice, but summary qualifies counts as considering only valid bids; gross-definition ambiguity remains',
      'SONA':'Small NII reserved count printed as 715,00 conflicts with ratio and category sum; 715,000 is arithmetically implied but lacks independently verified official correction',
      'SRTL':'Several printed gross category ratios contradict applied/reserved counts; independent corrected primary notice required',
      'GERMAN':'Official basis notice provides anchor allocation but not independently reconciled gross anchor demand',
      'XTRANET':'Official basis notice provides anchor allocation but not independently reconciled gross anchor demand'}
    exclusions['reason']=exclusions.symbol.map(reasons);require(exclusions.reason.notna().all(),'Missing unresolved disposition')
    exclusions.to_csv(folder/'exclusions.csv',index=False,lineterminator='\n')
    census=read(folder/'coverage_register.json')
    for r in census:
        if r.get('canonical_symbol') in accepted:
            r['status']='reviewed_coverage_extension'
            if r['canonical_symbol']=='CORDELIA':r.update(isin='INE0LZF01013',current_isin='INE0LZF01039',identity_method='dated official corporate-action mapping plus current master company/listing date')
    dump('candidate_registry.json',registry);dump('coverage_register.json',census)
    prices=read(folder/'price_sources.json')
    all_prices={r['listing_date']:r for r in read(old/'price_downloads.json')}
    for f in new_features:prices[f['Listing Date']]=all_prices[f['Listing Date']]
    dump('price_sources.json',prices)
    dump('publication_metadata.json',read(folder/'publication_metadata.json')+new_metadata)
    dump('source_reviews.json',{'review_date':'2026-12-10','accepted':reviews,'unresolved':[{'symbol':s,'reason':reason} for s,reason in reasons.items()],
                              'additional_attempts':{'SONA_price_band':read(cache/'SONA-priceband-metadata.json'),'fresh_basis_downloads':read(cache/'recovery_downloads.json')}})
    manifest=read(folder/'manifest.json');frame=pd.read_csv(folder/'features.csv')
    manifest.update(new_accepted=len(frame),new_excluded=len(exclusions),reviewed_source_hashes=sorted(set(frame.source_sha256)))
    manifest['sha256']['source_reviews.json']=''
    manifest['sha256']={name:hashlib.sha256((folder/name).read_bytes()).hexdigest() for name in manifest['sha256']}
    dump('manifest.json',manifest)
    print(f'Recovered {len(accepted)}; remaining exclusions {len(exclusions)}')


if __name__=='__main__':recover()
