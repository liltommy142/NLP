from ghi_doc_tay import append_page
columns=[
'祝𠂎庄仍𱺵昆沛推仍事𤴬疸皮外壳𠊚㐌沛𠹾麻吏拱沛推',
'仍事𠊚㐌應𠹾皮𥪞靈魂時強過欣每塘裊麻昆㐌別傷德主',
'支秋𧗱分壳方之欺推旦仍事困庫𠊚𠹾𥪞靈魂時固理𱜢麻',
'𢚸昆庄慘切𤴬疸如沛劍色收戈𢚸丕吶爲烝靈魂德主支秋',
'欺群於世間時恒𫀅𧡊本性德主𡗶訴詳如悲除𠊚𫀅𧡊於蓮',
'𡗶丕靈魂德主支秋㐌別訴德主𡗶𱺵等當敬重𱺵羕𱜢麻罷',
'爲靈魂𠊚敬勉德主𡗶無窮時拱約泑朱泣每𠊚每類敬勉德',
'主𡗶歇𢚸歇飭女丕欺靈魂德主支秋𫀅𧡊閍萬罪磊憾𢙕𥪞',
'奇吧世間尼㐌𪡔無法輕易德主𡗶格怪𢤫時靈魂𠊚傷惜過',
'飭廩爲烝靈魂𠊚強敬勉強約泑朱天下敬勉共濫碎佐德主',
]
h=[columns[0]+columns[1][:16],columns[1][16:]+columns[2]+columns[3][:16],columns[3][16:]+columns[4]+columns[5][:1],columns[5][1:]+columns[6]+columns[7][:7],columns[7][7:]+columns[8]+columns[9][:2],columns[9][2:]]
v=[
'chốc ấy chẳng những là con phải suy những sự đau đớn bề ngoài xác Người đã phải chịu, mà lại cũng phải suy những sự Người đã ưng chịu bề trong linh hồn thì càng quá hơn mọi đàng.',
'Nếu mà con đã biết thương Đức Chúa Giê-su về phần xác, phương chi khi suy đến những sự khốn khó Người chịu trong linh hồn thì có lẽ nào mà lòng con chẳng thảm thiết đau đớn như phải gươm sắc thâu qua lòng vậy ru.',
'Vì chưng, linh hồn Đức Chúa Giê-su khi còn ở thế gian thì hằng xem thấy bản tính Đức Chúa Trời tỏ tường như bây giờ Người xem thấy ở trên trời.',
'Vậy, linh hồn Đức Chúa Giê-su đã biết tỏ Đức Chúa Trời là Đấng đáng kính trọng là dường nào mà bởi vì linh hồn Người kính mến Đức Chúa Trời vô cùng thì cũng ước ao cho khắp mọi người, mọi loài kính mến Đức Chúa Trời hết lòng hết sức nữa.',
'Vậy khi linh hồn Đức Chúa Giê-su xem thấy muôn vàn tội lỗi gớm ghiếc trong cả và thế gian này đã ra vô phép khinh dễ Đức Chúa Trời cách quái gở thì linh hồn Người thương tiếc quá sức lắm.',
'Vì chưng, linh hồn Người càng kính mến càng ước ao cho thiên hạ kính mến cùng làm tôi tá Đức Chúa',
]
cs=[[1,2],[2,3,4],[4,5,6],[6,7,8],[8,9,10],[10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False,note='Tự đọc cả trang Nôm 233/Việt 100; đọc phóng cột 7–10, so font 憾/𢙕/𢤫/閍/泣 theo hình nguồn. Sửa linh hôn/tổ và rác OCR; hai vế tương ứng đủ. '+('Đầu câu tiếp từ Song le chẳng có sự gì ở trang 232, cần ghép khi xuất đơn vị hoàn chỉnh.' if i==1 else 'Tiếp sang trang 234, cần ghép theo câu khi xuất.' if i==6 else '')) for i,t in enumerate(h,1)]
print([len(c) for c in columns])
append_page(233,columns,specs,column_counts=[24]*10,evidence_files=['cap03_233_font.png'])
