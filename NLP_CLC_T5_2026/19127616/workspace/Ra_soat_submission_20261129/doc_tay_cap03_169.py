"""Manual image-based resegmentation/transcription of Nôm 169 / Quốc ngữ 164.

Dictionary readings shortlist candidates; image shape decides the transcription.
Squares are unresolved source glyphs, never Vietnamese text converted to Nôm.
This is AI visual/contextual judgment, not an independent gold reference.
"""
import hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
rows={r['id']:r for r in json.loads((WORK/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf-8'))}
columns=[
 '害每𠊚雙離奴吏袩察每没𠊚要濧𧗱塘𱜢欣時奴感𠴗𧗱塘',
 '氏奴隨性涅些麻吹逐些犯罪罷帝朱年欺諸旦除夾陣奇体',
 '氏時些沛關防朱產沛扲噐械麻𢶢把性迷涅醜𱜢孟欣𥪞命',
 '些旦除𢖖歇□除驚恐羕氏些買易𢶢把麻勝陣昆唉汝𠳒𥪞',
 '讖傳𠰺浪昆沛打賊共几讎買朱旦欺奴沛散作歇台汰時買',
 '特擬宜代代麻渚亞綿',
 '終畢'
]
assert [len(x) for x in columns]==[24,24,24,24,24,9,2]
texts=[columns[0]+columns[1][:1],columns[1][1:]+columns[2]+columns[3][:19],columns[3][19:]+''.join(columns[4:])]
assert ''.join(texts)==''.join(columns)
ref={'nom_pdf_page':169,'viet_pdf_page':164,'columns_right_to_left':columns,
 'unknown_glyph_positions_1based':[{'column':ci,'position':i} for ci,text in enumerate(columns,1) for i,ch in enumerate(text,1) if ch=='□'],
 'status':'AI_IMAGE_READ_WITH_UNRESOLVED_GLYPHS','independent_adjudication':False,
 'method':'Opened full source pages plus seven column crops; compared Nôm dictionary candidates in installed HAN NOM A/B fonts to the source. Readings are supporting clues, not a gold transcription.',
 'images':[str(WORK/'Cap_03/01_OCR/imgFromPdf/168.png'),str(WORK/'Cap_03/01_OCR/imgFromPdf/163.png')],
 'source_page_number_removed':'二百八十八 is printed in the margin and does not belong to the first sentence.',
 'boundary':'First pair ends at first 氏 of column 2; second ends at 陣 in column 4; third begins 昆唉 and includes 終畢.'}
(HERE/'cap03_169_doc_tay.json').write_text(json.dumps(ref,ensure_ascii=False,indent=2),encoding='utf-8')
target=HERE/'decisions.json';journal=json.loads(target.read_text(encoding='utf-8'));seen={r['id'] for r in journal}
for n,text in enumerate(texts,1):
    id=f'Cap03.169.{n}';assert id not in seen,id
    r=rows[id];viet=r['viet']
    if n==2:viet=viet.replace('cho sắn','cho sẵn')
    if n==3:viet=viet.replace('thay thầy','thay thảy')
    uncertain='□' in text
    note=('Đọc ảnh Nôm 169/Quốc ngữ 164 trực tiếp theo cột phải sang trái. Sửa ranh giới, bỏ chữ số trang lẫn vào câu; '
      'chép lại Hán/Nôm từ hình chữ, không chuyển tự ngược từ Quốc ngữ. '
      +('Còn □ ở vị trí chữ chưa chốt: nhãn 0, OCR chưa đạt; ba cờ 0 là phán đoán đủ các vế nội dung theo ảnh/ngữ cảnh. ' if uncertain else 'Phần cuối từ Con hãy nhớ đến A-men/Chung tất hiện đủ cả hai vế; nhãn 1 theo phán đoán AI đọc ảnh, chưa có kiểm độc lập. ')
      +('Sửa OCR Việt sắn thành sẵn theo bản in. ' if n==2 else '')
      +('Sửa OCR Việt thay thầy thành thay thảy theo bản in. ' if n==3 else '')
      +'Chi tiết từng cột và chữ chưa rõ: cap03_169_doc_tay.json; không dùng lượt này công bố CER toàn sách.')
    paths=list(dict.fromkeys(p for side in r['images'].values() for p in side))
    journal.append({'id':id,'cap':r['cap'],'before_text_sha256':hashlib.sha256(json.dumps([r['han'],r['viet']],ensure_ascii=False).encode('utf-8')).hexdigest(),
      'before':{k:r[k] for k in ['han','viet','flags','label','score','status','resolved_source_labels']},
      'changes':{'han':text,'viet':viet,'source_ocr_unresolved':uncertain,'manual_nom_image_review':True,'score':None,'score_type':'AI_IMAGE_REVIEW_NO_AUTOMATIC_SCORE'},
      'flags':[0,0,0],'label':0 if uncertain else 1,'note':note,'review_method':'AI_VISUAL_CONTEXTUAL_JUDGEMENT',
      'reviewer':'AI_DIRECT_IMAGE_REVIEW; not an independent human grade',
      'evidence':[{'image':p,'sha256':hashlib.sha256(Path(p).read_bytes()).hexdigest()} for p in paths]})
target.write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf-8')
print('Manual page recorded:',[len(x) for x in texts],'characters; journal',len(journal))
