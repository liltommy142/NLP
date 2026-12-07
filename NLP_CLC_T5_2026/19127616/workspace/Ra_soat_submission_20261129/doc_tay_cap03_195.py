from ghi_doc_tay import append_page
columns=[
'𣩂段油代尼油代代碎拱𠹚如丕否平些嘆咀𧵑𡗉𠳒朱□實',
'麻欺及事困庫群據没𢚸体氏時庄塊包𱢤些仕立功慄重𱺵',
'事珠寶欣每貼改𡬈坦尼台汰吏德主𡗶仕年分盈些吧些仕',
'年分盈德主𡗶爲烝几𱜢補命𠫾吧輕岐每事世間朱特𤯩爲',
'没德主𡗶時德主𡗶拱仕付律命𠊚朱几氏氏𱺵没理慄孟朱',
'特陣共几讎些罷爲欺些𤼸命朱德主𡗶濫丕時些援𥙩𠊚羕',
'氏朱年律命些属𧗱𠊚吧律命𠊚属𧗱些祝氏几讎𱜢群固飭',
'濫害些特女',
'些吏添没台𠳒割義事氏朱訴詳欣丕欺𱜢些悶𤼸事咹齋事',
'求願咍𱺵事忍辱咍𱺵役苓恪朱德主𡗶時畧歇些沛汝初德']
h=[columns[0][:13],columns[0][13:]+columns[1]+columns[2]+columns[3][:7],
columns[3][7:]+columns[4][:17],columns[4][17:]+columns[5]+columns[6]+columns[7],columns[8][:14],columns[8][14:]+columns[9]]
assert list(map(len,h))==[13,66,34,60,14,34]
cs=[[1],[1,2,3,4],[4,5],[5,6,7,8],[9],[9,10]]
notes=['Bỏ số trang gán vào câu; đủ chết đoạn, dù đời này/dù đời đời, tôi cũng vâng như vậy. Tiếp câu trang196.',
'Đủ điều kiện than thở ngay thật, cứ một lòng, lập công, châu báu và phần riêng của nhau. Cột1 vị trí23/ngay chưa xác định chắc mã chữ: giữ □ và chưa chốt nguồn.',
'Đủ bỏ mình, khinh chê thế gian, sống vì một Đức Chúa Trời và phó lót mình Người. Giữ cách viết phó lót của ảnh Việt.',
'Sửa Ây thành Ấy. Đủ lý lẽ trận cùng kẻ thù, vịn lấy Người, thuộc về nhau và không còn sức làm hại. Cột8 chỉ có5 chữ, không đưa chấm/vết in vào câu.',
'Đủ một hai lời cắt nghĩa cho tỏ tường; hai in 台, giữ dạng nguồn.',
'Đủ ăn chay, cầu nguyện, nhịn nhục và việc lành khác; cuối Đức tiếp Chúa Giê-su ở trang194. Không gắn MISSING vì ranh giới trang.']
specs=[dict(number=i,han=t,note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
specs[1].update(label=None,source_ocr_unresolved=True)
specs[3]['viet']='Ấy là một lẽ rất mạnh cho được trận cùng kẻ thù ta bởi vì khi ta dâng mình cho Đức Chúa Trời làm vậy, thì ta vịn lấy Người dường ấy, cho nên lót mình ta thuộc về Người và lót mình Người thuộc về ta, chốc ấy kẻ thù nào còn có sức làm hại ta được nữa.'
append_page(195,columns,specs,column_counts=[24]*7+[5,24,24],contextual=['C1:23/ngay exact glyph held unresolved. Contextual 台/hai and phó lót kept literally.'])
