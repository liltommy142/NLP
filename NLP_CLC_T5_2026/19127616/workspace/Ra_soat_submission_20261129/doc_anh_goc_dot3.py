"""Seven native-image decisions; execute once, then use ap_dung.py idempotently."""
import hashlib,json,os
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
source=WORK/'Cai_tien_quy_trinh/candidates.json'
rows={r['id']:r for r in json.loads(source.read_text(encoding='utf-8'))}
specs=[
 ('C028_V345_R079_S01',[('[地名待辨]','𨃴穠')],[],1,'MEDIUM_VISUAL_PHONETIC_CONTEXT',
  'Ảnh gốc Hán 28: 足+骨 là 𨃴, sau là 禾+農 (穠), giữ bộ 禾 theo ảnh, không tự đổi sang 火 để lấy chữ 燶/nung. Bảng âm xác nhận 𨃴/gót, 穠/nồng. Phán đoán AI chấp nhận cách mượn âm nồng/nung trong địa danh Gót Nung theo ngữ cảnh cùng chuỗi Hoàng Cương–Hạ Nông–Tam Nông và chỗ hợp sông Thao; đây là nhận định ngữ cảnh mức vừa, không phải xác minh địa danh độc lập. Ba cờ nội dung 0.',
  ['Cap02_028_got_nung_full.png']),
 ('C028_V346_R081_S01',[('[地名待辨]','𣳢容、𣳢權、𣳢北察')],[],0,'VISUAL_CONTEXTUAL_NAME_DIFFERENCE',
  'Ảnh gốc Hán 28: ba tên 𣳢容、𣳢權、𣳢北察. Chữ đầu 氵+外 đọc ngòi; 容 là 宀+谷, không có 必/山 để đọc thành 密. Việt 346 in Ngòi Mật, Ngòi Quyền, Ngòi Bắc sát. Đủ ba xứ và ba động, nên D/E/F=0/0/0; nhãn 0 ghi khác mặt tên 𣳢容/Ngòi Mật. Giữ nguyên lời Việt; không dùng việc thiếu âm trong từ điển làm bằng chứng duy nhất.',
  ['Cap02_028_ngoi_names.png']),
 ('C029_V346_R083_S01_Y01',[('[二字待辨]','滝牛')],[],0,'IMAGE_AND_POSITIVE_DICTIONARY_MATCH',
  'Ảnh gốc Hán 29: tục hiệu 滝牛, bảng âm có 滝/sông và 牛/ngâu. Việt 346 ghi sông Ngâu, đúng tục hiệu; đủ Vân Nam, Nguyên Giang, Thủy Vĩ, Sơn Yêu, các thôn và hợp lưu bên trái. Chính bản Việt in An Hà ở lần này, nhưng vài dòng sau in Âu Hà; Hán ghi 漚河 (漚/âu). Giữ An Hà đúng ảnh, nhãn 0 ghi bất đồng tên bản in, không sửa lỗi bản in thành OCR và không gắn thêm/bớt cả vế.',
  ['Cap02_029_song_ngau.png']),
 ('C030_V346_R087_S01',[('[四處地名待辨]','𣳢韻、𣳢牢、𣳢溫、𣳢𦹵')],[],0,'VISUAL_CONTEXTUAL_NAME_DIFFERENCE',
  'Ảnh gốc Hán 30: bốn tên 𣳢韻、𣳢牢、𣳢溫、𣳢𦹵; chữ cuối ⿰草古 là 𦹵/cỏ. Có đủ Yên Lập, Yên Sào, Yên Dưỡng, bốn xứ ngòi và Cù Đường, ba cờ 0. Chữ tên thứ ba có 氵 và khối 溫, không phải cấu tạo 盈 của 溋; Việt in Ngòi Doanh. Phán đoán AI giữ nhãn 0 cho khác tên thứ ba; không thay chữ nguồn thành 溋 để làm khớp bản Việt.',
  ['Cap02_030_four_ngoi.png','Cap02_030_co.png']),
 ('C031-032_V347_R092_S01_Y02',[('[地名待辨]','𣳢夜、𣳢殘'),('[地名待辨]','𣳢生'),('[地名待辨]','𣳢淎')],[],1,'IMAGE_AND_POSITIVE_DICTIONARY_MATCH',
  'Ảnh gốc Hán 31: đọc đủ 𣳢夜、𣳢殘 ở đầu danh sách, sau 春韶 là 𣳢生, sau 復禮 là 𣳢淎. Chữ cuối là 氵+奉 (淎), không phải 湊; bảng âm xác nhận 夜/dạ, 殘/tàn, 生/sinh, 淎/vụng. Việt 347 có đúng Ngòi Dạ, Ngòi Tàn, Ngòi Sinh, Ngòi Vụng và các xã còn lại cùng thứ tự, bờ trái/hạ lưu đều đủ. D/E/F=0/0/0, nhãn 1 sau sửa OCR.',
  ['Cap02_031_shore.png','Cap02_031_ngoi_vung.png']),
 ('C031-032_V347_R092_S01_Y03',[('[地名待辨]','𣳢屢'),('[地名待辨]','𣳢茹使')],[],1,'IMAGE_AND_POSITIVE_DICTIONARY_MATCH',
  'Ảnh gốc Hán 31: 𣳢屢 và 𣳢茹使; bảng âm có 屢/lũ, 茹/nhà, 使/sứ. Việt 347 ghi Ngòi Lũ, Tu Vũ, Thuần Mục, Bảo Ái, Đại Đồng, Ngòi Nhà Sứ về bờ phải; các mục và hướng đều tương ứng. Khôi phục chữ đọc được thay placeholder rồi chốt ba cờ 0, nhãn 1.',
  ['Cap02_031_right_shore.png']),
 ('C032_V347-348_R093_S01_Y01',[('[二字待辨]','滝奇'),('濡河','㵢河')],[('sông Chay','sông Chảy')],1,'IMAGE_AND_POSITIVE_DICTIONARY_MATCH',
  'Ảnh gốc Hán 32: chú 俗呼滝奇, bảng âm 滝/sông, 奇/cả. Chữ sông kế là 㵢 (氵+雷), dưới 雨 thấy 田; sửa 濡 thành 㵢 như ảnh Hán 31. Việt 347 in sông Chảy có dấu hỏi, sửa OCR Chay thành Chảy. Sông Cả/đại giang được gọi một lần trong Việt, không coi việc không lặp 大江 và tục danh đồng nghĩa là bỏ ý. Đủ Lô, Bình Nguyên/Minh sử, bên trái sông Chảy, Vân Nam/Giáo Hóa trưởng quan; D/E/F=0/0/0, nhãn 1.',
  ['Cap02_032_song_ca.png','Cap02_032_troi_full.png'])
]
os.environ['HF_HOME']=str(WORK/'.cache/huggingface');os.environ['HF_HUB_OFFLINE']='1'
import torch
from sentence_transformers import SentenceTransformer
torch.set_num_threads(4);model=SentenceTransformer('sentence-transformers/LaBSE',device='cpu')
texts=[]
for id,hr,vr,label,confidence,note,crops in specs:
 r=rows[id];han=r['han'];viet=r['viet']
 for old,new in hr:
  assert old in han,(id,old)
  han=han.replace(old,new,1)
 for old,new in vr:
  assert old in viet,(id,old)
  viet=viet.replace(old,new,1)
 texts.extend([han,viet])
