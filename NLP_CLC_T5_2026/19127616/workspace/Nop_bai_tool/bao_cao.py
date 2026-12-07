"""Create the four-page, factual CV16 report using the bundled document runtime."""
import json
import math
from pathlib import Path
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
HERE=Path(__file__).resolve().parent
WORK=HERE.parent
ROOT=WORK.parent/'submission/CV16_19127616'
manifest=json.loads((ROOT/'manifest.json').read_text(encoding='utf-8'))
pilot=json.loads((WORK/'Cap_03/07_OCR_GPU/pilot_report.json').read_text(encoding='utf-8'))
split=json.loads((WORK/'Cai_tien_quy_trinh/result.json').read_text(encoding='utf-8'))
review=json.loads((WORK/'Ra_soat_submission_20261129/audit.json').read_text(encoding='utf-8'))
current=json.loads((WORK/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf-8'))
reviewed_ids={r['id'] for r in current if r.get('submission_image_review')}
chosen=json.loads((HERE/'samples.json').read_text(encoding='utf-8'))
ai_sample_count=sum(r['id'] in reviewed_ids for r in chosen)
counts=manifest['counts'];total=manifest['total_pairs'];samples={k:max(30,math.ceil(v*.1)) for k,v in counts.items()};sample_total=sum(samples.values())
def vn(n):return f'{n:,}'.replace(',','.')
doc=Document();section=doc.sections[0]
section.page_width=Inches(8.5);section.page_height=Inches(11)
section.top_margin=Inches(.72);section.bottom_margin=Inches(.68)
section.left_margin=Inches(.8);section.right_margin=Inches(.8)
section.header_distance=Inches(.25);section.footer_distance=Inches(.25)
for name in ['Normal','Title','Subtitle','Heading 1','Heading 2']:
    style=doc.styles[name];style.font.name='Times New Roman';style.font.color.rgb=RGBColor(0,0,0)
    style.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'SimSun')
normal=doc.styles['Normal'];normal.font.size=Pt(11.5)
normal.paragraph_format.line_spacing=1.08;normal.paragraph_format.space_after=Pt(6)
doc.styles['Title'].font.size=Pt(17);doc.styles['Title'].font.bold=True
doc.styles['Title'].paragraph_format.space_after=Pt(5)
doc.styles['Heading 1'].font.size=Pt(13);doc.styles['Heading 1'].font.bold=True
doc.styles['Heading 1'].paragraph_format.space_before=Pt(9);doc.styles['Heading 1'].paragraph_format.space_after=Pt(5)
foot=section.footer.paragraphs[0];foot.alignment=WD_ALIGN_PARAGRAPH.RIGHT
foot.add_run('CV16   19127616   |   Trang ').font.size=Pt(9)
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');foot._p.append(field)

def p(text,bold=False):
    para=doc.add_paragraph();para.add_run(text).bold=bold;return para
def heading(text):doc.add_heading(text,level=1)
def table(headers,rows,widths):
    t=doc.add_table(rows=1,cols=len(headers));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
    for column,width in zip(t.columns,widths):column.width=Inches(width)
    for cell,width in zip(t.rows[0].cells,widths):cell.width=Inches(width)
    for i,h in enumerate(headers):t.rows[0].cells[i].text=h
    repeat=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(repeat)
    for values in rows:
        cells=t.add_row().cells
        for cell,width,value in zip(cells,widths,values):cell.width=Inches(width);cell.text=str(value)
    for row_index,row in enumerate(t.rows):
        for cell in row.cells:
            cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            props=cell._tc.get_or_add_tcPr()
            borders=OxmlElement('w:tcBorders')
            for edge in ['top','left','bottom','right']:
                node=OxmlElement('w:'+edge);node.set(qn('w:val'),'single');node.set(qn('w:sz'),'4');node.set(qn('w:color'),'D9D9D9');borders.append(node)
            props.append(borders)
            shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'1F4E78' if row_index==0 else ('F2F5F8' if row_index%2 else 'FFFFFF'));props.append(shade)
            margins=OxmlElement('w:tcMar')
            for edge in ['top','left','bottom','right']:
                node=OxmlElement('w:'+edge);node.set(qn('w:w'),'85');node.set(qn('w:type'),'dxa');margins.append(node)
            props.append(margins)
            for para in cell.paragraphs:
                para.paragraph_format.space_after=Pt(2);para.paragraph_format.line_spacing=1.02
                for run in para.runs:
                    run.font.size=Pt(10.5)
                    if row_index==0:run.bold=True;run.font.color.rgb=RGBColor(255,255,255)
    doc.add_paragraph().paragraph_format.space_after=Pt(0)
    return t

