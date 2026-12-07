"""Correct the provisional 祜 reading after cross-page and Nôm-font comparison."""
import copy,hashlib,json,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
source=WORK/'Cai_tien_quy_trinh/candidates.json';rows=json.loads(source.read_text(encoding='utf-8'))
r=next(r for r in rows if r['id']=='Cap03.173.5')
jp=HERE/'decisions.json';journal=json.loads(jp.read_text(encoding='utf-8'));d=next(d for d in journal if d['id']==r['id'])
assert d['changes']['han'].count('祜')==1
hp=HERE/'decision_history.json';history=json.loads(hp.read_text(encoding='utf-8'))
history.append({'superseded':copy.deepcopy(d),'reason':'Cross-page repeated glyph plus Nôm-font form comparison supersedes initial 祜 reading; the apparent crossing stroke is not sufficient evidence for 古.'})
d['changes']['han']=d['changes']['han'].replace('祜','袩')
d['changes']['viet']=r['viet']
d['note']='Đọc 9 chữ cuối cột 7 và 8 chữ đầu cột 8 Nôm173: 17 vị trí; đủ Vậy tôi xin Chúa tôi thương xem vật rất hèn mọn này đã đáng phạt vô cùng. Hèn 𢤞 (忄賢), mọn 𨳒 (門小). Lượt đầu đọc xem thành 祜 vì nhìn nét kéo ngang như 古. So lại chính ảnh chữ lặp ở Nôm170 cột3 vị trí10 và các phông NômNaTống/Hán Nôm: cùng dạng in của 袩; bỏ cách hiểu nét nhòe thành cấu tạo 古. Sửa về 袩, có đối ứng âm xem trong bảng âm. Điểm so hình chỉ giúp tìm ảnh cần đọc lại, không được dùng thay xác nhận chữ. D/E/F=0/0/0, nhãn1 là nhận định đọc ảnh AI, không phải chuyên gia hay độ tin cậy OCR.'
shutil.copy2(WORK/'Cap_03/11_So_hinh_chu/audit_board.png',HERE/'173_xem_cross_page.png')
for p in [HERE/'173_xem_fonts.png',WORK/'Cap_03/07_OCR_GPU/Cot_doc_v2/169_c03.png',HERE/'173_xem_cross_page.png']:
 d['evidence'].append({'image':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
base=json.loads((WORK/'Cai_tien_quy_trinh/baseline.json').read_text(encoding='utf-8'))
original=next(x for x in base if x['cap']==r['cap'] and x['id']==r['parent_id'])
d['before_text_sha256']=hashlib.sha256(json.dumps([original['han'],original['viet']],ensure_ascii=False).encode('utf-8')).hexdigest()
d['before']={k:original.get(k) for k in ['han','viet','flags','label','score','status','resolved_source_labels']}
r['han']=original['han'];r['viet']=original['viet'];r['submission_image_review']=False
source.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
jp.write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf-8');hp.write_text(json.dumps(history,ensure_ascii=False,indent=2),encoding='utf-8')
p=HERE/'cap03_173_doc_tay.json';m=json.loads(p.read_text(encoding='utf-8'));m['columns_right_to_left'][6]=m['columns_right_to_left'][6].replace('祜','袩')
for row in m['rows']:
 if row['id']==r['id']:row['han']=d['changes']['han']
m['contextual_adjudications']=['Initial 祜 reading superseded by 袩 after direct repeated-source and Nôm-font comparison; earlier decision preserved in history.']
p.write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf-8')
print('Revised 173.5: 祜 → 袩; initial judgment retained in history.')
