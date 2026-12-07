"""Direct source transcription of Nôm175 / Quốc ngữ158, four pairs."""
import hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
rows=json.loads((WORK/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf-8'));by={r['id']:r for r in rows}
baseline={(r['cap'],r['id']):r for r in json.loads((WORK/'Cai_tien_quy_trinh/baseline.json').read_text(encoding='utf-8'))}
columns=[
 '𧗱事氏爲烝奴固没意𠰳啡昆共尋仍𠳒固𠄩義麻濫朱昆𦇒',
 '𢚸𦇒智朱年唉稱𤿰浪昆信每事聖衣計移加𠰺麻崔咍𱺵昆',
 '悶朱奴醜虎欣女時疎浪聖衣計移加信仍理正理實或𱺵奴',
 '吏押昆稱𪡔理正理實氏𱺵濫牢時昆渚添𠳒之恪没疎浪理',
 '正理實𱺵仍理聖衣計移加信雙離先萬昆沛逐𢚸招勉拘捽',
 '德主支秋連麻嘆咀共𠊚浪禮等㐌孕年碎吧贖罪碎嗔救𥙩',
 '碎朱急嗔渚離補碎矯碎林磊𧗱仍理公正主碎㐌𠰺𠴗主碎',
 '㐌傷麻朱碎生𪡔𥪞聖衣計移加時嗔朱碎吏特𣩂𥪞聖衣計',
 '移加朱創名主碎欣女'
]
assert list(map(len,columns))==[24]*8+[9]
nom=[columns[0]+columns[1]+columns[2][:21],columns[2][21:]+columns[3]+columns[4][:12],
 columns[4][12:]+columns[5]+columns[6][:22],columns[6][22:]+columns[7]+columns[8]]
assert list(map(len,nom))==[69,39,58,35]
assert ''.join(nom)==''.join(columns)
viet=[
 'về sự ấy, vì chưng nó có một ý phỉnh phờ con cùng tìm những lời có hai nghĩa mà làm cho con rối lòng rối trí, cho nên hãy xưng trống rằng : Con tin mọi sự Thánh I-ghê-rê-gia dạy mà thôi, hay là con muốn cho nó xấu hổ hơn nữa, thì thưa rằng : Thánh I-ghê-rê-gia tin những lẽ chính lẽ thật.',
 'Hoặc là nó lại ép con xưng ra lẽ chính, lẽ thật ấy là làm sao thì con chớ thêm lời chi khác, một thưa rằng : Lẽ chính, lẽ thật là những lẽ Thánh I-ghê-rê-gia tin.',
 'Song le, tiên vàn con phải giục lòng trìu mến Câu-rút Đức Chúa Giê-su liên mà than thở cùng Người rằng : Lạy Đấng đã dựng nên tôi và chuộc tội tôi, xin cứu lấy tôi cho kíp, xin chớ lìa bỏ tôi kẻo tôi lầm lỗi về những lẽ công chính Chúa tôi đã dạy dỗ.',
 'Chúa tôi đã thương mà cho tôi sinh ra trong Thánh I-ghê-rê-gia, thì xin cho tôi lại được chết trong Thánh I-ghê-rê-gia cho sáng danh Chúa tôi hơn nữa.'
]
notes=[
 'Đọc cột 1–2 và 21 chữ đầu cột 3: 69 vị trí. Chép phỉnh 𠰳 (口丙), trống 𤿰 (弄皮), không phải 𤯨 (生弄). Giữ 啡 theo hình in có bộ 非; phờ là cách đọc phán đoán theo đối ứng Quốc ngữ, không đổi sang 𠱀 (口皮) chỉ vì bảng âm. Tên phiên âm in 衣計移加, chữ 計 có bộ 十, không phải 訶 có bộ 可. Sửa I-ghê-rê-g1ia / IL ghê trong OCR Việt về tên thật sự in trên trang. Đầu về sự ấy là phần nối trang trước.',
 'Đọc 3 chữ cuối cột 3, cột 4 và 12 chữ đầu cột 5: 39 vị trí. Hoặc 或, ép 押, xưng 稱, lời 𠳒, thưa 疎 và tên 衣計移加 được đối chiếu theo ảnh. Giữ lẽ chính, lẽ thật theo bản Việt, không thay bằng thuật ngữ hiện đại.',
 'Đọc 12 chữ cuối cột 5, cột 6 và 22 chữ đầu cột 7: 58 vị trí. Giục 逐, trìu 招, mến 勉, Câu-rút 拘捽, dựng 孕, kíp 急, lìa 離, lầm 林 được chép theo hình. Âm trìu của 招 và tên phiên âm là phán đoán theo đối ứng/ngữ cảnh, không khẳng định từ điển chuyên gia xác nhận. Ảnh Việt in lìa bỏ và lầm lỗi; sửa OCR la bỏ/lâm lỗi, giữ lời nguyện và tên Câu-rút.',
 'Đọc 2 chữ cuối cột 7, cột 8 và cột 9 ngắn 9 chữ: 35 vị trí. Trong 𥪞, chết 𣩂 và tên 衣計移加 được đối chiếu; giữ sinh ra trong Thánh I-ghê-rê-gia và chết trong Thánh I-ghê-rê-gia. Loại rác OCR RA s22 từ hình trang trí cuối trang, không coi đó là nội dung thừa của bản dịch. Số trang lề 二百八十二 không thuộc câu.'
]
numbers=[[1,2,3],[3,4,5],[5,6,7],[7,8,9]]
jp=HERE/'decisions.json';journal=json.loads(jp.read_text(encoding='utf-8'))
for i,(han,vi,note,nums) in enumerate(zip(nom,viet,notes,numbers),1):
 id=f'Cap03.175.{i}';r=by[id];assert not any(d['id']==id for d in journal),id
 original=baseline[r['cap'],r['parent_id']]
 paths=list(dict.fromkeys([Path(p) for a in r['images'].values() for p in a]+[WORK/'Cap_03/07_OCR_GPU/Cot_doc_v2'/f'174_c{n:02}.png' for n in nums]+[HERE/'175_candidates.png',HERE/'175_viet_detail.png']))
 journal.append({'id':id,'cap':r['cap'],'reviewed_on':'2026-11-30','application_basis':'Baseline source text; direct image transcription.',
  'before_text_sha256':hashlib.sha256(json.dumps([original['han'],original['viet']],ensure_ascii=False).encode('utf-8')).hexdigest(),
  'before':{k:original.get(k) for k in ['han','viet','flags','label','score','status','resolved_source_labels']},
  'changes':{'han':han,'viet':vi,'alignment_type':'1-1','manual_nom_image_review':True,'source_ocr_unresolved':False,'score':None,'score_type':'AI_IMAGE_REVIEW_NO_AUTOMATIC_SCORE','judgement_confidence':'AI_VISUAL_CONTEXTUAL_NOT_INDEPENDENT_GOLD'},
  'flags':[0,0,0],'label':1,'note':note+' D/E/F=0/0/0 theo đọc ảnh AI; sửa OCR không gán thành lỗi nội dung dịch. Các phán đoán ngữ cảnh được ghi rõ, không phải chấm độc lập hay độ tin cậy OCR.',
  'review_method':'AI_MANUAL_NOM_COLUMN_READING','reviewer':'AI_DIRECT_IMAGE_REVIEW; not an independent human grade',
  'evidence':[{'image':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths]})
jp.write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf-8')
metadata={'nom_pdf_page':175,'viet_pdf_page':158,'independent_adjudication':False,'columns_right_to_left':columns,'column_character_counts':list(map(len,columns)),'total_character_positions':201,'status':'AI_TRANSCRIBED_ALL_COLUMNS_CONTEXTUAL_JUDGMENTS_RECORDED','rows':[{'id':f'Cap03.175.{i}','han':han} for i,han in enumerate(nom,1)],'boundary':'69/39/58/35; page number and final flourish excluded.','contextual_adjudications':['啡 retained literally, phờ reading contextual.','招 retained literally, trìu reading contextual.','Proper-name identification 衣計移加 / I-ghê-rê-gia and 拘捽 / Câu-rút from paired source images.'],'method':'Both full source pages and all nine column crops opened; component/font comparison; no independent gold claim.'}
(HERE/'cap03_175_doc_tay.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
print('Nôm175 reviewed:',len(journal))
