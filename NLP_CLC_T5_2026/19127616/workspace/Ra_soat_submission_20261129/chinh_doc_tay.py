"""Apply explicitly supplied corrections after rereading an existing page review."""
import copy,hashlib,json
from pathlib import Path
P=Path(__file__).resolve().parent;W=P.parent

def revise_page(page,columns,notes,evidence=()):
 def read(p):return json.loads(p.read_text(encoding='utf8'))
 def save(p,o):p.write_text(json.dumps(o,ensure_ascii=False,indent=2),encoding='utf8')
 mp=P/f'cap03_{page}_doc_tay.json';meta=read(mp)
 assert [len(c) for c in columns]==meta['column_character_counts']
 oldflat=''.join(meta['columns_right_to_left']);newflat=''.join(columns)
 journal=read(P/'decisions.json');by={d['id']:d for d in journal}
 rows=read(W/'Cai_tien_quy_trinh/candidates.json');canon={r['id']:r for r in rows}
 hist=read(P/'decision_history.json');offset=0
 for item in meta['rows']:
  ident=item['id'];d=by[ident];n=len(item['han']);h=newflat[offset:offset+n];offset+=n
  assert d['changes']['han']==item['han']
  hist.append(dict(reason='Direct source rereading and local glyph/reading comparison.',previous=copy.deepcopy(d)))
  r=canon[ident];r.update(han=d['before']['han'],viet=d['before']['viet'],submission_image_review=False)
  un='□' in h;label=None if un else notes[ident]['label'];flags=notes[ident]['flags']
  d['changes'].update(han=h,source_ocr_unresolved=un)
  d.update(label=label,flags=flags,note=notes[ident]['note'],reviewed_on='2026-11-30')
  for p in evidence:
   path=Path(p);d['evidence'].append(dict(image=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
  item.update(han=h,label=label,flags=flags,source_ocr_unresolved=un)
 assert offset==len(newflat)
 meta['columns_right_to_left']=columns
 save(mp,meta);save(P/'decisions.json',journal);save(P/'decision_history.json',hist);save(W/'Cai_tien_quy_trinh/candidates.json',rows)
 print('Explicit source corrections recorded:',page,len(meta['rows']))
