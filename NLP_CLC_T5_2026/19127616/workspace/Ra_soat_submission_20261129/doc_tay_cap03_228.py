from ghi_doc_tay import append_page
columns=[
'丕欺昆推𥄩拘捽德主支秋時特𡗉益重凜没𱺵庄仍仕特𢚸',
'咹囔恄各罪昆㐌犯麻吏仕特篤𢚸𢶢把性迷涅醜昆𱺵種㐌',
'斫主救世麻奴時唉群𤯩於𥪞命昆台𱺵仕嗔共德主支秋㐌',
'沛㨂釘𠓨拘捽爲昆濫丕朱𠊚赦罪磊吧頒恩朱昆特恄補命',
'麻渚固包除抶𢚸𠊚女吏自尼𧗱𢖖特敬勉共濫碎佐𠊚歇𢚸',
'歇飭爲推別𠊚㐌傷夭昆麻𠹾困庫羕氏吧𱺵沛濫歇飭麻捌',
'朱洩各性迷涅醜油𡮈𨳒体𱜢默𢚸渚底朱奴木𠓨𢚸昆女𦊚',
'𱺵沛𡮳功扒𠳒仍仁德德主昆爲𠊚㐌𠹾難𠹾𣩂時庄仍𱺵固',
'意朱特𦇒罪昆麻吏𠊚共固意濫𦎛朱昆扒𠳒年𠊚論苓女',
'尼没格吟慄咍朱昆特習役氏譬誘𥪞各仁德主救世昆固意',
]
h=[columns[0]+columns[1]+columns[2][:14],columns[2][14:]+columns[3]+columns[4]+columns[5][:16],
columns[5][16:]+columns[6][:23],columns[6][23:]+columns[7]+columns[8],columns[9][:12],columns[9][12:]]
v=[
'Vậy khi con suy xem Câu-rút Đức Chúa Giê-su thì được nhiều ích trọng lắm, một là chẳng những sẽ được lòng ăn năn ghét các tội con đã phạm, mà lại sẽ được dốc lòng chống trả tính mê nết xấu con là giống đã giết Chúa Cứu Thế mà nó thì hãy còn sống ở trong mình con.',
'Hai là sẽ xin cùng Đức Chúa Giê-su đã phải đóng đinh vào Câu-rút vì con làm vậy cho Người tha tội lỗi và ban ơn cho con được ghét bỏ mình, mà chớ có bao giờ mất lòng Người nữa, lại từ này về sau được kính mến cùng làm tôi tá Người hết lòng hết sức vì suy biết Người đã thương yêu con mà chịu khốn khó dường ấy.',
'Ba là phải làm hết sức mà nhổ cho sạch các tính mê nết xấu, dù nhỏ mọn thể nào mặc lòng, chớ để cho nó mọc vào lòng con nữa.',
'Bốn là phải gắng công bắt chước những nhân đức Đức Chúa Con, vì Người đã chịu nạn chịu chết thì chẳng những là có ý cho được đền tội con, mà lại Người cũng có ý làm gương cho con bắt chước nên người lọn lành nữa.',
'Này, một cách ngắm rất hay cho con được tập việc ấy.',
'Thí dụ, trong các nhân đức Chúa Cứu Thế, con có ý',
]
cs=[[1,2,3],[3,4,5,6],[6,7],[7,8,9],[10],[10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False,
note='Đọc cả ảnh228/105; sửa chữ, giữ đủ bốn ý và câu nối trang cuối. Bảo toàn chữ nguồn sau đối chiếu.') for i,t in enumerate(h,1)]
append_page(228,columns,specs,column_counts=[24]*8+[23,24])
