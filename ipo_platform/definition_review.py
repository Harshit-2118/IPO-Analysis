"""Keep later source-definition concerns explicit without rewriting frozen studies."""
import hashlib
import json
from pathlib import Path
import pandas as pd
from verify_2026_sources import require

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'data/definition_review'


def load_review(folder=FOLDER):
    manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    require(set(manifest['sha256'])=={'inventory.json','flags.json'},'Incomplete definition audit')
    for name,expected in manifest['sha256'].items():
        require(hashlib.sha256((folder/name).read_bytes()).hexdigest()==expected,'Definition evidence changed: '+name)
    inventory=json.loads((folder/'inventory.json').read_text(encoding='utf-8'))
    flags=json.loads((folder/'flags.json').read_text(encoding='utf-8'))
    require(len(inventory)==manifest['reviewed_n'] and len(flags)==manifest['flagged_n'],'Definition audit count mismatch')
    require(len({r['isin'] for r in inventory})==len(inventory),'Duplicate definition-audit identity')
    facts={}
    require(set(manifest['feature_sha256'])=={'evaluation_2026','verified_extension','coverage_2026','verified_training'},'Incomplete definition cohort scope')
    for cohort,expected in manifest['feature_sha256'].items():
        file=ROOT/'data'/cohort/'features.csv'
        require(hashlib.sha256(file.read_bytes()).hexdigest()==expected,'Definition review source cohort changed')
        for row in pd.read_csv(file).to_dict('records'):
            require(row['ISIN'] not in facts,'Definition review cohorts overlap')
            facts[row['ISIN']]={**row,'cohort':cohort}
    require(set(facts)=={r['isin'] for r in inventory},'Incomplete definition-review inventory')
    for r in inventory:
        f=facts[r['isin']]
        require((r['symbol'],r['source_sha256'],r['source_url'],r['cohort'])==(f['symbol'],f['source_sha256'],f['source_url'],f['cohort']),'Definition source identity mismatch')
    require({r['isin'] for r in inventory if r['status']=='ambiguous_valid_bid_qualifier'}=={r['isin'] for r in flags},'Definition flags disagree with inventory')
    require(len({r['isin'] for r in flags})==len(flags),'Duplicate definition flag')
    for r in flags:
        require(r['source_sha256']==facts[r['isin']]['source_sha256'] and bool(r['evidence']),'Unbound definition flag')
    return inventory,flags,manifest


def eligible_phases(history,evaluation):
    inventory,flags,manifest=load_review()
    excluded={r['isin'] for r in flags}
    fitting=history.loc[~history.ISIN.isin(excluded)].copy()
    test=evaluation.loc[~evaluation.ISIN.isin(excluded)].copy()
    summary={'reviewed_records_n':len(inventory),'flagged_n':len(flags),
             'historical_excluded_n':len(history)-len(fitting),'evaluation_excluded_n':len(evaluation)-len(test),
             'inventory_manifest':manifest,'flags':flags,
             'policy':'Flagged records are excluded from every challenger phase. Original study data and metrics are preserved with explicit caveats.'}
    return fitting,test,summary
