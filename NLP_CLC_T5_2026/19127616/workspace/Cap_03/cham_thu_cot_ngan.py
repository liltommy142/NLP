"""Diagnostic comparison on fixed pages and the same Vietnamese control as prior pilot."""
import json
from pathlib import Path
from ra_ocr_gpu import reading_score,chars,ReadingTable,NomAlignConfig,clean_page,PAGES
HERE=Path(__file__).resolve().parent;ROOT=HERE/'09_Thu_cot_ngan'
table=ReadingTable.from_paths([HERE/'02_Doi_chieu/dict/nom_readings.json']);cfg=NomAlignConfig(mode='phonetic')
pages=[]
for page in PAGES:
    data=json.loads((ROOT/f'{page-1:03}.json').read_text(encoding='utf-8'));viet,_=clean_page('VIET',333-page,[])
    scores={}
    for count in [1,2,3]:
        han=''.join(chars(next(v for v in b['variants'] if v['segments']==count)['transcription']) for b in data['boxes'])
        scores[str(count)]=reading_score(han,viet,table,cfg)
    pages.append({'nom_pdf':page,'viet_pdf':333-page,'scores':scores})
aggregate={}
for count in ['1','2','3']:
    values=[p['scores'][count] for p in pages]
    aggregate[count]={'pages':len(values),'nom_chars':sum(s['nom_chars'] for s in values),
      'matches':sum(s['exact_reading_matches'] for s in values),
      'ratio':sum(s['exact_reading_matches'] for s in values)/sum(max(s['nom_chars'],s['viet_tokens']) for s in values)}
result={'pages':pages,'aggregate_by_segments':aggregate,'cer':None,'promoted_to_main_data':False,
  'metric':'Exact dictionary-reading matches, not OCR accuracy. Same original Vietnamese OCR control as prior pilot, including its known defects.',
  'decision':'Trial only. Rare-glyph confusion remains; no automatic replacement or label completion.'}
(ROOT/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(aggregate,ensure_ascii=False))
