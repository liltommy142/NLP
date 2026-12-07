from ghi_doc_tay import append_page
columns=[
'固𧡊命朝𧗱塘氏時沛補事氏𠫾朱急庄恪之如欺昆補斫魔',
'鬼感𠴗丕',
'昆唉推德主支秋𠹾㨂釘蓮械拘捽𱺵没𠳒声灵昆恒沛讀連',
'朱特學濫仍役苓福德奇体冊尼實𱺵冊恒𤯩爲共没秩吧𤐝',
'創智坤些朱別仍役德主𡗶𠰺濫吧年𦎛逐𢚸扒𠳒如丕女世',
'間㐌苔閍萬冊計庄掣雙離油埃特讀歇各冊氏默𢚸共庄別',
'恄事罪吧夭勉事福德朱平欺𥄩没冊極重尼𱺵昆德主𡗶𠹾',
'㨂釘蓮械拘捽丕仍几咍吟𧗱事傷庫德主支秋朱𱢤吧哭吱',
'凜共嘵唅𠊚咍忍辱麻旦欺几氏及事之困庫即時連愴𢚷羕',
'平庄固推旦事傷庫德主支秋包除丕寔仍几氏庄恪之如軍',
]
h=[columns[0]+columns[1],columns[2]+columns[3][:10],
columns[3][10:]+columns[4][:23],columns[4][23:]+columns[5]+columns[6]+columns[7][:6],
columns[7][6:]+columns[8]+columns[9]]
v=[
'có thấy mình chiều về đàng ấy thì phải bỏ sự ấy đi cho kíp chẳng khác chi như khi con bỏ chước ma quỷ cám dỗ vậy.',
'Con hãy suy Đức Chúa Giê-su chịu đóng đinh trên cây Câu-rút là một sách thiêng liêng con hằng phải đọc liên cho được học làm những việc lành phúc đức cả thể.',
'Sách này thật là sách hằng sống vì cùng một trật và soi sáng trí khôn ta cho biết những việc Đức Chúa Trời dạy làm và nên gương giục lòng bắt chước như vậy nữa.',
'Thế gian đã đầy muôn vàn sách kể chẳng xiết, song le dù ai được đọc hết các sách ấy mặc lòng cũng chẳng biết ghét sự tội và yêu mến sự phúc đức cho bằng khi xem một sách cực trọng này là Con Đức Chúa Trời chịu đóng đinh trên cây Câu-rút.',
'Vậy, những kẻ hay ngắm về sự thương khó Đức Chúa Giê-su cho lâu và khóc lóc lắm cùng ngợi khen Người hay nhịn nhục, mà đến khi kẻ ấy gặp sự gì khốn khó tức thì liền buồn giận, dường bằng chẳng có suy đến sự thương khó Đức Chúa Giê-su bao giờ vậy, thật những kẻ ấy chẳng khác chi như quân',
]
cs=[[1,2],[3,4],[4,5],[5,6,7,8],[8,9,10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False,
note='Đọc cả ảnh221/112, bổ sung cả cột3 bị công cụ bỏ mất; sửa OCR và ranh giới theo ảnh. '+('Giữ phần câu nối trang.' if i in (1,5) else '')) for i,t in enumerate(h,1)]
append_page(221,columns,specs,column_counts=[24,4]+[24]*8)
