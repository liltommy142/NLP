"""Resolve two candidates by reopening the source column boards."""
import copy,json
from pathlib import Path
H=Path(__file__).resolve().parent
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
jp=H/'decisions.json';ds=load(jp);hp=H/'decision_history.json';history=load(hp)
for ident,old,new,reason in [('Cap03.181.1','排','群','Cột1 vị trí17 là 群/còn: không có bộ 扌 của 排.'),('Cap03.181.2','𨒒','𨕭','Cột3 vị trí14 là 𨕭/lên: phần trong có nhiều nét, không phải 十 của 𨒒.')]:
 d=next(d for d in ds if d['id']==ident);assert old in d['changes']['han']
 history.append({'superseded':copy.deepcopy(d),'reason':reason})
 d['changes']['han']=d['changes']['han'].replace(old,new);d['note']+=' '+reason
mp=H/'cap03_181_doc_tay.json';m=load(mp)
m['columns_right_to_left'][0]=m['columns_right_to_left'][0].replace('排','群')
m['columns_right_to_left'][2]=m['columns_right_to_left'][2].replace('𨒒','𨕭')
for r in m['rows']:r['han']=next(d for d in ds if d['id']==r['id'])['changes']['han']
sp=H/'doc_tay_cap03_181.py';sp.write_text(sp.read_text(encoding='utf-8').replace('排','群').replace('𨒒','𨕭'),encoding='utf-8')
save(jp,ds);save(hp,history);save(mp,m)
