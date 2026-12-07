"""Three directly read pairs; remaining Nôm 173 rows are not adjudicated here."""
import hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
rows=json.loads((WORK/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf-8'));by={r['id']:r for r in rows}
baseline={(r['cap'],r['id']):r for r in json.loads((WORK/'Cai_tien_quy_trinh/baseline.json').read_text(encoding='utf-8'))}
changes={
 1:('塊斫魔鬼拱𪡔如𥙩𱤯械奴麻𢶢把奴吧昆仕濫朱創名德主𡗶',[1,2],
 'Đọc toàn bộ cột 1 và chữ đầu cột 2, 25 vị trí. Khôi phục đoạn đầu trang vốn OCR chỉ còn chuỗi sai/ngắn và dính số trang lề. Đối chiếu khí 𱤯 có bộ Mộc như ở các trang 169–170, chống trả 𢶢把, sẽ 仕. Giữ khỏi ở đầu vì nối trang trước; không bịa thêm phần trước câu.'),
 8:('碎没忌主碎共付律命𥪞𢬣主碎',[9,10],
 'Đọc 8 chữ cuối cột 9 và 5 chữ đầu cột 10, 13 vị trí. Bản Việt in phó lót, giữ đúng cách in này. Trong 𥪞 và tay 𢬣 được đọc theo cấu tạo cùng ngữ cảnh; không thay bằng chữ Hán đồng âm. Giữ 律/lót theo bản in.'),
 9:('主碎定朱碎体𱜢時年体氏爲主碎𱺵主固法無',[10],
 'Đọc cột 10 từ chữ 6 đến 24, 19 vị trí. Nào 𱜢, nên 年, thể 体, ấy 氏 và là 𱺵 theo ảnh và đối ứng Quốc ngữ. Kết ở vô vì câu nối sang trang kế tiếp, không gắn MISSING cho ranh giới trang.')
}
assert [len(v[0]) for v in changes.values()]==[25,13,19]
jp=HERE/'decisions.json';journal=json.loads(jp.read_text(encoding='utf-8'))
for i,(han,numbers,note) in changes.items():
 id=f'Cap03.173.{i}';r=by[id];assert not any(d['id']==id for d in journal)
 original=baseline[r['cap'],r['parent_id']];viet=r['viet']
 paths=list(dict.fromkeys([Path(p) for a in r['images'].values() for p in a]+[WORK/'Cap_03/07_OCR_GPU/Cot_doc_v2'/f'172_c{n:02}.png' for n in numbers]))
 journal.append({'id':id,'cap':r['cap'],'reviewed_on':'2026-11-30','application_basis':'Baseline source text; direct image transcription.',
  'before_text_sha256':hashlib.sha256(json.dumps([original['han'],original['viet']],ensure_ascii=False).encode('utf-8')).hexdigest(),
  'before':{k:original.get(k) for k in ['han','viet','flags','label','score','status','resolved_source_labels']},
  'changes':{'han':han,'viet':viet,'alignment_type':'1-1','manual_nom_image_review':True,'source_ocr_unresolved':False,'score':None,'score_type':'AI_IMAGE_REVIEW_NO_AUTOMATIC_SCORE','judgement_confidence':'AI_VISUAL_CONTEXTUAL_NOT_INDEPENDENT_GOLD'},
  'flags':[0,0,0],'label':1,'note':note+' D/E/F=0/0/0 theo đọc ảnh AI; không phải chấm độc lập, không suy ra độ tin cậy OCR.',
  'review_method':'AI_MANUAL_NOM_COLUMN_READING','reviewer':'AI_DIRECT_IMAGE_REVIEW; not an independent human grade',
  'evidence':[{'image':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths]})
jp.write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf-8')
(HERE/'cap03_173_doc_tay_dot1.json').write_text(json.dumps({'nom_pdf_page':173,'viet_pdf_page':160,'status':'PARTIAL_ONLY','independent_adjudication':False,'reviewed_row_numbers':[1,8,9],'pending_row_numbers':[2,3,4,5,6,7],'rows':[{'id':f'Cap03.173.{i}','han':v[0]} for i,v in changes.items()]},ensure_ascii=False,indent=2),encoding='utf-8')
print('Partial Nôm173 review:',len(journal))
