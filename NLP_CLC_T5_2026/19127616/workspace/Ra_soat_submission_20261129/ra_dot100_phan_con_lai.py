"""Explicit image readback results for the selected100; preserves unresolved Nom."""
import json,hashlib,copy
from pathlib import Path
P=Path(__file__).resolve().parent;W=P.parent;B=P/'dot_100_234'
def read(p):return json.loads(p.read_text(encoding='utf8'))
def save(p,o):p.write_text(json.dumps(o,ensure_ascii=False,indent=2),encoding='utf8')
manifest=read(B/'manifest.json');rows=read(W/'Cai_tien_quy_trinh/candidates.json');by={r['id']:r for r in rows};journal=read(P/'decisions.json');existing={d['id'] for d in journal}
# Exact corrections supplied after source-page viewing; no inference engine.
fix={
'Cap03.237.2':[('dã dính','đã dính'),('mấu lại','máu lại')],
'Cap03.237.5':[('sẵn,.','sẵn,')],
'Cap03.237.7':[('cẩy Câu-rút','cây Câu-rút')],
'Cap03.237.8':[('đí gì','đi gì'),('đỉnh sắt','đinh sắt')],
'Cap03.239.4':[('những kề','những kẻ')],
'Cap03.240.3':[('Ơon cũng','Con cũng')],
'Cap03.240.7':[('Bao-li- xi-ta','Bao-ti-xi-ta')],
'Cap03.240.8':[('kínH','kính'),('Tổ tông, - cùng','Tổ tông, cùng')],
'Cap03.240.10':[('Tứ vì đạo','Tử vì đạo')],
'Cap03.240.11':[('Vít vồ','Vít vô')],
'Cap03.243.2':[('Hề ai','Hễ ai'),('tô hợp?','tô hợp')],
'Cap03.245.6':[('thầm thiết','thảm thiết')],
'Cap03.245.7':[('ăm Người','ẵm Người')],
'Cap03.247.2':[('Miột là','Một là')],
'Cap03.248.1':[('~<x. 4x. ','')],
'Cap03.248.3':[('đốc lòng','dốc lòng')],
'Cap03.248.5':[('Giê- su','Giê-su')],
}
replace={
'Cap03.240.6':'Vì vậy, Ngày Nhất Lễ Lạy thì kính chín Đấng Thánh Thiên Thần.',
'Cap03.241.2':'ĐOẠN THỨ NĂM MƯƠI\nDạy cách phải cậy công nghiệp các Thánh Thiên Thần và các Thánh mà nguyện ngắm.\nNếu mà con muốn cho các Thánh Thiên Thần và các Thánh Nam Nữ ở trên trời bênh vực phù hộ cho con thì nên cứ hai cách sau này: Cách thứ nhất, là con phải thờ lạy Đức Chúa Cha và dâng cho Người những lời các Đấng ở trên trời hằng ngợi khen Người, lại bày ra trước mặt Người những sự khó nhọc, sự bắt bớ cùng những',
'Cap03.243.1':'ĐOẠN THỨ BỐN MƯƠI CHÍN\nDạy một hai lẽ cho kẻ có tội được trông cậy Đức Bà là thể nào.',
'Cap03.244.4':'Sau hết, con sẽ dâng cho Đức Mẹ những sự khốn khó Con Người đã phải chịu cho con được rỗi linh hồn, mà xin Người phù hộ cho con được dùng những ơn ấy nên cho sáng danh và cho cam lòng Con Người rất yêu dấu dường ấy.',
'Cap03.247.6':'ĐOẠN THỨ BỐN MƯƠI TÁM\nDạy về sự cậy công nghiệp Rất Thánh Đức Bà mà nguyện ngắm là thể nào.',
'Cap03.248.6':'ĐOẠN THỨ BỐN MƯƠI BẢY\nDạy một hai lẽ khác cho được nguyện ngắm.',
}
final_han={
'Cap03.243.1':'段次𦊚𨒒𠃩𠰺没台理朱几固罪特𢚸恩德妃𱺵体𱜢',
'Cap03.246.2':'吏𥚤𥚄德主支秋𱺵主衆碎',
'Cap03.247.2':'功業𠊚𱺵功重無窮',
'Cap03.247.6':'段次𦊚𨒒𠔭𠰺𧗱事恩功業慄聖德妃麻願吟𱺵体𱜢',
'Cap03.248.6':'段次𦊚𨒒𦉱𠰺没台理恪朱特願吟',
}
page_notes={
237:'Ảnh trình bày năm cảnh: lột áo, mão gai, đóng đinh, kéo tay, dựng Câu-rút. OCR Nôm có nhiều chữ thường Hán hoá sai và ranh giới sai; cần chép lại từng cảnh. Dòng5/6 và7/8 là các vế bị ngắt, cần nối sau khi phục hồi nguồn.',
239:'Đối chiếu đoạn lịch kính các Thánh, An-tôn/Mi-ghê và lời cầu Giu-se. Giữ âm tên theo bản Việt; raw Nôm phải phục hồi cả tên và các chữ chỉ cầu xin/thiếu thốn. Câu đầu/cuối nối trang, không phải lỗi MISSING của bản dịch.',
240:'Đọc phần giúp con/chừa nết xấu/phù hộ mong sinh thì và lịch các ngày trong tuần. Có số chú thích8 tại Lễ Lạy; cần tách khỏi nội dung. Raw Nôm lẫn tiêu đề chạy/rác và mất chữ Nôm, chưa thể chốt.',
241:'Nguồn có tiêu đề50 và phụ đề rõ, OCR Việt hỏng toàn dòng tiêu đề. Đã khôi phục Việt; phần Nôm và ranh giới Cách thứ nhất còn cần chép. Không quy lỗi OCR tiêu đề thành ADDITION/MISSING của bản dịch.',
242:'Đọc hai đoạn lòng Đức Mẹ/chín tháng và Thứ hai/quan thầy cầu bầu; phần cuối mạch hằng chảy ra nối trang. Raw Nôm chưa bảo toàn các chữ Mẹ, kính mến, câu bầu nên chưa đủ điều kiện chốt.',
243:'Đọc tiêu đề49, hai hình ảnh bình xạ hương/tô hợp và sức lửa. Chỉ số chú thích7 không thuộc câu. Dòng tiêu đề được chép riêng; các dòng nội dung còn cần phục hồi nguồn Nôm trước khi gắn cờ lỗi.',
244:'Ảnh Việt kết thúc dường ấy và có hoa văn trang trí; rác cuối không phải chữ. Các đoạn xin nài/kính mừng/Mẹ cầu bầu/ơn rỗi hồn tương ứng theo trang nhưng raw Nôm chưa được xác nhận từng chữ.',
245:'Đọc các nhân đức/công nghiệp, cưu mang chín tháng, sinh và nằm máng cỏ, sữa/ẵm/hôn kính. Sửa thảm thiết/ẵm theo ảnh. Không coi giọng văn cổ rầy/cả thể là lỗi. Cần chép nguồn Nôm trước khi chốt.',
246:'Đọc thờ lạy Cha/Giê-su và hai sự: tình yêu trước đời đời, ơn/chức/việc lành. Chốt riêng câu thờ lạy Giê-su; các câu dài còn raw Nôm sai chữ, chưa chốt.',
247:'Đọc hai sự công nghiệp/cả sáng, cầu xin và tiêu đề48. Chốt riêng câu công nghiệp ngắn và tiêu đề/phụ đề. Các đoạn dài chưa chép đủ Nôm.',
248:'Đọc danh Cha/dấu máu/ý chịu khó/tạ ơn/nhịn nhục và tiêu đề47. Loại rác trước danh, sửa dốc lòng. Chốt tiêu đề/phụ đề theo ảnh; các câu dài còn cần chép Nôm.',
249:'Chỉ xử lý dòng1 thuộc danh sách100: Giê-su đi mà đánh đòn/quát tháo/nhạo cười/kéo lôi. Câu bắt đầu từ trang kế theo thứ tự sách. Không xử lý các dòng249.2 trở đi ngoài phạm vi đợt.',
}
triage=[]
for ident in manifest['row_ids']:
 if ident in existing:continue
 r=by[ident];p=r['source_pages']['han'][0];v=replace.get(ident,r['viet'])
 for old,new in fix.get(ident,[]):
  assert old in v,(ident,old);v=v.replace(old,new)
 h=final_han.get(ident,r['han']);done=ident in final_han
 paths=list(dict.fromkeys(t for ps in r['images'].values() for t in ps))
 d=dict(id=ident,cap='Cap_03',reviewed_on='2026-11-30',reviewer='AI direct image review, user authorized',review_method='AI_DIRECT_IMAGE_TRANSCRIPTION' if done else 'AI_VISUAL_TRIAGE_VIET_READBACK_NOM_NOT_FINAL',application_basis='Both paired source images opened; exact text/decisions explicitly supplied.',before_text_sha256=hashlib.sha256(json.dumps([r['han'],r['viet']],ensure_ascii=False).encode()).hexdigest(),before={k:r.get(k) for k in ['han','viet','flags','label','score','status','resolved_source_labels']},changes=dict(han=h,viet=v,source_ocr_unresolved=not done,manual_nom_image_review=done,score=None,score_type='AI_IMAGE_REVIEW_NO_AUTOMATIC_SCORE',judgement_confidence='AI_VISUAL_CONTEXTUAL_NOT_INDEPENDENT_GOLD',source_review_stage='FULL_ROW_TRANSCRIBED' if done else 'VIET_READBACK_DONE_NOM_TRANSCRIPTION_PENDING'),flags=[0,0,0] if done else [None,None,0],label=1 if done else None,note=page_notes[p]+(' Đã tự chép đủ dòng ngắn theo ảnh, hai vế khớp.' if done else ' Đã đọc ảnh để xác nhận cần sửa; chưa chép đủ từng chữ Nôm, giữ pending. Không coi lượt rà sơ bộ này là chốt OCR/nhãn.'),evidence=[dict(image=t,sha256=hashlib.sha256(Path(t).read_bytes()).hexdigest()) for t in paths])
 journal.append(d);triage.append(dict(id=ident,source_final=done,viet_changed=v!=r['viet'],page=p,note=d['note']))
save(P/'decisions.json',journal);save(B/'readback_results.json',triage)
print('New decisions:',len(triage),'including finalized',sum(x['source_final'] for x in triage),'and Vietnamese corrections',sum(x['viet_changed'] for x in triage))
