# CV16 - Mã nguồn và dữ liệu dóng hàng

Sinh viên: **Phùng Quốc Tuấn**, MSSV **19127616**.

Cap_01 và Cap_02 đối chiếu Hán văn với bản dịch nghĩa tiếng Việt. Cap_03 đối
chiếu chữ Nôm với bản dịch âm Quốc ngữ, chủ yếu theo quan hệ một chữ - một
âm tiết. Đợt sửa này giữ nguyên nội dung Cap1/2, chuẩn hóa cấu trúc đầu ra và
bổ sung dóng ký tự, nhãn màu cùng truy vết cho Cap3.

## Cấu trúc gói

- `../01_du_lieu`: ba Cap; CSV/XLSX cùng năm cột, TSV song song, ảnh và Label.
- `../02_nguon_pdf`: PDF gốc theo từng Cap.
- `../03_kiem_tra`: thống kê, trạng thái rà soát và lịch sử sửa.
- `04_ma_nguon`: hai lệnh chạy lại/kiểm tra, công cụ và từ điển kèm theo.
- `../Bao_cao_CV16.docx`: báo cáo bốn trang.

## Trạng thái cần hoàn thiện

Có 2.058 cặp (331/640/1.087). Đã kiểm tra nguồn 11 trang Nôm, 12 trang
Quốc ngữ và bảo toàn 23 trang; còn 510/533 trang Label chưa duyệt. Một
U+3013 tạm ở chữ “chọc” trang 321 do chưa xác định chắc mã chữ. Còn thiếu
email và ảnh mở Label trong GUI PPOCRLabel. Gói chưa đủ điều kiện tuyên bố
nộp hoàn tất. Màu đen trên trang chưa duyệt chỉ phản ánh khớp từ điển,
chưa xác nhận mọi chữ OCR đúng.

## Dữ liệu đầu vào để chạy lại

- Các CSV năm cột trong `../01_du_lieu/Cap_01`, `Cap_02`, `Cap_03` là văn bản
  canonical của bản bàn giao, đã kết hợp OCR và các quyết định đọc ảnh.
- `Label.txt` chứa transcription và bốn điểm của từng box trên đúng JPG bàn
  giao; `fileState.txt` ghi trạng thái kiểm tra từng trang.
- PDF và ảnh nguồn phục vụ kiểm tra lại, không phải một bộ chuẩn OCR độc lập.
- Hai từ điển do giảng viên cung cấp và các mục bổ sung có nguồn được giữ
  riêng; không thay âm đọc tùy ý để làm tăng tỷ lệ khớp.

## Chạy nhanh trên Windows

Mở PowerShell trong thư mục `04_ma_nguon` của gói:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe reproduce_alignment.py --root ..
.\.venv\Scripts\python.exe check_submission.py --root ..
```

Kết quả chạy lại mặc định nằm trong `04_ma_nguon/reproduced`, tách khỏi dữ
liệu bàn giao. Có thể dùng `--out` để chọn nơi lưu khác. Xem `USER_GUIDE.md`
để theo dõi toàn bộ quy trình và ý nghĩa các kiểm tra.

## Phân biệt các đầu ra

- CSV/XLSX v2.6: `img_id`, `sentence_id`, `ch_txt`, `vi_txt`, `text_diff`.
  Với dịch nghĩa, `text_diff=null` và không tô màu theo ký tự tự động.
- Với Cap3, vị trí trong `text_diff` tính theo code point Unicode sau NFC;
  màu của XLSX phải khớp hoàn toàn với các khoảng này.
- Bảng `_color.xlsx` của công cụ hướng dẫn là bảng chẩn đoán bốn màu.
  Màu xanh của công cụ không có nghĩa là chữ sửa đã được đối chiếu nguồn.
- `statistic.json` là thống kê căn chỉnh. `match_rate` không phải CER và
  không được thay cho điểm đánh giá v2.6.

## Giới hạn tái lập

Các lệnh trên tái lập **dóng âm từ dữ liệu canonical được bàn giao**, không
tuyên bố chạy OCR thô sẽ tự tái tạo các quyết định sửa bằng đọc ảnh. Khi cần
OCR lại, phải giữ riêng kết quả thô, đối chiếu nhật ký sửa và duyệt lại Label.

Những trang chưa kiểm tra vẫn giữ `fileState=0`. Các ứng viên sai khác chưa
giải quyết phải tiếp tục rà. Tổng số cặp và việc kiểm tra kỹ thuật không đủ
để tuyên bố toàn bộ dữ liệu đã đạt chất lượng.

## Công cụ và môi trường

SN-QN-alignment: https://github.com/VongHaiYen11/SN-QN-alignment. Bản mã nguồn
và từ điển đi kèm được cố định bằng manifest/hash. Môi trường Python thực
nghiệm là Windows build 26300, Python 3.11.17, RAM khoảng 31,69 GiB; thư viện
được ghim trong `requirements-lock.txt`.
Các thử OCR ban đầu dùng Tesseract/PaddleOCR; một số thử nghiệm dùng GPU
NVIDIA GeForce RTX 4060 Ti 16 GB. Chạy lại bước dóng âm không yêu cầu GPU,
không yêu cầu tài khoản API OCR Lab và không cần token dịch vụ trả phí.

Thống kê dóng âm cuối: 24.627/38.895 vị trí khớp từ điển (63,32%);
877 hàng cần rà và 704 gợi ý gần hình chưa duyệt. Chấp nhận/bác bỏ gợi ý:
0/0; Fallback: 0. Sáu mục âm đọc bổ sung có bằng chứng được lưu riêng.
Tỷ lệ khớp này không phải điểm chất lượng v2.6.
