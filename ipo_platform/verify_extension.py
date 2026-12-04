"""Audit committed evidence; optionally re-download/re-extract accepted NSE sources.

Never overwrite canonical facts or grant manual review status automatically.
"""
import argparse
import hashlib
import json
import math
import pandas as pd
from pathlib import Path
from .verified_data import FOLDER, load_extension
from verify_2026_sources import source_bytes, extract_price, require
from predictive_analysis import FEATURES


def verify(cache=None, reextract=False):
    data,manifest=load_extension()
    if cache is None:
        return {'accepted':len(data),'by_year':manifest['accepted_by_year'],'mode':'offline_canonical_audit'}
    cache=Path(cache)
    metadata={r['symbol']:r for r in json.loads((FOLDER/'publication_metadata.json').read_text(encoding='utf-8'))}
    counts=pd.read_csv(FOLDER/'subscription_counts.csv')
    for row in data.to_dict('records'):
        pdf=source_bytes(row['source_url'],cache,row['source_sha256'])
        source_row={**row,'Listing Date':row['Listing Date'].date().isoformat()}
        price=extract_price(source_bytes(row['source_url_price'],cache,row['source_sha256_price']),source_row)
        require(math.isclose(price['listing_close'],row['listing_close']),f"Listing close changed: {row['symbol']}")
        if reextract:
            from .extract_notice import extract_notice
            path=cache/(hashlib.sha256(row['source_url'].encode()).hexdigest()[:20]+'.pdf')
            item={'symbol':row['symbol'],'company':row['Company'],'isin':row['ISIN'],'listing_date':row['Listing Date'].date().isoformat()}
            extracted=extract_notice(path,item,metadata[row['symbol']])
            for field in FEATURES+['source_page','pricing_source_page','amount_source_page']:
                require(math.isclose(extracted['feature'][field],row[field],rel_tol=1e-10),f"Extraction changed: {row['symbol']}/{field}")
            canonical=counts.loc[counts.symbol.eq(row['symbol'])]
            columns=['role','applied_shares','reserved_shares','source_page']
            expected=sorted(tuple(r[k] for k in columns) for r in canonical.to_dict('records'))
            actual=sorted(tuple(r[k] for k in columns) for r in extracted['counts'])
            require(actual==expected,f"Extracted category counts changed: {row['symbol']}")
    return {'accepted':len(data),'mode':'source_hashes_prices_and_extraction' if reextract else 'source_hashes_and_prices'}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-cache',type=Path,help='Opt in to official-source retrieval; cached bytes must match committed hashes')
    parser.add_argument('--reextract',action='store_true',help='Also require optional PDF dependencies and compare extracted features')
    args=parser.parse_args()
    if args.reextract and args.source_cache is None:parser.error('--reextract requires --source-cache')
    print(json.dumps(verify(args.source_cache,args.reextract),indent=2))
