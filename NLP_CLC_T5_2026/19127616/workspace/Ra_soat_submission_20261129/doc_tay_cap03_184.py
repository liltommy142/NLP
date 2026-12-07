"""Read Nôm184 / Việt149; retain literal source forms and restore subtitle."""
import json
from pathlib import Path
from ghi_doc_tay import append_page
H=Path(__file__).resolve().parent
columns=[
 '磊吧裊𠊚庄固優㑏時些没招命𡬈准慄漊困難代代欺㐌推',
 '仍理氏段時些沛逐𢚸篭忌德主𡗶仁慈無窮吧信實浪𠊚𤐝',
 '創朱些曉別干險饒体氏乙𱺵㐌固意朱些呌𠹚共𠊚底𠊚救',
 '助吧捲些合濫没共𠊚朱凭欣女因爲事氏些沛謝恩𠊚歇𢚸',
 '歇飭平欺些想旦仍事汿洩如㐌吶欺乃麻些庄悶事濫丕裊',
 '些謙讓𠹾庫平𢚸吧𪡔飭捲智想𠫾塘恪時𢶢補悁事氏欣欺',
 '些𢗼𢠯押命麻𢶢吏貝奴',
 '段次𦒹𨒒',
 '𠰺𧗱事察命',
 '欺昆察命時沛㑏吧事尼没𱺵沛汝吏仍罪磊㐌犯𥪞𣈜歆氏'
]
assert list(map(len,columns))==[24]*6+[10,4,5,24],list(map(len,columns))
han=[columns[0][:21],columns[0][21:]+columns[1]+columns[2]+columns[3][:13],
 columns[3][13:]+columns[4][:2],columns[4][2:]+columns[5]+columns[6],
 columns[7]+'\n'+columns[8]+'\n'+columns[9]]
assert [len(s.replace('\n','')) for s in han]==[21,64,13,56,33]
viet5='ĐOẠN THỨ SÁU MƯƠI\nDạy về sự xét mình.\nKhi con xét mình thì phải giữ ba sự này : Một là phải nhớ lại những tội lỗi đã phạm trong ngày hôm ấy ;'
notes=[
 'Đọc 21 chữ đầu cột1. Sửa lỗi OCR Việt lôi thành lỗi theo ảnh. Người 𠊚, giữ 㑏 (亻守), xuống 𡬈, chốn 准, rất 慄, sâu 漊 theo hình. Gìn in 優 (亻憂), không tự đổi sang 廛 do bảng âm gợi; âm gìn là nhận định ngữ cảnh. Dòng đầu tiếp từ trang185, không thêm phần ngoài ảnh.',
 'Đọc 3 chữ cuối cột1, cột2, cột3 và 13 chữ đầu cột4. Trông 篭, Trời 𡗶, soi 𤐝, kêu van 呌𠹚, vững 凭 theo ảnh. Giữ 饒 tại nghèo, 助 tại chữa, 捲 tại đem theo dạng in và đối ứng ngữ cảnh. Đủ lời tin cậy cùng việc soi sáng, cứu chữa, hợp làm một; không lấy điểm cosine để gắn cờ.',
 'Đọc 11 chữ cuối cột4 và 2 chữ đầu cột5. Tạ ơn 謝恩, Người 𠊚, hết lòng hết sức 歇𢚸歇飭. Dóng nguyên lời tạ ơn, không lấy bằng khi của câu kế vào cặp.',
 'Đọc 22 chữ cuối cột5, cột6 và 10 chữ cột7. Dơ dáy 汿洩, nếu 裊, chịu 𠹾, đi 𠫾 (去多), đàng 塘, quên 悁 theo ảnh. Giữ 捲/đem và hai chỗ 𢶢/chóng, chống theo đối ứng ngữ cảnh. Đủ điều kiện chẳng muốn sự làm vậy và cách xử lý, không đổi bản Việt để tăng khớp âm.',
 'Đọc tiêu đề cột8, phụ đề cột9 và cột10. Khôi phục phụ đề Việt viết nghiêng Dạy về sự xét mình bị OCR bỏ. Sửa tiêu đề VMƯỚI thành MƯƠI và tội lôi thành tội lỗi theo ảnh. Nhớ 汝, trong ngày hôm 𥪞𣈜歆. Giữ ba khối để tách theo bố cục sau đọc ảnh. Loại nhãn nhà in, trang in 二百七十三 và ký hiệu18 ngoài chính văn.'
]
cols=[[1],[1,2,3,4],[4,5],[5,6,7],[8,9,10]]
specs=[]
for i,(h,n,c) in enumerate(zip(han,notes,cols),1):
 s={'number':i,'han':h,'note':n+' D/E/F=0/0/0 theo nội dung đã đối chiếu; OCR bỏ phụ đề đã khôi phục không phải MISSING bản dịch.',
    'columns':c,'flags':[0,0,0],'label':1,'source_ocr_unresolved':False}
 if i==1:s['viet']='lỗi, và nếu Người chẳng có gìn giữ thì ta một gieo mình xuống chốn rất sâu khốn nạn đời đời.'
 if i==5:s['viet']=viet5
 specs.append(s)
append_page(184,columns,specs,column_counts=[24]*6+[10,4,5,24],evidence_files=['184_font_compare.png'],
 contextual=['優/gìn, 饒/nghèo, 助/chữa, 捲/đem, 𢶢/chóng or chống are literal source forms with contextual readings; no independent gold claimed.'])
parts=[columns[7]+'\n',columns[8]+'\n',columns[9]];vs=[s+'\n' for s in viet5.split('\n')[:2]]+[viet5.split('\n')[2]]
units=[{'han':h,'viet':v,'flags':[0,0,0],'label':1,'alignment_type':'1-1','note':n} for h,v,n in zip(parts,vs,['Tiêu đề đoạn60.','Phụ đề khôi phục từ ảnh.','Chính văn đầu đoạn60.'],strict=True)]
(H/'cap03_184_5_ke_hoach_tach.json').write_text(json.dumps({'parent_id':'Cap03.184.5','method':'Separate title, restored subtitle and prose after direct image reading; preserve both strings.','units':units},ensure_ascii=False,indent=2),encoding='utf-8')
