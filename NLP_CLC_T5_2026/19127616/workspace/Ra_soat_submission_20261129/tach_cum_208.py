"""Register explicitly chosen sentence/title boundaries in inspected pages."""
import json
from pathlib import Path
from tach_sau_doc_anh import register,plans
P=Path(__file__).resolve().parent;W=P.parent
rows={r['id']:r for r in json.loads((W/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf-8'))}
saved={p['parent']['id'] for p in plans()}
def add(ident,hcuts,vstarts):
    assert ident not in saved
    r=rows[ident];h,v=r['han'],r['viet']
    vc=[v.index(s) for s in vstarts]
    assert hcuts==sorted(hcuts) and vc==sorted(vc)
    hs=[0]+hcuts+[len(h)];vs=[0]+vc+[len(v)];assert len(hs)==len(vs)
    units=[{'han':h[a:b],'viet':v[c:d],'flags':[0,0,0],'label':1,'alignment_type':'1-1',
            'note':'Tách theo câu, vế có đủ nghĩa hoặc tiêu đề/phụ đề đã đọc ảnh; giữ nguyên ký tự và nguồn.'}
           for a,b,c,d in zip(hs,hs[1:],vs,vs[1:])]
    assert all(u['han'].strip() and u['viet'].strip() for u in units)
    plan={'parent_id':ident,'method':'AI_DIRECT_IMAGE_REVIEW_EXPLICIT_SEMANTIC_BOUNDARIES; lossless both languages', 'units':units}
    path=P/f'plan_split_{ident.replace(".","_")}_208.json'
    path.write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf-8');register(path)

add('Cap03.189.4',[33],['một phải'])
add('Cap03.193.5',[22,49,80],['Vốn sự','Nếu ta','Ví bằng'])
add('Cap03.198.5',[6],['Dạy về'])
add('Cap03.199.1',[32,63],['cho nên','và chịu'])
# Body text has120 Han glyphs, then newline+5-glyph title+newline+8-glyph subtitle.
add('Cap03.200.3',[52,80,121,127],['và chữa','vì chưng','ĐOẠN THỨ','Dạy về'])
add('Cap03.202.1',[6,14],['Dạy về','Dù mà'])
add('Cap03.203.6',[12],['mà ta'])
add('Cap03.204.7',[19],['và dâng'])
add('Cap03.205.5',[48,80],['Lạy Chúa Cả','Bởi Cha'])
