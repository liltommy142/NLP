import json,copy
from pathlib import Path
p=Path(__file__).resolve().parent
def load(n):return json.loads((p/n).read_text(encoding='utf8'))
def save(n,d):(p/n).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8')
meta=load('cap03_219_doc_tay.json');c=meta['columns_right_to_left'];ds=load('decisions.json');hist=load('decision_history.json')
fix={2:c[1]+c[2]+c[3][:19],3:c[3][19:]+c[4][:20],4:c[4][20:]+c[5][:21]}
for n,h in fix.items():
    ident=f'Cap03.219.{n}';d=next(d for d in ds if d['id']==ident)
    hist.append(dict(reason='Explicit read-back boundary: include nữa and full Giê-su in preceding sentence.',previous=copy.deepcopy(d)))
    d['changes']['han']=h
    next(r for r in meta['rows'] if r['id']==ident)['han']=h
assert ''.join(r['han'] for r in meta['rows'])==''.join(c)
save('decisions.json',ds);save('decision_history.json',hist);save('cap03_219_doc_tay.json',meta)
