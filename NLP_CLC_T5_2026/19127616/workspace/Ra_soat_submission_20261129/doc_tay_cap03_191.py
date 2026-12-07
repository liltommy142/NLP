from ghi_doc_tay import append_page
columns=[
'爲奴恒濫歇飭朱些𪡔恩愛麻補塘福德共尋仍事𢝙假於代',
'尼台𱺵罷性虚些麻𪡔爲奴咍濫朱些犯𡗉罪磊共咹於格沈',
'冷禮乃吧性變仍事𢤞世間吧𱺵罷恩德主丕移蘇郎蘇底朱',
'些𪡔枯看𤁕汋濫丕欺時𠊚固意朱些塊𢚸迷仍事庄属𧗱德',
'主𡗶吧庄咍執些尋旦共𠊚欺時朱些特別訴固事之苓時調',
'罷德主𡗶頒朱買特欺時固意朱些天憧恩𠊚欣欺時朱些辭',
'補每事麻合濫没共𠊚朱紑㩫欣女油事𢝙声灵時𠊚拱悶朱',
'些仃篭旦矯憧仍事氏過麻技𢚸𪡔庄特敬勉𠊚朱論𢖖歇拱',
'固欺𠊚底朱些枯看体氏爲𠊚悶袩些交戰朱孟暴吧𪡔飭用',
'仍恩𠊚朱年体𱜢']
h=[columns[0]+columns[1][:1],columns[1][1:]+columns[2][:11],columns[2][11:]+columns[3][:8],
columns[3][8:]+columns[4][:10],columns[4][10:]+columns[5][:8],columns[5][8:19],
columns[5][19:]+columns[6][:15],columns[6][15:]+columns[7][:21],columns[7][21:]+columns[8]+columns[9]]
cs=[[1,2],[2,3],[3,4],[4,5],[5,6],[6],[6,7],[7,8],[8,9,10]]
notes=['Đầu trang tiếp nguyên nhân ở trang192; sửa hăng/gia thành hằng/giả theo ảnh Việt. Giữ ươn ái và dàng phúc đức như bản in, không hiện đại hóa.',
'Đủ nguội lạnh trễ nãi, dính bén và hèn thế gian. Dính bén in 性變; 台 ở hai giữ nguyên dạng nguồn, không thay theo từ điển.',
'Giữ đúng tên Phi-ri-tô Sang-tô và đủ khô khan lạt lẽo làm vậy.',
'Đủ hai vế chẳng thuộc về Đức Chúa Trời và chẳng hay giúp ta tìm đến cùng Người.',
'Đủ điều kiện có sự chi lành thì đều bởi Đức Chúa Trời ban cho mới được.',
'Đủ câu có ý cho ta yêu chuộng ơn Người hơn.',
'Chặt in 㩫 (扌質), phân biệt với chữ hèn 𢤞; đủ hợp làm một và bền chặt hơn nữa.',
'Bỏ dấu hai chấm rác sau chẳng trong Việt; chia in 技, đủ cảnh báo chuộng sự vui quá mà chia lòng.',
'Đủ xem ta giao chiến mạnh bạo và ra sức dùng ơn cho nên thể nào. Cột10 chỉ có7 chữ; không kéo số trang vào nội dung.']
specs=[dict(number=i,han=t,note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
specs[0]['viet']='vì nó hằng làm hết sức cho ta ra ươn ái mà bỏ dàng phúc đức cùng tìm những sự vui giả ở đời này.'
specs[7]['viet']='Dù sự vui thiêng liêng thì Người cũng muốn cho ta đừng trông đến kẻo chuộng những sự ấy quá mà chia lòng ra chẳng được kính mến Người cho lọn.'
append_page(191,columns,specs,column_counts=[24]*9+[7],contextual=['Literal 恩愛/ươn ái, 台/hai and 性變/dính bén kept from source image, contextual AI interpretation.'])
