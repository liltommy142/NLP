from ghi_doc_tay import append_page
columns=[
'壞恩主碎女欺𱜢碎特岐補仍貼𢤞𡬈世尼麻只用没主碎麻',
'催𥚄主𦟐餒每事苓𥚄主咍濫朱碎特𢝙實包除碎買特合濫',
'没共主碎𥚄主碎悲除嗔唉救𢚸碎朱塊濫碎各性迷涅醜壳',
'䏦吏特苔汜仍仁德嗔主碎渚底朱𢚸碎約泑事之恪没悶敬',
'勉吧𢗼𢚸主碎欺碎特𢚸洒濫丕時仕𨷑奴𪡔麻嗔主碎御𠓨',
'□奴吧油主碎庄悶時拱嗔奈主碎𠓨唹主富貴無窮碎篭忌',
'没主碎主碎仕□𢚸碎麻庄群事之壞恩主碎女',
'氏𱺵仍𠳒年唍呩朱特迍命煒焵朝最吧𣈜枚畧欺𠹾禮',
'欺㐌𧵑旦除連命聖德主支秋時沛推𠫾推吏等當算𠓨𢚸些',
'𱺵埃氏實𱺵昆德主𡗶恒𤯩氏𱺵主慄威儀各層𡗶驚恐油各']
assert list(map(len,columns))==[24]*6+[19,22,24,24]
h=[columns[0]+columns[1][:1],columns[1][1:17],columns[1][17:]+columns[2][:4],
columns[2][4:]+columns[3][:9],columns[3][9:]+columns[4][:6],columns[4][6:]+columns[5][:16],
columns[5][16:]+columns[6][:3],columns[6][3:],columns[7],columns[8]+columns[9][:2],columns[9][2:]]
assert list(map(len,h))==[25,16,11,29,21,34,11,16,22,26,22]
cs=[[1,2],[2],[2,3],[3,4],[4,5],[5,6],[6,7],[7],[8],[9,10],[10]]
notes=['Đủ ngăn ơn và chê bỏ của hèn/chỉ dùng một Chúa, đầu trang tiếp câu trang209.',
'Khôi phục cả câu Nôm bị OCR thành hai chữ rác; đủ gồm no mọi sự lành và vui thật.',
'Khôi phục câu Nôm bao giờ hợp làm một bị OCR bỏ, không dùng rác nhận dạng làm nguồn.',
'Khôi phục đầy đủ Nôm xin cứu lòng, tính mê nết xấu/xác thịt và đầy dẫy nhân đức; trước OCR thiếu gần hết câu.',
'Đủ ước ao sự khác, một muốn kính mến/đẹp lòng.',
'Đủ lòng sạch, mở nó, ngự vào viếng và xin nài; C6:1/viếng chưa chắc mã chữ, giữ □.',
'Bỏ dấu phẩy rác sau một; đủ phú quý vô cùng và trông cậy một Chúa.',
'Đủ viếng lòng và không còn ngăn ơn; C7:6/viếng chưa chắc mã chữ, giữ □.',
'Sửa nện/chịu lê→nên/chịu lễ; đủ dọn sốt sắng chiều tối/sớm mai. Cột8 có22 chữ.',
'Đủ giờ rước Mình Thánh, suy đi suy lại và Đấng vào lòng là ai.',
'Đủ Con Đức Chúa Trời hằng sống, uy nghi các tầng trời kinh khủng; Dù các tiếp Thiên Thần ở trang207, không gắn MISSING.']
specs=[dict(number=i,han=t,note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
specs[6]['viet']='Ớ Chúa phú quý vô cùng, tôi trông cậy một Chúa tôi.'
specs[8]['viet']='Ấy là những lời nên thầm thĩ cho được dọn mình sốt sắng chiều tối và sớm mai trước khi chịu lễ.'
for i in [5,7]:specs[i].update(label=None,source_ocr_unresolved=True)
append_page(208,columns,specs,column_counts=[24]*6+[19,22,24,24],contextual=['Repeated viếng C6:1/C7:6 held unresolved. 𦟐餒/gồm no literal image reading, contextual AI interpretation.'])
