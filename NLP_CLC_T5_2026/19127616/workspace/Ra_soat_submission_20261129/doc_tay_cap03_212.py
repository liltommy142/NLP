from ghi_doc_tay import append_page
columns=[
'些吧兵城雲露些欺沛事之困庫氏𥄩𢚸德主𡗶傷夭些格慄',
'𨔍每塘',
'次一沛推德主𡗶㐌傷夭些自包除乙𱺵自畧代代庄固欺𱜢',
'麻𠊚庄傷旦些爲烝本德主𡗶㐌固自畧代代時𠊚共㐌傷些',
'自畧代代吧㐌悶頒昆𠊚朱些格慄𨔍𨓡羕氏爲丕些沛𥙩',
'□𢘽麻嘆浪固理𱜢碎𱺵物慄𢤞𨳒麻當德主𡗶夭憧朱旦桜',
'自畧代代㐌汝旦碎吧㐌𢘮𢚸頒命共泖聖昆没𠊚濫貼餒碎',
'濫丕',
'次台沛推浪油𢚸些煒焵夭憧事之皮意些𠁑世間尼時𢚸夭',
'悶氏共固垠庄固夭過垠氏特固没𢚸德主𡗶傷夭些時無量',
]
h=[columns[0][:12],columns[0][12:]+columns[1],columns[2]+columns[3][:6],
   columns[3][6:]+columns[4][:18],columns[4][18:]+columns[5]+columns[6]+columns[7],
   columns[8]+columns[9][:12],columns[9][12:]]
v=[
'ta và bênh vực che chở ta khi phải sự gì khốn khó.',
'Ấy xem lòng Đức Chúa Trời thương yêu ta cách rất lạ mọi đàng.',
'Thứ nhất, phải suy Đức Chúa Trời đã thương yêu ta từ bao giờ, ắt là từ trước đời đời chẳng có khi nào mà Người chẳng thương đến ta.',
'Vì chưng, vốn Đức Chúa Trời đã có từ trước đời đời, thì Người cũng đã thương ta từ trước đời đời và đã muốn ban Con Người cho ta cách rất lạ lùng dường ấy.',
'Vì vậy, ta phải lấy làm mừng rỡ mà than rằng: Có lẽ nào tôi là vật rất hèn mọn mà đáng Đức Chúa Trời yêu chuộng cho đến nỗi từ trước đời đời đã nhớ đến tôi và đã rắp lòng ban Mình cùng Máu Thánh Con một Người làm của nuôi tôi làm vậy.',
'Thứ hai, phải suy rằng: Dù lòng ta sốt sắng yêu chuộng sự gì vừa ý ta dưới thế gian này, thì lòng yêu mến ấy cũng có ngần, chẳng có yêu quá ngần ấy được.',
'Có một lòng Đức Chúa Trời thương yêu ta thì vô lượng',
]
cs=[[1],[1,2],[3,4],[4,5],[5,6,7,8],[9,10],[10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],
    label=None if '□' in t else 1,source_ocr_unresolved='□' in t,
    note='Đọc đối chiếu toàn ảnh212/121, sửa OCR hai vế và giữ thứ tự cột. '+
    ('Chữ mừng chưa xác định chắc mã chữ; giữ □ để rà lại.' if '□' in t else '')+
    ('Câu tiếp trang, không gắn MISSING.' if i in (1,7) else '')) for i,t in enumerate(h,1)]
append_page(212,columns,specs,column_counts=[24,3,24,24,23,24,24,2,24,24])
