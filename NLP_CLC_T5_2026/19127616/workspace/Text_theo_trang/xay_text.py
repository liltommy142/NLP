"""Build a page-first reading workbench, preserving raw engines and reviewed text."""
import csv,hashlib,json
from pathlib import Path
H=Path(__file__).resolve().parent;W=H.parent
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def write(p,s):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s,encoding='utf-8')
def dump(p,x):write(p,json.dumps(x,ensure_ascii=False,indent=2))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def raw_text(p):
 d=load(p);boxes=d if isinstance(d,list) else d.get('boxes',[])
 return '\n'.join(b.get('transcription',b.get('text','')).strip() for b in boxes)
def main():
 index=[]
 decisions=load(W/'Ra_soat_submission_20261129/decisions.json')
 for cap in ['Cap_01','Cap_02','Cap_03']:
  sources=[];base=W/cap
  if cap=='Cap_03':
   for side,folder in [('NOM','NOM'),('VIET','VIET')]:
    pages=range(169,327) if side=='NOM' else range(7,165)
    for page in pages:
     variants={'tesseract':base/f'01_OCR/ocr_tho/{folder}/{page-1:03}.json'}
     if side=='NOM':
      variants.update({engine:base/f'07_OCR_GPU/{engine}/{page-1:03}.json' for engine in ['Paddle_Cot_v2','Tesseract_Cot_v2','Qwen25_Cot_v2']})
     sources.append((side,page,variants))
  else:
   for side,folder,prefix in [('HAN','Han','C'),('VIET','Viet','V')]:
    for p in sorted((base/f'01_OCR/Ket_qua_chay_lai/{folder}').glob('*.json')):
     sources.append((side,int(p.stem[1:]),{'paddle':p}))
  for side,page,variants in sources:
   available={k:p for k,p in variants.items() if p.exists()}
   for engine,p in available.items():
    target=H/f'01_ocr_tho/{cap}/{side}/{page:03}_{engine}.txt'
    write(target,raw_text(p)+'\n')
   reviewed=None
   if cap=='Cap_03':
    nom_page=page if side=='NOM' else 333-page
    metadata=W/f'Ra_soat_submission_20261129/cap03_{nom_page}_doc_tay.json'
    if metadata.exists():
     m=load(metadata)
     page_decisions=[d for d in decisions if d['id'].startswith(f'Cap03.{nom_page}.')]
     if page_decisions and all(not d['changes'].get('source_ocr_unresolved',True) for d in page_decisions):
      if side=='NOM':reviewed='\n'.join(m['columns_right_to_left'])
      else:
       reviewed='\n'.join(d['changes']['viet'] for d in sorted(page_decisions,key=lambda d:int(d['id'].split('.')[-1])))
   preferred='Paddle_Cot_v2' if 'Paddle_Cot_v2' in available else next(iter(available),None)
   stem=H/f'02_ra_anh/{cap}/{side}/{page:03}'
   status='AI_DOC_ANH_CO_GHI_CHU_NGU_CANH' if reviewed is not None else 'OCR_THO_CAN_RA_ANH'
   if reviewed is not None:
    write(stem.with_suffix('.txt'),reviewed+'\n')
   elif preferred:
    target=stem.with_suffix('.txt');previous=stem.with_suffix('.json')
    untouched=not target.exists()
    if target.exists() and previous.exists():
     old=load(previous);old_engine=old.get('preferred_engine')
     old_source=old.get('raw_sources',{}).get(old_engine,{}).get('path')
     untouched=bool(old_source and Path(old_source).exists() and target.read_text(encoding='utf-8')==raw_text(Path(old_source))+'\n')
    if untouched:write(target,raw_text(available[preferred])+'\n')
   source_image=base/f'01_OCR/imgFromPdf/{page-1:03}.png' if cap=='Cap_03' else base/f'01_OCR/imgFromPdf/{side}/{page-1:03}.png'
   row={'cap':cap,'side':side,'pdf_page':page,'status':status,'preferred_engine':preferred,
        'source_image':str(source_image),'image_exists':source_image.exists(),
        'text_file':str(stem.with_suffix('.txt')),
        'raw_sources':{k:{'path':str(p),'sha256':digest(p)} for k,p in available.items()},
        'has_raw_ocr':bool(available),'independent_gold':False}
   dump(stem.with_suffix('.json'),row);index.append(row)
 dump(H/'index.json',index)
 with (H/'hang_doi_ra_anh.csv').open('w',encoding='utf-8-sig',newline='') as f:
  fields=['cap','side','pdf_page','status','preferred_engine','image_exists','text_file','source_image']
  out=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');out.writeheader();out.writerows(index)
 stats={'pages':len(index),'by_cap':{c:sum(x['cap']==c for x in index) for c in ['Cap_01','Cap_02','Cap_03']},
        'ai_reviewed_pages':sum(x['status'].startswith('AI_') for x in index),
        'raw_pages_missing':sum(not x['has_raw_ocr'] for x in index),
        'promoted_to_submission':False,'alignment_rebuilt':False,
        'note':'Raw OCR is not clean text. Reviewed text preserves explicit contextual AI judgments; no independent gold is claimed.'}
 dump(H/'status.json',stats);print(json.dumps(stats,ensure_ascii=False))
 canonical=load(W/'Cai_tien_quy_trinh/candidates.json')
 reviewed_pages={x['pdf_page'] for x in index if x['cap']=='Cap_03' and x['side']=='NOM' and x['status'].startswith('AI_')}
 pairs=[r for r in canonical if r['cap']=='Cap_03' and r.get('source_pages',{}).get('han',[None])[0] in reviewed_pages and r.get('manual_nom_image_review')]
 folder=H/'03_cap_da_doc_anh';folder.mkdir(exist_ok=True)
 with (folder/'Cap_03.tsv').open('w',encoding='utf-8-sig',newline='') as f:
  fields=['Pair_ID','Chinese','Vietnamese','OMISSION','ADDITION','MISSING','Note']
  out=csv.writer(f,delimiter='\t');out.writerow(fields)
  for r in pairs:out.writerow([r['id'],r['han'],r['viet'],*r['flags'],'AI đọc ảnh; phán đoán ngữ cảnh trong nhật ký, không phải gold độc lập.'])
 dump(folder/'status.json',{'pairs':len(pairs),'nom_pages':sorted(reviewed_pages),'all_pages_reviewed':False,'independent_gold':False})
if __name__=='__main__':main()
