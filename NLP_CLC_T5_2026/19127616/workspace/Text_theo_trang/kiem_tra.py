"""Verify page coverage, source links and preservation of already reviewed text."""
import hashlib,json
from pathlib import Path
H=Path(__file__).resolve().parent;W=H.parent
def read(p):return json.loads(p.read_text(encoding='utf-8'))
index=read(H/'index.json');assert len(index)==533
assert len({(x['cap'],x['side'],x['pdf_page']) for x in index})==533
for x in index:
 assert Path(x['source_image']).is_file()
 assert Path(x['text_file']).is_file()
 for v in x['raw_sources'].values():assert hashlib.sha256(Path(v['path']).read_bytes()).hexdigest()==v['sha256']
pages=[];columns=0;blank=[]
for p in range(169,327):
 a=read(W/f'Cap_03/07_OCR_GPU/Paddle_Cot_v2/{p-1:03}.json')
 b=read(W/f'Cap_03/07_OCR_GPU/Cot_doc_v2/{p-1:03}.json')
 assert a['pdf_page']==p and len(a['boxes'])==len(b['boxes'])
 for i,(got,src) in enumerate(zip(a['boxes'],b['boxes'],strict=True),1):
  assert got['image']==src['image'] and got['points']==src['points']
  if not got['transcription'].strip():blank.append([p,i])
 columns+=len(a['boxes']);pages.append(p)
canonical=read(W/'Cai_tien_quy_trinh/candidates.json')
reviewed=[x for x in index if x['cap']=='Cap_03' and x['side']=='NOM' and x['status'].startswith('AI_')]
for x in reviewed:
 selected=[r for r in canonical if r['cap']=='Cap_03' and r.get('manual_nom_image_review') and r['source_pages']['han']==[x['pdf_page']]]
 assert ''.join(r['han'] for r in selected).replace('\n','')==Path(x['text_file']).read_text(encoding='utf-8').replace('\n','')
result={'page_coverage_pass':True,'source_links_pass':True,'raw_hashes_pass':True,
 'reviewed_text_conservation_pass':True,'all_pages':len(index),'cap03_paddle_pages':len(pages),
 'cap03_paddle_columns':columns,'blank_ocr_columns':blank,'reviewed_nom_pages':len(reviewed),
 'quality_gate_pass':False,'note':'Coverage and conservation checks do not certify OCR accuracy. Unreviewed text remains raw.'}
(H/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False))
