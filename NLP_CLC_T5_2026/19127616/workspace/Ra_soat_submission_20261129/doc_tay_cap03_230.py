from ghi_doc_tay import append_page
columns=[
'𥪞𢚸德主支秋拱㐌𠹾困極爲閉鏡事𠳒欣正几㐌沛仍事庫',
'𠳒倍分爲烝𠊚𱺵吒慄仁慄苓㐌別仍事艱難困庫昆丐命沛',
'𠹾油□油□𧗱分靈魂共𧗱分壳油事𢤞𨳒如欺沛没丐荄咍',
'𱺵□頭没𥙩時𠊚拱庄固濫清特麻庄𤴬疸傷恤平欺德媄㐌',
'沛𠹾困庫時𢚸德主支秋㐌傷𠊚𱺵羕𱜢唉計特朱掣爲烝包',
'鏡事𤴬疸事醜虎德主支秋㐌𠹾時德媄拱𠹾閉鏡事𠳒爲𠊚',
'合没意没𢚸共昆油麻仍事𤴬疸德媄𠹾𱒢庄平事𤴬疸德主',
'支秋默𢚸雙離拱𱺵事過智些推庄旦罷帝朱年德主支秋強',
'添𤴬疸吧靈魂𠊚強沛仍□漊欣女固没聖箕據理𠳒共𥙩𢚸',
'𣦍寔麻吶浪𠊚𧡊𢚸德主支秋欺沛𠹾難時㐌年如没種地獄',
]
h=[columns[0]+columns[1][:3],columns[1][3:]+columns[2]+columns[3][:19],columns[3][19:]+columns[4][:21],columns[4][21:]+columns[5]+columns[6][:7],columns[6][7:]+columns[7][:15],columns[7][15:]+columns[8][:14],columns[8][14:]+columns[9]]
cs=[[1,2],[2,3,4],[4,5],[5,6,7],[7,8],[8,9],[9,10]]
specs=[]
for i,t in enumerate(h,1):
 un='□' in t
 specs.append(dict(number=i,han=t,columns=cs[i-1],flags=[0,0,0],label=None if un else 1,source_ocr_unresolved=un,note='Đã tự đọc cả ảnh Nôm 230/Việt 103 và đủ 10 cột tách. Khôi phục chữ nguồn thay chuỗi OCR lặp/sai, đối chiếu đầy đủ nội dung hai vế. '+('Còn chữ nguồn ghi □ cần đọc lại, chưa chốt OCR/nhãn.' if un else 'Nội dung hai vế tương ứng, không thấy thiếu/thừa/mất toàn vế.')))
print([len(c) for c in columns])
append_page(230,columns,specs,column_counts=[24]*10)
