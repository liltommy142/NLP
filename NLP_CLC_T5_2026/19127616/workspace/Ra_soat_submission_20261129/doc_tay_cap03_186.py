"""Read Nôm186 / Việt147; remove leading OCR noise, preserve page continuations."""
import json
from pathlib import Path
from ghi_doc_tay import append_page
H=Path(__file__).resolve().parent
columns=[
 '意德主𡗶定料否平仍几稱命𠫾塘仁德庄固據事煒焵慪尾',
 '㐌𧡊𥪞𢚸没台欺没據理些㐌𠰺畧尼朱特察命㐌添益声灵',
 '𱺵包饒乙𱺵仍几氏庄固林麻𥙩事煒勉假濫實吧庄固底朱',
 '魔鬼嚉詐命女吏欺恩德主𡗶悶此𢚸奴咍忍辱𱺵体𱜢時奴',
 '庄旦挼不仁薄惡麻呌責𠊚共𡅧呢債理兜奴没信實每事調',
 '罷没德主𡗶遣咍𱺵底丕爲𠊚固意濫朱創名𠊚吧添益朱些',
 '時奴強𪡔飭𥚤奉𠊚朱歇𢚸欣欺畧倍分',
 '吏固𡗉𠊚咍恄事罪實共濫歇飭朱特另仍揲罪雙離拱默沛',
 '没斫慄漊毒尼𱺵或固欺𱜢魔鬼快屈濫朱奴想旦仍事汿洩',
 '憾𢙕拱固欺朱奴袩𧡊仍形像怪𢤫時奴連𪡔貝𦇒共我𢚸爲'
]
assert list(map(len,columns))==[24]*6+[16,24,24,24],list(map(len,columns))
han=[columns[0][:6],columns[0][6:]+columns[1]+columns[2][:3],columns[2][3:]+columns[3][:6],
 columns[3][6:]+columns[4][:17],columns[4][17:]+columns[5]+columns[6],''.join(columns[7:])]
assert list(map(len,han))==[6,45,27,35,47,72]
notes=[
 'Đọc6 chữ đầu cột1. Việt chỉ có ý Đức Chúa Trời định liệu, bỏ toàn chuỗi ký tự rác do OCR tự chèn trước câu. Câu là phần tiếp của trang187; không thêm chữ ngoài nguồn.',
 'Đọc18 chữ cuối cột1, cột2 và3 chữ đầu cột3. Giữ chữ in 否平/ví bằng, 煒焵/sốt sắng, 慪尾/vui vẻ; âm các dạng này là nhận định ngữ cảnh. Chữ sắng ở đây có bộ火, khác 綱 ở bản chép trang182, không đồng nhất tự động. Đủ một hai khi 没台欺, dạy trước 𠰺畧, bao nhiêu 包饒; không mất mệnh đề một cứ lẽ ta đã dạy.',
 'Đọc21 chữ cuối cột3 và6 chữ đầu cột4. Giả làm thật 假濫實, dối trá 嚉詐 theo ảnh. Giữ 林/lầm, 煒/sốt, 勉/mến theo chữ in và ngữ cảnh; không lấy OCR ma quỷ làm cơ sở thay bản Việt. Đủ hai ý nhận lầm sốt mến và bị dối trá.',
 'Đọc18 chữ cuối cột4 và17 chữ đầu cột5. Thử 此, nhịn nhục 忍辱, nỗi in 挼, năn nỉ 𡅧呢, đâu 兜 theo ảnh. Bạc ác 薄惡; không bỏ phần kêu trách Người và năn nỉ trái lẽ. Âm nỗi của 挼 là đối ứng ngữ cảnh, không tự thay nguồn bằng chữ khác do bảng âm gợi.',
 'Đọc7 chữ cuối cột5, cột6 và16 chữ cột7. Bởi 罷, khiến 遣, sáng danh 創名, thờ 𥚤 (礼余), phượng 奉 theo ảnh; phân biệt thờ 𥚤 với 徐 có bộ彳. Đủ hết lòng 歇𢚸 và bội phần 倍分; giữ hai vế điều kiện và kết quả cho các khối sau đọc ảnh.',
 'Đọc cột8–10:72 vị trí. Ghét 恄, dịp 揲, sâu 漊, khuấy khuất 快屈, gớm ghiếc 憾𢙕, gở 𢤫 (忄舉), bối rối 貝𦇒 theo ảnh. Giữ các dạng chữ/âm ngữ cảnh, không viết lại Việt. Cuối câu dừng tại vì 爲, tiếp sang trang185; không gắn MISSING do phạm vi trang. Loại số trang và nhãn ngoài khung.'
]
cols=[[1],[1,2,3],[3,4],[4,5],[5,6,7],[8,9,10]]
specs=[]
for i,(h,n,c) in enumerate(zip(han,notes,cols),1):
 s={'number':i,'han':h,'note':n+' D/E/F=0/0/0 theo nội dung đã đọc hai ảnh; OCR sai đã sửa không phải lỗi bản dịch.',
 'columns':c,'flags':[0,0,0],'label':1,'source_ocr_unresolved':False}
 if i==1:s['viet']='ý Đức Chúa Trời định liệu.'
 specs.append(s)
append_page(186,columns,specs,column_counts=[24]*6+[16,24,24,24],evidence_files=['186_font_compare.png'],
 contextual=['否平/ví bằng, 慪尾/vui vẻ, 林/lầm, 挼/nỗi, 林/other printed forms retained by image; contextual readings are not independent gold.'])
ds=json.loads((H/'decisions.json').read_text(encoding='utf-8'))
for number,hs,markers in [(5,[columns[4][17:]+columns[5],columns[6]],['thì nó càng']),
 (6,[columns[7]+columns[8][:6],columns[8][6:]+columns[9][:2],columns[9][2:]],['là hoặc','cũng có khi'])]:
 d=next(d for d in ds if d['id']==f'Cap03.186.{number}');v=d['changes']['viet'];cuts=[0]+[v.index(m) for m in markers]+[len(v)]
 vs=[v[a:b] for a,b in zip(cuts,cuts[1:])];assert ''.join(hs)==d['changes']['han'] and ''.join(vs)==v
 units=[{'han':h,'viet':v,'flags':[0,0,0],'label':1,'alignment_type':'1-1','note':'Tách theo mệnh đề tương ứng trên hai ảnh; giữ nguyên liên từ/dấu câu, không nhận mọi phần là câu độc lập.'} for h,v in zip(hs,vs,strict=True)]
 (H/f'cap03_186_{number}_ke_hoach_tach.json').write_text(json.dumps({'parent_id':d['id'],'method':'Direct image semantic boundaries after OCR correction; lossless on both sides.','units':units},ensure_ascii=False,indent=2),encoding='utf-8')
