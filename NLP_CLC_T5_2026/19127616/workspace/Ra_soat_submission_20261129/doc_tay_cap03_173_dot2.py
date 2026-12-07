"""Finish Nôm173 direct-image reading; uncertain readings are explicitly contextual."""
import hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
rows=json.loads((WORK/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf-8'));by={r['id']:r for r in rows}
baseline={(r['cap'],r['id']):r for r in json.loads((WORK/'Cai_tien_quy_trinh/baseline.json').read_text(encoding='utf-8'))}
columns=[
 '塊斫魔鬼拱𪡔如𥙩𱤯械奴麻𢶢把奴吧昆仕濫朱創名德主',
 '𡗶實係𨁮𱜢昆汝旦罪磊命時昆沛𢗼𢞂𤴬疸爲㐌秩𢚸主慄',
 '郎重無窮羕氏雙離拱沛於凭傍忌功業無窮德主支秋麻嗔',
 '德主𡗶赦罪朱油欺昆擬命㐌𧡊德主支秋判𥪞𢚸浪昆庄特',
 '計𱺵昆𦍫𠊚時拱庄年補𢚸篭忌𠊚没沛於格慄謙讓麻嘆咀',
 '共𠊚浪禮主碎實𱺵主碎補碎共罰碎代代爲罪磊碎時甚沛',
 '仍麻碎敢忌𢚸苓主碎時強甚沛欣女丕碎嗔主碎傷祜物慄',
 '𢤞𨳒尼㐌當罰無窮雙離主碎㐌𥙩泖聖𠊚麻贖禮等贖罪碎',
 '碎悶𡂳靈魂𨕭坭𢝙𡲈麻𠿿𠱝主碎代代碎没忌主碎共付律',
 '命𥪞𢬣主碎主碎定朱碎体𱜢時年体氏爲主碎𱺵主固法無'
]
assert list(map(len,columns))==[24]*10
nom=[columns[0]+columns[1][:1],columns[1][1:]+columns[2][:6],columns[2][6:]+columns[3][:6],
 columns[3][6:]+columns[4]+columns[5]+columns[6][:15],columns[6][15:]+columns[7][:8],
 columns[7][8:19],columns[7][19:]+columns[8][:16],columns[8][16:]+columns[9][:5],columns[9][5:]]
assert list(map(len,nom))==[25,29,24,81,17,11,21,13,19]
assert ''.join(nom)==''.join(columns)
for i in [1,8,9]:assert by[f'Cap03.173.{i}']['han']==nom[i-1],i
notes={
 2:'Đọc cột 2 từ chữ 2 đến 24 và 6 chữ đầu cột 3: 29 vị trí. So hình xác định lần 𨁮 (足吝), không phải 𨁪 (足酉); lo 𢗼 (忄户), buồn 𢞂, đau 𤴬 (疒刀), đớn 疸, rất 慄. Dường 羕, sang 郎 được giữ theo hình in. Không thay chữ nguồn bằng chữ Hán có âm thuận hơn.',
 3:'Đọc 18 chữ cuối cột 3 và 6 chữ đầu cột 4: 24 vị trí. Đủ Song le, cũng phải ở vững vàng, cậy công nghiệp vô cùng Đức Chúa Giê-su mà xin Đức Chúa Trời tha tội cho. Giữ 凭傍/vững vàng, 支秋/Giê-su, 嗔/xin và 赦/tha theo ảnh.',
 4:'Đọc 18 chữ cuối cột 4, toàn bộ cột 5–6 và 15 chữ đầu cột 7: 81 vị trí. Chiên là 𦍫 (羊玄), trông 篭 (竹竜), thấy 𧡊, thở 咀; các cấu tạo được so với ảnh và font. Bản Việt in thậm phải ở cả hai vị trí, sửa OCR thầm phai/thậm phải chưa đúng dấu. Giữ một câu lời nguyện theo nguồn, không cắt giữa mệnh đề điều kiện và lời nguyện chỉ để tăng số dòng.',
 5:'Đọc 9 chữ cuối cột 7 và 8 chữ đầu cột 8: 17 vị trí. Hèn 𢤞 (忄賢), mọn 𨳒 (門小), không phải 閑 (門木), được phân biệt bằng ảnh/font. Chữ xem được giữ nguyên hình 祜: nét phải có dạng 古, nét trái tương tự 礻. Âm xem là phán đoán theo đúng vị trí đối ứng Quốc ngữ; không đổi sang 袩 vì bảng âm mong đợi. Đây là quyết định AI theo ảnh/ngữ cảnh, chưa có xác nhận chuyên gia về dị thể này.',
 6:'Đọc cột 8 chữ 9 đến 19: 11 vị trí. Đủ Song le Chúa tôi đã lấy Máu Thánh Người mà chuộc. Máu là 泖 (氵卯), thánh 聖, chuộc 贖; không giữ chuỗi OCR sai chữ. Bản Việt và Nôm đều kết đoạn tại chuộc, không suy ra MISSING từ câu ngắn.',
 7:'Đọc 5 chữ cuối cột 8 và 16 chữ đầu cột 9: 21 vị trí. Đấng 等, chuộc 贖, muốn 悶, rỗi 𡂳 (口磊), lên 𨕭, nơi 坭, vui 𢝙 (忄盃), vẻ 𡲈 (尾文), ngợi 𠿿, khen 𠱝 được đối chiếu theo ảnh/cấu tạo. Sửa đầu ra Nôm hoàn toàn nhưng giữ văn Việt theo bản in.'
}
numbers={2:[2,3],3:[3,4],4:[4,5,6,7],5:[7,8],6:[8],7:[8,9]}
jp=HERE/'decisions.json';journal=json.loads(jp.read_text(encoding='utf-8'))
for i,note in notes.items():
 id=f'Cap03.173.{i}';r=by[id];assert not any(d['id']==id for d in journal),id
 original=baseline[r['cap'],r['parent_id']];viet=r['viet']
 if i==4:viet=viet.replace('Người răng','Người rằng').replace('thầm phai','thậm phải')
 paths=list(dict.fromkeys([Path(p) for a in r['images'].values() for p in a]+[WORK/'Cap_03/07_OCR_GPU/Cot_doc_v2'/f'172_c{n:02}.png' for n in numbers[i]]+[HERE/'173_candidates.png',HERE/'173_candidates2.png']))
 journal.append({'id':id,'cap':r['cap'],'reviewed_on':'2026-11-30','application_basis':'Baseline source text; direct image transcription.',
  'before_text_sha256':hashlib.sha256(json.dumps([original['han'],original['viet']],ensure_ascii=False).encode('utf-8')).hexdigest(),
  'before':{k:original.get(k) for k in ['han','viet','flags','label','score','status','resolved_source_labels']},
  'changes':{'han':nom[i-1],'viet':viet,'alignment_type':'1-1','manual_nom_image_review':True,'source_ocr_unresolved':False,'score':None,'score_type':'AI_IMAGE_REVIEW_NO_AUTOMATIC_SCORE','judgement_confidence':'AI_VISUAL_CONTEXTUAL_NOT_INDEPENDENT_GOLD'},
  'flags':[0,0,0],'label':1,'note':note+' D/E/F=0/0/0 theo đối chiếu nội dung trên hai ảnh, sửa lỗi OCR không gán thành lỗi dịch. Nhãn 1 là nhận định đọc ảnh AI; không có điểm OCR hay nhãn độc lập.',
  'review_method':'AI_MANUAL_NOM_COLUMN_READING','reviewer':'AI_DIRECT_IMAGE_REVIEW; not an independent human grade',
  'evidence':[{'image':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths]})
jp.write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf-8')
metadata={'nom_pdf_page':173,'viet_pdf_page':160,'independent_adjudication':False,'columns_right_to_left':columns,'column_character_counts':list(map(len,columns)),'total_character_positions':240,'status':'AI_TRANSCRIBED_ALL_COLUMNS_CONTEXTUAL_JUDGMENTS_RECORDED','rows':[{'id':f'Cap03.173.{i}','han':han} for i,han in enumerate(nom,1)],'boundary':'25/29/24/81/17/11/21/13/19; page margin excluded.','contextual_adjudications':['Printed 祜 retained literally; xem reading contextual, not dictionary-confirmed.'],'method':'Both full source pages and ten column crops opened; component/font comparisons for difficult characters. No independent gold claim.'}
(HERE/'cap03_173_doc_tay.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
print('Finished Nôm173 review:',len(journal))
