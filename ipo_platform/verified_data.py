"""Audit canonical primary-source extension facts without requiring PDF/network access."""
import hashlib
import json
from pathlib import Path
import pandas as pd
from verify_2026_sources import validate_features, require
from verify_exchange_reference import normalized_company

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'data/verified_extension'


def load_extension(folder=FOLDER):
    manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    require(manifest.get('review_status')=='reviewed','Extension requires completed rendered-table review')
    for name,expected in manifest['sha256'].items():
        require(hashlib.sha256((folder/name).read_bytes()).hexdigest()==expected,f'Verified extension snapshot changed: {name}')
    features=pd.read_csv(folder/'features.csv')
    require(set(features.source_sha256)==set(manifest.get('reviewed_source_hashes',[])),
            'Rendered review does not cover every accepted source hash')
    for field in ['source_page','pricing_source_page','amount_source_page']:
        require(features[field].ge(1).all() and features[field].eq(features[field].astype(int)).all(),
                f'Invalid primary page locator: {field}')
    counts=pd.read_csv(folder/'subscription_counts.csv')
    metadata={row['symbol']:row for row in json.loads((folder/'publication_metadata.json').read_text(encoding='utf-8'))}
    validate_features(features,counts,metadata)
    registry=json.loads((folder/'candidate_registry.json').read_text(encoding='utf-8'))
    exclusions=pd.read_csv(folder/'exclusions.csv')
    require(set(features.symbol).isdisjoint(exclusions.symbol),'Included and excluded candidates overlap')
    require(set(features.symbol)|set(exclusions.symbol)=={r['symbol'] for r in registry},'Unreported source candidate')
    identities=pd.read_csv(folder/'identity_snapshot.csv')
    identities.columns=identities.columns.str.strip()
    for row in features.to_dict('records'):
        match=identities.loc[identities['ISIN NUMBER'].eq(row['ISIN'])]
        require(len(match)==1,'Ambiguous exchange identity')
        official=match.iloc[0]
        require(normalized_company(official['NAME OF COMPANY'])==normalized_company(row['Company']),'Primary identity mismatch')
        require(pd.to_datetime(official['DATE OF LISTING'],format='%d-%b-%Y')==pd.Timestamp(row['Listing Date']),'Official listing date mismatch')
    from evaluate_2026 import validate_outcomes
    outcomes=pd.read_csv(folder/'outcomes.csv')
    sources=json.loads((folder/'price_sources.json').read_text())
    data=validate_outcomes(features,outcomes,sources)
    require(data['Listing Date'].dt.year.isin([2024,2025]).all(),'Unexpected extension period')
    require(not data.ISIN.duplicated().any(),'Duplicate verified security')
    # Conservative end-of-listing-day convention; no claim of first historical release.
    data['label_available_at']=(data['Listing Date'].dt.tz_localize('Asia/Kolkata')+pd.Timedelta(days=1)-pd.Timedelta(seconds=1)).dt.tz_convert('UTC')
    data['feature_available_at']=pd.to_datetime(data.prediction_asof_utc,utc=True)
    return data,manifest
