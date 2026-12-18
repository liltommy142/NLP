# YC2 V2 · Thu thập bài trong một nhóm Facebook

SQLite lưu bài, tiến độ và phiên. Mỗi lần chỉ có một tiến trình ghi và một Chromium. Lệnh `workers` mở tối đa hai tab dùng chung phiên đăng nhập trong nhóm đã cấu hình. Chỉ dùng với tài khoản và nhóm được phép truy cập. Chương trình dừng khi Facebook yêu cầu đăng nhập, xác minh hoặc giới hạn truy cập.

## Tìm bài mới và kiểm tra ảnh bài cũ song song

Sau khi đã gộp kho bằng `merge --both`, dừng tiến trình ghi cũ bằng Ctrl+C. Chạy các lệnh sau trong PowerShell để sao lưu rồi thử một lượt.

```powershell
Set-Location D:\Study\NLP\projectCK\yc2_v2
$py = '.\.venv\Scripts\python.exe'
& $py -X utf8 -m yc2_v2 backup
if ($LASTEXITCODE -ne 0) { throw 'Sao lưu chưa thành công.' }
& $py -X utf8 -u -m yc2_v2 workers --show --feed-pages 3 --urls 5
```

| Tab | Việc thực hiện | Chỉ số |
|---|---|---|
| Bảng tin và từ khóa | Ưu tiên bài mới đến cũ bằng `?sorting_setting=CHRONOLOGICAL`. Nếu đã hết feed hoặc đọc được trang hợp lệ nhưng cả lượt không gặp ID mới, tab này chuyển sang tìm từ khóa. | `new_posts` là ID mới trong cả hai kho. Feed còn có thể xác minh lại bài cũ. Tìm kiếm chỉ thêm ID chưa từng có. |
| Kiểm tra URL | Luân phiên mở bài V2 thiếu thông tin ảnh và bài cũ qua lọc caption. Kiểm tra nhóm, ID, caption, đính kèm và đối chiếu tác giả, ngày đăng khi Facebook trả về. | `photo_backfilled` bổ sung thông tin ảnh cho bài V2 đã tính. `recovered` đưa bài cũ vào `posts` và tăng `complete_posts`. |

Thông tin ảnh gồm chiều rộng và định dạng. Công cụ không đánh giá nội dung chữ trong ảnh. Kết quả `inconclusive` nghĩa là chưa đủ bằng chứng. Bài vẫn nằm trong kho và được hoãn 24 giờ. Lần sau ưu tiên URL chưa kiểm tra. Trường `review_queue.ready` trong `status` bằng `v2_unverified + pending_photo_check - deferred`. Ví dụ 4.087 bài V2 thiếu thông tin ảnh và 38.312 bài cũ đang chờ tạo thành 42.399 URL nếu chưa hoãn bài nào.

Sau lượt thử, có thể chạy tiếp bằng lệnh sau. Bỏ `--show` để dùng cấu hình `browser.headless`.

```powershell
& $py -X utf8 -u -m yc2_v2 workers --auto
```

- Mỗi lượt mặc định đọc tối đa năm trang feed và kiểm tra tối đa năm URL, có một từ khóa dự phòng. Mỗi tham số `--feed-pages`, `--searches`, `--urls` được giới hạn riêng bởi `crawl.max_pages_per_run`. Hai tab dùng chung khoảng cách `page_pause_seconds` giữa các lần bắt đầu điều hướng hoặc cuộn. Mỗi lượt có giới hạn `max_minutes_per_run`.
- Các lệnh cũ có `--searches` hoặc `--keyword` mà không có `--feed-pages` vẫn chạy theo chế độ từ khóa. Để dùng từ khóa riêng làm dự phòng, chạy `workers --feed-pages 3 --keyword 楷書`. Dùng `workers --feed-pages 3 --searches 0 --urls 0` để chỉ cào feed và `workers --searches 0 --urls 5` để chỉ xác minh URL.
- Có 26 từ khóa thư pháp mặc định. Dùng `--keyword 楷書 --keyword 行書` để thay danh sách. Mỗi từ khóa được cuộn tối đa năm lần và tối đa `max_idle_scrolls`. Lấy mẫu chưa chứng minh đã hết bài. Nếu nhận được bài hợp lệ thì hoãn từ khóa 24 giờ, nếu chưa nhận được thì hoãn một giờ. Khi hết từ khóa đến hạn, tab kiểm tra URL có thể tiếp tục riêng.
- `--auto` dừng khi đạt `group.target_posts`, hết việc đến hạn, ba lượt liên tiếp không thêm bài hoặc thông tin ảnh, hết thời gian một lượt hay gặp lỗi truy cập. Lỗi đăng nhập hoặc giới hạn Facebook dừng cả hai tab. Tôn trọng `cooldown_until` chung với feed trước khi chạy lại.
- Dùng `status` và `validate` ở terminal khác để theo dõi. `complete_posts` vẫn gồm bài V2 chưa có thông tin ảnh. Số đã có thông tin ảnh bằng `complete_posts - review_queue.v2_unverified`. Tệp kiểm kê được cập nhật khi chạy lại `merge --both` sau khi dừng.
- Sau Ctrl+C, chạy lại `workers --auto` để dùng tiếp checkpoint theo thời gian, kho bài và lịch thử đã lưu. Từ khóa đang dở có thể được đọc lại, ID đã lưu sẽ được loại trùng. `workers` giữ nguyên `last_session` của lệnh `run`. Không chạy hai lệnh ghi cùng lúc.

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
| `page committed` | Phản hồi phân trang đã được xử lý. Xem `status` để biết đã đi hết bao nhiêu trang trọn vẹn. |
| `Facebook rate limit` | `added_to_posts` là số bài đã thêm trong phiên từ cả hai tab. `feed_advanced` cho biết checkpoint thời gian có thay đổi hay không. Có thể đã thêm bài mà vẫn chưa đi tiếp được. |
| `waiting for Facebook cooldown` | `seconds` và `retry_at` cho biết thời gian chờ và giờ thử lại theo múi giờ máy chạy. |

