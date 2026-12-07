"""Record explicit image-based decisions; never infer unknown flags from a score."""
import hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
DATA=WORK/'Cai_tien_quy_trinh/candidates.json'
rows=json.loads(DATA.read_text(encoding='utf-8'));byid={r['id']:r for r in rows};decisions=[]

def key(h,v):return hashlib.sha256(json.dumps([h,v],ensure_ascii=False).encode('utf-8')).hexdigest()

def add(id,flags,label,note,changes=None,extra_images=None):
    row=byid[id];changes=changes or {}
    evidence=[p for paths in row['images'].values() for p in paths]+(extra_images or [])
    decisions.append({'id':id,'cap':row['cap'],'before_text_sha256':key(row['han'],row['viet']),
      'before':{k:row[k] for k in ['han','viet','flags','label','score','status','resolved_source_labels']},
      'changes':changes,'flags':flags,'label':label,'note':note,
      'reviewer':'AI_DIRECT_IMAGE_REVIEW; not an independent human grade',
      'evidence':[{'image':p,'sha256':hashlib.sha256(Path(p).read_bytes()).hexdigest()} for p in dict.fromkeys(evidence)]})

def parts(parent,results,note):
    for n,(flags,label,detail) in enumerate(results,1):add(f'{parent}_Y{n:02}',flags,label,note+' '+detail)

clean=([0,0,0],1,'Không thấy thiếu/thừa nội dung trong phần này trên hai ảnh nguồn.')
parts('C002_V300_R013_S01',[clean,clean,clean],'Đã mở Hán 2 và Việt 300, rà ba phần riêng; không kế thừa bất định của toàn đoạn.')
parts('C003_V301_R015_S01',[clean]*5,'Đã mở Hán 3 và Việt 301; đối chiếu đủ năm vế từ Đoan Khánh đến kết luận về sĩ phong.')
parts('C011_V306-307_R047_S01',[
 ([0,1,0],0,'ADDITION chỉ ở phần 1: chú thích (thuộc tỉnh Thanh Hóa bây giờ) không có trong câu Hán.'),clean,clean,clean],
 'Đã mở Hán 11, Việt 306–307 để định vị lỗi sau tách đoạn Lê Chích.')
parts('C012_V307_R051_S01',[clean,clean,([0,0,0],0,'Khác tên tước 贊郡公/Tân quận công; ghi nhãn 0 do thay nghĩa/tên, không quy thành thiếu hoặc thừa cả vế.')],
 'Đã mở Hán 12 và Việt 307, rà riêng thơ Thánh Tông, lời bình và phong tước Lê Khôi.')
parts('C012_V308_R054_S01',[clean,([0,1,0],0,'ADDITION ở phần 2: Việt giải thêm đối tượng tướng suý nhà Minh và các lộ cho 飛書草檄.'),clean],
 'Đã mở Hán 12 và Việt 308; định vị phần giải thích thêm, không dàn lỗi cho các phần khác.')
parts('C018-019_V313_R083_S01',[clean,([1,0,0],0,'OMISSION ở phần 2: 十餘首 = hơn mười bài, Việt chỉ ghi 10 bài, thiếu ý hơn.'),clean,clean],
 'Đã mở Hán 18–19 và Việt 313, rà đoạn Lê Hoàng Dục.')
parts('C021_V315_R092_S01',[
 ([0,0,0],0,'Khác tên cung 昭聖/Chiêu Thành, giữ từng bản và nhãn 0; không phải mất toàn bộ hoặc thêm một vế.'),clean,
 ([0,1,0],0,'ADDITION ở phần 3: Việt thêm cũng người làng ấy và năm quy đổi (1472), không ghi trong câu Hán này.')],
 'Đã mở Hán 21 và Việt 315, đối chiếu từng phần về Bùi Hàm Châu/Nguyễn Bảo.')
parts('C025_V318_R109_S01',[([0,0,0],0,'Tên quê quán 金盆/Kim Bôi khác nguồn; giữ nguyên và nhãn 0.'),clean],
 'Đã mở Hán 25 và Việt 318; quê quán là chú nhỏ có thật trong Hán, không phải ADDITION.')
parts('C030_V322_R124_S01',[clean,clean,([0,0,0],0,'Khác địa danh 王溪/Ngọc Khê chỉ ở phần 3; nhãn 0 do khác tên, ba cờ nội dung 0.'),clean],
 'Đã mở Hán 30 và Việt 322, rà bốn phần của đoạn Bá Ly.')
