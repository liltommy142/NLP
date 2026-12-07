"""Image review of selected unmasked clauses on Han pages 25–42; no guesses for unclear units."""
import hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
byid={r['id']:r for r in json.loads((WORK/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf-8'))}
target=HERE/'decisions.json';decisions=json.loads(target.read_text(encoding='utf-8'));seen={r['id'] for r in decisions}
def add(id,flags,label,note):
    assert id not in seen,id
    r=byid[id];paths=list(dict.fromkeys(p for side in r['images'].values() for p in side))
    decisions.append({'id':id,'cap':r['cap'],'before_text_sha256':hashlib.sha256(json.dumps([r['han'],r['viet']],ensure_ascii=False).encode('utf-8')).hexdigest(),
      'before':{k:r[k] for k in ['han','viet','flags','label','score','status','resolved_source_labels']},'changes':{},'flags':flags,'label':label,
      'note':note,'reviewer':'AI_DIRECT_IMAGE_REVIEW; not an independent human grade',
      'evidence':[{'image':p,'sha256':hashlib.sha256(Path(p).read_bytes()).hexdigest()} for p in paths]});seen.add(id)

clean={
 'C025-026_V344_R073_S01_Y01':'Hán 25–26/Việt 344: đã ghép lại hai phần đầu để giữ bên phải cùng đơn vị; phát nguyên, ngã ba Kiến Thủy, nhánh nam, cầu giao thệ, Xa Lỳ và Tam Vạn tương ứng.',
 'C026-027_V344-345_R074_S01_Y04':'Hán 26–27/Việt 344–345: nước Trấn Ninh từ trái hợp rồi ra cửa biển Quảng Nam tương ứng.',
 'C027_V345_R075_S01_Y02':'Hán 27/Việt 345: sông Na, Quảng Lăng/Kim Tử, hợp thành sông Đà, nước trong đều có.',
 'C027_V345_R075_S01_Y03':'Hán 27/Việt 345: Quỳnh Nhai, Phù Tây, Hảo Tề và Tề Giang bên trái tương ứng.',
 'C029_V346_R083_S01_Y02':'Hán 29/Việt 346: chú nhỏ từ Âu Hà trở lên, đất Sơn Yêu bên phải và Văn Sơn bên trái đều có; tên tục Nôm chưa rõ ở phần 1 không thuộc phần này.',
 'C029-030_V346_R086_S01_Y02':'Hán 29–30/Việt 346: bờ phải qua Đại Lịch thuộc Văn Chấn tương ứng.',
 'C031_V347_R091_S01_Y02':'Hán 31/Việt 347: xuống Hưng Hóa, trái Vị Xuyên, phải Thủy Vĩ tương ứng.',
 'C031-032_V347_R092_S01_Y04':'Hán 31–32/Việt 347: Quả Cảm, Ngọc Chúc, hợp sông Cả Tuyên Quang và hạ lưu tương ứng.',
 'C032-033_V348_R094_S01_Y01':'Hán 32–33/Việt 348: sông Miện, Khai Hóa, Hữu Sào, Tiểu Miện, Đại Miện tương ứng.',
 'C033_V348_R096_S01_Y01':'Hán 33/Việt 348: sông Gâm từ Bảo Lạc, Bạch Thông tụ hội, ở bên trái, tương ứng.',
 'C033_V348_R096_S01_Y02':'Hán 33/Việt 348: trấn sở Tuyên Quang, Ỷ La/Quảng Bố ở phải; Tình Húc, Thiên Đông, Bình Ca ở trái đều có.',
 'C033_V348_R096_S01_Y03':'Hán 33/Việt 348: hạ lưu hợp khe bên trái, Bị Lễ và Tượng Sơn tương ứng.',
 'C036_V349-350_R103_S01_Y01':'Hán 36/Việt 349–350: chi bên trái phát nguyên Tuyên Quang, ngược Cảm Lạc/An Thịnh/Quảng Bạch/Hoa Viên đều có; địa danh Nôm chưa rõ ở phần sau không thuộc phần này.',
 'C036-037_V350_R104_S01_Y02':'Hán 36–37/Việt 350: núi đá hai bên, tảng lớn ngang sông và nước qua trên đá đều tương ứng.',
 'C037-038_V350_R109_S01_Y02':'Hán 37–38/Việt 350: bờ hiểm, đá chắn chia ba lối, nước cao vài trượng, tiếng ầm ầm đều có.',
 'C039_V352_R117_S01_Y02':'Hán 39/Việt 352: ngải tiên, hoa trôi mùa xuân, cá uống nước, vượt Long Môn hóa rồng tương ứng; chỗ trống hành chính ở phần 1 không thuộc phần này.',
 'C039-040_V352_R119_S01_Y02':'Hán 39–40/Việt 352: cây/lá trôi khe ngòi làm tôm cá chết đều có.',
 'C040_V353_R122_S01_Y01':'Hán 40/Việt 353: nhựa độc khi mặt trời lặn và sắc hơi tía rất độc tương ứng.'
}
for id,note in clean.items():add(id,[0,0,0],1,'Đối chiếu ảnh trực tiếp: '+note)
different={
 'C025-026_V344_R073_S01_Y02':'Hán 26/Việt 344: 芒昏 và Mường Bôn không khớp âm tên đang chép; giữ từng nguồn, không coi thiếu/thừa toàn vế.',
 'C026-027_V344-345_R074_S01_Y01':'Hán 26–27/Việt 344–345: 念宇/Nậm Lao khác tên; các mốc ngã ba, Mạnh Hoạch, bên phải và Nậm Anh đều có.',
 'C026-027_V344-345_R074_S01_Y02':'Hán 26–27/Việt 344–345: 南蠻國 được Việt ghi nước ở Nậm Man; giữ khác cách gọi và nhãn không chuẩn, không mất/thừa các chặng còn lại.',
 'C027_V345_R075_S01_Y01':'Hán 27/Việt 345: 萊州 (Lai Châu) nhưng Việt in Mai Châu; giữ từng bản, các chặng và sông Hắc Thủy đều có.',
 'C028_V345_R078_S01':'Hán 28/Việt 345: các địa danh hiện diện đủ nhưng 上祿/Thượng Lạc, 下卯/Hạ Bì cần ghi nhận khác âm; không quy thành thiếu/thừa vế.',
 'C029-030_V346_R086_S01_Y01':'Hán 29–30/Việt 346: 婺珠/Vụ Cầu, 河石/Thạch Hà khác tên/thứ tự; giữ từng nguồn, danh sách chặng vẫn hiện diện.',
 'C030_V346-347_R090_S01_Y01':'Hán 30/Việt 346–347: 元薛/Cang Tiết và 龍泉/Long Truyền khác âm tên trong hai bản; giữ nguồn và nhãn 0, không quy thành thiếu/thừa cả chặng.',
 'C033_V348_R095_S01_Y02':'Hán 33/Việt 348: 疆弩/ Cường Nỗ khác cách đọc đang chép; các mốc Minh Khang, Bình Sa, Cao Đà, ngã ba đều có. Giữ nhãn 0, cần chuyên môn xác nhận tự dạng/địa danh.',
 'C036-037_V350_R105_S01_Y02':'Hán 36–37/Việt 350: các chặng Vạn Nghe/Vạn Khoảng/Xuân Hương và hợp sông có, nhưng 疆弩/Cường Nỗ còn khác âm đang chép; giữ nhãn 0, không ghi thiếu/thừa toàn vế.',
 'C040_V353_R122_S01_Y02':'Hán 40/Việt 353: 煎 (nấu/sắc) được Việt ghi cắt lấy nhựa; giữ khác hành động bằng nhãn 0, không sửa câu in. Các chi tiết chứa lọ, tẩm tên, bắn thú đều có.',
 'C041_V353_R127_S01':'Hán 41/Việt 353: 祥峒 so với sách Tường Phù khác địa danh/đơn vị; ma cà rồng, ban ngày làm việc/phục dịch và ra vào đều có.',
 'C042_V353_R131_S01':'Hán 42/Việt 353: 彷彿見蹶仆 (phảng phất thấy đổ ngã) được Việt ghi như có tiếng đổ ngã; khác giác quan, nhãn 0. Đánh bằng gậy và tiếng bọ hung ở cuối đều có.'
}
for id,note in different.items():add(id,[0,0,0],0,'Đã mở ảnh; khác nghĩa/tên, không phải thiếu/thừa toàn vế: '+note)
add('C032-033_V348_R094_S01_Y03',[0,1,0],0,'Hán 32–33/Việt 348: Việt có về phía bên phải ở cuối danh sách Bình Hành/Vô Điếm/hàng Mai, Hán không có ở vế này; 右邊 thuộc đầu sông 龍安江 sau đó. ADDITION trong phạm vi cặp, giữ lỗi quy chiếu nguồn; còn khác tên 平綱/Bình Hành.')
add('C033_V348_R095_S01_Y01',[1,0,0],0,'Hán 33/Việt 348: 右邊 đứng đầu sông 龍安江, nhưng Việt chỉ Sông Yên Long; chữ bên phải đã in ở câu trước. OMISSION trong phạm vi cặp, còn khác thứ tự tên 龍安/Yên Long. Không sửa lời bản dịch.')
add('C036-037_V350_R104_S01_Y03',[0,1,0],0,'Hán 36–37/Việt 350: (sông Gâm) là lời giải thích thêm ở Việt, không nằm trong vế Hán 金沙河 này. Các tên và hợp lưu còn lại có đầy đủ.')
add('C037-038_V350_R109_S01_Y01',[0,1,0],0,'Hán 37–38/Việt 350: Việt thêm (phát nguyên từ châu Ninh Viễn, tỉnh Vân Nam), Hán dẫn Sơn đường tứ khảo ở câu này chỉ nêu An Nam/Gia Hưng/huyện Mông. Giữ phần thêm đúng bản in, ADDITION=1.')
add('C031-032_V347_R092_S01_Y01',[None,None,0],None,'Đã mở Hán 31–32/Việt 347: 其左邊江 và Sông này có quy chiếu khác phạm vi, liên quan chữ về bên trái ở câu Việt trước. Chưa chốt hai cờ khi chưa xử lý chắc quy chiếu; không tự coi là chuẩn.')
add('C040-041_V353_R123_S01_Y02',[None,None,0],None,'Đã mở Hán 40–41/Việt 353: tên 禹餘糧 được dịch củ nâu. Chưa có căn cứ chuyên môn xác nhận tên cây này trong văn cảnh cổ; giữ bất định thay vì tự gắn chuẩn.')
target.write_text(json.dumps(decisions,ensure_ascii=False,indent=2),encoding='utf-8')
(HERE/'boundary_fixes.json').write_text(json.dumps([{'parent_id':'C025-026_V344_R073_S01','change':'Remove first cut; merge original parts 1–2.','han_pages':[25,26],'viet_pages':[344],'reason':'Vietnamese bên phải occurs before the place-name phrase; Chinese 右道 begins the next unit. Merging prevents a new cross-pair mismatch caused by splitting.','row_delta':-1}],ensure_ascii=False,indent=2),encoding='utf-8')
print('Review journal:',len(decisions),'records; 36 additions; one split boundary removed.')
