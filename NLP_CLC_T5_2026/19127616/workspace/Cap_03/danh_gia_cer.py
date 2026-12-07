"""Compare column OCR to explicit image transcriptions, without silently using OCR as gold."""
import argparse
import hashlib
import json
import unicodedata
from pathlib import Path
HERE=Path(__file__).resolve().parent
PILOT=HERE/'07_OCR_GPU'
OUT=HERE/'08_Tham_dinh'

def normalized(text):
    # Exact code points: no simplified/traditional conversion or dictionary repair.
    return ''.join(c for c in unicodedata.normalize('NFC',text)
                   if not c.isspace() and unicodedata.category(c)[0] not in 'PZ')

def distance(reference,hypothesis):
    previous=list(range(len(hypothesis)+1))
    for i,a in enumerate(reference,1):
        current=[i]
        for j,b in enumerate(hypothesis,1):
            current.append(min(previous[j]+1,current[-1]+1,previous[j-1]+(a!=b)))
        previous=current
    return previous[-1]

def initialize():
    OUT.mkdir(parents=True,exist_ok=True)
    # Direct visual reading of six displayed column crops. A square explicitly
    # means an unresolved glyph, not a character inferred from Vietnamese.
    texts={
      (326,2):'□□仍斫魔鬼排達濫垠阻仍几別悼罪磊命□固意悶除改',
      (325,5):'魔鬼□因為事氏埃悶塊斫□許尼□仍斫恪□□□段暑時',
      (324,1):'形仁德皮外濫正仁德實麻惡苓德主丕悶助朱塊事忌命□',
      (270,9):'魔鬼庄恪之如昆□恒伶麻濫書些連欺奴□□些□侍沒塘',
      (210,1):'欺傷天□□為□□德主丕罪等□□□□重無窮得庄沛忌□',
      (169,6):'特擬宜代代麻渚亞綿'
    }
    records=[]
    for (page,column),text in texts.items():
        geometry=json.loads((PILOT/f'Cot_doc_v2/{page-1:03}.json').read_text(encoding='utf-8'))
        box=geometry['boxes'][column-1]
        records.append({'pdf_page':page,'column':column,'image':box['image'],'points':box['points'],
          'image_sha256':hashlib.sha256(Path(box['image']).read_bytes()).hexdigest(),
          'reference_text':text,'status':'AI_IMAGE_READ_PROVISIONAL' if '□' not in text else 'DRAFT_UNRESOLVED_GLYPHS',
          'reviewer':'AI assistant, direct image inspection; not an independent human grade',
          'independent_adjudication':False,
          'note':'Draft only. Ambiguous glyphs remain squares. Do not use the Vietnamese transcription to invent glyphs.'})
    target=OUT/'tham_chieu_cot.json'
    if target.exists():raise FileExistsError('Keep existing review edits; initialization is non-destructive.')
    target.write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')

def evaluate(reference_file):
    records=json.loads(reference_file.read_text(encoding='utf-8'))
    measured=[];skipped=[]
    engines={'tesseract':'Tesseract_Cot_v2','paddle':'Paddle_Cot_v2','qwen':'Qwen25_Cot_v2'}
    for ref in records:
        assert hashlib.sha256(Path(ref['image']).read_bytes()).hexdigest()==ref['image_sha256']
        text=normalized(ref['reference_text'])
        if not text or '□' in text or ref['status'] not in ('AI_IMAGE_READ_PROVISIONAL','ADJUDICATED_FROM_IMAGE'):
            skipped.append({'page':ref['pdf_page'],'column':ref['column'],'reason':'Reference incomplete or unreviewed; excluded, not guessed.'});continue
        for name,folder in engines.items():
            data=json.loads((PILOT/f'{folder}/{ref["pdf_page"]-1:03}.json').read_text(encoding='utf-8'))
            box=data['boxes'][ref['column']-1]
            assert box['points']==ref['points'],'OCR and reference must use the same crop.'
            hypothesis=normalized(box['transcription']);edits=distance(text,hypothesis)
            measured.append({'engine':name,'page':ref['pdf_page'],'column':ref['column'],
              'reference':text,'hypothesis':hypothesis,'characters':len(text),'edits':edits,
              'cer_vs_reference':edits/len(text),'reference_independently_adjudicated':ref['independent_adjudication'],
              'reference_status':ref['status']})
    qualified=[r for r in records if r['status']=='ADJUDICATED_FROM_IMAGE' and r['independent_adjudication'] and '□' not in r['reference_text']]
    pages=len({r['pdf_page'] for r in qualified});chars=sum(len(normalized(r['reference_text'])) for r in qualified)
    result={'scope':'Six selected columns on six pages; only complete transcriptions are compared.',
      'normalization':'Unicode NFC, remove whitespace and Unicode punctuation; preserve all original glyph code points.',
      'reference_columns':len(records),'skipped':skipped,'measurements':measured,
      'independently_adjudicated_pages':pages,'independently_adjudicated_characters':chars,
      'full_page_CER':None,'quality_gate_pass':False,'bulk_OCR_replacement_allowed':False,
      'reason':'One short AI-read column is a diagnostic only; five columns contain unresolved glyphs. No representative independent reference exists.',
      'acceptance_design':{'minimum_reference_pages':6,'minimum_reference_characters':1000,
         'note':'Proposed project check, not a proven guarantee: representative image-adjudicated references plus review of omissions and rare glyphs are required.'}}
    OUT.mkdir(exist_ok=True);(OUT/'cer_report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--init',action='store_true');parser.add_argument('--reference',type=Path,default=OUT/'tham_chieu_cot.json');args=parser.parse_args()
    if args.init:initialize()
    evaluate(args.reference)
