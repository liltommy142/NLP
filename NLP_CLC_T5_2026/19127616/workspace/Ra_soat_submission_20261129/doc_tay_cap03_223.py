from ghi_doc_tay import append_page
columns=[
'蘇𱺵君極郎極重𱺵實主𡗶坦共𱺵𠊚實女氏𥄩𠊚㐌𠹾困庫',
'醜虎𢤞下𱺵垠𱜢油麻几默罪慄重時共庄沛仍刑苦過飭羕',
'氏埃麻庄𥙩濫𨔍昆唉驚恐爲𧡊𠊚於𡧲閍萬事困庫濫丕麻',
'庄仍𱺵於凭傍庄𢗼庄動吏𢝙□共𥙩𣈜𠹾難濫如𣈜勝陣丕',
'昆唉推庄恪之如欺没台紇渃洳𠓨爐焒當𤐝庄仍𱺵庄固熄',
'焒麻吏濫朱焒強𤐝𨕭欣女共没理氏油麻仍事困庫慄𦼣默',
'𢚸時罷德主支秋煒焵傷夭些朱年𠊚庄固𥄩牢仍事氏麻吏',
'強𥙩濫□𢘽共約泑𠹾仍事與𠶡欣女',
'趄吏昆沛汝浪仍役德主支秋㐌濫吧仍事庫𠊚㐌𠹾時庄沛',
'𱺵罷固埃押𠊚咍𱺵罷𠊚篭益利之兜雙實𱺵如𠳒𠊚㐌判罷',
]
h=[columns[0][:17],columns[0][17:]+columns[1]+columns[2][:1],columns[2][1:7],
columns[2][7:]+columns[3],columns[4]+columns[5][:11],
columns[5][11:]+columns[6]+columns[7],columns[8]+columns[9][:15],columns[9][15:]]
v=[
'-tô là vua cực sang cực trọng, là thật Chúa trời đất cùng là người thật nữa.',
'Ấy xem, Người đã chịu khốn khó, xấu hổ, hèn hạ là ngần nào, dù mà kẻ mắc tội rất trọng thì cũng chẳng phải những hình khổ quá sức dường ấy.',
'Ai mà chẳng lấy làm lạ.',
'Con hãy kinh khủng vì thấy Người ở giữa muôn vàn sự khốn khó làm vậy mà chẳng những là ở vững vàng chẳng lo, chẳng động, lại vui mừng cùng lấy ngày chịu nạn làm như ngày thắng trận vậy.',
'Con hãy suy, chẳng khác chi như khi một hai hạt nước nhỏ vào lò lửa đang cháy, chẳng những là chẳng có tắt lửa mà lại làm cho lửa càng cháy lên hơn nữa.',
'Cũng một lẽ ấy, dù mà những sự khốn khó rất nặng mặc lòng, thì bởi Đức Chúa Giê-su sốt sắng thương yêu ta, cho nên Người chẳng có xem sao những sự ấy, mà lại càng lấy làm mừng rỡ, cùng ước ao chịu những sự dữ tợn hơn nữa.',
'Vả lại, con phải nhớ rằng: Những việc Đức Chúa Giê-su đã làm và những sự khó Người đã chịu thì chẳng phải là bởi có ai ép Người hay là bởi Người trông ích lợi chi đâu.',
'Song thật là như lời Người đã phán bởi',
]
cs=[[1],[1,2,3],[3],[3,4],[5,6],[6,7,8],[9,10],[10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],label=None if '□' in t else 1,source_ocr_unresolved='□' in t,
note='Đọc cả ảnh223/110; sửa OCR và đọc lại ranh giới. '+('Chữ mừng chưa chốt mã chữ, giữ □.' if '□' in t else '')+('Giữ phần câu nối trang.' if i in (1,8) else '')) for i,t in enumerate(h,1)]
append_page(223,columns,specs,column_counts=[24]*7+[15,24,24])
