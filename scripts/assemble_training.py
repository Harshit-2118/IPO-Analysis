"""Assemble the reviewed historical cohort from the local official-source cache.

Downloads and PDF parsing are deliberately separate from canonical publication.
The review receipt records the actual accepted source hashes, not a parser flag.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from verify_2026_sources import extract_price, require, validate_features

REVIEW_EXCLUSIONS = {
    'ORKLAINDIA': 'Anchor paragraph reports 2,901,920 shares demanded but 6,843,900 allocated; independent correction required',
    'LENSKART': 'Summary qualifies pre-rejection counts as considering only valid bids; gross-definition ambiguity',
    'PWL': 'Summary qualifies pre-rejection counts as considering only valid bids; gross-definition ambiguity',
}
for _symbol in ['EXICOM','TBOTEK','DEEDEV','URBANCO','SAATVIKGL','CANHLIFE','STUDDS','PINELABS','TENNIND','PARKHOSPS']:
    REVIEW_EXCLUSIONS[_symbol]='Primary PDF text qualifies pre-rejection summary as considering only valid bids; gross-definition ambiguity'


def assemble(cache, destination):
    def read(path):
        return json.loads(path.read_text(encoding='utf-8-sig'))
    registry = read(cache/'candidate_registry.json')
    reviewed=read(ROOT/'data/verified_training/review.json')
    approved_hashes=set(reviewed['reviewed_source_hashes'])
    features, counts, outcomes, metadata, exclusions, classifications = [], [], [], [], [], []
    prices = {}
    for candidate in registry:
        symbol = candidate['symbol']
        source = cache/'extracted'/f'{symbol}.json'
        result = read(source) if source.exists() else {'error': 'No downloaded admissible primary notice'}
        reason = REVIEW_EXCLUSIONS.get(symbol) or result.get('error')
        if not reason:
            feature = result['feature']
            meta = read(cache/'metadata'/f'{symbol}.json')
            raw = (cache/meta['file']).read_bytes()
            require(hashlib.sha256(raw).hexdigest() == feature['source_sha256'] == meta['sha256'], 'Primary source hash mismatch')
            require(feature['source_sha256'] in approved_hashes,'Source needs a new explicit rendered review receipt')
            date = feature['Listing Date']
            price_meta = read(cache/'price_metadata'/f'{date}.json')
            raw_price = (cache/'prices'/f"{date.replace('-', '')}.zip").read_bytes()
            require(hashlib.sha256(raw_price).hexdigest() == price_meta['sha256'], 'Price hash mismatch')
            price = extract_price(raw_price, feature)
            features.append(feature)
            counts.extend(result['counts'])
            outcomes.append({**price, 'source_url': price_meta['url'], 'source_sha256': price_meta['sha256']})
            metadata.append(meta)
            prices[date] = price_meta
            classifications.append({'symbol': symbol, 'source_sha256': feature['source_sha256'], **result['classification_evidence']})
        else:
            exclusions.append({'symbol': symbol, 'year': candidate['year'], 'reason': reason})
    frame = pd.DataFrame(features).sort_values(['Listing Date', 'symbol'])
    validate_features(frame, pd.DataFrame(counts), {r['symbol']: r for r in metadata})
    destination.mkdir(parents=True, exist_ok=True)
    def dump(name, value):
        (destination/name).write_text(json.dumps(value, indent=2, ensure_ascii=False)+'\n', encoding='utf-8', newline='\n')
    for name, value in [('features.csv', frame), ('subscription_counts.csv', pd.DataFrame(counts)),
                        ('outcomes.csv', pd.DataFrame(outcomes)), ('exclusions.csv', pd.DataFrame(exclusions))]:
        value.to_csv(destination/name, index=False, lineterminator='\n')
    (destination/'identity_snapshot.csv').write_bytes((cache/'identity_snapshot.csv').read_bytes())
    for name, value in [('candidate_registry.json', registry), ('publication_metadata.json', metadata),
                        ('price_sources.json', prices), ('classification_evidence.json', classifications),
                        ('register_sources.json', read(cache/'source_metadata.json'))]:
        dump(name, value)
    require(set(frame.source_sha256)==approved_hashes,'Reproduction changed the reviewed source cohort')
    dump('review.json', reviewed)
    names = sorted(p.name for p in destination.iterdir() if p.name != 'manifest.json')
    dump('manifest.json', {'version': 1, 'review_status': 'reviewed', 'scope': '2023–2024 current NSE master identities plus officially classified 2025 Main Board IPOs; excludes original verified extension identities',
                           'candidate_n': len(registry), 'accepted_n': len(frame), 'excluded_n': len(exclusions),
                           'year_counts': {str(k): int(v) for k,v in pd.to_datetime(frame['Listing Date']).dt.year.value_counts().sort_index().items()},
                           'universe_complete': False,
                           'limitations': ['Current-master survivor selection', 'Primary archive availability selection', 'NSE scope excludes BSE-only listings; not the complete Indian IPO universe'],
                           'reviewed_source_hashes': sorted(set(frame.source_sha256)),
                           'sha256': {n: hashlib.sha256((destination/n).read_bytes()).hexdigest() for n in names}})
    print(f'Published {len(frame)} accepted / {len(registry)} candidates')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=ROOT/'data/verified_training')
    args = parser.parse_args()
    assemble(args.cache, args.output)
