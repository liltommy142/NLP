from ghi_doc_tay import append_page
columns=[
'咍𢝙𢚸𠶢蹺聖意德主𡗶即時𦰟𱜢割義特靈魂德主支秋渴',
'滈悶𠹾每事庫𱺵体𱜢爲烝靈魂𠊚仍尋勢尋格𨔍朱命特𠹾',
'庫買罷爲庄特事命約泑時沛付命吧壳慄聖命底默飭仍軍',
'慄與𠶡吧仍鬼慄毒惡調合饒麻濫困𠊚每塘',
'次𦊚𧗱事德主支秋㐌濫朱些時昆沛𥄩欺德主支秋當𠹾仍',
'事傷庫𤴬疸過飭時𠊚呂𩈘吏共昆吧𥙩𢚸傷夭麻𠶡保昆浪',
'氏吒沛困難羕尼爲昆咍蹺意債盈命庄悶押命麻蹺意吒昆',
'唉𥄩吒𠹾𤴬疸過飭体尼吧𠹾朱𢝙𢚸固意𠰺昆學忍辱𠹾庫',
'朱平𢚸吒勸昆爲仍事困庫吒㐌𠹾時唉於朱孟暴麻搏𥙩拘',
'捽尼吒迻朱昆悲除吧仍拘捽恪吒仕𭔰朱昆𢖖尼昆唉𠹾𠊚',
]
h=[columns[0]+columns[1][:9],columns[1][9:]+columns[2]+columns[3],
columns[4]+columns[5]+columns[6][:-1],columns[6][-1:]+columns[7]+columns[8][:3],
columns[8][3:]+columns[9][:2],columns[9][2:]]
v=[
'hay vui lòng vâng theo Thánh ý Đức Chúa Trời tức thì. Lưỡi nào cắt nghĩa được linh hồn Đức Chúa Giê-su khát khao muốn chịu mọi sự khó là thể nào.',
'Vì chưng, linh hồn Người những tìm thế tìm cách lạ cho mình được chịu khó mãi, bởi vì chẳng được sự mình ước ao thì phải phó mình và xác rất thánh mình để mặc sức những quân rất dữ tợn và những quỷ rất độc ác đều hợp nhau mà làm khốn Người mọi đàng.',
'Thứ bốn, về sự Đức Chúa Giê-su đã làm cho ta thì con phải xem khi Đức Chúa Giê-su đang chịu những sự thương khó đau đớn quá sức, thì Người lở mặt lại cùng con và lấy lòng thương yêu mà răn bảo con rằng: Ấy Cha phải khốn nạn dường này vì con hay theo ý trái riêng mình, chẳng muốn ép mình mà theo ý Cha.',
'Con hãy xem Cha chịu đau đớn quá sức thể này và chịu cho vui lòng có ý dạy con học nhịn nhục chịu khó cho bằng lòng.',
'Cha khuyên con vì những sự khốn khó Cha đã chịu, thì hãy ở cho mạnh bạo mà vác lấy Câu-rút này.',
'Cha đưa cho con bây giờ và những Câu-rút khác Cha sẽ gửi cho con sau. Này con hãy chịu người',
]
cs=[[1,2],[2,3,4],[5,6,7],[7,8,9],[9,10],[10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False,
note='Đọc toàn ảnh225/108; sửa OCR và ranh giới, giữ diễn đạt nguồn. '+('Phần câu nối trang.' if i in (1,6) else '')) for i,t in enumerate(h,1)]
append_page(225,columns,specs,column_counts=[24,24,24,18]+[24]*6)
