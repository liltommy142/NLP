"""Read full Nôm174 / Quốc ngữ159; preserve layout and OCR provenance."""
import hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
rows=json.loads((WORK/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf-8'));by={r['id']:r for r in rows}
baseline={(r['cap'],r['id']):r for r in json.loads((WORK/'Cai_tien_quy_trinh/baseline.json').read_text(encoding='utf-8'))}
columns=[
 '段次𦒹𨒒𦊚',
 '𠰺朱別欺魔鬼感𠴗些補𢚸篭忌時沛𢶢吏貝奴𱺵体𱜢',
 '斫次𠄩魔鬼滑用麻感𠴗些欺斤𣩂𱺵奴排各罪磊些㐌犯𪡔',
 '畧𩈘些朱些𢜝㤥過理麻補𢚸篭忌德主𡗶裊昆沛干歹𠨪体',
 '氏時沛據没理終尼𱺵𱒢平昆汝旦仍罪磊命濫丕麻生𪡔𢚸',
 '謙讓咹𡅧罪吧篭忌德主𡗶時事氏實𱺵恩德主𡗶扶護平欺',
 '昆汝旦罪磊命麻𪡔貝𦇒𢗼𢜝我𢚸庄群悶篭忌女油昆議㐌',
 '固𡗉理孟麻斷浪德主𡗶㐌補命吧庄群固体𱜢朱特𡂳靈魂',
 '女默𢚸時氏𱺵實斫魔鬼固意濫朱昆秩事篭忌麻渚',
 '丕欺氏昆強沛𪡔飭於謙讓吧忌𢚸苓無窮德主𡗶欣女時買'
]
assert list(map(len,columns))==[5,22,24,24,24,24,24,24,21,24]
nom=[columns[0]+'\n'+columns[1]+'\n'+columns[2]+columns[3][:17],
 columns[3][17:]+columns[4]+columns[5][:22],columns[5][22:]+columns[6]+columns[7]+columns[8],columns[9]]
assert [len(x.replace('\n','')) for x in nom]==[68,53,71,24]
assert ''.join(nom).replace('\n','')==''.join(columns)
notes=[
 'Khôi phục tiêu đề 5 chữ, phụ đề 22 chữ và đoạn thân 41 chữ. Bốn là 𦊚 (罒本), hai 𠄩 (台二). Phụ đề Quốc ngữ chữ nghiêng bị OCR làm hỏng được đọc trọn lại theo ảnh. Trước giữ 畧, hãi 㤥 (忄亥), không dùng 駭 (馬亥). Giữ 滑 theo hình in, đọc quen theo đối ứng/ngữ cảnh như các trang trước. Ba khối cùng hàng nên Alignment_Type=N-M. Không gắn MISSING cho phụ đề từng bị công cụ bỏ, vì nguồn Việt có đủ.',
 'Đọc 7 chữ cuối cột 4, cột 5 và 22 chữ đầu cột 6: 53 vị trí. Cơn 干, ngặt 歹, nghèo 𠨪 (危堯), ví 𱒢, ăn 咹, năn 𡅧 (口難) được so ảnh/font/bảng cấu tạo. Giữ các đối ứng một lẽ chung, khiêm nhường ăn năn tội và trông cậy; không bỏ mất chữ lòng ở cuối cột 5.',
 'Đọc 2 chữ cuối cột 6, cột 7–8 và cột 9 ngắn 21 chữ: 71 vị trí. Bối rối là 貝𦇒 (糹磊), khác 𦆹 (糹對); ngã 我, nhiều 𡗉, nghĩ 議, mạnh 孟, đoán 斷. Giữ các vế điều kiện và kết luận theo đúng thứ tự. Bản Việt thật sự in mà chớ ở cuối, không tự chuẩn hóa thành từ khác.',
 'Đọc toàn bộ cột 10: 24 vị trí. Vậy khi ấy, con càng phải ra sức ở khiêm nhường và cậy lòng lành vô cùng Đức Chúa Trời hơn nữa thì mới. Càng 強, sức 飭, mới 買 theo ảnh. Bỏ chữ lề nhãn nhà in 打賊齋靈 và số trang 二百八十三 khỏi thân dữ liệu; không xem chúng là nội dung dịch bị thiếu. Câu nối trang tiếp sau nên MISSING=0.'
]
numbers=[[1,2,3,4],[4,5,6],[6,7,8,9],[10]]
jp=HERE/'decisions.json';journal=json.loads(jp.read_text(encoding='utf-8'))
for i,(han,note,nums) in enumerate(zip(nom,notes,numbers),1):
 id=f'Cap03.174.{i}';r=by[id];assert not any(d['id']==id for d in journal),id
 original=baseline[r['cap'],r['parent_id']];viet=r['viet']
 if i==1:viet='ĐOẠN THỨ SÁU MƯƠI BỐN\nDạy cho biết khi ma quỷ cám dỗ ta bỏ lòng trông cậy thì phải chống lại với nó là thể nào.\nChước thứ hai, ma quỷ quen dùng mà cám dỗ ta khi gần chết là nó bày các tội lỗi ta đã phạm ra trước mặt ta cho ta sợ hãi quá lẽ mà bỏ lòng trông cậy Đức Chúa Trời.'
 paths=list(dict.fromkeys([Path(p) for a in r['images'].values() for p in a]+[WORK/'Cap_03/07_OCR_GPU/Cot_doc_v2'/f'173_c{n:02}.png' for n in nums]+[HERE/'174_candidates.png']))
 journal.append({'id':id,'cap':r['cap'],'reviewed_on':'2026-11-30','application_basis':'Baseline source text; direct image transcription.',
  'before_text_sha256':hashlib.sha256(json.dumps([original['han'],original['viet']],ensure_ascii=False).encode('utf-8')).hexdigest(),
  'before':{k:original.get(k) for k in ['han','viet','flags','label','score','status','resolved_source_labels']},
  'changes':{'han':han,'viet':viet,'alignment_type':'N-M' if i==1 else '1-1','manual_nom_image_review':True,'source_ocr_unresolved':False,'score':None,'score_type':'AI_IMAGE_REVIEW_NO_AUTOMATIC_SCORE','judgement_confidence':'AI_VISUAL_CONTEXTUAL_NOT_INDEPENDENT_GOLD'},
  'flags':[0,0,0],'label':1,'note':note+' D/E/F=0/0/0 theo đọc ảnh AI; giữ các phán đoán ngữ cảnh rõ ràng, không coi là chấm chuyên gia hay độ tin cậy OCR.',
  'review_method':'AI_MANUAL_NOM_COLUMN_READING','reviewer':'AI_DIRECT_IMAGE_REVIEW; not an independent human grade',
  'evidence':[{'image':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths]})
jp.write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf-8')
metadata={'nom_pdf_page':174,'viet_pdf_page':159,'independent_adjudication':False,'columns_right_to_left':columns,'column_character_counts':list(map(len,columns)),'total_character_positions':216,'status':'AI_TRANSCRIBED_ALL_COLUMNS_CONTEXTUAL_JUDGMENTS_RECORDED','rows':[{'id':f'Cap03.174.{i}','han':han} for i,han in enumerate(nom,1)],'boundary':'68 including title/subtitle /53/71/24; publisher margin and page number excluded.','contextual_adjudications':['滑 retained literally; quen reading contextual.'],'method':'Both source pages and all ten column crops opened; font/component comparisons; no independent gold claim.'}
(HERE/'cap03_174_doc_tay.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
print('Nôm174 reviewed:',len(journal))
