# Lấy từ khóa tìm kiếm từ caption YC2

Chạy từ `projectCK/yc2` để xem tất cả cụm chữ Hán đủ điều kiện, theo số bài chứa cụm. Mỗi cụm được đếm tối đa một lần trên mỗi `post_id`. Mặc định một cụm phải xuất hiện trong ít nhất 20 bài.

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 .\keyword\extract_keywords.py .\.runs\yc2_parallel_50000\posts.jsonl
```

Có thể nhập nhiều tệp JSONL trong cùng lệnh hoặc thêm `--output .\keyword\keywords.json` để lưu danh sách. Dùng `--limit` để đổi số cụm xuất ra và `--min-posts` để đặt số bài tối thiểu cho mỗi cụm.

Các mục là cụm liên tiếp từ 2 đến 4 chữ Hán trong caption, dùng làm ứng viên thử tìm kiếm. Số bài phản ánh dữ liệu đã cào. Một cụm phổ biến trong kho hiện có vẫn có thể trả về ít bài mới khi tìm trên Facebook.

## Cào theo danh sách từ khóa

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 .\keyword\extract_keywords.py .\.runs\yc2_parallel_50000\posts.jsonl --output .\keyword\keywords.json
& .\.venv-yc2\Scripts\python.exe -X utf8 -u .\code\crawl_keywords.py
```

Crawler mặc định mở một phiên Chromium. Dùng `--concurrency N` để đặt số phiên đồng thời, với `N` từ 1 đến 10. Mỗi phiên mở một Chromium riêng, giữ một từ khóa và quét từ năm hiện tại lùi về 2012. [Mục Giới thiệu của nhóm](https://www.facebook.com/groups/322453387859386/about/) ghi ngày tạo 29/11/2012. Khi xong một năm, crawler lưu `checkpoint.json` và `crawl.log`, kiểm định JSONL của năm đó rồi thêm bài mới vào `.runs/yc2_keyword_search/posts.jsonl`. Tệp gộp cũ được dùng làm nguồn và giữ nguyên. Dùng `--base` nếu muốn chỉ định tệp gốc khác, hoặc `--oldest-year` để đổi năm cũ nhất.

Chạy lại cùng lệnh để bỏ qua các năm đã gộp. Năm dang dở được quét lại từ đầu kết quả tìm kiếm và lọc theo ID đã lưu. `--show` mở cửa sổ Chromium để quan sát.

Crawler chỉ đánh dấu hết một năm khi nhận được tín hiệu kết thúc phân trang từ Facebook. Nếu còn lỗi tải trang hoặc chưa thấy tín hiệu đó, lượt giữ checkpoint để thử lại.

## Chạy lặp từ trích từ khóa đến gộp dữ liệu

```powershell
& .\.venv-yc2\Scripts\python.exe -X utf8 -u .\code\run_keyword_cycle.py
```

Mỗi vòng trích từ khóa đủ điều kiện từ `.runs/merged_posts.jsonl`, chọn tối đa 10 từ khóa chưa hoàn tất, cào song song rồi kiểm định và gộp lại toàn bộ `.runs`. Sau khi gộp thành công, lệnh ghi phạm vi năm đã quét của từng từ khóa vào `.runs/keyword_cycle.json`. Vòng sau bỏ qua từ khóa đã quét đủ phạm vi mong muốn. Lệnh tự dừng khi không còn từ khóa đủ điều kiện chưa quét. Nếu chưa có bản gộp, lệnh tạo bản đầu tiên từ dữ liệu cũ trước khi trích từ khóa.

Nhấn `Ctrl+C` để dừng. Chạy lại cùng lệnh để tiếp tục bước dang dở. Nếu một bước lỗi, lệnh báo lỗi và giữ trạng thái để chạy tiếp. Dùng `--limit`, `--oldest-year` và `--pause-minutes` để đổi số từ khóa, năm cũ nhất và thời gian nghỉ.

Khi chạy tiếp, crawler chỉ mở Chromium cho từ khóa còn năm chưa hoàn tất. Nếu bước cào bị gián đoạn, cycle thử kiểm định và gộp các bài đã lưu rồi giữ bước cào để tiếp tục. Dùng `--show` với `run_keyword_cycle.py` để quan sát Chromium. Nếu nút chọn ngày đăng không xuất hiện, crawler lưu `date_filter.png` cạnh checkpoint khi chụp được ảnh.

Nếu crawler báo `Facebook requires login`, chạy `code/login.py` để đăng nhập lại trong Chromium và lưu phiên mới, rồi chạy lại cùng lệnh cycle. Các năm đang dở tiếp tục từ thư mục checkpoint hiện tại.

Nếu Facebook trả về giới hạn yêu cầu, chờ đến khi truy cập bình thường rồi chạy lại cycle với `--concurrency 1`. Tham số này chỉ giới hạn số phiên trình duyệt cùng lúc. Cycle tiếp tục dùng danh sách và checkpoint của vòng đang dở.

Một lỗi tìm kiếm riêng của một từ khóa và năm sẽ ghi lý do vào checkpoint của năm đó. Crawler tiếp tục các năm và từ khóa còn lại trong đợt hiện tại. Xem `retry_queue.json` trong thư mục lượt để biết các cặp cần thử lại. Khi chạy lại, các cặp chưa thử được ưu tiên trước cặp đã hoãn. Lượt chỉ được tính hoàn tất khi hết cặp dang dở. Nếu Facebook báo giới hạn yêu cầu, crawler lưu cặp đang xử lý và dừng lượt. Chạy lại sau khi Facebook cho tìm kiếm bình thường.
