"""Literal boundary decisions after opening Nôm170/169 and Quốc ngữ163/164."""
import copy,json
from pathlib import Path
P=Path(__file__).resolve().parent;W=P.parents[1];D=W/'Sua_v2_20261206'
frozen=json.loads((D/'00_dau_vao_v2/05_phu_luc/kiem_tra/snapshot_candidates.json').read_text(encoding='utf8'))
rows=copy.deepcopy(frozen);by={r['id']:r for r in rows};actions=[]
def merge(left,right):
    a,b=by[left],by[right];assert rows.index(b)==rows.index(a)+1
    a['han']+=b['han'];a['viet']=a['viet'].rstrip()+' '+b['viet'].lstrip()
    for side in ['han','viet']:
        a['source_pages'][side]=list(dict.fromkeys(a['source_pages'][side]+b['source_pages'][side]))
        a['images'][side]=list(dict.fromkeys(a['images'][side]+b['images'][side]))
    a['boundary_source_ids']=[left,right];rows.remove(b)
    actions.append(dict(operation='merge',sources=[left,right],reason='Direct source reading: one sentence continued across the prior split.'))
merge('Cap03.170.5','Cap03.170.6')
merge('Cap03.170.7','Cap03.169.1')
r=by['Cap03.169.3'];assert r['han'].endswith('亞綿終畢') and r['viet'].endswith(' A-men. Chung tất.')
texts=[(r['han'][:-4],r['viet'][:-len(' A-men. Chung tất.')]),('亞綿','A-men.'),('終畢','Chung tất.')]
new=[]
for i,(h,v) in enumerate(texts,1):
    x=copy.deepcopy(r);x.update(id=r['id']+f'_U{i:02}',han=h,viet=v,boundary_source_ids=[r['id']]);new.append(x)
idx=rows.index(r);rows[idx:idx+1]=new
actions.append(dict(operation='split',source=r['id'],outputs=[x['id'] for x in new],reason='Separate the completed sentence, Amen and independent closing title; source title has its own Nôm column and Quốc ngữ region.'))
clean=lambda text:''.join(text.split())
for cap in ['Cap_01','Cap_02','Cap_03']:
    for side in ['han','viet']:
        assert clean(''.join(r[side] for r in rows if r['cap']==cap))==clean(''.join(r[side] for r in frozen if r['cap']==cap))
assert len(rows)==len(frozen)==2058
(D/'working_candidates.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
(D/'boundary_decisions.json').write_text(json.dumps(dict(actions=actions,whole_dataset_text_conserved=True,source_images_opened=[169,170,163,164],other_cross_page_boundaries_still_pending=True),ensure_ascii=False,indent=2),encoding='utf8')
print('Three explicit boundary decisions recorded; source text conserved; total rows unchanged.')
