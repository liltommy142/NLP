from ghi_doc_tay import append_page
columns=[
'罷爲仍事苓些㐌特咍𱺵仍役苓些㐌濫時調属𧗱德主𡗶奇',
'吧罷没德主𡗶麻𪡔朱年些恒沛謝恩𠊚爲𠊚恒扶護朱些濫',
'仍役苓福德揲特各性迷涅醜𥪞命些吧𠹾仍恩終恩盈𠊚頒',
'朱庄固欺仃丕朱特濫役氏年畧歇些沛推因爲意𱜢德主𡗶',
'於貝些格彍待羕氏時些仕別𠊚悶朱些訴𪡔𢚸報恩把義𠊚',
'𱺵体𱜢',
'𥪞各事苓德主𡗶濫朱些意次一𱺵添創名𠊚没𣈜没欣吧逐',
'𢚸些敬勉𥚤奉𠊚朱年係欺些買特恩𱜢𠊚頒朱時沛唍呩浪',
'實恩尼𱺵跡訴𪡔主碎𱺵主法則坤頭吧仁苓無窮段些吏沛',
'推浪□庄固功之朱當恩重氏麻吏些㐌𪡔不仁背義共𠊚庄']
h=[columns[0]+columns[1]+columns[2]+columns[3][:6],columns[3][6:]+columns[4]+columns[5],
columns[6]+columns[7][:7],columns[7][7:]+columns[8][:20],columns[8][20:]+columns[9]]
assert list(map(len,h))==[78,45,31,37,28]
cs=[[1,2,3,4],[4,5,6],[7,8],[8,9],[9,10]]
v=[
'Bởi vì những sự lành ta đã được hay là những việc lành ta đã làm thì đều thuộc về Đức Chúa Trời cả và bởi một Đức Chúa Trời mà ra, cho nên ta hằng phải tạ ơn Người vì Người hằng phù hộ cho ta làm những việc lành phúc đức dẹp được các tính mê nết xấu trong mình ta và chịu những ơn chung, ơn riêng Người ban cho chẳng có khi đừng.',
'Vậy cho được làm việc ấy nên, trước hết ta phải suy: Nhân vì ý nào Đức Chúa Trời ở với ta cách rộng rãi dường ấy, thì ta sẽ biết Người muốn cho ta tỏ ra lòng báo ơn trả nghĩa Người là thể nào.',
'Trong các sự lành Đức Chúa Trời làm cho ta, ý thứ nhất là thêm sáng danh Người một ngày một hơn và giục lòng ta kính mến thờ phượng Người.',
'Cho nên, hễ khi ta mới được ơn nào Người ban cho, thì phải thầm thĩ rằng: Thật ơn này là dấu tỏ ra Chúa tôi là Chúa phép tắc khôn ngoan và nhân lành vô cùng.',
'Đoạn ta lại phải suy rằng: Ta chẳng có công chi cho đáng ơn trọng ấy, mà lại ta đã ra bất nhân bội nghĩa cùng Người, chẳng']
notes=['Khôi phục cả/hằng, giữ đủ sự lành, việc lành, dẹp tính mê nết xấu và ơn chung/ơn riêng. Không bỏ vế cuối câu dài.',
'Đủ suy nhân vì ý nào và báo ơn trả nghĩa. Cột6 chỉ3 chữ, không đọc dấu chấm thành chữ.',
'Sửa nột→một theo ảnh Việt; đủ thêm sáng danh và giục lòng kính mến thờ phượng.',
'Sửa Cho nẽn và lấu thành Cho nên và dấu, bỏ gạch nối rác sau Người. Đủ phép tắc khôn ngoan và nhân lành vô cùng.',
'Khôi phục Ta/mà lại, bỏ gạch cuối do OCR. Cột10 vị trí3 ta in mờ: giữ □, chưa chốt nguồn; câu tiếp đáng ơn nào sốt ở trang198.']
specs=[dict(number=i,han=t,viet=v[i-1],note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
specs[-1].update(label=None,source_ocr_unresolved=True)
append_page(199,columns,specs,column_counts=[24]*5+[3]+[24]*4,contextual=['C10:3 source glyph faint and held unresolved; literal 彍待/rộng rãi and 跡/dấu interpreted contextually.'])
