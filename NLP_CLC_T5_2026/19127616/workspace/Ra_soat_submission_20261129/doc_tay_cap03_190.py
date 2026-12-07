from ghi_doc_tay import append_page
columns=[
'丕係欺些𧡊𢚸命枯看𤁕汋時沛扲智吏麻察命或罷昆㐌犯',
'罪磊𱜢朱年昆㐌秩事煒勉𢝙尾裊丕昆沛所命吏朱急雙離',
'仃固意另事荄䔲麻尋事𠮾嗷声灵濫之没沛固意𣾼靈魂朱',
'塊仍事秩𢚸德主𡗶麻催平欺昆㐌察命朱技麻庄𧡊磊之時',
'仃汝旦事煒焵𢝙尾女唉𪡔飭朱特𢚸勉寔𱺵蹺聖意德主𡗶',
'朱論昆渚補仍役苓㐌滑濫每欺油袩𪡔如役枯看無益時拱',
'沛決志恒據没墨凭傍爲實𱺵𥗜䔲吒奇𠰺昆㕵朱年昆沛𠹾',
'𥙩平𢚸麻渚吏固欺庄仍𱺵昆𧡊命枯看𥙩仍事𧗱德主𡗶濫',
'𤁕汋麻吏智坤𪡔最芯貝𦇒庄別據兜庄別呂命塘𱜢時昆拱',
'庄可我𢚸唉揞𥙩拘捽連仃固𢗼𢠯尋塘簡扒事庫氏仍𠳒𠊚']
h=[columns[0]+columns[1][:13],columns[1][13:23],columns[1][23:]+columns[2]+columns[3][:10],
columns[3][10:]+columns[4]+columns[5][:2],columns[5][2:]+columns[6]+columns[7][:5],
columns[7][5:]+columns[8]+columns[9][:4],columns[9][4:]]
assert list(map(len,h))==[37,10,35,40,51,47,20]
cs=[[1,2],[2],[2,3,4],[4,5,6],[6,7,8],[8,9,10],[10]]
notes=['Sửa hê/lôi thành hễ/lỗi theo ảnh Việt. Khô khan 枯看, lạt lẽo 𤁕汋 theo dạng in; giữ đủ câu tự xét nguyên nhân mất sốt mến vui vẻ.',
'Ảnh Việt in song cuối dòng và le đầu dòng kế; bỏ dấu chấm rác OCR sau song. Ranh giới này do dữ liệu cũ chia giữa song le, cần ghép lại khi hậu xử lý.',
'Đọc tiếp le ở chữ 離 cuối cột2; khôi phục đủ cay đắng 荄䔲, ngọt ngào 𠮾嗷 và rửa linh hồn. Giữ dạng chữ in声灵, không tự thay bằng chuẩn hiện đại.',
'Sửa lôi thành lỗi theo ảnh. Đủ chẳng thấy lỗi, đừng nhớ sốt sắng vui vẻ nữa, ra sức cho được lòng mến và theo Thánh ý.',
'Đủ đừng bỏ việc lành, khô khan vô ích, quyết chí giữ một mực và chén đắng Cha Cả dạy uống. Chén 𥗜, uống 㕵, đừng 仃 theo ảnh.',
'Đủ ba vế khô khan/lạt lẽo, trí khôn tối tăm bối rối, chẳng khá ngã lòng. Ngã in 我, giữ âm ngữ cảnh.',
'Sửa liên thành liền theo ảnh Việt. Ôm 揞, Câu-rút 拘捽; cuối trang những lời người tiếp thế gian ở trang189, không gắn MISSING. Loại nhãn nhà in và số trang.']
specs=[dict(number=i,han=t,note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
specs[0]['viet']='Vậy hễ khi ta thấy lòng mình khô khan lạt lẽo, thì phải cầm trí lại mà xét mình hoặc bởi con đã phạm tội lỗi nào, cho nên con đã mất sự sốt mến vui vẻ.'
specs[1]['viet']='Nếu vậy, con phải sửa mình lại cho kíp, song '
specs[3]['viet']='Bằng khi con đã xét mình cho kỹ mà chẳng thấy lỗi gì thì đừng nhớ đến sự sốt sắng vui vẻ nữa, hãy ra sức cho được lòng mến, thật là theo Thánh ý Đức Chúa Trời cho lọn.'
specs[6]['viet']='Hãy ôm lấy Câu-rút liền, đừng có lo lắng tìm đàng giãn bớt sự khó ấy, những lời người'
append_page(190,columns,specs,column_counts=[24]*10,contextual=['Literal forms 𤁕汋/lạt lẽo and 我/ngã retained; contextual AI readings, not independent gold.'])
