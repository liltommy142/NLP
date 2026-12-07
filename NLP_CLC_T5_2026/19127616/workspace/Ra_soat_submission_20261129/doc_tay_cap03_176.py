"""Six source pairs on Nôm176 / Quốc ngữ157; direct reading with explicit context."""
import hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
rows=json.loads((WORK/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf-8'));by={r['id']:r for r in rows}
baseline={(r['cap'],r['id']):r for r in json.loads((WORK/'Cai_tien_quy_trinh/baseline.json').read_text(encoding='utf-8'))}
columns=[
 '丕畧歇𱒢平魔鬼排𪡔理怒理箕濫朱昆胡疑𧗱事道時昆唉',
 '㑏行咬理貝奴濫之没沛𠵩朱倘浪唹沙散𱺵吒事嚉詐排達',
 '眉唉處𪡔朱塊爲蚤庄悶𦖑眉兜蚤據信仍𠳒聖衣計移加嚕',
 '瑪𠰺沛信麻崔昆拱沛㑏矯悶推議没𠄩理昆𥙩濫孟如体𱺵',
 '固飭執昆信朱凭傍欣唉補事氏𠫾爲實𱺵斫魔鬼奴算𠴗𠯼',
 '朱昆寅寅應𠹾咬理貝奴或𱺵智坤昆㐌貝𦇒庄塊想旦仍理',
 '氏特時昆拱沛據於朱凭𢚸渚𦖑仍理奴排達油奴𠼦仍𠳒讖',
 '傳濫証麻昆議浪𠳒氏㐌訴共寔凜時拱庄年𦖑奴爲奴咍添',
 '咍扒共丑事畧𢖖吧割義仍𠳒讖傳朱𪡔意債麻渚',
 '丕裊魔鬼𠳨昆浪聖衣計移加嚕瑪信体𱜢時昆行疎吏共奴'
]
assert list(map(len,columns))==[24]*8+[20,24]
nom=[columns[0]+columns[1]+columns[2][:13],columns[2][13:]+columns[3][:6],
 columns[3][6:]+columns[4][:9],columns[4][9:]+columns[5]+columns[6][:18],
 columns[6][18:]+columns[7]+columns[8],columns[9]]
assert list(map(len,nom))==[61,17,27,57,50,24]
assert ''.join(nom)==''.join(columns)
notes=[
 'Đọc cột 1–2 và 13 chữ đầu cột 3: 61 vị trí. Giữ là 㑏 (亻守), không phải 佇 (亻宁) hay 侍 (亻寺): đã so ảnh/phông Nôm. Quở 𠵩, thẳng 倘, cha 吒, nghe 𦖑 được đối chiếu cấu tạo. Giữ 咬 theo hình in và đọc cãi theo ngữ cảnh; không đổi sang chữ khác chỉ do bảng âm. Bản Việt in sở ra, giữ đúng cách in này. Dạng lời trực tiếp Ớ sa-tan và mày/tao không bị viết lại.',
 'Đọc 11 chữ cuối cột 3 và 6 chữ đầu cột 4: 17 vị trí. Tên 衣計移加嚕瑪 đối ứng I-ghê-rê-gia Rô-ma được chép theo ảnh. Đủ Tao cứ tin những lời ... dạy phải tin mà thôi; không giữ chuỗi OCR ngắn mất hầu hết nội dung nguồn.',
 'Đọc 18 chữ cuối cột 4 và 9 chữ đầu cột 5: 27 vị trí. Giữ 㑏 lặp cùng dạng với cặp đầu; suy nghĩ 推議, một hai 没𠄩, sức 飭, giúp 執, vững vàng 凭傍. Hai bên đủ quan hệ con lấy làm mạnh, như thể là có sức giúp con tin cho vững vàng hơn.',
 'Đọc 15 chữ cuối cột 5, cột 6 và 18 chữ đầu cột 7: 57 vị trí. Dành là 𠯼 (口仃), không phải 吋 (口寸); toan 算, dỗ 𠴗, mượn 𠼦 nằm ở câu sau nên không lấy vào cặp này. Đủ dần dần ưng chịu 應𠹾, hoặc trí khôn đã bối rối, chẳng khỏi tưởng đến những lẽ ấy được và cứ ở vững lòng. Giữ 咬/cãi như ở đầu trang, nhận định ngữ cảnh được ghi rõ.',
 'Đọc 6 chữ cuối cột 7, cột 8 và cột 9 ngắn 20 chữ: 50 vị trí. Chữ Sấm được so trực tiếp với hình lặp Nôm169 cột5 chữ1, chọn 讖 thay vì nhầm 識 do nét in dính. Chứng in 証, tỏ 訴, thật 寔. Giữ 凜 theo hình có 冫 và 禾; đọc lắm theo bản Quốc ngữ là phán đoán ngữ cảnh, không coi là âm đã được bảng âm xác nhận. Sau 𢖖, trái 債, bớt 扒 theo ảnh. Sửa dấu chấm lặp chớ.. thành một dấu chấm như nguồn.',
 'Đọc đủ cột 10: 24 vị trí. Hỏi 𠳨 (口每), đừng 行, thưa 疎, lại 吏 và tên 衣計移加嚕瑪 theo ảnh. Việt Rô-ma bị ngắt dòng trong tên được ghép lại, không thêm nội dung. Câu dừng ở cùng nó vì nối trang tiếp; không gắn MISSING vì xuống trang. Nhãn nhà in bên lề và 二百八十一 không thuộc thân văn bản.'
]
numbers=[[1,2,3],[3,4],[4,5],[5,6,7],[7,8,9],[10]]
jp=HERE/'decisions.json';journal=json.loads(jp.read_text(encoding='utf-8'))
for i,(han,note,nums) in enumerate(zip(nom,notes,numbers),1):
 id=f'Cap03.176.{i}';r=by[id];assert not any(d['id']==id for d in journal),id
 original=baseline[r['cap'],r['parent_id']];viet=r['viet']
 if i==5:viet=viet.replace('chớ..','chớ.')
 if i==6:viet=viet.replace('I-ghê-rê- gia','I-ghê-rê-gia')
 paths=list(dict.fromkeys([Path(p) for a in r['images'].values() for p in a]+[WORK/'Cap_03/07_OCR_GPU/Cot_doc_v2'/f'175_c{n:02}.png' for n in nums]+[HERE/'176_candidates.png',HERE/'176_giu_sam_compare.png']))
 journal.append({'id':id,'cap':r['cap'],'reviewed_on':'2026-11-30','application_basis':'Baseline source text; direct image transcription.',
  'before_text_sha256':hashlib.sha256(json.dumps([original['han'],original['viet']],ensure_ascii=False).encode('utf-8')).hexdigest(),
  'before':{k:original.get(k) for k in ['han','viet','flags','label','score','status','resolved_source_labels']},
  'changes':{'han':han,'viet':viet,'alignment_type':'1-1','manual_nom_image_review':True,'source_ocr_unresolved':False,'score':None,'score_type':'AI_IMAGE_REVIEW_NO_AUTOMATIC_SCORE','judgement_confidence':'AI_VISUAL_CONTEXTUAL_NOT_INDEPENDENT_GOLD'},
  'flags':[0,0,0],'label':1,'note':note+' D/E/F=0/0/0 theo đối chiếu ảnh AI; sửa trích xuất không gán thành lỗi dịch. Nhãn này không phải chuyên gia hay điểm tin cậy OCR.',
  'review_method':'AI_MANUAL_NOM_COLUMN_READING','reviewer':'AI_DIRECT_IMAGE_REVIEW; not an independent human grade',
  'evidence':[{'image':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths]})
jp.write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf-8')
metadata={'nom_pdf_page':176,'viet_pdf_page':157,'independent_adjudication':False,'columns_right_to_left':columns,'column_character_counts':list(map(len,columns)),'total_character_positions':236,'status':'AI_TRANSCRIBED_ALL_COLUMNS_CONTEXTUAL_JUDGMENTS_RECORDED','rows':[{'id':f'Cap03.176.{i}','han':han} for i,han in enumerate(nom,1)],'boundary':'61/17/27/57/50/24; publisher/page margins excluded.','contextual_adjudications':['咬 retained, cãi reading contextual.','凜 retained literally, lắm contextual.','讖 compared with repeated printed source on Nôm169.'],'method':'Full pages plus all ten column crops opened; component/font and repeated-source comparison; no independent gold claim.'}
(HERE/'cap03_176_doc_tay.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
print('Nôm176 reviewed:',len(journal))
