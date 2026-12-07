from ghi_doc_tay import append_page
columns=[
'扒𠳒仁德忍辱𠊚底麻𠹾每事庫朱平𢚸時昆沛扲𢚸扲智麻',
'推仍事𢖖尼没𱺵欺德主支秋於蓮拘捽時靈魂𠊚㐌濫事之',
'朱德主𡗶台𱺵德主𡗶㐌濫帝之朱靈魂德主支秋吧𱺵靈魂',
'德主支秋㐌濫帝之朱命吧壳命女𦊚𱺵德主支秋㐌濫帝之',
'朱些𠄼𱺵些沛濫帝之朱德主支秋',
'丕畧歇昆沛推浪靈魂德主支秋如補惘命𠫾麻恒想汝旦德',
'主𡗶𱺵等慄重無窮各類德主𡗶生𪡔油郎重体𱜢默𢚸麻𡉦',
'貝𠊚共如空丕氏靈魂德主支秋恒想旦德主𡗶連体氏實庄',
'固抶事之𧗱本性極郎極重命兜雙共㐌下命𡬈麻𠹾每事𢤞',
'下無法易𠊚仍几忤逆仍几不仁㐌濫朱𠊚吏欺氏𠊚恒𥚤𥚄',
]
h=[columns[0]+columns[1]+columns[2][:4],columns[2][4:20],columns[2][20:]+columns[3][:14],
columns[3][14:]+columns[4][:2],columns[4][2:],columns[5]+columns[6]+columns[7][:6],
columns[7][6:]+columns[8]+columns[9][:17],columns[9][17:]]
v=[
'bắt chước nhân đức nhịn nhục Người để mà chịu mọi sự khó cho bằng lòng, thì con phải cầm lòng cầm trí mà suy những sự sau này: Một là khi Đức Chúa Giê-su ở trên Câu-rút thì linh hồn Người đã làm sự gì cho Đức Chúa Trời.',
'Hai là Đức Chúa Trời đã làm đi gì cho linh hồn Đức Chúa Giê-su.',
'Ba là linh hồn Đức Chúa Giê-su đã làm đi gì cho mình và xác mình nữa.',
'Bốn là Đức Chúa Giê-su đã làm đi gì cho ta.',
'Năm là ta phải làm đi gì cho Đức Chúa Giê-su.',
'Vậy, trước hết con phải suy rằng: Linh hồn Đức Chúa Giê-su như bỏ quên mình đi mà hằng tưởng nhớ đến Đức Chúa Trời là Đấng rất trọng vô cùng các loài Đức Chúa Trời sinh ra dù sang trọng thể nào mặc lòng mà sánh với Người cũng như không vậy.',
'Ấy linh hồn Đức Chúa Giê-su hằng tưởng đến Đức Chúa Trời liên thể ấy, thật chẳng có mất sự gì về bản tính cực sang cực trọng mình đâu, song cũng đã hạ mình xuống mà chịu mọi sự hèn hạ vô phép dễ ngươi những kẻ ngỗ nghịch, những kẻ bất nhân đã làm cho Người.',
'Lại khi ấy Người hằng thờ lạy,',
]
cs=[[1,2,3],[3],[3,4],[4,5],[5],[6,7,8],[8,9,10],[10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False,
note='Đọc cả ảnh227/106; sửa OCR, phục hồi đủ năm ý liệt kê; loại chú thích11 khỏi nội dung. Giữ lối dùng từ đi gì trong bản in.') for i,t in enumerate(h,1)]
append_page(227,columns,specs,column_counts=[24]*4+[14]+[24]*5)
