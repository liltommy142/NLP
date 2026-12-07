"""Store explicit partial Nôm region readings; never pass them off as a full Label."""
import json
from pathlib import Path
from PIL import Image,ImageDraw
P=Path(__file__).resolve().parent;W=P.parents[1];D=W/'Sua_v2_20261206';O=D/'05_ra_soat_anh'
B=next((D/'02_nguon').glob('Cặp*'))
rows=json.loads((D/'working_candidates.json').read_text(encoding='utf8'));by={r['id']:r for r in rows}
book=B.name;name=f'ch/{book}.326.jpg'
restore=by['Cap03.326.3']['han']
assert len(restore)==32
regions=[
    (by['Cap03.326.1_TIEUDE']['han'],[555,390,606,686]),
    (by['Cap03.326.1_PHUDE_01']['han'],[515,143,555,937]),
    (by['Cap03.326.1_PHUDE_02']['han'],[473,246,511,869]),
    (restore[:22],[264,215,306,941]),
    (restore[22:],[223,144,265,466]),
]
boxes=[dict(transcription=t,points=[[l,y],[r,y],[r,b],[l,b]],difficult=False) for t,(l,y,r,b) in regions]
(O/'Nom_326_chi_cac_vung_da_doc_Label.txt').write_text(name+'\t'+json.dumps(boxes,ensure_ascii=False)+'\n',encoding='utf8')
(O/'Nom_326_chi_cac_vung_da_doc_README.txt').write_text(
    'PARTIAL REGIONS ONLY. Not the complete page Label and not a finalized submission. '
    'Includes title, both subtitles, and restored sentence. Remaining body text is not included. '
    'Exact codepoint/dictionary adjudication remains pending for subtitle2. All source page fileState remain0.\n',encoding='utf8')
im=Image.open(B/name).convert('RGB');dr=ImageDraw.Draw(im)
for i,box in enumerate(boxes,1):
    pts=[tuple(x) for x in box['points']];dr.line(pts+[pts[0]],fill='red',width=2);dr.text((pts[0][0],pts[0][1]),str(i),fill='red')
im.save(O/'Nom_326_cac_vung_da_doc_overlay.png')
print('Partial Nôm regions saved separately; the complete Nôm Label was not overwritten.')
