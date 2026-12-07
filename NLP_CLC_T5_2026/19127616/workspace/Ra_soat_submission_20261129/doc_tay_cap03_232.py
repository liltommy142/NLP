from ghi_doc_tay import append_page
columns=[
'𡗶𱺵包饒時欺𧡊𠊚些𫥨無法易唯德主𡗶強𥙩濫𤴬疸閉饒',
'麻罷爲智濕𢤞些推庄旦靈魂德主支秋敬勉德主𡗶吧約泑',
'朱天下敬勉𱺵垠𱜢時拱庄固理𱜢麻推朱透仍事𤴬疸𥪞靈',
'魂德主支秋欺𠹾𣩂蓮核拘捽𱺵垠𱜢女',
'丕吏罷爲主救世固𢚸傷夭歇每𠊚過倍庄𥙩理之計朱掣特',
'朱年欺𠊚𧡊罪磊濫朱類𠊚些沛離塊𠊚時𠊚𤴬疸慘切廩罷',
'爲恩德主𡗶𱺵如絏声灵𥾾几苓吏濫没貝𠊚格声灵麻几犯',
'罪重時𪡔如抔絏𠂎𠫾濫朱台邊離饒朱年靈魂德主支秋𥙩',
'事𠂎濫𤴬疸欣壳些𤴬疸欺差恰昌𥪞命倍分爲烝靈魂𱺵性',
'声灵吧重欣壳包饒時強別事𤴬疸欣壳閉饒雙離庄固事之',
]
h=[columns[0],columns[1]+columns[2]+columns[3],columns[4]+columns[5][:-1],columns[5][-1]+columns[6]+columns[7]+columns[8][:17],columns[8][17:]+columns[9][:18],columns[9][18:]]
v=[
'Trời là bao nhiêu thì khi thấy người ta ra vô phép dễ duôi Đức Chúa Trời càng lấy làm đau đớn bấy nhiêu.',
'Mà bởi vì trí thấp hèn ta suy chẳng đến, linh hồn Đức Chúa Giê-su kính mến Đức Chúa Trời và ước ao cho thiên hạ kính mến là ngần nào thì cũng chẳng có lẽ nào mà suy cho thấu những sự đau đớn trong linh hồn Đức Chúa Giê-su khi chịu chết trên cây Câu-rút là ngần nào nữa.',
'Vả lại, bởi vì Chúa Cứu Thế có lòng thương yêu hết mọi người quá bội, chẳng lấy lẽ gì kể cho xiết được, cho nên khi Người thấy tội lỗi làm cho loài người ta phải lìa khỏi Người thì Người đau đớn thảm thiết lắm.',
'Bởi vì ơn Đức Chúa Trời là như dây thiêng liêng buộc kẻ lành lại làm một với Người cách thiêng liêng, mà kẻ phạm tội trọng thì ra như bứt dây ấy đi làm cho hai bên lìa nhau, cho nên linh hồn Đức Chúa Giê-su lấy sự ấy làm đau đớn hơn xác ta đau đớn khi sái khớp xương trong mình bội phần.',
'Vì chưng, linh hồn là tính thiêng liêng và trọng hơn xác bao nhiêu, thì càng biết sự đau đớn hơn xác bấy nhiêu.',
'Song le, chẳng có sự gì',
]
cs=[[1],[2,3,4],[5,6],[6,7,8,9],[9,10],[10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False,note='Tự đọc đủ ảnh Nôm 232/Việt 101 cùng từng cột. Khôi phục câu Trời..., lìa, nối sái khớp xương trong mình bội phần; bỏ rác OCR và chỉ số chú thích (10) khỏi câu song song. Giữ phần chú thích để truy nguồn ở ảnh. Ba cờ 0 vì nội dung hai bản tương ứng; nhãn là phán đoán đọc ảnh AI. '+('Câu nối sang trang kế, chưa phải đơn vị độc lập hoàn chỉnh; cần ghép khi đã đọc trang 233.' if i==6 else '')) for i,t in enumerate(h,1)]
print([len(c) for c in columns])
append_page(232,columns,specs,column_counts=[24]*3+[16]+[24]*6)
