from ghi_doc_tay import append_page
columns=[
'𠹾𥙩奴𠓨數各几吒㐌撰女段些仕呌𠹚合没意共仍𠳒德主',
'支秋求願初麻嗔奈德主吒容恕朱爲功業昆𠊚㐌𠹾難𠹾𣩂',
'濫丕',
'係各𱜢些推吟𧗱仍役德主支秋㐌濫咍𱺵仍事傷庫𠊚𠹾麻',
'固意求嗔朱命咍𱺵朱几恪時些拱年據格㐌𠰺畧尼麻渚',
'段次𦒹𨒒𠃩',
'𠰺朱別罷兜麻欺時𢚸些𪡔煒勉𢝙尾欺時枯看冷汋',
'本事煒勉𢝙尾𥪞𢚸或𱺵罷性壳䏦咍𱺵罷魔鬼咍𱺵罷恩皮',
'蓮麻𪡔裊些悶別檜𣠲𱜢生事氏時些沛察欺㐌特煒焵𢝙尾',
'祝氏靈魂些滑咹於体𱜢否平庄固除補性迷涅醜煒時㐌年']
h=[columns[0][:11],columns[0][11:]+columns[1]+columns[2],columns[3]+columns[4],columns[5],''.join(columns[6:])]
cs=[[1],[1,2,3],[4,5],[6],[7,8,9,10]]
notes=['Đủ chịu lấy nó vào sổ các kẻ Cha đã chọn nữa; tiếp câu trang194. Chọn 撰 theo cấu tạo 扌巽, không giữ rác OCR.',
'Khôi phục Giê-su và bỏ ký tự Ơ trước Con theo ảnh Việt. Đủ kêu van, dong thứ, công nghiệp Con Người và chịu nạn chịu chết. Cột3 có2 chữ.',
'Sửa Hỗ thành Hễ theo ảnh Việt. Đủ suy ngắm việc đã làm/thương khó và cầu xin cho mình/kẻ khác; giữ cách đã dạy trước này.',
'Khôi phục tiêu đề ĐOẠN THỨ NĂM MƯƠI CHÍN; Nôm 段次𦒹𨒒𠃩. Không đọc tiêu đề bằng lưới24 chữ thân bài.',
'Khôi phục đầy đủ phụ đề chữ nghiêng bị OCR thành rác, rồi giữ phần thân bài. Phụ đề và thân hiện chung một cặp, cần tách ở hậu xử lý. Cuối trang đã nên tiếp sợ ở trang192, không gắn thiếu do sang trang.']
specs=[dict(number=i,han=t,note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
specs[1]['viet']='Đoạn ta sẽ kêu van hợp một ý cùng những lời Đức Chúa Giê-su cầu nguyện xưa mà xin nài Đức Chúa Cha dong thứ cho vì công nghiệp Con Người đã chịu nạn chịu chết làm vậy.'
specs[2]['viet']='Hễ lần nào ta suy ngắm về những việc Đức Chúa Giê-su đã làm hay là những sự thương khó Người chịu mà có ý cầu xin cho mình hay là cho kẻ khác, thì ta cũng nên cứ cách đã dạy trước này mà chớ.'
specs[3]['viet']='ĐOẠN THỨ NĂM MƯƠI CHÍN'
specs[4]['viet']='Dạy cho biết bởi đâu mà khi thì lòng ta ra sốt mến vui vẻ, khi thì khô khan lạnh lẽo.\nVốn sự sốt mến vui vẻ trong lòng hoặc là bởi tính xác thịt, hay là bởi ma quỷ, hay là bởi ơn bề trên mà ra. Nếu ta muốn biết cội rễ nào sinh sự ấy thì ta phải xét khi đã được sốt sắng vui vẻ, chốc ấy linh hồn ta quen ăn ở thể nào. Ví bằng chẳng có chừa bỏ tính mê nết xấu sốt thì đã nên'
append_page(193,columns,specs,column_counts=[len(s) for s in columns],contextual=['Title/subtitle read outside body lattice; source forms and traditional numbering retained.'])