vectors=model.encode(texts,normalize_embeddings=True,show_progress_bar=False)
target=HERE/'decisions.json';journal=json.loads(target.read_text(encoding='utf-8'))
history_path=HERE/'decision_history.json';history=json.loads(history_path.read_text(encoding='utf-8'))
for i,(id,hr,vr,label,confidence,note,crops) in enumerate(specs):
 prior=next((d for d in journal if d['id']==id),None)
 if prior:
  assert prior['label'] is None,'Do not overwrite a completed decision.'
  history.append({'superseded':prior,'reason':'Native image transcription and explicit positive phonetic/contextual evidence.'})
  journal.remove(prior);rows[id]['submission_image_review']=False
 r=rows[id];paths=list(dict.fromkeys([p for ar in r['images'].values() for p in ar]+[str(HERE/'Anh_goc'/p) for p in crops]))
 journal.append({'id':id,'cap':r['cap'],'reviewed_on':'2026-11-30',
  'before_text_sha256':hashlib.sha256(json.dumps([r['han'],r['viet']],ensure_ascii=False).encode('utf-8')).hexdigest(),
  'before':{k:r[k] for k in ['han','viet','flags','label','score','status','resolved_source_labels']},
  'changes':{'han':texts[2*i],'viet':texts[2*i+1],'score':float(vectors[2*i]@vectors[2*i+1]),'judgement_confidence':confidence},
  'flags':[0,0,0],'label':label,'note':note,'review_method':'AI_NATIVE_IMAGE_REVIEW_WITH_CONTEXT',
  'reviewer':'AI_DIRECT_IMAGE_REVIEW; not an independent human grade',
  'evidence':[{'image':p,'sha256':hashlib.sha256(Path(p).read_bytes()).hexdigest()} for p in paths]})
target.write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf-8')
history_path.write_text(json.dumps(history,ensure_ascii=False,indent=2),encoding='utf-8')
source.write_text(json.dumps(list(rows.values()),ensure_ascii=False,indent=2),encoding='utf-8')
print('Added',len(specs),'decisions; journal',len(journal))
