# Cấu trúc projectCK

- [reference](reference/) lưu Excel yêu cầu và ZIP mã nguồn gốc.
- [yc1](yc1/) gồm `input` cho JSONL và ảnh, `scripts` cho mã xử lý, `output` cho kết quả.
- [yc2](yc2/) chứa crawler, script chạy thử và thư mục `output` cho tệp nộp. Các lần chạy mới ghi dữ liệu tạm dưới `.runs`.

# Hướng dẫn chạy YC1

## Cập nhật về nhãn từ caption

Chạy `yc1_clean_labels.py` để chuẩn hóa caption theo khoảng dòng. Nếu dữ liệu dùng trường `label` cho caption gốc, script đọc trường đó. `caption_clean` là ứng viên sau lọc chữ Hán–Nôm. Chỉ điền `label` từ caption khi đã xác nhận `caption_relevance: "relevant"` cho đúng ảnh. Caption rỗng hoặc được xác nhận không liên quan chuyển sang đối chiếu kết quả OCR từ ít nhất hai model. Kết quả OCR đồng thuận vẫn cần kiểm tra độ đầy đủ.

```powershell
python -B projectCK/yc1/scripts/yc1_clean_labels.py projectCK/yc1/input/valid.jsonl projectCK/yc1/output/yc1_caption_stage_new.jsonl --start 92646 --end 185291
```

Đây là bước chuẩn hóa văn bản. Các lệnh OCR từng ảnh bên dưới dùng để thu thập bằng chứng khi cần. Khi caption không liên quan, cấp kết quả OCR của hai model qua trường `ocr_evidence` trong JSONL đầu vào của script làm sạch. Chưa đánh giá liên quan thì giữ `caption_review_required`, kể cả khi OCR khớp thấp.

YC1 lấy một record từ `valid.jsonl`, xác minh URL bài viết, lưu ảnh, rồi đối chiếu kết quả OCR có tọa độ với `label`. Mẫu đã thử là **dòng 99999** (đếm từ 1).

## 1. Chuẩn bị đầu vào

