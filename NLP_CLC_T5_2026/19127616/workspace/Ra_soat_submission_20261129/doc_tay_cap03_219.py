from ghi_doc_tay import append_page
columns=[
'朱年共𱺵種𱤯械声灵濫朱魔鬼驚恐情核欣各𱤯械恪倍分',
'𦊚𱤯械㐌計𥪞各段畧調沛油功業德主支秋共油恩罷價泖',
'珠寶𠊚麻𪡔雙離𱤯械幾歇尼固飭孟欣每塘罷爲固德主支',
'秋御寔帝固命聖泖聖吧靈魂𠊚共性德主𡗶女德主𡗶㐌頒',
'𦊚𱤯械畧朱些特𢶢把几讎靈魂爲功業德主支秋雙離德主',
'𡗶㐌頒𱤯械尼朱些特油正命德主支秋揲各几讎氏爲烝欺',
'些咹旺命共泖聖𠊚時些合濫没共𠊚吧𠊚合濫没共些丕固',
'台格朱特咹旺命共泖聖德主支秋没𱺵咹旺實没𣈜特没𨁮',
'台𱺵咹旺声灵𥪞各除共特麻奇台格氏𱺵事慄聖共濫益慄',
'重些沛能𠹾禮格声灵群事𠹾禮實欺𱜢柴奇朱法買特麻渚',
]
h=[columns[0],columns[1]+columns[2]+columns[3][:18],
columns[3][18:]+columns[4][:19],columns[4][19:]+columns[5][:21],
columns[5][21:]+columns[6][:22],columns[6][22:]+columns[7]+columns[8]+columns[9][:1],columns[9][1:]]
v=[
'cho nên cũng là giống khí giới thiêng liêng làm cho ma quỷ kinh khủng sợ hãi hơn các khí giới khác bội phần.',
'Bốn khí giới đã kể trong các đoạn trước đều phải nhờ công nghiệp Đức Chúa Giê-su, cùng nhờ ơn bởi giá máu châu báu Người mà ra, song le khí giới sau hết này có sức mạnh hơn mọi đàng, bởi vì có Đức Chúa Giê-su ngự thật đấy, có Mình Thánh, Máu Thánh và linh hồn Người cùng tính Đức Chúa Trời nữa.',
'Đức Chúa Trời đã ban bốn khí giới trước cho ta được chống trả kẻ thù linh hồn vì công nghiệp Đức Chúa Giê-su.',
'Song le, Đức Chúa Trời đã ban khí giới này cho ta được nhờ chính mình Đức Chúa Giê-su dẹp các kẻ thù ấy.',
'Vì chưng, khi ta ăn uống Mình cùng Máu Thánh Người thì ta hợp làm một cùng Người và Người hợp làm một cùng ta.',
'Vậy, có hai cách cho được ăn uống Mình cùng Máu Thánh Đức Chúa Giê-su: Một là ăn uống thật một ngày được một lần; hai là ăn uống thiêng liêng trong các giờ cũng được, mà cả hai cách ấy là sự rất thánh cùng làm ích rất trọng.',
'Ta phải năng chịu lễ cách thiêng liêng, còn sự chịu lễ thật khi nào thầy cả cho phép mới được mà chớ.',
]
cs=[[1],[2,3,4],[4,5],[5,6],[6,7],[7,8,9,10],[10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False,
note='Đọc toàn cặp219/114; sửa OCR cả hai phía, giữ bản dịch và các vế nguồn. '+('Phần câu nối trang.' if i==1 else '')) for i,t in enumerate(h,1)]
append_page(219,columns,specs,column_counts=[24]*10)
