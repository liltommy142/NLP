"""One-time direct image review of Nôm 172 / Quốc ngữ 161; no gold claim."""
import hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
rows=json.loads((WORK/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf-8'))
by={r['id']:r for r in rows}
baseline={(r['cap'],r['id']):r for r in json.loads((WORK/'Cai_tien_quy_trinh/baseline.json').read_text(encoding='utf-8'))}
columns=[
 '窮主碎判傳事之油折碎𠫾悲除時碎拱庄補𢚸忌主碎',
 '段次𦒹𨒒𠄻',
 '吶𧗱斫魔鬼感𠴗濫朱些𪡔𢚸忌命驕傲',
 '斫次吧魔鬼滑用麻感𠴗欺斤𣩂𱺵濫朱些忌命驕傲丕昆沛',
 '𢜝事尼𨕭歇每事𱺵沛𢜝矯𪡔𢚸重命吧𥙩仍役命濫重拙𱜢',
 '庄昆渚𢜠𧗱事之没沛𠿿𠱝德主支秋連吧稱𪡔每事苓調罷',
 '没功業𠊚㐌𡬈世間共𠹾難𠹾𣩂麻𪡔台汰昆群𤯩包𱢤時恒',
 '沛恄命輕命連恒沛下命𡬈没𣈜没欣吧恒謝恩德主𡗶𱺵檜',
 '𣠲每役苓昆濫昆唉嗔𠊚救執昆仍麻油欺昆㐌所特涅醜𱜢',
 '咍𱺵濫特役福德奇体時拱渚劫𥙩功恩德主𡗶麻擬𱺵功盈'
]
assert list(map(len,columns))==[22,5,16,24,24,24,24,24,24,24]
nom=[columns[0],columns[1]+'\n'+columns[2]+'\n'+columns[3][:21],
 columns[3][21:]+columns[4]+columns[5][:1],columns[5][1:]+columns[6][:17],
 columns[6][17:]+columns[7]+columns[8][:6],columns[8][6:]+columns[9]]
assert [len(x.replace('\n','')) for x in nom]==[22,42,28,40,37,42]
assert ''.join(nom).replace('\n','')==''.join(columns)
notes=[
 'Đọc toàn bộ cột 1, 22 chữ: đầu窮/cùng nối trang trước. Giữ碎/tôi, 折/giết, 𠫾/đi (去+多), 悲/bây, 除/giờ theo ảnh. Việt in đi và chẳng; sửa OCR di/chăng. Không bỏ chữ nối trang.',
 'Phục hồi tiêu đề 5 chữ, phụ đề 16 chữ và 21 chữ đầu cột 4. Lăm là 𠄻 (五+林), không phải 𠄼. Bản Việt in ĐOẠN THỨ SÁU MƯƠI LĂM; phụ đề chữ nghiêng bị OCR bỏ nhưng hiện rõ trên ảnh. Giữ cả ba khối trong một hàng N-M theo bố cục. 滑 được chép nguyên hình; âm quen là phán đoán ngữ cảnh đối chiếu Quốc ngữ, như hai trang trước.',
 'Đọc 3 chữ cuối cột 4, đủ cột 5 và chữ đầu cột 6: 28 chữ. Đối chiếu 𢜝/sợ, 矯/kẻo, 𪡔/ra, 𥙩/lấy, 拙/chút, 𱜢/nào. Câu Việt thật sự in chăng ở cuối, không tự đổi sang chẳng.',
 'Đọc cột 6 từ chữ 2 đến 24 và 17 chữ đầu cột 7: 40 vị trí. Mừng là 𢜠 (忄明), ngợi 𠿿 (口義), khen 𠱝 (口䏍), chịu 𠹾 (受召), xuống 𡬈; đã so hình font/cấu tạo với ảnh. Giữ支秋/Giê-su và台汰/thay thảy theo bản in.',
 'Đọc 7 chữ cuối cột 7, cột 8 và 6 chữ đầu cột 9: 37 vị trí. Sống 𤯩 là 弄+生 theo thứ tự trái/phải của ảnh, không dùng biến thể đảo 𤯨. Ghét in 恄, ngày 𣈜, rễ 𣠲 (木禮). Giữ 檜 theo hình in; cách đọc cội là phán đoán ngữ cảnh Quốc ngữ, bảng âm địa phương chỉ có các âm gần cỗi/cổi/cối, không coi là xác nhận chuyên gia.',
 'Đọc cột 9 từ chữ 7 đến 24 và cột 10: 42 vị trí. Xin 嗔, cứu 救, giúp 執, nết 涅, xấu 醜, cướp 劫, nghĩ 擬, riêng 盈. Loại số trang lề 二百八十五 vốn OCR dính vào câu. Câu dừng ở công riêng vì tiếp trang; không bịa thêm kết câu và không gắn MISSING vì xuống trang.'
]
column_numbers=[[1],[2,3,4],[4,5,6],[6,7],[7,8,9],[9,10]]
jp=HERE/'decisions.json';journal=json.loads(jp.read_text(encoding='utf-8'))
for i,(han,note,numbers) in enumerate(zip(nom,notes,column_numbers),1):
 id=f'Cap03.172.{i}';r=by[id];assert not any(d['id']==id for d in journal),id
 original=baseline[r['cap'],r['parent_id']];viet=r['viet']
 if i==1:viet=viet.replace('tôi di','tôi đi').replace('cũng chăng','cũng chẳng')
 if i==2:viet='ĐOẠN THỨ SÁU MƯƠI LĂM\nNói về chước ma quỷ cám dỗ làm cho ta ra lòng cậy mình kiêu ngạo.\nChước thứ ba, ma quỷ quen dùng mà cám dỗ khi gần chết là làm cho ta cậy mình kiêu ngạo.'
 paths=list(dict.fromkeys([Path(p) for a in r['images'].values() for p in a]+[WORK/'Cap_03/07_OCR_GPU/Cot_doc_v2'/f'171_c{n:02}.png' for n in numbers]+[HERE/'172_font_board.png',HERE/'172_detail.png']))
 journal.append({'id':id,'cap':r['cap'],'reviewed_on':'2026-11-30','application_basis':'Baseline source text; direct image transcription.',
  'before_text_sha256':hashlib.sha256(json.dumps([original['han'],original['viet']],ensure_ascii=False).encode('utf-8')).hexdigest(),
  'before':{k:original.get(k) for k in ['han','viet','flags','label','score','status','resolved_source_labels']},
  'changes':{'han':han,'viet':viet,'alignment_type':'N-M' if i==2 else '1-1','manual_nom_image_review':True,'source_ocr_unresolved':False,'score':None,'score_type':'AI_IMAGE_REVIEW_NO_AUTOMATIC_SCORE','judgement_confidence':'AI_VISUAL_CONTEXTUAL_NOT_INDEPENDENT_GOLD'},
  'flags':[0,0,0],'label':1,'note':note+' D/E/F=0/0/0 theo đối chiếu ảnh; các lỗi vừa sửa là lỗi trích xuất OCR, không phải thiếu/thừa nội dung trong bản dịch. Nhãn 1 là nhận định đọc ảnh AI, không có độ tin cậy OCR hay điểm chuẩn độc lập.',
  'review_method':'AI_MANUAL_NOM_COLUMN_READING','reviewer':'AI_DIRECT_IMAGE_REVIEW; not an independent human grade',
  'evidence':[{'image':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths]})
jp.write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf-8')
metadata={'nom_pdf_page':172,'viet_pdf_page':161,'independent_adjudication':False,'columns_right_to_left':columns,'column_character_counts':list(map(len,columns)),'total_character_positions':sum(map(len,columns)),'status':'AI_TRANSCRIBED_ALL_COLUMNS_CONTEXTUAL_JUDGMENTS_RECORDED','rows':[{'id':f'Cap03.172.{i}','han':han} for i,han in enumerate(nom,1)],'boundary':'22 / title+subtitle+prose 42 / 28 / 40 / 37 / 42; margin excluded.','contextual_adjudications':['滑 retained literally; quen contextual.','檜 retained literally; cội contextual.'],'method':'Full Quốc ngữ page and all ten Nôm column crops opened; dictionary/components/font comparisons; no independent OCR accuracy claim.'}
(HERE/'cap03_172_doc_tay.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
print('Nôm 172 reviewed:',len(journal),'decisions')
