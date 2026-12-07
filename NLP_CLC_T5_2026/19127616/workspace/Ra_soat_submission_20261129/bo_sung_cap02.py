"""Append decisions for explicitly inspected Cap_02 images; preserve earlier journal."""
import hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
rows=json.loads((WORK/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf-8'));byid={r['id']:r for r in rows}
target=HERE/'decisions.json';decisions=json.loads(target.read_text(encoding='utf-8'));seen={d['id'] for d in decisions}

def add(id,flags,label,note,changes=None):
    assert id not in seen,id
    row=byid[id];evidence=list(dict.fromkeys(p for paths in row['images'].values() for p in paths))
    decisions.append({'id':id,'cap':row['cap'],'before_text_sha256':hashlib.sha256(json.dumps([row['han'],row['viet']],ensure_ascii=False).encode('utf-8')).hexdigest(),
      'before':{k:row[k] for k in ['han','viet','flags','label','score','status','resolved_source_labels']},'changes':changes or {},
      'flags':flags,'label':label,'note':note,'reviewer':'AI_DIRECT_IMAGE_REVIEW; not an independent human grade',
      'evidence':[{'image':p,'sha256':hashlib.sha256(Path(p).read_bytes()).hexdigest()} for p in evidence]});seen.add(id)

clean_notes={
 'C005_V333_R006_S01_Y01':'Hán 5/Việt 333: Quốc Oai, Từ Liêm, Đan Phượng, bãi dâu và nghề tằm/dệt tương ứng đầy đủ. Bất định về tên vải ở phần sau không thuộc phần này.',
 'C005-006_V333-334_R007_S01_Y02':'Hán 6/Việt 334: Đoan Hùng nhiều núi rừng, dân thưa tương ứng; chữ Nôm chưa rõ nằm ở phần 1.',
 'C005-006_V333-334_R007_S01_Y03':'Hán 6/Việt 334: Lâm Thao, ruộng rộng, hộ dân giàu có tương ứng; không kế thừa cờ chưa rõ của phần 1.',
 'C008_V335_R019_S01_Y02':'Hán 8/Việt 335: chùa, động, dấu trán và dấu chân người lớn đều có đủ.',
 'C008_V335_R019_S01_Y03':'Hán 8/Việt 335: Thiên Phúc, ao, lầu chuông, Đạo Hạnh, niên hiệu và năm thứ 9 đều tương ứng.',
 'C010_V336_R027_S01_Y01':'Hán 10/Việt 336: Cao Bộ, Tốt Động, Đăng Tiên và đồng bằng tương ứng.',
 'C010_V336_R027_S01_Y02':'Hán 10/Việt 336: 餘皆居沿山一帶 tương ứng các xã còn lại ở ven núi.',
 'C010_V336_R027_S01_Y04':'Hán 10/Việt 336: xã/thôn trưởng gọi lang đạo, giống Lạc Thổ tương ứng; tên Hạ Bì chưa rõ ở phần 3 không thuộc phần này.',
 'C012_V337_R034_S01_Y02':'Hán 12/Việt 337: hang đá, chùa Vô Vi và nước hồ bao bọc tương ứng. Không phân bố vấn đề chữ tên núi ở phần 1 sang phần này.',
 'C018_V340-341_R052_S01_Y01':'Hán 18/Việt 340: Lịch Sơn, Yên Lịch, Sơn Dương, Sư Khổng, Đương Đạo và 5–6 đỉnh núi đất tương ứng.',
 'C018_V340-341_R052_S01_Y02':'Hán 18/Việt 340: nhánh xuống Lập Thạch, núi Sáng và núi Hoàng Chỉ ở Tam Dương tương ứng.',
 'C018_V340-341_R052_S01_Y04':'Hán 18/Việt 340–341: được hái ăn, không mang đi, mang đi thì lạc đường đều có đủ.',
 'C019_V341_R054_S01_Y01':'Hán 18–19/Việt 341: miếu Thuấn ở Yên Lịch, một tổng sáu xã phụng thờ tương ứng; địa danh Nôm chưa rõ nằm ở phần 2.',
 'C019-020_V341_R056_S01_Y03':'Hán 20/Việt 341: tục truyền Thuấn cấy lúa, do đó gọi Bách Bung đều có đủ.',
 'C020_V341-342_R057_S01_Y02':'Hán 20/Việt 341–342: hạ lưu qua xã Sơn Dương đến Lữ Lương/Tam Dương tương ứng; địa danh phát nguồn chưa đọc rõ ở phần trước không thuộc phần này.',
 'C020-021_V342_R060_S01_Y02':'Hán 21/Việt 342: Dã Năng, đầu nguồn sông Đào, đất rộng màu mỡ, đắp thành, lập nước và tôn Đào Lang vương tương ứng.',
 'C020-021_V342_R060_S01_Y03':'Hán 21/Việt 342: đem quân xuống đông, tranh nước/đánh nhau với Nam Việt vương tương ứng. Giữ tên Nam Việt vương đúng bản in hai bên.',
 'C023_V342-343_R064_S01_Y01':'Hán 23/Việt 342–343: 阮伯聰 đọc Nguyễn Bá Thông, đúng tên trong Việt. Tra bảng âm địa phương xác nhận 聰=thông; đính chính nhận xét tên khác trong hồ sơ trước. Các vế thác/đê đều có.',
 'C023_V342-343_R064_S01_Y02':'Hán 23/Việt 343: núi Tản trấn Bắc và dòng sông Đà về Đông tương ứng theo bản dịch nghĩa thơ.'
}
for id,note in clean_notes.items():add(id,[0,0,0],1,'Đối chiếu ảnh trực tiếp: '+note)
add('C008_V335_R019_S01_Y01',[0,0,0],0,'Đã mở Hán 8 và Việt 335: tên thời Trần ghi 仙跡山 (Tiên Tích) nhưng Việt Phật Tích; không mất/thêm vế, nhãn 0 do khác tên.')
add('C016-017_V339-340_R047_S01_Y01',[0,0,0],0,'Đã mở Hán 16–17 và Việt 339–340: 南安志/An Nam chí, 宣化府/phủ Tuyên Quang khác tên/chữ, giữ nguồn và nhãn 0; không mất hoặc thêm toàn vế. Tên núi chữ cổ vẫn cần kiểm tự dạng, không dùng nhãn này làm chuẩn OCR.')
add('C018_V340-341_R052_S01_Y03',[0,0,0],0,'Đã mở Hán 18 và Việt 340: Hán mở lại 歷山中最高頂, Việt dùng ngọn này nối với Hoàng Chỉ; 洞/đền cũng khác cách diễn đạt. Đánh nhãn 0 do quy chiếu/khác nghĩa, không quy thành vế bị thiếu/thừa.')
add('C020-021_V342_R060_S01_Y01',[0,0,0],0,'Đã mở Hán 20–21 và Việt 342: người anh họ ở Hán là 天寶, bản Việt ghi Lý Phật Tử. Giữ dị biệt tên, nhãn 0; các nội dung chạy Cửu Chân, trốn trong Di/Lạo đều hiện diện.')

# Dictionary evidence resolves a previous false alarm; it does not repair OCR.
dictionary=WORK/'Cap_03/02_Doi_chieu/dict/nom_readings.json'
readings=json.loads(dictionary.read_text(encoding='utf-8'))
assert 'cảo' in readings['鎬'] and 'thông' in readings['聰']
for d in decisions:
    if d['id']=='C040_V329-330_R174_S01_Y02':
        d['flags']=[0,0,0];d['label']=1
        d['note']='Đã mở Hán 40/Việt 329–330 và tra bảng âm: 鎬 có âm cảo, nên 阮登鎬 và Nguyễn Đăng Cảo tương ứng, không phải khác tên. Các tên/nhóm lý học, kinh tế, văn học đều đủ. Đính chính kết luận cũ về tên này.'
    if d['id']=='C018-019_V313_R083_S01_Y01':
        d['flags']=[0,0,0];d['label']=0
        d['note']='Đã mở Hán 18–19/Việt 313: 弘 trong 黎弘毓 có âm hoằng, bản Việt in Lê Hoàng Dục. Giữ từng nguồn, nhãn 0 do khác âm tên; cha, học vấn và thơ từ đều có đủ, không mất/thừa vế.'
target.write_text(json.dumps(decisions,ensure_ascii=False,indent=2),encoding='utf-8')
print('Review journal:',len(decisions),'decisions; added',len(clean_notes)+4,'Cap_02 decisions; corrected two name-reading judgments.')
