"""Conservative definition audit across every reviewed cohort using original cached bytes.

Requires optional PyMuPDF for primary-text inspection. Preserves frozen data and
records ambiguous wording separately; no listing outcome is used by this audit.
"""
from pathlib import Path
import hashlib
import io
import json
import re
import zipfile
import pandas as pd
import pymupdf

ROOT=Path(__file__).resolve().parents[1]
FOLDERS=['evaluation_2026','verified_extension','coverage_2026','verified_training']
PATTERN=re.compile(r'(?:before|prior to)\s*(?:technical\s*)?rejections\s*considering\s*only\s*valid\s*bids',re.I)


def run():
    inventory=[];flags=[]
    for cohort in FOLDERS:
        folder=ROOT/'data'/cohort;frame=pd.read_csv(folder/'features.csv')
        for row in frame.to_dict('records'):
            symbol=row['symbol'];member=None
            if cohort=='evaluation_2026':
                file=ROOT.parent/'ipo-verify/work/source-discovery/source-cache'/(hashlib.sha256(row['source_url'].encode()).hexdigest()[:20]+'.pdf')
            elif cohort=='verified_extension':file=ROOT/'work/uncertainty-source/pdfs'/f'{symbol}.pdf'
            elif cohort=='coverage_2026':
                file=ROOT/'work/coverage-source/pdfs'/f'{symbol}.pdf'
                if symbol=='HTEL':
                    file=ROOT/'work/v4-source/pdfs/HTEL-basis-0.zip'
                    member='Business Standard English  HY TECH IPO.pdf'
            else:
                meta=json.loads((ROOT/'work/v4-source/metadata'/f'{symbol}.json').read_text(encoding='utf-8-sig'))
                file=ROOT/'work/v4-source'/meta['file']
                member=row.get('source_member')
                if pd.isna(member):member=None
            raw=file.read_bytes()
            assert hashlib.sha256(raw).hexdigest()==row['source_sha256'],symbol+' source hash mismatch'
            if member:
                with zipfile.ZipFile(io.BytesIO(raw)) as z:raw=z.read(member)
            doc=pymupdf.open(stream=raw,filetype='pdf')
            page_flags=[];text_length=0
            for page_number,page in enumerate(doc,1):
                text=' '.join(page.get_text().split());text_length+=len(text)
                match=PATTERN.search(text)
                if match:page_flags.append({'source_page':page_number,'phrase':match.group()})
            record={'cohort':cohort,'symbol':symbol,'isin':row['ISIN'],'year':int(row['Listing Date'][:4]),
                    'source_url':row['source_url'],'source_sha256':row['source_sha256'],
                    'status':'ambiguous_valid_bid_qualifier' if page_flags else 'manual_scan_review' if symbol in {'BCSSL','BLEL','PNGSREVA','HTEL','SHAHINVEST'} else 'no_ambiguous_qualifier_detected'}
            if not text_length and record['status']!='manual_scan_review':raise ValueError('Unreviewed textless source: '+symbol)
            inventory.append(record)
            if page_flags:flags.append({**record,'evidence':page_flags,'reason':'Pre-rejection summary qualified as considering only valid bids; gross-definition ambiguity, not proof of an erroneous count'})
    output=ROOT/'data/definition_review';output.mkdir(exist_ok=True)
    def dump(name,value):(output/name).write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n',encoding='utf-8',newline='\n')
    dump('inventory.json',inventory);dump('flags.json',flags)
    dump('manifest.json',{'review_date':'2026-12-10','method':'Exact source bytes checked; primary PDF text scanned for the specific valid-bid qualifier; five scan-based recoveries retain manual rendered review',
                         'policy':'Preserve original study inputs and results, flag uncertainty explicitly, exclude flagged identities from every challenger phase',
                         'reviewed_n':len(inventory),'flagged_n':len(flags),'unflagged_n':len(inventory)-len(flags),
                         'limitations':['Phrase audit is conservative and is not a complete semantic proof of gross counts',
                                        'Absence of this phrase does not independently certify every source definition'],
                         'feature_sha256':{c:hashlib.sha256((ROOT/'data'/c/'features.csv').read_bytes()).hexdigest() for c in FOLDERS},
                         'sha256':{n:hashlib.sha256((output/n).read_bytes()).hexdigest() for n in ['inventory.json','flags.json']}})
    print(json.dumps({'reviewed':len(inventory),'flagged':[(r['symbol'],r['year']) for r in flags]},indent=2))


if __name__=='__main__':run()
