import copy,json,hashlib
from pathlib import Path
P=Path(__file__).resolve().parent;W=P.parent
def read(p):return json.loads(p.read_text(encoding='utf8'))
def save(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8')
ds=read(P/'decisions.json');hist=read(P/'decision_history.json');rows=read(W/'Cai_tien_quy_trinh/candidates.json');base={r['id']:r for r in read(W/'Cai_tien_quy_trinh/baseline.json')}
proof=P/'mung_source_compare_228.png';sha=hashlib.sha256(proof.read_bytes()).hexdigest();changed=set()
for page in [212,222,223,224]:
    meta=read(P/f'cap03_{page}_doc_tay.json')
    assert any('□' in col for col in meta['columns_right_to_left'])
    meta['columns_right_to_left']=[col.replace('□','𢜠') for col in meta['columns_right_to_left']]
    for d in ds:
        if d['id'].startswith(f'Cap03.{page}.') and '□' in d['changes']['han']:
            hist.append(dict(reason='Direct comparison of six source crops and font: 忄明 = 𢜠, mừng; not inferred solely from Vietnamese.',previous=copy.deepcopy(d)))
            d['changes']['han']=d['changes']['han'].replace('□','𢜠');d['changes']['source_ocr_unresolved']=False;d['label']=1
            d['note']+=' Đã xem bảng sáu ảnh chữ lặp: 𢜠 (忄明), mừng; chốt mã chữ theo nét nguồn.'
            d['evidence'].append(dict(image=str(proof),sha256=sha));changed.add(d['id'])
            r=next(r for r in meta['rows'] if r['id']==d['id']);r.update(han=d['changes']['han'],label=1,source_ocr_unresolved=False)
    save(P/f'cap03_{page}_doc_tay.json',meta)
for r in rows:
    if r['id'] in changed:
        assert r.get('parts',1)==1
        r.update(han=base[r['id']]['han'],viet=base[r['id']]['viet'],submission_image_review=False)
save(P/'decisions.json',ds);save(P/'decision_history.json',hist);save(W/'Cai_tien_quy_trinh/candidates.json',rows)
print('Resolved mừng in',len(changed),'reviewed pairs; six exact source positions.')
