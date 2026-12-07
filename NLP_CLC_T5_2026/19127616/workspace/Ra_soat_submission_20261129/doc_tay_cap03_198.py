from ghi_doc_tay import append_page
columns=[
'當恩𱜢煒爲丕沛𥙩𢚸謙讓麻嘆咀浪𥚄主碎固理之碎𱺵物',
'慄𢤞末麻主碎傷碎体尼主碎寬仁𱺵羕𱜢爲𡬈閍萬事苓朱',
'碎𱺵几罪磊困難濫丕碎嗔朱天下𠿿𠱝主碎代代𢖖歇欺些',
'㐌推別德主𡗶頒𧵑饒恩朱些時𠊚庄篭事之没𠳒些敬勉𥚤',
'奉等㐌傷些過倍麻催時沛濫歇飭朱特敬勉主𢚸苓羕氏吧',
'約泑蹺聖意𠊚每塘吏沛𤼸律命朱𠊚據如格些仕𠰺𢖖尼',
'段次𦒹𨒒𠔭',
'𠰺𧗱事𤼸命朱德主𡗶𱺵体𱜢',
'否平些悶𤼸命朱德主𡗶格稱當時沛㑏台事尼没𱺵沛合没',
'意共德主支秋㐌𤼸命朱德主吒欺群於世間台𱺵沛𢴑𢚸天']
h=[columns[0]+columns[1][:10],columns[1][10:]+columns[2][:9],columns[2][9:20],
columns[2][20:]+columns[3]+columns[4]+columns[5],columns[6]+'\n'+columns[7],
columns[8]+columns[9][:18],columns[9][18:]]
assert list(map(len,columns))==[24]*5+[23,5,12,24,24]
cs=[[1,2],[2,3],[3],[3,4,5,6],[7,8],[9,10],[10]]
notes=['Xóa dấu rác đầu trang và khôi phục cả đáng ơn nào sốt. Đủ lấy lòng khiêm nhường, than thở và vật hèn mạt; câu đầu tiếp trang199.',
'Đủ khoan nhân, muôn vàn sự lành, kẻ tội lỗi khốn nạn. Giữ khốn nạn đúng ảnh Việt, không thay theo OCR.',
'Đủ xin thiên hạ ngợi khen Chúa tôi đời đời; không bỏ câu ngắn.',
'Đủ kính mến/thờ phượng, ước ao theo Thánh ý và dâng lót mình. Bấy nhiêu 𧵑饒, đòi in 𠳒 theo nguồn, không thay chỉ theo bảng âm.',
'Khôi phục tiêu đề năm mươi tám và toàn bộ phụ đề chữ nghiêng bị OCR thành rác. Hai thành phần cùng một cặp hiện tại, cần tách hậu xử lý. Loại cách đọc theo lưới24 ở tiêu đề.',
'Đủ cách xứng đáng, giữ hai sự này, Một là hợp ý cùng Đức Chúa Giê-su đã dâng mình khi ở thế gian.',
'Hai là phải dứt lòng yêu tiếp chuộng sự đời này ở trang197; không gắn MISSING do qua trang.']
specs=[dict(number=i,han=t,note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
specs[0]['viet']='đáng ơn nào sốt. Vì vậy, phải lấy lòng khiêm nhường mà than thở rằng: Lạy Chúa tôi, có lẽ gì tôi là vật rất hèn mạt, mà Chúa tôi thương tôi thể này.'
specs[1]['viet']='Chúa tôi khoan nhân là dường nào vì xuống muôn vàn sự lành cho tôi là kẻ tội lỗi khốn nạn làm vậy.'
specs[4]['viet']='ĐOẠN THỨ NĂM MƯƠI TÁM\nDạy về sự dâng mình cho Đức Chúa Trời là thể nào.'
append_page(198,columns,specs,column_counts=[24]*5+[23,5,12,24,24],contextual=['Literal 𠳒/đòi, 台/hai and 𠔭/tám; title and subtitle read outside body lattice. C6 inspected separately:23 transcribed glyphs.'])
