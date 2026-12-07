from ghi_doc_tay import append_page
columns=[
'特陣奇体共命些女幾歇沛决志於朱孟暴撑把種逆讎咍濫',
'極𢚸些欣吧篭忌体𱜢共特奴麻催爲烝裊些𪡔飭濫仍役些',
'沛濫朱年時遲急德主𡗶仕救執朱些特陣庄差',
'段次𠄼𨒒𠄼',
'□沛濫体𱜢朱特迍命𠹾禮麻生𪡔𢚸敬勉德主𡗶',
'𱒢平些悶油恩法命聖德主支秋朱特逐𢚸敬勉德主𡗶時些',
'沛汝德主𡗶㐌傷夭些体𱜢丕自歆畧𣈜𠹾禮沛扲智吏麻推',
'浪主郎重吧法則無窮庄仍𱺵㐌生𪡔些種性𠊚共㐌差昆没',
'𠊚𡬈世𠹾𤾓𠦳事傷庫吧𨒒吧𢆥吧𠹾𣩂蓮械拘捽格慄𤴬疸',
'共𢜠虎朱特抵罪些麻吏㐌底昆𠊚𥪞法慄聖尼濫貼餒靈魂',
]
h=[columns[0][:8],columns[0][8:]+columns[1][:14],columns[1][14:]+columns[2],''.join(columns[3:])]
v=[
'được trận cả thể cùng mình ta nữa.',
'Sau hết, phải quyết trí ở cho mạnh bạo, chống trả giống nghịch thù hay làm cực lòng ta hơn và trông cậy thể nào cũng được nó mà thôi.',
'Vì chưng, nếu ta ra sức làm những việc ta phải làm cho nên, thì chày kíp Đức Chúa Trời sẽ cứu giúp cho ta được trận chẳng sai.',
'ĐOẠN THỨ NĂM MƯƠI LĂM\nDạy phải làm thể nào cho được dọn mình chịu lễ mà sinh ra lòng kính mến Đức Chúa Trời.\nVí bằng ta muốn nhờ ơn phép Mình Thánh Đức Chúa Giê-su cho được giục lòng kính mến Đức Chúa Trời, thì ta phải nhớ Đức Chúa Trời đã thương yêu ta thể nào. Vậy, từ hôm trước ngày chịu lễ, phải cầm trí lại mà suy rằng: Chúa sang trọng và phép tắc vô cùng, chẳng những là đã sinh ra ta giống tính Người, cùng đã sai Con một Người xuống thế chịu trăm nghìn sự thương khó ba mươi ba năm, và chịu chết trên cây Câu-rút cách rất đau đớn cùng xấu hổ cho được đền tội ta, mà lại đã để Con Người trong phép rất thánh này làm của nuôi linh hồn',
]
cs=[[1],[1,2],[2,3],list(range(4,11))]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],
    label=None if '□' in t else 1,source_ocr_unresolved='□' in t,
    note='Đối chiếu toàn ảnh213/120. '+('Phục hồi tiêu đề55 và phụ đề bị OCR thành rác; chữ dạy chưa chốt mã. Cần tách tiêu đề và câu thân bài sau khi áp dụng.' if i==4 else 'Sửa chữ và giữ câu nối trang theo ảnh.')) for i,t in enumerate(h,1)]
append_page(213,columns,specs,column_counts=[24,24,19,5,20,24,24,24,24,24])
