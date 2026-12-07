"""Compare exact code points only against the complete provisional column."""
import json
from pathlib import Path
from danh_gia_cer import normalized,distance
HERE=Path(__file__).resolve().parent;OUT=HERE/'10_Qwen_doan_ngan'
refs=json.loads((HERE/'08_Tham_dinh/tham_chieu_cot.json').read_text(encoding='utf-8'))
checks=[]
for ref in refs:
    result=json.loads((OUT/f'{ref["pdf_page"]-1:03}_c{ref["column"]:02}.json').read_text(encoding='utf-8'))
    old=json.loads((HERE/f'07_OCR_GPU/Qwen25_Cot_v2/{ref["pdf_page"]-1:03}.json').read_text(encoding='utf-8'))['boxes'][ref['column']-1]
    record={'page':ref['pdf_page'],'column':ref['column'],'pieces':len(result['pieces']),
      'old_characters':len(normalized(old['transcription'])),'new_characters':len(normalized(result['transcription'])),
      'reference_status':ref['status'],'old_cer':None,'new_cer':None}
    if ref['status']=='AI_IMAGE_READ_PROVISIONAL' and '□' not in ref['reference_text']:
        text=normalized(ref['reference_text'])
        record.update(reference_characters=len(text),old_cer=distance(text,normalized(old['transcription']))/len(text),
          new_cer=distance(text,normalized(result['transcription']))/len(text))
    checks.append(record)
report={'scope':'Six selected columns, 16 short strips; no Vietnamese supplied to the model.',
 'checks':checks,'independent_gold_characters':0,'full_page_cer':None,'quality_gate_pass':False,
 'bulk_replacement_allowed':False,'decision':'REJECT_NEW_CONFIGURATION',
 'reason':'Short strips still omit characters and replace rare glyphs or emit simplified code points. The only complete provisional reference is nine characters; its error increased. Other five draft references cannot support CER. Existing dataset is unchanged.'}
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
