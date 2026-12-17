# YC2 · Thu thập bài Facebook

Để gộp các phiên cũ với V2, xem [kho chung YC2](../yc2_v2/README.md#kho-chung-yc2). Dừng crawler trước khi gộp và giữ nguyên thư mục `.runs`.

Nhóm [322453387859386](https://www.facebook.com/groups/322453387859386/) có mục tiêu 200.000 bài duy nhất đủ trường. **Tệp cập nhật Drive là `.runs/final_valid/clean.jsonl`**. Có thể gửi kèm `merged_validation.json` trong cùng thư mục để báo cáo tiến độ.

## Ba thư mục dữ liệu

```text
.runs/
├── legacy_raw/              Kho cũ, giữ nguyên để đối chiếu
│   ├── merged_posts.jsonl
│   └── ...                  Phiên và báo cáo cũ
├── new_crawl/               Dữ liệu qua bộ lọc ảnh và trạng thái chạy
│   ├── yc2_recovery/        W1, checkpoint từng từ khóa và năm
│   ├── yc2_legacy_verified/ W2, kết quả xác minh URL cũ
│   └── ...                  Bảng tin, hàng chờ, SQLite và thời gian nghỉ
└── final_valid/             Kết quả để nộp
    ├── clean.jsonl
    └── merged_validation.json
```

W1 tìm theo từ khóa, W2 kiểm tra URL cũ, W3 lập kế hoạch và W4 gộp. Bài cũ chỉ được nhận khi xác minh lại qua W1 hoặc W2. Các dòng trong kho thô không được gộp trực tiếp. Một ID Facebook chỉ có một dòng, kể cả khi hai nguồn trả về dạng số và dạng GraphQL khác nhau. Khi gặp ID đã có, giữ nguyên bài trong `clean.jsonl`. Khi có ID mới, chương trình kiểm định tệp tạm rồi mới thay bản chính.

### Xuất hai tệp để cập nhật Drive

Từ `projectCK/yc2`, chạy sau khi W4 báo `Final merge` để lấy đủ dữ liệu mới nhất.

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 .\code\merge_runs.py --export
```

Mở thư mục `.runs/final_valid/drive_<ngày_giờ>_<microgiây>/` in ở dòng `Export folder`. Mỗi lần xuất tạo một thư mục mới với hai tệp cùng thời điểm.

| Tệp | Nội dung |
|---|---|
| `merged_posts_clean.jsonl` | Bản sao nguyên vẹn của `clean.jsonl`, gồm bài cũ đã xác minh và bài mới đạt chuẩn. |
| `merged_posts_notclean.jsonl` | Bài trong kho cũ có ID chưa xuất hiện ở bản sạch. Gồm cả bài chờ xác minh ảnh (`pending_photo_check`) và bài bị loại (`excluded`). |

ID được chuẩn hóa trước khi đối chiếu. Chỉ tính tệp sạch vào mục tiêu 200.000 bài. Lệnh xuất chạy ngoại tuyến, giữ nguyên kho gốc và các bản xuất trước. Chỉ tải hai tệp trong cùng một thư mục lên Drive.

### Nâng cấp từ cấu trúc cũ

Dừng W4 bằng Ctrl+C, đợi `Final merge` và đóng các lệnh YC2 còn chạy. Cập nhật mã theo mục 1. Chạy từ `projectCK/yc2` bằng PowerShell.

```powershell
$py = '.\.venv-yc2\Scripts\python.exe'
& $py -X utf8 .\code\merge_runs.py --plan
if ($LASTEXITCODE -ne 0) { throw 'Kiểm tra đường dẫn bị trùng ở trên.' }
& $py -X utf8 .\code\merge_runs.py --migrate
if ($LASTEXITCODE -ne 0) { throw 'Chưa hoàn tất chuyển dữ liệu. Xem lỗi ở trên.' }
& $py -X utf8 .\code\merge_runs.py --audit
```

- `--plan` chỉ liệt kê các mục sẽ chuyển. `--migrate` kiểm tra kho cũ, kho sạch và khóa của tiến trình rồi đổi vị trí trên cùng ổ đĩa. Các lệnh này chạy ngoại tuyến.
- Bản cũ `.runs/photos/clean.jsonl` hoặc `.runs/photos/merged_posts.jsonl` chuyển thành `.runs/final_valid/clean.jsonl`. Các phiên trong `.runs/photos/` và thời gian nghỉ chung chuyển sang `new_crawl`. Các mục cũ còn lại ở gốc `.runs/` chuyển vào `legacy_raw`.
- Nếu đích đã có dữ liệu hoặc cả hai tên tệp sạch cùng tồn tại, chương trình dừng trước khi di chuyển. Sao lưu và đối chiếu các tệp trùng tên. Không xóa các lượt cào, tệp SQLite hoặc checkpoint. Sau khi khắc phục lỗi hoặc bị ngắt giữa chừng, chạy lại `--migrate`.
- `--audit` so sánh các ID trong kho thô với bản sạch. Khi máy chưa có kho thô, dùng lệnh cào bảng tin hoặc keyword cycle ở các mục dưới. Sau chuyển đổi, kiểm tra `complete_posts` trong báo cáo và so với mốc trước đó.

Tiếp tục cả bốn tiến trình khi đã có kho thô và phiên Facebook hợp lệ.

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 -u .\code\run_workers.py --show
```

### Tìm đúng lệnh trong `code/`

| Mục đích | Tệp |
|---|---|
| Chạy bốn tiến trình, đăng nhập | `run_workers.py`, `login.py` |
| Gộp, chuyển thư mục, kiểm kê, kiểm định | `merge_runs.py` với các tùy chọn `--export`, `--migrate`, `--audit`, `--validate FILE`. Không truyền tùy chọn để gộp. |
| Bảng tin và tìm kiếm theo năm | `run_basic.py`, `run_keyword_cycle.py`, `crawl_keywords.py` |
| Xử lý riêng dữ liệu cũ | `recover_legacy.py`, `verify_legacy.py` |
| Phần dùng chung | `core/` chứa bộ lọc, trình duyệt, đường dẫn, bộ đếm và xử lý bảng tin |

## Tiêu chí nhận bài

Cả bảng tin và tìm theo từ khóa dùng chung [bộ lọc YC2](code/core/yc2_filter.py). Mỗi bài phải thuộc đúng nhóm, có ID khớp URL, có tác giả, có ngày đăng và thỏa cả hai điều kiện sau.

- Caption gốc chứa ít nhất **4 chữ Hán–Nôm** và không thuộc các mẫu loại trừ trong code tham khảo của thầy (ví dụ `每日一字`, `讀字時光`). Dấu câu và chữ Latin không được tính vào ngưỡng. Giữ nguyên caption khi xuất.
- Có dấu hiệu ảnh trong phần đính kèm của chính bài hoặc album. Chấp nhận đối tượng `Photo` có ID, hoặc trường ảnh có URL CDN Facebook hợp lệ rộng trên 400 px khi thiếu ID. Không tìm ảnh trong bình luận, tác giả hoặc bài chia sẻ lồng bên trong. Ảnh đại diện và ảnh xem trước video không đáp ứng điều kiện.

YC2 kiểm tra thông tin đính kèm Facebook trả về, không tải tệp để OCR. Một bài nhiều ảnh vẫn tính một lần theo ID. Nếu Facebook thiếu thông tin ảnh, bài bị bỏ qua với lý do `no_photo_evidence`. Kết quả không bảo đảm ảnh còn truy cập được hay chữ trên ảnh khớp caption.

Để tiếp tục cào theo từ khóa, xem [hướng dẫn keyword cycle](keyword/README.md). Chạy từ `projectCK/yc2` sau khi đã cài thư viện và lưu phiên Facebook. Giữ nguyên thư mục `.runs` của máy đang cào.

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 -u .\code\run_keyword_cycle.py --concurrency 1 --show
```

Cả cycle và bảng tin có mục tiêu mặc định 200.000 bài duy nhất đủ trường. Cycle dùng bản gộp chung, còn bảng tin cần thêm `--include-history` để tính cả các lượt đã lọc ảnh. Để thử trước, thêm `--target 10` vào lệnh cycle. Đây là tổng số bài đã lọc ảnh, gồm cả lịch sử mới.

Khi một cặp từ khóa và năm tải dở, crawler giữ các bài hợp lệ và chuyển sang việc tiếp theo. Nếu riêng truy vấn đã lọc năm báo giới hạn và không có `Retry-After`, chỉ cặp đó được hoãn 60 phút. Sau hai năm liên tiếp bị giới hạn, crawler nhường lượt cho từ khóa khác. Xem [cách xử lý giới hạn và hàng chờ](keyword/README.md#khi-facebook-giới-hạn-tìm-kiếm).

Khi có hạn chờ chung, lỗi giới hạn trước khi chọn năm hoặc ba lượt liên tiếp bị giới hạn mà không thêm được bài, cycle lưu vòng, in `PAUSED` và trả về PowerShell. Chạy lại cùng lệnh khi tìm kiếm hoạt động và đã qua mốc Facebook yêu cầu, nếu có. Nếu bản cũ đang in `WAITING`, nhấn Ctrl+C trước khi cập nhật.

## 1. Cập nhật mã từ GitHub

```powershell
Set-Location 'D:\Study\NLP'
git switch main
if ($LASTEXITCODE -ne 0) { throw 'Không chuyển được sang nhánh main.' }
git pull --ff-only origin main
if ($LASTEXITCODE -ne 0) { throw 'Git pull thất bại. Xem lỗi Git ở trên.' }

Set-Location '.\projectCK\yc2'
```

## 2. Chuẩn bị Python và đăng nhập

Chạy từ thư mục `yc2`. Tạo môi trường Python 3.12 một lần. Khi đã có `.venv-yc2`, bỏ dòng tạo môi trường và chạy lại lệnh cài thư viện sau khi `requirements.txt` thay đổi. Lệnh cài Chromium dùng phiên bản trình duyệt tương ứng với Playwright đã ghim trong dự án.

```powershell
py -3.12 -m venv .venv-yc2
& .\.venv-yc2\Scripts\python.exe -m pip install -r .\requirements.txt
& .\.venv-yc2\Scripts\python.exe -m playwright install chromium
```

Nếu thiếu `cookies.json` hoặc phiên Facebook hết hạn, mở Chromium để đăng nhập:

```powershell
$env:HEADLESS = '0'
$env:COOKIES_OUT = Join-Path $PWD 'cookies.json'
& .\.venv-yc2\Scripts\python.exe .\code\login.py
```

Sau khi đăng nhập trong Chromium, quay lại PowerShell và nhấn Enter để lưu phiên. `cookies.json` chỉ được cập nhật khi có cookie xác thực Facebook. Lệnh cào bảng tin đọc tệp này trực tiếp. Giữ tệp trên máy.

YC2 cũng đọc được bản xuất JSON từ Cookie-Editor của phiên Facebook trên máy bạn. Lưu tệp tại `projectCK/yc2/cookies.json`. Bộ đọc chỉ nạp cookie thuộc Facebook, chuyển `sameSite` và `expirationDate` sang định dạng Playwright trong bộ nhớ và giữ nguyên tệp gốc. Nếu có lỗi dạng `Cookie #2: invalid sameSite`, số thứ tự tính từ 1 trong danh sách gốc. Chỉ chia sẻ thông báo lỗi, không gửi tệp hay giá trị cookie.

Kiểm tra cả hai phiên Chromium ngoại tuyến trước khi chạy:

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 .\code\recover_legacy.py --check-browser --parallel --show
```

Nếu vẫn báo lỗi cookie, dùng `code/login.py` như hướng dẫn ở trên để đăng nhập lại. Sao lưu tệp cũ ở nơi riêng tư trước khi thay. Đọc được cookie trên máy chưa xác nhận Facebook còn chấp nhận phiên.

## 3. Cào bảng tin cơ bản

Chạy từ `projectCK/yc2`. Lệnh đầu đặt mục tiêu 200.000 bài. Lệnh thứ hai để thử nhanh 100 bài. Mỗi lệnh tạo một lượt mới và in log trong cửa sổ hiện tại.

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 -u .\code\run_basic.py
& .\.venv-yc2\Scripts\python.exe -X utf8 -u .\code\run_basic.py --target 100
```

Crawler cuộn bảng tin và lọc trùng `post_id` trong cùng lượt. Lệnh không dùng từ khóa, bộ lọc năm hay dữ liệu cũ từ lượt khác. Ghi lại dòng `Run directory:` để chạy tiếp khi cần. Mỗi dòng `[+]` là một bài đã lưu. Thêm `--show` để mở cửa sổ Chromium. Khi kết thúc, xem `validation.json` để biết có đạt mục tiêu hay đã dừng sớm.

### Tính cả dữ liệu YC2 đã cào

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 -u .\code\run_basic.py --include-history
```

Lệnh kiểm định các JSONL trong `.runs/new_crawl/`, kể cả các lượt theo từ khóa. Chỉ tính các bài đủ trường vào mục tiêu chung và cào thêm phần còn thiếu. Kết quả lọc trùng theo `post_id` nằm trong `.runs/final_valid/clean.jsonl` và báo cáo chung nằm trong `.runs/final_valid/merged_validation.json`. Các tệp nguồn được giữ nguyên.

## 4. Tiếp tục sau khi dừng hoặc crash

Thay đường dẫn mẫu bằng đúng thư mục ở dòng `Run directory:` của lượt trước. Mục tiêu vẫn là tổng số bài của cả lượt.

```powershell
$run = '.\.runs\new_crawl\yc2_basic_YYYYMMDD_HHMMSS_ffffff'
& .\.venv-yc2\Scripts\python.exe -X utf8 -u .\code\run_basic.py $run
```

Giữ nguyên thư mục chạy, đặc biệt là `posts.jsonl` và `yc2_checkpoint.json`. Crawler lưu checkpoint sau khi xử lý xong một trang. Nếu bị ngắt giữa trang, crawler có thể đọc lại trang đó và bỏ qua các bài đã ghi theo ID bài chuẩn. Crawler đọc được ID GraphQL cũ nếu ID khớp URL của bài trong đúng nhóm. Chẳng hạn, nếu đã lưu 3.200 bài, lượt tiếp theo chỉ cần thêm 6.800 bài duy nhất. Dùng thư mục chạy mới nếu lượt cũ được tạo trước khi có trường `date` và `author`.

Nếu dòng cuối bị ghi dở, bước gộp đọc các dòng đã hoàn chỉnh và giữ nguyên tệp nguồn. Khi chạy tiếp, tiến trình đang giữ khóa ghi sẽ sao lưu phần dở vào `torn-*.bak` trước khi phục hồi. Dòng cuối là JSON hợp lệ chỉ thiếu ký tự xuống dòng sẽ được giữ. Nếu lỗi nằm giữa tệp, kiểm tra dòng được báo trước khi tiếp tục. Sau ba lỗi trình duyệt liên tiếp, bảng tin dừng để kiểm tra mạng và Chromium.

### Cào bảng tin qua đêm trên Windows

Chạy từ thư mục `projectCK/yc2`. Thay đường dẫn bằng thư mục lượt cần tiếp tục.

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 -u .\code\run_basic.py '.\.runs\new_crawl\yc2_basic_YYYYMMDD_HHMMSS_ffffff' --overnight
```

Lệnh dùng checkpoint hiện có, đối chiếu `post_id` với dữ liệu trong `.runs/new_crawl/` và chỉ lưu bài mới. Console in `[+]` khi ghi bài. Khi bảng tin hết bài mới hoặc ngừng phản hồi, crawler nghỉ 10 phút rồi quét lại. Thêm `--show` nếu muốn thấy Chromium và tải ảnh. Nhấn `Ctrl+C` để dừng.

## 5. Kiểm tra và sao chép file nộp

Để kiểm định và gộp các lượt đã lưu trong `.runs/new_crawl/` mà không mở Facebook, chạy:

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 .\code\merge_runs.py
```

Lệnh ghi `.runs/final_valid/clean.jsonl` và `.runs/final_valid/merged_validation.json`. Báo cáo tính riêng từng lần gộp.

| Trường | Ý nghĩa |
|---|---|
| `previous_posts` | Số bài đã có trong kho sạch trước lần gộp |
| `added_posts` | Số ID được thêm trong lần gộp này |
| `already_clean` | Số ID khác nhau trong các tệp nguồn đã nằm trong kho sạch |
| `duplicates_removed` | Số dòng trùng giữa các dòng nguồn, trước khi đối chiếu kho sạch |
| `complete_posts` | Tổng sau khi gộp, bằng `previous_posts + added_posts` |

W4 có thể đã gộp hết bài trong phiên trước lần gộp cuối, nên `added_posts` ở báo cáo cuối có thể bằng 0. Xem `session +N` trong cửa sổ W4 để biết số bài tăng trong phiên.

Mỗi dòng là một bài, với năm trường theo thứ tự sau. Ngày dùng định dạng `YYYY/MM/DD` theo giờ Việt Nam. Bài thiếu tác giả hoặc ngày đăng bị bỏ qua.

```json
{"post_id":"123456789","url":"https://www.facebook.com/groups/322453387859386/posts/123456789/","caption":"至是書成宋濂為序以進賜名曰昭鑑錄以頒賜諸","date":"2026/12/10","author":"ABC"}
```

Script lưu `validation.json` cạnh `posts.jsonl`. Xem `unique_posts` để biết số bài duy nhất và `complete_posts` để biết số bài có đủ dữ liệu cả năm trường. Báo cáo cũng ghi số ngày, tác giả thiếu và số dòng có lỗi. Có thể chạy kiểm định riêng trên một lượt đã dừng:

```powershell
$run = '.\.runs\new_crawl\yc2_basic_YYYYMMDD_HHMMSS_ffffff'
& .\.venv-yc2\Scripts\python.exe .\code\merge_runs.py --validate (Join-Path $run 'posts.jsonl') --report (Join-Path $run 'validation.json')
```

Với keyword cycle, tệp kết quả chung là `.runs/final_valid/clean.jsonl` và báo cáo là `.runs/final_valid/merged_validation.json`. Kiểm tra `complete_posts`, `missing_date`, `missing_author` và `errors`. Kiểm định JSONL chỉ xét các trường đã lưu. Thông tin ảnh được kiểm tra khi cào.

### Đối chiếu kho cũ khi cần

Sau khi gộp dữ liệu mới, chạy lệnh chỉ đọc sau để phân loại kho cũ theo caption và đối chiếu ID. Lệnh không truy cập Facebook và không thay đổi hai kho.

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 .\code\merge_runs.py --audit
```

`seen_with_photo` đếm các ID cũ đã gặp lại trong bản gộp có ảnh. Với những ID còn lại, báo cáo liệt kê số caption ngắn, thuộc mẫu loại trừ, thiếu ngày hoặc tác giả, và số bài còn phải tra ảnh (`pending_photo_check`). Nếu chưa có bản gộp mới, chưa có ID nào được đối chiếu thành công. Không cộng số bài đang chờ vào mục tiêu.

### Chạy song song trong các cửa sổ riêng trên Windows

Dừng các lệnh cào trước đó. Từ `projectCK/yc2`, giữ nguyên `cookies.json`, kho cũ `.runs/legacy_raw/merged_posts.jsonl` và toàn bộ thư mục nguồn `.runs/new_crawl/yc2_*`. Chạy **một lệnh** để thử một cặp từ khóa–năm và tối đa 5 URL cũ.

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 -u .\code\run_workers.py --show --max-pairs 1 --url-limit 5
```

Cửa sổ chính in PID từng tiến trình. Windows mở thêm ba cửa sổ console, mỗi cửa sổ tự đóng khi hết việc. Sau khi W3 tạo kế hoạch đầu tiên, W1 và W2 có thể mở hai Chromium riêng bằng cùng phiên Facebook đã lưu. Bỏ `--show` để ẩn trình duyệt. Nếu một hàng đợi đã hết, chỉ trình duyệt có việc mới mở.

| Cửa sổ | Công việc |
| --- | --- |
| W1-search | Tìm bài theo từ khóa và năm. Nhận cả bài mới lẫn bài cũ vừa xác nhận đạt bộ lọc ảnh. Giữ checkpoint trong `.runs/new_crawl/yc2_recovery/shards/`. |
| W2-urls | Mở từng URL cũ chưa xác minh, kiểm tra ID, caption và bằng chứng ảnh. Bỏ qua ID đã nhận hoặc đã hoãn. Lưu trong `.runs/new_crawl/yc2_legacy_verified/`. |
| W3-plan | Xếp hạng cụm 2–4 chữ Hán theo năm trên caption hợp lệ của hai kho lúc bắt đầu. Chuẩn bị trước một lô, loại các cặp đã xong, chưa đến hạn hoặc cần duyệt. |
| W4-merge | Cửa sổ chính. Báo tiến độ mỗi 10 giây, gộp khi có thay đổi mỗi 60 giây và gộp lần cuối khi dừng. Có thể đổi khoảng gộp bằng `--merge-every 120`. |

W1 có thể sang lô kế tiếp khi W2 vẫn đang mở một URL. W2 tiếp tục khi W1 hết cặp tìm kiếm. Hai tiến trình dùng chung chỉ mục ID để cùng một bài chỉ được nhận một lần. `Search +N` và `URL +N` là số bài được mỗi tiến trình nhận trong phiên, có thể bao gồm bài cũ vừa xác nhận ảnh. Kiểm tra tổng `complete_posts` tại `.runs/final_valid/merged_validation.json` sau khi gộp.

Khi lượt thử kết thúc và Facebook cho phép tiếp tục, chạy lệnh sau cho đến khi đạt 200.000 bài đủ trường, hết việc hoặc gặp điều kiện dừng.

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 -u .\code\run_workers.py --show
```

Nhấn **Ctrl+C ở W4** rồi chờ `Final merge` nếu có dữ liệu. Khi gặp giới hạn Facebook hoặc yêu cầu đăng nhập, cả hai bên dừng. Chạy lại cùng lệnh sau thời gian chờ hoặc sau khi đăng nhập lại. Chương trình dựng lại chỉ mục từ JSONL đã lưu. Các URL hoãn cần xử lý riêng bằng `verify_legacy.py --retry`. Hai trình duyệt có thể chạm giới hạn chung sớm hơn. Chế độ cũ `recover_legacy.py --parallel` vẫn dùng một Chromium và đợi cả hai bên ở cuối mỗi lô.

### Phục hồi kho cũ theo từ khóa rồi kiểm tra URL

Dừng các lượt cào khác. Giữ cả `.runs/legacy_raw/merged_posts.jsonl` cũ, `.runs/final_valid/clean.jsonl` và các thư mục nguồn `.runs/new_crawl/yc2_*` trên máy. Chạy từ `projectCK/yc2` với phiên Facebook đã lưu ở mục 2. Lệnh sau tự chọn từ khóa, kiểm tra ảnh, gộp và chuyển sang các URL còn lại.

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 -u .\code\recover_legacy.py --show
```

Để xem trước, thêm `--dry-run`. Lệnh này chỉ đọc hai bản gộp và checkpoint, không mở Facebook và không ghi tệp. Để thử tối đa 5 cặp từ khóa và năm với Facebook, thêm `--max-pairs 5` thay cho `--dry-run`. Lượt thử vẫn lưu bài đạt và bỏ qua hàng đợi URL cuối cùng. Sau đó chạy lệnh chính để tiếp tục.

#### Kiểm tra Chromium khi chưa mở được URL

Nếu báo lỗi ngay sau `Parallel URL checks` và `urls_checked` bằng 0, thử lệnh sau trong thư mục `yc2`. Lệnh mở hai trang trống ngoại tuyến trong hai phiên riêng của cùng một Chromium. Lệnh không truy cập Facebook, không đọc hoặc ghi `.runs` và không hiển thị giá trị cookie.

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 .\code\recover_legacy.py --check-browser --parallel --show
```

- `[chromium/launch]` kèm `Missing Chromium` → chạy `& .\.venv-yc2\Scripts\python.exe -m playwright install chromium`.
- Lỗi hiển thị hoặc cửa sổ tự đóng → thử lại lệnh kiểm tra sau khi bỏ `--show`.
- `[cookies/read]`, `[search/cookies]` hoặc `[url/cookies]` → kiểm tra `cookies.json`. Nếu thiếu, sai định dạng hoặc hết hạn, dùng `code/login.py` ở mục 2.
- `[search/context]`, `[url/context]` hoặc lỗi mở trang trống → kiểm tra cài đặt Playwright và Chromium ở mục 2.

`Offline check passed` xác nhận Chromium và các cookie cần thiết có trên máy. Chỉ Facebook mới xác nhận phiên còn đăng nhập và được phép tìm kiếm. Khi đã hết hạn chờ, chạy thử một lô nhỏ như bên dưới.

#### Tìm bài và xác minh URL theo lô trong cùng một Chromium

Khi Facebook cho phép truy cập, có thể thử một lô nhỏ với một phiên tìm kiếm và một phiên kiểm tra URL. Chỉ chạy một lệnh trong một cửa sổ PowerShell.

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 -u .\code\recover_legacy.py --parallel --max-pairs 1 --urls-per-batch 2 --show
```

Bỏ `--max-pairs 1` để tiếp tục các lô và xử lý hàng đợi cuối. Mặc định `--parallel` cho phép kiểm tra tối đa 10 URL mỗi lô. Bỏ `--parallel` để trở về tuần tự. Tăng số yêu cầu đồng thời có thể làm Facebook giới hạn sớm hơn.

- Luồng URL ưu tiên ID ngoài dự đoán của lô, bỏ qua ID đã xác nhận hoặc hoãn. Cả hai luồng kiểm tra chung ID trước khi ghi. Mỗi luồng giữ tệp nguồn riêng, chương trình chỉ gộp sau khi cả hai đã đóng tệp.
- `urls_checked` đếm lượt kiểm tra URL đã bắt đầu. `recovered_by_url` nằm trong `recovered`. Bài tìm được qua URL không làm tăng hiệu quả ước tính của luồng từ khóa.
- Khi phát hiện giới hạn, chương trình dừng mở thêm trang, giữ các dòng đã ghi và áp dụng thời gian nghỉ chung. Chạy lại cùng lệnh khi hết hạn. Có thể dùng `--dry-run` để xem kế hoạch ngoại tuyến trong lúc chờ.

#### Chọn từ khóa và gộp kết quả

1. Lọc theo ID chuẩn, caption và metadata như `merge_runs.py --audit`. Chỉ dùng các bài còn chờ để chọn cụm 2–4 chữ Hán theo năm. Trong mỗi lô, mỗi ID chỉ đóng góp một lần vào độ phủ ước tính. `Projected coverage` là dự đoán từ caption.
2. Mặc định chạy lần lượt 5 cặp mỗi lô, mỗi cặp cần phủ thêm ít nhất 20 ID trong lô. Có thể thay đổi bằng `--batch-size` và `--min-gain`. Bỏ qua cặp đã xác nhận hết trang trong kho ảnh. Chỉ lưu bài vượt bộ lọc ảnh và đủ năm trường theo dữ liệu Facebook hiện tại. Bài mới ngoài kho cũ cũng được nhận.
3. Sau mỗi lô, gộp theo ID rồi xếp hạng lại dựa trên bài còn chờ. `recovered` đếm ID đang chờ đã tìm thấy ảnh trong lô, `new_posts` đếm bài mới ngoài kho cũ. `complete_posts` là tổng đã gộp. `pending_photo_check` vẫn bao gồm bài hoãn.
4. Khi hết cặp đủ độ phủ hoặc hai lô hoàn tất liên tiếp không phục hồi thêm ID, chương trình chuyển sang `verify_legacy.py` để mở từng URL chưa kiểm tra. Dùng `--url-limit 100` để giới hạn tổng cộng 100 URL trong lần chạy, kể cả bước song song. Để thử lại các URL đã hoãn, xem mục tiếp theo. Chương trình dừng khi đạt 200.000 bài đủ trường.

Chạy lại cùng lệnh sau Ctrl+C hoặc khi đã hết giới hạn và đăng nhập hợp lệ. Bước tìm kiếm dừng ngay khi Facebook báo giới hạn, tôn trọng `Retry-After` và đặt thời gian nghỉ một giờ nếu không có hạn chờ. Kết quả đã ghi trong từng thư mục năm vẫn được gộp khi chạy lại. Tìm kiếm dở có thể được xếp hạng lại và đọc từ đầu, các ID đã lưu được bỏ qua.

Kho cũ được giữ nguyên. Bản gộp ảnh ban đầu được sao lưu một lần tại `.runs/new_crawl/yc2_recovery/before_recovery.jsonl` nếu đã có dữ liệu. Cùng thư mục có `plan.json`, `last_batch.json`, `retry_queue.json` và checkpoint trong `shards/`. Khi chạy lại, công cụ đọc các ID trong kho sạch trước khi nhận bài mới. Kết quả chung luôn nằm tại `.runs/final_valid/clean.jsonl`.

### Mở lại bài cũ để xác minh ảnh

Dừng cycle trước khi đối chiếu. Lệnh sau dùng phiên Facebook trên máy trong `cookies.json`, mở lần lượt tối đa 10 bài chưa kiểm tra. Khi hết phiên, chạy lại `code/login.py` theo mục 2. Không gửi cookie vào chat, Git hoặc dịch vụ chuyển đổi.

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 -u .\code\verify_legacy.py --limit 10 --show
& .\.venv-yc2\Scripts\python.exe -X utf8 .\code\merge_runs.py --audit
```

- `--limit` giới hạn số link mở trong một lần. Chạy lại để xem lô mới. Thêm `--retry` để chỉ kiểm tra bài đã hoãn, theo thứ tự từ lần kiểm tra cũ nhất.
- Crawler kiểm tra đúng URL nhóm và ID bài, caption hiện tại khớp caption cũ sau khi chuẩn hóa khoảng trắng và có thông tin ảnh. Bản ghi giữ caption, tác giả và ngày từ kho cũ. Lệnh không dùng OCR.
- Mỗi bài đạt được ghi vào `.runs/new_crawl/yc2_legacy_verified/posts.jsonl`. Lệnh gộp lại kho ảnh sau khi có bài mới và khôi phục các bài đã ghi khi chạy tiếp. Không di chuyển tệp nguồn khỏi thư mục chạy.
- Bài đổi caption, thiếu bằng chứng ảnh hoặc không đọc được sẽ có lý do lưu trong `review.sqlite3`. Các bài này vẫn thuộc `pending_photo_check` cho đến khi có bằng chứng. Chương trình dừng nếu gặp giới hạn, yêu cầu đăng nhập hoặc ba trang liên tiếp không đọc được. Chạy lại khi đã có quyền truy cập và hết thời gian chờ.

Để kiểm thử checkpoint và bộ đếm bằng dữ liệu giả lập, chạy từ thư mục `yc2`.

```powershell
& .\.venv-yc2\Scripts\python.exe -m unittest discover -s tests -p 'test_*.py' -v
```

## 6. Chạy YC2 bằng Docker

Trong Bash, từ thư mục `projectCK/yc2`, đặt `cookies.json` đã tạo ở bước 2 vào thư mục đang đứng. Cấu hình Docker cho phép `pwuser` đọc cookie, ghi vào thư mục `data` và chạy Chromium với sandbox. Tải `seccomp_profile.json` theo [hướng dẫn Playwright dành cho crawler](https://playwright.dev/python/docs/docker#crawling-and-scraping). Dùng cùng thư mục `data` khi chạy lại để giữ checkpoint.

```bash
mkdir -p data
cp cookies.json data/cookies.json
docker build -t projectck-yc2 .
docker run --rm --init --ipc=host --security-opt seccomp=seccomp_profile.json \
  --mount "type=bind,source=${PWD}/data,target=/data" \
  -e GROUP_URL=https://www.facebook.com/groups/322453387859386/ \
  -e YC2_JSONL_ONLY=1 -e TARGET_POSTS=10000 projectck-yc2
```

Kết quả nằm ở `data/photos/posts.jsonl` và checkpoint ở `data/photos/yc2_checkpoint.json`. Mã crawler mẫu của thầy nằm trong [code.zip](../reference/code.zip).
