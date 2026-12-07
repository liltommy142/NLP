"""Review native PDF image pixels, then recalculate cosine for changed Hán text."""
import hashlib,json,os
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
os.environ['HF_HOME']=str(WORK/'.cache/huggingface');os.environ['HF_HUB_OFFLINE']='1'
source=WORK/'Cai_tien_quy_trinh/candidates.json';rows={r['id']:r for r in json.loads(source.read_text(encoding='utf-8'))}
decisions=[
 ('C012_V337_R034_S01_Y01','紫泥','紫沈',[0,0,0],1,
  'Ảnh nhúng PDF gốc 2432×4702 cho thấy 冘 sau bộ 氵: 沈, không phải 泥. Sửa 紫泥 thành 紫沈 (Tử Trầm). 安 có âm yên; núi ở Yên Sơn, trước thuộc Chương Đức, đất bằng nổi mấy ngọn/đá cao đều tương ứng. Đây là sửa OCR theo nét ảnh, không sửa bản Hán để khớp tên đoán.',
  ['Cap02_012.png','Cap02_012_zi_chen.png']),
 ('C007_V334_R013_S01','[二字待辨]','神祠',[0,0,0],1,
  'Đọc ảnh gốc Hán 7: phán đoán 神祠, đối chiếu chữ 神 ở ngay cụm 八郎神祠 cùng trang để nhận nét 申; chỗ chữ bị dấu son đè được nhận theo hình và ngữ cảnh. Việt 334 ghi nay có đền thờ, tương ứng với 神祠. Ghi rõ đây là quyết định AI có phán đoán nét chữ, không phải chuyên gia xác nhận.',
  ['Cap02_007.png','Cap02_007_tu.png','Cap02_007_shen.png']),
 ('C019-020_V341_R056_S01_Y01','[二字待辨]','尚廟',[1,0,0],0,
  'Ảnh gốc Hán 19: chú nhỏ gồm hai cột, đọc phải sang trái 俗名／尚廟; không phải chỗ trắng hay hai chữ ở dưới 名. Khôi phục 尚廟. Việt 341 chỉ ghi trên núi Sáng có đền Đế Thuấn, không có tục danh 尚廟; OMISSION=1 cho phần tên tục bị bỏ. Không tự bổ sung lời dịch vào cột Việt.',
  ['Cap02_019.png','Cap02_019_tucdanh_full.png']),
 ('C019-020_V341_R056_S01_Y02',None,None,[0,0,0],1,
  'Ảnh gốc Hán 19–20 xác nhận 高 là chữ đang viết, không sửa thành 畝. Bảng âm có 高 đọc sào, nên 數高/vài sào tương ứng; còn đủ núi đất thấp, đỉnh ghế chéo, trăm bung mạ và chú 40/4000 bó. Chốt ba cờ 0 theo ảnh và âm Nôm, không coi đơn vị là lỗi chỉ vì đọc cao theo Hán Việt.',
  ['Cap02_019.png','Cap02_020.png','Cap02_020_area.png'])
]
import torch
from sentence_transformers import SentenceTransformer
torch.set_num_threads(4);model=SentenceTransformer('sentence-transformers/LaBSE',device='cpu')
texts=[]
for id,old,new,flags,label,note,evidence in decisions:
    r=rows[id];han=r['han'].replace(old,new) if old else r['han'];texts.extend([han,r['viet']])
vectors=model.encode(texts,normalize_embeddings=True,show_progress_bar=False)
target=HERE/'decisions.json';journal=json.loads(target.read_text(encoding='utf-8'));seen={d['id'] for d in journal}
for i,(id,old,new,flags,label,note,evidence) in enumerate(decisions):
    assert id not in seen,id
    r=rows[id];han=texts[2*i]
    changes={'han':han,'score':float(vectors[2*i]@vectors[2*i+1]),'judgement_confidence':'VISUAL_CONTEXTUAL' if id.startswith('C007_') else 'NATIVE_IMAGE_AND_DICTIONARY'}
    paths=list(dict.fromkeys([p for side in r['images'].values() for p in side]+[str(HERE/'Anh_goc'/p) for p in evidence]))
    journal.append({'id':id,'cap':r['cap'],'before_text_sha256':hashlib.sha256(json.dumps([r['han'],r['viet']],ensure_ascii=False).encode('utf-8')).hexdigest(),
      'before':{k:r[k] for k in ['han','viet','flags','label','score','status','resolved_source_labels']},'changes':changes,
      'flags':flags,'label':label,'note':note,'review_method':'AI_NATIVE_IMAGE_REVIEW_WITH_CONTEXT',
      'reviewer':'AI_DIRECT_IMAGE_REVIEW; not an independent human grade',
      'evidence':[{'image':p,'sha256':hashlib.sha256(Path(p).read_bytes()).hexdigest()} for p in paths]})
target.write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf-8')
print('Native image decisions:',len(decisions),'journal:',len(journal))
