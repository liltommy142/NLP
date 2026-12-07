from ghi_doc_tay import append_page
columns=[
'氏吒慄仁苓恒産𢚸麻𠹾𥙩些濫丕油些𱺵几默病疾瘋𱺵几',
'眯跪𱺵几水腫𱺵几鬼暗油些苔仍罪磊𱺵事強醜車憾怖欣',
'女默𢚸時𠊚拱庄固岐庄另些没𠾕些濫仍事尼没𱺵沛咹𡅧',
'𤴬疸實爲㐌無法秩𢚸𠊚羕氏台𱺵沛恄各罪重𢤞蓮歇每事',
'恄吧𱺵恒沛於朱産麻蹺聖意𠊚係𱺵𠊚定料朱些格𱜢時沛',
'𠹚如丕即時𦊚𱺵欺些㐌濫吧事氏耒時沛篭忌凭傍𠊚仕赦',
'罪赦禍朱些共仕𣳮些朱塊每事汙穢吧仕扶護執飭朱些𢶢',
'把各几讎台汰',
'丕欺些㐌特安慰命爲汝德主支秋咍傷几固罪㐌咹𡅧呂吏',
'實段些旦𧵑盤𥚤分時沛𢜝悸分時沛信忌敬勉麻嘆咀浪碎']
h=[columns[0][:14],columns[0][14:]+columns[1]+columns[2][:19],columns[2][19:]+columns[3][:12],
columns[3][12:]+columns[4][:1],columns[4][1:]+columns[5][:5],columns[5][5:]+columns[6]+columns[7],columns[8]+columns[9]]
assert list(map(len,h))==[14,53,17,13,28,49,48]
cs=[[1],[1,2,3],[3,4],[4,5],[5,6],[6,7,8],[9,10]]
notes=['Xóa rác đầu trang, sẵn thay săn theo ảnh Việt; đủ nhân lành sẵn lòng chịu lấy ta, tiếp câu trang207.',
'Sửa dầy→đầy theo ảnh; đủ phong/đui què/thủy thủng/quỷ ám, tội lỗi và không chê/không lánh. Đòi 𠾕 theo nguồn.',
'Đủ Một là ăn năn đau đớn, vô phép mất lòng Người.',
'Đủ Hai là ghét các tội trọng hèn; giữ trọng hèn đúng bản Việt in.',
'Đủ Ba là sẵn theo Thánh ý và vâng tức thì; sẵn 産, vâng 𠹚 theo nguồn.',
'Sửa cầy→cậy, giữ tha va theo bản in; đủ Bốn là trông cậy, tha/rửa và phù hộ giúp sức chống trả. Rửa 𣳮, ô uế 汙穢 theo cấu tạo chữ nguồn.',
'Sửa tín cậy→tin cậy; giữ lở lại như bản in Việt. Đủ an ủi, đến gần bàn thờ, sợ hãi/tin cậy/kính mến; Tôi cuối trang tiếp chẳng đáng rước ở trang205.']
specs=[dict(number=i,han=t,note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
specs[0]['viet']='Ấy Cha rất nhân lành hằng sẵn lòng mà chịu lấy ta làm vậy.'
specs[1]['viet']='Dù ta là kẻ mắc bệnh tật phong, là kẻ đui què, là kẻ thủy thủng, là kẻ quỷ ám, dù ta đầy những tội lỗi là sự càng xấu xa gớm ghiếc hơn nữa mặc lòng, thì Người cũng chẳng có chê, chẳng lánh ta, một đòi ta làm những sự này.'
specs[5]['viet']='Bốn là khi ta đã làm ba sự ấy rồi thì phải trông cậy vững vàng Người sẽ tha tội tha va cho ta cùng sẽ rửa ta cho khỏi mọi sự ô uế và sẽ phù hộ giúp sức cho ta chống trả các kẻ thù thay thảy.'
specs[6]['viet']='Vậy khi ta đã được an ủi mình vì nhớ Đức Chúa Giê-su hay thương kẻ có tội đã ăn năn lở lại thật, đoạn ta đến gần bàn thờ phần thì phải sợ hãi, phần thì phải tin cậy kính mến mà than thở rằng: Tôi'
append_page(206,columns,specs,column_counts=[24]*7+[6,24,24],contextual=['Literal 眯跪/đui què and 呂吏/lở lại retained; contextual AI interpretation.'])
