"""Restore the badly OCRed Quốc ngữ185 counterpart and transcribe Nôm columns."""
import json
from pathlib import Path
from ghi_doc_tay import append_page
H=Path(__file__).resolve().parent
columns=[
 '疑𱺵德主𡗶㐌補命庄群理𱜢麻德主丕移蘇郎蘇悶御𥪞靈',
 '魂苔仍形像醜車濫丕女罷帝朱年奴𢞂把過理吧如秩𢚸篭',
 '忌㐌伶收斫鬼共算補塘福德麻呂𧗱渚衣支蘇義𱺵蹺退世',
 '間如欺畧氏袩仍几氏𪡔最芯𱺵羕𱜢爲奴庄曉恩德主𡗶固',
 '意傷麻底朱奴沛感𠴗矯奴悁命本𱺵空實吧欺𠊚定朱奴𠹾',
 '事困極氏時庄恪之如押奴招勉𠊚矯奴忌命麻沛離𩈘𠊚庄',
 '理時奴感恩德主𡗶閍𠦳重買沛雙離奴吏奇𢚸敢呌責𠊚時',
 '𪡔不仁背義別𱺵澄𱜢',
 '𥪞干極困濫丕沛推察本性些㐌虚吧朝𧗱塘債𱺵体𱜢爲烝',
 '德主𡗶通別事濫益朱些欣時𠊚悶朱些曉本性些恒迷塘罪'
]
assert list(map(len,columns))==[24]*7+[9,24,24],list(map(len,columns))
han=[columns[0]+columns[1][:10],columns[1][10:]+''.join(columns[2:])]
assert list(map(len,han))==[34,191]
v1='nghĩ là Đức Chúa Trời đã bỏ mình, chẳng còn lẽ nào mà Đức Chúa Phi-ri-tô Sang-tô muốn ngự trong linh hồn đầy những hình tượng xấu xa làm vậy nữa.'
v2=('Bởi đấy cho nên, nó buồn bã quá lẽ và như mất lòng trông cậy, đã rình thua chước quỷ cùng toan bỏ đàng phúc đức mà lở về nước I-chi-tô, nghĩa là theo thói thế gian như khi trước. '
 'Ấy xem những kẻ ấy ra tối tăm là dường nào, vì nó chẳng hiểu ơn Đức Chúa Trời có ý thương mà để cho nó phải cám dỗ, kẻo nó quên mình vốn là không thật, '
 'và khi Người định cho nó chịu sự khốn cực ấy thì chẳng khác chi như ép nó trìu mến Người kẻo nó cậy mình mà phải lìa mặt Người chăng. '
 'Lẽ thì nó cảm ơn Đức Chúa Trời muôn nghìn trùng mới phải, song le nó lại cả lòng dám kêu trách Người thì ra bất nhân bội nghĩa biết là chừng nào. '
 'Trong cơn cực khốn làm vậy, phải suy xét vốn tính ta đã hư và chiều về đàng trái là thể nào. '
 'Vì chưng, Đức Chúa Trời thông biết sự làm ích cho ta hơn, thì Người muốn cho ta hiểu vốn tính ta hằng mê đàng tội')
specs=[{'number':1,'han':han[0],'viet':v1,'columns':[1,2],'flags':[0,0,0],'label':1,'source_ocr_unresolved':False,
 'note':'Đọc cột1 và 10 chữ đầu cột2. Khôi phục Việt theo ảnh: nghĩ/lẽ nào/Phi-ri-tô/linh hồn thay các chuỗi OCR hỏng. Tên in Phi-ri-tô Sang-tô đối ứng 丕移蘇郎蘇; không đổi tên phiên âm theo cách gọi hiện đại. Trong linh hồn 𥪞靈魂, đầy 苔, xấu xa 醜車. Giữ dạng in, âm đầy/xa theo ngữ cảnh. D/E/F=0/0/0 theo nội dung.'},
 {'number':2,'han':han[1],'viet':v2,'columns':list(range(2,11)),'flags':[0,0,0],'label':1,'source_ocr_unresolved':False,
 'note':'Đọc 14 chữ cuối cột2 và cột3–10:191 vị trí. Chép lại toàn phần Việt bị OCR hỏng theo ảnh; bỏ chỉ số chú thích15 sau I-chi-tô, không lấy chú thích vào chính văn. Buồn bã 𢞂把, rình 伶, chước 斫, kêu 呌, dỗ 𠴗, trìu mến 招勉, mặt 𩈘 (未面), nghìn 𠦳 (彦千), xem 袩 theo cấu tạo. Giữ 渚 tại nước và 招 tại trìu theo dạng in; các âm này nhận định ngữ cảnh, không tự đổi chữ do từ điển. Giữ lở về, vốn tính, muôn nghìn trùng như Việt in. Cuối trang kết ở đàng tội, tiếp trang184 từ lỗi; không gắn MISSING do xuống trang. Tách6 khối theo các ranh giới tương ứng, không giữ một ô dài của OCR. D/E/F=0/0/0; lỗi OCR đã sửa không phải sai lệch của bản dịch.'}]
append_page(185,columns,specs,column_counts=[24]*7+[9,24,24],contextual=['苔/đầy, 車/xa, 渚/nước, 招/trìu, 朝/chiều, 債/trái retained literally; contextual readings are AI judgments, not independent gold.','Both whole source images and every uncertain column opened; historical forms and printed transliterations retained.'])
hs=[columns[1][10:]+columns[2]+columns[3][:4],columns[3][4:]+columns[4][:17],columns[4][17:]+columns[5],columns[6]+columns[7],columns[8][:22],columns[8][22:]+columns[9]]
markers=['Ấy xem','và khi Người','Lẽ thì','Trong cơn','Vì chưng'];cuts=[0]+[v2.index(m) for m in markers]+[len(v2)]
vs=[v2[a:b] for a,b in zip(cuts,cuts[1:])]
assert ''.join(hs)==han[1] and ''.join(vs)==v2
units=[{'han':h,'viet':v,'flags':[0,0,0],'label':1,'alignment_type':'1-1','note':'Khối ý đã đối chiếu hai ảnh; giữ liên từ và dấu câu nguồn.'} for h,v in zip(hs,vs,strict=True)]
(H/'cap03_185_2_ke_hoach_tach.json').write_text(json.dumps({'parent_id':'Cap03.185.2','method':'Six source-image semantic boundaries after full OCR correction; lossless concatenation in both languages.','units':units},ensure_ascii=False,indent=2),encoding='utf-8')
