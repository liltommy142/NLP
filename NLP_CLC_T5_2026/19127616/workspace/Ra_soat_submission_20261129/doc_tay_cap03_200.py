from ghi_doc_tay import append_page
columns=[
'事傷庫德主支秋共𢗼𢚸德主吒凜爲𠊚恒悶朱沛每𠊚調特',
'享福罷法牢甲尼麻𪡔段昆仕逐𢚸篭蒙約泑𠹾禮朱等㐌固',
'意付命朱昆特𢝙𢜠麻當欺昆迍命濫丕時沛嘆咀共𠊚浪𥚄',
'主碎罷爲歆尼碎庄特𠹾命聖主碎實時乙𱺵嗔主碎仁慈共',
'法則無窮𣳮碎朱洒每事汿洩吧助各跡跡𥪞靈魂碎朱當主',
'碎御𠓨𢚸碎格声灵悲除吧每𣈜共每除女爲烝碎恒沛忌主',
'碎添飭朱碎特孟暴麻𢶢把各几讎一𱺵几讎盈碎固意眡奴',
'欣朱𢗼𢚸主碎麻渚',
'段次𦒹𨒒𦉱',
'𠰺𧗱事隊恩德主𡗶']
h=[columns[0]+columns[1][:9],columns[1][9:]+columns[2][:8],
columns[2][8:]+''.join(columns[3:8])+'\n'+columns[8]+'\n'+columns[9]]
assert list(map(len,columns))==[24]*7+[8,5,8]
v=['sự thương khó Đức Chúa Giê-su cùng đẹp lòng Đức Chúa Cha lắm, vì Người hằng muốn cho khắp mọi người đều được hưởng phúc bởi phép mầu nhiệm này mà ra.',
'Đoạn con sẽ giục lòng trông mong ước ao chịu lễ cho Đấng đã có ý phó mình cho con được vui mừng.',
'Mà đang khi con dọn mình làm vậy, thì phải than thở cùng Người rằng: Lạy Chúa tôi, bởi vì hôm nay tôi chẳng được chịu Mình Thánh Chúa tôi thật thì ít là xin Chúa tôi nhân từ cùng phép tắc vô cùng rửa tôi cho sạch mọi sự dơ dáy và chữa các dấu tích trong linh hồn tôi cho đáng Chúa tôi ngự vào lòng tôi cách thiêng liêng bây giờ và mọi ngày cùng mọi giờ nữa, vì chưng tôi hằng phải cậy Chúa tôi thêm sức cho tôi được mạnh bạo mà chống trả các kẻ thù nhất là kẻ thù riêng tôi có ý nhắm nó hơn cho đẹp lòng Chúa tôi mà chớ.\nĐOẠN THỨ NĂM MƯƠI BẢY\nDạy về sự đội ơn Đức Chúa Trời.']
notes=['Đủ sự thương khó/đẹp lòng, mọi người hưởng phúc và phép mầu nhiệm; đầu trang tiếp câu trang201.',
'Đủ giục lòng trông mong, ước ao chịu lễ và phó mình cho con vui mừng.',
'Khôi phục toàn bộ lời nguyện, sửa kề thù→kẻ thù, bỏ ký tự rác cuối. Khôi phục phụ đề Dạy về sự đội ơn Đức Chúa Trời bị OCR bỏ; số14 là ký hiệu chú thích, không phải nội dung phụ đề. Giữ ba phần thân/tiêu đề/phụ đề bằng xuống dòng để tách hậu xử lý. Dấu tích in 跡跡, nhắm 眡 theo dạng nguồn/ngữ cảnh.']
cs=[[1,2],[2,3],[3,4,5,6,7,8,9,10]]
specs=[dict(number=i,han=t,viet=v[i-1],note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
append_page(200,columns,specs,column_counts=[24]*7+[8,5,8],contextual=['Literal 跡跡/dấu tích and 眡/nhắm retained; title/subtitle not body lattice. Footnote marker14 excluded from aligned text.'])
