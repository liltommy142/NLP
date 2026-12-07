from ghi_doc_tay import append_page
columns=[
'段次𠄼𨒒𦒹',
'𠰺𧗱事𠹾禮声灵',
'油麻昆特𠹾禮實没𣈜没各麻催雙離昆悶𠹾禮声灵如些㐌',
'吶畧時除𱜢拱特固没事昆濫丙咍𱺵事磊恪体氏濫朱昆舌',
'恩極重尼昆拱沛別浪固𡗉各事𠹾禮声灵濫益朱靈魂些吧',
'𢗼𢚸德主𡗶欣事𠹾禮實欺些枯看沈冷庄固𪡔飭迍命朱年',
'麻昆德主𡗶恒悶頒命𠊚格声灵底濫貼餒靈魂昆',
'氏丕欺𱜢昆固意迍命𠹾禮声灵時畧歇沛想旦德主支秋共',
'咹𡅧𤴬疸實爲汝昆㐌犯無萬罪磊段昆仕𥙩𢚸慄恭敬吧信',
'凭傍麻求嗔𠊚御𠓨靈魂昆共頒𡗉恩買濫朱靈魂昆塊要洟']
h=[columns[0]+'\n'+columns[1]+'\n'+columns[2]+columns[3][:7],columns[3][7:]+columns[4][:4],
columns[4][4:]+columns[5][:10],columns[5][10:]+columns[6],columns[7]+columns[8][:15],columns[8][15:]+columns[9]]
assert list(map(len,columns))==[5,7,24,24,24,24,20,24,24,24]
cs=[[1,2,3,4],[4,5],[5,6],[6,7],[8,9],[9,10]]
notes=['Khôi phục tiêu đề NĂM MƯƠI SÁU và phụ đề Dạy về sự chịu lễ thiêng liêng; phụ đề bị OCR bỏ. Giữ xuống dòng giữa tiêu đề/phụ đề/thân để tách hậu xử lý. Cột1–2 không dùng lưới thân bài.',
'Đủ làm biếng/sự lỗi khác làm thiệt ơn cực trọng; thiệt in 舌 và biếng 丙 theo nguồn.',
'Đủ ích cho linh hồn và đẹp lòng Đức Chúa Trời hơn chịu lễ thật.',
'Đủ khô khan nguội lạnh không dọn mình và ban mình làm của nuôi; nuôi 餒 (飠妥) theo ảnh. Không tự bỏ vế sau dù bản Việt nối câu dài.',
'Đủ dọn chịu lễ, tưởng Đức Chúa Giê-su, ăn năn đau đớn và vô vàn tội lỗi.',
'Bỏ gạch rác giữa vững vàng; đủ cầu xin ngự vào, ban ơn mới và khỏi yếu đuối. Tiếp lại được chống trả ở trang201, không gắn MISSING.']
specs=[dict(number=i,han=t,note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
specs[0]['viet']='ĐOẠN THỨ NĂM MƯƠI SÁU\nDạy về sự chịu lễ thiêng liêng.\nDù mà con được chịu lễ thật một ngày một lần mà thôi, song le con muốn chịu lễ thiêng liêng như ta đã nói trước thì giờ nào cũng được.'
specs[5]['viet']='Đoạn con sẽ lấy lòng rất cung kính và tin vững vàng mà cầu xin Người ngự vào linh hồn con cùng ban nhiều ơn mới, làm cho linh hồn con khỏi yếu đuối'
append_page(202,columns,specs,column_counts=[5,7,24,24,24,24,20,24,24,24],contextual=['Numbering uses 𠄼/năm and 𦒹/sáu, distinct glyphs; literal 舌/thiệt and 丙/biếng.'])
