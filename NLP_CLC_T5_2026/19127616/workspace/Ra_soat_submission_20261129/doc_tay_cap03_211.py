from ghi_doc_tay import append_page
columns=[
'無邊朱特厭𢚸𠊚傷夭些時𠊚㐌頒朱些昆實𠊚論卒論苓平',
'𠊚爲共没法没性如𠊚每塘氏丕𢚸傷夭𠊚時共庄劍恩𠊚㐌',
'頒吧恩𠊚㐌頒共庄劍𢚸傷夭𠊚奇吧台事氏共𱺵無窮吧過',
'智每類曉庄特',
'次吧沛推浪裊德主𡗶㐌傷夭些羕氏時庄沛固埃押𠊚咍𱺵',
'𠊚沛押命兜没罷𢚸仁慈𠊚本㐌産麻傷夭共頒各恩朱些',
'次𦊚沛推浪氏些諸固濫特役之苓共諸固立功之朱當德主',
'𡗶傷夭些麻裊𠊚㐌傷夭些過倍羕氏吧㐌付律命𠊚朱些氏',
'𱺵恩𠊚傷虚空麻渚',
'次𠄼𢚸德主𡗶傷夭些濫丕時庄固意篭益利之如仍𠊚世間',
]
h=[columns[0]+columns[1][:11],columns[1][11:]+columns[2]+columns[3],
   columns[4]+columns[5],columns[6]+columns[7]+columns[8],columns[9]]
v=[
'vô biên cho được phỉ lòng Người thương yêu ta, thì Người đã ban cho ta Con thật Người lọn tốt lọn lành bằng Người, vì cũng một phép, một tính như Người mọi đàng.',
'Ấy vậy, lòng thương yêu Người thì cũng chẳng kém ơn Người đã ban và ơn Người đã ban cũng chẳng kém lòng thương yêu Người, cả và hai sự ấy cũng là vô cùng và quá trí mọi loài hiểu chẳng được.',
'Thứ ba, phải suy rằng: Nếu Đức Chúa Trời đã thương yêu ta dường ấy thì chẳng phải có ai ép Người hay là Người phải ép mình đâu, một bởi lòng nhân từ Người vốn đã sẵn mà thương yêu cùng ban các ơn cho ta.',
'Thứ bốn, phải suy rằng: Ấy ta chưa có làm được việc chi lành, cùng chưa có lập công chi cho đáng Đức Chúa Trời thương yêu ta, mà nếu Người đã thương yêu ta quá bội dường ấy và đã phó lót Mình Người cho ta, ấy là ơn Người thương hư không mà chớ.',
'Thứ năm, lòng Đức Chúa Trời thương yêu ta làm vậy thì chẳng có ý trông ích lợi chi như những người thế gian',
]
cs=[[1,2],[2,3,4],[5,6],[7,8,9],[10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],label=1,
    source_ocr_unresolved=False,note='Đối chiếu toàn ảnh Nôm211/Việt122; sửa OCR cả hai vế, bỏ số trang và rác nhận dạng. '+('Giữ câu nối trang.' if i in (1,5) else '')) for i,t in enumerate(h,1)]
append_page(211,columns,specs,column_counts=[24]*3+[6,24,23,24,24,8,24],
    contextual=['Giữ chữ literal trong ảnh, bản Việt dùng hỗ trợ nhận đọc; kết quả không phải phiên âm chuyên gia.'])
