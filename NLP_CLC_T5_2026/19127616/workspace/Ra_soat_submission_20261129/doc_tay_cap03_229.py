from ghi_doc_tay import append_page
columns=[
'爲苔仍事困庫𠊚㐌悶𠹾吧苔仍焒夭跡麻催雙離罷兜麻德',
'主支秋㐌沛𠹾困庫羕氏實𱺵罷罪磊些麻渚朱年裊些悶訴',
'𪡔𢚸傷𠊚吧別恩義𠊚㐌𠹾庫爲些濫丕時沛𥙩𢚸勉𠊚麻咹',
'囔𧗱仍事不仁不義些沛恄每罪磊蓮歇每事恄爲奴𱺵事抶',
'𢚸𠊚吏恒沛打賊共性迷涅醜些爲奴𱺵几讎逆貝𠊚朱些特',
'補性涅𠊚𦒹𠫾麻默𥙩性涅𠊚買共濫仍役苓𥪞法道𠰺爲固',
'没事仁德咍濫朱靈魂些年卒苓𢗼𢚸德主𡗶麻催',
'段次𠄼𨒒台',
'𠰺欺些推吟𧗱拘捽德主支秋吧欺扒𠳒仍福德𠊚濫欺𠹾難',
'時些特𡗉益𱺵体𱜢',
]
h=[columns[0][:17],columns[0][17:]+columns[1][:18],columns[1][18:]+columns[2]+columns[3]+columns[4][:2],
columns[4][2:]+columns[5]+columns[6],''.join(columns[7:])]
v=[
'vì đầy những sự khốn khó Người đã muốn chịu và đầy những lửa yêu dấu mà thôi.',
'Song le, bởi đâu mà Đức Chúa Giê-su đã phải chịu khốn khó dường ấy, thật là bởi tội lỗi ta mà chớ.',
'Cho nên, nếu ta muốn tỏ ra lòng thương Người và biết ơn nghĩa Người đã chịu khó vì ta làm vậy, thì phải lấy lòng mến Người mà ăn năn về những sự bất nhân bất nghĩa ta phải ghét mọi tội lỗi trên hết mọi sự, ghét vì nó là sự mất lòng Người.',
'Lại hằng phải đánh giặc cùng tính mê nết xấu ta, vì nó là kẻ thù nghịch với Người, cho ta được bỏ tính nết người cũ đi mà mặc lấy tính nết người mới cùng làm những việc lành trong phép đạo dạy vì có một sự nhân đức hay làm cho linh hồn ta nên tốt lành đẹp lòng Đức Chúa Trời mà thôi.',
'ĐOẠN THỨ NĂM MƯƠI HAI\nDạy khi ta suy ngắm về Câu-rút Đức Chúa Giê-su và khi bắt chước những phúc đức Người làm khi chịu nạn, thì ta được nhiều ích là thể nào.',
]
cs=[[1],[1,2],[2,3,4,5],[5,6,7],[8,9,10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False,
note='Đọc cả ảnh229/104, sửa OCR và phục hồi toàn phụ đề52 bị công cụ bỏ mất. '+('Cần tách tiêu đề khỏi phụ đề.' if i==5 else '')) for i,t in enumerate(h,1)]
append_page(229,columns,specs,column_counts=[24]*6+[20,5,24,8])