doc.add_paragraph('Xây dựng dữ liệu song song Hán Việt\nvà Nôm Quốc ngữ',style='Title')
p('Đồ án giữa kỳ môn Xử lý ngôn ngữ tự nhiên   |   Mã đề tài CV16',True)
p('Sinh viên thực hiện: MSSV 19127616   |   Nhóm một thành viên   |   30/11/2026')
p(f'Báo cáo hiện trạng: đã tạo {vn(total)} dòng cặp và hồ sơ truy vết; đạt số lượng 2.000 dòng nhưng chưa đủ bằng chứng xác nhận chất lượng toàn bộ dữ liệu.',True)
heading('1 Giới thiệu')
p('Đồ án xây dựng dữ liệu song song ở mức câu hoặc đơn vị ý tương ứng từ ba cặp tài liệu được cấp. Hai cặp đầu là Hán văn với bản dịch nghĩa tiếng Việt; cặp thứ ba là chữ Nôm với bản Quốc ngữ dịch âm. Mục tiêu là trích đúng nội dung nguồn, xác định quan hệ giữa hai vế, ghi nhận sai lệch và xuất dữ liệu có thể kiểm tra lại theo ảnh.')
p('Chỉ tiêu làm việc là 2.000 cặp tổng cộng. Số dòng được tính theo cặp có nội dung, không tính lặp bản tổng hợp. Việc tách đoạn dài phải có ranh giới ý tương ứng ở cả hai bên và giữ nguyên nội dung; bản dịch không được viết lại để làm tăng độ tương đồng.')
heading('2 Dữ liệu và công cụ sử dụng')
table(['Bộ','Phạm vi trang PDF dùng cho thân sách','Dạng đối chiếu'],[
 ['Cap_01','Hán 1–43; Việt 298–332','Dịch nghĩa'],
 ['Cap_02','Hán 5–92, loại trang trắng 22; Việt 333–384','Dịch nghĩa'],
 ['Cap_03','Nôm 326→169; Quốc ngữ 7→164','Dịch âm']], [.8,4.45,1.65])
p('Nguồn là các PDF được cấp, lưu bản gốc và SHA256 trong 01_nguon. Bản Việt của Cap_01 và Cap_02 trùng nhau nên lưu một lần. Cap_03 là Sách Dạy Về Sự Đánh Giặc Thiêng Liêng, tập 2; PDF dạng ảnh, không áp dụng trực tiếp cách khôi phục lớp chữ của các PDF Nôm có text.')
p('Công cụ: Python, pypdfium2, Pillow và OpenCV cho ảnh; Tesseract và PaddleOCR PP-OCRv5 cho OCR; BertAlign và LaBSE cho dóng nghĩa/cosine; ocr-nom-align cùng bảng âm cho đối chiếu dịch âm. Qwen2.5-VL-3B được thử trên RTX 4060 Ti 16 GB trong môi trường CUDA riêng. Excel được xuất theo template 11 cột; openpyxl được dùng để đọc và kiểm tra. Trợ lý AI hỗ trợ mã nguồn, đề xuất ranh giới và kiểm tra; không thay kết luận người thẩm định.')

doc.add_page_break()
heading('3 Quy trình thực hiện')
p('Kiểm kê và xác định phạm vi. Tách ảnh theo trang, phân biệt trang PDF với số trang in; lưu nguồn gốc, mã cặp và ảnh. Với Cap_03, ánh xạ trang Nôm + trang Quốc ngữ = 333, đọc phần Nôm theo chiều ngược số trang và cột từ phải sang trái.')
p('OCR và xử lý bố cục. Giữ kết quả thô từng engine. Khi thử lại Cap_03, dò khung trang trang trí rồi tìm cột bằng thành phần liên thông và mật độ mực, thay cho việc phụ thuộc hoàn toàn vào chữ Tesseract nhận được. Các ảnh mẫu được kiểm tra bố cục; chưa coi kết quả máy là văn bản đã duyệt.')
p(f'Dóng hàng và tách ý. Cap_01/02 dùng BertAlign–LaBSE để đề xuất, rồi điều chỉnh theo nội dung: {split["new_split_parents"]} cặp thành {split["new_split_rows"]} cặp ý, tăng {split["added_rows"]} dòng từ 1.623 dòng gốc. Cap_03 dùng MED theo bảng âm để đề xuất. Sau đọc ảnh, {split.get("post_image_split_parents",0)} cặp Nôm gộp nhiều khối được tách thành {split.get("post_image_split_rows",0)} phần tương ứng; các hàng chưa sửa OCR chưa được tách tiếp.')
p('Kiểm định và quản lý thay đổi. Ghép các phần phải khớp đúng hai vế trước tách. Lưu riêng bản OCR gốc, bản sửa theo ảnh và các phần sau sửa; không bịa văn bản OCR trước sửa cho từng phần. Kiểm tra ID, ảnh, cờ và bảo toàn chữ. Cap_01/02 tính lại cosine; phần Nôm đọc ảnh không được gán điểm tự động giả. Với cặp gốc có lỗi hay bất định, không tự phân bố cờ cho mọi phần.')
p(f'Chuẩn bị thẩm định. Lấy mẫu ngẫu nhiên sau tách ý, kèm ảnh và liên kết ảnh lớn; chấm OCR riêng với ba cờ nội dung. Có {review.get("journal_parent_decisions",review["decisions"])} bản ghi rà ảnh gốc, bao phủ {review["decisions"]} hàng hiện tại: {review["by_cap"]["Cap_01"]} Cap_01, {review["by_cap"]["Cap_02"]} Cap_02, {review["by_cap"]["Cap_03"]} Cap_03. Ô chưa chắc giữ trống; đây là nhận định AI, không phải kiểm định độc lập.')
heading('4 Kết quả đạt được')
table(['Bộ','Số cặp hiện tại','Cỡ mẫu đã tạo','Tình trạng'],[
 ['Cap_01',counts['Cap_01'],samples['Cap_01'],'Còn cặp chờ thẩm định'],['Cap_02',counts['Cap_02'],samples['Cap_02'],'Còn cặp chờ thẩm định'],['Cap_03',counts['Cap_03'],samples['Cap_03'],'OCR chưa đạt'],['Tổng',total,sample_total,'Đủ số dòng; chưa đủ cặp được xác nhận']], [1,1.1,1.45,3.35])
