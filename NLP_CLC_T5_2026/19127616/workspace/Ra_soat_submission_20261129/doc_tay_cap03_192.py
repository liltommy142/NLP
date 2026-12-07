from ghi_doc_tay import append_page
columns=[
'𢜝或𱺵𢚸煒勉濫丕罷魔鬼咍𱺵性壳䏦麻𪡔庄一𱺵欺些𢝙',
'尾塘氏咍𱺵性變事氏過理共生𢚸驕傲𥙩命濫重欣欺畧時',
'強沛𢗼𢠯欣女丕欺昆𧡊命𢜠𢤞吧苔汜仍事𢝙声灵時渚秩',
'功察𠫾察吏朱別事氏罷兜麻𪡔濫之唉察戈丕雙離沛㑏歇',
'飭矯𪡔忌命爲仍事𢝙氏咍𱺵𥙩命濫重欣欺畧庄吏恒沛汝',
'本昆𱺵空實共岐恄命連渚迷重事之油事声灵拱庄可招勉',
'沛尋没德主𡗶吧約泑朱𢗼𢚸𠊚麻催裊昆固據如丕時事𢝙',
'𢜠𠮾嗷昆㐌𧡊𥪞靈魂油奴罷檜𣠲醜麻𪡔默𢚸雙離奴仕呂',
'年事苓事煒勉寔恩德主𡗶頒朱',
'平事枯看𤁕汋時拱罷吧檜𣠲些㐌計畧尼麻𪡔没𱺵罷魔鬼']
h=[columns[0]+columns[1]+columns[2][:6],columns[2][6:]+columns[3]+columns[4][:20],
columns[4][20:]+columns[5][:10],columns[5][10:]+columns[6][:16],
columns[6][16:]+columns[7]+columns[8],columns[9]]
assert list(map(len,h))==[54,62,14,30,45,24]
cs=[[1,2,3],[3,4,5],[5,6],[6,7],[7,8,9],[10]]
notes=['Đầu trang tiếp câu trang193; đọc đủ ma quỷ/tính xác thịt, dính bén, kiêu ngạo và lo lắng. Sợ 𢜝, xác壳, thịt䏦 theo ảnh cột1; không thay thành các chữ gần hình của gợi ý máy.',
'Đọc đủ mừng rỡ/đầy dẫy (苔汜), xét đi xét lại, giữ hết sức và không lấy mình làm trọng. Đối chiếu đủ cả hai vế câu dài.',
'Sửa dấu chấm phẩy rác và liên→liền theo ảnh Việt; đủ nhớ vốn con là không thật và chê ghét mình.',
'Giữ bản in Chớ mê trọng sự gì; đầy đủ dù sự thiêng liêng, tìm một Đức Chúa Trời và ước ao cho đẹp lòng Người.',
'Đủ dù cội rễ xấu mà ra và kết quả lở nên sự lành. Cột9 chỉ có13 chữ, không lấy vùng trắng thành chữ. Giữ cách viết lở nên của bản Việt.',
'Xóa phần rác lặp và số trang ở OCR Nôm; đủ ba cội rễ, kể trước này và Một là bởi ma quỷ. Câu tiếp trang191, không gắn MISSING do ranh giới trang.']
specs=[dict(number=i,han=t,note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
specs[2]['viet']='Lại hằng phải nhớ vốn con là không thật cùng chê ghét mình liền.'
append_page(192,columns,specs,column_counts=[24]*8+[13,24],contextual=['Literal 壳䏦 and 苔汜 kept with contextual AI interpretation; no independent gold.'])
