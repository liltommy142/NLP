"""Source-crop adjudication of repeated forms, including earlier read pages."""
import copy,hashlib,json
from pathlib import Path
H=Path(__file__).resolve().parent;W=H.parent
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
fixes=[(182,6,15,'𠊚','㐌'),(186,1,23,'慪','𢝙'),(186,2,6,'台','𠄩'),(187,1,15,'慪','𢝙'),(187,5,20,'噴','嗔'),(188,6,17,'祕','𠳒'),(175,6,12,'禮','𥚄')]
ds=read(H/'decisions.json');by={d['id']:d for d in ds};history=read(H/'decision_history.json')
rows=read(W/'Cai_tien_quy_trinh/candidates.json');canonical={r['id']:r for r in rows};base={(r['cap'],r['id']):r for r in read(W/'Cai_tien_quy_trinh/baseline.json')}
image=H/'188_repeat_compare.png';evidence={'image':str(image),'sha256':hashlib.sha256(image.read_bytes()).hexdigest()}
for page,c,n,old,new in fixes:
 mp=H/f'cap03_{page}_doc_tay.json';m=read(mp);cols=m['columns_right_to_left'];assert cols[c-1][n-1]==old
 offset=sum(map(len,cols[:c-1]))+n-1;seen=0;target=None;local=None
 for r in m['rows']:
  length=len(r['han'].replace('\n',''))
  if seen<=offset<seen+length:target=r;local=offset-seen;break
  seen+=length
 assert target is not None
 d=by[target['id']];history.append({'superseded':copy.deepcopy(d),'reason':f'Direct repeated-source comparison P{page} C{c}:{n}: {old} → {new}.'})
 raw=d['changes']['han'];indices=[i for i,ch in enumerate(raw) if ch!='\n'];at=indices[local];assert raw[at]==old
 d['changes']['han']=raw[:at]+new+raw[at+1:]
 d['note']+=f' So trực tiếp ảnh chữ lặp: Nôm{page} cột{c} vị trí{n}, sửa {old} thành {new}; chọn theo nét nguồn, không theo điểm so hình. 𢝙 có 忄盃, 𠳒 có 口天上, 𠄩 có 台二, 嗔 có 口真, 𥚄 có 礼吏, 㐌 khác 𠊚. Bản trước giữ trong lịch sử.'
 if evidence not in d['evidence']:d['evidence'].append(evidence)
 cr=canonical[target['id']]
 if cr.get('submission_image_review'):
  original=base[cr['cap'],cr['parent_id']];d['changes'].setdefault('viet',cr['viet'])
  cr['han']=original['han'];cr['viet']=original['viet'];cr['submission_image_review']=False
 target['han']=d['changes']['han'];cols[c-1]=cols[c-1][:n-1]+new+cols[c-1][n:]
 m.setdefault('contextual_adjudications',[]).append(f'P{page} C{c}:{n} {old} → {new}; direct source comparison, superseded record retained.')
 save(mp,m)
 # Preserve source replay strings without replacing unrelated occurrences.
 for sp in H.glob(f'*cap03_{page}.py'):
  s=sp.read_text(encoding='utf-8');s=s.replace(raw,d['changes']['han'])
  sp.write_text(s,encoding='utf-8')
save(H/'decisions.json',ds);save(H/'decision_history.json',history);save(W/'Cai_tien_quy_trinh/candidates.json',rows)
print('Seven source-position corrections recorded; previous applied rows reset for journal reapplication.')
