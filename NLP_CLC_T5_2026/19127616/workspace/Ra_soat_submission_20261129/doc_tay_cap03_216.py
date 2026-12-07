from ghi_doc_tay import append_page
columns=[
'共些分時𱺵種慄逆共仍事論卒論苓德主𡗶爲烝本性德主',
'𡗶𢚸苓無窮創朗無窮極清極淨論卒每塘麻本事罪𱺵種毒',
'地最芯吧醜車憾忤時固理𱜢麻德主𡗶𠹾特實𱺵德主𡗶恄',
'罪羕氏朱年各役𠊚濫如㐌札𥪞讖傳𦒹吧𥪞讖傳買共各事',
'傷庫德主支秋㐌𠹾時調固没意朱特破絕事罪麻催固𡗉等',
'聖慄通太濫証浪𱒢平固沛𱺵事勤時德主𡗶共産𢚸底朱昆',
'𠊚慄夭跡吏𠹾𣩂𤾓𠦳𨁮朱特抵爲罪貳些犯恒𣈜',
'欺些㐌用台理畧尼朱特曉没拙事德主支秋篭蒙悶御𠓨𢚸',
'些底麻破散仍几逆共些吧逆共𠊚𱺵体𱜢時些共沛約泑迍',
'𥙩𠊚吧訴𪡔𢚸煒焵渴望歇飭吧仕忌恩𠊚𡬈咏些朱特於凭',
]
h=[columns[0][:18],columns[0][18:]+columns[1]+columns[2][:18],
columns[2][18:]+columns[3]+columns[4][:21],columns[4][21:]+columns[5]+columns[6],''.join(columns[7:])]
v=[
'cùng ta, phần thì là giống rất nghịch cùng những sự lọn tốt lọn lành Đức Chúa Trời.',
'Vì chưng, bản tính Đức Chúa Trời lòng lành vô cùng, sáng láng vô cùng, cực thanh cực tịnh lọn tốt mọi đàng, mà vốn sự tội là giống độc địa tối tăm và xấu xa gớm ghiếc thì có lẽ nào mà Đức Chúa Trời chịu được.',
'Thật là Đức Chúa Trời ghét tội dường ấy, cho nên các việc Người làm như đã chép trong Sấm Truyền Cũ và trong Sấm Truyền Mới cùng các sự thương khó Đức Chúa Giê-su đã chịu thì đều có một ý cho được phá tuyệt sự tội mà thôi.',
'Có nhiều Đấng Thánh rất thông thái làm chứng rằng: Ví bằng có phải là sự cần thì Đức Chúa Trời cũng sẵn lòng để cho Con Người rất yêu dấu lại chịu chết trăm ngàn lần cho được đền vì tội nhẹ ta phạm hằng ngày.',
'Khi ta đã dùng hai lẽ trước này cho được hiểu một chút sự Đức Chúa Giê-su trông mong muốn ngự vào lòng ta để mà phá tan những kẻ nghịch cùng ta và nghịch cùng Người là thể nào, thì ta cũng phải ước ao rước lấy Người và tỏ ra lòng sốt sắng khát vọng hết sức và sẽ cậy ơn Người xuống viếng ta cho được ở vững',
]
cs=[[1],[1,2,3],[3,4,5],[5,6,7],[8,9,10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False,
note='Đọc đối chiếu toàn ảnh216/117, sửa OCR và giữ đủ các vế. '+('Câu nối trang.' if i in (1,5) else '')) for i,t in enumerate(h,1)]
append_page(216,columns,specs,column_counts=[24]*6+[20,24,24,24])
