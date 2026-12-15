# Lấy từ khóa tìm kiếm từ caption YC2

Chạy từ `projectCK/yc2` để xem tất cả cụm chữ Hán đủ điều kiện, theo số bài chứa cụm. Mỗi cụm được đếm tối đa một lần trên mỗi `post_id`. Mặc định một cụm phải xuất hiện trong ít nhất 20 bài.

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 .\keyword\extract_keywords.py .\.runs\legacy_raw\yc2_parallel_50000\posts.jsonl
```

Có thể nhập nhiều tệp JSONL trong cùng lệnh hoặc thêm `--output .\keyword\keywords.json` để lưu danh sách. Dùng `--limit` để đổi số cụm xuất ra và `--min-posts` để đặt số bài tối thiểu cho mỗi cụm.

Các mục là cụm liên tiếp từ 2 đến 4 chữ Hán trong caption, dùng làm ứng viên thử tìm kiếm. Số bài phản ánh dữ liệu đã cào. Một cụm phổ biến trong kho hiện có vẫn có thể trả về ít bài mới khi tìm trên Facebook.

## Cào theo danh sách từ khóa

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 .\keyword\extract_keywords.py .\.runs\legacy_raw\yc2_parallel_50000\posts.jsonl --output .\keyword\keywords.json
& .\.venv-yc2\Scripts\python.exe -X utf8 -u .\code\crawl_keywords.py
```

