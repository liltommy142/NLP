"""Explicit source-position revisions after viewing repeated glyph crops and fonts."""
import copy,json,hashlib
from pathlib import Path
P=Path(__file__).resolve().parent;W=P.parent
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
j=read(P/'decisions.json');by={d['id']:d for d in j};history=read(P/'decision_history.json')
rows=read(W/'Cai_tien_quy_trinh/candidates.json');base={r['id']:r for r in read(W/'Cai_tien_quy_trinh/baseline.json')}
evidence=[{'image':str(P/n),'sha256':hashlib.sha256((P/n).read_bytes()).hexdigest()} for n in ['vieng_compare_208.png','nghi_van_208.png','font_nghi_van_208.png']]
revisions={194:[(5,8,'溾'),(5,10,'𢚷')],195:[(1,23,'𣦍')],201:[(3,14,'咏'),(2,18,'𠾕')],
 205:[(6,16,'㨂'),(9,18,'咏')],207:[(1,4,'憞'),(1,12,'𦎛'),(4,16,'㨂'),(7,23,'觀')],
 208:[(6,1,'咏'),(7,7,'咏')],198:[(4,20,'𠾕')]}
touched=[]
for page,items in revisions.items():
    p=P/f'cap03_{page}_doc_tay.json';m=read(p);cols=m['columns_right_to_left'];offsets={}
    for col,pos,new in items:
        offset=sum(len(s) for s in cols[:col-1])+pos-1
        old=cols[col-1][pos-1];assert old!=new,(page,col,pos)
        cols[col-1]=cols[col-1][:pos-1]+new+cols[col-1][pos:]
        offsets[offset]=(old,new,col,pos)
    offset=0
    for r in m['rows']:
        chars=list(r['han']);count=0;changes=[]
        for k,ch in enumerate(chars):
            if ch=='\n':continue
            if offset+count in offsets:
                old,new,col,pos=offsets[offset+count];assert ch==old
                chars[k]=new;changes.append(f'C{col}:{pos} {old}→{new}')
            count+=1
        offset+=count
        if not changes:continue
        d=by[r['id']];history.append({'reason':'Repeated-source/structure check208: '+', '.join(changes),'superseded_decision':copy.deepcopy(d)})
        h=''.join(chars);unresolved='□' in h
        d['changes'].update(han=h,source_ocr_unresolved=unresolved)
        d['label']=None if unresolved else 1
        d['note']+=' Rà chữ lặp208: '+', '.join(changes)+'. Viếng 咏 (口永), đóng 㨂 (扌東), gương 𦎛 (姜司), run 憞 (忄敦), nguôi 溾 (氵嵬), giận 𢚷 (忄車), ngay 𣦍 (宜正), đổ in 觀; đối chiếu hình nguồn/cấu tạo, không đổi theo âm đơn thuần.'
        d['evidence']+=evidence
        r.update(han=h,label=d['label'],source_ocr_unresolved=unresolved)
        touched.append(r['id'])
    m['contextual_adjudications'].append('208 repeated-source glyph comparison; earlier □ positions resolved explicitly, history retained.')
    save(p,m)
# Reset only changed, unsplit applied parents; ap_dung reapplies current journal.
for r in rows:
    if r['id'] in touched and r.get('submission_image_review'):
        assert r.get('parts',1)==1
        r.update(han=base[r['id']]['han'],viet=base[r['id']]['viet'],submission_image_review=False)
save(P/'decisions.json',j);save(P/'decision_history.json',history);save(W/'Cai_tien_quy_trinh/candidates.json',rows)
print(json.dumps({'revised_parents':touched,'source_positions':sum(map(len,revisions.values()))},ensure_ascii=False))
