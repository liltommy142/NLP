"""Direct-image decisions for Nôm 169/170, with exact unresolved glyphs retained.

This one-time journal append does not regenerate text from the Quốc ngữ alone.
Source columns were opened directly; local character structure/readings and fonts
support variant identification. No OCR confidence or independent gold is claimed.
"""
import copy,hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
source=WORK/'Cai_tien_quy_trinh/candidates.json'
rows={r['id']:r for r in json.loads(source.read_text(encoding='utf-8'))}
cols=WORK/'Cap_03/07_OCR_GPU/Cot_doc_v2'
specs=[
 ('Cap03.169.2',rows['Cap03.169.2']['han'].replace('□','𱺵'),1,False,
  'Mở lại cột 4 trang Nôm 169: chữ số 6 có 罒 trên dạng giản của là. Xác định 𱺵 U+31EB5 (⿱罒𪜀) bằng structure.json, phông SimSunExtG và mục mã Unicode nguồn VN-F047C; không dùng 𪜀 đơn vì thiếu bộ 罒. Thay đúng một ô □, giữ các chữ/rạn giới đã đọc. Toàn cặp đã có đủ nội dung; sau giải quyết chữ này, D/E/F=0/0/0 và nhãn 1 theo rà ảnh AI, không phải thẩm định độc lập.',
  [cols/'168_c04.png',HERE/'la_ext_h.png']),
 ('Cap03.170.4','油麻欺頭歇昆㐌𢶢把体氏默𢚸時拱庄沛㝹',1,False,
  'Đọc cột 7 Nôm 170, từ chữ 7 油 đến chữ cuối 㝹: dù/mà/khi/đầu/hết/con/đã/chống/trả/thể/ấy/mặc/lòng/thì/cũng/chẳng/phải/nao. Có bộ 少 trên 兔 ở chữ cuối 㝹, không thay bằng chữ nào 𱜢. Các chữ 𢶢, 把, 𢚸, 庄 và 沛 được kiểm theo ảnh và bảng âm/cấu tạo. Việt 163 có đủ 18 âm tiết/ý, ba cờ 0, nhãn 1 theo AI.',
  [cols/'169_c07.png']),
 ('Cap03.170.5','爲烝德主𡗶𱺵等咍頒每恩苓朱几謙讓麻欺𧡊几氏下命𡬈畧𩈘𠊚',1,False,
  'Đọc toàn cột 8 và 3 chữ đầu cột 9 Nôm 170: 27 chữ tương ứng Vì chưng ... trước mặt Người. Cụm nghi vấn 時固理𱜢/thì có lẽ nào được đặt ở cặp sau; bỏ dấu chấm OCR thêm sau nào theo ảnh in. Dạng là 𱺵 có bộ 罒; xuống là 𡬈 (宀/龍 với 下), không phải chữ ít nét 𨑜; mặt là 𩈘, nào là 𱜢. Giữ 苓/lành, 烝/chưng và 𡗶/trời theo hình chữ, xác nhận âm trong bảng âm. Việt 163 có đủ thứ tự và nội dung; D/E/F=0/0/0, nhãn 1 theo đọc ảnh AI.',
  [cols/'169_c08.png',cols/'169_c09.png',HERE/'170_xuong.png',HERE/'170_variant_candidates.png']),
 ('Cap03.170.6','時固理𱜢𠊚吏拮𥙩恩𠊚庄群傷奴女𠱋',1,False,
  'Đọc chữ 4–19 cột 9 Nôm 170: thì/có/lẽ/nào/người/lại/cất/lấy/ơn/người/chẳng/còn/thương/nó/nữa/ru. Chốt 𥙩 (礼+以), 群/còn và 𠱋 (口+由)/ru theo ảnh và bảng âm, không đổi chữ ru cổ thành tu. Việt 163 đã được sửa tu→ru ở lượt trước; nay phục hồi đủ 16 chữ Nôm và giữ trọn câu hỏi trong một cặp. Ba cờ 0, nhãn 1, không tự bịa độ tin cậy OCR.',
  [cols/'169_c09.png']),
 ('Cap03.170.7','氏丕旦除𣩂時魔鬼□用𦊚斫㐌計畧尼𱺵如□械終底麻濫',0,True,
  'Đọc cột 10 Nôm 170: 24 vị trí từ Ấy vậy đến để mà làm, kết thúc trang ở 濫; loại số trang lề 二百八十七. Giữ hai ô □: vị trí 9 (quen, hình OCR cũ 滑/ứng viên 涓 chưa chốt nét) và 19 (khí, cần phân biệt 噐/器). Không chép chữ chỉ dựa vào âm Việt. Nội dung/hướng câu của hai ảnh đủ nên ba cờ nội dung 0; nhãn 0 và source_ocr_unresolved=True vì bản Nôm còn hai chữ khuyết. Câu tiếp sang trang Nôm 169, không đánh dấu MISSING vì chỉ xuống trang.',
  [cols/'169_c10.png'])
]
assert len(specs[1][1])==18 and len(specs[2][1])==27 and len(specs[3][1])==16 and len(specs[4][1])==24
journal_path=HERE/'decisions.json';journal=json.loads(journal_path.read_text(encoding='utf-8'))
history_path=HERE/'decision_history.json';history=json.loads(history_path.read_text(encoding='utf-8'))
for id,han,label,unresolved,note,crops in specs:
 r=rows[id];prior=next((x for x in journal if x['id']==id),None)
 application_before={k:r.get(k) for k in ['han','viet','flags','label','score','status','resolved_source_labels']}
 for key in ['han','viet','flags','label']:
  application_before[key]=r.get('pre_image_review_'+key,r[key])
 if prior:
  assert id in ['Cap03.169.2','Cap03.170.6']
  assert r.get('source_ocr_unresolved'),id
  history.append({'superseded':copy.deepcopy(prior),'reason':'Direct Nôm column transcription and/or exact identification of U+31EB5.'})
  journal.remove(prior);r['submission_image_review']=False
 paths=list(dict.fromkeys([Path(p) for ar in r['images'].values() for p in ar]+crops))
 journal.append({'id':id,'cap':r['cap'],'reviewed_on':'2026-11-30',
  'before_text_sha256':hashlib.sha256(json.dumps([application_before['han'],application_before['viet']],ensure_ascii=False).encode('utf-8')).hexdigest(),
  'before':application_before,
  'changes':{'han':han,'viet':(r['viet'][:-len(' thì có lẽ nào.')]+ ' ' if id=='Cap03.170.5' else 'thì có lẽ nào '+r['viet'] if id=='Cap03.170.6' else r['viet']),'alignment_type':'1-1' if label==1 else r.get('alignment_type'),'score':None,'score_type':'AI_IMAGE_REVIEW_NO_AUTOMATIC_SCORE',
      'manual_nom_image_review':True,'source_ocr_unresolved':unresolved,'judgement_confidence':'AI_VISUAL_WITH_STRUCTURAL_AND_PHONETIC_SUPPORT'},
  'flags':[0,0,0],'label':label,'note':note,'review_method':'AI_MANUAL_NOM_COLUMN_READING',
  'reviewer':'AI_DIRECT_IMAGE_REVIEW; not an independent human grade',
  'evidence':[{'image':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths]})
journal_path.write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf-8')
history_path.write_text(json.dumps(history,ensure_ascii=False,indent=2),encoding='utf-8')
source.write_text(json.dumps(list(rows.values()),ensure_ascii=False,indent=2),encoding='utf-8')
meta_path=HERE/'cap03_169_doc_tay.json';meta=json.loads(meta_path.read_text(encoding='utf-8'))
meta['previous_unknown_glyph_positions_1based']=meta['unknown_glyph_positions_1based']
meta['columns_right_to_left'][3]=meta['columns_right_to_left'][3].replace('□','𱺵')
meta['unknown_glyph_positions_1based']=[];meta['status']='AI_IMAGE_READ_NO_UNRESOLVED_CODEPOINTS'
meta['glyph_adjudication_notes'][-1]='Column 4 position 6 resolved as 𱺵 U+31EB5, IDS ⿱罒𪜀; local structure database + SimSunExtG comparison + Unicode VN-F047C encoding reference.'
meta['encoding_reference']='https://www.unicode.org/charts/PDF/Unicode-16.0/U160-31350.pdf'
meta_path.write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
meta170={'nom_pdf_page':170,'viet_pdf_page':163,'independent_adjudication':False,
 'method':'Directly opened full source pages and column crops; selected exact variants using image structure and positive dictionary matches. No invented OCR confidence.',
 'rows':[{'id':id,'han':han,'label':label,'source_ocr_unresolved':unresolved} for id,han,label,unresolved,note,crops in specs if id.startswith('Cap03.170.')],
 'column_8_right_to_left':specs[2][1][:24],
 'column_9_right_to_left':specs[2][1][24:]+specs[3][1],
 'column_10_right_to_left':specs[4][1],
 'unresolved':[{'column':10,'position':9,'reading':'quen','candidates':['涓','滑']},{'column':10,'position':19,'reading':'khí','candidates':['噐','器']}],
 'not_yet_transcribed_columns':[1,2,3,4,5,6],
 'column_7_transcribed_from_position_1based':7,
 'encoding_reference':meta['encoding_reference']}
(HERE/'cap03_170_doc_tay.json').write_text(json.dumps(meta170,ensure_ascii=False,indent=2),encoding='utf-8')
print('Recorded five Nôm decisions; journal:',len(journal))
