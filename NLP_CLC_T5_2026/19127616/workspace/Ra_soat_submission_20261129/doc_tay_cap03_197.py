from ghi_doc_tay import append_page
columns=[
'憧事代尼',
'次一𧗱事合濫没共德主支秋時沛別德主支秋群𤯩於世間',
'時𠊚庄仍𤼸命共每役𠊚濫朱德主吒連麻吏拱𤼸歇每𠊚吧',
'每役苓𠊚些濫女爲丕沛𤼸仍貼禮些合濫没共貼禮𠊚㐌𤼸',
'初底貼禮些特汲貼禮𠊚朱當𢗼𢚸德主𡗶',
'次台𧗱事𢴑補世間畧欺些𤼸命濫貼祭禮德主𡗶時沛㑏矯',
'些群性變物之庄平欺𧡊𢚸些諸特洒歇每事𢤞下時沛求嗔',
'德主𡗶破𢴑仍縷𦇒咍埂阻些矯特衝𢚸麻𤼸律命些朱𠊚氏',
'𱺵没調慄固係爲烝係𠊚𱜢濫碎世間麻算𤼸命朱德主𡗶時',
'𪡔如悶𤼸貼命㐌扲朱几恪庄沛實貼命女渚時几𤼸命格勢']
h=[columns[0],columns[1]+columns[2]+columns[3][:7],columns[3][7:]+columns[4],
columns[5]+columns[6][:7],columns[6][7:]+columns[7][:23],columns[7][23:]+columns[8][:6],
columns[8][6:]+columns[9][:18],columns[9][18:]]
assert list(map(len,h))==[4,55,34,31,40,7,36,6]
cs=[[1],[2,3,4],[4,5],[6,7],[7,8],[8,9],[9,10],[10]]
notes=['Xóa dấu rác và số trang trước chuộng sự đời này; cột1 chỉ4 chữ, tiếp câu trang198.',
'Đủ Thứ nhất, Đức Chúa Giê-su còn sống, dâng mình/mọi người/mọi việc lành. Giữ liên trong bản Việt in, không tự hiện đại hóa.',
'Đủ hợp của lễ ta với của lễ Người và nhờ cho đáng đẹp lòng. Cột5 có17 chữ; loại vết nhiễu máy lầm chữ ở phần trắng.',
'Sửa kềo→kẻo, gì theo ảnh Việt; đủ Thứ hai và điều kiện giữ kẻo còn dính bén vật gì.',
'Sửa lòi tói→lõi tói theo ảnh; giữ xóng lòng như bản Việt in. Đủ phá dứt/ngăn trở/dâng lót mình; chữ Nôm in 縷𦇒, âm theo ngữ cảnh.',
'Đủ Ấy là một điều rất có hệ, không bỏ câu ngắn.',
'Bỏ dấu nháy rác trước dâng; đủ làm tôi thế gian, toan dâng của đã cầm và không còn thật của mình.',
'Sửa kể→kẻ theo ảnh Việt; Chớ thì kẻ dâng mình cách thế tiếp làm vậy ở trang196. Không gắn MISSING do qua trang.']
specs=[dict(number=i,han=t,note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
specs[0]['viet']='chuộng sự đời này.'
specs[3]['viet']='Thứ hai, về sự dứt bỏ thế gian trước khi ta dâng mình làm của tế lễ Đức Chúa Trời thì phải giữ kẻo ta còn dính bén vật gì chăng.'
specs[4]['viet']='Bằng khi thấy lòng ta chưa được sạch hết mọi sự hèn hạ thì phải cầu xin Đức Chúa Trời phá dứt những lõi tói hay ngăn trở ta kẻo được xóng lòng mà dâng lót mình ta cho Người.'
specs[6]['viet']='Vì chưng, hễ người nào làm tôi thế gian mà toan dâng mình cho Đức Chúa Trời thì ra như muốn dâng của mình đã cầm cho kẻ khác chẳng phải thật của mình nữa.'
specs[7]['viet']='Chớ thì kẻ dâng mình cách thế'
append_page(197,columns,specs,column_counts=[4,24,24,24,17,24,24,24,24,24],contextual=['Literal 縷𦇒 and Vietnamese xóng preserved; contextual interpretation, not independent gold.'])
