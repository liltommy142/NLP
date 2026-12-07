from ghi_doc_tay import append_page
columns=[
'吒庄𠾕昆濫事之恪没𠾕昆沛感勉吒吒只悶朱𢚸昆焒連爲',
'没焒敬勉麻催氏焒尼咍破仍焒迷沈壳䏦吧咍焠𢚸昆朱年',
'貼禮馨故畧𩈘吒本吒恒篭事氏連吧悲除拱約泑如丕吒㐌',
'悶於歇𢚸共昆時昆拱沛於歇𢚸共吒雙離裊昆庄𠹚意吒没',
'據意盈昆於𢶻從蹺性壳䏦迷事郎重世間乙𱺵庄特𠹾恩吒',
'兜丕昆唉汝吒固没意悶朱昆恄補命朱特招勉吒吧𤼸𢚸昆',
'合吏共𢚸吒㐌沛𨷑𪡔蓮拘捽爲昆昆㐌別吒𱺵埃麻㐌𧡊吒',
'罷𢚸天昆過倍朱年吒拱庄泥結義共昆羕平昆𱺵伴友吒丕',
'欺吒付律命朱昆時吒只𠾕律命昆麻昆固𤼸命朱吒濫丕時',
'吒平𢚸昆唉尋没命吒唉汝旦没命吒唉𦖑唉袩没命吒油欺']
h=[columns[0][:15],columns[0][15:]+columns[1][:6],columns[1][6:]+columns[2][:7],columns[2][7:22],
columns[2][22:]+columns[3][:15],columns[3][15:]+columns[4]+columns[5][:1],columns[5][1:]+columns[6][:15],
columns[6][15:]+columns[7][:13],columns[7][13:],columns[8]+columns[9][:3],columns[9][3:]]
assert list(map(len,h))==[15,15,25,15,17,34,38,22,11,27,21]
cs=[[1],[1,2],[2,3],[3],[3,4],[4,5,6],[6,7],[7,8],[8],[9,10],[10]]
notes=['Đủ không đòi sự khác, một đòi cảm mến; đòi 𠾕 (口隊) theo nguồn, không dùng chữ gần hình OCR.',
'Đủ lòng cháy lên vì một lửa kính mến.',
'Đủ phá lửa mê đắm xác thịt, đốt lòng và của lễ thơm tho trước mặt; lửa焒/đốt焠 theo nguồn.',
'Đủ vốn Cha hằng trông và bây giờ ước ao; giữ liên như bản in.',
'Bản Việt in của Cha, giữ nguyên dù Nôm ghi 共吒/cùng Cha; đủ ở hết lòng, không tự viết lại bản dịch.',
'Đủ vâng ý/ý riêng, buông tuồng, xác thịt/sang trọng và không chịu ơn; buông 𢶻 (扌葻) theo ảnh.',
'Đủ ghét bỏ mình, trìu mến, hợp lòng và mở trên Câu-rút vì con.',
'Khôi phục Con thay Ơon; dữ liệu cũ chia giữa kết/nghĩa ở hai cặp8–9, ghi lại để ghép ranh giới sau đối chiếu.',
'Sửa băng→bằng theo ảnh Việt; đủ nghĩa cùng con và bạn hữu Cha; phải ghép với phần kết của cặp8 khi hậu xử lý.',
'Đủ phó lót, đòi lót mình, dâng mình và bằng lòng.',
'Đủ tìm/nhớ/nghe/xem một mình Cha; chuyển dấu chấm giữa Cha và Dù khi để không coi Dù khi là phần câu trước. Tiếp con lo tưởng ở trang203.']
specs=[dict(number=i,han=t,note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
specs[7]['viet']='Con đã biết Cha là ai mà đã thấy Cha bởi lòng yêu con quá bội, cho nên Cha cũng chẳng nề kết.'
specs[8]['viet']='nghĩa cùng con, dường bằng con là bạn hữu Cha vậy.'
specs[10]['viet']='Con hãy tìm một mình Cha, hãy nhớ đến một mình Cha, hãy nghe, hãy xem một mình Cha. Dù khi'
append_page(204,columns,specs,column_counts=[24]*10,contextual=['𠾕/đòi verified by mouth+隊 structure; literal 馨故/thơm tho retained. Old boundary204.8/9 needs merging, not a source omission.'])
