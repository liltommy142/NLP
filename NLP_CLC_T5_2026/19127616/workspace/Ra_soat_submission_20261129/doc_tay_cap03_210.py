from ghi_doc_tay import append_page

columns=[
'欺傷夭饒兜爲烝本德主𡗶𱺵等清閒郎重無窮𠊚庄沛忌油',
'些濫役之共庄𥄩牢貼改些女朱年欺𠊚頒恩朱些時庄固意',
'朱特利禄之没悶濫益朱些麻催因爲事氏些沛□呩浪𥚄主',
'碎埃疑𱺵主郎重無窮麻傷旦碎𱺵物慄𢤞𨳒羕氏唹君慄威',
'儀主碎固意𱜢主碎篭益利之麻尋旦共碎𱺵没拙培爐寔𱺵',
'事主碎傷𢚷碎濫丕庄恪之如焒焒𢚸碎吧𤐝創碎朱別欺主',
'碎頒律命𠊚朱碎𥪞法牟任尼時固没意朱碎特年種主碎吧',
'𤯩𥪞主碎吏主碎悶御𥪞𢚸碎朱碎化𪡔没事共主碎底𢚸碎',
'庄群迷事𢤞𠁑世間没勉仍事声灵如𢚸主碎丕',
'欺些𥄩𧡊昆德主𡗶訴𪡔𢚸夭憧些羕氏時沛𥙩濫羅濫𢝙麻',
]
# Boundaries read from the paired page; page-end continuation is retained.
h=[columns[0]+columns[1]+columns[2][:13],
   columns[2][13:]+columns[3][:20],
   columns[3][20:]+columns[4][:22],
   columns[4][22:]+columns[5]+columns[6]+columns[7][:6],
   columns[7][6:]+columns[8],columns[9]]
v=[
'khi thương yêu nhau đâu. Vì chưng, vốn Đức Chúa Trời là Đấng thanh nhàn sang trọng vô cùng, Người chẳng phải cậy nhờ ta làm việc gì, cùng chẳng xem sao của cải ta nữa, cho nên khi Người ban ơn cho ta thì chẳng có ý cho được lợi lộc chi, một muốn làm ích cho ta mà thôi.',
'Nhân vì sự ấy, ta phải thầm thĩ rằng: Lạy Chúa tôi, ai ngờ là Chúa sang trọng vô cùng mà thương đến tôi là vật rất hèn mọn dường ấy.',
'Ớ vua rất uy nghi Chúa tôi, có ý nào Chúa tôi trông ích lợi chi mà tìm đến cùng tôi là một chút bụi tro.',
'Thật là sự Chúa tôi thương xót tôi làm vậy, chẳng khác chi như lửa đốt lòng tôi và soi sáng tôi cho biết khi Chúa tôi ban lót mình Người cho tôi trong phép mầu nhiệm này, thì có một ý cho tôi được nên giống Chúa tôi và sống trong Chúa tôi, lại',
'Chúa tôi muốn ngự trong lòng tôi cho tôi hóa ra một sự cùng Chúa tôi để lòng tôi chẳng còn mê sự hèn dưới thế gian, một mến những sự thiêng liêng như lòng Chúa tôi vậy.',
'Khi ta xem thấy con Đức Chúa Trời tỏ ra lòng yêu chuộng ta dường ấy, thì phải lấy làm lạ làm mừng mà',
]
cs=[[1,2,3],[3,4],[4,5],[5,6,7,8],[8,9],[10]]
specs=[]
for i,t in enumerate(h,1):
    unresolved='□' in t
    specs.append(dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],
        label=None if unresolved else 1,source_ocr_unresolved=unresolved,
        note='Đọc cả ảnh Nôm210 và Việt123; sửa OCR và ranh giới theo cột. '
        +('Chữ đầu của thầm thĩ chưa chốt mã chữ, giữ □.' if unresolved else '')
        +('Giữ phần câu nối trang, không coi là thiếu bản dịch.' if i in (1,6) else '')))
append_page(210,columns,specs,column_counts=[24]*8+[19,24],
    contextual=['Đọc ảnh AI có dùng ngữ cảnh Việt; không phải bản phiên âm được chuyên gia thẩm định.'])
