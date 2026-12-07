"""Semantic read-back catches one-glyph boundary shifts; keep history."""
import copy,json
from pathlib import Path
from tach_sau_doc_anh import text_hash,children
P=Path(__file__).resolve().parent;W=P.parent
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
reg=read(P/'tach_sau_doc_anh.json');hist=read(P/'decision_history.json')
for ident,cuts in [('Cap03.189.4',[34]),('Cap03.193.5',[21,48,79]),('Cap03.200.3',[52,81,121,127])]:
    plan=next(p for p in reg if p['parent']['id']==ident)
    hist.append({'reason':'Semantic read-back of split boundary: include ấy/nữa in preceding unit, keep Vốn/Nếu/Ví with following unit.', 'superseded_split_plan':copy.deepcopy(plan)})
    h=plan['parent']['han'];bounds=[0]+cuts+[len(h)]
    for u,a,b in zip(plan['units'],bounds,bounds[1:]):u['han']=h[a:b]
    children(plan)
# Move the second consecutive con into the following sentence on204.
j=read(P/'decisions.json');by={d['id']:d for d in j}
x,y=by['Cap03.204.7'],by['Cap03.204.8']
for d in [x,y]:hist.append({'reason':'Source204 sentence boundary: vì con | Con đã biết.','superseded_decision':copy.deepcopy(d)})
assert x['changes']['han'].endswith('昆昆')
x['changes']['han']=x['changes']['han'][:-1];y['changes']['han']='昆'+y['changes']['han']
for d in [x,y]:d['note']+=' Sửa ranh giới sau cụm vì con: chữ 昆 thứ hai thuộc Con đã biết của câu kế.'
meta=P/'cap03_204_doc_tay.json';m=read(meta)
for r in m['rows']:
    if r['id'] in [x['id'],y['id']]:r['han']=by[r['id']]['changes']['han']
save(meta,m)
plan=next(p for p in reg if p['parent']['id']==x['id'])
hist.append({'reason':'Align split registry with explicitly revised sentence boundary204.7/8.','superseded_split_plan':copy.deepcopy(plan)})
plan['parent']['han']=x['changes']['han'];plan['parent']['review_evidence']=copy.deepcopy(x)
plan['units'][-1]['han']=plan['units'][-1]['han'][:-1]
plan['corrected_parent_sha256']=text_hash(plan['parent']['han'],plan['parent']['viet']);children(plan)
rows=read(W/'Cai_tien_quy_trinh/candidates.json');base={r['id']:r for r in read(W/'Cai_tien_quy_trinh/baseline.json')}
for r in rows:
    if r['id'] in [x['id'],y['id']]:r.update(han=base[r['id']]['han'],viet=base[r['id']]['viet'],submission_image_review=False)
save(P/'decisions.json',j);save(P/'tach_sau_doc_anh.json',reg);save(P/'decision_history.json',hist)
save(W/'Cai_tien_quy_trinh/candidates.json',rows)
print('Read-back corrections recorded; Han and Vietnamese conservation verified in split registry.')
