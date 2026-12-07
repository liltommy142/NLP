"""Read Nôm182 / Việt151 before any new alignment; restore omitted subtitle."""
import json
from pathlib import Path
from ghi_doc_tay import append_page
columns=[
 '議旦事氏矯生𪡔忌命驕傲共悶朱𠊚些𠱝命庄丕昆固濫特',
 '役苓𱜢時唉付役氏於𥪞𢬣主咍傷無窮吧行固議想調之恪',
 '没𢗼𢠯朱特濫各役𧗱等比昆朱煒綱欣女渚悁𥙩𢚸慄謙讓',
 '麻隊恩德主𡗶爲每事苓㐌頒朱昆𥪞𣈜歆氏昆唉稱𪡔𠊚𱺵',
 '檜𣠲每福台汰唉感謝𠊚格盈爲仍事尼没𱺵爲𠊚㐌救昆朱',
 '塊閍萬几讎袩𧡊吧袩庄𧡊碎𱺵爲𠊚𤐝𢚸朱昆想旦仍事苓',
 '共㐌𨷑𡗉揲朱特濫役福德吧𱺵爲𠊚㐌扶護𡗉格恪計庄掣',
 '麻昆庄別吧庄推旦女',
 '段次𦒹𨒒没',
 '𠰺些沛於紑𢚸麻打賊声灵朱旦𣩂'
]
assert list(map(len,columns))==[24]*7+[9,5,14],list(map(len,columns))
body7=columns[6][11:]+columns[7]
han=[columns[0][:19],columns[0][19:]+columns[1]+columns[2][:17],
 columns[2][17:]+columns[3][:18],columns[3][18:]+columns[4][:6],
 columns[4][6:]+columns[5][:11],columns[5][11:]+columns[6][:11],
 body7+'\n'+columns[8]+'\n'+columns[9]]
assert [len(s.replace('\n','')) for s in han]==[19,46,25,12,29,24,41]
viet7='Ba là vì Người đã phù hộ nhiều cách khác kể chẳng xiết, mà con chẳng biết và chẳng suy đến nữa.\nĐOẠN THỨ SÁU MƯƠI MỐT\nDạy ta phải ở bền lòng mà đánh giặc thiêng liêng cho đến chết.'
notes=[
 'Đọc 19 chữ đầu cột1. Kẻo 矯, cậy 忌, kiêu ngạo 驕傲, khen 𠱝 theo ảnh. Cặp bắt đầu nghĩ đến sự ấy, nối mạch trang trước; không bổ sung phần ngoài trang. Giữ chữ in, các âm kẻo/khen được đối chiếu ngữ cảnh.',
 'Đọc 5 chữ cuối cột1, cột2 và 17 chữ đầu cột3: 46 vị trí. Phó 付, tay 𢬣, đừng 行, lo 𢗼, lắng 𢠯 theo ảnh. Giữ 比 tại bậc, 煒綱 tại sốt sắng, không ép thành chữ khác do bảng âm gợi; các cách đọc này là phán đoán ngữ cảnh. Đủ cả mệnh đề đừng nghĩ tưởng điều khác và lo làm việc về đấng bậc con.',
 'Đọc 7 chữ cuối cột3 và 18 chữ đầu cột4. Quên 悁, rất 慄, khiêm nhường 謙讓, đội ơn 隊恩, đã ban 㐌頒 theo ảnh. Chuỗi cuối trong ngày hôm ấy là 𥪞𣈜歆氏, không đọc nhầm chữ trong thành ngày hoặc bỏ hôm. Âm rất của 慄 giữ theo ngữ cảnh.',
 'Đọc 6 chữ cuối cột4 và 6 chữ đầu cột5. Xưng 稱, cội 檜, rễ 𣠲 (木禮), thay thảy 台汰 theo nét ảnh. Giữ bản in chữ cội và âm tương ứng, không tự diễn đạt lại bản Việt.',
 'Đọc 18 chữ cuối cột5 và 11 chữ đầu cột6. Cảm tạ 感謝, riêng 盈, muôn vàn 閍萬, thấy 𧡊 (体見). Chữ xem ở cột6 vị trí6 và9 có phần 示/礻 bên trái và 占 bên phải, chép 袩 theo so cấu tạo/font, khác dạng 衤 của 袩; không đồng nhất mọi dạng xem giữa các trang. Có đủ xem thấy và xem chẳng thấy.',
 'Đọc 13 chữ cuối cột6 và 11 chữ đầu cột7. Soi 𤐝 (火雷), mở 𨷑 (美開), nhiều 𡗉, dịp in 揲 theo ảnh. Giữ các chữ được in, dịp và mở đối chiếu ngữ cảnh. Đủ hai hành động soi lòng và mở nhiều dịp làm việc phúc đức.',
 'Đọc 13 chữ cuối cột7, 9 chữ cột8, tiêu đề cột9 và phụ đề cột10. Phù hộ 扶護, biết 別, suy 推, xiết 掣 theo ảnh. Đọc trực tiếp phần Việt viết nghiêng và khôi phục phụ đề bị OCR bỏ hoàn toàn. Sửa tiêu đề OCR SÁU VƯƠI MỐT thành SÁU MƯƠI MỐT theo ảnh. Chữ bền trong phụ đề giữ dạng 紑 (糹不) như trang181, âm đọc theo ngữ cảnh. Lưu ba khối riêng để tách sau đọc ảnh, bảo toàn hai chuỗi. Bỏ nhãn nhà in và số trang 二百七十五.'
]
cols=[[1],[1,2,3],[3,4],[4,5],[5,6],[6,7],[7,8,9,10]]
specs=[]
for i,(h,n,c) in enumerate(zip(han,notes,cols),1):
 s={'number':i,'han':h,'note':n+' D/E/F=0/0/0 theo nội dung hai ảnh, phần OCR bỏ sót đã khôi phục không phải khuyết bản dịch.',
    'columns':c,'flags':[0,0,0],'label':1,'source_ocr_unresolved':False}
 if i==7:s['viet']=viet7
 specs.append(s)
append_page(182,columns,specs,column_counts=[24]*7+[9,5,14],evidence_files=['182_font_compare.png','182_font_compare2.png'],
 contextual=['比/bậc, 煒綱/sốt sắng, 慄/rất, 檜/cội, 揲/dịp, 紑/bền are literal source forms with contextual readings; not independent gold.',
 '袩/xem selected by source components; compare with prior 袩 form before applying any cross-page normalization.'])
units=[{'han':body7+'\n','viet':viet7.split('\n')[0]+'\n','note':'Câu Ba là...kết ở chẳng suy đến nữa.'},
 {'han':columns[8]+'\n','viet':viet7.split('\n')[1]+'\n','note':'Tiêu đề đoạn61, tách khỏi chính văn.'},
 {'han':columns[9],'viet':viet7.split('\n')[2],'note':'Phụ đề được khôi phục trực tiếp từ hai ảnh.'}]
for u in units:u.update(flags=[0,0,0],label=1,alignment_type='1-1')
(Path(__file__).resolve().parent/'cap03_182_ke_hoach_tach.json').write_text(json.dumps({'parent_id':'Cap03.182.7','method':'Direct image boundaries: prose, title, restored subtitle; lossless after source correction.','units':units},ensure_ascii=False,indent=2),encoding='utf-8')
