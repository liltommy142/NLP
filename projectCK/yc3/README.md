# YC3

Thu thập URL thành viên từ trang **Members** của nhóm `1792625541124212`. Với mỗi thành viên, YC3 đọc lô đầu từ HTML rồi cuộn trang và nối các response theo `feedCursor`. Chương trình loại trùng theo Post ID, OCR tất cả bài có caption chữ Hán và ảnh có thể chấm, rồi tính trung bình tối đa 10 điểm cao nhất. Chỉ thành viên có điểm trung bình lớn hơn `0.65` được ghi vào JSONL.

## Chạy trên macOS

Dùng Python 3.12, cài các gói trong `requirements.txt` và chạy `python -m playwright install chromium` trong môi trường ảo. Đặt `cookies.json` của phiên Facebook có quyền xem nhóm và cấu hình `QWEN_API_KEY`, `QWEN_BASE_URL`, `QWEN_MODEL` trong `.env` ở thư mục YC3.

```sh
source .venv/bin/activate
python main.py --crawl
```

Mặc định SQLite nằm ở `data/yc3.sqlite3` và JSONL ở `data/result.jsonl`. Có thể chạy riêng hai khâu:

```sh
python main.py --crawl --collect-only
python main.py --crawl --ocr-only
```

Dùng `--show` để theo dõi Chromium. Dùng `--member-limit 3` hoặc `--member-url URL` với một đường dẫn `--database` riêng khi chạy thử. Mặc định các lượt thử này xuất `data/result-sample.jsonl`. Chế độ `--input` vẫn hỗ trợ file JSON có ảnh cục bộ.

## Tiến độ và kết quả

SQLite lưu URL thành viên, các bài đã xác minh, trạng thái thu thập, số đếm và điểm OCR hoàn tất. Chạy lại với cùng SQLite sẽ bỏ qua feed đã kết thúc, duyệt lại luồng trang thành viên còn dang dở với giới hạn cuộn tăng dần nếu lần trước chạm giới hạn, loại trùng bài và dùng lại điểm OCR hợp lệ. Trình duyệt tạo request theo luồng cuộn bình thường. Các bài đã lưu vẫn được giữ nếu phiên bị gián đoạn.

`--member-scrolls` và `--post-scrolls` đặt ngân sách cuộn trong một lượt. Trang Members hết link mới chỉ xác nhận đã thu được các URL quan sát được trong lượt. Với feed bài viết, YC3 xác nhận hoàn tất khi chuỗi đã nối gặp `has_next_page: false`. Nếu chạm giới hạn cuộn, `hit_scroll_limit` được lưu trong SQLite và `post_number` là số bài có chữ Hán đã đếm được. Các trường hợp này vẫn có thể xuất nếu các bài đã thu được chấm xong và đáp ứng ngưỡng.

```sql
SELECT user_link, post_number, stop_reason
FROM users WHERE hit_scroll_limit = 1;
```

Mỗi dòng JSONL giữ đúng ba trường:

```json
{"user_link":"https://www.facebook.com/groups/1792625541124212/user/123456789/","post_number":58,"percent":0.82}
```

`post_number` gồm cả bài có caption chữ Hán thiếu ảnh. Các bài thiếu ảnh không tham gia tính trung bình. Khi tải ảnh hoặc OCR còn lỗi trên bài đủ điều kiện, kết quả của thành viên vẫn chờ chạy lại.