Mặc định `workers --auto` dừng khi bị giới hạn. Để tự chờ rồi thử tiếp, dùng lệnh sau.

```powershell
& $py -X utf8 -u -m yc2_v2 workers --auto --wait-on-limit
```

- Chỉ `workers` có tùy chọn này. Mỗi lần bị giới hạn, chương trình đóng cả hai tab và Chromium, nhả khóa ghi rồi chờ. Khi chạy lại, chương trình kiểm tra thời hạn đã lưu trước khi mở trình duyệt. Không chuyển sang từ khóa khác trong lúc bị giới hạn.
- Với mã GraphQL `1675004`, bốn lần chờ tối thiểu lần lượt là 5, 10, 20 và 40 phút. Nếu có thời gian chờ dài hơn từ Facebook hoặc SQLite, chương trình giữ mốc muộn hơn. HTTP 429/503 thiếu `Retry-After` dùng một giờ. Đến phiên bị giới hạn thứ năm trong cùng lệnh, chương trình lưu thời hạn và dừng. Nhiều phản hồi lỗi trong cùng phiên chỉ tính một lần.
- Đăng nhập lại, xác minh tài khoản, lỗi trình duyệt hoặc dữ liệu hỏng cần xử lý riêng. Ctrl+C khi đang chờ vẫn giữ thời hạn và dữ liệu. Để tiếp tục, chạy lại cùng lệnh.

### Theo dõi tiến độ và so sánh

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

Mỗi tệp là **kho tổng hợp để kiểm kê**, gồm cả bài chờ xác minh và bài bị loại. Mỗi dòng có đúng `post_id`, `url`, `caption`, `date`, `author`. Chỉ dùng chỉ số `complete_posts` của nhóm A để theo dõi mục tiêu. Kiểm tra thêm `photos_unverified` bằng lệnh `validate` trước khi nộp. Không gửi cả kho tổng hợp như một bộ dữ liệu sạch.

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
| `complete_posts` | Tổng số bài trong bảng `posts`. Chỉ số này được dùng cho mục tiêu 200.000 bài. |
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

```powershell
& $py -X utf8 -m yc2_v2 status
& $py -X utf8 -m yc2_v2 validate
& $py -X utf8 -m yc2_v2 export
```

- Cấu hình mẫu dùng nhóm `322453387859386`. Cơ sở dữ liệu `.runs/crawler.sqlite3` chỉ dành cho một nhóm. Chuyển nhóm cần một thư mục dữ liệu riêng.
- Bài phải có ID nhất quán với nhóm và URL, tác giả, ngày đăng `YYYY/MM/DD` theo UTC+7 và caption có ít nhất bốn chữ Hán–Nôm. Giữ năm mẫu loại trừ của giảng viên trong `reference/code.zip` và đếm thêm chữ Nôm ở các vùng Unicode mở rộng.
- Chỉ nhận ảnh JPG, JPEG hoặc PNG từ CDN Facebook thuộc đính kèm của bài, rộng trên 400 pixel. Bỏ qua ảnh đại diện, bình luận, ảnh xem trước của video và bài chia sẻ lồng bên trong. Chương trình kiểm tra thông tin ảnh do Facebook cung cấp và lưu chiều rộng cùng định dạng. Không tải ảnh về để xác minh nội dung.
- Bài và cursor được ghi trong cùng giao dịch. Khi xuất, chương trình kiểm tra và ghi từng bài từ cùng một lần đọc SQLite. Tệp nằm ở `.runs/exports/<thời_gian>/clean.jsonl` và `report.json`. Mỗi dòng JSONL gồm đúng `post_id`, `url`, `caption`, `date`, `author`.
- Lần mở đầu tiên tự thêm bảng thông tin ảnh vào SQLite cũ. Bài cũ chưa có thông tin ảnh vẫn được giữ và xuất. `photos_unverified` đếm các bài này. Khi gặp lại bài đạt chuẩn, hệ thống cập nhật thông tin ảnh. `valid` xác nhận các trường và thông tin hiện có hợp lệ. Chỉ khi `all_photos_verified` là `true` thì mọi bài mới có đủ thông tin ảnh. Bản nâng cấp không tự khôi phục bài đã bỏ sót ở các lượt cào trước.

## Kiểm thử ngoại tuyến

```powershell
$env:YC2_V2_BROWSER_TEST = '1'
& $py -X utf8 -m unittest discover -s tests -v
```

Bộ kiểm thử dùng phản hồi giả và SQLite tạm. Ca Chromium dùng trang mô phỏng ngoại tuyến, không đọc cookie thật. Bỏ biến môi trường nếu chỉ cần kiểm tra phần Python.