Crawler mặc định mở một phiên Chromium. Dùng `--concurrency N` để đặt số phiên đồng thời, với `N` từ 1 đến 10. Mỗi phiên mở một Chromium riêng để quét các năm của một từ khóa theo thứ tự từ năm hiện tại lùi về 2012. [Mục Giới thiệu của nhóm](https://www.facebook.com/groups/322453387859386/about/) ghi ngày tạo 29/11/2012. Khi xong một năm, crawler lưu `checkpoint.json` và `crawl.log`, kiểm định JSONL của năm đó rồi thêm bài mới vào `.runs/new_crawl/yc2_keyword_search/posts.jsonl`. Mặc định dùng `.runs/final_valid/clean.jsonl`. Dùng `--base` để chỉ định tệp đã lọc ảnh trong `.runs/new_crawl/`, hoặc `--oldest-year` để đổi năm cũ nhất.

Chạy lại cùng lệnh để bỏ qua các năm đã gộp. Năm dang dở được quét lại từ đầu kết quả tìm kiếm và lọc theo ID đã lưu. `--show` mở cửa sổ Chromium để quan sát.

Crawler chỉ đánh dấu hết một năm khi nhận được tín hiệu kết thúc phân trang từ Facebook. Nếu còn lỗi tải trang hoặc chưa thấy tín hiệu đó, lượt giữ checkpoint để thử lại.

## Chạy lặp từ trích từ khóa đến gộp dữ liệu

Từ `projectCK/yc2` trên Windows, dùng lệnh dưới đây. Lần đầu áp dụng [tiêu chí ảnh và caption](../README.md#tiêu-chí-nhận-bài), cycle khởi tạo bộ đếm riêng trong `.runs/new_crawl/` từ vòng 1. Các lần sau tiếp tục từ checkpoint tại đó. Caption cũ trong `.runs/legacy_raw/merged_posts.jsonl` chỉ được dùng để tìm từ khóa. Nếu chưa có caption để trích từ khóa, chạy bảng tin trước.

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 -u .\code\run_keyword_cycle.py --concurrency 1 --show
```

- Mặc định dừng khi đủ **200.000 bài duy nhất có ảnh và đủ năm trường**. Đặt `--target N` để thử một mốc tổng nhỏ hơn, tính cả lịch sử. Ví dụ, nếu đã đủ 10 bài có ảnh, `--target 110` yêu cầu thêm 100 bài đủ trường. Nếu đã đạt, lệnh kết thúc trước khi mở trình duyệt.
- Mỗi vòng chọn tối đa 10 từ khóa. `--concurrency 1` mở lần lượt từng phiên. `--oldest-year 2012` đặt năm cuối, `--pause-minutes 5` đặt khoảng nghỉ giữa các vòng, `--limit N` chỉ xét N ứng viên đứng đầu bảng xếp hạng. Vòng đang dở giữ nguyên khoảng năm đã lưu.
- Crawler lưu từng bài vào JSONL của cặp từ khóa và năm. Khi đạt mốc giữa trang, chương trình gộp và kiểm tra lại số bài đủ trường. Năm chưa xử lý hết vẫn có thể chạy tiếp khi nâng mục tiêu.
- Chỉ xác nhận hết năm nếu phản hồi chính cho thấy chuỗi phân trang hợp lệ và trang cuối đã hết kết quả. Lần chạy tiếp sẽ quét lại năm dang dở từ đầu kết quả và bỏ ID đã lưu. Các năm đã hoàn thành từ phiên bản trước được giữ nguyên.
- Trình trích từ khóa lưu danh sách ở `.runs/new_crawl/keyword_candidates.json` và chỉ mục ID, caption, số lần xuất hiện ở `.runs/new_crawl/keyword_cache.sqlite3`. Mỗi vòng vẫn đọc bản gộp để phát hiện dòng sửa hoặc xóa. Chỉ tách lại cụm chữ khi caption thay đổi, thêm hoặc bị xóa. Giữ các tệp này trên máy.

### Khi có lỗi

| Tình huống | Hành vi |
|---|---|
| Một năm lỗi hoặc thiếu tín hiệu kết thúc | Đưa cặp đó vào hàng chờ. Tiếp tục các cặp chưa thử trong lô, sau đó chuyển vòng mới. |
| Tải dở nhưng đã có bài mới hợp lệ | Ghi `partial_search`, giữ bài trong tệp của năm và thêm ngay vào `posts.jsonl` của vòng. Chuyển sang cặp kế tiếp, xét lại sau ít nhất 10 phút. |
| Lỗi cục bộ chưa có thêm bài, lần 1 và 2 | Thử lại sau ít nhất 10 và 20 phút tương ứng khi cycle còn chạy và đến bước xét hàng đợi. |
| Lỗi cục bộ lần 3 liên tiếp không có bài mới | Ghi `review_required`. Kiểm tra `crawl.log` và `date_filter.png` nếu có. Dùng thêm `--retry-review` sau khi đã xử lý nguyên nhân. |
| 20 lần cuộn liên tiếp không có trang kết quả mới hoặc 15 phút cho một cặp | Hoãn cặp để tránh treo. |
| 5 lỗi tìm kiếm liên tiếp không có bài mới | Dừng vòng để kiểm tra mạng hoặc thay đổi giao diện Facebook. |
| Facebook yêu cầu đăng nhập | Chạy `code/login.py` theo [README YC2](../README.md) rồi chạy lại lệnh cycle. |
| Facebook trả HTTP 429 hoặc GraphQL 1675004 | Giữ bài hợp lệ và ghi checkpoint. Xem bên dưới để phân biệt hoãn một cặp với dừng cả phiên. |

Nếu phản hồi có dòng JSON hỏng, lỗi GraphQL cục bộ, hoặc tải quá 15 giây khi đọc nội dung phản hồi, crawler giữ các bài đã đọc được và đủ trường. Mỗi bài phải thuộc đúng nhóm và năm. Dòng `saved +2 (2 total), deferred (partial_search)` nghĩa là đã lưu thêm hai bài, năm này vẫn chưa hoàn tất. Lần sau crawler quét lại năm đó và lọc trùng theo ID.

### Khi Facebook giới hạn tìm kiếm

- Sau khi chọn năm, nếu truy vấn tìm kiếm trả HTTP 429 hoặc GraphQL 1675004 mà thiếu `Retry-After`, crawler ghi `deferred (rate_limit)`, hoãn riêng cặp đó 60 phút rồi chuyển năm. Đây là khoảng nghỉ do chương trình đặt. Xem `retry_after` trong checkpoint hoặc giờ địa phương trong `crawl.log`.
- Sau hai năm liên tiếp bị giới hạn cùng một từ khóa, crawler chuyển các năm chưa thử của từ khóa đó xuống cuối lượt. Ví dụ với một phiên, nếu A năm 2026 và 2025 bị hoãn thì đến lượt B, sau đó mới quay lại A năm 2024. Các cặp đã hoãn nằm trong `retry_queue.json`. Cycle xét lại khi đến hạn ở cuối vòng hoặc khi hết từ khóa mới.
- Crawler dừng cả phiên khi Facebook yêu cầu chờ qua `Retry-After`, khi giới hạn xuất hiện trước lúc lọc năm hoặc ở truy vấn khác, hoặc khi ba lượt liên tiếp báo giới hạn mà không có bài mới. `RATE LIMIT` báo đang gộp và kiểm định bài đã lưu. `PAUSED` trả về PowerShell và giữ vòng đang dở. Chạy lại cùng lệnh khi tìm kiếm hoạt động và đã qua hạn chung, nếu có.
- Hạn chung nằm trong `.runs/new_crawl/facebook_retry_after.txt` và áp dụng cả cho bảng tin. Khi nâng cấp, nhấn Ctrl+C nếu bản cũ đang in `WAITING`. Cycle tự chuyển mốc 60 phút cũ về từng cặp nếu xác định được mốc đó do bản cũ tính từ thời điểm ghi checkpoint. Các mốc chưa rõ nguồn được giữ nguyên.
- `Step failed` vẫn được dùng cho lỗi thực thi, chẳng hạn gộp dữ liệu thất bại. Kiểm tra thông báo lỗi ngay phía trên.

Khi không còn từ khóa mới hoặc cặp đến hạn, cycle in số cặp còn hoãn và thoát. Chạy lại lệnh sau khi đến hạn. Khi ngắt bằng Ctrl+C, giữ nguyên `.runs`. Trạng thái vòng nằm trong `.runs/new_crawl/keyword_cycle.json`, từng năm có `checkpoint.json` riêng. Không cần xóa checkpoint để nâng cấp.

### Xem hàng chờ và hiệu suất

Thay số vòng bằng vòng muốn xem. Tệp `keyword_stats.csv` và bảng `jobs` trong `jobs.sqlite3` được tạo từ checkpoint khi tiến trình tìm kiếm kết thúc. Có thể tạo lại báo cáo ngoại tuyến bằng lệnh sau.

```powershell
$run = '.\.runs\new_crawl\yc2_keyword_cycle_000001'
& .\.venv-yc2\Scripts\python.exe -X utf8 .\code\core\search_stats.py $run
Import-Csv "$run\keyword_stats.csv" |
    Select-Object keyword, year, status, attempts, posts, posts_per_hour, duplicates, empty_caption, too_few_han, blacklist, no_photo_evidence, missing_author, missing_date
(Get-Content "$run\retry_queue.json" -Encoding UTF8 -Raw | ConvertFrom-Json).deferred
Get-Content .\.runs\final_valid\merged_validation.json -Raw | ConvertFrom-Json |
    Select-Object unique_posts, complete_posts, missing_author, missing_date, errors
```

`posts` là số bài trong tệp của từng cặp, `posts_per_hour` tính theo số bài mới và thời gian xử lý đo được từ phiên bản có thống kê. Các lượt cũ chưa đo thời gian để trống tốc độ. Bộ đếm bài trùng và lý do loại tính theo lượt gặp, có thể bao gồm các lần quét lại. Dùng `complete_posts` trong báo cáo gộp để theo dõi mục tiêu chung.
