from ghi_doc_tay import append_page
columns=[
'世間安慰昆氏𱺵事嚉詐無益昆渚𦖑濫之丕事困極昆當𠹾',
'時庄年朱埃別唉訴事氏𪡔朱等𩲡朔靈魂麻催拱渚篭𠊚仕',
'安慰𥪞干𢗼𢞂氏没沛忌𠊚執昆朱特𠹾庫平𢚸蹺聖意德主',
'𡗶朱論油欺昆𠹾禮欺求願咍𱺵欺濫役苓恪時拱庄年悶約',
'泑朱德主支秋捲昆𡬈塊拘捽氏没沛固意嗔𠊚頒飭孟朱昆',
'特於凭傍扒斫𠊚麻𠹾𣩂蓮氏朱創名𠊚欣麻渚或𱺵欺氏智',
'坤昆𪡔貝𦇒過朱年庄願吟特如昆㐌滑每𣈜祝氏拱沛據濫',
'隨飭命否平庄用智坤麻推理怒理箕特時唉逐𢚸昆煒焵麻',
'補吏吧除拱沛添事讀經欺時安慰命欺時嘆咀共德主支秋',
'裊昆固據如体氏時仕特𡗉益重凜吧靈魂仕𧡊簡扒每事𤴬']
h=[columns[0][:18],columns[0][18:]+columns[1][:19],columns[1][19:]+columns[2]+columns[3][:3],
columns[3][3:]+columns[4]+columns[5][:19],columns[5][19:]+columns[6]+columns[7][:3],
columns[7][3:]+columns[8][:2],columns[8][2:],columns[9]]
assert list(map(len,h))==[18,25,32,64,32,23,22,24]
cs=[[1],[1,2],[2,3,4],[4,5,6],[6,7,8],[8,9],[9],[10]]
notes=[
'Đủ lời thế gian an ủi, dối trá vô ích; đầu trang tiếp câu trước, không gắn thiếu vì ranh giới trang.',
'Sửa linh hôn thành linh hồn theo ảnh Việt. Coi sóc in 𩲡朔: trái 示 phải 鬼 và 屰月; đối chiếu riêng ảnh cột2 với bảng cấu tạo chữ.',
'Đủ cậy người giúp, chịu khó bằng lòng và theo Thánh ý Đức Chúa Trời cho lọn.',
'Giữ đủ điều kiện khi chịu lễ/cầu nguyện/làm việc lành, và lời xin sức mạnh bắt chước Người. Xin in 嗔; xuống 𡬈; Câu-rút 拘捽. Không rút bỏ vế sau.',
'Bối rối 貝𦇒, nguyện ngắm 願吟, quen 滑, chốc 祝 theo hình chữ và ngữ cảnh. Giữ cả điều kiện và lời cứ làm tùy sức mình.',
'Sửa Ví băng thành Ví bằng theo ảnh. Đủ suy lẽ nọ/lẽ kia và giục lòng sốt sắng mà bù lại.',
'Đủ thêm đọc kinh, khi an ủi mình, khi than thở cùng Đức Chúa Giê-su.',
'Câu cuối kết ở đau 𤴬 (疒力), tiếp đớn bội phần ở trang188; không gắn MISSING do sang trang.']
specs=[dict(number=i,han=t,note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
specs[1]['viet']='Vậy sự khốn cực con đang chịu thì chẳng nên cho ai biết, hãy tỏ sự ấy ra cho đấng coi sóc linh hồn mà thôi.'
specs[5]['viet']='Ví bằng chẳng dùng trí khôn mà suy lẽ nọ, lẽ kia được, thì hãy giục lòng con sốt sắng mà bù lại.'
append_page(189,columns,specs,column_counts=[24]*10,contextual=['Literal source forms retained; AI contextual reading, not independent expert gold.'])
