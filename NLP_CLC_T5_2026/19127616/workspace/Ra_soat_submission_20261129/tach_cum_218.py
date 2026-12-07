"""Explicit source-read semantic/title boundaries; one-time registration."""
import json
from pathlib import Path
from tach_sau_doc_anh import register
P=Path(__file__).resolve().parent;W=P.parent
rows={r['id']:r for r in json.loads((W/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf8'))}
def add(ident,hcuts,vstarts):
    r=rows[ident];h,v=r['han'],r['viet'];hs=[0]+hcuts+[len(h)];vs=[0]+[v.index(s) for s in vstarts]+[len(v)]
    units=[dict(han=h[a:b],viet=v[c:d],flags=[0,0,0],label=1,alignment_type='1-1',
        note='Ranh giới tiêu đề hoặc câu/vế được chọn sau đọc ảnh; bảo toàn nguyên chuỗi hai phía.')
        for a,b,c,d in zip(hs,hs[1:],vs,vs[1:])]
    assert ''.join(u['han'] for u in units)==h and ''.join(u['viet'] for u in units)==v
    path=P/f'plan_split_{ident.replace(".","_")}_218.json'
    path.write_text(json.dumps(dict(parent_id=ident,units=units,method='AI_DIRECT_IMAGE_REVIEW_EXPLICIT_BOUNDARIES'),ensure_ascii=False,indent=2),encoding='utf8')
    for u in units:print(ident,u['han'],u['viet'])
    register(path)
add('Cap03.209.4',[27],['Lạy Chúa tôi'])
add('Cap03.213.4',[5,25,60],['Dạy phải','Ví bằng','Vậy, từ'])
add('Cap03.218.1',[5],['Dạy về'])
add('Cap03.218.3',[34,42],['hai là','ba là'])
