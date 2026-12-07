from ghi_doc_tay import append_page
columns=[
'恒感恩吧恒𤼸奇吧命濫貼祭禮德主𡗶代代庄窮',
'次台𧗱事德主𡗶㐌濫朱靈魂德主支秋時昆沛推浪油麻德',
'主支秋𱺵昆没德主吒慄夭跡雙離罷爲𠊚固𢚸傷些時㐌底',
'朱昆極重氏沛𠹾唾𠹾把𠹾嘲謗𠹾𢬣打𢱖奇吧命𪡔𠹾隊帽',
'荄吧𠹾㨂釘𠓨拘捽氏𥄩欺德主吒𧡊昆没命沛𠹾仍事辱牙',
'共事𤴬疸固意梗𥙩役重羕氏𱺵謝恩德主𡗶贖罪朱類𠊚些',
'時㐌甘𢚸德主吒𱺵体𱜢',
'次吧𧗱事靈魂德主支秋㐌濫朱命吧朱壳命時沛想浪靈魂',
'𠊚㐌別欺命𠹾困庫時特妥𢚸德主𡗶麻罷爲靈魂𠊚敬勉德',
'主𡗶𱺵等論卒論苓共㐌頒朱命閍萬恩重朱年靈魂慄聖氏',
]
h=[columns[0],columns[1]+columns[2]+columns[3]+columns[4][:8],
columns[4][8:]+columns[5]+columns[6],columns[7]+columns[8][:17],columns[8][17:]+columns[9]]
v=[
'hằng cám ơn và hằng dâng cả và mình làm của tế lễ Đức Chúa Trời đời đời chẳng cùng.',
'Thứ hai, về sự Đức Chúa Trời đã làm cho linh hồn Đức Chúa Giê-su thì con phải suy rằng: Dù mà Đức Chúa Giê-su là Con một Đức Chúa Cha rất yêu dấu, song le bởi vì Người có lòng thương ta thì đã để cho Con cực trọng ấy phải chịu nhổ, chịu vả, chịu nhạo báng, chịu đòn đánh nát cả và mình ra, chịu đội mão gai và chịu đóng đinh vào Câu-rút.',
'Ấy xem, khi Đức Chúa Cha thấy Con một mình phải chịu những sự nhục nhã cùng sự đau đớn có ý gánh lấy việc trọng dường ấy là tạ ơn Đức Chúa Trời đền tội cho loài người ta thì đã cam lòng Đức Chúa Cha là thể nào.',
'Thứ ba, về sự linh hồn Đức Chúa Giê-su đã làm cho mình và cho xác mình thì phải tưởng rằng: Linh hồn Người đã biết khi mình chịu khốn khó thì được thỏa lòng Đức Chúa Trời mà',
'bởi vì linh hồn Người kính mến Đức Chúa Trời là Đấng lọn tốt lọn lành cùng đã ban cho mình muôn vàn ơn trọng, cho nên linh hồn rất thánh ấy',
]
cs=[[1],[2,3,4,5],[5,6,7],[8,9],[9,10]]
specs=[dict(number=i,han=t,viet=v[i-1],columns=cs[i-1],flags=[0,0,0],label=1,source_ocr_unresolved=False,
note='Đọc cả ảnh226/107; sửa chữ OCR, giữ đủ các vế và câu nối trang. Nhãn là nhận định đối chiếu nội dung.') for i,t in enumerate(h,1)]
append_page(226,columns,specs,column_counts=[20]+[24]*5+[10,24,24,24])
