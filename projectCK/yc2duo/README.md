# YC2 Duo · Kế hoạch thu thập hai nhóm Facebook

**Trạng thái đề xuất.** Tài liệu này mô tả phiên bản 2. Các lệnh bên dưới chưa được triển khai. [YC2 hiện tại](../yc2/README.md) vẫn là bản đang dùng.

## 1. Phạm vi và cách tính tiến độ

| Nhóm | Nguồn khởi đầu | Cách tính |
|---|---|---|
| A · [`322453387859386`](https://www.facebook.com/groups/322453387859386/) | Bản sao kho YC2 đã kiểm định cùng lịch sử chờ xác minh | Mục tiêu hiện tại là 200.000 bài sạch của A |
| B · [`1419233735117325`](https://www.facebook.com/groups/1419233735117325/) | Kho riêng. Nếu trống, bắt đầu từ bảng tin và từ khóa do người dùng cung cấp | Báo cáo riêng, mục tiêu cấu hình độc lập |

Chỉ chạy hai nhóm khi có hai ID số khác nhau và tài khoản có quyền truy cập cả hai. Mặc định báo cáo tiến độ cá nhân theo nhóm A. Nếu giảng viên cho phép cộng hai nhóm, xuất thêm thống kê tổng theo ID bài duy nhất. Luôn giữ số liệu gốc của từng nhóm.

Chỉ số chính là **số bài sạch duy nhất tăng thêm mỗi giờ**. Phân biệt bài mới ngoài kho cũ với bài cũ vừa xác minh ảnh. Hai nhóm có thể tăng tổng số bài thu được nhưng cùng chia sẻ hạn mức phiên Facebook. Đo cả tốc độ riêng của A trước khi quyết định chạy dài.

## 2. Kiến trúc đề xuất

```text
projectCK/yc2duo/
├── README.md
├── groups.toml               # ID, mục tiêu và chế độ từng nhóm
├── duo.py                    # Lệnh chạy, kiểm kê và xuất dữ liệu
├── core/
│   ├── scheduler.py          # Chia việc và áp dụng thời gian nghỉ chung
│   ├── worker.py             # Cùng một mã chạy với cấu hình A hoặc B
│   └── storage.py            # Ghi bài, checkpoint, kiểm định và xuất
├── tests/
└── .runs/
    ├── legacy_raw/<group_id>/    # Bản sao kho cũ, chỉ đọc
    ├── new_crawl/
    │   ├── session/              # Khóa điều phối và thời điểm được thử lại
    │   └── <group_id>/           # SQLite, hàng chờ, checkpoint và log riêng
    └── final_valid/<group_id>/   # clean.jsonl, báo cáo và các bản xuất Drive
```

Mỗi `<group_id>` đại diện cho một thư mục mang ID thật. Dùng một đường dẫn phiên đăng nhập được cấu hình trên máy. Không đưa cookie, dữ liệu bài hoặc ảnh chẩn đoán lên GitHub.

### Cấu hình dự kiến cho lần thử đầu

```toml
[groups.A]
id = "322453387859386"
target = 200000

[groups.B]
id = "1419233735117325"
```

Lượt thử dùng giới hạn 10 bài tăng thêm mỗi nhóm. Nếu chưa đặt đích dài hạn của B, lệnh chạy dài yêu cầu khai báo đích B hoặc chọn chỉ chạy A. Luôn gắn dữ liệu với ID thật để tránh nhập nhầm khi đổi thứ tự nhóm.

### Phân công khi chạy

- **Bộ điều phối** đọc cấu hình, khóa phiên, kiểm tra quyền truy cập, mở tối đa hai tác vụ mạng cùng lúc và hiển thị tiến độ. Lưu hạn chờ chung qua lần khởi động lại.
- **Worker A và B** chạy đồng thời trong hai tiến trình độc lập, mỗi nhóm một ngữ cảnh Chromium và tối đa một tác vụ mạng tại một thời điểm. Mỗi worker nhận việc từ hàng chờ riêng. Khi một nhóm hết việc, nhóm kia tiếp tục với mức tải cũ.
- **Trong mỗi nhóm**, luân phiên tìm bài mới và kiểm tra URL cũ tại ranh giới checkpoint. Thử ban đầu ba lượt tìm kiếm cho một lượt kiểm tra URL. Đây là tỷ lệ thử nghiệm, sau đó điều chỉnh theo số bài sạch thu được mỗi phút. Nếu thiếu một loại việc, dùng loại còn lại. Mỗi lượt có giới hạn thời gian và lưu tiến độ trước khi nhường chỗ.
- **Lập kế hoạch và ghi dữ liệu** chạy cục bộ. Mỗi nhóm có một tiến trình ghi duy nhất. Bộ điều phối đọc thống kê và yêu cầu xuất tại mốc đã ghi thành công.

## 3. Phần cần tách khỏi YC2 hiện tại

| Mã hiện tại | Việc cần làm |
|---|---|
| [crawl_keywords.py](../yc2/code/crawl_keywords.py), [merge_runs.py](../yc2/code/merge_runs.py), [verify_legacy.py](../yc2/code/verify_legacy.py) | Truyền cấu hình nhóm vào từng hàm tìm kiếm, kiểm tra URL, xác minh và xuất. Loại phụ thuộc vào ID cố định hoặc biến toàn cục dùng chung giữa A và B. |
| [run_workers.py](../yc2/code/run_workers.py), [recover_legacy.py](../yc2/code/recover_legacy.py) | Đổi đơn vị phân công từ tìm kiếm và kiểm URL sang từng nhóm. Cho phép B chạy khi chưa có kho cũ. Tách trạng thái hết việc của nhóm khỏi trạng thái tạm dừng cả phiên. |
| [yc2_filter.py](../yc2/code/core/yc2_filter.py), [yc2_progress.py](../yc2/code/core/yc2_progress.py) | Dùng lại bộ lọc và hàm chuẩn hóa ID đã kiểm thử. Tách phần phụ thuộc đường dẫn khỏi quy tắc xử lý dữ liệu. Giữ nguyên cách chạy V1 và kiểm thử hồi quy trước khi dùng chung. |
| [layout.py](../yc2/code/core/layout.py) | Cho V2 tự quản lý thư mục theo ID. Không chạy lệnh chuyển thư mục của V1 trên kho V2. |

## 4. Luồng xử lý và điều kiện nhận bài

1. Nhận một bài từ bảng tin, truy vấn từ khóa theo năm hoặc URL cũ. Kiểm tra ID nhóm trên URL và nguồn bài, chuẩn hóa ID Facebook dạng số và GraphQL về cùng một dạng.
2. Xác nhận tác giả, ngày hợp lệ `YYYY/MM/DD`, caption có ít nhất 4 chữ Hán và vượt qua 5 mẫu loại trừ hiện hành. Phải có bằng chứng ảnh đính kèm chính bài. Loại avatar, video, ảnh xem trước liên kết và ảnh bình luận. Giữ quy tắc của V1 về Photo ID hoặc ảnh CDN hợp lệ rộng trên 400 px khi thiếu ID.
3. Với URL cũ, kiểm tra đúng bài và đối chiếu caption. Nếu caption đã đổi hoặc chưa đủ bằng chứng ảnh, ghi lý do để duyệt lại. Bài thiếu điều kiện chưa được tính vào `complete_posts`.
4. Lưu bài vào SQLite với khóa duy nhất `(group_id, post_id_chuẩn)`. Việc tìm kiếm và kiểm tra URL cùng gặp một bài chỉ tăng bộ đếm một lần. Hai bài khác ID nhưng trùng caption vẫn được giữ.
5. Trong cùng giao dịch, lưu các bài đã nhận, kết quả kiểm tra và checkpoint của trang. Chỉ xác nhận hoàn thành một cặp từ khóa–năm khi đã có tín hiệu hết trang. Sau sự cố, đọc mốc gần nhất và cho phép đọc lại trang chưa ghi xong.
6. Xuất JSONL theo đúng năm trường `post_id, url, caption, date, author`. ID nhóm và nguồn phát hiện nằm trong cơ sở dữ liệu nội bộ. Kiểm định tệp tạm trước khi thay bản sạch.

## 5. Tối ưu và phục hồi

- Lập chỉ mục từ khóa riêng theo nhóm. Ưu tiên cặp từ khóa–năm có nhiều bài đủ điều kiện chưa xác minh. Giảm điểm các cặp có nhiều ID trùng với các lô gần nhất. Dành lượt khám phá cho năm ít dữ liệu và nhóm chưa có lịch sử. Dự đoán độ phủ chỉ dùng để xếp hạng.
- Đợi tín hiệu trang tải xong trong giới hạn thời gian. Tôn trọng thời gian nghỉ của dịch vụ. Khi bị giới hạn phiên, lưu tiến độ và dừng cả hai nhóm đến hạn. Khi cần đăng nhập hoặc xác minh tài khoản, dừng và chờ người dùng xử lý.
- Nếu chỉ một URL lỗi, hoãn URL đó. Nếu tài khoản mất quyền vào riêng nhóm B, tạm dừng B và giữ A chạy khi phiên vẫn hợp lệ. Nếu chưa xác định được phạm vi lỗi truy cập, tạm dừng cả hai để kiểm tra.
- Khi một worker gặp sự cố cục bộ, ghi nhận lỗi và cho phép khởi động lại có giới hạn từ checkpoint. Nếu ổ đĩa đầy, dừng ghi và giữ bản hợp lệ gần nhất. Ctrl+C ngừng nhận việc, chốt các giao dịch và xuất báo cáo.
- Cập nhật tiến độ từ dữ liệu đã ghi mỗi 10 giây. Chỉ xuất lại nhóm có thay đổi theo chu kỳ, lúc dừng hoặc khi người dùng yêu cầu. Hiển thị số bài mới, bài cũ xác minh thành công, bài trùng, lý do loại, bài sạch/giờ và thời gian tạm dừng của từng nhóm.

## 6. Chuyển tiếp và xuất Drive

Khi V1 đã hoàn thành lần gộp cuối, nhập bản sao kho thô, bản sạch và các checkpoint hợp lệ của A. Kiểm tra nhóm trên từng dòng, đối chiếu tập ID và số lượng với nguồn. Giữ các việc chưa xác nhận hết trang ở trạng thái chờ. Nếu định dạng checkpoint không tương thích, giữ bản gốc và đưa việc về hàng chờ để đọc lại. Giữ thời hạn nghỉ còn hiệu lực. Dừng V1 khi chạy V2 bằng cùng phiên. Nếu cần quay lại V1, dừng V2, giữ riêng các bài đã thu thêm và đối chiếu trước khi nhập lại.

Mốc đối chiếu từ log gần nhất của nhóm A là 48.263 bài cũ, 12.034 bài sạch và 36.648 bài cũ chưa vào bản sạch. Khi nhập thật phải lấy số hiện tại từ máy. Chạy nhập lại không làm tăng số bài. Nhóm B khởi tạo độc lập.

Mỗi lần xuất tạo thư mục riêng theo nhóm và thời điểm. Hai tệp trong một lần xuất dùng chung một mốc dữ liệu.

- `merged_posts_clean.jsonl` gồm tất cả bài đạt chuẩn của nhóm.
- `merged_posts_notclean.jsonl` gồm những bài trong kho cũ của chính nhóm đó chưa có trong bản sạch, kể cả bài bị loại. Tệp này có thể rỗng nếu nhóm chưa có kho cũ.

## 7. Thứ tự triển khai và kiểm thử

| Giai đoạn | Điều kiện chuyển bước |
|---|---|
| 1. Cấu hình và lọc | Hai nhóm dùng chung quy tắc. Thử ID dạng số và GraphQL, URL sai nhóm, thiếu ảnh, thiếu ngày, tác giả rỗng và cả 5 mẫu loại trừ. Bộ kiểm thử V1 vẫn đạt. |
| 2. Kho và nhập dữ liệu | Nhập hai lần cho cùng tập ID. Bắt lỗi tệp hỏng, ngắt ghi giữa trang, thử trùng ID giữa hai nhóm. Hai bản xuất cùng nhóm không giao nhau và hợp của chúng bằng kho cũ cộng các bài mới đạt chuẩn. |
| 3. Chạy song song ngoại tuyến | Dùng dữ liệu mô phỏng, chứng minh hai tác vụ mạng có thời gian chạy chồng nhau. Dừng đột ngột B rồi khôi phục, A không mất tiến độ. Giả lập giới hạn chung và xác nhận cả hai dừng kể cả sau khi mở lại. |
| 4. Thử thật | Thử tối đa 10 bài sạch tăng thêm mỗi nhóm, kiểm tra thủ công cả 20 URL và ảnh. Dùng lệnh tiếp tục với cùng đích, xác nhận không tăng do trùng. |
| 5. Đánh giá tốc độ | So sánh chạy riêng A với chạy A+B cùng thời lượng trên dữ liệu tương đương. Đo riêng bài sạch/giờ của A, của B, tổng ID duy nhất, tỷ lệ trùng và phút chờ. Chỉ tăng quy mô sau khi xác nhận chất lượng và lợi ích. |

### Giao diện dòng lệnh dự kiến

```powershell
python .\duo.py plan
python .\duo.py import-v1 --group A
python .\duo.py run --new-per-group 10 --show
python .\duo.py status
python .\duo.py resume
python .\duo.py export --group A
python .\duo.py export --group B
```

Lượt thử lưu đích bằng số bài sạch lúc bắt đầu cộng 10 cho từng nhóm. `resume` dùng lại đích đã lưu. Chế độ chạy dài dùng mục tiêu cấu hình riêng từng nhóm.
