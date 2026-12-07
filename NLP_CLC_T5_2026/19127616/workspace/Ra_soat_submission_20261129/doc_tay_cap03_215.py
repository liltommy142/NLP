from ghi_doc_tay import append_page
columns=[
'傍暴憚麻夾陣吏共性迷涅醜𱜢孟欣些悶撻𥪞命吧𪡔飭濫',
'仍役苓福德咍垠性迷涅醜氏吏氏𱺵格盈些沛迍命朝最吧',
'𣈜枚畧欺𠹾禮',
'欺㐌近𠓨迍命聖德主支秋些沛𥙩没𦉟麻汝吏仍罪磊些㐌',
'犯自欺𠹾禮𨁮𢖖歇朱旦悲除麻朱特生𢚸咹囔𤴬疸欣時沛',
'推浪些㐌𪡔暴虐𢶻從蹺性壳䏦庄恪之如昆德主𡗶庄令𠹾',
'𣩂蓮械拘捽爲罪磊些丕些沛虎𠊚吧憞𢜝爲𧡊命㐌夭憧没',
'拙事𢝙𢤞𢶢戈吧𥙩事蹺意盈命濫欣事𠶢𠳒主慄重無窮沛',
'稱實些㐌𪡔最芯幽迷每塘沛逐𢚸恄仍事些㐌不仁背義羕',
'氏段吏推浪油些𱺵几不仁無法濫丕默𢚸雙離主仁慈無窮',
]
h=[columns[0]+columns[1][:13],columns[1][13:]+columns[2],
columns[3]+columns[4][:12],columns[4][12:]+columns[5]+columns[6][:9],
columns[6][9:]+columns[7][:23],columns[7][23:]+columns[8]+columns[9][:1],columns[9][1:]]
v=[
'vàng bạo dạn mà giáp trận, lại cùng tính mê nết xấu nào mạnh hơn ta muốn dẹp trong mình và ra sức làm những việc lành phúc đức hay ngăn tính mê nết xấu ấy lại.',
'Ấy là cách riêng ta phải dọn mình chiều tối và sớm mai trước khi chịu lễ.',
'Khi đã gần vào rước Mình Thánh Đức Chúa Giê-su, ta phải lấy một giây mà nhớ lại những tội lỗi ta đã phạm từ khi chịu lễ lần sau hết cho đến bây giờ.',
'Mà cho được sinh lòng ăn năn đau đớn hơn, thì phải suy rằng ta đã ra bạo ngược, buông tuồng theo tính xác thịt, chẳng khác chi như Con Đức Chúa Trời chẳng hề chịu chết trên cây Câu-rút vì tội lỗi ta.',
'Vậy ta phải hổ ngươi và run sợ vì thấy mình đã yêu chuộng một chút sự vui hèn chóng qua và lấy sự theo ý riêng mình làm hơn sự vâng lời Chúa rất trọng vô cùng.',
'Phải xưng thật ta đã ra tối tăm u mê mọi đàng, phải giục lòng ghét những sự ta đã bất nhân bội nghĩa dường ấy.',
'Đoạn lại suy rằng: Dù ta là kẻ bất nhân vô phép làm vậy mặc lòng, song le Chúa nhân từ vô cùng',
]
cs=[[1,2],[2,3],[4,5],[5,6,7],[7,8],[8,9,10],[10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False,
note='Đọc trực tiếp cả ảnh215/118, sửa lỗi OCR hai vế và ranh giới câu; giữ chữ nguồn. '+('Phần câu nối trang.' if i in (1,7) else '')) for i,t in enumerate(h,1)]
append_page(215,columns,specs,column_counts=[24,24,6,24,24,24,24,24,24,24])
