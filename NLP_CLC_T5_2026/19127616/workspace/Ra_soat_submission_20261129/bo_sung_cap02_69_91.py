"""Direct image review of the later itinerary; no automatic dictionary grading."""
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
 'C069-070_V369_R237_S01_Y01':'Hán 69–70/Việt 369: xuyên dải núi đá, Hát Cần, hai canh rưỡi, đất phẳng/nước hơi lành đều có.',
 'C069-070_V369_R237_S01_Y03':'Hán 69–70/Việt 369: Đồng An, châu Việt, Trình Đông; hai canh rưỡi/hai canh, địa hình/nước và tổng ngày tương ứng.',
 'C070_V369_R238_S01_Y01':'Hán 70/Việt 369: ngàn Đông, suối Cầu Triều, đường hơi hiểm/nước hơi độc tương ứng.',
 'C070_V369_R239_S01_Y01':'Hán 70/Việt 369: ngàn Trúc, đường hơi phẳng/nước lành, hai canh tương ứng.',
 'C070_V369_R239_S01_Y03':'Hán 70/Việt 369: châu Mai Sơn hai canh rưỡi; khe Mộc/Bãi Mộc hai canh; các chú địa hình/nước và tổng ngày đều có.',
 'C070_V369_R239_S01_Y04':'Hán 70/Việt 369: Sơn La, kẻ Trình, bốn canh rưỡi, các chú địa hình/nước và tổng ngày tương ứng.',
 'C071_V370_R241_S01_Y01':'Hán 71/Việt 370: Khe Thần, canh rưỡi, đường hơi phẳng/nước độc đều có.',
 'C071_V370_R241_S01_Y02':'Hán 71/Việt 370: xuyên rừng, Bái Dương, ba canh, đất phẳng/nước lành, tổng ngày và đóng lại tương ứng.',
 'C071_V370_R243_S01_Y04':'Hán 71/Việt 370: Mường Quay, một canh, đường hiểm/ít nước và tổng ngày đều có. Mức 少險 được Việt lược nhẹ thành hiểm, chưa thấy mất một vế nội dung.',
 'C074_V371-372_R252_S01_Y03':'Hán 74/Việt 372: ngàn Bang đến Long Cốc một canh; đất hiểm/nước độc và tổng ngày tương ứng.',
 'C075_V372_R256_S01_Y01':'Hán 75/Việt 372: ngàn Dương/khe Dương, đèo Ái Lương, hai canh, đất hiểm/nước độc đều có.',
 'C075_V372_R256_S01_Y04':'Hán 75/Việt 372: vào châu Phù Hoa, đất hơi phẳng/nước hơi lành tương ứng.',
 'C075_V372-373_R257_S01_Y01':'Hán 75/Việt 372: xuyên rừng, Trình Hoa, canh rưỡi, đất phẳng/nước hơi độc và tổng ngày tương ứng.',
 'C075-076_V373_R258_S01_Y01':'Hán 75–76/Việt 373: khe Bia, núi Hồ, cánh Bia, bờ Đà/bãi Đà, ba canh, đất hơi phẳng/nước hơi độc đều có.',
 'C076_V373_R259_S01_Y02':'Hán 76/Việt 373: lên ngàn Dung, đường hiểm trở tương ứng.',
 'C078_V374_R266_S01_Y01':'Hán 78/Việt 374: Thượng Bằng La hai canh, ngòi Lao/bến Chùa hai canh rưỡi, các chú địa hình/nước/tổng ngày đều có.',
 'C078_V374-375_R267_S01_Y01':'Hán 78/Việt 374: đèo Ích hai canh rưỡi, động Bánh hai canh, các chú đất/nước và tổng ngày đều có.',
 'C078-079_V375_R268_S01_Y02':'Hán 79/Việt 375: quanh núi xuyên rừng, sách Hạ Lộ, bốn canh rưỡi, đường hơi phẳng/nước hơi độc và tổng ngày đều có.',
 'C079_V375_R270_S01_Y02':'Hán 79/Việt 375: đèo Bút/đèo Tổn/Tạm Lâu đều một canh rưỡi, các chú địa hình/nước và tổng ngày đều có.',
 'C081_V376_R276_S01_Y01':'Hán 81/Việt 376: thượng lưu Thao, Bắc Thán/Bắc Sát, ngoài Mường Phúc/Chiêu Tấn, Xá Bản, ba canh, hiểm/nước độc đều có.',
 'C082_V377_R280_S01_Y02':'Hán 82/Việt 377: núi Ngũ Lão xuống trạm Tụ, hai canh rưỡi, đất hơi hiểm/nước hơi độc và tổng ngày tương ứng.',
 'C082_V377_R282_S01_Y01':'Hán 82/Việt 377: bãi Đãi/động Bằng, canh hai rưỡi; đường lớn chân núi/Quảng Phương hai canh; chú đất/nước và tổng ngày đều có.',
 'C082-083_V377-378_R283_S01_Y01':'Hán 82–83/Việt 377: động Nội/suối Nội hai canh, rừng quang/Hồng Lĩnh ba canh, chú đất/nước và tổng ngày tương ứng.',
 'C084_V379_R290_S01_Y01':'Hán 84/Việt 379: sách Thúy Doanh, hai canh rưỡi, đất phẳng/nước hơi độc/tổng ngày đều có.',
 'C086_V379-380_R295_S01_Y03':'Hán 86/Việt 380: ngàn Tam Thiên, hai canh, đường hiểm/không nước tương ứng.',
 'C087_V380-381_R302_S01_Y02':'Hán 87/Việt 381: Kim Quy hai canh, Trình Cùng hai canh rưỡi, các chú đất/đường/nước và tổng ngày đều có.',
 'C087-088_V381_R304_S01_Y01':'Hán 87/Việt 381: núi Vạn Sơn Ông, ba canh, hiểm/không nước tương ứng.',
 'C087-088_V381_R304_S01_Y03':'Hán 87–88/Việt 381: đất Lao Lung, một canh rưỡi, hiểm/nước độc/tổng ngày đều có.',
 'C088_V381_R305_S01_Y01':'Hán 88/Việt 381: rừng mây hai canh, bến Thần, núi đá/Trình Cộ ba canh rưỡi; các chú hiểm/nước và tổng ngày đều có.',
 'C089_V382_R310_S01_Y02':'Hán 89/Việt 382: thôn Cam đến Lộng, hai canh, đường hơi hiểm/tổng ngày tương ứng.',
 'C090_V382_R313_S01_Y02':'Hán 90/Việt 382: Băng/Hỗn Táp/trại Lộ/thôn Mã, ba canh rưỡi, đường hiểm/nước độc/tổng ngày đều có.',
 'C090_V383_R315_S01_Y03':'Hán 90/Việt 383: Sơn Trà Trình, cộng một ngày, đóng lại tương ứng.',
 'C091_V383_R318_S01_Y02':'Hán 91/Việt 383: Yên Trường đến Trình Hằng/hội chính đạo 13 ngày, Mường Ích 6 ngày, Mường Thanh 5 ngày, tổng 24 ngày tương ứng.'
}
for id,note in clean.items():add(id,[0,0,0],1,'Đối chiếu ảnh trực tiếp: '+note)
add('C082_V377_R280_S01_Y01',[0,0,0],0,'Hán 82 步行 là đi bộ sau 核錦, Việt 377 in cây Cẩm Bộ, ghép Bộ vào địa danh và không diễn đạt cách đi. Giữ lời bản in, ghi khác phân tích nghĩa bằng nhãn 0; khe Thu/hai canh/chú địa hình nước vẫn có.')
add('C088_V381_R306_S01_Y02',[0,0,0],0,'Hán 88 入芒淋 là vào Mường Lâm, Việt 381 thực in đi quanh rừng và Mường Lâm, không phải lỗi OCR thiếu chữ o. Giữ chữ và đúng nguồn, ghi sai khác quan hệ đi vào bằng nhãn 0. Các chặng/số canh/chú đất nước đều có.')
add('C089_V382_R310_S01_Y01',[0,0,0],0,'Hán 89 太平市, Việt 382 in Thái Bình Cân, khác tên/cách gọi thị; các chặng Khang Chính/Trình/Trình Ban, hai canh và hiểm/nước độc đều có. Không sửa bản in theo tên đoán.')
add('C090_V383_R315_S01_Y01',[0,0,0],0,'Hán 90 chú 水少平, Việt 383 in nước hơi lành. Giữ chữ 平 hiện có và ghi khác nghĩa chú thích, không tự đổi thành 良; còn đủ Hỗn Mã/thôn Trình/thôn Đãi/ba canh/tổng ngày.')
add('C081-082_V377_R279_S01_Y02',[1,0,0],0,'Hán 81–82 đến 昭晉州呈 (Trình/châu lỵ Chiêu Tấn), Việt 377 chỉ ghi vào châu Chiêu Tấn; bỏ chi tiết 呈. Ghi thiếu phạm vi địa điểm, còn suối Đá/Mường Thu/non Nàng/số canh/chú đất nước đều có.')

