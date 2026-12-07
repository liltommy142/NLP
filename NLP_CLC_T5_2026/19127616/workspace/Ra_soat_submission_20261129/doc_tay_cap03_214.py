from ghi_doc_tay import append_page
columns=[
'共悶付命𠊚朱些吏𠳒些迍𥙩𠊚朱年些共沛篭忌凭傍麻𧼋',
'旦共𠊚𨷑𢚸些𪡔朱𠊚𠓨麻御治帝如帝治渃命丕𦊚仕㨂閣',
'𢚸些吏義𱺵些仕𢗼𡨸𢚸矯固事之汚洳入𠓨女',
'欺㐌𠹾禮段時沛𪡔飭扲智吏沛下命𡬈麻𥚤𥚄德主支秋吧',
'嘆咀共𠊚浪𥚄主碎𱺵事𤯩靈魂碎嗔唉𥄩碎𱺵几咍朝𧗱塘',
'罪磊𱺵体𱜢嗔唉𥄩性迷尼奴該管𢚸碎困難羕𱜢吧本碎庄',
'固飭之麻打把奴特丕碎嗔主碎唉打揲奴畧時碎買敢𪡔𢬣',
'打奴𢖖碎没忌主碎執飭朱碎特陣段沛嘆咀共德主吒麻當',
'欺昆極重𠊚群御𥪞𢚸些時些仕𤼸朱𠊚昆慄夭跡𠊚㐌付朱',
'些濫丕底麻謝恩𠊚爲每事苓㐌頒朱些吧嗔𠊚扶護執飭朱',
]
h=[columns[0]+columns[1][:20],columns[1][20:]+columns[2],
columns[3]+columns[4]+columns[5][:5],columns[5][5:20],
columns[5][20:]+columns[6][:8],columns[6][8:]+columns[7][:3],
columns[7][3:14],columns[7][14:]+columns[8]+columns[9]]
v=[
'cũng muốn phó mình Người cho ta, lại mời ta rước lấy Người, cho nên ta cũng phải trông cậy vững vàng mà chạy đến cùng Người mở lòng ta ra cho Người vào mà ngự trị đấy như vua trị nước mình vậy.',
'Rồi sẽ đóng cửa lòng ta lại, nghĩa là ta sẽ lo giữ lòng kẻo có sự gì dơ dáy nhập vào nữa.',
'Khi đã chịu lễ đoạn thì phải ra sức cầm trí lại, phải hạ mình xuống mà thờ lạy Đức Chúa Giê-su và than thở cùng Người rằng: Lạy Chúa tôi, là sự sống linh hồn tôi, xin hãy xem tôi là kẻ hay chiều về đàng tội lỗi là thể nào.',
'Xin hãy xem tính mê này nó cai quản lòng tôi khốn nạn dường nào!',
'Và vốn tôi chẳng có sức chi mà đánh trả nó được.',
'Vậy tôi xin Chúa tôi hãy đánh dẹp nó trước thì tôi mới dám ra tay đánh nó sau.',
'Tôi một cậy Chúa tôi giúp sức cho tôi được trận.',
'Đoạn phải than thở cùng Đức Chúa Cha, mà đang khi Con cực trọng Người còn ngự trong lòng ta thì ta sẽ dâng cho Người Con rất yêu dấu Người đã phó cho ta làm vậy, để mà tạ ơn Người vì mọi sự lành đã ban cho ta và xin Người phù hộ giúp sức cho',
]
cs=[[1,2],[2,3],[4,5,6],[6],[6,7],[7,8],[8],[8,9,10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False,
note='Đọc cả ảnh214/119; sửa OCR và ranh giới câu. Giữ lối diễn đạt nguồn, bỏ rác và dấu ngoặc OCR giả. '+('Giữ đoạn nối trang.' if i in (1,8) else '')) for i,t in enumerate(h,1)]
append_page(214,columns,specs,column_counts=[24,24,19,24,24,24,24,24,24,24])
