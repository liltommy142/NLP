from ghi_doc_tay import append_page
columns=[
'庄當連主碎𠓨𢚸碎爲碎㐌犯𡗉罪極重麻碎填諸特稱當𥚄',
'主碎實碎庄當連𥙩主碎爲𢚸碎群性變事𢤞世間諸特敬勉',
'主碎朱歇飭諸濫碎佐主碎朱論𥚄主碎嗔主碎渚悁𢚸苓主',
'碎咍傷無窮嗔唉汝𠳒主碎㐌判許嗔唉濫朱碎特信忌敬勉',
'吧當連𥙩主碎',
'欺㐌𠹾禮段即時沛扲智吏朱甲日共□閍𢚸吏渚想事之没',
'𢗼役朝直德主支秋麻嘆咀共𠊚仍𠳒𢖖尼咍𱺵𠳒恪如丕浪',
'𥚄主奇於蓮𡗶埃濫朱主碎旦共碎𱺵物𢤞下困難吧最芯少',
'寸每塘麻𠊚仕判浪罷吒慄傷天昆時吒𡬈□昆体尼祝氏些',
'吏𠳐浪𥚄主碎主碎咍傷天無窮主碎𠾕碎濫仍役之𠊚判浪']
h=[columns[0][:23],columns[0][23:]+columns[1]+columns[2][:13],columns[2][13:]+columns[3][:5],
columns[3][5:]+columns[4],columns[5]+columns[6]+columns[7]+columns[8][:21],columns[8][21:]+columns[9]]
assert list(map(len,h))==[23,38,16,25,93,27]
notes=['Đủ chẳng đáng rước, phạm nhiều tội cực trọng và đền chưa xứng đáng; tiếp câu trang206.',
'Đủ dính bén hèn thế gian, chưa kính mến hết sức và chưa làm tôi tá; không bỏ hai vế chưa.',
'Đủ xin đừng quên lòng lành thương vô cùng.',
'Đủ nhớ lời phán hứa, tin cậy/kính mến và đáng rước lấy. Cột5 chỉ6 chữ.',
'Sửa Eạy→Lạy theo ảnh Việt. Đủ cầm trí, đóng cửa lòng, chầu chực, khốn nạn/tối tăm/thiếu thốn và lời xuống viếng. C6:16/đóng và C9:18/viếng chưa xác định chắc mã chữ: giữ □, chưa chốt nguồn.',
'Đủ Chốc ấy, lời thưa hay thương yêu vô cùng, đòi làm những việc gì và Người phán rằng; tiếp câu trang204. Đòi 𠾕 theo cấu tạo 口隊.']
cs=[[1],[1,2,3],[3,4],[4,5],[6,7,8,9],[9,10]]
specs=[dict(number=i,han=t,note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
specs[4]['viet']='Khi đã chịu lễ đoạn, tức thì phải cầm trí lại cho nhiệm nhặt, cùng đóng cửa lòng lại chớ tưởng sự gì, một lo việc chầu chực Đức Chúa Giê-su mà than thở cùng Người những lời sau này hay là lời khác như vậy rằng: Lạy Chúa Cả ở trên trời, ai làm cho Chúa tôi đến cùng tôi là vật hèn hạ khốn nạn và tối tăm thiếu thốn mọi đàng, mà Người sẽ phán rằng: Bởi Cha rất thương yêu con thì Cha xuống viếng con thể này.'
specs[4].update(label=None,source_ocr_unresolved=True)
append_page(205,columns,specs,column_counts=[24]*4+[6]+[24]*5,contextual=['C6:16 and C9:18 held unresolved; 𠾕/đòi direct source structure, no independent gold.'])
