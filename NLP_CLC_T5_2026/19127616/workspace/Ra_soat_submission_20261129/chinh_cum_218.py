"""One-time, history-preserving read-back corrections for pages 213/217/218."""
import copy,json
from pathlib import Path
P=Path(__file__).resolve().parent;W=P.parent
def read(p):return json.loads(p.read_text(encoding='utf8'))
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
ds=read(P/'decisions.json');by={d['id']:d for d in ds};history=read(P/'decision_history.json')
rows=read(W/'Cai_tien_quy_trinh/candidates.json');base={r['id']:r for r in read(W/'Cai_tien_quy_trinh/baseline.json')}
for page,num,col in [(213,4,5),(218,1,2)]:
    ident=f'Cap03.{page}.{num}';d=by[ident]
    assert '□' in d['changes']['han']
    history.append({'reason':'Source subtitle glyph read back as 𠰺 (口代), consistent with earlier printed subtitle; explicit AI image reading.', 'previous':copy.deepcopy(d)})
    d['changes']['han']=d['changes']['han'].replace('□','𠰺')
    d['changes']['source_ocr_unresolved']=False;d['label']=1
    d['note']+=' Đọc lại hình chữ dạy: 𠰺 (口代), thống nhất phụ đề hai ảnh; đã chốt mã chữ.'
    meta=read(P/f'cap03_{page}_doc_tay.json')
    meta['columns_right_to_left'][col-1]=meta['columns_right_to_left'][col-1].replace('□','𠰺')
    for r in meta['rows']:
        if r['id']==ident:r.update(han=d['changes']['han'],label=1,source_ocr_unresolved=False)
    save(P/f'cap03_{page}_doc_tay.json',meta)
    for r in rows:
        if r['id']==ident and r.get('submission_image_review'):
            r.update(han=base[ident]['han'],viet=base[ident]['viet'],submission_image_review=False)
# Keep the full introductory phrase "hai lẽ này" in the preceding sentence.
a,b=by['Cap03.217.4'],by['Cap03.217.5']
assert b['changes']['han'].startswith('台理尼') and b['changes']['viet'].startswith('hai lẽ này: ')
for d in [a,b]:history.append({'reason':'Read-back sentence boundary: keep hai lẽ này with introductory clause.', 'previous':copy.deepcopy(d)})
a['changes']['han']+='台理尼';b['changes']['han']=b['changes']['han'][3:]
a['changes']['viet']+=' hai lẽ này: ';b['changes']['viet']=b['changes']['viet'][len('hai lẽ này: '):]
for d in [a,b]:d['note']+=' Đã sửa ranh giới để phần dẫn hai lẽ này trọn vẹn.'
meta=read(P/'cap03_217_doc_tay.json')
for r in meta['rows']:
    if r['id'] in [a['id'],b['id']]:r['han']=by[r['id']]['changes']['han']
save(P/'cap03_217_doc_tay.json',meta)
save(P/'decisions.json',ds);save(P/'decision_history.json',history)
save(W/'Cai_tien_quy_trinh/candidates.json',rows)
print('Read-back corrected subtitle glyphs and 217 sentence boundary.')
