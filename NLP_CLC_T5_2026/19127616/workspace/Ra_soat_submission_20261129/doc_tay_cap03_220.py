from ghi_doc_tay import append_page
columns=[
'另諸曾打賊欺賊唉群賒時奴誇命孟暴仕特陣雙離旦欺皮',
'𧡊栖賊連撑蹳吏麻遁即時仍几濫苔𢠯德主支秋㐌推吟㐌',
'嘵唅㐌夭憧各仁德主命麻旦欺及揲朱特扒𠳒仁德𠊚即時',
'奴惘仍事命㐌吟吏庄𥄩牢仍福德氏女氏𱺵事債逆𱺵羕𱜢',
'段次𠄼𨒒吧',
'𠰺𧗱法牟申命共泖聖德主支秋',
'自低𧗱畧些㐌指𦊚種𱤯械朱昆特打賊声灵吧㐌𪡔飭割義',
'格用仍𱤯械氏𱺵体𱜢悲除些群沛𠰺昆朱別法牟申命共泖',
'聖德主支秋固飭執昆朱特𢶢把仍几讎靈魂咍濫垠阻矯昆',
'𠫾塘仁德論苓𱺵体𱜢丕法慄聖尼𱺵法重吧固飭欣各法恪',
]
h=[columns[0]+columns[1][:11],columns[1][11:]+columns[2]+columns[3],''.join(columns[4:])]
v=[
'lính chưa từng đánh giặc, khi giặc hãy còn xa thì nó khoe mình mạnh bạo, sẽ được trận, song le đến khi vừa thấy mặt giặc liền tháo lui lại mà trốn tức thì.',
'Những kẻ làm đầy tớ Đức Chúa Giê-su đã suy ngắm, đã ngợi khen, đã yêu chuộng các nhân đức Chúa mình, mà đến khi gặp dịp cho được bắt chước nhân đức Người tức thì nó quên những sự mình đã ngắm lại, chẳng xem sao những phúc đức ấy nữa, ấy là sự trái nghịch là dường nào.',
'ĐOẠN THỨ NĂM MƯƠI BA\nDạy về phép mầu nhiệm Mình cùng Máu Thánh Đức Chúa Giê-su.\nTừ đây về trước ta đã chỉ bốn giống khí giới cho con được đánh giặc thiêng liêng và đã ra sức cắt nghĩa cách dùng những khí giới ấy là thể nào, bây giờ ta còn phải dạy con cho biết phép mầu nhiệm Mình cùng Máu Thánh Đức Chúa Giê-su có sức giúp con cho được chống trả những kẻ thù linh hồn hay làm ngăn trở kéo con đi đàng nhân đức lọn lành là thể nào. Vậy, phép rất thánh này là phép trọng và có sức hơn các phép khác,',
]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs,flags=[0,0,0],label=1,source_ocr_unresolved=False,
note='Đọc cả ảnh220/113; sửa OCR, phục hồi tiêu đề53 và phụ đề, bỏ số chú thích12 khỏi nội dung. '+('Cần tách riêng tiêu đề và câu thân bài.' if i==3 else '')) for i,t,cs in zip(range(1,4),h,[[1,2],[2,3,4],list(range(5,11))])]
append_page(220,columns,specs,column_counts=[24]*4+[5,13]+[24]*4)
