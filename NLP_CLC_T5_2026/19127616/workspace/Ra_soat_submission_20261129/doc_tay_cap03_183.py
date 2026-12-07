"""Direct transcription of Nôm183 / Quốc ngữ150, then propose lossless splits."""
import json
from pathlib import Path
from ghi_doc_tay import append_page
H=Path(__file__).resolve().parent
columns=[
 '台𱺵沛察在仍揲𱜢朱年昆㐌差磊濫否吧𱺵沛篤𢚸實除補',
 '涅醜吧濫仍役苓福德逆共仍性迷盈昆',
 '𧗱仍罪㐌犯𥪞没𣈜歆氏時昆沛據如些㐌𠰺𥪞段次台𨒒𦒹',
 '爲段氏縿吏仍事沛濫欺㐌默沛罪𱜢群𧗱仍揲㐌濫朱昆我',
 '犯罪磊時沛固意思㑏麻另朱塊仍揲氏𢖖歇𧗱事所命共濫',
 '仍役各仁德昆唉群少時沛𪡔飭於朱孟暴吧謙讓庄敢忌命',
 '没篭忌德主𡗶吏能呌𠹚𠊚共約泑朱特除補性迷涅醜麻呂',
 '年𠊚仁德論苓',
 '或固欺𱜢昆𧡊命㐌特陣共性壳𦧘咍𱺵㐌濫特没台役苓福',
 '德時昆沛𢗼㑏渚𥙩役氏麻夭憧命欣欺畧吏些勸昆行能推'
]
assert list(map(len,columns))==[24,16,24,24,24,24,24,6,24,24],list(map(len,columns))
han=[columns[0]+columns[1],columns[2]+columns[3][:15],columns[3][15:]+columns[4][:16],
 columns[4][16:]+columns[5]+columns[6]+columns[7],columns[8]+columns[9][:17],columns[9][17:]]
assert list(map(len,han))==[40,39,25,62,41,7]
notes=[
 'Đọc đủ cột1 và 16 chữ cột2. Hai 台, là 𱺵, lỗi 磊, dốc 篤, thật 實 theo nét ảnh. Giữ 否 tại vậy, 揲 tại dịp, 盈 tại riêng theo dạng in; âm các dạng này là đối ứng ngữ cảnh. Đủ hai bước hai là xét dịp và ba là dốc lòng chừa bỏ, không bỏ đoạn vì OCR thiếu nhiều chữ cột1.',
 'Đọc cột3 và 15 chữ đầu cột4. Về 𧗱, trong ngày hôm 𥪞没𣈜歆, dạy 𠰺, hai mươi sáu 台𨒒𦒹. Tóm 縿 (糹參), khác 繆 (糹翏), được so hình/font. Mắc 默 và nào 𱜢 theo ảnh. Giữ toàn lời dẫn đến đoạn26 và lý do đoạn ấy tóm lại các việc phải làm.',
 'Đọc 9 chữ cuối cột4 và 16 chữ đầu cột5. Ngã 我, lỗi 磊, ý tứ 意思, giữ 㑏 (亻守), lánh 另 theo dạng in. Việt in tội lỗi, sửa OCR tội lôi. Không đổi cờ MISSING vì lỗi OCR tiếng Việt đã sửa. Lánh 另 và dịp 揲 đối chiếu âm theo ngữ cảnh.',
 'Đọc 8 chữ cuối cột5, cột6, cột7 và 6 chữ cột8: 62 vị trí. Sau hết 𢖖歇, ra sức 𪡔飭, mạnh bạo 孟暴, khiêm nhường 謙讓, trông 篭, kêu van 呌𠹚, Người 𠊚, ước ao 約泑, lọn lành 論苓 theo ảnh. Giữ 呂年/lở nên như Việt in, không hiện đại hóa. Giữ 篭 tại trông theo hình chữ khác 箟; âm trông là phán đoán ngữ cảnh. Chia tiếp theo ba khối ý có ranh giới ở cả hai vế, bảo toàn chuỗi.',
 'Đọc cột9 và 17 chữ đầu cột10. Thấy 𧡊, xác thịt 壳𦧘, một hai 没台, lo giữ 𢗼㑏, yêu chuộng 夭憧, trước 畧 theo ảnh. Giữ dạng 畧, không đọc nhầm thành 暑 hay 署. Đủ điều kiện thắng tính xác thịt hoặc làm việc lành cùng lời khuyên đừng yêu chuộng mình hơn khi trước.',
 'Đọc 7 chữ cuối cột10: 吏些勸昆行能推. Việt in Lại ta khuyên con đừng năng suy, sửa OCR Lai thành Lại. Câu còn tiếp sang trang182; giữ phạm vi hiện tại, không gắn MISSING chỉ vì xuống trang. Bỏ số trang và nhãn ngoài khung.'
]
cols=[[1,2],[3,4],[4,5],[5,6,7,8],[9,10],[10]]
specs=[]
for i,(h,n,c) in enumerate(zip(han,notes,cols),1):
 s={'number':i,'han':h,'note':n+' D/E/F=0/0/0 theo nội dung hai ảnh; nhận định ngữ cảnh được ghi riêng.',
    'columns':c,'flags':[0,0,0],'label':1,'source_ocr_unresolved':False}
 if i==3:s['viet']='Còn về những dịp đã làm cho con ngã phạm tội lỗi thì phải có ý tứ giữ mà lánh cho khỏi những dịp ấy.'
 if i==6:s['viet']='Lại ta khuyên con đừng năng suy'
 specs.append(s)
append_page(183,columns,specs,column_counts=[24,16,24,24,24,24,24,6,24,24],evidence_files=['183_font_compare.png'],
 contextual=['否/vậy, 揲/dịp, 盈/riêng, 另/lánh, 篭/trông are literal source forms with contextual readings; no independent dictionary or expert confirmation claimed.',
 'The original printed Việt lở nên and lọn lành are preserved; source labels are not inferred from OCR confidence.'])
# Boundaries selected from the source meanings, not from length alone.
ds=json.loads((H/'decisions.json').read_text(encoding='utf-8'))
for number,hs,markers,reason in [
 (1,[columns[0][:16],columns[0][16:]+columns[1]],['ba là'],'Tách hai bước của phép xét mình: hai là xét dịp; ba là chừa bỏ và làm việc lành.'),
 (4,[columns[4][16:]+columns[5][:9],columns[5][9:]+columns[6][:6],columns[6][6:]+columns[7]],['thì phải','lại năng'],'Tách ba khối: các việc còn thiếu; ra sức và trông cậy; cầu xin và chừa bỏ. Các phần giữ liên từ, không khẳng định mọi phần là câu độc lập.')]:
 d=next(d for d in ds if d['id']==f'Cap03.183.{number}');v=d['changes']['viet'];starts=[0]+[v.index(m) for m in markers]+[len(v)]
 vs=[v[a:b] for a,b in zip(starts,starts[1:])]
 assert ''.join(hs)==d['changes']['han'] and ''.join(vs)==v
 units=[{'han':h,'viet':v,'flags':[0,0,0],'label':1,'alignment_type':'1-1','note':reason} for h,v in zip(hs,vs,strict=True)]
 (H/f'cap03_183_{number}_ke_hoach_tach.json').write_text(json.dumps({'parent_id':d['id'],'method':reason,'units':units},ensure_ascii=False,indent=2),encoding='utf-8')
