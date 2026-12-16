# YC2 Duo · Thu thập hai nhóm Facebook

Duo phát triển từ [code.zip của giảng viên](../reference/code.zip). Bộ điều phối chạy hai trình duyệt Chromium, mỗi nhóm có một worker, một cơ sở dữ liệu và một checkpoint riêng. Hai worker chạy đồng thời bằng `asyncio` trong cùng tiến trình Python. Mỗi trình duyệt chỉ xử lý một trang tại một thời điểm.

| Nhóm | Nguồn | Mục tiêu |
|---|---|---|
| A | [322453387859386](https://www.facebook.com/groups/322453387859386/) | 200.000 bài sạch, gồm bản nhập từ YC2 |
| B | [1419233735117325](https://www.facebook.com/groups/1419233735117325/) | Thử 10 bài mới. Chưa đặt chỉ tiêu dài hạn |

Chỉ sử dụng với các nhóm được phép thu thập. Báo cáo số lượng từng nhóm riêng. Tổng ID duy nhất giữa hai nhóm chỉ dùng để đối chiếu. Nhóm B không tự động được cộng vào chỉ tiêu nhóm A.

## Chạy lần đầu trên Windows

Dừng YC2 bằng Ctrl+C và đợi hoàn tất gộp trước khi nhập dữ liệu. Giữ nguyên thư mục [yc2](../yc2/README.md). Duo dùng lại môi trường Python 3.12, bộ đọc cookie của YC2.

```powershell
Set-Location D:\Study\NLP\projectCK\yc2duo
$py = '..\yc2\.venv-yc2\Scripts\python.exe'
& $py -X utf8 .\duo.py plan
& $py -X utf8 .\duo.py import-v1 --group A
if ($LASTEXITCODE -ne 0) { throw 'Dừng để kiểm tra kho nguồn.' }
& $py -X utf8 .\duo.py status
```

So sánh `complete_posts` của A với `yc2/.runs/final_valid/merged_validation.json`. Mốc cũ là 12.034 bài sạch. Số trên máy lúc nhập mới là số cần đối chiếu. Khi chưa từng chạy YC2 và không có kho V1 thì bỏ qua lệnh nhập.

```powershell
& $py -X utf8 .\duo.py check-browser --show
if ($LASTEXITCODE -ne 0) { throw 'Kiểm tra Chromium và phiên đăng nhập.' }
& $py -X utf8 -u .\duo.py run --new-per-group 10 --show
```

- `check-browser` thử hai Chromium ngoại tuyến. Lệnh kiểm tra cookie cục bộ, chưa xác nhận Facebook chấp nhận phiên hoặc cho phép vào nhóm.
- `run` tạo đích mới cho từng nhóm bằng số bài sạch hiện có cộng 10, giới hạn theo chỉ tiêu nếu có. Ví dụ A có 12.034 và B có 0 thì lượt thử dừng ở 12.044 và 10. Các bài cũ vừa xác minh ảnh cũng làm tăng số bài sạch.
- Dùng `--group A` hoặc `--group B` để chạy riêng. Bỏ `--show` để chạy ẩn. Mỗi lượt `run` ghi lại đích tại `.runs/new_crawl/session/goals.json`. Dùng `resume` để giữ đích của lượt đang dở.
- Nếu thiếu môi trường, tạo bằng `py -3.12 -m venv .venv`, đặt `$py = '.\.venv\Scripts\python.exe'`, rồi chạy `& $py -m pip install -r requirements.txt` và `& $py -m playwright install chromium`. Để tạo phiên đăng nhập bằng tay, chạy `python .\code\login.py` từ thư mục `yc2` với môi trường V1. Duo dùng đường dẫn trong `YC2_COOKIES_FILE` nếu biến đã được đặt. Nếu không, Duo tìm `yc2duo/cookies.json` trước rồi mới dùng `yc2/cookies.json`. Không gửi cookie hay đưa tệp này lên GitHub.

## Dừng, tiếp tục và xuất Drive

```powershell
& $py -X utf8 .\duo.py status
& $py -X utf8 -u .\duo.py resume --show
& $py -X utf8 .\duo.py export --group A
& $py -X utf8 .\duo.py export --group B
```

Chạy từng lệnh theo nhu cầu. Dùng Ctrl+C để dừng. Nếu lúc chạy chỉ chọn một nhóm, thêm cùng `--group` khi tiếp tục. Mã thoát 2 cho biết còn việc dở hoặc cần giải quyết cảnh báo. Khi Facebook yêu cầu đăng nhập hoặc giới hạn phiên, hai worker cùng dừng. Tôn trọng thời gian chờ. Duo cũng đọc mốc nghỉ còn hiệu lực từ YC2. Không chạy đồng thời hai phiên V1 và V2 dùng cùng tài khoản.

SQLite lưu thay đổi sau mỗi trang. Có thể dùng `status` từ terminal khác trong khi cào. Khi dừng bình thường hoặc bằng Ctrl+C, Duo xuất bản sạch và báo cáo. Nếu mất điện, dùng `resume` để đọc lại SQLite. Khi xuất Drive, dừng worker trước. Mỗi lần xuất tạo một thư mục `drive_*` mới cho từng nhóm, gồm hai tệp không trùng ID.

| Tệp | Nội dung |
|---|---|
| `merged_posts_clean.jsonl` | Bài đã xác minh, gồm cả bài sạch nhập từ V1 |
| `merged_posts_notclean.jsonl` | Các bài trong kho cũ của chính nhóm đó chưa có trong bản sạch, kể cả bài bị loại. Rỗng nếu nhóm không có kho cũ |

Mỗi dòng JSONL giữ đúng năm trường `post_id`, `url`, `caption`, `date` dạng `YYYY/MM/DD` theo UTC+7 và `author`. Chỉ xuất nhóm có bài sạch.

```text
.runs/
├── legacy_raw/<group_id>/       Bản sao merged_posts.jsonl khi nhập V1
├── new_crawl/
│   ├── session/                 Khóa điều phối, đích đã lưu và hạn nghỉ
│   └── <group_id>/history.db     Bài, lịch sử URL, từ khóa, năm và cursor
└── final_valid/<group_id>/       clean.jsonl, merged_validation.json, drive_*/
```

## Cách phát triển từ bản của giảng viên

| Mã nguồn | Nội dung |
|---|---|
| [teacher.py](teacher.py) | Giữ hàm `filter_chinese`, `should_skip_caption`, `find_has_next`, `extract_cursor`, ngưỡng 4 chữ và 5 mẫu loại trừ từ `code/crawler.py` trong ZIP. Kiểm thử đối chiếu trực tiếp cây cú pháp. Giới hạn tìm ảnh ở attachment của bài. |
| [crawler.py](crawler.py) | Từ luồng Playwright của thầy, đọc phản hồi bảng tin, cuộn trang, chặn tải media, dọn DOM sau 50 bước và tiếp tục theo cursor. Thêm kiểm tra nhóm, truy vấn theo năm và xác minh URL. |
| [storage.py](storage.py) | Thay cách đánh dấu đã cào trước khi lưu bằng giao dịch SQLite ghi bài và checkpoint cùng nhau. Chuẩn hóa ID để chống trùng. Mỗi bài có nhiều ảnh chỉ tính một lần. |
| [duo.py](duo.py) | Điều phối hai trình duyệt độc lập, dùng sandbox, in tiến độ mỗi 10 giây và thử khởi động lại Chromium một lần khi gặp lỗi trình duyệt. |

Bài mới cần ảnh JPG hoặc PNG trên CDN Facebook rộng **hơn 400 px** theo dữ liệu attachment. Chỉ có Photo ID chưa đủ. Duo kiểm tra thông tin ảnh và lưu JSONL, bỏ bước tải ảnh, OCR và Telegram của bản mẫu. Không kiểm tra được ảnh có thực sự chứa chữ nếu chưa duyệt ảnh.

Các hàm đọc tác giả, ngày, chuẩn hóa ID và kiểm tra phân trang tìm kiếm được điều chỉnh từ V1. Lệnh nhập chỉ đọc kho thô và bản sạch đã gộp của A. Bài đã duyệt V1 được giữ với nguồn `v1` vì dữ liệu cũ không lưu chiều rộng ảnh. Không suy đoán rằng chúng đều đạt điều kiện ảnh mới. Duo bắt đầu checkpoint riêng, giữ nguyên checkpoint V1. Nhập lại cùng kho không nhân đôi ID.

## Điều phối và chạy dài

Mỗi nhóm luân phiên bảng tin, tìm theo từ khóa và xác minh URL cũ. Ba lượt tìm bài xen một lượt URL khi có đủ việc. Xếp hạng cụm 2–4 chữ từ mẫu tối đa 2.000 caption chờ xác minh và 1.000 bài gần nhất, xen kẽ từ khóa trong [groups.toml](groups.toml). Năm tìm kiếm từ năm hiện tại về 2012. Đặt `keywords = []` để tắt tìm kiếm theo năm.

Trang bảng tin chưa ghi đủ sẽ được đọc lại. Tìm kiếm chỉ đánh dấu xong khi xác nhận chuỗi phân trang kết thúc. Tìm kiếm dở được thử lại từ đầu sau thời gian hoãn, dùng ID để loại trùng. Nếu URL chưa xác minh được, giữ bài trong kho chờ. Sau 10 lượt liên tục không tăng số bài hoặc hết việc đủ điều kiện, worker dừng và báo lý do.

Sau khi kiểm tra mẫu, có thể chạy `run --configured --group A` tới chỉ tiêu A hoặc đến khi cần dừng. Muốn chạy dài cả hai, đặt `target` cho nhóm B trong `groups.toml` rồi dùng `run --configured`. So sánh bài sạch tăng thêm mỗi giờ của từng nhóm, gồm `new` ngoài kho cũ và `recovered` từ kho cũ. Hai nhóm chia sẻ hạn mức nên cần đo tốc độ thực tế.

## Kiểm thử ngoại tuyến

```powershell
$env:DUO_BROWSER_TEST = '1'
& $py -X utf8 -m unittest discover -s tests -v
```

Bài kiểm thử Chromium dùng hai trình duyệt và phản hồi mô phỏng, không kết nối Facebook. Trước khi tăng quy mô, đối chiếu thủ công URL, tác giả, ngày, caption và ảnh của 10 bài mỗi nhóm.
