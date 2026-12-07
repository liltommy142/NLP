"""Mechanical recorder. Text and judgments must be supplied after source reading."""
import json
from pathlib import Path
from ghi_doc_tay import append_page
P=Path(__file__).resolve().parent;W=P.parent

def page(p,c,h,labels,*,viet=None,note='',flags=None):
 assert ''.join(c)==''.join(h) and len(h)==len(labels)
 rows={r['id']:r for r in json.loads((W/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf8'))}
 starts=[];pos=0
 for s in c:starts.append((pos,pos+len(s)));pos+=len(s)
 specs=[];offset=0
 for i,(s,l) in enumerate(zip(h,labels),1):
  cols=[n for n,(a,b) in enumerate(starts,1) if a<offset+len(s) and b>offset];offset+=len(s)
  ident=f'Cap03.{p}.{i}';v=(viet or {}).get(i,rows[ident]['viet'])
  specs.append(dict(number=i,han=s,viet=v,columns=cols,label=l,flags=(flags or {}).get(i,[0,0,0]),source_ocr_unresolved='□' in s,note=f'Tự đọc ảnh Nôm {p}/Việt {333-p}, đối chiếu cả hai vế. '+note+(' Còn □ tại nét chưa đọc chắc; chưa chốt nhãn.' if '□' in s else ' Phán đoán đọc ảnh AI theo uỷ quyền, không phải điểm chính xác đo độc lập.')))
 append_page(p,c,specs,column_counts=[len(s) for s in c])
