"""Read Nôm187 / Việt146, retaining historical place names and short continuations."""
from ghi_doc_tay import append_page
columns=[
 '吏朱特仿潮戈昉哭吱主碎吏頒事𢝙𢜠𥚄主治民衣咄囉吱',
 '離衆碎約泑朱名主碎恒奇創代代',
 '𢖖女昆沛想旦欺德主支秋於𥪞園折槎瑪尼吧蓮𡶀歌羅榙',
 '移烏油𠊚𱺵昆没德主吒慄夭西時拱沛困極羕平德主吒㐌',
 '辭補𠊚丕昆唉搏拘捽共𠊚吧嘆咀朱歇𢚸浪碎噴哪意主碎',
 '碎庄悶蹺意盈兜裊丕昆於忍辱麻求願共𤼸命濫貼祭禮德',
 '主𡗶時昆仕特𢚸煒焵實爲烝如些㐌吶畧尼几煒焵實𱺵几',
 '𢘮没𢚸産麻搏拘捽蹺德主支秋𠊚𠰺𠫾塘𱜢時哪即時几煒',
 '焵實𱺵几敬勉德主𡗶爲𠊚𱺵等當敬勉無窮油固欺𱜢沛補',
 '德主𡗶爲德主𡗶義𱺵補役苓怒朱特濫役苓箕時拱哪默聖'
]
assert list(map(len,columns))==[24,14]+[24]*8,list(map(len,columns))
han=[columns[0][:16],columns[0][16:]+columns[1],columns[2]+columns[3]+columns[4][:3],
 columns[4][3:]+columns[5][:7],columns[5][7:]+columns[6][:10],columns[6][10:18],
 columns[6][18:]+columns[7][:22],columns[7][22:]+columns[8][:18],columns[8][18:]+columns[9]]
assert list(map(len,han))==[16,22,51,28,27,8,28,20,30]
notes=[
 'Đọc16 chữ đầu cột1. Phẳng lặng 仿潮, qua lúc 戈昉, khóc lóc 哭吱, vui mừng 慪𢜠 theo ảnh. Giữ 慪 tại vui theo dạng in, âm nhận định ngữ cảnh. Câu đầu nối trang188, không tự thêm phần trước.',
 'Đọc8 chữ cuối cột1 và14 chữ cột2. Lạy 𥚄 (礼吏), khác 祇 hoặc 禮; chúng tôi 衆碎, ước ao 約泑. Tên phiên âm in I-dút-ra-ê-li, sửa OCR I-dút-ra-ê-h. Giữ cả sáng và dời đời đúng bản Việt.',
 'Đọc cột3, cột4 và3 chữ đầu cột5. Tên Giê-su 支秋, Giệt-si-ma-ni 折槎瑪尼, Ca-la-va-ri-ô 歌羅榙移烏 theo ảnh; nối tên bị xuống dòng trong Việt, không đổi cách phiên âm. Núi 𡶀 được so font, không phải 崗. Giữ 蓮/trên, 西/dấu theo chữ in và đối ứng ngữ cảnh; Người 𠊚 không nhầm 得.',
 'Đọc21 chữ cuối cột5 và7 chữ đầu cột6. Vác 搏, Câu-rút 拘捽, than thở 嘆咀, xin vâng 噴哪 theo ảnh. Phân biệt 搏 (扌尃) với 懷. Giữ 噴 tại xin và 咀 tại thở theo dạng in, không tự tạo chữ theo âm đọc. Đủ lời Tôi xin vâng...tôi chẳng muốn theo ý riêng đâu.',
 'Đọc17 chữ cuối cột6 và10 chữ đầu cột7. Sửa dấu chấm OCR Nếu vậy. thành Nếu vậy, theo ảnh. Dâng 𤼸 (登上), khác 𤯩; tế lễ 祭禮; lòng sốt sắng thật 𢚸煒焵實. Giữ 貼/của theo dạng in/ngữ cảnh.',
 'Đọc8 chữ cột7 vị trí11–18. Việt in Vì chưng, như ta đã nói trước này, là lời dẫn nối cặp kế; sửa dấu chấm OCR cuối thành dấu phẩy. Không nhận phần dẫn là câu hoàn chỉnh độc lập, không tự gắn MISSING.',
 'Đọc6 chữ cuối cột7 và22 chữ đầu cột8. Rắp 𢘮 (忄立), sẵn 産, vác 搏, dạy đi 𠰺𠫾, vâng tức thì 哪即時 theo ảnh. Việt in sẵn và đi, sửa OCR sắn và di. Giữ chữ kẻ thường vì nối lời dẫn cặp trước, không đổi nội dung để tăng tương đồng.',
 'Đọc2 chữ cuối cột8 và18 chữ đầu cột9. Kẻ sốt sắng thật 几煒焵實, kính mến 敬勉, Đấng đáng 等當, vô cùng 無窮. Giữ 勉/mến theo dạng in, không tự thay bằng chữ bộ心 khác.',
 'Đọc6 chữ cuối cột9 và cột10. Dù 油, bỏ 補, nghĩa 義, là 𱺵, lành nọ 苓怒, lành kia 苓箕 theo ảnh. Cặp dừng ở mặc Thánh 默聖, tiếp trang186 ý Đức Chúa Trời định liệu; giữ đúng phạm vi và không gắn MISSING do xuống trang. Bỏ số trang và nhãn ngoài khung.'
]
cols=[[1],[1,2],[3,4,5],[5,6],[6,7],[7],[7,8],[8,9],[9,10]]
specs=[]
for i,(h,n,c) in enumerate(zip(han,notes,cols),1):
 s={'number':i,'han':h,'note':n+' D/E/F=0/0/0 theo nội dung đã đối chiếu; các phán đoán âm ngữ cảnh được ghi rõ.',
 'columns':c,'flags':[0,0,0],'label':1,'source_ocr_unresolved':False}
 if i==2:s['viet']='Lạy Chúa trị dân I-dút-ra-ê-li, chúng tôi ước ao cho danh Chúa tôi hằng cả sáng dời đời.'
 if i==3:s['viet']='Sau nữa, con phải tưởng đến khi Đức Chúa Giê-su ở trong vườn Giệt-si-ma-ni và trên núi Ca-la-va-ri-ô, dù Người là Con một Đức Chúa Cha rất yêu dấu thì cũng phải khốn cực dường bằng Đức Chúa Cha đã từ bỏ Người.'
 if i==5:s['viet']='Nếu vậy, con ở nhịn nhục mà cầu nguyện cùng dâng mình làm của tế lễ Đức Chúa Trời thì con sẽ được lòng sốt sắng thật.'
 if i==6:s['viet']='Vì chưng, như ta đã nói trước này,'
 if i==7:s['viet']='kẻ sốt sắng thật là kẻ rắp một lòng sẵn mà vác Câu-rút theo Đức Chúa Giê-su, Người dạy đi đàng nào thì vâng tức thì.'
 specs.append(s)
append_page(187,columns,specs,column_counts=[24,14]+[24]*8,evidence_files=['187_font_compare.png'],
 contextual=['仿潮/phẳng lặng, 慪/vui, 蓮/trên, 西/dấu, 噴/xin, 咀/thở, 貼/của, 勉/mến retained as source forms; contextual readings not independent gold.','Historical proper names and printed dời đời retained; short linked clauses explicitly identified.'])
