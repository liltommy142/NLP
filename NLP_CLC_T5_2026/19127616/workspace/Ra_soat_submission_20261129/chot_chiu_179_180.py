"""Correct printed 受召 compound after direct comparison of three source crops."""
import copy, hashlib, json
from pathlib import Path
from tach_sau_doc_anh import children, collapse, text_hash
H=Path(__file__).resolve().parent; W=H.parent
def read(p): return json.loads(p.read_text(encoding='utf-8'))
def save(p,x): p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
rp=W/'Cai_tien_quy_trinh/candidates.json'; rows=read(rp)
collapse(rows) # Reject any stale split children before revising the registry.
jp=H/'decisions.json'; journal=read(jp)
hp=H/'decision_history.json'; history=read(hp)
note=' So trực tiếp ảnh Nôm180 cột9 vị trí5, Nôm179 cột7 vị trí16 và Nôm172 cột7 vị trí10: chữ chịu có 受 bên trái và 召 bên phải, chọn 𠹾, không phải chữ đơn 受. Lưu bản đọc trước trong lịch sử; quyết định dựa trên nét ảnh, không lấy điểm so hình làm nhãn đúng.'
e=H/'180_chiu_compare.png'
evidence={'image':str(e),'sha256':hashlib.sha256(e.read_bytes()).hexdigest()}
for ident in ['Cap03.179.1','Cap03.180.7']:
 d=next(x for x in journal if x['id']==ident)
 assert d['changes']['han'].count('受')==1
 history.append({'superseded':copy.deepcopy(d),'reason':note})
 d['changes']['han']=d['changes']['han'].replace('受','𠹾')
 d['note']+=note; d['evidence'].append(evidence)
regp=H/'tach_sau_doc_anh.json'; reg=read(regp)
p=next(p for p in reg if p['parent']['id']=='Cap03.179.1')
d=next(d for d in journal if d['id']=='Cap03.179.1')
p['parent']['han']=d['changes']['han'];p['parent']['note']+=note
p['parent']['review_evidence']=copy.deepcopy(d)
assert sum(u['han'].count('受') for u in p['units'])==1
for u in p['units']:u['han']=u['han'].replace('受','𠹾')
p['corrected_parent_sha256']=text_hash(p['parent']['han'],p['parent']['viet'])
replacement=children(p); ids={r['id'] for r in replacement}; rebuilt=[]
for r in rows:
 if r['id']==replacement[0]['id']:rebuilt.extend(replacement)
 elif r['id'] not in ids:rebuilt.append(r)
for page in [179,180]:
 mp=H/f'cap03_{page}_doc_tay.json';m=read(mp)
 m['columns_right_to_left']=[s.replace('受','𠹾') for s in m['columns_right_to_left']]
 for r in m['rows']:r['han']=r['han'].replace('受','𠹾')
 m['contextual_adjudications'].append(note)
 save(mp,m)
 sp=H/f'doc_tay_cap03_{page}.py'
 sp.write_text(sp.read_text(encoding='utf-8').replace('受','𠹾'),encoding='utf-8')
planp=H/'cap03_179_ke_hoach_tach.json'; plan=read(planp)
for u in plan['units']:u['han']=u['han'].replace('受','𠹾')
save(planp,plan);save(regp,reg);save(rp,rebuilt);save(jp,journal);save(hp,history)
collapse(rebuilt)
print('Corrected 179 and 180: 受 → 𠹾; evidence/history and split conservation retained.')
