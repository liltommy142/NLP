"""Read the page first; the explicit eight-part plan is applied after image review."""
import json
from ghi_doc_tay import append_page,HERE

columns=[
 '群饒生朱没𠀲𱜢義𱺵裊昆群容底没涅醜𱜢麻庄所治奴時',
 '庄恪之昆底丐芥𥪞昆相命咍𱺵底没丐筅𥪞𦛌命丕祝氏庫',
 '打賊凜庄固理𱜢麻勝陣朱𢶢特兜',
 '段次𦒹𨒒𠄩',
 '𠰺沛迍命產麻𢶢把几讎滑打賊共些欺斤𣩂𱺵体𱜢',
 '雖浪些群𤯩於世間尼時恒沛打賊連仍麻寔庄固干𱜢險阻',
 '朱平欺冷生時些仕夾陣𢖖歇爲烝唉𠹾收𣅶𱢤除時庄群篭',
 '特𡂳女氏丕裊昆悶朱塊收秩代代時悲除沛𪡔飭習麻打賊',
 '爲烝𣈜𱢝德主𡗶群執朱昆特𢗼料役氏趄吏几𱜢恒據打賊',
 '朱孟時旦除𣩂仕特陣庄差爲每欺㐌滑𢶢把仍軍讎與欣連'
]
assert list(map(len,columns))==[24,24,14,5,21,24,24,24,24,24]
han_units=[columns[0]+columns[1][:20],columns[1][20:]+columns[2],columns[3],columns[4],
 columns[5]+columns[6]+columns[7][:3],columns[7][3:],columns[8][:16],columns[8][16:]+columns[9]]
assert list(map(len,han_units))==[44,18,5,21,51,21,16,32]
viet_units=[
 'còn nhiêu sinh cho một đứa nào, nghĩa là nếu con còn dung để một nết xấu nào mà chẳng sửa trị nó thì chẳng khác gì con để cái rác trong con mắt mình, hay là để một cái tên trong ruột mình vậy.',
 'Chốc ấy khó đánh giặc lắm, chẳng có lẽ nào mà thắng trận cho chóng được đâu.',
 'ĐOẠN THỨ SÁU MƯƠI HAI',
 'Dạy phải dọn mình sẵn mà chống trả kẻ thù quen đánh giặc cùng ta khi gần chết là thể nào.',
 'Tuy rằng ta còn sống ở thế gian này thì hằng phải đánh giặc liên, nhưng mà thật chẳng có cơn nào hiểm trở cho bằng khi rình sinh thì ta sẽ giáp trận sau hết, vì chưng ai chịu thua lúc bấy giờ thì chẳng còn trông được rỗi nữa.',
 'Ấy vậy, nếu con muốn cho khỏi thua mất đời đời thì bây giờ phải ra sức tập mà đánh giặc.',
 'Vì chưng, ngày rầy Đức Chúa Trời còn giúp cho con được lo liệu việc ấy.',
 'Vả lại, kẻ nào hằng cứ đánh giặc cho mạnh thì đến giờ chết sẽ được trận chẳng sai, vì mọi khi đã quen chống trả những quân thù dữ hơn liên.'
]
note='Đọc toàn bộ 10 cột Nôm179 và Quốc ngữ154. Khôi phục các chữ bị OCR mất đầu dòng, tiêu đề/phụ đề chữ nghiêng. Giữ nhiêu sinh là thuật ngữ bản in; số (16) chỉ dẫn chú thích được loại khỏi thân câu và ghi tại đây, không coi là một câu dịch thêm. Rác 芥, mắt in 相, ruột 𦛌 (月聿), tên 筅 theo hình. Âm mắt của 相 là phán đoán theo đối ứng/ngữ cảnh, không thay nguồn thành 眜 để ép khớp bảng âm. Giữ 冷生 và cách in rình sinh, 凜/lắm, 趄/vả theo ảnh và ngữ cảnh; không nhận đó là xác nhận chuyên gia. Rầy là 𱢝 (日+𠅜), khác 𣈙 (日+例); giáp 夾, thua 收, lúc 𣅶. Chữ kẻ 几 không phải 凡. Dữ in 與, hơn 欣. Ba cột đầu là đoạn tiếp, cột4 tiêu đề, cột5 phụ đề, cột6–10 thân bài; không trộn số trang 二百七十八. Có 8 phần Hán–Việt đã đối chiếu riêng, lưu kế hoạch tách sau sửa OCR; D/E/F=0/0/0 theo nội dung ảnh, không biến lỗi OCR thành lỗi dịch.'
append_page(179,columns,[{'number':1,'han':'\n'.join(han_units),'viet':'\n'.join(viet_units),'note':note,'columns':list(range(1,11)),'flags':[0,0,0],'label':1,'source_ocr_unresolved':False,'alignment_type':'N-M'}],
 column_counts=[24,24,14,5,21,24,24,24,24,24],evidence_files=['179_candidates.png'],
 contextual=['Printed 相 / mắt, 冷生 / rình sinh, 凜 / lắm, 趄 / vả retained with contextual readings.','Editorial footnote marker16 excluded from body and recorded in decision note.'])
plan={'parent_id':'Cap03.179.1','method':'Eight blocks read against both source images after OCR correction; preserve text and separators exactly.',
 'units':[{'han':h+('\n' if i<7 else ''),'viet':v+('\n' if i<7 else ''),'flags':[0,0,0],'label':1,'alignment_type':'1-1','note':f'Phần {i+1}/8, ranh giới đọc theo hai ảnh; không thêm hoặc lặp nội dung.'} for i,(h,v) in enumerate(zip(han_units,viet_units))]}
(HERE/'cap03_179_ke_hoach_tach.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf-8')
