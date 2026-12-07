"""Append decisions after directly opening both source images; preserve source wording."""
import hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent;WORK=HERE.parent
rows={r['id']:r for r in json.loads((WORK/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf-8'))}
target=HERE/'decisions.json';journal=json.loads(target.read_text(encoding='utf-8'));seen={r['id'] for r in journal}
def add(id,flags,label,note):
    assert id not in seen,id
    r=rows[id];paths=list(dict.fromkeys(p for side in r['images'].values() for p in side))
    journal.append({'id':id,'cap':r['cap'],'before_text_sha256':hashlib.sha256(json.dumps([r['han'],r['viet']],ensure_ascii=False).encode('utf-8')).hexdigest(),
      'before':{k:r[k] for k in ['han','viet','flags','label','score','status','resolved_source_labels']},'changes':{},'flags':flags,'label':label,
      'note':note,'reviewer':'AI_DIRECT_IMAGE_REVIEW; not an independent human grade',
      'evidence':[{'image':p,'sha256':hashlib.sha256(Path(p).read_bytes()).hexdigest()} for p in paths]});seen.add(id)

clean={
 'C049-050_V358_R158_S01_Y02':'Hán 50/Việt 358: một loại mềm nát như đất, tên nê lục, đều có. Lỗi tên tác giả ở phần 1 không lan sang phần này.',
 'C050_V358_R159_S01_Y02':'Hán 50/Việt 358: nấu thành đồng, trăm cân không quá 36 quan đều có.',
 'C050_V358_R159_S01_Y03':'Hán 50/Việt 358: không nấu thì là lục, trăm cân 45 quan tương ứng.',
 'C051_V359_R166_S01_Y01':'Hán 51/Việt 359: Chính Trình, Đàn Tổng, Hạ Tổng thuộc châu Mộc, Xa Văn Mang cai quản tương ứng.',
 'C051_V359_R166_S01_Y04':'Hán 51/Việt 359: các người vừa kể làm phụ đạo quản suất dân châu; Việt cụ thể hóa thành 3 tên từ danh sách ngay trước, không thêm một đối tượng mới.',
 'C052_V359_R169_S01_Y01':'Hán 52/Việt 359: Mai Sơn 10 ngày, Cầm Nhân Tuần, 3 động đều có.',
 'C052_V359_R169_S01_Y03':'Hán 52/Việt 359: thổ sản vỏ đay tương ứng.',
 'C052_V359_R169_S01_Y04':'Hán 52/Việt 359: Trình Cát thuộc Mai Sơn, 11 ngày đường tương ứng.',
 'C053_V360_R173_S01_Y02':'Hán 53/Việt 360: hang cá, cá vô số, dân lấy không hết đều có.',
 'C057-058_V362_R194_S01_Y01':'Hán 57/Việt 362: săn bắt, trên rừng nhiều thịt dưới nước nhiều cá tương ứng.',
 'C057-058_V362_R194_S01_Y02':'Hán 57–58/Việt 362: Luân Châu 19 ngày, Cầm Nhân Thanh, 3 động, núi rừng/đồng điền, dân ít, sáp vàng/sa nhân đều có.',
 'C058_V362_R197_S01_Y02':'Hán 58/Việt 362: Quảng Lăng, thổ âm Mường La tương ứng; số thôn khác ở phần trước không thuộc phần này.',
 'C059-060_V363_R203_S01_Y02':'Hán 59/Việt 363: Quỳnh Vũ đem hiểu từ, dụ dân và báo nội địa tương ứng. Dấu (?) của bản Việt được giữ như dấu biên tập, không coi là một vế nội dung thêm.',
 'C059-060_V363_R203_S01_Y03':'Hán 60/Việt 363: Đèo Chính Ban, Đèo Chính Quang, Nông Văn Tang và dân nguyện về bản trấn/nộp thuế dịch đều có.',
 'C060_V363_R204_S01_Y01':'Hán 60/Việt 363: được chỉ khen, thuế ba châu làm ngụ lộc, chỉ có hư danh tương ứng. Chú chữ nhỏ ở bản Hán thuộc đơn vị khác, không trộn vào phần này.',
 'C061-062_V364_R211_S01_Y03':'Hán 61–62/Việt 364: canh ba, ngón chân cái vào mũi, bay vào nhà người làm ma tương ứng.',
 'C061-062_V364_R211_S01_Y04':'Hán 62/Việt 364: canh năm bay về, hỏi không biết đều có; Việt nói rõ việc đêm trước theo quy chiếu câu ngay trước.',
 'C064-065_V365_R220_S01_Y01':'Hán 64/Việt 365: Thủ Pháp đến Xẻ Đồng, một canh rưỡi, đất khá hiểm tương ứng.',
 'C065-066_V366_R223_S01_Y03':'Hán 65/Việt 366: lội dọc khe Hòa tới dưới ngàn Lục, một canh, đất hơi hiểm cạnh ruộng phẳng đều có.',
 'C065-066_V366_R223_S01_Y04':'Hán 65–66/Việt 366: vượt núi Chống Trụ một canh, rất cao/hiểm, đường dài và không nước đều có. Chữ chú nhỏ đặt chật được giữ đúng chuỗi chép hiện có.',
 'C066_V366_R224_S01_Y02':'Hán 66/Việt 366: Nhan Tranh, Bãi Sàng, thôn Lãm, canh rưỡi và đất/nước hơi hiểm/độc đều có.',
 'C068_V368_R233_S01_Y03':'Hán 68/Việt 368: vượt năm trùng đỉnh núi, dưới chân núi, hai canh, núi hiểm không nước, cộng một ngày đóng lại đều tương ứng.',
 'C068-069_V368_R234_S01_Y03':'Hán 69/Việt 368: ngàn Thung, hai canh, đường hơi phẳng/nước hơi độc, tổng ngày và đóng lại tương ứng.'
}
for id,note in clean.items():add(id,[0,0,0],1,'Đối chiếu ảnh trực tiếp: '+note)
different={
 'C046_V356_R148_S01_Y02':'Hán 46 ghi 不下千餘人 (không dưới hơn nghìn), Việt 356 in gần ngàn người. Còn đủ 8 thôn, thượng lưu Mã, Mộc 6 ngày/Mã Nam 3 ngày; đây là khác lượng, không mất toàn vế.',
 'C048-049_V357_R154_S01_Y01':'Hán 48 ghi 阮仲銑, Việt 357 in Nguyễn Trọng Hoành; giữ hai nguồn, ghi khác tên. Tán lý cũ, ủy Xa Văn Khoa, Mộc châu, thu riêng thuế Trình mường đều có.',
 'C049-050_V358_R158_S01_Y01':'Hán 49 ghi 范大成, Việt 358 in Phạm Thành Đại; tên đảo thứ tự. 綠銅之苗 được dịch Lục là màu của đồng, khác nghĩa mầm/quặng với màu. Giữ lời bản in; không tự sửa thành tên quen thuộc.',
 'C051_V359_R166_S01_Y02':'Hán 51 ghi 咸恒, Việt 359 in Hàm Bằng; còn đủ động/châu Mã Nam/Xa Văn Ôn, ghi khác tên, không gán thiếu/thừa vế.',
 'C051_V359_R166_S01_Y03':'Hán 51 ghi 呈廊, Việt 359 in Trình Sàng; còn đủ động/châu Đà Bắc/Xa Văn Khoa, ghi khác tên.',
 'C053_V360_R173_S01_Y03':'Hán 53 ghi 存齊峒, Việt 360 in động Hiếu Tề; tên khác. Mỏ Yết Ong, vàng, khách Bắc mở xưởng luyện và thuế một dật hai lạng đều có.',
 'C058_V362_R197_S01_Y01':'Hán 58 đọc 十三村但 (13 thôn/đãn), Việt 362 in 43. Giữ từng nguồn, ghi sai khác con số. Sáu thôn Mường Sơn, xuống Mã Hà, dẫn thổ sản ở trên đều có.',
 'C061_V364_R207_S01_Y02':'Hán 61 林木 (cây rừng), Việt 364 in gỗ lim, hẹp/khác loại gỗ. Hai huyện, ruộng màu mỡ bằng phẳng và mỏ bạc hạ lộ đều có.',
 'C062_V364_R212_S01':'Hán 62 ghi 阮金討, Việt 364 in Nguyễn Kim Thao; giữ khác tên. Thủy Vĩ, 18 ngày, đồn Ngòi Bô đều có.',
 'C063-064_V365_R217_S01':'Hán 63 ghi 保義隘, Việt 365 in ải Nghĩa Bảo, đảo thứ tự tên. Văn Bàn/Ngọc Uyển/Khánh Yên/Trấn Giang, hai trạm và giao phụ đạo đều có.',
 'C068-069_V368_R234_S01_Y02':'Hán 68–69 nói xuống/quanh chân núi rồi đến thôn 松籠; Việt 368 ghi quanh chân núi Tùng Lung, không biểu đạt rõ đến thôn. Ghi khác quy chiếu địa điểm bằng nhãn 0, không coi mất cả chặng; hai canh và địa hình/nước đều có.'
}
for id,note in different.items():add(id,[0,0,0],0,'Đã mở hai ảnh; khác nghĩa/tên: '+note)
extra={
 'C048-049_V357_R154_S01_Y02':'Hán 48 chỉ có Canh Dần–Ất Mùi, Việt 357 thêm (1770 - 1775); ADDITION=1. Đồng thời Hán 六十七 (67) và Việt 6-7 tấm khác số, không tự sửa bản in.',
 'C048-049_V357_R154_S01_Y03':'Hán 48 chỉ ghi Bính Thân/Đinh Dậu, Việt 357 thêm (1776-1777); ADDITION=1; giao Xa Văn Ôn thu thuế và không nộp tương ứng.',
 'C048-049_V357_R154_S01_Y04':'Hán 48–49 chỉ ghi Mậu Tuất, Việt 357 thêm (1778); ADDITION=1; ba Mường/10 hốt/10 tấm/kinh/Hộ phiên đều có.',
 'C051_V358_R163_S01_Y02':'Hán 51 chỉ 極笑連呼 (cười lớn, liên tục gọi), Việt 358 thêm nói tục, nói bẩn luôn mồm. Chuyện thần thích lời tục đã ở câu trước; ghi phần diễn giải thêm trong phạm vi cặp này.',
 'C053_V360_R173_S01_Y01':'Hán 53 nêu tên 啞泉, Việt 360 thêm chú giải (suối câm). Giữ nguyên phần giải thích bản dịch, ADDITION=1; uống lầm mất tiếng tương ứng.',
 'C059-060_V363_R203_S01_Y01':'Hán 59–60 ghi Tân Mão, Việt 363 thêm (1771); ADDITION=1. Còn khác họ 阮/Vũ và tên 銑/Hoành; không sửa lời nguồn.',
 'C061_V364_R207_S01_Y01':'Hán 61 ghi Tân Mão, Việt 364 thêm (1771); ADDITION=1. Nghĩa Huy/Đăng Khoa/Sầm Quản và chia quản dân hai tổng đều có.',
 'C068_V368_R232_S01_Y01':'Đã mở Hán 68 và Việt 368: đơn vị Hán hiện có bắt đầu bằng chú địa hình rồi qua đò, Việt có thêm Bãi Thủ ở đầu. Ranh giới này đã có trong cặp gốc trước tách; không biến phần thêm thành câu chuẩn chỉ vì các chặng sau khớp.'
}
for id,note in extra.items():add(id,[0,1,0],0,'Đối chiếu ảnh, định vị ADDITION: '+note)
add('C059_V363_R202_S01_Y03',[1,0,0],0,'Hán 59 có 衣服言語錯雜北俗 (áo quần/ngôn ngữ pha tục phương Bắc), Việt 363 chuyển ngay từ không biết đời nào sang Năm Tân Mão. OMISSION=1; không thêm lời dịch tự viết vào bản in.')
add('C056-057_V361_R190_S01_Y02',[1,0,0],0,'Hán 56–57 ghi 犀角 (sừng tê), Việt 361 chỉ in tê giác, không nêu bộ phận sừng trong danh sách hàng. Ghi thiếu chi tiết 角; ngà voi, nhung hươu và vỏ quế vẫn có.')
add('C061-062_V364_R211_S01_Y02',[1,0,0],0,'Hán 61 白日耕作應役 nêu cả cày cấy và ứng dịch; Việt 364 chỉ nói cày cấy làm ăn mọi việc, không thể hiện nghĩa phục dịch. Ghi thiếu chi tiết ứng dịch, giữ câu in.')
target.write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf-8')
print('Journal records:',len(journal))
