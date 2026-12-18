# YC2 V2 · Thu thập bài trong một nhóm Facebook

SQLite lưu bài, tiến độ và phiên. Mỗi lần chỉ có một tiến trình ghi và một Chromium. Lệnh `workers` mở tối đa hai tab dùng chung phiên đăng nhập trong nhóm đã cấu hình. Chỉ dùng với tài khoản và nhóm được phép truy cập. Chương trình dừng khi Facebook yêu cầu đăng nhập hoặc xác minh. Nếu Facebook giới hạn truy cập, lệnh dừng hoặc chờ theo tùy chọn đã đặt.

## Chọn cách thu thập với `workers`

Dừng tiến trình ghi cũ bằng Ctrl+C. Nếu có dữ liệu từ các bản YC2 trước, [gộp kho](#kho-chung-yc2) bằng `merge --both` để đối chiếu ID. Chạy các lệnh sau trong PowerShell để sao lưu rồi thử một lượt.

```powershell
Set-Location D:\Study\NLP\projectCK\yc2_v2
$py = '.\.venv\Scripts\python.exe'
& $py -X utf8 -m yc2_v2 backup
if ($LASTEXITCODE -ne 0) { throw 'Sao lưu chưa thành công.' }
& $py -X utf8 -u -m yc2_v2 workers --show --feed-pages 3 --urls 5
```

Sau lượt thử, chọn **một** trong ba lệnh sau. Mỗi lệnh dùng `--auto` để chạy nhiều lượt, `--wait-on-limit` để chờ khi Facebook giới hạn truy cập và `--show-posts` để xem trước bài vừa lưu. Thêm `--show` để mở cửa sổ Chromium, nếu bỏ qua thì chương trình dùng `browser.headless`.

```powershell
# Tìm bài chưa từng có trong cả hai kho
& $py -X utf8 -u -m yc2_v2 workers --mode new --auto --wait-on-limit --show-posts

# Vừa tìm bài vừa kiểm tra ảnh bài cũ
& $py -X utf8 -u -m yc2_v2 workers --mode mixed --auto --wait-on-limit --show-posts

# Chỉ kiểm tra ảnh qua URL bài đã biết
& $py -X utf8 -u -m yc2_v2 workers --mode review --auto --wait-on-limit --show-posts
```

| Chế độ | Giới hạn mặc định mỗi lượt | Khi nào lượt đó được tính là có tiến triển? |
|---|---|---|
| `new` | 5 trang bảng tin, không mở URL bài cũ. Thêm `--searches 1` hoặc `--keyword 楷書` để bật tìm kiếm dự phòng. | Có ít nhất một ID chưa từng có trong kho V2 lẫn kho cũ (`new_posts`). |
| `mixed` (mặc định) | 5 trang bảng tin, 5 URL và 1 từ khóa dự phòng. | Khi bật tìm bài, bảng `posts` tăng nhờ ID mới hoặc bài cũ vừa đạt chuẩn (`new_posts + recovered`). |
| `review` | 5 URL, không đọc bảng tin hay tìm từ khóa. | Có bài được bổ sung thông tin ảnh (`photo_backfilled`) hoặc được khôi phục (`recovered`). Quy tắc này cũng áp dụng khi chỉ bật URL ở `mixed`. |

Không có `--auto` thì lệnh kết thúc sau một lượt. Với `--auto`, mặc định dừng sau **3 lượt liên tiếp** không có tiến triển theo bảng trên. Dùng `--idle-batches 5` để tăng ngưỡng lên 5 lượt. Ví dụ, nếu chỉ bổ sung thông tin ảnh cho các bài đã có trong `posts`, lượt đó giúp `review` tiếp tục nhưng vẫn tính là không có tiến triển với `new` hoặc `mixed` đang tìm bài.

Chương trình cũng dừng khi đạt `group.target_posts`, hết việc đến hạn, hết thời gian một lượt hoặc gặp lỗi truy cập. Lỗi đăng nhập hoặc giới hạn của Facebook ảnh hưởng đến cả hai tab. Xem [cách xử lý khi bị giới hạn](#bài-đầu-trang-và-giới-hạn-của-facebook) trước khi chạy lại. Không chạy hai lệnh ghi cùng lúc.

### Bảng tin, từ khóa và hàng chờ URL

- Bảng tin dùng `?sorting_setting=CHRONOLOGICAL` để đọc từ mới đến cũ. Ngay cả ở `new`, nếu gặp lại bài cũ trong bảng tin, chương trình vẫn có thể xác minh ảnh hoặc khôi phục bài đó. Tìm kiếm theo từ khóa chỉ thêm ID chưa từng có trong cả hai kho.
- Khi bật dự phòng, chương trình tìm từ khóa nếu đã hết bảng tin hoặc đã đọc được trang hợp lệ nhưng cả lượt không gặp ID mới. Trong phiên tự động, chương trình giữ nguyên tab bảng tin và dùng tab thứ hai để tìm kiếm sau khi kiểm tra xong các URL của lượt đó.
- Sau **3 từ khóa liên tiếp** không cho ID mới, tìm kiếm tạm ngừng 3.600 giây (log `search paused`). Khi dùng từ khóa dự phòng cho bảng tin, thời hạn này được lưu trong SQLite nên vẫn có hiệu lực khi chạy lại lệnh. Bảng tin và hàng chờ URL vẫn có thể tiếp tục.
- Có 26 từ khóa thư pháp mặc định. Dùng `--keyword 楷書 --keyword 行書` để thay danh sách. Mỗi từ khóa được cuộn tối đa năm lần và tối đa `max_idle_scrolls`. Lấy mẫu chưa chứng minh đã hết bài. Ngoài thời hạn chung cho tìm kiếm dự phòng, từng từ khóa có lịch riêng. Nếu nhận được bài hợp lệ thì hoãn từ khóa đó 24 giờ, nếu chưa nhận được thì hoãn một giờ. Khi hết từ khóa đến hạn, tab kiểm tra URL có thể tiếp tục riêng.
- Tab URL luân phiên mở bài V2 thiếu thông tin ảnh và bài cũ qua lọc caption. Chương trình đối chiếu nhóm, ID, caption, đính kèm và cả tác giả, ngày đăng khi Facebook trả về. `photo_backfilled` bổ sung thông tin ảnh cho bài V2 đã tính. `recovered` đưa bài cũ vào `posts` và tăng `complete_posts`.
- Thông tin ảnh gồm chiều rộng và định dạng. Công cụ không đánh giá nội dung chữ trong ảnh. Kết quả `inconclusive` nghĩa là chưa đủ bằng chứng. Bài vẫn nằm trong kho và được hoãn 24 giờ. Lần sau ưu tiên URL chưa kiểm tra. Trường `review_queue.ready` trong `status` bằng `v2_unverified + pending_photo_check - deferred`. Ví dụ 4.087 bài V2 thiếu thông tin ảnh và 38.312 bài cũ đang chờ tạo thành 42.399 URL nếu chưa hoãn bài nào.

### Giới hạn mỗi lượt và cách chạy tiếp

- Mỗi tham số `--feed-pages`, `--searches`, `--urls` được giới hạn riêng bởi `crawl.max_pages_per_run`. Không bật `--urls` với `new`. Với `review`, chỉ chỉnh số URL bằng `--urls`. Hai tab dùng chung khoảng cách `page_pause_seconds` giữa các lần bắt đầu điều hướng hoặc cuộn. Mỗi lượt có giới hạn `max_minutes_per_run`.
- Ở chế độ mặc định `mixed`, lệnh cũ có `--searches` hoặc `--keyword` mà không có `--feed-pages` vẫn bỏ qua bảng tin. Dùng `workers --feed-pages 3 --keyword 楷書` để đặt từ khóa dự phòng, `workers --feed-pages 3 --searches 0 --urls 0` để chỉ đọc bảng tin hoặc `workers --searches 0 --urls 5` để chỉ kiểm tra URL.
- Trong cùng phiên `workers --auto`, các lượt đọc bảng tin liên tiếp dùng lại tab đang mở và vị trí phân trang (checkpoint). Trình duyệt dùng tối đa hai tab. Nếu dừng bằng Ctrl+C, chạy lại cùng lệnh để dùng tiếp checkpoint theo thời gian, kho bài và lịch thử đã lưu. Từ khóa đang dở có thể được đọc lại, ID đã lưu sẽ được loại trùng. `workers` giữ nguyên `last_session` của lệnh `run`.
- Dùng `status` và `validate --verified-only` ở terminal khác để theo dõi. Trong `status`, `complete_posts` vẫn gồm bài V2 chưa có thông tin ảnh. Số đã có thông tin ảnh bằng `complete_posts - review_queue.v2_unverified`. Xem [cách xuất JSONL hằng ngày](#kiểm-định-và-xuất-jsonl). Tệp kiểm kê được cập nhật khi chạy lại `merge --both` sau khi dừng.

### Đọc log trên PowerShell

`workers`, `run` và `resume` mặc định hiện biểu tượng, giờ địa phương và tiến độ bằng tiếng Việt khi chạy trực tiếp trong terminal. Muốn xem cả ngày đăng, tác giả và 20 chữ Hán–Nôm đầu của mỗi bài vừa lưu, dùng `--show-posts`.

```powershell
& $py -X utf8 -u -m yc2_v2 workers --auto --wait-on-limit --show-posts
```

Ví dụ minh họa khi lưu một bài rồi Facebook giới hạn phân trang.

```text
[09:20:00] ▶ Phiên 1 · 6.998/200.000 bài · Từ checkpoint
[09:20:00] 🌐 https://www.facebook.com/groups/322453387859386/?sorting_setting=CHRONOLOGICAL
[09:20:00] 📖 Bảng tin mới đến cũ · Tối đa 5 trang
[09:20:02]   [+] 1 · 2026/12/17 · Minh Anh · 書法同好
[09:20:02] 📥 HTML đầu trang · 1 bài đạt bộ lọc · +1 mới · Tổng 6.999
[09:20:03] ⚠️ Facebook giới hạn truy cập 1675004 (1/5) · Đã lưu +1 bài · Checkpoint giữ nguyên · Tổng 6.999
[09:20:03] ⏳ Nghỉ 300s · Thử lại lúc 09:25:03 ngày 17/12 · Ctrl+C để dừng
```

- `[+]` đếm bài vừa thêm vào bảng `posts` trong lần chạy lệnh này, kể cả bài cũ vừa đạt chuẩn. Số đếm tiếp tục qua các phiên tự thử lại. Bài trùng và bài chỉ bổ sung thông tin ảnh không có dòng `[+]`.
- 📄 cho biết kết quả từng trang. 💾 tổng kết cả lượt. 📊 ước tính tốc độ tìm ID mới của từng nguồn. Các dòng này mô tả cùng dữ liệu nên không cộng dồn với nhau.
- `--show` mở Chromium. `--show-posts` chỉ bật xem trước trên log dạng đẹp. Bỏ `--show-posts` khi chia sẻ màn hình. Tệp `.runs/logs/crawler.jsonl` luôn giữ JSON và không lưu bản xem trước.
- Khi chuyển hướng đầu ra hoặc dùng pipe, chế độ mặc định `--log-format auto` giữ JSON. Có thể chọn `--log-format json` hoặc `--log-format pretty` để cố định định dạng. Nếu chuyển hướng chế độ `pretty` kèm `--show-posts`, tệp chuyển hướng sẽ chứa cả bản xem trước.
- Các lệnh `status`, `stats` và `validate` vẫn xuất JSON.

### Bài đầu trang và giới hạn của Facebook

Khi mở bảng tin, `workers`, `run` và `resume` đọc các bài nhúng trong HTML trước khi xử lý phản hồi phân trang. Công cụ đọc cả HTML ban đầu và nội dung còn lại trong trình duyệt, áp dụng cùng bộ lọc nhóm, ảnh, caption, tác giả và ngày. Bài hợp lệ được lưu ngay vào SQLite. Trùng ID chỉ tính một lần vào kho. HTML thiếu thông tin không tạo bản ghi loại vĩnh viễn và không làm thay đổi vị trí phân trang.

Nếu hai phiên đều thấy một bài nhúng nhưng chỉ phiên đầu ghi thêm bài, hãy xem số bài trùng của phiên sau. Bảng dưới đây giải thích các trường tương ứng trong `.runs/logs/crawler.jsonl`.

| Log | Cách đọc |
|---|---|
| `initial HTML` | `candidates` là số ID đạt bộ lọc trong HTML. `inserted` đếm bài vừa thêm, `duplicates` đếm bài đã có trong bảng `posts`. |
| `chronological feed started` | `continued=true` cho biết lượt mới dùng lại tab bảng tin. `start_tag` là mã vị trí bắt đầu lượt. |
| `page committed` | `page` đếm trang trong phiên đọc bảng tin, `batch_page` đếm trang trong lượt. Xem `status` để biết tổng số trang trọn vẹn đã lưu. |
| `chronological batch` | So sánh `checkpoint_tag` cuối lượt với `start_tag` đầu lượt kế tiếp. `feed_advanced` cho biết vị trí phân trang đã thay đổi hay đã đến cuối bảng tin. |
| `batch saved` | Tổng kết lượt vừa hoàn tất cho các tab đang chạy. Xem bảng chỉ số dưới đây. |
| `Facebook rate limit` | `added_to_posts` là số bài đã thêm trong phiên từ cả hai tab. `feed_advanced` cho biết checkpoint thời gian có thay đổi hay không. Có thể đã thêm bài mà vẫn chưa đi tiếp được. |
| `waiting for Facebook cooldown` | `seconds` và `retry_at` cho biết thời gian chờ và giờ thử lại theo múi giờ máy chạy. |

Trong các dòng `page committed` liên tiếp, so sánh `checkpoint_tag` của trang trước với `request_tag` của trang tiếp theo, kể cả khi qua lượt mới. Hai mã trùng nhau cho biết chương trình đã đọc tiếp từ vị trí vừa lưu. Mã là dấu băm rút gọn của cursor, `start` chỉ đầu bảng tin và `end` chỉ điểm kết thúc. Nếu vị trí không khớp hoặc bị lặp, chương trình dừng để giữ checkpoint.

Mặc định `workers --auto` dừng khi bị giới hạn. Để tự chờ rồi thử tiếp, dùng lệnh sau.

```powershell
& $py -X utf8 -u -m yc2_v2 workers --auto --wait-on-limit
```

- Chỉ `workers` có tùy chọn này. Mỗi lần bị giới hạn, chương trình đóng các tab đang mở và Chromium, nhả khóa ghi rồi chờ. Khi chạy lại, chương trình kiểm tra thời hạn đã lưu trước khi mở trình duyệt. Không chuyển sang từ khóa khác trong lúc bị giới hạn.
- Với mã GraphQL `1675004`, bốn lần chờ tối thiểu lần lượt là 5, 10, 20 và 40 phút. Nếu có thời gian chờ dài hơn từ Facebook hoặc SQLite, chương trình giữ mốc muộn hơn. HTTP 429/503 thiếu `Retry-After` dùng một giờ. Đến phiên bị giới hạn thứ năm trong cùng lệnh, chương trình lưu thời hạn và dừng. Nhiều phản hồi lỗi trong cùng phiên chỉ tính một lần.
- Đăng nhập lại, xác minh tài khoản, lỗi trình duyệt hoặc dữ liệu hỏng cần xử lý riêng. Ctrl+C khi đang chờ vẫn giữ thời hạn và dữ liệu. Để tiếp tục, chạy lại cùng lệnh.

### Khi gặp `Cannot read feed page. Checkpoint retained.`

Chương trình giữ nguyên các bài và vị trí của trang gần nhất đã ghi thành công. Với `workers --auto`, nếu Chromium không đọc được nội dung phản hồi hoặc hết thời gian đọc, chương trình mở lại tab bảng tin **tối đa một lần trong mỗi phiên**. Tab mới dùng chung phiên đăng nhập và tiếp tục từ checkpoint. Chương trình bỏ các trang tải trước nằm sau chỗ lỗi, nhưng vẫn kiểm tra tín hiệu giới hạn truy cập trong các phản hồi đó.

- Dòng `feed read retry` ghi mã checkpoint được dùng lại. Lượt dở dang có `partial=true` và vẫn tính các bài đã lưu. Lượt này không làm tăng bộ đếm `--idle-batches`.
- Nếu lỗi lặp lại, hãy kiểm tra `last_feed_error` trước khi chạy lại cùng lệnh. Đừng xóa SQLite, đổi cookie hoặc tăng `--idle-batches` chỉ vì gặp lỗi đọc.
- Lỗi đăng nhập, giới hạn truy cập, phản hồi thiếu, dữ liệu sai hoặc lỗi ghi không kích hoạt cơ chế mở lại tab này. `--wait-on-limit` vẫn áp dụng riêng cho giới hạn truy cập.

```powershell
$s = & $py -X utf8 -m yc2_v2 status | ConvertFrom-Json
$s.last_feed_error
$s.feed_chronological
```

`last_feed_error` là lỗi đọc gần nhất trong lịch sử, kể cả khi đã khôi phục thành công. Kiểm tra thời gian `time`. Bản cũ chỉ ghi loại ngoại lệ `error`. Bản mới còn ghi mã vị trí `checkpoint_tag` và bước xảy ra lỗi `stage` gồm đọc phản hồi (`body`), giải mã (`decode`), kiểm tra yêu cầu (`request`), phân tích bài (`parse`) hoặc ghi dữ liệu (`commit`).

### Theo dõi tiến độ và so sánh

Tìm dòng `batch saved` trong `.runs/logs/crawler.jsonl` để đọc các chỉ số cuối lượt của `workers`.

| Trường | Cách đọc |
|---|---|
| `mode`, `idle_batches`, `idle_limit` | Chế độ đang chạy, số lượt liên tiếp chưa có tiến triển và ngưỡng dừng khi bật `--auto`. |
| `batch_seconds`, `session_seconds` | Thời gian thực của lượt vừa xong và tổng thời gian các lượt đã hoàn tất trong phiên. Hai tab chạy đồng thời nên mỗi giây chỉ tính một lần. Thời gian chờ Facebook gỡ giới hạn nằm ngoài phiên. |
| `batch_inserted`, `session_inserted` | Số bài thêm vào `posts` trong lượt và trong phiên, gồm ID mới lẫn bài khôi phục. Bổ sung thông tin ảnh cho bài đã có không tăng hai số này. |
| `new_posts_per_hour`, `inserted_per_hour` | Số ID mới mỗi giờ và mức tăng của bảng `posts` mỗi giờ, cùng tính từ đầu phiên. |
| `eta_seconds` | Số giây dự kiến để đạt `group.target_posts` nếu tốc độ tăng của `posts` giữ nguyên. Giá trị là `null` khi chưa ước tính được và bằng 0 khi đã đạt mục tiêu. |
| `feed_duplicate_percent`, `feed_rejected_percent`, `feed_inserted_percent` | Tỷ lệ bài trùng, bị loại và được thêm trên tổng số lượt xét bài từ bảng tin (`feed_total`), gồm cả các lần gặp lại cùng ID. Không có mẫu thì giá trị là `null`. Xem `feed_rejection_counts` để biết từng lý do loại. |
| `feed_wait_ms`, `feed_parse_ms`, `feed_commit_ms` | Số mili giây chờ trình duyệt và phản hồi, phân tích dữ liệu và ghi SQLite của bảng tin. Các số này chỉ đo từng công đoạn nên không cộng lại để tính thời gian cả lượt. |
| `graphql_mean_ms`, `graphql_samples` | Thời gian trung bình từ khi gửi yêu cầu phân trang đến khi nhận xong phản hồi và số mẫu có thông tin thời gian. Các trang tải trước được đo ở lượt nhận phản hồi, có thể trước lượt ghi bài. Khi Chromium không cung cấp đủ thông tin, giá trị trung bình là `null`. |
| `process_rss_mib` | Dung lượng RAM đang dùng của riêng tiến trình Python, tính bằng MiB. Chỉ số này không gồm Chromium và có thể là `null` nếu hệ điều hành không cung cấp số liệu. |

Hai lệnh sau cho biết tình trạng kho và giúp so sánh các nguồn qua nhiều phiên.

```powershell
& $py -X utf8 -m yc2_v2 status
& $py -X utf8 -m yc2_v2 stats
```

- `status.feed_chronological` cho biết đã lưu vị trí chưa, đã hết bảng tin chưa, số trang đã xử lý trọn vẹn và ngày cũ nhất, mới nhất của bài qua bộ lọc đã thấy. Ngày có thể gồm bài trùng hoặc bài ở trang đang xử lý dở. Khoảng ngày này không chứng minh đã lấy đủ bài trong khoảng đó. `feed_cursor_saved` và `feed_ended` vẫn mô tả feed cũ.
- `stats` tổng hợp các lượt đã ghi từ bản này cho từng nguồn `feed_chronological`, `search` và `feed`. Nguồn chưa có mẫu sẽ chưa hiện. `new_posts_per_hour` bằng tổng ID mới nhân 3.600 chia cho số giây thu thập của nguồn đó, gồm thời gian chờ giữa các thao tác. Tốc độ tính trên lượt ngắn có thể dao động nhiều.
- `known_percent` bằng 100 × số lượt gặp ID đã biết chia cho tổng lượt gặp ID đã biết và ID mới sau lọc. Bài khôi phục từ kho cũ cũng là ID đã biết. `recovered` và `photo_backfilled` trong `stats` chỉ tính kết quả của nguồn tìm bài, không cộng công việc của tab URL.
- Để so sánh riêng trong điều kiện tương tự, dùng `workers --feed-pages 5 --searches 0 --urls 0` rồi `workers --feed-pages 0 --searches 1 --urls 0`. Xem log `discovery sample` của từng lượt. Cả hai dùng chung kho ID nên lượt sau có thể gặp nhiều bài trùng hơn.

### Kiểm tra bản sao lưu

`backup` chụp SQLite nhóm chính và các nhóm phụ trong `.runs/groups/`, gồm cả giao dịch đã ghi trong WAL. Chương trình khôi phục thử ở thư mục tạm, kiểm tra SHA-256, tính toàn vẹn SQLite, khóa ngoại và ID nhóm. Chỉ khi đạt mới lưu bản sao tại `.runs/backups/<thời_gian>/` cùng `manifest.json`. Thư mục này có dữ liệu bài đăng, cần giữ riêng tư. Bản sao không gồm cookie, cấu hình hay tệp nguồn JSONL. Giữ nguyên kho gốc.

Để kiểm tra lại bản gần nhất mà không ghi đè dữ liệu đang dùng, chạy

```powershell
$folder = Get-ChildItem .\.runs\backups -Directory | Sort-Object Name -Descending | Select-Object -First 1
if (-not $folder) { throw 'Chưa có bản sao lưu.' }
& $py -X utf8 -m yc2_v2 check-backup $folder.FullName
```

## Chạy tiếp feed trên Windows

Nếu đã cài YC2 V2 theo chế độ editable (`pip install -e .`), có thể dùng lại môi trường và cơ sở dữ liệu cũ. Dừng tiến trình cũ bằng Ctrl+C trước khi cập nhật. Giữ nguyên `config.toml`, `cookies.json` và thư mục `.runs`.

```powershell
Set-Location D:\Study\NLP\projectCK\yc2_v2
$py = '.\.venv\Scripts\python.exe'
& $py -X utf8 -m yc2_v2 status
& $py -X utf8 -u -m yc2_v2 resume --auto
```

`resume` giữ nguyên mục tiêu và chế độ của phiên gần nhất còn dang dở. Phiên cũ chưa có thông tin sắp xếp vẫn dùng `feed`. Phiên mới tạo bằng `run` mặc định dùng `feed_chronological` và chia sẻ vị trí theo thời gian với `workers`. Dùng `run --order default` để tiếp tục từ vị trí bảng tin cũ với một mục tiêu mới. Cả hai dùng chung kho bài nhưng có checkpoint riêng.

Giữ nguyên URL nhóm trong `config.toml`. Chương trình tự thêm tham số khi mở bảng tin theo thời gian. Cũng có thể nhập URL có đuôi `?sorting_setting=CHRONOLOGICAL`. Lệnh `plan` hiển thị `default_feed_url`. Nếu Facebook báo chế độ khác hoặc mất cả dấu hiệu sắp xếp trên URL lẫn trong yêu cầu phân trang, chương trình dừng và giữ checkpoint. Lỗi truy cập, trang hỏng hoặc giới hạn dịch vụ không kích hoạt tìm kiếm dự phòng.

Muốn **bắt đầu mục tiêu mới**, dùng một trong hai lệnh sau. `--limit` là số bài cần thêm. Tổng số bài luôn bị chặn ở `group.target_posts` khi tạo mục tiêu mới.

```powershell
# Thử thêm 10 bài và hiện trình duyệt
& $py -X utf8 -u -m yc2_v2 run --limit 10 --show

# Với cấu hình mẫu, chạy tới tổng 200.000 bài
& $py -X utf8 -u -m yc2_v2 run --limit 200000 --auto
```

### Khi nào tự mở phiên mới?

- Có `--auto`, mỗi lần hết `max_pages_per_run` chương trình đóng trình duyệt, lưu lý do dừng và mở phiên tiếp theo từ checkpoint. Mục tiêu và các giới hạn của phiên trước được giữ lại. Thiếu `--auto` thì chương trình dừng sau một phiên.
- Chuỗi tự động dừng khi đạt mục tiêu, hết bài, hết thời gian một phiên, không nhận được trang mới, cursor lặp, ba phiên liên tiếp không thêm bài, phản hồi hỏng, sai phạm vi nhóm hoặc có lỗi trình duyệt. Nếu dừng giữa trang, lần đọc sau xử lý lại trang đó và loại trùng theo `post_id`.
- HTTP 401/403, trang đăng nhập hoặc checkpoint của Facebook cần người dùng xử lý. HTTP 429/503 áp dụng `Retry-After` nếu hợp lệ. Mã GraphQL 1675004 và trường hợp thiếu thời gian chờ dùng một giờ. Kiểm tra `cooldown_until` trong `status` trước khi chạy lại.
- Ctrl+C để ngừng. Có thể dùng lại `resume --auto` sau khi xử lý nguyên nhân. Mã thoát 0 cho biết lệnh thành công, 2 cho biết phiên đang tạm dừng hoặc chưa đủ mục tiêu, 1 báo lỗi cấu hình hoặc vận hành, 130 do Ctrl+C.

## Kho chung YC2

Lệnh `merge` thay cho script `merge_yc2_jsonl.py` cũ. Dừng các phiên cào, giữ nguyên `.runs` của cả ba bản rồi chạy từ `projectCK\yc2_v2`. Lệnh chạy ngoại tuyến, không cần đăng nhập Facebook và không thay đổi mục tiêu hay checkpoint của phiên đang dở.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -X utf8 -m yc2_v2 merge --both
if ($LASTEXITCODE -ne 0) { throw 'Gộp chưa hoàn tất. Kiểm tra thông báo phía trên.' }
& $py -X utf8 -m yc2_v2 status
```

| Tệp trong `.runs/merged/` | Phạm vi |
|---|---|
| `all_posts_322453387859386.jsonl` | Nhóm A của Phùng Quốc Tuấn |
| `all_posts_1419233735117325.jsonl` | Nhóm B, tách khỏi chỉ tiêu nhóm A |

Mỗi tệp là **kho tổng hợp để kiểm kê**, gồm cả bài chờ xác minh và bài bị loại. Mỗi dòng có đúng `post_id`, `url`, `caption`, `date`, `author`. Chỉ dùng chỉ số `complete_posts` của nhóm A để theo dõi mục tiêu. Khi cần nộp bài đã có thông tin ảnh, dùng [`export --verified-only`](#kiểm-định-và-xuất-jsonl). Không gửi cả kho tổng hợp như một bộ dữ liệu sạch.

- Bỏ `--both` để chỉ gộp nhóm trong `config.toml`. Thêm `--list` để xem nguồn mà không ghi dữ liệu. Mặc định quét thư mục cha `projectCK` đệ quy. Để bổ sung đường dẫn ở máy khác đã sao chép về, dùng `merge --both --root .. --root D:\BanSao\projectCK`. Khi truyền `--input` hoặc `--root`, chỉ các nguồn được chỉ định và kho SQLite đích được sử dụng.
- Nguồn gồm JSONL, Duo `.runs/new_crawl/<group_id>/history.db` và `.runs/crawler.sqlite3` từ bản V2 khác. Nhật ký V1 chỉ có ID nên dùng JSONL của V1 để lấy nội dung. Bỏ qua thư mục `.runs` của V2 đang chạy khi quét. Lệnh đọc trực tiếp dữ liệu hiện có trong SQLite đích, gồm cả bài chưa xuất JSONL.
- Trong `.runs/crawler.sqlite3`, truy vấn `SELECT * FROM all_posts` để xem toàn bộ bài hiện tại kèm `state`. Nếu có nhiều bản của cùng ID, bản trong `posts` được ưu tiên. Dữ liệu nhập từ ngoài chỉ bổ sung kho đối chiếu. Các bản ghi không đủ trường, mâu thuẫn ID hoặc sai nhóm bị loại khỏi tệp tổng hợp. Nguồn ban đầu được giữ nguyên.
- `by_state` chia các ID duy nhất thành năm loại. `v2_with_photo` có thông tin ảnh, `v2_unverified` là bài V2 thiếu thông tin ảnh. Ba loại còn lại là `pending_photo_check`, `excluded_caption`, `rejected_by_feed` như trong bảng bên dưới. Tổng của năm loại bằng `rows` và `unique_known_ids` của nhóm đó.
- Với `--both`, nhóm phụ có SQLite riêng trong `.runs/groups/<group_id>/`. Mỗi nhóm xuất độc lập. Mỗi tệp chỉ được thay sau khi kiểm tra số lượng và bảo đảm mọi ID trong bản cũ vẫn còn. Nhóm rỗng không sinh tệp. Chạy lại `merge` sau khi có dữ liệu mới để cập nhật JSONL. Trong khi cào, view `all_posts` luôn phản ánh các trang đã ghi.

## Đối chiếu JSONL từ các bản YC2 trước

Mỗi lần gọi `run`, `resume` hoặc `workers`, V2 tự kiểm tra các tệp `merged_posts*.jsonl` trong `yc2_v2/archives/` và tại thư mục cha `projectCK/` để tương thích với bản cũ. Chỉ ID có URL Facebook đúng nhóm đang cấu hình mới được ghi vào SQLite. `plan` liệt kê các tệp tự động. `status` chỉ đọc trạng thái đã lưu.

Để nhập thêm các tệp rời từ YC2 cũ và Duo, chạy tại `projectCK\yc2_v2`. Dừng crawler bằng Ctrl+C trước khi nhập thật. Các lệnh nhập chạy ngoại tuyến, giữ nguyên checkpoint, mục tiêu phiên, thời gian chờ và các tệp gốc.

```powershell
$py = '.\.venv\Scripts\python.exe'
# Xem trước trên bản sao SQLite tạm
& $py -X utf8 -m yc2_v2 import-legacy --root .. --dry-run

# Quét projectCK và các thư mục con, gồm kho .runs của YC2 cũ và Duo
& $py -X utf8 -m yc2_v2 import-legacy --root ..
if ($LASTEXITCODE -ne 0) { throw 'Nhập kho chưa thành công.' }
& $py -X utf8 -m yc2_v2 status
```

Không truyền đường dẫn thì `import-legacy` dùng cùng danh sách tự động với `run`. Để chọn nguồn riêng, có thể lặp `--input` cho từng tệp và `--root` cho từng thư mục ở các bản checkout khác. Ví dụ `import-legacy --input .\archives\merged_posts_group_A.jsonl --root ..\yc2\.runs`. Khi quét đệ quy, chương trình bỏ qua thư mục dữ liệu của chính V2 hiện tại, log trong `.runs/logs`, môi trường ảo và thư mục Git. Các tệp JSONL khác định dạng có thể làm tăng `invalid_rows`.

Kho lịch sử là kho tích lũy. Chương trình bỏ qua nội dung đã nhập theo SHA-256 (`unchanged_files`). Một tệp đổi tên vẫn có cùng nội dung. Xóa tệp gốc không xóa ID đã lưu. Một bản có caption hợp lệ có thể thay bản bị loại của cùng ID. Bài sạch đã có không bị ghi đè. Các dòng sai URL, ID mâu thuẫn, ngày sai hoặc thiếu metadata được đếm riêng. ID GraphQL được chuẩn hóa trước khi so với ID số trên URL.

### Đọc kết quả

| Trường | Ý nghĩa |
|---|---|
| `complete_posts` | Trong `status` và kết quả nhập kho, đây là tổng số bài trong bảng `posts`. Chỉ số này được dùng cho mục tiêu 200.000 bài. |
| `legacy.indexed` | Số ID duy nhất của nhóm trong kho JSONL đã nhập. |
| `legacy.in_clean` | Số ID giao nhau giữa kho JSONL và `posts`, gồm cả bài đã có trước lần nhập. |
| `legacy.pending_photo_check` | Qua lọc caption, đang chờ kiểm tra ảnh. Danh sách nằm trong view SQLite `legacy_pending`. |
| `legacy.excluded_caption` | Chưa có trong `posts` và caption kho cũ bị loại. |
| `legacy.rejected_by_feed` | Qua lọc caption cũ nhưng đã bị từ chối khi cào và chưa được chấp nhận lại. |
| `legacy.recovered` | Số bài chuyển vào `posts` sau khi đã biết ID trong JSONL. Đây là một phần của `in_clean`. |
| `unique_known_ids` | Số ID khác nhau trong hai kho, bằng `complete_posts + legacy.indexed - legacy.in_clean`. Gồm cả ID chưa đạt chuẩn. |

Trong log từng trang, `inserted = new_posts + recovered`. `new_posts` là bài mới ở cả hai kho, `recovered` là bài cũ vừa đạt chuẩn và `duplicates` là bài đã có trong `posts`. `legacy_matches` cho biết bao nhiêu bài đạt chuẩn được xử lý trên trang đó có ID trong JSONL, kể cả bài đã sạch. Không cộng trường này vào `inserted`.

Nhập JSONL không làm tăng `complete_posts`. Khi feed gặp lại bài cũ và xác nhận đủ điều kiện, V2 dùng dữ liệu của bài đang cào để cập nhật kho sạch. Cờ ảnh tự khai trong JSONL không được dùng làm bằng chứng. Lệnh `workers` có thể mở từng URL đang chờ để đối chiếu. Bản xuất `clean.jsonl` vẫn có đúng năm trường và không chứa các bài chỉ nằm trong hàng chờ.

## Cài mới trên Windows

```powershell
Set-Location D:\Study\NLP\projectCK\yc2_v2
py -3.12 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -e .
& $py -m playwright install chromium
if (-not (Test-Path .\config.toml)) { Copy-Item config.example.toml config.toml }
& $py -X utf8 -m yc2_v2 plan
```

Đặt cookie Facebook hợp lệ của mình vào `cookies.json` cùng cấp với `config.toml`. Chấp nhận danh sách Cookie-Editor hoặc đối tượng chứa danh sách `cookies`. Cần có `c_user` và `xs`. Giữ kín tệp cookie và dữ liệu trong `.runs`. `doctor` kiểm tra Chromium và khả năng nạp cookie ngoại tuyến. Chỉ khi mở nhóm mới biết Facebook có chấp nhận phiên đăng nhập hay không.

```powershell
& $py -X utf8 -m yc2_v2 doctor
```

## Kiểm định và xuất JSONL

### Xuất bài có thông tin ảnh hằng ngày

Từ `projectCK\yc2_v2`, chạy các lệnh sau để xem tổng số bài, kiểm tra phần đã có thông tin ảnh rồi xuất phần đó. Mỗi lần xuất lấy toàn bộ bài đủ điều kiện tính đến thời điểm đọc SQLite, kể cả bài đã xuất hôm trước.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -X utf8 -m yc2_v2 status
& $py -X utf8 -m yc2_v2 validate --verified-only
if ($LASTEXITCODE -ne 0) { throw 'Kiểm định gặp lỗi.' }
$folder = & $py -X utf8 -m yc2_v2 export --verified-only
if ($LASTEXITCODE -ne 0) { throw 'Chưa xuất được bài có thông tin ảnh.' }
Get-Content -LiteralPath (Join-Path $folder 'report.json') -Encoding UTF8 -Raw
Join-Path $folder 'clean.jsonl'
```

Lệnh `export` trả về đường dẫn đến thư mục vừa tạo. Với cấu hình mẫu, thư mục này chứa hai tệp.

- `.runs/exports/<thời_gian>/clean.jsonl` gồm đúng năm trường mỗi dòng theo thứ tự `post_id`, `url`, `caption`, `date`, `author`.
- `.runs/exports/<thời_gian>/report.json` ghi các chỉ số dưới đây và thời điểm xuất `created_at`. Khi crawler vẫn chạy giữa hai lệnh, số liệu `validate` có thể khác bản xuất. Dùng báo cáo đi kèm tệp để đối chiếu số dòng thực tế.

| Trường trong `validate` và `report.json` | Ý nghĩa |
|---|---|
| `group_id`, `verified_only` | Nhóm đã chọn và trạng thái bật lọc theo thông tin ảnh. |
| `source_complete_posts` | Số bài trong bảng `posts` trước khi lọc. Các bài chỉ có trong kho cũ, kể cả `pending_photo_check`, luôn nằm ngoài số này. |
| `excluded_unverified` | Số bài V2 thiếu thông tin ảnh đã bị bỏ qua trong lần lọc này. Các bài đó vẫn còn trong SQLite. |
| `complete_posts` | Số bài được chọn, bằng `source_complete_posts - excluded_unverified`. Trong báo cáo xuất, đây là số dòng thực tế của `clean.jsonl`. |
| `photos_unverified`, `all_photos_verified` | Số bài được chọn còn thiếu thông tin ảnh và cờ cho biết mọi bài được chọn đều có thông tin ảnh hợp lệ. Bản xuất `--verified-only` thành công luôn có `0` và `true`. |
| `empty`, `valid` | Khi không chọn được bài nào, `empty` là `true`, còn `valid` và `all_photos_verified` đều là `false`. Lệnh `export --verified-only` báo lỗi và không tạo bản xuất rỗng. |

Để kiểm tra hoặc xuất tất cả bài trong `posts`, dùng `validate` hoặc `export` không kèm `--verified-only`. Chế độ này giữ cả bài V2 thiếu thông tin ảnh. Vì vậy, `valid` có thể là `true` dù `photos_unverified` lớn hơn 0.

### Phạm vi kiểm định

- Cấu hình mẫu dùng nhóm `322453387859386`. Cơ sở dữ liệu `.runs/crawler.sqlite3` chỉ dành cho một nhóm. Chuyển nhóm cần một thư mục dữ liệu riêng.
- Bài phải có ID nhất quán với nhóm và URL, tác giả, ngày đăng `YYYY/MM/DD` theo UTC+7 và caption có ít nhất bốn chữ Hán–Nôm. Giữ năm mẫu loại trừ của giảng viên trong `reference/code.zip` và đếm thêm chữ Nôm ở các vùng Unicode mở rộng.
- Chỉ nhận ảnh JPG, JPEG hoặc PNG từ CDN Facebook thuộc đính kèm của bài, rộng trên 400 pixel. Bỏ qua ảnh đại diện, bình luận, ảnh xem trước của video và bài chia sẻ lồng bên trong. **Xác minh ảnh chỉ dựa trên chiều rộng và định dạng do Facebook cung cấp**. Chương trình không tải ảnh để kiểm tra chữ hay nội dung. Bản xuất chỉ dùng thông tin đã lưu trong SQLite.
- Bài và cursor được ghi trong cùng giao dịch. Khi xuất, chương trình kiểm tra mọi bài trong `posts` và ghi các bài được chọn từ cùng một lần đọc SQLite. Nếu dữ liệu sai, kể cả ở bài sắp bị lọc ra, lệnh báo lỗi và giữ nguyên các bản xuất trước.
- Lần mở đầu tiên tự thêm bảng thông tin ảnh vào SQLite cũ. Khi gặp lại bài đạt chuẩn, hệ thống cập nhật thông tin ảnh. Bản nâng cấp không tự khôi phục bài đã bỏ sót ở các lượt cào trước.

## Kiểm thử ngoại tuyến

```powershell
$env:YC2_V2_BROWSER_TEST = '1'
& $py -X utf8 -m unittest discover -s tests -v
```

Bộ kiểm thử dùng phản hồi giả và SQLite tạm. Ca Chromium dùng trang mô phỏng ngoại tuyến, không đọc cookie thật. Bỏ biến môi trường nếu chỉ cần kiểm tra phần Python.