# These rows have matched clause inventory but unresolved readings of Nôm names.
# Complete flags alone must not convert an uncertain final alignment label to 1.
uncertain={
 'C070-071_V369-370_R240_S01_Y02':'芒花 so với Mường Bấc; đã thấy các chặng/ngày/chú địa hình nước đủ, nhưng chưa xác nhận chữ tên địa phương.',
 'C074_V371-372_R252_S01_Y02':'顏蔘 so với đồi Sâm; các chặng/số canh và chú địa hình nước đủ, nhưng chữ chỉ địa hình/âm Nôm chưa chốt.',
 'C074-075_V372_R255_S01_Y02':'岩輔帶 so với đèo Bò Đái; đường hiểm/không nước đủ, cần xác nhận chữ Nôm tên đèo.',
 'C074-075_V372_R255_S01_Y03':'我台 so với Ngã Hai; từ điển có 台 đọc hai nhưng chưa giải quyết 我/Ngã trong địa danh, các chặng/canh/chú đất nước đủ.',
 'C075_V372_R256_S01_Y03':'磬泰 so với Hinh Thái; chưa xác nhận mã chữ đầu/tên riêng, số canh/địa hình/nước đủ.',
 'C076_V373_R259_S01_Y03':'唪 so với Bon; chưa xác nhận âm địa phương của chữ nguồn, còn đủ rừng to/suối/một canh/đất hiểm/nước độc.',
 'C076_V373_R259_S01_Y04':'唪 so với Bon; chưa xác nhận âm địa phương, còn đủ lên núi/vào Mường/canh rưỡi/chú đường nước/tổng ngày.',
 'C090_V383_R315_S01_Y02':'友始/庸 so với Hữu Thuy/Phố và chữ Nôm Bờ Bọ; không ép âm tên theo từ điển thiếu mục. Danh sách chặng/canh/tổng ngày đều có, nhãn cuối giữ chưa xác định.'
}
for id,note in uncertain.items():add(id,[0,0,0],None,'Đã mở hai ảnh, kiểm đủ các vế nhưng chưa chốt tương ứng tên: '+note)
target.write_text(json.dumps(journal,ensure_ascii=False,indent=2),encoding='utf-8')
print('Journal records:',len(journal))
