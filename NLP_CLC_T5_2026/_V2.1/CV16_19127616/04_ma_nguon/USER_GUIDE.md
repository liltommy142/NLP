# Hướng dẫn chạy và kiểm tra CV16

Hướng dẫn này bắt đầu từ các file được bàn giao trong gói. Những phần OCR đã
được sửa bằng đọc ảnh là đầu vào có lịch sử, không được xem là kết quả máy
có thể tự tái tạo mà không cần đối chiếu nguồn.

Trạng thái bản sửa: 2.058 cặp (331/640/1.087), nguồn đã duyệt 11 trang Nôm
và 12 trang Quốc ngữ; còn 510/533 trang Label chưa duyệt. Chưa có minh
chứng GUI PPOCRLabel, chưa bổ sung email; chưa tuyên bố nộp hoàn tất.
Một U+3013 tạm tại chữ “chọc” trang 321 cần xác định lại mã chữ theo ảnh,
không mặc định rằng chữ đó không có trong Unicode.

## 1. Cài môi trường

Chuẩn bị Python 3.11 trên Windows. Mở PowerShell trong `04_ma_nguon`:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
```

Bản thực nghiệm dùng Windows build 26300, Python 3.11.17 và RAM hệ thống
ghi nhận khoảng 31,69 GiB. Danh sách phiên bản thư viện thực tế
được ghim trong `requirements-lock.txt`. GPU đã dùng cho thử nghiệm OCR là
NVIDIA GeForce RTX 4060 Ti, VRAM khoảng 16 GB; hai lệnh tái lập/kiểm tra bên
dưới chạy bằng CPU. Không có mật khẩu hoặc API token trong gói.

## 2. Kiểm tra nguồn và phạm vi

Đối chiếu PDF gốc trong `../02_nguon_pdf` với manifest. Tên JPG phải giữ tên
PDF được giao và số thứ tự trang PDF từ 001; số trang in trên sách không
được dùng thay số trang PDF. Với Cap3, phần thân sách đang biểu diễn ánh xạ
trang Nôm cộng trang Quốc ngữ bằng 333.

Xem bảng truy vết để xác định phần câu thuộc từng trang. Những trang không
thuộc nội dung chính cần được phân loại; bìa Nôm có bản dịch vẫn phải đối
chiếu. Mục tiêu 2.000 cặp không thay thế việc xác nhận đủ phạm vi được giao.

## 3. OCR và sửa Label khi cần làm lại

1. Giữ nguyên PDF/ảnh nguồn và xuất ảnh làm việc riêng. Chỉ xử lý ảnh sau
   khi đã chắc hai nguồn cùng phạm vi; không ghi đè bản gốc.
2. Với Nôm, đọc cột từ phải sang trái, chữ từ trên xuống; với Quốc ngữ, theo
   dòng in. OCR ban đầu có thể dùng Tesseract hoặc PaddleOCR. API OCR Lab
   chưa được dùng trong dự án do chưa có quyền truy cập.
3. Giữ riêng kết quả thô. Loại khung, số trang, ghi chú ngoài chính văn và
   vùng OCR lặp. Giữ tiêu đề thuộc nội dung chính và cách viết cổ của bản dịch.
4. Đối chiếu ảnh và sửa `transcription` trong box vật lý tương ứng. Không
   dán cả câu đã dóng vào một box để ép khớp dữ liệu.
5. Tọa độ phải nằm trên đúng JPG bàn giao. Nếu box được đánh trên ảnh có
   scale/crop khác, áp dụng phép đổi tọa độ được ghi trong manifest.
6. Chỉ chuyển `fileState` thành 1 khi đã kiểm tra đủ trang. Các Label thô
   được quy đổi từ Cap1/2 vẫn cần làm sạch và đối chiếu; có Label không có
   nghĩa là trang đã được duyệt.

`Label.txt` có mỗi dòng gồm `ch/<tên ảnh>.jpg` hoặc `vi/<tên ảnh>.jpg`, một
TAB và mảng JSON các box. Mỗi box có `transcription` và đúng bốn `points`.
Nếu giữ trường `score`, đây là độ tin cậy OCR cũ, không phải độ chính xác
được kiểm chứng hoặc điểm tương đồng.

## 4. Chuẩn bị câu và chạy lại dóng âm

Ghép câu bị ngắt qua trang trước khi tách. Một hàng phải đủ hai vế và không
có xuống dòng trong ô. Câu qua trang lấy `img_id` của ảnh bắt đầu câu; ghi
phần văn bản thuộc từng ảnh trong hồ sơ truy vết. Chuẩn hóa NFC trước khi
tính chỉ số Unicode. Với văn bản Nôm, không tự thêm dấu câu không có trong ảnh.

Chạy tại `04_ma_nguon`:

```powershell
.\.venv\Scripts\python.exe reproduce_alignment.py --root ..
```

Công cụ tạo đầu vào căn chỉnh từ bản canonical, đọc từ điển và chạy
SN-QN-alignment đi kèm. Kết quả mặc định vào `reproduced`, không ghi đè
file bàn giao. Có thể chỉ định vị trí khác:

```powershell
.\.venv\Scripts\python.exe reproduce_alignment.py --root .. --out .\reproduced_check
```

Quan hệ ký tự - âm tiết chỉ áp dụng cho Cap3. Cap1/2 là dịch nghĩa, giữ
`text_diff=null`; không ép thành dóng âm vì có số lượng chữ gần nhau.

## 5. Đọc màu và xử lý đề xuất

Bảng `_color.xlsx` của công cụ: đen là khớp từ điển, đỏ là không khớp hoặc
khoảng trống, xanh lá là dùng Fallback, xanh dương là chữ thay theo từ điển
gần hình. Các màu này phục vụ kiểm tra; mọi thay chữ cần có căn cứ theo ảnh.

Trong file v2.6, đen là phần không gắn error/warn; trên trang chưa duyệt,
đen chỉ phản ánh kết quả từ điển, chưa xác nhận OCR. Đỏ tương ứng phần tử
`error`, vàng tương ứng `warn` trong `text_diff`. Không dùng vàng để né
chữ chưa đọc. Gợi ý chưa quyết định phải được chấp nhận hoặc bác bỏ trước
khi kết luận hoàn tất. Khi chấp nhận thay chữ, cập nhật đồng thời Label,
văn bản CSV, `text_diff` và màu XLSX; nếu có Label_char thì cập nhật cả file đó.

Nếu bản dịch gốc thực sự khác bản Nôm, ghi đề xuất trong `notes.xlsx` thay
vì sửa lời nguồn để khớp từ điển. Nếu chỉ OCR đọc nhầm thì ghi nhật ký sửa
OCR; không gọi đó là lỗi của bản dịch.

## 6. Kiểm tra và đánh giá

```powershell
.\.venv\Scripts\python.exe check_submission.py --root ..
```

Kiểm tra tự động phát hiện lỗi cấu trúc, đường dẫn, vị trí và màu; không
xác nhận mọi chữ trên ảnh đã đúng. Xem kết quả kiểm tra và các phần còn tồn.
Các trang chưa rà giữ trạng thái 0 và không được coi là đã đạt điều kiện
bàn giao hoàn tất.

Điểm v2.6 chỉ tính trên dịch âm: `(1 - số chữ đỏ / số chữ Nôm tính điểm) × 100`.
Mẫu số bỏ dấu câu, `[MASK]` và chữ vàng; mỗi error tính theo vế có nhiều
chữ/âm tiết hơn. Báo cáo thêm tỷ lệ chữ vàng và hàng null. `match_rate` của
công cụ, cosine hoặc độ tin cậy OCR không thay cho điểm này.

Trước khi nộp, mở CSV/XLSX để kiểm tra font và cột, mở Label bằng PPOCRLabel
để kiểm tra box, kiểm tra đủ phạm vi, chốt mọi gợi ý và xác nhận số liệu báo
cáo khớp bản dữ liệu cuối. Người nộp tự nén và tải lên theo thông báo của lớp.

Thống kê dóng âm cuối: 24.627/38.895 vị trí khớp từ điển (63,32%);
877 hàng cần rà và 704 gợi ý gần hình chưa duyệt. Chấp nhận/bác bỏ gợi ý:
0/0; Fallback: 0. Sáu mục âm đọc bổ sung có bằng chứng được lưu riêng.
Tỷ lệ khớp này không phải điểm chất lượng v2.6.
