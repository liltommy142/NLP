from ghi_doc_tay import append_page
columns=[
'信實𠊚用每格朱特𠴗𢚸些招勉𠊚吧輕岐每事代尼共補命',
'些𱺵物慄𢤞女些拱沛𤼸命濫貼祭禮𠊚底自尼𧗱𢖖每事属',
'𧗱些油智汝智曉意悶油五官調只没事敬勉吧𢗼𢚸𠊚麻催',
'段些仕推浪裊庄固恩𠊚扶護時庄固理𱜢麻些特迍命連𠊚',
'朱稱當爲丕沛𨷑𢚸些𪡔朱𠊚吧𥙩仍𠳒煒勉麻呌嗔𠊚御𠓨',
'𢚸些如体尼浪',
'𥚄主碎𱺵貼咹蓮𡗶包除碎特𤼸律命碎朱主碎包除碎特煒',
'勉主碎如主碎煒焵傷天碎𥚄主無始無終咍傷無窮唹餅恒',
'𤯩包除碎特𤯩爲没主碎唹蠻那蓮𡗶𱺵事𤯩碎𱺵福清閒代',
'代唹主富貴無窮碎篭忌没主碎主碎仕咏𢚸碎麻庄群事之']
h=[columns[0]+columns[1][:6],columns[1][6:]+columns[2],columns[3]+columns[4][:3],
columns[4][3:]+columns[5]+columns[6]+columns[7][:11],columns[7][11:21],
columns[7][21:]+columns[8][:10],columns[8][10:]+columns[9][:1],columns[9][1:13],columns[9][13:]]
assert list(map(len,h))==[30,42,27,62,10,13,15,12,11]
v=[
'tin thật Người dùng mọi cách cho được dỗ lòng ta trìu mến Người và khinh chê mọi sự đời này cùng bỏ mình ta là vật rất hèn nữa.',
'Ta cũng phải dâng mình làm của tế lễ Người để từ này về sau mọi sự thuộc về ta, dù trí nhớ, trí hiểu, ý muốn, dù ngũ quan đều chỉ một sự kính mến và đẹp lòng Người mà thôi.',
'Đoạn ta sẽ suy rằng, nếu chẳng có ơn Người phù hộ thì chẳng có lẽ nào mà ta được dọn mình rước Người cho xứng đáng.',
'Vì vậy, phải mở lòng ta ra cho Người và lấy những lời sốt mến mà kêu xin Người ngự vào lòng ta như thể này rằng: Lạy Chúa tôi là của ăn trên trời, bao giờ tôi được dâng lót mình tôi cho Chúa tôi, bao giờ tôi được sốt mến Chúa tôi như Chúa tôi sốt sắng thương yêu tôi.',
'Lạy Chúa vô thủy vô chung hay thương vô cùng.',
'Ớ bánh hằng sống, bao giờ tôi được sống vì một Chúa tôi.',
'Ớ man-na trên trời là sự sống tôi, là phúc thanh nhàn đời đời.',
'Ớ Chúa phú quý vô cùng, tôi trông cậy một Chúa tôi.',
'Chúa tôi sẽ viếng lòng tôi mà chẳng còn sự gì']
cs=[[1,2],[2,3],[4,5],[5,6,7,8],[8],[8,9],[9,10],[10],[10]]
specs=[dict(number=i,han=t,viet=v[i-1],note='Đối chiếu toàn cặp trang209/124, sửa chữ và ranh giới theo ảnh; loại rác OCR, giữ đủ các vế. '+('Bỏ số13 là dấu chú thích, không phải chữ man-na.' if i==7 else '')+('Câu tiếp ngăn ơn ở trang208.' if i==9 else ''),columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
append_page(209,columns,specs,column_counts=[24]*5+[6]+[24]*4,contextual=['Literal 蠻那/man-na, 咏/viếng retained. Footnote marker13 excluded, no independent gold.'])
