"""Read Nôm180 / Quốc ngữ153 directly; eight existing row boundaries."""
from ghi_doc_tay import append_page

columns=[
 '軍逆氏時拱據壞官將昆定朱年當欺昆𢶢把奴朱創名官將',
 '極重氏裊昆合没意貝𠊚共庄敢忌飭命没忌𢚸苓吧法則無',
 '窮主昆時庄固包除𠊚底朱昆沛𢬣奴𠊚仕兵域昆吧濫朱昆',
 '特陣爲𠊚孟欣軍氏閍萬分',
 '平欺𠊚群簡𪡔庄悶救執朱急油昆沛𣅶縱每塘時拱渚我𢚸',
 '吏朱特添孟暴𨕭時昆沛推吧信寔浪係仍事昆疑𱺵濫壞阻',
 '昆矯特勝陣時主昆仕定料朱奴呂年事苓生𪡔益重朱昆唉',
 '篤没𢚸於朱盡忠竭力麻蹺官將昆連唉汝𠊚㐌料命朱旦𣩂',
 '爲昆吧𠊚𠹾𣩂濫丕時㐌特陣共世間昆唉𨅸斤旗𠊚麻打賊',
 '朱孟渚補𱤯械包除朱旦欺破撒特各几讎昆台汰爲烝裊昆'
]
assert list(map(len,columns))==[24,24,24,11,24,24,24,24,24,24]
nom=[columns[0][:11],columns[0][11:]+columns[1]+columns[2][:15],columns[2][15:]+columns[3],
 columns[4],columns[5]+columns[6][:23],columns[6][23:]+columns[7][:15],
 columns[7][15:]+columns[8][:15],columns[8][15:]+columns[9]]
assert list(map(len,nom))==[11,52,20,24,47,16,24,33]
notes=[
 'Đọc 11 chữ đầu cột1: quân nghịch ấy thì cũng cứ ngần quan tướng con định. Việt in quân và định, sửa OCR quần/dịnh. Giữ dạng in 壞 tại vị trí ngần; cũng lặp ở vị trí ngăn trong cặp5. Âm ngần/ngăn là phán đoán ngữ cảnh, không tự thay nguồn bằng 垠 do bảng âm gợi. Đầu câu nối trang trước.',
 'Đọc 13 chữ cuối cột1, cột2 và 15 chữ đầu cột3: 52 vị trí. Chống trả 𢶢把, cực trọng 極重, sức 飭, phép tắc 法則, tay 𢬣 theo ảnh. Đủ điều kiện hợp một ý, chẳng cậy sức mình, cậy lòng lành và phép tắc, cùng kết chẳng bao giờ để con phải tay nó. Không tự thêm hoặc viết lại bản Việt để tăng điểm.',
 'Đọc 9 chữ cuối cột3 và 11 chữ cột4: 20 vị trí. Bênh vực 兵域, muôn 閍 (門方), không phải 閑 (門木), được so hình/font. Nôm dùng 𠊚 tại các vị trí Người, đối ứng theo ngữ cảnh. Đủ được trận vì mạnh hơn quân ấy muôn vàn phần.',
 'Đọc đủ cột5: 24 vị trí. Giãn 簡 (竹間), lúc 𣅶 (日六), túng 縱 (糹從), ngã 我 theo hình. Thay toàn chuỗi OCR rác của hàng này bằng bản chép ảnh. Việt có nội dung đầy đủ; lỗi công cụ làm hỏng vế Nôm không phải MISSING bản dịch.',
 'Đọc cột6 và 23 chữ đầu cột7: 47 vị trí. Lên 𨕭 được so cấu tạo trên ảnh, ngăn in 壞 như ở cặp1, trở in 阻. Giữ 呂/lở nên theo cách in Việt; không sửa thành trở chỉ vì từ hiện đại thuận hơn. Đủ sinh ra 𪡔 và ích trọng 益重, không bỏ chữ ra. Các cách đọc ngữ cảnh/dị thể ghi rõ, không nhận là xác nhận chuyên gia.',
 'Đọc chữ cuối cột7 và 15 chữ đầu cột8: 16 vị trí. Đốc 篤, tận trung 盡忠, kiệt lực 竭力, theo 蹺 theo ảnh. Giữ một lời khuyên đầy đủ, không lấy câu Hãy nhớ tiếp sau vào hàng này.',
 'Đọc 9 chữ cuối cột8 và 15 chữ đầu cột9: 24 vị trí. Liều 料, chịu 𠹾, chết 𣩂, cùng thế gian 共世間. Đủ liều mình cho đến chết vì con và chịu chết như vậy đã được trận; không đổi nội dung lời nguyện.',
 'Đọc 9 chữ cuối cột9 và cột10: 33 vị trí. Đứng 𨅸 (足等), khí 𱤯 (木噐), giới 械, thảy 汰 theo ảnh. Việt in thay thảy, sửa OCR thay thầy. Bốn chữ cuối 爲烝裊昆/Vì chưng nếu con là phần tiếp trang sau; giữ phạm vi và ghi rõ chưa kết câu, không gắn MISSING do xuống trang. Loại nhãn nhà in và số trang 二百七十七.'
]
nums=[[1],[1,2,3],[3,4],[5],[6,7],[7,8],[8,9],[9,10]]
specs=[]
for i,(han,note,cols) in enumerate(zip(nom,notes,nums),1):
 s={'number':i,'han':han,'note':note+' D/E/F=0/0/0 theo đối chiếu nội dung hai ảnh.','columns':cols,'flags':[0,0,0],'label':1,'source_ocr_unresolved':False}
 if i==1:s['viet']='quân nghịch ấy thì cũng cứ ngần quan tướng con định.'
 if i==8:s['viet']='Con hãy đứng gần cờ Người mà đánh giặc cho mạnh, chớ bỏ khí giới bao giờ cho đến khi phá tan được các kẻ thù con thay thảy. Vì chưng, nếu con'
 specs.append(s)
append_page(180,columns,specs,column_counts=[24,24,24,11,24,24,24,24,24,24],evidence_files=['180_candidates.png'],
 contextual=['壞 retained literally, ngần/ngăn readings contextual.','呂/lở and printed Việt lở nên retained.','No independent gold or automatic confidence claim.'])
