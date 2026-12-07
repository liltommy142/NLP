# Bộ cào Facebook cho Docker — bản ổn định lâu dài

Script cào: lấy **caption (label) + ảnh** của các bài trong group Facebook, lưu ra JSON.
Giữ đúng cách tiếp cận của hệ thống chính (Playwright + chặn bắt GraphQL) và **đầy đủ
các cơ chế chống sập** để chạy dài hạn trên server không bị tràn/ngắt.

## Cơ chế giữ ổn định khi cào lâu

| Cơ chế                                                                        | Tác dụng                                                                   |
| ----------------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| **Dọn DOM định kỳ** (mỗi 50 bước cuộn xoá node feed cũ)                       | Không phình bộ nhớ → **không tràn RAM** dù cào hàng giờ                    |
| **Con trỏ checkpoint** (lưu liên tục vào `/data/checkpoint.txt`)              | Dừng/crash rồi chạy lại là **nhảy tiếp vào vùng cũ**, không cào lại từ đầu |
| **Khử trùng lặp SQLite** (`/data/history.db`)                                 | Không tải lại bài đã có, kể cả qua nhiều lần chạy                          |
| **Tự khởi động lại** (feed im hoặc phiên chết → dựng lại trình duyệt, resume) | Session Facebook chết **không làm dừng hẳn**                               |
| **Chặn tải ảnh/media trong trình duyệt**                                      | Nhẹ băng thông, cuộn nhanh và ổn định hơn                                  |
| Ghi kết quả **nối tiếp** vào `posts.jsonl`                                    | Không ghi đè cả file mỗi bài → nhanh khi số bài lớn                        |

Toàn bộ trạng thái nằm trong `/data` (volume mount) nên **container restart cũng không mất tiến độ**.

## File

| File               | Vai trò                                       |
| ------------------ | --------------------------------------------- |
| `crawler.py`       | Script cào chính                              |
| `requirements.txt` | Thư viện Python                               |
| `Dockerfile`       | Dựng image (image Playwright có sẵn Chromium) |

## Chạy bằng Docker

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

## Cấu hình (biến môi trường, truyền qua `-e`)

| Biến             | Mặc định       | Ý nghĩa                                                                 |
| ---------------- | -------------- | ----------------------------------------------------------------------- |
| `GROUP_URL`      | group thư pháp | URL group cần cào                                                       |
| `TARGET_POSTS`   | `0`            | 0 = **cào vô hạn tới hết**; đặt số để lấy đúng N bài rồi dừng           |
| `MAX_DUPES_STOP` | `300`          | Gặp N bài trùng liên tiếp thì dừng hẳn (đã chạm vùng đã cào / hết feed) |
| `OUTPUT_DIR`     | `/data`        | Thư mục trạng thái + kết quả                                            |
| `HEADLESS`       | `1`            | Ẩn trình duyệt (bắt buộc trên server)                                   |
| `MAX_RESTARTS`   | `0`            | 0 = tự khởi động lại không giới hạn                                     |

## Đăng nhập

Facebook chỉ cho xem đầy đủ khi đã đăng nhập. Để lấy dữ liệu thật, đặt sẵn file
`cookies.json` (đã đăng nhập) vào thư mục `data/` trước khi chạy — script tự nạp.
Nếu chỉ **build thử / kiểm tra deploy** thì chạy không cần cookies cũng được (có thể
gặp tường đăng nhập nên lấy ít bài, nhưng đủ xác nhận hệ thống chạy ổn định).

`cookies.json` **không** đóng gói kèm vì lý do bảo mật; các file `history.db` và
`checkpoint.txt` sinh ra khi chạy **không được xoá** (mất là phải cào lại từ đầu).

## Tạo cookies để đăng nhập — 2 cách

### Cách A — đăng nhập tay trên máy có màn hình (an toàn nhất, khuyến nghị)

```bash
pip install playwright
playwright install chromium
python login.py
```

Trình duyệt mở ra → đăng nhập Facebook → quay lại cửa sổ lệnh nhấn Enter →
`cookies.json` được tạo. Chép file này vào `data/` trên máy chủ; crawler headless tự nạp.

### Cách B — đăng nhập tự động headless (chạy được trên server không màn hình)

```bash
FB_EMAIL=you@example.com FB_PASSWORD=yourpass HEADLESS=1 python login.py
```

Script tự điền email/mật khẩu và lưu `cookies.json`. **Lưu ý:** tài khoản mới + IP server
lạ thường bị Facebook đòi captcha/xác minh ở lần đầu → có thể thất bại (log báo "chưa thấy
c_user"). Nếu thất bại, dùng **Cách A** trên máy cá nhân rồi copy `cookies.json` lên server.

#### Chạy Cách B ngay trong Docker (không cần cài Python/Playwright trên server)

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

## Chạy bằng docker-compose (khuyến nghị — gọn hơn)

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
