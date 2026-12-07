"""Compare OCR trial without promoting it to accepted text."""
import json
from collections import Counter
from pathlib import Path
from ocr_nom_align.config import NomAlignConfig
from ocr_nom_align.diff import classify, pair_cost
from ocr_nom_align.lev import edit_script
from ocr_nom_align.readings import ReadingTable
from ocr_nom_align.tokens import nom_tokens,vi_tokens,is_nom_char
from dong_hang import clean_page
HERE=Path(__file__).resolve().parent
table=ReadingTable.from_paths([HERE/'02_Doi_chieu/dict/nom_readings.json'])
cfg=NomAlignConfig(mode='phonetic')
results=[]
for file in sorted((HERE/'06_Cai_tien/ocr_paddle').glob('*.json'),reverse=True):
    data=json.loads(file.read_text(encoding='utf-8'))
    page=data['pdf_page']
    viet,_=clean_page('VIET',333-page,[])
    tess,_=clean_page('NOM',page,[])
    paddle=''.join(c for b in data['boxes'] for c in b['transcription'] if is_nom_char(c) or c in '。，、；：！？')
    comparison={}
    engines=[('tesseract',tess),('paddleocr_trial',paddle)]
    nomna_file=HERE/f'06_Cai_tien/ocr_nomna/{page-1:03}.json'
    if nomna_file.exists():
        nomna=json.loads(nomna_file.read_text(encoding='utf-8'))
        text=''.join(c for b in nomna['boxes'] for c in b['transcription'] if is_nom_char(c) or c in '。，、；：！？')
        engines.append(('nomna_trial',text))
    for engine,han in engines:
        nt,vt=nom_tokens(han),vi_tokens(viet)
        cost,ops=edit_script(nt,vt,lambda a,b:pair_cost(classify(a,b,table),cfg),cfg.gap_cost)
        counts=Counter('gap' if i is None or j is None else classify(nt[i],vt[j],table) for _,i,j in ops)
        comparison[engine]={'nom_chars':len(nt),'viet_tokens':len(vt),'exact_reading_matches':counts['match'],
                            'exact_reading_ratio':counts['match']/max(len(nt),len(vt)),
                            'unknown_matches':counts['unknown'],'gaps':counts['gap'],'cost':cost}
    comparison.update(nom_pdf=page,viet_pdf=333-page)
    results.append(comparison)
report={'pilot_pages':len(results),'results':results,'promoted_to_source':False,
        'decision':'Chưa thay OCR gốc. Chỉ số khớp âm phụ thuộc từ điển và dóng hàng, chưa thay được CER trên bản chép chuẩn.',
        'quality_gate_pass':False,'next_requirement':'Cần bản chép chuẩn Nôm đối chiếu ảnh để đánh giá OCR và mô hình phù hợp Nôm nếu mẫu chưa đạt.'}
(HERE/'06_Cai_tien/ocr_comparison.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
