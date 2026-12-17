# YC2 V2 · Thu thập bài trong một nhóm Facebook

SQLite lưu bài, tiến độ và phiên. Mỗi lần chỉ có một tiến trình ghi, một Chromium và một trang. Chỉ dùng với tài khoản và nhóm được phép truy cập. Chương trình dừng khi Facebook yêu cầu đăng nhập, xác minh hoặc giới hạn truy cập.

## Chạy tiếp trên Windows

Nếu đã cài YC2 V2 theo chế độ editable (`pip install -e .`), có thể dùng lại môi trường và cơ sở dữ liệu cũ. Dừng tiến trình cũ bằng Ctrl+C trước khi cập nhật. Giữ nguyên `config.toml`, `cookies.json` và thư mục `.runs`.

```powershell
Set-Location D:\Study\NLP\projectCK\yc2_v2
$py = '.\.venv\Scripts\python.exe'
& $py -X utf8 -m yc2_v2 status
& $py -X utf8 -u -m yc2_v2 resume --auto
```

`resume` giữ nguyên mục tiêu của phiên gần nhất còn dang dở. Ví dụ đã có 3.420 bài và phiên có mục tiêu 5.317 thì chương trình cần thêm 1.897 bài. Một phiên mới đã hoàn thành sẽ ngăn khôi phục nhầm phiên cũ hơn.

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

Mỗi lần gọi `run` hoặc `resume`, V2 tự kiểm tra các tệp `merged_posts*.jsonl` trong `yc2_v2/archives/` và tại thư mục cha `projectCK/` để tương thích với bản cũ. Chỉ ID có URL Facebook đúng nhóm đang cấu hình mới được ghi vào SQLite. `plan` liệt kê các tệp tự động. `status` chỉ đọc trạng thái đã lưu.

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

Nhập JSONL không làm tăng `complete_posts`. Khi feed gặp lại bài cũ và xác nhận đủ điều kiện, V2 dùng dữ liệu của bài đang cào để cập nhật kho sạch. Cờ ảnh tự khai trong JSONL không được dùng làm bằng chứng. V2 không tự mở từng URL đang chờ nên có thể còn ID chưa được gặp lại. Bản xuất `clean.jsonl` vẫn có đúng năm trường và không chứa các bài chỉ nằm trong hàng chờ.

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
