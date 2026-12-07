from ghi_doc_tay import append_page
columns=[
'段次𠄼𨒒𦊚',
'□𧗱事迍命𠹾禮𱺵体𱜢',
'𥪞仍几旦𠹾禮几時固意怒𠊚固意箕罷帝朱年埃悶油益重',
'罷事𠹾禮麻𪡔時隨意命沛濫𡗉役𥪞吧期恪饒没𱺵畧欺𠹾',
'禮台𱺵欺㐌近除𠹾禮吧𱺵欺㐌𠹾禮段',
'丕畧欺𠹾禮油些固意𱜢麻筭𠹾恩極重氏默𢚸裊別命當默',
'罪重時沛𠫾稱罪麻渇靈魂朱洩㐌段沛𥙩歇𢚸些麻𤼸靈魂',
'吧律命些朱德主支秋爲烝𥪞法尼𠊚付奇吧命朱些油䏦共',
'泖聖𠊚油性德主𡗶油每功業𠊚實𱺵貼無價時共付朱些歇',
'台汰麻罷爲貼禮些𤼸朱𠊚𱺵事𢤞下每塘𠁑吏共仍貼重無',
]
h=[columns[0]+columns[1],columns[2][:15],columns[2][15:]+columns[3]+columns[4],
columns[5]+columns[6][:14],columns[6][14:]+columns[7][:9],
columns[7][9:]+columns[8]+columns[9][:2],columns[9][2:]]
v=[
'ĐOẠN THỨ NĂM MƯƠI BỐN\nDạy về sự dọn mình chịu lễ là thể nào.',
'Trong những kẻ đến chịu lễ, kẻ thì có ý nọ, người có ý kia.',
'Bởi đấy cho nên, ai muốn nhờ ích trọng bởi sự chịu lễ mà ra, thì tùy ý mình phải làm nhiều việc trong ba kỳ khác nhau: Một là trước khi chịu lễ; hai là khi đã gần giờ chịu lễ; ba là khi đã chịu lễ đoạn.',
'Vậy trước khi chịu lễ, dù ta có ý nào mà toan chịu ơn cực trọng ấy mặc lòng, nếu biết mình đang mắc tội trọng thì phải đi xưng tội mà rửa linh hồn cho sạch đã.',
'Đoạn phải lấy hết lòng ta mà dâng linh hồn và lót mình ta cho Đức Chúa Giê-su.',
'Vì chưng, trong phép này Người phó cả và mình cho ta, dù thịt cùng Máu Thánh Người, dù tính Đức Chúa Trời, dù mọi công nghiệp Người thật là của vô giá, thì cũng phó cho ta hết thay thảy.',
'Mà bởi vì của lễ ta dâng cho Người là sự hèn hạ mọi đàng, sánh lại cùng những của trọng vô',
]
cs=[[1,2],[3],[3,4,5],[6,7],[7,8],[8,9,10],[10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],label=None if '□' in t else 1,source_ocr_unresolved='□' in t,
note='Đọc cả ảnh218/115; phục hồi tiêu đề, phụ đề và câu bị OCR lặp; bỏ rác ngoài nội dung. '+('Chữ dạy chưa chốt mã chữ, giữ □.' if i==1 else '')+('Giữ câu nối trang.' if i==7 else '')) for i,t in enumerate(h,1)]
append_page(218,columns,specs,column_counts=[5,10,24,24,16,24,24,24,24,24])
