from ghi_doc_tay import append_page
columns=[
'主支秋㐌咹齋求願吧濫𡗉役福德𱺵体𱜢段仕忌功業𠊚麻',
'𤼸仍役些濫朱德主吒平欺些悶嗔吒慄仁慈認𥙩事傷庫德',
'主昆底麻填罪磊些時沛據如𢖖尼',
'丕些仕汝終咍𱺵汝盈旦各罪磊些㐌犯初𠉞吧信實罷飭些',
'時庄濫朱德主𡗶□𢚸□特共庄固理𱜢麻填朱稱罪些特兜',
'朱年些沛忌仍役德主支秋㐌濫吧仍事傷庫𠊚𠹾些仕推浪',
'欺德主支秋求願欺𠊚咹齋欺𠹾縟𤶑共觀泖命𪡔時𠊚㐌𤼸',
'各役𠊚濫吧各事困庫𠊚𠹾朱德主吒固意執些朱吏特義共',
'德主吒朱論乙𱺵欺氏𠊚嘆咀共德主吒浪昆㐌傍法吒麻填',
'朱稱仍罪𠊚怒𠊚箕㐌犯𱺵体𱜢時嗔吒愈𢚸傷麻赦朱奴吧']
h=[columns[0]+columns[1][:9],columns[1][9:]+columns[2],columns[3]+columns[4],
columns[5]+columns[6]+columns[7]+columns[8][:5],columns[8][5:]+columns[9]]
assert list(map(len,h))==[33,29,48,77,43]
cs=[[1,2],[2,3],[4,5],[6,7,8,9],[9,10]]
notes=['Xóa ku và dấu nháy rác OCR đầu trang; đủ Chúa Giê-su ăn chay cầu nguyện, việc phúc đức và dâng việc ta làm.',
'Sửa nhân lấy thành nhận lấy theo ảnh Việt. Giữ nhân từ theo bản in Việt; Nôm 仁慈 ghi sát chữ in, không tự viết lại bản dịch.',
'Sửa ranh giới câu để đâu thuộc câu này. Cột5 vị trí8 và10, tương ứng nguôi/giận, hình chữ chưa xác định chắc: giữ □, chưa chốt chất lượng nguồn dù nội dung hai vế đọc được.',
'Bỏ đầu. bị gán nhầm từ câu trước. Đủ cầu nguyện/ăn chay/chịu nhọc nhằn/đổ máu và giúp ta lại được nghĩa. Nhọc nhằn 縟𤶑, đổ in 觀 và máu 泖 theo ảnh; không sửa chữ dựa riêng vào âm.',
'Đủ vâng phép Cha, đền tội và xin dủ lòng thương tha cho nó; kết và tiếp chịu lấy nó vào sổ ở trang193. Giữ 愈/dủ theo dạng nguồn, nhận định ngữ cảnh.']
specs=[dict(number=i,han=t,note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
specs[0]['viet']='Chúa Giê-su đã ăn chay cầu nguyện và làm nhiều việc phúc đức là thể nào, đoạn sẽ cậy công nghiệp Người mà dâng những việc ta làm cho Đức Chúa Cha.'
specs[1]['viet']='Bằng khi ta muốn xin Cha rất nhân từ nhận lấy sự thương khó Đức Chúa Con để mà đền tội lỗi ta thì phải cứ như sau này.'
specs[2]['viet']='Vậy ta sẽ nhớ chung hay là nhớ riêng đến các tội lỗi ta đã phạm xưa nay và tin thật bởi sức ta thì chẳng làm cho Đức Chúa Trời nguôi lòng giận được, cùng chẳng có lẽ nào mà đền cho xứng tội ta được đâu.'
specs[2].update(label=None,source_ocr_unresolved=True)
specs[3]['viet']='Cho nên, ta phải cậy những việc Đức Chúa Giê-su đã làm và những sự thương khó Người chịu, ta sẽ suy rằng khi Đức Chúa Giê-su cầu nguyện, khi Người ăn chay, khi chịu nhọc nhằn cùng đổ máu mình ra, thì Người đã dâng các việc Người làm và các sự khốn khó Người chịu cho Đức Chúa Cha có ý giúp ta cho lại được nghĩa cùng Đức Chúa Cha cho lọn.'
append_page(194,columns,specs,column_counts=[24,24,14]+[24]*7,contextual=['C5:8 and C5:10 held unresolved, no silent substitution. Literal 觀/đổ and 愈/dủ interpreted contextually.'])
