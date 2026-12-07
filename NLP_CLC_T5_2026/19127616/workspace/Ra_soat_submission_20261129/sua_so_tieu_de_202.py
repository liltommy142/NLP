"""Correct the mistaken tens digit in three explicitly inspected titles."""
import copy,json
from pathlib import Path
P=Path(__file__).resolve().parent;W=P.parent
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
j=read(P/'decisions.json');history=read(P/'decision_history.json')
rows=read(W/'Cai_tien_quy_trinh/candidates.json');base=read(W/'Cai_tien_quy_trinh/baseline.json')
before={x['id']:x for x in base}
for page,col,number in [(193,6,4),(198,7,5),(200,9,3)]:
    ident=f'Cap03.{page}.{number}';d=next(x for x in j if x['id']==ident)
    assert '段次𦒹𨒒' in d['changes']['han']
    history.append({'reason':'Title image and number comparison: 𠄼/năm vs 𦒹/sáu. Correct 59/58/57; titles61..66 unchanged.',
                    'superseded_decision':copy.deepcopy(d)})
    d['changes']['han']=d['changes']['han'].replace('段次𦒹𨒒','段次𠄼𨒒',1)
    d['note']+=' Sửa mã chữ số năm ở tiêu đề: 𠄼 (南五), phân biệt 𦒹 (老六); tiêu đề đúng59/58/57, không đổi số sáu ở các tiêu đề61–66.'
    m=read(P/f'cap03_{page}_doc_tay.json')
    m['columns_right_to_left'][col-1]=m['columns_right_to_left'][col-1].replace('段次𦒹𨒒','段次𠄼𨒒',1)
    for r in m['rows']:
        if r['id']==ident:r['han']=d['changes']['han']
    m['contextual_adjudications'].append('Corrected title digit năm=𠄼, sáu=𦒹 after direct title-image comparison.')
    save(P/f'cap03_{page}_doc_tay.json',m)
    r=next(x for x in rows if x['id']==ident)
    if r.get('submission_image_review'):
        r['han']=before[ident]['han'];r['viet']=before[ident]['viet'];r['submission_image_review']=False
save(P/'decisions.json',j);save(P/'decision_history.json',history)
save(W/'Cai_tien_quy_trinh/candidates.json',rows)
print('Corrected title digits193,198,200; previous decisions retained.')
