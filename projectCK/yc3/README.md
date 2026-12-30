# YC3

Thu thập URL thành viên từ trang **Members** của nhóm `1792625541124212`. Với mỗi thành viên, YC3 đọc lô đầu từ HTML rồi cuộn trang và nối các response theo `feedCursor`. Chương trình loại trùng theo Post ID, OCR tất cả bài có caption chữ Hán và ảnh có thể chấm, rồi tính trung bình tối đa 10 điểm cao nhất. Chỉ thành viên có điểm trung bình lớn hơn `0.65` được ghi vào JSONL.

## Chạy trên macOS

Dùng Python 3.12, cài các gói trong `requirements.txt` và chạy `python -m playwright install chromium` trong môi trường ảo. Đặt `cookies.json` của phiên Facebook có quyền xem nhóm.

Để OCR qua OpenRouter, đặt `OPENROUTER_API_KEY` và `QWEN_MODEL=qwen/qwen4-35b-a3b` trong `.env` ở thư mục YC3. Để trống `QWEN_BASE_URL` để dùng endpoint OpenRouter mặc định. Với endpoint Qwen khác, đặt `QWEN_API_KEY`, `QWEN_BASE_URL` và `QWEN_MODEL` tương ứng.

```sh
source .venv/bin/activate
python main.py --crawl
```

Mặc định SQLite nằm ở `data/yc3.sqlite3`. Lúc xuất kết quả, `data/result.jsonl` chứa thành viên đạt ngưỡng và `data/result_all.jsonl` chứa toàn bộ thành viên trong SQLite. File tổng dùng `null` cho các bước chưa chốt. Có thể chạy riêng hai khâu:

```sh
python main.py --crawl --collect-only
python main.py --crawl --ocr-only
```

Dùng `python main.py --crawl --export-only` để xuất lại hai file từ cùng một snapshot SQLite. Lệnh này đọc các điểm đã lưu và có thể chạy trong lúc YC3 đang cào.

Dùng `--show` để theo dõi Chromium. Dùng `--member-limit 3` hoặc `--member-url URL` với một đường dẫn `--database` riêng khi chạy thử. Mặc định các lượt thử này xuất `data/result-sample.jsonl`. Chế độ `--input` vẫn hỗ trợ file JSON có ảnh cục bộ.

Lượt `--crawl` in tiến độ ngay khi quét được thêm URL, lúc bắt đầu duyệt từng thành viên, và trước mỗi bài cần gửi OCR. Để vừa xem vừa lưu log, tạo thư mục `data` nếu cần rồi chạy `python -u main.py --crawl 2>&1 | tee -a data/run.log`.

Dùng `python main.py --crawl --skip-members` để xử lý các URL đã có trong SQLite. YC3 ưu tiên thành viên chưa từng được duyệt trước các trường hợp cần thử lại.

Dùng `python main.py --crawl --parallel --resume-members` để quét Members, duyệt bài và OCR đồng thời trong cùng một tiến trình. OCR nhận từng thành viên khi feed của họ đã được chốt. Lượt này xuất JSONL sau khi các khâu kết thúc.

Dùng `python main.py --crawl --members-only` để chỉ quét trang Members và lưu URL vào SQLite. Khâu này theo dõi các link mới xuất hiện và tắt tải ảnh, video trên trang Members để giảm tải Chromium. Có thể thêm `--member-limit 10` để giới hạn một lượt thử.

Thêm `--resume-members` vào `--crawl --members-only` để lưu và dùng checkpoint của luồng `new_members`. Giữ nguyên SQLite khi chạy lại. Lượt đầu cần cuộn từ đầu để tạo checkpoint. Mỗi trang được ghi cùng con trỏ trong một giao dịch. `checkpoint_end` nghĩa là hết luồng `new_members`. Quét lại từ đầu bằng lệnh `--members-only` khi cần một lượt kiểm tra mới. Số thành viên hiển thị của nhóm và số ID duy nhất đã thu được cần được đối chiếu riêng.

## Tiến độ và kết quả

SQLite lưu URL thành viên, các bài đã xác minh, trạng thái thu thập, số đếm và điểm OCR hoàn tất. Lệnh chính mở lại trang Members từ đầu để tìm URL mới, rồi bỏ qua feed đã xác nhận kết thúc. Với thành viên còn dang dở, chương trình duyệt lại từ đầu feed với giới hạn tăng dần nếu lần trước chạm giới hạn, loại trùng bài và dùng lại điểm OCR hợp lệ. Trình duyệt tạo request theo luồng cuộn bình thường. Các bài đã lưu vẫn được giữ nếu phiên bị gián đoạn.

`users.post_number` là `NULL` đến khi YC3 chốt phần cào bài. Giá trị `0` nghĩa là đã xong phần cào và đếm được 0 bài chữ Hán. `users.percent` là `NULL` đến khi đánh giá xong. Thành viên không có bài chấm được nhận `percent = 0` và giữ lý do trong `ocr_status`.

Khi một thành viên chạm giới hạn cuộn, YC3 đánh dấu `capped_complete` và bỏ qua feed này ở các lượt sau, kể cả khi chưa đếm được bài có caption chữ Hán. SQLite giữ cờ `hit_scroll_limit` và số bài đã đếm được. OCR vẫn xử lý tất cả bài đủ điều kiện trong số đã thu.

Khi feed dừng vì thiếu lô đầu, đứt phân trang hoặc gặp lỗi sau khi đã thu được bài xác minh, YC3 đánh dấu `partial_complete` và giữ lý do dừng. Lượt sau bỏ qua feed đó. `post_number` và OCR dựa trên các bài đã lưu. Trường hợp gián đoạn mà chưa thu được bài vẫn được thử lại.

Mặc định YC3 cuộn Members tới khi năm lượt liên tiếp không xuất hiện URL mới. `--member-scrolls` đặt giới hạn tùy chọn khi chạy thử, còn `--post-scrolls` đặt ngân sách cuộn feed cho mỗi thành viên. Việc hết URL mới chỉ xác nhận các URL quan sát được trong lượt. Với feed bài viết, YC3 xác nhận hoàn tất khi chuỗi đã nối gặp `has_next_page: false`. Nếu chạm giới hạn cuộn, `hit_scroll_limit` được lưu trong SQLite và `post_number` là số bài có chữ Hán đã đếm được. Các trường hợp này vẫn có thể xuất nếu các bài đã thu được chấm xong và đáp ứng ngưỡng.

```sql
SELECT user_link, post_number, stop_reason
FROM users WHERE hit_scroll_limit = 1;
```

Mỗi dòng JSONL giữ đúng ba trường:

```json
{"user_link":"https://www.facebook.com/groups/1792625541124212/user/123456789/","post_number":58,"percent":0.82}
```

`post_number` gồm cả bài có caption chữ Hán thiếu ảnh. Các bài thiếu ảnh không tham gia tính trung bình. Khi tải ảnh hoặc OCR còn lỗi trên bài đủ điều kiện, kết quả của thành viên vẫn chờ chạy lại.
