"""Explicit visual/contextual adjudication of eight already image-checked names."""
import copy,json,os
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
os.environ['HF_HOME']=str(WORK/'.cache/huggingface');os.environ['HF_HUB_OFFLINE']='1'
notes={
 'C070-071_V369-370_R240_S01_Y02':(0,'Đã đọc lại: chữ nguồn đang chép 芒花, bản Việt Mường Bấc. Phán đoán khác tên nên nhãn 0; không có thiếu/thừa toàn vế. Không đổi 花 thành 北 để khớp bản Việt.'),
 'C074_V371-372_R252_S01_Y02':(0,'Phán đoán khác cách gọi địa hình 顏蔘/đồi Sâm; các chặng suối Sâm, Địch Quả, số canh và chú đất nước đầy đủ. Giữ nhãn 0, ba cờ 0, không coi khác từ địa hình là mất cả chặng.'),
 'C074-075_V372_R255_S01_Y02':(1,'Đọc theo lớp tên Nôm: 輔帶 tương ứng Bò Đái trong bản Việt, 帶 có âm đái; 輔 là cách mượn âm tên địa phương theo phán đoán ngữ cảnh. Hình chữ nguồn rõ, đèo/đường hiểm/không nước đều khớp. Nhãn 1 là nhận định AI, mức vừa, không phải kết quả tra tên chuẩn độc lập.'),
 'C074-075_V372_R255_S01_Y03':(1,'Xác nhận 我 có âm ngã, 台 có âm hai trong bảng âm; hình hai chữ trùng ảnh. Vì vậy 我台/Ngã Hai tương ứng, không phải khác tên. Suối Việt/hai canh/đường hiểm/nước độc/tổng ngày đều đủ.'),
 'C075_V372_R256_S01_Y03':(0,'Phóng lớn chữ ở Hán 75 cho thấy bộ 石 dưới: 磬, không phải 聲. Giữ 磬泰 và Hinh Thái như hai bản in; phán đoán khác tên, nhãn 0. Canh rưỡi/đất hơi phẳng/nước lành đều đủ.'),
 'C076_V373_R259_S01_Y03':(1,'Phán đoán tên Nôm 唪/Bon theo ba lần lặp nhất quán suối Bon/núi Bon/Mường Bon trong cùng hành trình; không áp âm Hán phụng vào tên địa phương để tạo lỗi giả. Rừng to, một canh, đất hiểm/nước độc khớp. Nhãn 1 mức vừa theo ảnh/ngữ cảnh, không phải tra cứu tên chuẩn.'),
 'C076_V373_R259_S01_Y04':(1,'Phán đoán 唪/Bon là cùng tên Nôm lặp ở suối/núi/Mường trong ảnh Hán 76 và Việt 373. Lên núi/vào Mường, canh rưỡi, đường hơi phẳng/nước độc/tổng ngày đều khớp. Nhãn 1 mức vừa theo ảnh/ngữ cảnh.'),
 'C090_V383_R315_S01_Y02':(1,'Phóng lớn Hán 90: chữ trong thôn Phố là 庯 (bộ 广, bên trong 甫), OCR trước nhầm 庸. Sửa đúng hình chữ, không sửa theo âm đoán. 友始 đọc Hữu Thủy (始 có âm thủy), 坡螂 được đọc Bờ Bọ theo tên Nôm trong hành trình. Ba chặng/ba canh rưỡi/tổng ngày đầy đủ; nhãn 1 theo phán đoán AI.')
}
target=HERE/'decisions.json';journal=json.loads(target.read_text(encoding='utf-8'));history_path=HERE/'decision_history.json';history=json.loads(history_path.read_text(encoding='utf-8'))
source=WORK/'Cai_tien_quy_trinh/candidates.json';data=json.loads(source.read_text(encoding='utf-8'));byid={r['id']:r for r in data}
changed=byid['C090_V383_R315_S01_Y02'];han=changed['han'].replace('庸村','庯村');assert han!=changed['han']
import torch
from sentence_transformers import SentenceTransformer
torch.set_num_threads(4)
model=SentenceTransformer('sentence-transformers/LaBSE',device='cpu')
vectors=model.encode([han,changed['viet']],normalize_embeddings=True,show_progress_bar=False)
score=float(vectors[0]@vectors[1])
for d in journal:
    if d['id'] not in notes:continue
    assert d['label'] is None,'Revision must not silently overwrite a completed prior judgment.'
    history.append({'superseded':copy.deepcopy(d),'reason':'Explicit contextual adjudication requested by user; confidence/method retained in revised note.'})
    label,note=notes[d['id']];d.update(label=label,flags=[0,0,0],note=note,review_method='AI_VISUAL_CONTEXTUAL_JUDGEMENT')
    d['changes']['judgement_confidence']='MEDIUM' if 'Phán đoán' in note or 'phán đoán' in note else 'IMAGE_AND_DICTIONARY'
    if d['id']==changed['id']:d['changes'].update(han=han,score=score)
    byid[d['id']]['submission_image_review']=False
target.write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf-8');history_path.write_text(json.dumps(history,ensure_ascii=False,indent=2),encoding='utf-8');source.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
print('Eight contextual name decisions recorded; one source glyph corrected; fresh cosine:',score)
