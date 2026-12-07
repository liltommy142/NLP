import copy,hashlib,json
from pathlib import Path
H=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
jp=H/'decisions.json';ds=read(jp);d=next(d for d in ds if d['id']=='Cap03.185.2')
hp=H/'decision_history.json';hist=read(hp);hist.append({'superseded':copy.deepcopy(d),'reason':'Direct source comparison: dỗ has 口杜, not 口出.'})
assert d['changes']['han'].count('咄')==1
d['changes']['han']=d['changes']['han'].replace('咄','𠴗')
d['note']+=' So trực tiếp Nôm185 cột5 vị trí9 và Nôm172 cột4 vị trí10: chọn 𠴗 (口杜), không phải 咄 (口出). Bảng so hình còn gợi 木 ở trang181 giống 本 ở185; giữ hai chữ khác nhau vì nguồn185 có nét ngang dưới, nguồn181 không có. Không sửa chữ chỉ để làm tăng độ khớp máy.'
p=H/'185_font_compare.png';d['evidence'].append({'image':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
mp=H/'cap03_185_doc_tay.json';m=read(mp);m['columns_right_to_left']=[s.replace('咄','𠴗') for s in m['columns_right_to_left']]
for r in m['rows']:r['han']=r['han'].replace('咄','𠴗')
m['contextual_adjudications'].append('185 C5:9 corrected to 𠴗 after source comparison. 181 木 and185 本 remain distinct despite high image similarity.')
pp=H/'cap03_185_2_ke_hoach_tach.json';plan=read(pp)
for u in plan['units']:u['han']=u['han'].replace('咄','𠴗')
sp=H/'doc_tay_cap03_185.py';sp.write_text(sp.read_text(encoding='utf-8').replace('咄','𠴗'),encoding='utf-8')
save(jp,ds);save(hp,hist);save(mp,m);save(pp,plan)
