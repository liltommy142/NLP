"""Read all columns of Nôm188 / Việt145 and keep eleven existing boundaries."""
from ghi_doc_tay import append_page
columns=[
 '疸倍分丕昆沛唍呩共命浪唹靈魂些因牢𢞂把濫丕因牢眉',
 '濫朱些貝𦇒体尼唉忌篭没德主𡗶爲𠊚𱺵主生𪡔些共𱺵等',
 '救助些時些仕特喝𢜠𠿿𠱝𠊚麻渚𥚄主碎因牢主碎離補碎',
 '欺碎沛事困極欣吧篭蒙主碎救執碎時主碎岐補碎濫牢噴',
 '渚𢴑𢚸傷旦碎濫之昆唉汝吏恩德主𡗶初㐌安慰妬沙囉𱺵',
 '媍翁蘇悲亞昆當欺妬氏沛困難唉慢𥙩祕妬氏麻嘆咀𥪞𢚸',
 '吧外𠰍浪𥚄主碎仍几𥚤奉主碎時㐌別訴油麻主碎此奴底',
 '朱奴沛𠹾庫於代尼時主碎仕把功代𢖖油奴默𡗉事困極時',
 '主碎拱仕救奴朱塊主碎𥙩法公倘麻所罰奴雙離主碎拱仕',
 '傷庄固補兜爲烝主碎庄悶朱埃虚𠫾包除歇干雹颯時主碎'
]
assert list(map(len,columns))==[24]*10,list(map(len,columns))
han=[columns[0][:3],columns[0][3:21],columns[0][21:]+columns[1][:7],columns[1][7:]+columns[2][:14],
 columns[2][14:]+columns[3][:23],columns[3][23:]+columns[4][:8],columns[4][8:]+columns[5][:13],
 columns[5][13:]+columns[6]+columns[7]+columns[8][:8],columns[8][8:]+columns[9][:5],columns[9][5:17],columns[9][17:]]
assert list(map(len,han))==[3,18,10,31,33,9,29,67,21,12,7]
notes=[
 'Đọc3 chữ đầu cột1 疸倍分/đớn bội phần. Xóa ký tự rác OCR trước đớn theo ảnh. Đây là phần tiếp câu trang189, không tự chèn nội dung ngoài phạm vi.',
 'Đọc cột1 vị trí4–21. Thầm thĩ in 唍呩, ớ 唹, buồn bã 𢞂把 theo ảnh. Giữ 唍 tại thầm dù không dùng chữ khác do bảng âm gợi; âm là nhận định ngữ cảnh. Đủ lời nói với linh hồn và câu nhân sao buồn bã.',
 'Đọc3 chữ cuối cột1 và7 chữ đầu cột2. Bối rối 貝𦇒 (糹磊); Việt in bối rối, sửa OCR bôi rối. Giữ thể này 体尼, không tự đổi cách diễn đạt.',
 'Đọc17 chữ cuối cột2 và14 chữ đầu cột3. Cậy trông 忌篭, sinh ra 生𪡔, Đấng 等, cứu chữa 救助, hát mừng ngợi khen 喝𢜠𠿿𠱝 theo ảnh. Phân biệt các chữ ngợi/khen, không gộp bỏ một từ. Giữ câu kết mà chớ như Việt in.',
 'Đọc10 chữ cuối cột3 và23 chữ đầu cột4. Việt in lìa bỏ, sửa OCR Ra bỏ. Giữ 篭蒙 tại trông mong, 救執 tại cứu giúp, 岐 tại chê theo dạng in/ngữ cảnh. Không lấy chữ Xin của cặp kế vào câu hỏi làm sao.',
 'Đọc chữ cuối cột4 và8 chữ đầu cột5. Xin 噴, dứt 𢴑 (扌悉), lòng 𢚸, thương 傷, đến 旦. Giữ câu Xin chớ dứt lòng thương đến tôi làm gì, không lặp từ hoặc bỏ chữ xin.',
 'Đọc16 chữ cuối cột5 và13 chữ đầu cột6. Khôi phục Việt an ủi bà Sa-ra, bỏ ký tự ¡ do OCR. Sa-ra 沙囉, Tô-bi-a 蘇悲亞, vợ 媍 theo ảnh. Giữ 妬 tại bà theo dạng in, âm theo ngữ cảnh; không đổi tên phiên âm hiện đại. Trong Việt in khốn nạn, không tự sửa thành khốn khó.',
 'Đọc11 chữ cuối cột6, cột7, cột8 và8 chữ đầu cột9:67 vị trí. Mượn 慢, lời in 祕, ngoài miệng 外𠰍, thờ 𥚤, thử 此, chịu 𠹾, trả công 把功, đời sau 代𢖖 theo ảnh. Giữ 祕/lời và 把/trả theo chữ nguồn/ngữ cảnh; đủ dù nó mắc nhiều sự khốn cực, không bỏ nhiều 𡗉. Hai điều kiện và lời cứu giúp đầy đủ ở cả hai vế.',
 'Đọc16 chữ cuối cột9 và5 chữ đầu cột10. Lấy 𥙩, phép công thẳng 法公倘, sửa phạt 所罰, song le 雙離, bỏ đâu 補兜. Giữ câu vừa sửa phạt vừa thương, không rút mất vế thứ hai.',
 'Đọc cột10 vị trí6–17. Vì chưng 爲烝, chẳng muốn 庄悶, ai 埃, hư đi 虚𠫾, bao giờ 包除 theo ảnh. Bản Việt có đủ muốn và đi; không bỏ do OCR bản Nôm ngắn.',
 'Đọc7 chữ cuối cột10 歇干雹颯時主碎. Bão táp 雹颯, giữ dạng chữ theo ảnh. Câu tiếp trang187 lại cho được phẳng lặng; không gắn MISSING do xuống trang. Loại nhãn nhà in và số trang 二百六十九.'
]
cols=[[1],[1],[1,2],[2,3],[3,4],[4,5],[5,6],[6,7,8,9],[9,10],[10],[10]]
specs=[]
for i,(h,n,c) in enumerate(zip(han,notes,cols),1):
 s={'number':i,'han':h,'note':n+' D/E/F=0/0/0 theo nội dung đã đối chiếu; dạng âm ngữ cảnh không nhận là xác nhận chuyên gia.',
 'columns':c,'flags':[0,0,0],'label':1,'source_ocr_unresolved':False}
 if i==1:s['viet']='đớn bội phần.'
 if i==3:s['viet']='Nhân sao mày làm cho ta bối rối thể này.'
 if i==5:s['viet']='Lạy Chúa tôi, nhân sao Chúa tôi lìa bỏ tôi khi tôi phải sự khốn cực hơn và trông mong Chúa tôi cứu giúp tôi, thì Chúa tôi chê bỏ tôi làm sao.'
 if i==7:s['viet']='Con hãy nhớ lại ơn Đức Chúa Trời xưa đã an ủi bà Sa-ra là vợ ông Tô-bi-a con, đang khi bà ấy phải khốn nạn.'
 specs.append(s)
append_page(188,columns,specs,column_counts=[24]*10,contextual=['唍/thầm, 助/chữa, 岐/chê, 妬/bà, 祕/lời, 把/trả retained literally and interpreted contextually; no independent gold claimed.'])
