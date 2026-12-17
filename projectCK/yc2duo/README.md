# YC2 Duo · Thu thập hai nhóm Facebook

Để gộp các phiên cũ với V2, xem [kho chung YC2](../yc2_v2/README.md#kho-chung-yc2). Dừng crawler trước khi gộp và giữ nguyên thư mục `.runs`.

Duo dùng bộ lọc từ [code.zip của giảng viên](../reference/code.zip) và cách phân trang từ [YC2 V2 trên nhánh `work`](https://github.com/liltommy142/NLP/tree/eaa950103f19faea281944b2b9e5baca907e002d/projectCK/yc2_v2). Bộ điều phối khởi chạy hai tiến trình Python song song. Mỗi nhóm có một Chromium sandboxed, SQLite, checkpoint và log riêng.

| Nhóm | Nguồn | Mục tiêu |
|---|---|---|
| A | [322453387859386](https://www.facebook.com/groups/322453387859386/) | 200.000 bài sạch, gồm bản nhập từ YC2 |
| B | [1419233735117325](https://www.facebook.com/groups/1419233735117325/) | Chưa đặt tổng số bài. Giới hạn lượt chạy vẫn áp dụng. |

Chỉ sử dụng với các nhóm được phép thu thập. Báo cáo số lượng từng nhóm riêng. Tổng ID duy nhất giữa hai nhóm chỉ dùng để đối chiếu. Nhóm B không tự động được cộng vào chỉ tiêu nhóm A.

## Chạy lần đầu trên Windows

Dừng YC2 bằng Ctrl+C và đợi hoàn tất gộp trước khi nhập dữ liệu. Giữ nguyên thư mục [yc2](../yc2/README.md). Có thể dùng môi trường Python 3.12 đã tạo cho Duo. Với kho Duo đang dùng, chạy `validate` trước và sau khi nâng cấp để đối chiếu số bài. Bản mới đọc `history.db` và `goals.json` hiện có.

```powershell
Set-Location D:\Study\NLP\projectCK\yc2duo
$py = '.\.venv-yc2\Scripts\python.exe'
& $py -X utf8 .\duo.py plan
& $py -X utf8 .\duo.py import-v1 --group A
if ($LASTEXITCODE -ne 0) { throw 'Dừng để kiểm tra kho nguồn.' }
& $py -X utf8 .\duo.py status
```

So sánh `complete_posts` của A với `yc2/.runs/final_valid/merged_validation.json`. Chạy `import-v1 --group A` khi cần nhập bản sạch và kho thô V1. Bỏ qua lệnh này nếu kho đã nhập hoặc chưa từng chạy V1.

```powershell
& $py -X utf8 .\duo.py check-browser --show
if ($LASTEXITCODE -ne 0) { throw 'Kiểm tra Chromium và phiên đăng nhập.' }
& $py -X utf8 -u .\duo.py run --new-per-group 10 --show
```

- `check-browser` thử hai Chromium ngoại tuyến. Lệnh kiểm tra cookie cục bộ, chưa xác nhận Facebook chấp nhận phiên hoặc cho phép vào nhóm.
- `run --new-per-group 10` đặt đích từng nhóm bằng số bài sạch hiện có cộng 10, tối đa đến chỉ tiêu của nhóm. Bài cũ vừa xác minh ảnh cũng làm tăng số bài sạch.
- Dùng `--group A` hoặc `--group B` để chạy riêng. Bỏ `--show` để chạy ẩn. Mỗi lượt `run` ghi lại đích tại `.runs/new_crawl/session/goals.json`. Dùng `resume` để giữ đích của lượt đang dở.
- Nếu thiếu môi trường, tạo bằng `py -3.12 -m venv .venv`, đặt `$py = '.\.venv\Scripts\python.exe'`, rồi chạy `& $py -m pip install -r requirements.txt` và `& $py -m playwright install chromium`. Để tạo phiên đăng nhập bằng tay, chạy `python .\code\login.py` từ thư mục `yc2` với môi trường V1. Duo dùng đường dẫn trong `YC2_COOKIES_FILE` nếu biến đã được đặt. Nếu không, Duo tìm `yc2duo/cookies.json` trước rồi mới dùng `yc2/cookies.json`. Không gửi cookie hay đưa tệp này lên GitHub.

## Dừng, tiếp tục và xuất Drive

```powershell
& $py -X utf8 .\duo.py status
& $py -X utf8 .\duo.py validate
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
│   └── <group_id>/              history.db và worker.log
└── final_valid/<group_id>/       clean.jsonl, merged_validation.json, drive_*/
```

## Cách phát triển từ bản của giảng viên

| Mã nguồn | Nội dung |
|---|---|
| [teacher.py](teacher.py) | Giữ hàm `filter_chinese`, `should_skip_caption`, `find_has_next`, `extract_cursor`, ngưỡng 4 chữ và 5 mẫu loại trừ từ `code/crawler.py` trong ZIP. Kiểm thử đối chiếu trực tiếp cây cú pháp. Giới hạn tìm ảnh ở attachment của bài. |
| [crawler.py](crawler.py) | Đọc request UTF-8, phân tích phản hồi phân mảnh của bảng tin, cuộn trang, dọn DOM và kiểm tra phạm vi nhóm. Tìm theo từ khóa/năm và xác minh URL dùng chung bộ lọc. |
| [storage.py](storage.py) | Thay cách đánh dấu đã cào trước khi lưu bằng giao dịch SQLite ghi bài và checkpoint cùng nhau. Chuẩn hóa ID để chống trùng. Mỗi bài có nhiều ảnh chỉ tính một lần. |
| [duo.py](duo.py) | Điều phối hai tiến trình độc lập, in PID và tiến độ theo nhóm. Chromium có thể khởi động lại một lần khi gặp lỗi trình duyệt. Khi một nhóm kết thúc, tốc độ cuối cùng của nhóm đó được ghi vào `worker.log`. |

Bài mới cần ảnh JPG hoặc PNG trên CDN Facebook rộng **hơn 400 px** theo dữ liệu attachment. Duo lưu tên máy chủ ảnh và chiều rộng trong SQLite để kiểm tra, giữ nguyên năm trường trong JSONL. `with_photo_evidence` phản ánh các bài đã ghi bằng chứng theo bản này. Ảnh có chữ hay không cần được duyệt riêng.

Các hàm đọc tác giả, ngày, chuẩn hóa ID và kiểm tra phân trang tìm kiếm được điều chỉnh từ V1. Lệnh nhập chỉ đọc kho thô và bản sạch đã gộp của A. Bài đã duyệt V1 được giữ với nguồn `v1` vì dữ liệu cũ không lưu chiều rộng ảnh. Không suy đoán rằng chúng đều đạt điều kiện ảnh mới. Duo bắt đầu checkpoint riêng, giữ nguyên checkpoint V1. Nhập lại cùng kho không nhân đôi ID.

## Điều phối và chạy dài

Mỗi nhóm luân phiên bảng tin, tìm theo từ khóa và xác minh URL cũ. Ba lượt tìm bài xen một lượt URL khi có đủ việc. Xếp hạng cụm 2–4 chữ từ mẫu tối đa 2.000 caption chờ xác minh và 1.000 bài gần nhất, xen kẽ từ khóa trong [groups.toml](groups.toml). Năm tìm kiếm từ năm hiện tại về 2012. Đặt `keywords = []` để tắt tìm kiếm theo năm.

Trang bảng tin chưa ghi đủ sẽ được đọc lại. Tìm kiếm chỉ đánh dấu xong khi xác nhận chuỗi phân trang kết thúc. Tìm kiếm dở được thử lại từ đầu sau thời gian hoãn, dùng ID để loại trùng. Nếu URL chưa xác minh được, giữ bài trong kho chờ. Sau 10 lượt liên tục không tăng số bài hoặc hết việc đủ điều kiện, worker dừng và báo lý do.

Sau khi kiểm tra mẫu, dùng `run --configured` để A tiến tới 200.000 và B chạy không giới hạn tổng số bài. A đủ mục tiêu thì B vẫn tiếp tục. Có thể đặt `target` cho B trong `groups.toml` hoặc chọn riêng `--group A` hay `--group B`. Mỗi lượt có giới hạn `max_responses` và `max_minutes` theo nhóm. Dùng `resume` để tiếp tục đúng mục tiêu đã lưu khi chạm giới hạn lượt chạy. Khi Facebook yêu cầu dừng, chờ hết thời gian ghi trong checkpoint hoặc xác nhận lại phiên đăng nhập trước khi tiếp tục.

## Kiểm thử ngoại tuyến

```powershell
$env:DUO_BROWSER_TEST = '1'
& $py -X utf8 -m unittest discover -s tests -v
```

Bài kiểm thử Chromium dùng hai trình duyệt và phản hồi mô phỏng, không kết nối Facebook. Trước khi tăng quy mô, đối chiếu thủ công URL, tác giả, ngày, caption và ảnh của 10 bài mỗi nhóm.
