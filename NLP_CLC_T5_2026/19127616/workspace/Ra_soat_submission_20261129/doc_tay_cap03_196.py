from ghi_doc_tay import append_page
columns=[
'濫丕庄沛𱺵几嘲嗔德主𡗶𠱋罷帝朱年油固𡗉各些㐌𤼸命',
'濫貼祭禮德主𡗶体氏雙離些庄仍𱺵庄添福德之麻吏恒林',
'磊共犯𡗉罪連買實油些諸𢴑歇𢚸天事世間時拱年𤼸命朱',
'德主𡗶麻祝氏些沛固意嗔𠊚頒恩朱些岐補每事代尼吏特',
'濫碎佐𠊚朱論庄群默買調之女恒些沛篭蒙共能求願朱特',
'從容濫丕唉𤼸命朱全院渚袩卒意盈命油每事苓𡬈坦油福',
'清閒連𡗶時些渚想旦唉悶没事蹺聖意德主𡗶麻催𠊚定料',
'体𱜢時些傖頭共眇相吏麻𠹚據体氏仃惜事之仃汝旦物𱜢',
'唉咀嘆共𠊚浪𥚄主碎𱺵等㐌孕年碎尼每事属𧗱碎時嗔𤼸',
'朱主碎碎付律意盈碎默聖意主碎主碎悶体𱜢油𤯩油𣩂油']
h=[columns[0][:12],columns[0][12:]+columns[1]+columns[2][:8],columns[2][8:]+columns[3]+columns[4][:13],
columns[4][13:]+columns[5][:4],columns[5][4:16],columns[5][16:]+columns[6][:20],
columns[6][20:]+columns[7],columns[8]+columns[9][:3],columns[9][3:14],columns[9][14:]]
assert list(map(len,h))==[12,44,53,15,12,28,28,27,11,10]
cs=[[1],[1,2,3],[3,4,5],[5,6],[6],[6,7],[7,8],[9,10],[10],[10]]
notes=['Bỏ dòng rác OCR đầu trang; đủ câu nhạo cười Đức Chúa Trời ru, tiếp câu trang197.',
'Đủ dâng mình làm của tế lễ, không thêm phúc đức, lầm lỗi và phạm tội liên mãi.',
'Đủ chưa dứt lòng yêu thế gian, xin ban ơn chê bỏ, làm tôi tá và không còn mắc mớ. Dứt 𢴑, tôi tá 碎佐 theo ảnh.',
'Hằng ta phải trông mong và năng cầu nguyện; thong dong 從容 theo ảnh, không giữ gợi ý sai của máy.',
'Đủ dâng mình cho toàn vẹn và chớ xem sao ý riêng mình. Giữ 院/vẹn, 卒/sao theo dạng in và ngữ cảnh.',
'Đủ sự lành dưới đất và phúc thanh nhàn trên trời, chỉ muốn theo Thánh ý; không rút mất một vế.',
'Đủ cúi đầu, nhắm mắt, vâng cứ, đừng tiếc sự gì và đừng nhớ vật nào. Nôm in 傖頭/眇相, giữ dạng nguồn.',
'Đủ lời than thở, Lạy Chúa tôi, dựng nên tôi, mọi sự thuộc về tôi và xin dâng. Giữ 孕/dựng theo ảnh.',
'Bỏ dấu hai chấm rác OCR giữa ý và Chúa tôi; đủ phó lót ý riêng tôi mặc Thánh ý.',
'Đủ dù sống/dù chết/dù, tiếp chết đoạn ở trang195. Không gắn MISSING do câu qua trang; loại số trang và nhà in.']
specs=[dict(number=i,han=t,note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
specs[0]['viet']='làm vậy chẳng phải là kẻ nhạo cười Đức Chúa Trời ru.'
specs[8]['viet']='Tôi phó lót ý riêng tôi mặc Thánh ý Chúa tôi.'
append_page(196,columns,specs,column_counts=[24]*10,contextual=['Literal 全院, 卒, 傖頭/眇相 and 孕 interpreted contextually; source glyphs preserved, not independent gold.'])
