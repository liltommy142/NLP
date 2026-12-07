"""Direct source reading: Nôm PDF181 / Quốc ngữ PDF152, eight pairs."""
from ghi_doc_tay import append_page
columns=[
 '𥪞各事勤沛固朱特打賊声灵尼年時些群沛指事紑𢚸氏𱺵',
 '没仁德咍濫朱些𪡔飭陷性壳𦧘庄固欺行爲烝些群𤯩時仍',
 '性迷涅醜庄包除𣩂奴恒生共木𨕭𥪞𢚸些連庄恪之如種𦹵',
 '醜罷坩飲麻生𪡔丕罷帝朱年庄固理𱜢麻箟擬宜吧塊打賊',
 '共奴特固没欺些𣩂時買歇賊氏麻催吏埃庄悶𠹾庫打賊時',
 '没𱺵沛濫碎台𱺵沛𣩂困難庄差氏仍几逆恒於終航命些奴',
 '㐌決定打賊共些連庄赦共庄擬昉𱜢些強於彍待朱特𥙩𢚸',
 '奴時奴強𪡔與貝些麻裊些悶於仍從且時塊收奴濫牢特',
 '雙離油奴𡗉凜共孟飭体𱜢默𢚸時昆拱渚懔秩𤽶濫之爲烝',
 '𥪞役打賊尼固没几悶𠹾收時買沛收麻催趄吏權法飭力仍'
]
assert list(map(len,columns))==[24,24,24,24,24,24,24,23,24,24],list(map(len,columns))
nom=[columns[0]+columns[1][:17],columns[1][17:]+columns[2]+columns[3][:7],
 columns[3][7:]+columns[4][:15],columns[4][15:]+columns[5][:13],
 columns[5][13:]+columns[6][:15],columns[6][15:]+columns[7],
 columns[8]+columns[9][:17],columns[9][17:]]
assert list(map(len,nom))==[41,38,32,22,26,32,41,7]
notes=[
 'Đọc cột1 và 17 chữ đầu cột2. Giữ chữ in đơn 声灵 cho thiêng liêng, 壳 cho xác, 𦧘 gồm 肉舌 cho thịt; không đổi thành chữ phồn thể khác. Chữ bền ở cột1 vị trí21 chép 紑 (糹不) theo nét ảnh, khác 𥾽 (糹卞) trong bảng âm; âm bền là phán đoán ngữ cảnh, không nhận bảng âm đã xác nhận. Cần, hãm và đừng lần lượt in 勤, 陷, 行.',
 'Đọc 7 chữ cuối cột2, cột3 và 7 chữ đầu cột4. Đủ bao giờ chết 包除𣩂, không đọc nhầm 除 thành 聆 hay bỏ chữ giờ. Giữ 木 tại mọc, 坩飲 tại đất ẩm; các âm này đối ứng theo ngữ cảnh bản Việt, không tự đổi thành chữ quen thuộc. Chữ cỏ gồm 草 bên trái và 古 bên phải: 𦹵, không đảo thành 𦹯. Đủ sinh cùng mọc lên, không bỏ từ nối.',
 'Đọc 17 chữ cuối cột4 và 15 chữ đầu cột5. Bởi đấy in 罷帝; trông in 箟, nghỉ in 擬, ngơi in 宜. Giữ các dạng chữ theo ảnh và ghi âm theo ngữ cảnh. Việt in nghỉ ngơi, sửa OCR nghĩ ngơi. Cặp kết ở mà thôi, không lấy Lại ai của cặp kế.',
 'Đọc 9 chữ cuối cột5 và 13 chữ đầu cột6: 22 vị trí. Chịu 𠹾 gồm 受召, không bỏ bộ 召. Khó 庫, tôi 台, hai 碎, khốn nạn 困難 theo dạng in. Đủ một là phải làm tôi, hai là phải chết khốn nạn; không phân tách làm mất quan hệ lựa chọn.',
 'Đọc 11 chữ cuối cột6 và 15 chữ đầu cột7. Chung quanh 終航, quyết định 決定, tha 赦, nghỉ 擬, lúc 昉, nào 𱜢 theo ảnh. Âm quanh của 航 là đối ứng theo ngữ cảnh; giữ hình chữ nguồn. Quyết định trong Việt đủ chữ định, không lấy riêng quyết.',
 'Đọc 9 chữ cuối cột7 và 23 chữ cột8. Rộng 彍 (弓廣), rãi 待, lấy 𥙩, nếu 裊, nhưng 仍, thong thả 從且 theo ảnh. Đủ ra dữ với ta 𪡔與貝些, không bỏ chữ với. Cột8 ngắn 23 chữ, không ép thêm một chữ vào chỗ trống cuối cột. Đủ câu điều kiện đến làm sao được.',
 'Đọc cột9 và 17 chữ đầu cột10. Nhiều 𡗉, lắm 凜, vía 𤽶 (白尾), chịu 𠹾 (受召), thôi 催 theo ảnh. Giữ những dạng âm theo ngữ cảnh và không tự biến dấu phân đoạn thành chữ. Đủ chỉ kẻ muốn chịu thua thì mới phải thua, không rút mất điều kiện.',
 'Đọc 7 chữ cuối cột10: 趄吏權法飭力仍. Đây là Vả lại, quyền phép sức lực những, tiếp sang trang kế; giữ nguyên phạm vi. Phần tiếp trang không phải bản dịch bị khuyết, không gắn MISSING chỉ vì xuống trang. Loại số trang in 二百七十六 và đầu trang.'
]
cols=[[1,2],[2,3,4],[4,5],[5,6],[6,7],[7,8],[9,10],[10]]
specs=[]
for i,(h,n,c) in enumerate(zip(nom,notes,cols),1):
 s={'number':i,'han':h,'note':n+' D/E/F=0/0/0 theo đối chiếu nội dung ảnh hai vế.',
    'columns':c,'flags':[0,0,0],'label':1,'source_ocr_unresolved':False}
 if i==3:s['viet']='Bởi đấy cho nên, chẳng có lẽ nào mà trông nghỉ ngơi và khỏi đánh giặc cùng nó được, có một khi ta chết thì mới hết giặc ấy mà thôi.'
 specs.append(s)
append_page(181,columns,specs,column_counts=[24,24,24,24,24,24,24,23,24,24],
 evidence_files=['181_font_compare.png','181_font_compare2.png','181_font_compare3.png'],
 contextual=['紑/bền, 木/mọc, 坩/đất, 飲/ẩm, 箟/trông, 宜/ngơi, 航/quanh: literal source forms with contextual readings, not independent dictionary confirmation.',
 'Source and translation images opened directly; image retrieval candidates are only aids, no independent gold or automatic confidence claimed.'])
