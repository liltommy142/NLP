from ghi_doc_tay import append_page
columns=[
'天神拱□𢜝氏𱺵等慄聖𱺵□慄創𱺵等慄清淨並共𠊚時各',
'類𪡔汿洩台汰氏𱺵主扲權生死罷悶救𥙩類𠊚些時㐌下命',
'𡬈年如種螻蟻𡬈坦𠹾天下嘲嗔共忍仍訂慄𢤞蹺意世間麻',
'輕易踐踏𠊚𡬈蹎耻把哳噹吒昂𩈘吧□釘𠓨拘捽吏沛推本',
'些𱺵空實麻罷罪磊些時些㐌𪡔𢤞下欣各𠊚卒𢤞共欣獾鴄',
'吧㐌當年碎佐魔鬼代代爲烝些庄仍𱺵庄別恩義主救世㐌',
'傷些閍分麻吏些㐌輕易𠊚過理朱旦耨踐踏泖聖𠊚㐌□𪡔',
'爲些共𱺵價𠊚㐌𤼸麻贖𥙩些女油些㐌忘恩背義体氏默𢚸',
'主慄仁慈恒據没墨傷天些買𠊚咩些旦咹没席貝𠊚𠊚庄仍',
'𱺵庄固禁些𠓨咹席極重氏麻吏裊些庄旦時𠊚哆罰些沛𣩂']
h=[columns[0]+columns[1][:6],columns[1][6:]+columns[2]+columns[3][:20],
columns[3][20:]+columns[4]+columns[5][:10],columns[5][10:]+columns[6]+columns[7][:13],
columns[7][13:]+columns[8][:12],columns[8][12:]+columns[9]]
assert list(map(len,h))==[30,62,38,51,23,36]
cs=[[1,2],[2,3,4],[4,5,6],[6,7,8],[8,9],[9,10]]
notes=['Sửa Thiên Thân/dơ dấy/thay thầy thành Thiên Thần/dơ dáy/thay thảy theo ảnh. C1:4/run và C1:12/gương chưa chắc mã chữ, giữ □.',
'Đủ sinh tử, hạ mình, sâu bọ (螻蟻), chịu nhạo cười và các hành động sỉ vả. Sửa ngang mất→ngang mặt; C4:16/đóng chưa xác định chắc, giữ □.',
'Đủ không thật, hèn hạ hơn, muông chim và tôi tá ma quỷ đời đời. Giữ 獾鴄 theo dạng nguồn/ngữ cảnh.',
'Sửa nổi→nỗi theo ảnh. Đủ vô ơn, khinh dễ, Máu Thánh đổ và giá chuộc; C7:23/đổ chưa chắc mã chữ, giữ □.',
'Đủ vong ơn bội nghĩa mặc lòng và nhân từ cứ một mực thương yêu mãi.',
'Đủ mời tiệc, không cấm và đe phạt phải chết. Kết câu, không kéo câu Ấy Cha của trang206 vào cùng.']
specs=[dict(number=i,han=t,note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
specs[0]['viet']='Thiên Thần cũng run sợ. Ấy là Đấng rất Thánh, là gương rất sáng, là Đấng rất thanh tịnh sánh cùng Người thì các loài ra dơ dáy thay thảy.'
specs[1]['viet']='Ấy là Chúa cầm quyền sinh tử, bởi muốn cứu lấy loài người ta thì đã hạ mình xuống nên như giống sâu bọ dưới đất, chịu thiên hạ nhạo cười cùng nhịn những đứa rất hèn theo ý thế gian mà khinh dễ giày đạp Người dưới chân, sỉ vả, diếc dóc, nhổ ngang mặt và đóng đinh vào Câu-rút.'
specs[3]['viet']='Vì chưng, ta chẳng những là chẳng biết ơn nghĩa Chúa Cứu Thế đã thương ta muôn phần, mà lại ta đã khinh dễ Người quá lẽ cho đến nỗi giày đạp Máu Thánh Người đã đổ ra vì ta cùng là giá Người đã dâng mà chuộc lấy ta nữa.'
for i in [0,1,3]:specs[i].update(label=None,source_ocr_unresolved=True)
append_page(207,columns,specs,column_counts=[24]*10,contextual=['Exact glyphs C1:4,12; C4:16; C7:23 held unresolved. Literal source readings retained elsewhere, not independent gold.'])