add('C033_V325_R139_S01',[0,0,0],0,'Đã mở Hán 33 và Việt 325: 不敢訴 (không dám tố/cáo) được dịch không dối trá. Đây là khác nghĩa, không có vế mới hay mất toàn bộ; nhãn 0, giữ hai nguồn.')
parts('C033_V326_R142_S01',[clean,([None,None,0],0,'Bản in Việt là ơn tranh cứu thời, chưa giải quyết chắc phạm vi thiếu/thừa tương ứng 匡時名宰. Không tự điền hai cờ; nhãn 0 đánh dấu không đạt tương ứng nghĩa.')],
 'Đã mở Hán 33–34 và Việt 326; phần giới thiệu người gửi đã tương ứng, phần danh tể còn cần thẩm định.')
decisions[-1]['changes'].update({'source_pages':{'han':[33,34],'viet':[326]},'images':{'han':[str(WORK/f'Cap_01/01_OCR/imgFromPdf/HAN/{n:03}.png') for n in [32,33]],'viet':[str(WORK/'Cap_01/01_OCR/imgFromPdf/VIET/325.png')]}})
decisions[-1]['evidence'].append({'image':str(WORK/'Cap_01/01_OCR/imgFromPdf/HAN/033.png'),'sha256':hashlib.sha256((WORK/'Cap_01/01_OCR/imgFromPdf/HAN/033.png').read_bytes()).hexdigest()})
add('C035_V327_R151_S01',[None,None,0],None,'Đã mở và phóng lớn Hán 35, đối chiếu Việt 327. Hai chữ trước 二天 vẫn chưa chắc mã chữ; giữ [二字待辨], không đoán theo che đội và không tự điền cờ.')
parts('C040_V329-330_R174_S01',[
 ([0,0,0],0,'人物/phiên âm văn vật khác chữ; giữ bản in, nhãn 0 do khác nghĩa/âm.'),
 ([0,0,0],0,'Tên 阮登鎬/Nguyễn Đăng Cảo khác nguồn; các tên và các nhóm lý học/kinh tế/văn học đều có, không có mất/thừa vế.')],
 'Đã mở Hán 40 và Việt 329–330, định vị hai dị biệt trong câu thơ và tự chú.')
parts('C042_V332_R184_S01',[
 ([1,0,0],0,'OMISSION: 累立戰功 không có trong bản Việt của phần 1.'),clean,
 ([1,0,0],0,'OMISSION trong phạm vi cặp: 兵部尚書 không có trong câu Việt này, bị chuyển sang đầu đoạn Đặng Đình Tướng.')],
 'Đã mở Hán 42 và Việt 332, định vị riêng hai chỗ thiếu trong đoạn Đặng Thế Khoa.')
parts('C042-043_V332_R185_S01',[
 ([0,1,0],0,'ADDITION: Thượng thư bộ Binh thuộc câu Hán về Đặng Thế Khoa phía trước. Còn khác tên 鄭柳/Trịnh Điểm; giữ nguyên hai nguồn.'),clean,clean],
 'Đã mở Hán 42–43 và Việt 332; phần 2 và câu kết không mang lỗi thêm chức của phần 1.')

# Vietnamese OCR fixes are read from PDF page 7; the Nôm side remains unverified.
old=byid['Cap03.326.1']['viet'];body=old[old.index('Có nhiều kẻ'):].replace('-dối trá','dối trá')
heading='ĐOẠN THỨ HAI MƯƠI CHÍN. Nói về những chước ma quỷ bày đặt làm ngăn trở những kẻ biết sợ tội lỗi mình mà có ý muốn chừa cải. Lại cắt nghĩa bởi đâu mà sự lành những kẻ ấy đã ước ao thì thường ra vô ích. '
add('Cap03.326.1',[None,None,None],None,'Đã đọc ảnh Quốc ngữ trang 7: khôi phục đầy đủ tiêu đề và đoạn in nghiêng bị OCR thành rác; bỏ gạch nhiễu trước dối trá. Giữ lở lại đúng bản in. Chưa xác nhận chữ Nôm/rành giới cặp.',{'viet':heading+body,'score':None})
add('Cap03.326.2',[None,None,None],None,'Đã đọc/phóng lớn ảnh Quốc ngữ trang 7: sửa đầu thành đâu đúng bản in; giữ từ cổ lọn. Chưa xác nhận chữ Nôm hoặc ranh giới cặp.',{'viet':byid['Cap03.326.2']['viet'].replace('được đầu.','được đâu.'),'score':None})
add('Cap03.326.3',[None,None,None],None,'Đã đọc ảnh Quốc ngữ trang 7: sửa kề thành kẻ đúng dấu hỏi. Vế Nôm hiện rất ngắn so với Việt; phải dóng lại sau khi OCR Nôm đạt, không gán nhãn chuẩn.',{'viet':byid['Cap03.326.3']['viet'].replace('nhiều kề','nhiều kẻ'),'score':None})

target=HERE/'decisions.json'
assert not target.exists(),'Preserve existing review decisions.'
target.write_text(json.dumps(decisions,ensure_ascii=False,indent=2),encoding='utf-8')
print('Saved',len(decisions),'explicit image review decisions.')
