"""Apply six explicit native-image readings, including a two-row boundary repair."""
import hashlib,json,os
from pathlib import Path
HERE=Path(__file__).resolve().parent
WORK=HERE.parent
source=WORK/'Cai_tien_quy_trinh/candidates.json'
rows={r['id']:r for r in json.loads(source.read_text(encoding='utf-8'))}
specs=[
 ('C005-006_V333-334_R007_S01_Y01',{'[字不清]':'穭'},None,
  'Ảnh gốc Hán 5–6: chú nhỏ ghi 穭吳, có bộ 禾 và 魯; bảng âm có 穭/lúa, 吳/ngô. Cả phủ Tam Đái/Quảng Oai, ít ruộng, nhiều đồng/bãi, nghề trồng và hai tục danh đều có ở Việt 333–334. Chốt ba cờ 0 sau khi khôi phục chữ, không coi chữ OCR chưa đọc là bản dịch bỏ nội dung.',
  ['Cap02_006_lua_full.png']),
 ('C006_V334_R008_S01',{'[字不清]':'𥶄'},None,
  'Ảnh gốc Hán 6: chữ sau 蘿 có bộ 竹 ở trên 嫩, là 𥶄 (⿱竹嫩), không phải chỉ 嫩. Bảng âm xác nhận 𥶄/nón, 蘿/lá. Việt 334 có đủ huyện/xã gần núi/ven sông, tre nứa, củi gỗ, bồ quỳ và tục danh lá nón; ba cờ 0.',
  ['Cap02_006_non_zoom.png','Cap02_006_non.png']),
 ('C030_V346-347_R090_S01_Y02',{'[地名待辨]':'竹批'},None,
  'Ảnh gốc Hán 30: 竹批; chữ thứ hai có 扌, không phải 木. Bảng âm 竹/trúc và 批/phê phù hợp Trúc Phê in ở Việt 347. Dậu Dương/Hạ Nông, hợp sông Đà, thành sông Nhị, xuống Bạch Hạc đều tương ứng. Khôi phục tên từ nét ảnh, không đổi bản Hán sang tên đoán.',
  ['Cap02_030_truc_phe_full.png']),
 ('C031_V347_R091_S01_Y01',{'濡河':'㵢河','[二字待辨]':'沚河'},None,
  'Ảnh gốc Hán 31: chữ đầu là 氵+雷 (㵢), dưới 雨 là 田, không phải 濡. Chú nhỏ ghi 沚河. Bảng âm xác nhận 㵢/trôi, 沚/chảy. Việt 347 có Trôi Hà/sông Chảy, bên trái sông Thao, phát nguyên Khai Hóa và Đổ Chú; đủ ý, ba cờ 0. Sửa OCR chứ không gắn lỗi tên sai cho bản Việt.',
  ['Cap02_031_troi.png','Cap02_031_song_chay.png']),
 ('C031_V347_R091_S01_Y03',{'[地名待辨]':'𣳢滂'},'remove_direction',
  'Ảnh gốc Hán 31: 𣳢滂, chữ đầu 氵+外; bảng âm 𣳢/ngòi và 滂/bàng. Các địa danh Na Căng, Tâm Phú, Bắc Hà, Thập Độ, Chư Làng, Bảo Nghĩa, Ngòi Bàng, Ngọc Uyển, Mai Quan đủ. Chuyển nguyên cụm Việt cuối "về bên trái." sang đầu cặp kế tiếp, nơi Hán bắt đầu 其左邊江. Đây là sửa ranh giới hai cặp liên tiếp; không thay từ hay xóa nội dung bản Việt.',
  ['Cap02_031_ngoi_bang_full.png']),
 ('C031-032_V347_R092_S01_Y01',{},'add_direction',
  'Đọc Hán 31 và Việt 347: 其左邊江 tương ứng cụm Việt "về bên trái." đang bị đặt ở cuối cặp trước. Chuyển nguyên cụm đó vào đầu cặp này, giữ dấu chấm của bản in và không viết lại thành câu mới. Tụ Long/Lão Quân, Bắc Tỷ, Long Sinh/Nam Đương, hợp lưu đều có; sau sửa ranh giới chốt ba cờ 0. Ranh giới dấu câu trong bản Việt và ranh giới đơn vị ý Hán khác nhau.',
  [])
]
os.environ['HF_HOME']=str(WORK/'.cache/huggingface')
os.environ['HF_HUB_OFFLINE']='1'
import torch
from sentence_transformers import SentenceTransformer
torch.set_num_threads(4)
model=SentenceTransformer('sentence-transformers/LaBSE',device='cpu')
updates=[]
direction='về bên trái.'
for id,replacements,boundary,note,crops in specs:
 r=rows[id];han=r['han'];viet=r['viet']
 for old,new in replacements.items():
  assert old in han,(id,old)
  han=han.replace(old,new)
 if boundary=='remove_direction':
  assert viet.endswith(direction)
  viet=viet[:-len(direction)]
 elif boundary=='add_direction':viet=direction+' '+viet
 updates.append((han,viet))
old_join=rows[specs[4][0]]['viet']+' '+rows[specs[5][0]]['viet']
new_join=updates[4][1]+updates[5][1]
assert old_join==new_join,'Cross-row repair must preserve every source character.'
vectors=model.encode([t for pair in updates for t in pair],normalize_embeddings=True,show_progress_bar=False)
target=HERE/'decisions.json';journal=json.loads(target.read_text(encoding='utf-8'))
seen={d['id'] for d in journal}
history_path=HERE/'decision_history.json'
history=json.loads(history_path.read_text(encoding='utf-8'))
for i,(id,replacements,boundary,note,crops) in enumerate(specs):
 if id in seen:
  prior=next(d for d in journal if d['id']==id)
  assert prior['label'] is None,'Do not silently replace a completed judgment.'
  history.append({'superseded':prior,'reason':'Native image reading and explicit cross-row boundary repair.'})
  journal.remove(prior)
  rows[id]['submission_image_review']=False
 r=rows[id];han,viet=updates[i]
 paths=list(dict.fromkeys([p for ar in r['images'].values() for p in ar]+[str(HERE/'Anh_goc'/p) for p in crops]))
 journal.append({'id':id,'cap':r['cap'],'reviewed_on':'2026-11-30',
  'before_text_sha256':hashlib.sha256(json.dumps([r['han'],r['viet']],ensure_ascii=False).encode('utf-8')).hexdigest(),
  'before':{k:r[k] for k in ['han','viet','flags','label','score','status','resolved_source_labels']},
  'changes':{'han':han,'viet':viet,'score':float(vectors[2*i]@vectors[2*i+1]),'judgement_confidence':'NATIVE_IMAGE_AND_POSITIVE_DICTIONARY_MATCH'},
  'flags':[0,0,0],'label':1,'note':note,'review_method':'AI_NATIVE_IMAGE_REVIEW_WITH_CONTEXT',
  'reviewer':'AI_DIRECT_IMAGE_REVIEW; not an independent human grade',
  'evidence':[{'image':p,'sha256':hashlib.sha256(Path(p).read_bytes()).hexdigest()} for p in paths]})
target.write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf-8')
history_path.write_text(json.dumps(history,ensure_ascii=False,indent=2),encoding='utf-8')
source.write_text(json.dumps(list(rows.values()),ensure_ascii=False,indent=2),encoding='utf-8')
print('Added',len(specs),'native-image decisions; total',len(journal))
