"""Read Nôm178 / Quốc ngữ155 directly; preserve printed variants explicitly."""
from ghi_doc_tay import append_page

columns=[
 '𢖖女昆沛能汝事𣩂爲烝昆能汝濫丕旦欺𧡊奴㐌斤時仕扒',
 '𢗼𢜝𡗉塘吧昆仕特聀智坤共產朱特交戰欣仍凡迷事代尼',
 '時奴濫歇飭朱虧屈𠫾矯汝旦事𣩂麻貝𦇒油沈庄奴𢜝矯庄',
 '群蹺事𢝙暢世間朱安𢚸特吏生𪡔𢞂吧爲𧡊𢖖尼沛秩仍事',
 '命天憧過理罷帝朱年奴恒據没𢚸迷溺吧強𣈜強添沈溺体',
 '氏麻旦欺奴沛戈劫恪共離補仍事奴㐌招勉於代尼時奴㐌',
 '特充暢𱍿曳包饒乙𱺵𥪞除𣩂拱極𢚸傷惜𱢤饒',
 '雙離朱昆特產麻戈塘險阻羕氏𱺵自代暫尼𨖅代𢖖無窮裊',
 '昆悶迍命朱謹慎欣時没𠄩欺沛想如昆没命於𡧲仍事𤴬疸',
 '㐌斤𣩂麻庄固唉救拖唉固意思麻推仍事些仕吶𢖖尼𱺵仍'
]
assert list(map(len,columns))==[24]*6+[19,24,24,24]
nom=[columns[0][:8],columns[0][8:]+columns[1][:18],columns[1][18:]+columns[2][:20],
 columns[2][20:]+columns[3]+columns[4][:5],columns[4][5:]+columns[5][:1],
 columns[5][1:]+columns[6],columns[7][:23],columns[7][23:]+columns[8]+columns[9][:9],columns[9][9:]]
assert list(map(len,nom))==[8,34,26,33,20,42,23,34,15]
notes=[
 'Đọc 8 chữ đầu cột1: Sau nữa, con phải năng nhớ sự chết. Sau 𢖖, nữa 女, năng 能, nhớ 汝 theo ảnh. Không giữ số trang lề 二百七十九 hay chuỗi nhận sai trước câu.',
 'Đọc 16 chữ cuối cột1 và 18 chữ đầu cột2: 34 vị trí. Chắc 聀 (耳戈), sẵn 產, giao chiến 交戰 được đối chiếu cấu tạo. Việt in sẵn, sửa OCR sắn. Giữ vì chưng và quan hệ nhớ đến khi đã gần chết, bớt lo sợ nhiều đàng, được chắc trí khôn.',
 'Đọc 6 chữ cuối cột2 và 20 chữ đầu cột3: 26 vị trí. Khuây khuất 虧屈 và bối rối 貝𦇒 theo hình. Giữ 油沈 trong nguồn; đọc rầu rĩ theo vị trí bản Quốc ngữ là phán đoán ngữ cảnh, không thay 沈 bằng chữ từ điển gợi rĩ. Cặp kết ở chăng, bốn chữ sau bắt đầu Nó sợ kẻo chẳng của cặp kế.',
 'Đọc 4 chữ cuối cột3, cột4 và 5 chữ đầu cột5: 33 vị trí. Vui sướng 𢝙暢, buồn bã 𢞂吧, mất 秩 theo ảnh. Giữ 憧 ở vị trí chuộng: nét phải có 立/里, không tự sửa thành 𢝆 (忄重). Âm chuộng là phán đoán theo đối ứng/ngữ cảnh. Đủ những sự mình yêu chuộng quá lẽ.',
 'Đọc 19 chữ cuối cột5 và chữ đầu cột6: 20 vị trí. Bởi đấy 罷帝, ngày 𣈜, đắm đuối 沈溺 theo ảnh. Cụm mê đắm in 迷溺, giữ đúng 溺 thay vì tự thay bằng 沈 cho giống bảng âm; có đối ứng nghĩa với câu Việt. Phải lấy thêm 氏/ấy đầu cột6, không để thiếu kết vế.',
 'Đọc 23 chữ cuối cột6 và cột7 ngắn 19 chữ: 42 vị trí. Lâu 𱍿 (婁久), dài 曳, nhiêu 饒, bấy 𱢤 được đối chiếu cấu tạo/font. Lìa bỏ 離補, trìu mến 招勉 giữ theo nguồn và ghi nhận âm theo ngữ cảnh. Bỏ dấu gạch nối OCR tự chèn giữa này và thì, vì nguồn Việt là một câu liên tục. Đủ sung sướng lâu dài bao nhiêu và cực lòng thương tiếc bấy nhiêu.',
 'Đọc 23 chữ đầu cột8: 23 vị trí. Tạm 暫, sang 𨖅 (辶郎), sau 𢖖, hiểm trở 險阻 theo ảnh. Giữ từ đời tạm này sang đời sau vô cùng. Chữ 裊/nếu cuối cột8 thuộc cặp kế, không lấy nhầm.',
 'Đọc chữ cuối cột8, cột9 và 9 chữ đầu cột10: 34 vị trí. Dọn 迍 (辶屯), giữa 𡧲, đau đớn 𤴬疸, đỡ 拖 theo hình và bảng âm. Đủ giả định một mình giữa đau đớn, gần chết mà không có ai cứu đỡ. Không đưa Hãy của câu sau vào hàng này.',
 'Đọc 15 chữ cuối cột10. Tứ in 思, suy 推, nói 吶, sau 𢖖. Câu dừng ở là những vì nối sang trang kế tiếp, không tự thêm nội dung. Không gắn MISSING do ngắt trang; nhãn nhà in và số trang ngoài lề không thuộc cặp.'
]
nums=[[1],[1,2],[2,3],[3,4,5],[5,6],[6,7],[8],[8,9,10],[10]]
specs=[]
for i,(han,note,numbers) in enumerate(zip(nom,notes,nums),1):
 spec={'number':i,'han':han,'columns':numbers,'note':note+' D/E/F=0/0/0 theo đối chiếu nội dung ảnh.','flags':[0,0,0],'label':1,'source_ocr_unresolved':False}
 if i==2:spec['viet']='Vì chưng, con năng nhớ làm vậy, đến khi thấy nó đã gần thì sẽ bớt lo sợ nhiều đàng, và con sẽ được chắc trí khôn cùng sẵn cho được giao chiến hơn.'
 if i==6:spec['viet']='Mà đến khi nó phải qua kiếp khác cùng lìa bỏ những sự nó đã trìu mến ở đời này thì nó đã được sung sướng lâu dài bao nhiêu, ắt là trong giờ chết cũng cực lòng thương tiếc bấy nhiêu.'
 specs.append(spec)
append_page(178,columns,specs,column_counts=[24]*6+[19,24,24,24],evidence_files=['178_candidates.png'],
 contextual=['油沈 retained; rầu rĩ contextual.','憧 retained literally; chuộng contextual.','迷溺 and 沈溺 retained as printed.','招勉 / trìu mến contextual reading; no independent gold claim.'])
