"""Read Nôm 171 / Quốc ngữ 162 directly; retain contextual judgments explicitly.

One-time journal append. This script does not infer glyphs from Quốc ngữ alone.
The complete pages and column crops were opened, with candidate/component boards
for difficult characters. No independent-gold or OCR-confidence claim is made.
"""
import copy,hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
source=WORK/'Cai_tien_quy_trinh/candidates.json'
rows=json.loads(source.read_text(encoding='utf-8'));by={r['id']:r for r in rows}
baseline={(r['cap'],r['id']):r for r in json.loads((WORK/'Cai_tien_quy_trinh/baseline.json').read_text(encoding='utf-8'))}
nom=[
 '命没恒沛𢜝麻稱寔浪油昆𪡔飭体𱜢默𢚸裊德主𡗶庄固扶護時昆拱隴功無益每塘',
 '𱒢平昆固據𱢤饒調㐌勸𠰺寔時魔鬼庄濫之特昆兜',
 '段次𦒹𨒒𦒹\n吶𧗱仍斫恪魔鬼滑用麻感𠴗些欺斤𣩂',
 '魔鬼𱺵几讎靈魂些奴恒濫每斫朱特濫害些連',
 '丕𱒢油奴固假形濫天神創朗麻排達仍事𨔍𨓡朱特嚉詐昆油奴濫朱昆袩𧡊形怒形箕時拱沛於凭傍信寔命本𱺵空共沛𠵩責奴朱孟暴浪唹𠀲困難箕唉處𪡔朱塊眉罷准最芯麻𪡔時唉呂𧗱准氏',
 '爲蚤𱺵几固罪極重庄當袩仍事𨔍𨕭𡗶兜蚤没沛忌𢚸'
]
assert [len(t.replace('\n','')) for t in nom]==[34,21,21,19,79,22]
notes=[
 'Đọc cột 1 và 10 chữ đầu cột 2 Nôm 171: 34 vị trí. Loại số trang lề 二百八十六 đang bị OCR dính đầu câu. Đủ một hằng/phải sợ/xưng thật, dù ra sức thế nào, nếu không phù hộ thì luống công vô ích mọi đàng. Giữ đầu câu mình là phần tiếp trang trước, không bịa thêm chủ ngữ. Các chữ 飭/sức, 隴/luống và 扶護/phù hộ được đối chiếu hình và bảng âm.',
 'Đọc 14 chữ cuối cột 2 và 7 chữ cột 3: 21 vị trí. Ví là 𱒢 (⿱亦口), bấy là 𱢤 (⿰日閉), cứ là 據, nhiêu là 饒. Chép đúng hình chữ, không dùng chữ Hán có âm gần để viết lại. Việt 162 in Ví bằng, sửa OCR băng thành bằng; đủ các điều khuyên dạy, ma quỷ chẳng làm chi được con đâu.',
 'Đọc trọn tiêu đề lớn ở cột 4: 段次𦒹𨒒𦒹 và phụ đề 16 chữ ở cột 5. Khôi phục nguyên phụ đề Việt chữ nghiêng: Nói về những chước khác ma quỷ quen dùng mà cám dỗ ta khi gần chết. Đây là chữ bị công cụ OCR làm hỏng, không phải vế Việt trong tài liệu gốc bị mất; MISSING=0. Hai khối tiêu đề/phụ đề được giữ trong cùng hàng theo bố cục, Alignment_Type=N-M.',
 'Đọc 19 chữ đầu cột 6 Nôm 171: Ma quỷ là kẻ thù linh hồn ta, nó hằng làm mọi chước cho được làm hại ta liên. Đủ nội dung và thứ tự Việt 162; giữ 讎 theo ảnh. Sau 連 bắt đầu câu tiếp theo 丕𱒢油奴固, không lấy nhầm năm chữ ấy vào cặp này.',
 'Đọc 5 chữ cuối cột 6, cột 7–9 và 2 chữ đầu cột 10: 79 vị trí. Đối chiếu các chữ 𨓡 (辶+弄)/lùng, 嚉 (口+對), 凭/vững, 傍/vàng, 𠵩/quở, 𠀲/đứa, 塊/khỏi, 准/chốn, 𨕭/trên ở cặp sau. Giữ 芯 theo hình in và phán đoán âm tăm trong tối tăm; không ép đổi sang 心/沁. Bản Việt in đối trá, sở ra, lở về: giữ đúng cách in, không chuẩn hóa sang từ hiện đại chỉ để khớp bảng âm. Một số đối ứng âm/biến thể là nhận định AI theo hình và ngữ cảnh, không phải chuyên gia xác nhận.',
 'Đọc cột 10 từ chữ 3 đến 24: 22 vị trí. Việt 162 in kẻ và đâu, sửa OCR kể→kẻ, đầu→đâu; giữ câu dừng ở lòng vì tiếp trang Nôm 170/Quốc ngữ 163. Không gắn MISSING cho chỗ xuống trang. Đối chiếu 𨕭/trên và 忌/cậy theo ảnh/cấu tạo; đủ tội cực trọng, chẳng đáng xem những sự lạ trên trời, một phải cậy lòng.'
]
column_numbers=[[1,2],[2,3],[4,5],[6],[6,7,8,9,10],[10]]
jp=HERE/'decisions.json';journal=json.loads(jp.read_text(encoding='utf-8'))
hp=HERE/'decision_history.json';history=json.loads(hp.read_text(encoding='utf-8'))
for i,(han,note,numbers) in enumerate(zip(nom,notes,column_numbers),1):
 id=f'Cap03.171.{i}';r=by[id];assert not any(d['id']==id for d in journal),id
 viet=r['viet']
 if i==2:viet=viet.replace('Ví băng','Ví bằng')
 if i==3:viet='ĐOẠN THỨ SÁU MƯƠI SÁU\nNói về những chước khác ma quỷ quen dùng mà cám dỗ ta khi gần chết.'
 if i==6:viet=viet.replace('là kể','là kẻ').replace('trời đầu','trời đâu')
 original=baseline[r['cap'],r['parent_id']]
 paths=list(dict.fromkeys([Path(p) for ar in r['images'].values() for p in ar]+[WORK/'Cap_03/07_OCR_GPU/Cot_doc_v2'/f'170_c{n:02}.png' for n in numbers]+[HERE/'171_glyph_board.png',HERE/'171_candidates.png',HERE/'171_bay_full.png',HERE/'171_doi_full.png',HERE/'171_viet_doi.png']))
 journal.append({'id':id,'cap':r['cap'],'reviewed_on':'2026-11-30','application_basis':'Baseline source text; direct image transcription.',
  'before_text_sha256':hashlib.sha256(json.dumps([original['han'],original['viet']],ensure_ascii=False).encode('utf-8')).hexdigest(),
  'before':{k:original.get(k) for k in ['han','viet','flags','label','score','status','resolved_source_labels']},
  'changes':{'han':han,'viet':viet,'alignment_type':'N-M' if i==3 else '1-1','manual_nom_image_review':True,'source_ocr_unresolved':False,
   'score':None,'score_type':'AI_IMAGE_REVIEW_NO_AUTOMATIC_SCORE','judgement_confidence':'AI_VISUAL_CONTEXTUAL_NOT_INDEPENDENT_GOLD'},
  'flags':[0,0,0],'label':1,'note':note+' D/E/F=0/0/0 và nhãn 1 theo đọc ảnh AI; không gán độ tin cậy OCR từ nhận định chủ quan.',
  'review_method':'AI_MANUAL_NOM_COLUMN_READING','reviewer':'AI_DIRECT_IMAGE_REVIEW; not an independent human grade',
  'evidence':[{'image':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths]})
# Resolve the repeated final glyph on Nôm 170 by its printed form, not by dictionary expectation.
id='Cap03.170.7';r=by[id];d=next(x for x in journal if x['id']==id)
assert r['han'].count('□')==1 and d['label']==0
history.append({'superseded':copy.deepcopy(d),'reason':'The same printed glyph recurs clearly in the next-page subtitle; literal 滑 selected, contextual reading quen retained explicitly.'})
d['changes'].update(han=r['han'].replace('□','滑'),viet=r['viet'],source_ocr_unresolved=False,alignment_type='1-1')
d['flags']=[0,0,0];d['label']=1
d['note']+=' Chốt vị trí 9 theo hình in là 滑: cùng dạng lặp ở phụ đề Nôm 171, đều có 氵 và khối 骨. Giữ nguyên dạng in, không sửa sang 涓 chỉ vì từ điển gợi âm quen. Âm quen được phán đoán theo hai vị trí tương ứng với bản Quốc ngữ; không coi đó là xác nhận từ điển về âm thông dụng của 滑. Không còn chữ □; nhãn 1 là phán đoán AI theo ảnh và ngữ cảnh.'
for p in [HERE/'170_171_quen_compare.png',WORK/'Cap_03/07_OCR_GPU/Cot_doc_v2/170_c05.png']:
 d['evidence'].append({'image':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
original=baseline[r['cap'],r['parent_id']];r['han']=original['han'];r['viet']=original['viet'];r['submission_image_review']=False
jp.write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf-8')
hp.write_text(json.dumps(history,ensure_ascii=False,indent=2),encoding='utf-8')
source.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
x=[v.replace('\n','') for v in nom]
columns=[x[0][:24],x[0][24:]+x[1][:14],x[1][14:],x[2][:5],x[2][5:],x[3]+x[4][:5],x[4][5:29],x[4][29:53],x[4][53:77],x[4][77:]+x[5]]
assert list(map(len,columns))==[24,24,7,5,16,24,24,24,24,24]
assert ''.join(columns)==''.join(x)
metadata={'nom_pdf_page':171,'viet_pdf_page':162,'independent_adjudication':False,
 'columns_right_to_left':columns,'column_character_counts':list(map(len,columns)),
 'total_character_positions':sum(map(len,columns)),'status':'AI_TRANSCRIBED_ALL_COLUMNS_CONTEXTUAL_JUDGMENTS_RECORDED',
 'rows':[{'id':f'Cap03.171.{i}','han':han} for i,han in enumerate(nom,1)],
 'boundary':'34 / 21 / title+subtitle 21 / 19 / 79 / 22 character positions; page margin number excluded.',
 'contextual_adjudications':['Printed 滑 retained literally, contextual reading quen; not silently normalized to 涓.','Printed 芯 retained, contextual tăm reading.','Printed Việt đối trá / sở ra / lở về preserved.'],
 'method':'Direct full-page/column reading; component and reading dictionary supports difficult glyphs. No automatic confidence or independent gold claimed.'}
(HERE/'cap03_171_doc_tay.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
p=HERE/'cap03_170_doc_tay.json';m=json.loads(p.read_text(encoding='utf-8'))
for row in m['rows']:
 if row['id']=='Cap03.170.7':row.update(han=d['changes']['han'],label=1,source_ocr_unresolved=False)
m['columns_right_to_left'][9]=d['changes']['han'];m['column_10_right_to_left']=d['changes']['han']
m['unresolved']=[];m['remaining_unknown_positions']=0;m['status']='AI_TRANSCRIBED_ALL_COLUMNS_CONTEXTUAL_JUDGMENTS_RECORDED'
m['contextual_adjudications'].append('C10 9 滑 retained literally after comparison with Nôm 171 subtitle; quen reading contextual, not dictionary-normalized.')
p.write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf-8')
print('Six Nôm 171 rows and final Nôm 170 glyph reviewed; journal:',len(journal))
