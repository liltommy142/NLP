"""Pilot diagnostics and non-applied character-vote suggestions; no accuracy claim."""
import json
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path
from ocr_nom_align.tokens import is_nom_char,nom_tokens,vi_tokens
from ocr_nom_align.config import NomAlignConfig
from ocr_nom_align.readings import ReadingTable
from ocr_nom_align.diff import classify,pair_cost
from ocr_nom_align.lev import edit_script
from dong_hang import clean_page
HERE=Path(__file__).resolve().parent
ROOT=HERE/'07_OCR_GPU'
PAGES=[326,325,324,270,210,169]

def chars(text):return ''.join(c for c in unicodedata.normalize('NFC',text) if is_nom_char(c))
def reading_score(han,viet,table,cfg):
    nt,vt=nom_tokens(han),vi_tokens(viet)
    _,ops=edit_script(nt,vt,lambda a,b:pair_cost(classify(a,b,table),cfg),cfg.gap_cost)
    counts=Counter('gap' if i is None or j is None else classify(nt[i],vt[j],table) for _,i,j in ops)
    return {'nom_chars':len(nt),'viet_tokens':len(vt),'exact_reading_matches':counts['match'],
            'exact_reading_ratio':counts['match']/max(1,len(nt),len(vt)),'unknown':counts['unknown'],'gaps':counts['gap']}

def aligned_to_reference(reference,other):
    mapped={};insertions=[]
    for tag,i,j,a,b in SequenceMatcher(None,reference,other,autojunk=False).get_opcodes():
        if tag=='equal' or (tag=='replace' and j-i==b-a):
            mapped.update({x:other[a+x-i] for x in range(i,j)})
        elif tag in ['insert','replace']:
            insertions.append({'reference_span':[i,j],'other_text':other[a:b]})
    return mapped,insertions

def main():
    table=ReadingTable.from_paths([HERE/'02_Doi_chieu/dict/nom_readings.json']);cfg=NomAlignConfig(mode='phonetic')
    pages=[];votes=[]
    for page in PAGES:
        viet,_=clean_page('VIET',333-page,[])
        old,_=clean_page('NOM',page,[])
        engines={'tesseract_old':reading_score(chars(old),viet,table,cfg)}
        full=json.loads((ROOT/f'Qwen25/{page-1:03}.json').read_text(encoding='utf-8'))
        engines['qwen_full_page']={**reading_score(chars(full['raw_text']),viet,table,cfg),'truncated':full['truncated']}
        sources={}
        for key,folder in [('tesseract_v2','Tesseract_Cot_v2'),('paddle_v2','Paddle_Cot_v2'),('qwen_columns_v2','Qwen25_Cot_v2')]:
            path=ROOT/f'{folder}/{page-1:03}.json'
            if not path.exists():continue
            data=json.loads(path.read_text(encoding='utf-8'));sources[key]=data
            text=''.join(chars(b['transcription']) for b in data['boxes'])
            engines[key]={**reading_score(text,viet,table,cfg),'columns':len(data['boxes'])}
        geometry=json.loads((ROOT/f'Cot_doc_v2/{page-1:03}.json').read_text(encoding='utf-8'))
        if len(sources)==3:
            assert all(len(d['boxes'])==len(geometry['boxes']) for d in sources.values())
            for index,box in enumerate(geometry['boxes']):
                texts={name:chars(data['boxes'][index]['transcription']) for name,data in sources.items()}
                reference=texts['paddle_v2'];mapped={};insertions={}
                for name,text in texts.items():mapped[name],insertions[name]=aligned_to_reference(reference,text)
                proposed=[];agreements=0;unresolved=0
                for pos,c in enumerate(reference):
                    counts=Counter(mapping[pos] for mapping in mapped.values() if pos in mapping)
                    chosen,n=counts.most_common(1)[0]
                    if n>=2:agreements+=1
                    else:unresolved+=1
                    proposed.append({'reference_pos':pos,'reference_char':c,'suggested_char':chosen if n>=2 else None,'votes':dict(counts),'reviewed':False})
                votes.append({'nom_pdf':page,'column':index+1,'points':box['points'],'texts':texts,
                              'reference_engine':'paddle_v2','agreement_positions':agreements,'unresolved_positions':unresolved,
                              'proposals':proposed,'unresolved_insertions':insertions,'applied':False})
        pages.append({'nom_pdf':page,'viet_pdf':333-page,'frame':geometry['frame'],'geometry_columns':len(geometry['boxes']),'engines':engines})
    aggregate={}
    for engine in sorted({e for p in pages for e in p['engines']}):
        selected=[p['engines'][engine] for p in pages if engine in p['engines']]
        denominator=sum(max(s['nom_chars'],s['viet_tokens']) for s in selected)
        aggregate[engine]={'pages':len(selected),'nom_chars':sum(s['nom_chars'] for s in selected),
                           'exact_reading_matches':sum(s['exact_reading_matches'] for s in selected),
                           'exact_reading_ratio':sum(s['exact_reading_matches'] for s in selected)/max(1,denominator)}
    result={'pilot_pages':len(pages),'pages':pages,'aggregate':aggregate,'column_records':len(votes),
            'lab_access':'Bearer token required; user confirmed no access. No bypass attempted.',
            'cer':None,'cer_reason':'No independently reviewed gold transcription yet.',
            'quality_gate_pass':False,'promoted_to_main_data':False,
            'decision':'Giữ kết quả thử và gợi ý voting để rà ảnh; chưa tự thay dữ liệu chính hoặc mở rộng toàn sách.',
            'metric_warning':'Exact reading ratio and engine voting are diagnostics, not OCR accuracy or sentence alignment accuracy.'}
    (ROOT/'pilot_report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    (ROOT/'voting_columns.json').write_text(json.dumps(votes,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'aggregate':aggregate,'columns':len(votes),'quality_gate_pass':False},ensure_ascii=False),flush=True)
if __name__=='__main__':main()
