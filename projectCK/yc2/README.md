# YC2 · Thu thập bài Facebook

Hướng dẫn PowerShell cho nhóm [322453387859386](https://www.facebook.com/groups/322453387859386/). Lượt thử lớn đặt mục tiêu **10.000 bài duy nhất** và lưu vào `posts.jsonl`.

## 1. Cập nhật mã từ GitHub

```powershell
Set-Location 'D:\Study\NLP'
git switch main
if ($LASTEXITCODE -ne 0) { throw 'Không chuyển được sang nhánh main.' }
git pull --ff-only origin main
if ($LASTEXITCODE -ne 0) { throw 'Git pull thất bại. Xem lỗi Git ở trên.' }

Set-Location '.\projectCK\yc2'
if (-not (Select-String -LiteralPath '.\run_yc2_trial.ps1' -SimpleMatch 'Target posts for this run:' -Quiet)) {
    git status --short -- .
    throw 'Script trên máy vẫn là bản cũ.'
}
```

## 2. Chuẩn bị Python và đăng nhập

Chạy từ thư mục `yc2`. Nếu môi trường `.venv-yc2` đã hoạt động, chuyển thẳng sang phần đăng nhập khi cần.

```powershell
py -3.12 -m venv .venv-yc2
& .\.venv-yc2\Scripts\python.exe -m pip install 'playwright==1.48.0' 'aiohttp==3.10.10' python-dotenv requests
& .\.venv-yc2\Scripts\python.exe -m playwright install chromium
```

Nếu thiếu `cookies.json` hoặc phiên Facebook hết hạn, mở Chromium để đăng nhập:

```powershell
$env:HEADLESS = '0'
$env:COOKIES_OUT = Join-Path $PWD 'cookies.json'
& .\.venv-yc2\Scripts\python.exe .\login.py
```

Sau khi đăng nhập trong Chromium, quay lại PowerShell và nhấn Enter để lưu phiên. Giữ `cookies.json` trên máy.

## 3. Chạy thử 10 hoặc 10.000 bài

Chọn một trong hai lệnh. Mỗi lệnh tạo một thư mục chạy riêng.

```powershell
.\run_yc2_trial.ps1 -TargetPosts 10
.\run_yc2_trial.ps1 -TargetPosts 10000
```

Với lượt lớn, kiểm tra log có `Target posts for this run: 10000`. Ghi lại đường dẫn ở dòng `Run directory:`. Khi đủ bài, script in `Verified 10000 unique posts` và số record thiếu tác giả hoặc ngày. Nếu crawler kết thúc trước mốc, log sẽ báo thiếu mục tiêu. Thời gian phụ thuộc vào tốc độ Facebook trả bài mới. Sau 10–15 phút, có thể lấy số bài mới mỗi phút để ước tính thời gian còn lại.

## 4. Tiếp tục sau khi dừng hoặc crash

Thay đường dẫn mẫu bằng đúng thư mục ở dòng `Run directory:` của lượt trước. Mục tiêu vẫn là tổng số bài của cả lượt.

```powershell
$run = '.\.runs\yc2_trial_YYYYMMDD_HHMMSS_mmm'
.\run_yc2_trial.ps1 -RunDirectory $run -TargetPosts 10000
```

Giữ nguyên thư mục chạy, đặc biệt là `posts.jsonl` và `yc2_checkpoint.json`. Crawler lưu checkpoint sau khi xử lý xong một trang. Nếu bị ngắt giữa trang, crawler có thể đọc lại trang đó và bỏ qua các `post_id` đã ghi. Chẳng hạn, nếu đã lưu 3.200 bài, lượt tiếp theo chỉ cần thêm 6.800 bài duy nhất. Dùng thư mục chạy mới nếu lượt cũ được tạo trước khi có trường `date` và `author`.

## 5. Kiểm tra và sao chép file nộp

Mỗi dòng là một bài, với năm trường theo thứ tự sau. Ngày dùng định dạng `YYYY/MM/DD` theo giờ Việt Nam. Nếu Facebook thiếu ngày hoặc tác giả, trường tương ứng nhận `null`.

```json
{"post_id":"123456789","url":"https://www.facebook.com/groups/322453387859386/posts/123456789/","caption":"至是書成宋濂為序以進賜名曰昭鑑錄以頒賜諸","date":"2026/12/10","author":"ABC"}
```

Sau khi lượt chạy in `Verified 10000 unique posts`, dùng đúng đường dẫn lượt đó để kiểm tra mẫu và sao chép:

```powershell
$run = '.\.runs\yc2_trial_YYYYMMDD_HHMMSS_mmm'
$source = Join-Path $run 'posts.jsonl'
Get-Content -LiteralPath $source -Encoding UTF8 -TotalCount 1 | ConvertFrom-Json
New-Item -ItemType Directory -Path '.\output' -Force | Out-Null
Copy-Item -LiteralPath $source -Destination '.\output\19127616-test-10000-records.jsonl'
```

Để kiểm thử checkpoint và bộ đếm bằng dữ liệu giả lập, chạy từ thư mục `yc2`.

```powershell
& .\.venv-yc2\Scripts\python.exe -m unittest discover -s . -p 'test_*.py' -v
```

---

## Bộ cào ảnh bằng Docker

Script cào: lấy **caption (label) + ảnh** của các bài trong group Facebook, lưu ra JSON.
Giữ đúng cách tiếp cận của hệ thống chính (Playwright + chặn bắt GraphQL) và **đầy đủ
các cơ chế chống sập** để chạy dài hạn trên server không bị tràn/ngắt.

### Cơ chế giữ ổn định khi cào lâu

| Cơ chế                                                                        | Tác dụng                                                                   |
| ----------------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| **Dọn DOM định kỳ** (mỗi 50 bước cuộn xoá node feed cũ)                       | Không phình bộ nhớ → **không tràn RAM** dù cào hàng giờ                    |
| **Con trỏ checkpoint** (lưu liên tục vào `/data/checkpoint.txt`)              | Dừng/crash rồi chạy lại là **nhảy tiếp vào vùng cũ**, không cào lại từ đầu |
| **Khử trùng lặp SQLite** (`/data/history.db`)                                 | Không tải lại bài đã có, kể cả qua nhiều lần chạy                          |
| **Tự khởi động lại** (feed im hoặc phiên chết → dựng lại trình duyệt, resume) | Session Facebook chết **không làm dừng hẳn**                               |
| **Chặn tải ảnh/media trong trình duyệt**                                      | Nhẹ băng thông, cuộn nhanh và ổn định hơn                                  |
| Ghi kết quả **nối tiếp** vào `posts.jsonl`                                    | Không ghi đè cả file mỗi bài → nhanh khi số bài lớn                        |

Toàn bộ trạng thái nằm trong `/data` (volume mount) nên **container restart cũng không mất tiến độ**.

### File

| File               | Vai trò                                       |
| ------------------ | --------------------------------------------- |
| `crawler.py`       | Script cào chính                              |
| `requirements.txt` | Thư viện Python                               |
| `Dockerfile`       | Dựng image (image Playwright có sẵn Chromium) |

### Chạy bằng Docker

```bash
# 1. Build
docker build -t fb-crawler .

# 2. Run — cào vô hạn tới hết, tự khởi động lại, kết quả ghi ra ./data
docker run -d --name fb-crawler --restart unless-stopped \
  -v "${PWD}/data:/data" fb-crawler
```

> `--restart unless-stopped` là lớp an toàn thứ hai: nếu cả container chết (hết RAM,
> máy reboot...) Docker tự dựng lại, và nhờ checkpoint trong `/data` nó cào tiếp đúng chỗ.

Trên **Windows CMD** thay `${PWD}` bằng `%cd%`; trên **PowerShell** giữ `${PWD}`.

Kết quả trong `./data/`:

```
data/
├── posts.jsonl             # mỗi dòng 1 bài: {post_id, label, images, post_url}
├── history.db              # CSDL khử trùng lặp (KHÔNG xoá)
├── checkpoint.txt          # con trỏ vị trí (KHÔNG xoá)
└── <post_id>/
    ├── label.txt
    └── image_000.jpg ...
```

### Cấu hình (biến môi trường, truyền qua `-e`)

| Biến             | Mặc định       | Ý nghĩa                                                                 |
| ---------------- | -------------- | ----------------------------------------------------------------------- |
| `GROUP_URL`      | group thư pháp | URL group cần cào                                                       |
| `TARGET_POSTS`   | `0`            | 0 = **cào vô hạn tới hết**; đặt số để lấy đúng N bài rồi dừng           |
| `MAX_DUPES_STOP` | `300`          | Gặp N bài trùng liên tiếp thì dừng hẳn (đã chạm vùng đã cào / hết feed) |
| `OUTPUT_DIR`     | `/data`        | Thư mục trạng thái + kết quả                                            |
| `HEADLESS`       | `1`            | Ẩn trình duyệt (bắt buộc trên server)                                   |
| `MAX_RESTARTS`   | `0`            | 0 = tự khởi động lại không giới hạn                                     |

### Đăng nhập

Facebook chỉ cho xem đầy đủ khi đã đăng nhập. Để lấy dữ liệu thật, đặt sẵn file
`cookies.json` (đã đăng nhập) vào thư mục `data/` trước khi chạy — script tự nạp.
Nếu chỉ **build thử / kiểm tra deploy** thì chạy không cần cookies cũng được (có thể
gặp tường đăng nhập nên lấy ít bài, nhưng đủ xác nhận hệ thống chạy ổn định).

`cookies.json` **không** đóng gói kèm vì lý do bảo mật; các file `history.db` và
`checkpoint.txt` sinh ra khi chạy **không được xoá** (mất là phải cào lại từ đầu).

### Tạo cookies để đăng nhập — 2 cách

#### Cách A — đăng nhập tay trên máy có màn hình (an toàn nhất, khuyến nghị)

```bash
pip install playwright
playwright install chromium
python login.py
```

Trình duyệt mở ra → đăng nhập Facebook → quay lại cửa sổ lệnh nhấn Enter →
`cookies.json` được tạo. Chép file này vào `data/` trên máy chủ; crawler headless tự nạp.

#### Cách B — đăng nhập tự động headless (chạy được trên server không màn hình)

```bash
FB_EMAIL=you@example.com FB_PASSWORD=yourpass HEADLESS=1 python login.py
```

Script tự điền email/mật khẩu và lưu `cookies.json`. **Lưu ý:** tài khoản mới + IP server
lạ thường bị Facebook đòi captcha/xác minh ở lần đầu → có thể thất bại (log báo "chưa thấy
c_user"). Nếu thất bại, dùng **Cách A** trên máy cá nhân rồi copy `cookies.json` lên server.

##### Chạy Cách B ngay trong Docker (không cần cài Python/Playwright trên server)

`login.py` đã có sẵn trong image, nên chạy thẳng qua container — không cần `pip install` gì
trên server:

```bash
docker compose run --rm \
  -e FB_EMAIL=you@example.com -e FB_PASSWORD=yourpass \
  -e COOKIES_OUT=/data/cookies.json \
  crawler python -u login.py
```

`COOKIES_OUT=/data/cookies.json` để lưu thẳng vào volume `/data` — crawler tự nạp ở lần
chạy `docker compose up` kế tiếp, không cần chép file thủ công.

### Chạy bằng docker-compose (khuyến nghị — gọn hơn)

```bash
# Cào vô hạn, chạy nền, tự khởi động lại:
docker compose up -d --build

# Xem log:
docker compose logs -f

# Dừng:
docker compose down
```

Cấu hình (URL group, TARGET_POSTS, MAX_DUPES_STOP...) sửa trực tiếp trong
`docker-compose.yml`, không cần truyền `-e` ở dòng lệnh. Kết quả vẫn ghi ra `./data/`.
Nhớ đặt `cookies.json` vào `./data/` trước khi chạy để cào được dữ liệu thật.