p(f'Đầu ra gồm ba Excel theo template 11 cột, TSV, văn bản một dòng mỗi cặp, truy vết, bốn PDF nguồn và 533 ảnh trang. Tổng hợp chỉ là bản ghép tiện xem. Có {sample_total} mẫu kèm ảnh, trong đó {ai_sample_count} mẫu trùng nhật ký rà đã ghi kết quả AI; các mẫu khác chưa chấm.')
p('Ví dụ tách ý: đoạn “Bởi vì nhà Trần…” được chia thành ba phần tương ứng: cách đãi ngộ sĩ phu; phẩm chất và danh tiếng sĩ phu; lời cảm thán về đời sau. Giữ nguyên liên từ và dấu câu, nên đây là đơn vị ý nối tiếp, không khẳng định mọi phần là câu độc lập về cú pháp.')

doc.add_page_break()
heading('5 Đánh giá và thảo luận')
p('Đánh giá được tách thành ba mức: tính toàn vẹn dữ liệu; chẩn đoán OCR/dóng hàng bằng máy; kiểm tra độc lập với ảnh. Hai mức đầu đã có kết quả, mức kiểm tra độc lập chưa đủ kết luận. Không quy đổi cosine, tỷ lệ đồng thuận engine hoặc tỷ lệ khớp âm thành xác suất câu đúng.')
table(['Kiểm tra cấu trúc','Kết quả hiện tại'],[
 ['Bảo toàn sau tách ý','Ghép ngược khớp cả hai vế nguồn'],['Template và ID','11 cột; mã cặp duy nhất'],['Truy vết ảnh','533 ảnh tham chiếu tồn tại'],['Nhãn chưa xác định','Giữ trống, không tự điền 0'],['Xác nhận chất lượng toàn bộ','Chưa đạt kiểm định']], [3,3.9])
p('Thử OCR Cap_03 trên sáu trang Nôm 326, 325, 324, 270, 210, 169, tương ứng các trang Quốc ngữ 7, 8, 9, 63, 123, 164. Có 57 cột theo bộ dò khung mới. Engine không được cung cấp bản Quốc ngữ để đoán chữ. Kết quả thô và gợi ý voting được lưu riêng, chưa thay dữ liệu chính.')
names=[('tesseract_old','Tesseract cũ'),('tesseract_v2','Tesseract theo cột mới'),('paddle_v2','PaddleOCR theo cột mới'),('qwen_columns_v2','Qwen theo cột mới')]
table(['Phương án','Số trang mẫu','Khớp âm chính xác'],[[label,pilot['aggregate'][key]['pages'],f"{pilot['aggregate'][key]['exact_reading_ratio']*100:.1f}%"] for key,label in names],[3.9,1.3,1.7])
p('Chỉ số ở bảng là số cặp chữ–âm khớp bảng âm chia cho tổng lớn hơn giữa số chữ và số token của mỗi trang; chịu ảnh hưởng từ điển và OCR Quốc ngữ, không phải CER. Đã mở sáu ảnh cột để chép thử: năm cột còn chữ chưa xác định, một cột ngắn có bản đọc AI tạm thời. Chưa có bản chép chuẩn độc lập đủ để công bố CER hoặc chọn engine cho toàn sách. Voting chỉ tạo gợi ý, không tự sửa chữ nguồn.')
p('Dò khung theo từng trang khắc phục việc nhận khung thành cột và bỏ sót cột ở một số ảnh mẫu. Tuy vậy, chữ Nôm hiếm vẫn thường bị nhận thành chữ Hán gần hình. Qwen đọc nguyên trang có trang bỏ sót phần lớn nội dung, nên cần kiểm tra ở cấp cột. API Lab được tìm thấy qua giao diện công khai nhưng yêu cầu Bearer token; người thực hiện chưa có quyền truy cập nên không dùng.')

