# Kế hoạch xây lại YC2 Duo

Xây lại `yc2duo` từ [code.zip của giảng viên](reference/code.zip). Dùng [YC2 V2 trên nhánh `work`, commit `eaa9501`](https://github.com/liltommy142/NLP/tree/eaa950103f19faea281944b2b9e5baca907e002d/projectCK/yc2_v2) làm mẫu triển khai crawler một nhóm. Dùng [YC2 Duo hiện tại](yc2duo/README.md) để tham khảo cách điều phối hai nhóm, tìm theo từ khóa/năm và nhập kho cũ. Phát triển trên nhánh riêng, dùng thư mục dữ liệu thử độc lập và chỉ chuyển dữ liệu thật sau khi đối chiếu kết quả.

## Phạm vi và chỉ tiêu

| Nhóm | Nguồn | Chế độ chạy dài đề xuất |
|---|---|---|
| A | [322453387859386](https://www.facebook.com/groups/322453387859386/) | Dừng khi đạt 200.000 bài sạch duy nhất của A. |
| B | [1419233735117325](https://www.facebook.com/groups/1419233735117325/) | Chạy không giới hạn số bài khi chưa có chỉ tiêu. Dừng khi hết nguồn đã xác nhận, gặp giới hạn phiên hoặc người dùng ngắt. Có thể cấu hình chỉ tiêu riêng sau. |

Mỗi nhóm dừng độc lập khi đủ chỉ tiêu hoặc hết việc. Tổng A và B dùng để báo cáo tiến độ hai nhóm. Chỉ tiêu A tính riêng. Một lượt thử có thể đặt hạn mức tăng thêm theo từng nhóm, ví dụ thêm 10 bài sạch cho A và 10 bài sạch cho B.

## Phần kế thừa từ code.zip

| Hạng mục | Thiết kế cho bản mới |
|---|---|
| Playwright và Chromium | Giữ luồng mở bảng tin, đọc phản hồi phân trang, cuộn, giảm tải media và dọn DOM định kỳ. Tách cấu hình nhóm khỏi crawler. |
| Bộ lọc | Giữ tối thiểu 4 chữ Hán và nguyên 5 mẫu blacklist. Ảnh phải nằm trong attachment của chính bài, thuộc CDN Facebook, định dạng JPG/PNG và rộng **hơn 400 px**. Phân loại riêng bài thiếu bằng chứng ảnh. |
| Dữ liệu YC2 | Bổ sung `author` và `date` hợp lệ. Xuất UTF-8 JSONL, mỗi bài một dòng với `post_id`, `url`, `caption`, `date`, `author`. Ngày dùng `YYYY/MM/DD` theo UTC+7. Giữ caption gốc, dùng bộ lọc chữ Hán để xét đủ điều kiện. |
| Lưu trạng thái | Bản ZIP ghi cursor và đánh dấu ID trước khi hoàn tất ghi dữ liệu. Bản mới dùng một giao dịch SQLite cho bài và cursor của trang đã xử lý đủ. Trang dừng giữa chừng sẽ được đọc lại, SQLite loại trùng theo ID chuẩn hóa. |
| Ảnh và OCR | Lưu bằng chứng kiểm tra ảnh nội bộ, gồm nguồn và chiều rộng. Đợt chạy YC2 chỉ xuất metadata theo mẫu nộp. OCR, tải ảnh hàng loạt và Telegram nằm ngoài phạm vi bản đầu. |

## Phần lấy từ YC2 V2 trên nhánh work

| Mã nguồn | Áp dụng cho Duo |
|---|---|
| `crawler.py`, `parser.py`, `rules.py` | Dùng bộ lọc và parser chung cho cả hai worker. Nhánh `work` đọc request body dạng byte, giải mã UTF-8 và nhận `page_info` từ các mảnh phản hồi phân trang của bảng tin. Giữ kiểm tra phạm vi nhóm và từ chối cập nhật cursor nếu phản hồi lỗi hoặc ranh giới trang chưa được xác nhận. Kiểm thử thêm trường hợp `page_info` của kết nối khác, nhiều mảnh mâu thuẫn và dữ liệu bị cắt. |
| `storage.py`, `checkpoint.py`, `export.py` | Dùng mẫu giao dịch lưu bài và cursor cùng nhau, khóa writer và xuất từ SQLite. Một database và một thư mục khóa cho mỗi nhóm. Nếu chạm mục tiêu giữa trang, giữ cursor cũ để lượt sau đọc phần còn lại. |
| `policy.py` | Giữ giới hạn số trang và thời gian mỗi lượt, nhận diện yêu cầu đăng nhập và tôn trọng `Retry-After`. Bổ sung tín hiệu tạm dừng chung giữa hai worker khi dùng cùng phiên. Với B, bỏ giới hạn tổng số bài nhưng vẫn giữ giới hạn mỗi lượt. |
| `cli.py`, `tests/` | Giữ luồng `doctor`, `plan`, `run`, `resume`, `status`, `validate`, `export`. Điều phối truyền đường dẫn cấu hình rõ ràng cho worker để tránh đọc nhầm theo thư mục làm việc. Kế thừa kiểm thử Chromium ngoại tuyến, giao dịch SQLite và đọc JSONL UTF-8. |

Lấy mã nguồn từ `src/yc2_v2`. Thư mục `build/lib` trên `work` là bản sinh khi đóng gói. Chuyển thông báo chẩn đoán của parser sang log có tên nhóm để phân biệt hai worker. V2 chỉ cào bảng tin của một nhóm và lưu mục tiêu dưới dạng số nguyên. Kế hoạch Duo cần mở rộng phần điều phối, mục tiêu tùy chọn cho B, checkpoint tìm kiếm và nhập kho cũ.

## Luồng chạy song song

1. **Điều phối.** Một lệnh khởi chạy hai tiến trình worker độc lập, mỗi worker mở một Chromium sandboxed và có một terminal/log riêng để theo dõi. Chạy từng nhóm riêng cũng dùng cùng điểm vào. Mỗi nhóm có khóa ghi và cơ sở dữ liệu riêng.
2. **Phiên Facebook.** Đọc `yc2duo/cookies.json` từ máy người dùng hoặc đường dẫn chỉ định. Hai worker có thể dùng cùng phiên nếu tài khoản vào được cả hai nhóm. Lệnh kiểm tra báo riêng lỗi mở Chromium, lỗi cookie, yêu cầu đăng nhập và quyền truy cập nhóm. Cookie nằm ngoài Git và log.
3. **Nguồn bài.** Hoàn thiện bảng tin trước. Sau đó thêm tìm theo từ khóa và năm để mở rộng phạm vi, rồi thêm xác minh URL cũ cho A. Cả ba nguồn đi qua cùng bộ lọc. Mỗi việc có checkpoint riêng theo nhóm và nguồn. Năm tìm kiếm chỉ hoàn tất khi có tín hiệu kết thúc phân trang rõ ràng.
4. **Lỗi và tiếp tục.** Khi một tác vụ trả kết quả một phần hoặc gặp lỗi tải cục bộ, lưu các trang đã xử lý, hoãn tác vụ đó rồi chọn việc đủ điều kiện khác. Khi Facebook báo giới hạn hoặc yêu cầu đăng nhập cho phiên dùng chung, cả hai dừng truy cập, lưu tiến độ và báo lý do. Lỗi Chromium của một nhóm chỉ ảnh hưởng worker đó, với số lần khởi động lại hữu hạn.
5. **Theo dõi.** In theo từng nhóm số bài sạch, bài mới, bài phục hồi, bài trùng, lý do loại, trạng thái và tốc độ bài sạch theo thời gian hoạt động của chính worker. Giữ tốc độ của nhóm đã kết thúc cố định. Báo checkpoint cuối cùng và việc đang hoãn để phân biệt đứng tiến độ với dừng đúng điều kiện.

## Kho dữ liệu và chuyển bản

```text
yc2duo/.runs/
├── legacy_raw/<group_id>/   Kho nguồn cũ và danh sách chờ kiểm tra
├── new_crawl/<group_id>/    SQLite, checkpoint và log thu thập
└── final_valid/<group_id>/  clean.jsonl và merged_validation.json
```

- Đọc kho cũ và bản sạch hiện tại dưới dạng nguồn nhập. Nhập thử vào kho độc lập, ghi nguồn cho từng bài và đối chiếu số ID trước/sau. Nhập lại cùng dữ liệu phải cho cùng số lượng. Trạng thái đã xác minh trước đây được thống kê theo nguồn nhập, kể cả khi bản cũ thiếu chứng cứ chiều rộng ảnh.
- Bài cũ chờ ảnh chỉ vào `clean.jsonl` sau khi xác minh đạt. Bài cào mới đạt bộ lọc vào cùng kho sạch của nhóm. Nếu hai luồng gặp cùng một ID, chỉ tính một lần. Xuất riêng danh sách kho cũ chưa vào bản sạch khi cần cập nhật Drive.
- `clean.jsonl` được xuất từ SQLite. Kiểm định số dòng, số ID duy nhất, đúng nhóm, đủ trường và đúng định dạng ngày trước khi thay bản xuất trước đó. Đối chiếu số mục tiêu bằng `complete_posts`, tách số liệu theo nhóm và nguồn.

## Thứ tự triển khai và nghiệm thu

| Bước | Việc triển khai | Điều kiện qua bước |
|---|---|---|
| 1 | Đối chiếu bộ lọc ZIP với `rules.py` và `parser.py` trên `work`, xác định schema và tệp cấu hình A/B. | Có ca kiểm thử 3/4 chữ Hán, cả 5 mẫu blacklist, ảnh rộng 400/401 px, thiếu ảnh, ảnh của bài khác, nhiều ảnh trên một bài, sai nhóm, thiếu ngày/tác giả. |
| 2 | Chạy một nhóm qua bảng tin, áp dụng giao dịch SQLite và kiểm tra phân trang từ V2. | Đọc được phản hồi phân mảnh hợp lệ. Cursor đứng yên nếu dữ liệu bị cắt, mâu thuẫn hoặc chưa xử lý hết trang. Ngắt giữa trang, lúc ghi hoặc lúc xuất rồi chạy lại vẫn đủ bài và không trùng. |
| 3 | Thêm worker thứ hai, khóa nhóm và điều phối mục tiêu độc lập. | Với dữ liệu mô phỏng, A/B có khoảng chạy chồng nhau. A đạt đích vẫn để B tiếp tục. Dừng và tiếp tục đúng đích từng nhóm. Lỗi một Chromium và giới hạn phiên chung cho hai kết quả khác nhau như thiết kế. |
| 4 | Thêm tìm kiếm theo từ khóa/năm và phục hồi kho cũ. | Kết quả một phần được giữ, tác vụ dở còn trong hàng chờ. Cùng một ID từ bảng tin, tìm kiếm và kho cũ chỉ tăng số sạch một lần. Số liệu sau nhập được đối chiếu với nguồn. |
| 5 | Chạy thử trên Windows, hai nhóm cùng lúc. | Thu 10 bài sạch mỗi nhóm, mở đối chiếu URL, caption, ngày, tác giả và ảnh. Ngắt rồi tiếp tục ít nhất một lần. Đo tốc độ và số bài sạch của từng nhóm trước khi tăng lên 100 bài mỗi nhóm. |
| 6 | Nghiệm thu chạy dài và chuyển sang bản mới. | Đo tốc độ ở cùng phạm vi dữ liệu theo hai chế độ một nhóm và hai nhóm. Đối chiếu kho cuối và xác nhận tiếp tục được qua nhiều phiên, sau đó mới dùng bản mới cho chỉ tiêu A. Kiểm thử Docker sau khi luồng Windows ổn định nếu cần chạy server. |

Tiến độ từng bước dựa vào bài sạch ghi được và tính toàn vẹn của dữ liệu. Tốc độ từ lượt thử ngắn chưa đủ để dự báo khi nào đạt 200.000 bài.
