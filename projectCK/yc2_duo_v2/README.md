# YC2 Duo V2

Một lệnh chạy hai tiến trình YC2 V2. Mỗi nhóm dùng một tài khoản Facebook, một Chromium và một kho SQLite riêng. V2 quản lý checkpoint, kiểm tra ảnh đính kèm, tiếp tục sau khi dừng và xử lý giới hạn truy cập cho từng nhóm. Mục tiêu ban đầu là 200.000 bài cho mỗi nhóm, chỉnh trong `group_a.toml` và `group_b.toml`.

| Nhóm | Facebook | Cookie | Thư mục dữ liệu |
| --- | --- | --- | --- |
| A | [322453387859386](https://www.facebook.com/groups/322453387859386/) | `cookies1.json` | `.runs/322453387859386/` |
| B | [410695995676821](https://www.facebook.com/groups/410695995676821/) | `cookies2.json` | `.runs/410695995676821/` |

Nhóm A dùng SQLite mới. Tệp `posts_322453387859386.jsonl` là bản sao kho tổng V2 dùng để lập chỉ mục ID đã gặp. JSONL tổng không mang bằng chứng ảnh vào kho mới, nên bài cũ vẫn cần xác minh trước khi xuất. Nhóm B bắt đầu với kho trống. Cả hai nhóm lọc trùng theo `post_id` và nhận bài có ảnh đính kèm theo quy tắc V2. Caption có thể trống, không chạy OCR.

## Chạy trên Windows

Đặt hai tệp cookie cạnh `duo.py`, mỗi tệp từ tài khoản được phép truy cập nhóm tương ứng. Nếu chưa có `.venv` riêng cho Duo, tạo bằng Python 3.12, rồi chạy `& .\.venv\Scripts\python.exe -m pip install -e ..\yc2_v2` và `& .\.venv\Scripts\python.exe -m playwright install chromium`.

```powershell
Set-Location 'D:\Study\NLP\projectCK\yc2_duo_v2'
$py = '.\.venv\Scripts\python.exe'
& $py -X utf8 -u .\duo.py doctor
if ($LASTEXITCODE -ne 0) { throw 'Kiểm tra hai phiên Facebook chưa thành công.' }
& $py -X utf8 -u .\duo.py run --once --mode new --feed-pages 1
```

`doctor` kiểm tra Chromium và cookie ngoại tuyến. Lượt `run --once` kiểm tra quyền truy cập hai nhóm trên Facebook.

Console mặc định dùng log tiếng Việt có biểu tượng và nhãn `[A]`, `[B]`. Dòng bài vừa lưu hiển thị ngày, tác giả và phần chữ Hán–Nôm trích từ caption nếu có. Thêm `--log-format json` để xem các trường log thô.

Sau lượt thử, chạy cả hai nhóm liên tục theo tiến độ và giới hạn của YC2 V2:

```powershell
& $py -X utf8 -u .\duo.py run --mode new
```

`--mode new` ưu tiên tìm bài qua bảng tin. Dùng `--mode mixed` để vừa tìm bài vừa kiểm tra ảnh bài cũ. Log có nhãn `[A]` và `[B]`. Khi một nhóm cần chờ theo giới hạn Facebook, nhóm còn lại tiếp tục xử lý bằng phiên của mình. `Ctrl+C` yêu cầu cả hai tiến trình lưu tiến độ và thoát. Chạy lại cùng lệnh để tiếp tục.

## Dùng cả hai tài khoản cho nhóm B

Dừng lệnh Duo đang chạy bằng `Ctrl+C` trước khi chuyển chế độ. Cả hai tài khoản cần có quyền truy cập nhóm B.

```powershell
& $py -X utf8 -u .\duo.py run --group B --two-accounts --once --feed-pages 1
& $py -X utf8 -u .\duo.py run --group B --two-accounts
```

`cookies2.json` tiếp tục bảng tin nhóm B từ checkpoint hiện có. `cookies1.json` đồng thời tìm bài theo từ khóa. Hai phiên đăng nhập tách riêng trong Chromium và dùng chung SQLite, mục tiêu, bộ lọc trùng ID và thời gian chờ khi Facebook giới hạn truy cập. Lệnh chỉ cập nhật file tổng của nhóm B. Các lệnh `status`, `sync` và `export` cho nhóm B dùng như trước.

## Kiểm kê, nhập kho cũ và xuất file

```powershell
& $py -X utf8 -u .\duo.py status
& $py -X utf8 -u .\duo.py sync
& $py -X utf8 -u .\duo.py validate --verified-only
& $py -X utf8 -u .\duo.py export --verified-only
```

`sync` cập nhật hai file tổng `posts_<group_id>.jsonl` cạnh `duo.py` từ một lần đọc SQLite của từng nhóm. Có thể chạy trong lúc cào. Khi lệnh cào thoát, Duo cũng tự đồng bộ file tổng. Các bản xuất `--verified-only` vẫn dùng để nộp bài có thông tin ảnh.

Thêm `--group A` hoặc `--group B` vào lệnh `duo.py` để chỉ xử lý một nhóm. Tệp xuất của nhóm A là `posts_322453387859386.jsonl` và của nhóm B là `posts_410695995676821.jsonl`, mỗi tệp nằm trong `exports/` của nhóm đó. Để bổ sung lịch sử từ JSONL, dừng crawler rồi chạy `duo.py import-legacy --group A --input <đường-dẫn-JSONL>` bằng Python ở trên. V2 đối chiếu ID và đưa bài lịch sử vào hàng chờ xác minh.

Với file đã được kiểm tra và chấp nhận làm dữ liệu đầu vào, thêm `--trust-archive` khi nhập để các bài hợp lệ trong file được tính ngay vào mục tiêu và bỏ qua hàng chờ kiểm tra URL. Tùy chọn này cũng áp dụng cho file đã nhập trước đó. Dùng `export` để xuất cả các bài này. `export --verified-only` chỉ xuất các bài có thông tin ảnh trong SQLite.

## Kiểm thử ngoại tuyến

```powershell
& $py -X utf8 -m unittest discover -s tests -v
```
