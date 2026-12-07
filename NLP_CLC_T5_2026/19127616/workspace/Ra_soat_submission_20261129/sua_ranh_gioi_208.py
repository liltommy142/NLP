"""Move boundaries within already inspected pages; preserve literal Han sequence."""
import copy,json
from pathlib import Path
P=Path(__file__).resolve().parent;W=P.parent
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
j=read(P/'decisions.json');by={d['id']:d for d in j};hist=read(P/'decision_history.json')
rows=read(W/'Cai_tien_quy_trinh/candidates.json');base={r['id']:r for r in read(W/'Cai_tien_quy_trinh/baseline.json')}
changed=[]
for page,a,b in [(190,2,3),(204,8,9)]:
    x,y=[by[f'Cap03.{page}.{n}'] for n in [a,b]]
    for d in [x,y]:hist.append({'reason':'Correct boundary splitting a lexical phrase after source reading208.','superseded_decision':copy.deepcopy(d)})
    original=x['changes']['han']+y['changes']['han']
    if page==190:
        assert x['changes']['han'].endswith('雙') and x['changes']['viet'].endswith('song ')
        x['changes']['han']=x['changes']['han'][:-1];y['changes']['han']='雙'+y['changes']['han']
        x['changes']['viet']=x['changes']['viet'][:-5];y['changes']['viet']='song '+y['changes']['viet']
    else:
        tail=x['changes']['han'][-7:];assert tail=='朱年吒拱庄泥結'
        x['changes']['han']=x['changes']['han'][:-7];y['changes']['han']=tail+y['changes']['han']
        v=x['changes']['viet'];k=v.index('cho nên')
        x['changes']['viet']=v[:k];y['changes']['viet']=v[k:].removesuffix('.')+' '+y['changes']['viet']
    assert x['changes']['han']+y['changes']['han']==original
    meta=P/f'cap03_{page}_doc_tay.json';m=read(meta)
    for d in [x,y]:
        d['note']+=' Đã sửa ranh giới208: không cắt giữa song le hoặc kết nghĩa; nội dung Nôm hai cặp ghép lại giữ nguyên thứ tự.'
        r=next(r for r in m['rows'] if r['id']==d['id']);r['han']=d['changes']['han'];changed.append(d['id'])
    save(meta,m)
for r in rows:
    if r['id'] in changed and r.get('submission_image_review'):
        r.update(han=base[r['id']]['han'],viet=base[r['id']]['viet'],submission_image_review=False)
save(P/'decisions.json',j);save(P/'decision_history.json',hist);save(W/'Cai_tien_quy_trinh/candidates.json',rows)
print('Corrected boundaries:',changed)
