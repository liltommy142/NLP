import json
from pathlib import Path
from tach_sau_doc_anh import register
p=Path(__file__).resolve().parent
rows={r['id']:r for r in json.loads((p.parent/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf8'))}
for ident,cuts,starts in [('Cap03.220.3',[5,18,99],['Dạy về','Từ đây','Vậy, phép']),('Cap03.219.2',[30],['song le'])]:
    r=rows[ident];h,v=r['han'],r['viet'];hs=[0]+cuts+[len(h)];vs=[0]+[v.index(s) for s in starts]+[len(v)]
    units=[dict(han=h[a:b],viet=v[c:d],flags=[0,0,0],label=1,alignment_type='1-1',note='Tách ranh giới tiêu đề hoặc vế đủ nghĩa sau đọc ảnh, bảo toàn hai chuỗi.') for a,b,c,d in zip(hs,hs[1:],vs,vs[1:])]
    for u in units:print(ident,u['han'],u['viet'])
    f=p/f'plan_split_{ident.replace(".","_")}_228.json'
    f.write_text(json.dumps(dict(parent_id=ident,units=units,method='AI_DIRECT_IMAGE_REVIEW_EXPLICIT_BOUNDARIES'),ensure_ascii=False,indent=2),encoding='utf8');register(f)
