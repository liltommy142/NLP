"""Correct 凡 to 几 after directly comparing the repeated printed source glyph."""
import copy,hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
source=WORK/'Cai_tien_quy_trinh/candidates.json';rows=json.loads(source.read_text(encoding='utf-8'))
r=next(r for r in rows if r['id']=='Cap03.178.3')
jp=HERE/'decisions.json';journal=json.loads(jp.read_text(encoding='utf-8'));d=next(d for d in journal if d['id']==r['id'])
assert d['changes']['han'].count('凡')==1
hp=HERE/'decision_history.json';history=json.loads(hp.read_text(encoding='utf-8'))
history.append({'superseded':copy.deepcopy(d),'reason':'The apparent inner dot was a printing edge; direct crop comparison with Nôm170 shows 几, not 凡.'})
d['changes']['han']=d['changes']['han'].replace('凡','几');d['changes']['viet']=r['viet']
d['note']+=' So lại chữ kẻ tại Nôm178 cột2 vị trí20 với Nôm170 cột8 vị trí20: chọn 几, không phải 凡. Không có nét chấm độc lập trong lòng chữ; vệt mép in không được biến thành nét chấm. Bảng so hình chỉ nêu điểm cần đọc lại, quyết định dựa trên hai ảnh cắt và cấu tạo. Bản đọc ban đầu được giữ trong decision_history.json.'
for p in [HERE/'178_ke_compare.png',WORK/'Cap_03/07_OCR_GPU/Cot_doc_v2/169_c08.png']:
 d['evidence'].append({'image':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
base=json.loads((WORK/'Cai_tien_quy_trinh/baseline.json').read_text(encoding='utf-8'))
original=next(x for x in base if x['cap']==r['cap'] and x['id']==r['parent_id'])
r['han']=original['han'];r['viet']=original['viet'];r['submission_image_review']=False
source.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
jp.write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf-8');hp.write_text(json.dumps(history,ensure_ascii=False,indent=2),encoding='utf-8')
p=HERE/'cap03_178_doc_tay.json';m=json.loads(p.read_text(encoding='utf-8'));m['columns_right_to_left'][1]=m['columns_right_to_left'][1].replace('凡','几')
for row in m['rows']:
 if row['id']==r['id']:row['han']=d['changes']['han']
m['contextual_adjudications'].append('Initial 凡 corrected to 几 after repeated-source crop comparison; superseded record preserved.')
p.write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf-8')
print('178.3: 凡 → 几 after source comparison.')
