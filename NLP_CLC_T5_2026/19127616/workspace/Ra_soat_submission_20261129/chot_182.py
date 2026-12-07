"""Recheck repeated glyphs against directly opened source comparisons."""
import copy,hashlib,json
from pathlib import Path
H=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
jp=H/'decisions.json';ds=read(jp);hp=H/'decision_history.json';hist=read(hp)
note=' So lại nguồn và ảnh so chữ lặp: Người là 𠊚, không phải 得; chữ xem có nét phụ 衤, chọn 袩 như nguồn171/173, sửa bản đọc ban đầu 𫀅. Ảnh/font chỉ trợ giúp xác định nét, không phải kiểm định độc lập.'
image=H/'173_xem_cross_page.png';ev={'image':str(image),'sha256':hashlib.sha256(image.read_bytes()).hexdigest()}
for d in ds:
 if not d['id'].startswith('Cap03.182.'):continue
 old=d['changes']['han'];new=old.replace('得','𠊚').replace('𫀅','袩')
 if old!=new:
  hist.append({'superseded':copy.deepcopy(d),'reason':note})
  d['changes']['han']=new;d['note']+=note;d['evidence'].append(ev)
mp=H/'cap03_182_doc_tay.json';m=read(mp)
m['columns_right_to_left']=[s.replace('得','𠊚').replace('𫀅','袩') for s in m['columns_right_to_left']]
for r in m['rows']:r['han']=next(d for d in ds if d['id']==r['id'])['changes']['han']
m['contextual_adjudications'].append(note)
pp=H/'cap03_182_ke_hoach_tach.json';plan=read(pp)
for u in plan['units']:u['han']=u['han'].replace('得','𠊚').replace('𫀅','袩')
sp=H/'doc_tay_cap03_182.py';sp.write_text(sp.read_text(encoding='utf-8').replace('得','𠊚').replace('𫀅','袩'),encoding='utf-8')
save(jp,ds);save(hp,hist);save(mp,m);save(pp,plan)