1. Lấy record theo số dòng trong `valid.jsonl`. Giữ `post_id` và `label` gốc.
2. Dùng hàm giải mã trong [post_url.py](yc1/scripts/post_url.py) để lấy ID số của bài viết. Mở URL tạo được và đối chiếu nội dung bài. Lưu URL cuối cùng sau chuyển hướng vào `url`. Với dòng 99999, URL đã xác minh là [bài Facebook này](https://www.facebook.com/groups/322453387859386/posts/3084169121687785/).
3. Lưu ảnh vào `projectCK/yc1/input/images/`. Nếu link ảnh trong dữ liệu hết hạn, lấy ảnh từ bài gốc khi còn truy cập được.
4. Tạo JSONL một dòng cùng cấp với thư mục `images`. Các trường cần dùng là `post_id`, `url`, `image` và `label`. Có thể thêm `source_line` để đối soát. Trường `image` có dạng `/images/<tên ảnh>`. Có thể dùng [đầu vào dòng 99999](yc1/input/99999_01_input_source.jsonl) làm mẫu.

## 2. Chạy Qwen và đối chiếu khi điểm thấp

Trong PowerShell, nhập khóa **Token Plan** qua lời nhắc ẩn. Chạy lệnh sau từ thư mục dự án. Mỗi lần chạy cần chọn tên đầu ra chưa tồn tại.

```powershell
Set-Location 'D:\Study\NLP'
$env:DASHSCOPE_TOKEN_PLAN_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'Token Plan API key' -AsSecureString)).Password

.\lab01\.venv\Scripts\python.exe projectCK/yc1/scripts/yc1_ocr.py projectCK/yc1/input/99999_01_input_source.jsonl --token-plan --output projectCK/yc1/output/99999_ocr_result.jsonl
```

`--token-plan` gọi `qwen3.8-flash` trước. Khi điểm Qwen dưới 90%, script gọi thêm `deepseek-v4.1-flash` và ghi bằng chứng của hai model trong cùng một JSONL. API nhận ảnh và yêu cầu OCR. Việc so với nhãn diễn ra trong script.

Nếu đã có JSONL chứa kết quả Qwen và chỉ muốn gọi lại DeepSeek, dùng `--deepseek-with-qwen`. Có thể trỏ vào tệp kết quả Qwen riêng hoặc tệp đối chiếu đã có, miễn chứa bằng chứng `qwen3.8-flash` cho đúng record.

```powershell
.\lab01\.venv\Scripts\python.exe projectCK/yc1/scripts/yc1_ocr.py projectCK/yc1/input/99999_01_input_source.jsonl --deepseek-with-qwen projectCK/yc1/output/99999_ocr_result.jsonl --output projectCK/yc1/output/99999_ocr_retry.jsonl
```

## 3. Đọc và duyệt kết quả

- `percentage` là tỷ lệ ký tự nhãn khớp theo thứ tự sau khi lọc ký tự ngoài phạm vi chữ Hán. Script chọn điểm cao hơn giữa kết quả của model có nhiều ký tự khớp nhất và phần nhãn ghép từ các vùng khớp trọn. Đây là quy ước của lần thử vì Excel chưa nêu công thức.
- `verify` chỉ là `true` khi điểm lớn hơn 90%. Nếu đúng 90%, luồng tự động giữ `verify: false` và không gọi thêm API theo điều kiện dưới 90% trong Excel.
- `ground_truth` là mảng các vùng OCR khớp trọn, với khung pixel `[ymin, xmin, ymax, xmax]` trên ảnh gốc. Một ký tự khớp bên trong khung bao cả cột chưa đủ để suy ra tọa độ riêng của ký tự.
- Dùng `ocr_evidence` để kiểm tra chữ và khung của từng model. Khi có `review_required`, mở ảnh và kiểm tra vùng còn thiếu trước khi chốt nhãn.

## 4. Tệp cần mở khi báo cáo

| Tệp | Dùng để làm gì |
|---|---|
| [99999_yc1_submission.jsonl](yc1/output/99999_yc1_submission.jsonl) | Kết quả mẫu để báo cáo. Điểm 14,29%, `verify: false`, `ground_truth: []`, `review_required`. |
| [Ảnh gốc dòng 99999](yc1/input/images/122431495_194028892117371_6080227858881684664_n.jpg) | Ảnh để thầy kiểm tra cùng kết quả đối chiếu. |
| [99999_01_input_source.jsonl](yc1/input/99999_01_input_source.jsonl) và [yc1_ocr.py](yc1/scripts/yc1_ocr.py) | Đầu vào và mã để chạy lại. |

# Hướng dẫn chạy thử YC2

Phần của Phùng Quốc Tuần là nhóm [Facebook 322453387859386](https://www.facebook.com/groups/322453387859386/). Mốc thử lớn là 10.000 bài. Mỗi bài một dòng JSONL với `post_id`, `url`, `caption`, `date` và `author`. Ngày đăng ở múi giờ Việt Nam có dạng `YYYY/MM/DD`. Trường ngày hoặc tác giả nhận `null` nếu Facebook không trả dữ liệu đủ để xác định. Mục tiêu 200.000 record là giai đoạn sau.

## 1. Chuẩn bị mã và môi trường

Mã của thầy nằm trong [code.zip](reference/code.zip). Bản đang dùng nằm tại `D:\Study\NLP\projectCK\yc2`, có [README gốc](yc2/README.md) và [script chạy thử](yc2/run_yc2_trial.ps1). Cài môi trường một lần nếu chưa có `.venv-yc2`.

```powershell
Set-Location 'D:\Study\NLP\projectCK\yc2'
$basePython = 'D:\Study\NLP\lab01\.venv\Scripts\python.exe'
& $basePython -m venv .venv-yc2
$py = (Resolve-Path '.\.venv-yc2\Scripts\python.exe').Path
& $py -m pip install 'playwright==1.48.0' 'aiohttp==3.10.10' python-dotenv requests
& $py -m playwright install chromium
```

## 2. Đăng nhập Facebook nếu thiếu cookie hoặc phiên đã hết hạn

```powershell
Set-Location 'D:\Study\NLP\projectCK\yc2'
$env:HEADLESS = '0'
$env:COOKIES_OUT = Join-Path $PWD 'cookies.json'
& .\.venv-yc2\Scripts\python.exe .\login.py
```

Đăng nhập trực tiếp trong Chromium. Quay lại PowerShell, nhấn Enter và đợi thông báo `[OK]`. Giữ `cookies.json` trên máy.

## 3. Chạy thử và kiểm tra

Dán một dòng sau vào PowerShell.

```powershell
& 'D:\Study\NLP\projectCK\yc2\run_yc2_trial.ps1' -TargetPosts 10000
```

Script tạo thư mục `.runs/yc2_trial_<thời gian>`, dùng cookie có sẵn và mở nhóm `322453387859386`. Dùng `-TargetPosts 10` nếu chỉ cần thử nhanh. Chế độ YC2 ghi một dòng mỗi bài vào `posts.jsonl` và không tải ảnh hay gửi Telegram. Sau khi đủ mục tiêu, script kiểm tra số dòng, số ID duy nhất và báo số record thiếu ngày hoặc tác giả.

## 4. Đổi tên và nộp

Với lượt 10.000 bài, sao chép `posts.jsonl` thành `19127616-test-10000-records.jsonl` trong `yc2/output/`. Giữ nguyên thư mục chạy để tiếp tục từ checkpoint. Cookie và cơ sở dữ liệu chỉ dùng cục bộ.

[File YC2 đã kiểm tra](yc2/output/19127616-test-10-records.jsonl) có 10 ID khác nhau, caption có nội dung và cả 10 URL thuộc nhóm được giao.

## Tiếp tục một lần chạy YC2

Giữ nguyên thư mục chạy của nhóm, gồm `posts.jsonl`, `yc2_checkpoint.json`, `history.db` và `cookies.json`. Để tiếp tục, truyền đường dẫn đã in ở dòng `Run directory` và mục tiêu của cả lượt. Bắt đầu bằng thư mục mới nếu lô cũ được tạo trước khi có hai trường `author` và `date`.

```powershell
.\run_yc2_trial.ps1 -RunDirectory '.runs\yc2_trial_<thời gian>' -TargetPosts 10000
```

`TARGET_POSTS` là tổng số bài duy nhất trong `posts.jsonl` của cả lần chạy. Crawler đọc lại file này khi khởi động và ghi checkpoint sau khi xử lý xong trang GraphQL. Nếu chạm mục tiêu giữa trang hoặc bị dừng giữa chừng, lần sau có thể đọc lại trang đó và bỏ qua bài đã lưu. Với thư mục từ bản cũ, crawler giữ các dòng JSONL đã lưu và quét lại từ đầu để tạo checkpoint mới vì `checkpoint.txt` cũ có thể trỏ qua trang chưa xử lý xong.

Chạy bộ kiểm thử từ thư mục gốc của repo.

```powershell
python -m unittest discover -s projectCK/yc2 -p 'test_*.py' -v
```
