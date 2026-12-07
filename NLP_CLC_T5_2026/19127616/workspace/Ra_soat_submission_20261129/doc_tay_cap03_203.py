from ghi_doc_tay import append_page
columns=[
'昆𢗼想咍𱺵約泑油欺濫役之時唉固没意汲恩吒吧悶𢗼𢚸',
'吒麻催裊丕吒慄郎慄重無窮仕包約昆𱺵空實朱年欺昆於',
'𢗼𢚸吒時昆仕特每事清閒麻吒仕擬宜𥪞𢚸昆女',
'𢖖歇沛𤼸朱德主吒昆𠊚慄天西次一𱺵昆沛固意謝恩𠊚爲',
'㐌頒昆極重氏朱些次台沛固意嗔每事苓朱些共奇吧聖衣',
'計移加朱吒媄户行吧仍几㐌濫恩朱些吏求願朱各靈魂於',
'焒解罪女麻些沛𤼸貼禮尼濫没共貼禮主救世㐌𤼸蓮核拘',
'捽初𱺵欺𠊚㐌𤼸奇吧命苔仍跡跡仍泖眉濫貼祭禮德主吒',
'爲罪天下些拱年𤼸各禮眉沙濫𥪞奇吧聖衣計移加𥪞𣈜歆',
'氏底麻求嗔𧵑饒事氏女']
h=[columns[0]+columns[1][:3],columns[1][3:]+columns[2],columns[3][:13],
columns[3][13:]+columns[4][:8],columns[4][8:]+columns[5][:16],columns[5][16:]+columns[6]+columns[7]+columns[8][:4],columns[8][4:]+columns[9]]
assert list(map(len,h))==[27,41,13,19,32,60,30]
cs=[[1,2],[2,3],[4],[4,5],[5,6],[6,7,8,9],[9,10]]
notes=['Đủ lo tưởng/ước ao, dù việc gì, nhờ ơn Cha và muốn đẹp lòng; đầu trang tiếp câu trang204.',
'Sửa rất trong→rất trọng theo ảnh Việt; đủ bao bọc, thanh nhàn và nghỉ ngơi. Giữ 擬宜/nghỉ ngơi theo dạng nguồn/ngữ cảnh.',
'Đủ dâng Đức Chúa Cha Con Người rất yêu dấu.',
'Đủ Thứ nhất và tạ ơn vì đã ban Con cực trọng; không gắn lỗi nội dung cho lỗi OCR.',
'Tên in I-ghê-rê-gia; đủ cả và Thánh, cha mẹ/họ hàng/kẻ làm ơn; không bỏ vế người thụ hưởng.',
'Sửa của lê→của lễ, mình đây→mình đầy; đủ linh hồn lửa giải tội, Câu-rút, dấu tích/máu me và vì tội thiên hạ.',
'Khôi phục tên Thánh I-ghê-rê-gia, bỏ dấu hai chấm/gạch OCR rác; đủ lễ Mi-sa trong ngày hôm ấy và cầu xin bấy nhiêu sự. Cột10 có10 chữ, loại vết in rác.']
specs=[dict(number=i,han=t,note=notes[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False) for i,t in enumerate(h,1)]
specs[1]['viet']='Nếu vậy, Cha rất sang rất trọng vô cùng sẽ bao bọc con là không thật, cho nên khi con ở trong lòng Cha thì con sẽ được mọi sự thanh nhàn mà Cha sẽ nghỉ ngơi trong lòng con nữa.'
specs[5]['viet']='Lại cầu nguyện cho các linh hồn ở lửa giải tội nữa, mà ta phải dâng của lễ này làm một cùng của lễ Chúa Cứu Thế đã dâng trên cây Câu-rút xưa, là khi Người đã dâng cả và mình đầy những dấu tích, những máu me làm của tế lễ Đức Chúa Cha vì tội thiên hạ.'
specs[6]['viet']='Ta cũng nên dâng các lễ Mi-sa làm trong cả và Thánh I-ghê-rê-gia trong ngày hôm ấy để mà cầu xin bấy nhiêu sự ấy nữa.'
append_page(203,columns,specs,column_counts=[24,24,20]+[24]*6+[10],contextual=['Literal 擬宜/nghỉ ngơi, 跡跡/dấu tích and 衣計移加/I-ghê-rê-gia kept; contextual AI readings.'])