doc.add_page_break()
heading('6 Kết luận và hướng phát triển')
p(f'Đã tạo {vn(total)} dòng cặp theo template 11 cột, kèm truy vết và ảnh nguồn. Có {review["decisions"]} hàng được bao phủ bởi bản ghi đọc ảnh AI và tách sau sửa chữ; đây là nhận định theo hình chữ và ngữ cảnh, chưa có thẩm định độc lập đầy đủ. Số dòng đáp ứng chỉ tiêu làm việc, nhưng chất lượng toàn bộ dữ liệu chưa được xác nhận.')
table(['Bộ','Dòng thiếu cờ','Dòng chưa chốt xử lý'],[
 [cap,review['pending_flags'][cap],review['pending_quality_rows'][cap]] for cap in ['Cap_01','Cap_02','Cap_03']], [1.5,2.5,2.9])
p('Đọc ảnh nhúng PDF Hán ở độ phân giải gốc giúp sửa 紫泥 thành 紫沈 (Tử Trầm), khôi phục tục danh 尚廟 bị bỏ trong bản Việt, xác nhận 高 đọc sào, 竹批 là Trúc Phê và 㵢河 là Trôi Hà. Cụm “về bên trái.” được chuyển nguyên chữ qua ranh giới hai cặp để tương ứng 其左邊江. Mỗi sửa chữ đều có ảnh căn cứ, giữ bản trước và tính lại cosine; điểm tương đồng không quyết định cờ lỗi.')
nom_manual=[r for r in json.loads((WORK/'Cai_tien_quy_trinh/candidates.json').read_text(encoding='utf-8')) if r['cap']=='Cap_03' and r.get('manual_nom_image_review')]
nom_pages=sorted({p for r in nom_manual for p in r['source_pages']['han']})
p(f'Đã đọc ảnh và chép lại {len(nom_manual)} cặp ở {len(nom_pages)} trang Nôm ({", ".join(map(str,nom_pages))}), sửa ranh giới và loại số trang lẫn vào câu. Dạng chữ là được xác định mã U+31EB5; so sánh chữ khí giữa hai trang phát hiện bộ Mộc từng bị bỏ sót và sửa thành U+3192F. Phụ đề Việt chữ nghiêng bị OCR làm hỏng đã được đọc lại theo ảnh. Một số dạng chữ, tên phiên âm và đối ứng âm được phán đoán theo ngữ cảnh, ghi rõ trong nhật ký; đây là nhãn AI, không phải thẩm định độc lập. Các lần thử NomNaSite/Qwen chưa đủ để thay OCR trên toàn sách.')
p('Hạn chế chính là chữ Nôm hiếm, tên địa phương, dị thể chữ và ranh giới cặp do OCR làm sai. Công việc tiếp theo là đọc các hàng còn vướng theo ảnh gốc, đối chiếu hình chữ với bảng âm/cấu tạo chữ, dóng lại sau sửa OCR và chấm bộ mẫu. Mẫu được lấy bằng seed 2026, cỡ mẫu max(30, ceil(10% số cặp)) theo từng bộ. Phán đoán theo ngữ cảnh phải ghi rõ; không lấy chữ trong bản Việt làm bằng chứng duy nhất để tạo chữ Nôm.')
p('Dữ liệu chính ở 02_du_lieu; hồ sơ kiểm tra ở 03_kiem_tra; ảnh nguồn và mã xử lý được tổ chức riêng. Cách kiểm kê và trình bày tham khảo các bài CV10, CV13 được lớp cung cấp; kết quả và số liệu của các nhóm đó không được dùng thay đánh giá cho CV16.')
# Strip inherited theme fonts and decorative paragraph borders from the bundled
# default DOCX, keeping the academic report's typography explicit and black.
for tree in [doc.element,doc.styles.element]:
    for element in list(tree.iter(qn('w:pBdr'))):element.getparent().remove(element)
    for fonts in tree.iter(qn('w:rFonts')):
        for key in list(fonts.attrib):
            if key.split('}')[-1].lower().endswith('theme'):del fonts.attrib[key]
        fonts.set(qn('w:ascii'),'Times New Roman');fonts.set(qn('w:hAnsi'),'Times New Roman')
target=HERE/'Bao_cao_CV16.docx';doc.save(target)
print(str(target))
