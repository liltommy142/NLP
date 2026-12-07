"""Directly read Nôm177 / Quốc ngữ156; repair title/subtitle boundary."""
from ghi_doc_tay import append_page

columns=[
 '事仕濫朱昆困極欣𥪞除𢖖歇吧渚悁仍理些仕𠰺朱昆特安',
 '慰命欺沛干歹𠨪氏爲烝些沛𣩂没𨁮麻崔朱年沛學習𢗼料',
 '畧矯林没𨁮氏時庄固体𱜢麻助吏特女没沛困代代麻渚',
 '段次𦒹𨒒吧',
 '𠰺朱別旦除𣩂時魔鬼用𦊚斫麻感𠴗些次一奴感𠴗𧗱仍事',
 '逆共仁德信時些沛𢶢把貝奴𱺵体𱜢',
 '欺些斤𣩂時魔鬼滑用𦊚斫漊毒尼麻濫害些没𱺵奴感𠴗些',
 '胡疑𧗱仍事仁德信𠰺𠄩𱺵奴濫朱些秩𢚸篭忌吧𱺵奴逐些',
 '朱𪡔𢚸忌命驕傲𦊚𱺵奴𥙩形天神創朗麻嚉詐𡗉体𡗉格濫',
 '朱些默沛斫奴'
]
assert list(map(len,columns))==[24,24,23,5,24,15,24,24,24,6]
nom=[''.join(columns[:3]),columns[3],columns[4]+columns[5],''.join(columns[6:])]
assert list(map(len,nom))==[71,5,39,78]
notes=[
 'Đọc cột 1–3, 71 vị trí. Quên 悁 (忄肙), ủi 慰, lần 𨁮 (足吝), chữa 助 theo ảnh/bảng âm. Đầu sự sẽ... nối trang trước, không thêm chủ ngữ. Loại số trang 二百八十. Đủ khốn cực trong giờ sau hết, an ủi khi ngặt nghèo, học tập lo liệu trước và hậu quả khốn đời đời; không coi việc xuống trang là MISSING.',
 'Đọc riêng tiêu đề lớn ở cột 4: 段次𦒹𨒒吧, ĐOẠN THỨ SÁU MƯƠI BA. Ba in 吧, không tự đổi sang 三. Sửa ranh giới: cặp này chỉ chứa tiêu đề, chuyển trọn phụ đề sang cặp tiếp theo; không lặp hay xóa chữ nguồn.',
 'Đọc trọn hai cột 5–6, 39 vị trí, và toàn bộ phụ đề Việt chữ nghiêng. Khôi phục hai phần liên tiếp: Dạy cho biết đến giờ chết...; Thứ nhất, nó cám dỗ về những sự nghịch cùng nhân đức tin... Nghịch 逆, chống trả 𢶢把 theo ảnh. OCR Việt ở cả hai dòng cũ đã hỏng, nhưng ảnh nguồn có đủ nội dung, nên không gắn MISSING. Hai cột Nôm là một phụ đề liên tục, không tính cột in thành hai câu.',
 'Đọc cột 7–10, 78 vị trí. Sâu 漊 (氵婁), mất 秩, nhiều 𡗉 được phân biệt theo hình. Giữ 滑 và đọc quen theo đối ứng ngữ cảnh, như các trang trước. Sửa hồ nghị thành hồ nghi theo bản Việt. Ảnh phóng riêng cột9 xác nhận đủ 𢚸忌命/lòng cậy mình: không bỏ chữ 忌 khi nhìn lướt. Đủ bốn chước và kết làm cho ta mắc phải chước nó.'
]
specs=[]
for i,(han,note,nums) in enumerate(zip(nom,notes,[[1,2,3],[4],[5,6],[7,8,9,10]]),1):
 s={'number':i,'han':han,'note':note+' D/E/F=0/0/0 theo đối chiếu nội dung nguồn.','columns':nums,'flags':[0,0,0],'label':1,'source_ocr_unresolved':False}
 if i==2:s['viet']='ĐOẠN THỨ SÁU MƯƠI BA'
 if i==3:s['viet']='Dạy cho biết đến giờ chết thì ma quỷ dùng bốn chước mà cám dỗ ta. Thứ nhất, nó cám dỗ về những sự nghịch cùng nhân đức tin thì ta phải chống trả với nó là thể nào.'
 if i==4:s['viet']='Khi ta gần chết, thì ma quỷ quen dùng bốn chước sâu độc này mà làm hại ta : Một là nó cám dỗ ta hồ nghi về những sự nhân đức tin dạy ; hai là nó làm cho ta mất lòng trông cậy ; ba là nó giục ta cho ra lòng cậy mình kiêu ngạo ; bốn là nó lấy hình Thiên Thần sáng láng mà dối trá nhiều thể nhiều cách, làm cho ta mắc phải chước nó.'
 specs.append(s)
append_page(177,columns,specs,column_counts=[24,24,23,5,24,15,24,24,24,6],
 evidence_files=['177_pride_crop.png'],contextual=['滑 retained literally; quen reading contextual.'])

