from ghi_doc_tay import append_page
columns=[
'𢚸𠊚傷夭昆格論苓吧固意𠰺昆學共𠊚朱特習仁德忍辱爲',
'丕昆沛扲智吏麻夭仍事𠊚𠾕昆濫吧別欺𠊚𥄩𧡊昆習𠹾庫',
'年時𠊚□𢘽𱺵体𱜢段昆沛𪡔飭於朱煒焵庄仍𱺵扲𢚸忍辱',
'吏𢝙□搏𥙩拘捽當濫困昆悲除共仍拘捽恪𦼣欣朱昆特年',
'種德主支秋𠹾㨂釘蓮械拘捽吧𢗼𢚸𠊚欣女麻渚',
'昆唉想仍事𤴬疸吧仍事辱牙德主支秋㐌𠹾甘𢚸羕氏麻𥙩',
'濫𢜝㤥共醜虎爲𧡊命慄安溺每塘昆唉𠁑仍事困庫昆當沛',
'共仍事慄極德主支秋㐌𠹾爲昆時仍事昆𠹾𪡔如假丕吧沛',
'信實事忍辱昆油体𱜢默𢚸時共庄當噲𱺵𩄷事忍辱德主支',
'秋兜昆渚𢗼事之朱平𢗼矯𪡔𢚸庄悶𠹾庫爲德主支秋麻裊',
]
h=[columns[0][:23],columns[0][23:]+columns[1]+columns[2][:8],
columns[2][8:]+columns[3]+columns[4],columns[5]+columns[6][:14],
columns[6][14:]+columns[7]+columns[8]+columns[9][:2],columns[9][2:]]
v=[
'lòng Người thương yêu con cách lọn lành và có ý dạy con học cùng Người cho được tập nhân đức nhịn nhục.',
'Vì vậy, con phải cầm trí lại mà yêu những sự Người đòi con làm và biết khi Người xem thấy con tập chịu khó nên thì Người mừng rỡ là thể nào.',
'Đoạn con phải ra sức ở cho sốt sắng chẳng những là cầm lòng nhịn nhục, lại vui mừng vác lấy Câu-rút đang làm khốn con bây giờ cùng những Câu-rút khác nặng hơn cho con được nên giống Đức Chúa Giê-su chịu đóng đinh trên cây Câu-rút và đẹp lòng Người hơn nữa mà chớ.',
'Con hãy tưởng những sự đau đớn và những sự nhục nhã Đức Chúa Giê-su đã chịu cam lòng dường ấy mà lấy làm sợ hãi cùng xấu hổ vì thấy mình rất yếu đuối mọi đàng.',
'Con hãy sánh những sự khốn khó con đáng phải cùng những sự rất cực Đức Chúa Giê-su đã chịu vì con, thì những sự con chịu ra như giả vậy, và phải tin thật sự nhịn nhục con dù thể nào mặc lòng thì cũng chẳng đáng gọi là bóng sự nhịn nhục Đức Chúa Giê-su đâu.',
'Con chớ lo sự gì cho bằng lo kẻo ra lòng chẳng muốn chịu khó vì Đức Chúa Giê-su, mà nếu',
]
cs=[[1],[1,2,3],[3,4,5],[6,7],[7,8,9,10],[10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],label=None if '□' in t else 1,source_ocr_unresolved='□' in t,
note='Đọc cả ảnh222/111 và sửa OCR hai vế. '+('Mã chữ mừng còn cần rà lại, giữ □.' if '□' in t else '')+('Phần câu nối trang.' if i in (1,6) else '')) for i,t in enumerate(h,1)]
append_page(222,columns,specs,column_counts=[24,24,24,24,20,24,24,24,24,24])
