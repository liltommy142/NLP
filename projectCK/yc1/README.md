# YC1 · Duyệt nhãn ảnh

App dùng Qwen để tìm vùng chữ ở lượt đầu và đối chiếu caption Facebook. Sau khi duyệt, chữ trong các vùng chính được cắt trực tiếp từ caption. Người duyệt có thể chọn các khung lạc khoản được phép dùng chữ OCR.

## Cấu hình khóa dùng chung

Quản trị viên lưu khóa Alibaba Token Plan trong **Settings → Secrets** của app trên Streamlit Community Cloud. App dùng endpoint Token Plan và mặc định gọi model `qwen3.8-max`.

```toml
DASHSCOPE_TOKEN_PLAN_KEY = "khóa Alibaba Token Plan"
```

Khách mở app và bấm **Bắt đầu** để dùng khóa chung. App xử lý caption tại máy chủ và lưu tên model thực tế trong `box_model`. Nếu tài khoản Token Plan hỗ trợ một model nhận ảnh khác, quản trị viên có thể đặt `YC1_TOKEN_PLAN_MODEL`. Khi tự chạy, có thể dùng biến môi trường tương ứng hoặc tệp `.streamlit/secrets.toml` cục bộ đã được bỏ qua khi commit.

## Chạy trên máy

Trên PowerShell, mở thư mục YC1. Trên máy đã có `.venv` và Chromium, bỏ qua các lệnh cài đặt.

```powershell
Set-Location D:\Study\NLP\projectCK\yc1
py -3.12 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path (Get-Location) '.cache\ms-playwright'
& .\.venv\Scripts\python.exe -m playwright install chromium
```

Chạy app từ cùng thư mục.

```powershell
& .\.venv\Scripts\python.exe -m streamlit run .\scripts\streamlit_app.py --server.port=8501
```

Mở [Streamlit trên máy](http://localhost:8501). Chọn **Mẫu minh họa** rồi bấm **Bắt đầu** để thử duyệt và tải JSONL. Mẫu này dùng các khung chữ có sẵn và xuất `verify: false`.

Để thử ảnh thật, dán link bài công khai trong **Link Facebook** hoặc bật **Thêm 11 bài của thầy**. Chọn **Ảnh trên máy** nếu đã tải ảnh và muốn nhập caption trực tiếp. Tắt **Chạy Qwen** nếu chỉ muốn nạp ảnh và caption. Mỗi bài hiện ngay khi xử lý xong. Khi cả lượt hoàn tất, tất cả bài có thể duyệt trực tiếp trên cùng trang.

Trong từng bài, chọn **Khớp ảnh** sau khi đối chiếu caption với ảnh. Nếu cần, nhập đoạn khớp vào ô **Đoạn caption khớp ảnh**. Khung chính chỉ có nhãn khi căn khớp được với chữ trong caption. Dùng số trên ảnh để chọn **Khung lạc khoản** nếu cần giữ chữ Qwen nhận ra ở những vùng đó.

Nếu các chữ khớp của một khung xác định được một dòng caption đủ rõ, app đề xuất nguyên văn dòng caption cho khung, kể cả các chữ Qwen đọc khác. Các dòng như vậy có ghi **Caption đề xuất** để người duyệt kiểm tra. Similarity vẫn đo số chữ thật sự khớp khi đối chiếu. Chữ Qwen đọc nằm riêng trong mục **OCR gốc và tọa độ từng khung**.

Trong **Bản người duyệt**, sửa cột **Chữ đã duyệt** theo số khung, chọn đánh giá, rồi bấm **Lưu đánh giá** hoặc **Lưu & sang bài sau**. Để trống một ô để bỏ nhãn của khung. Các sửa đổi và ghi chú được giữ trong phiên, xuất cùng JSONL và ghi nguồn `human_review` cho phần chữ sửa tay. Bản xem trước tự động giữ nguyên để đối chiếu.

`label` ghép chữ của các vùng đã chốt trong `ground_truth`. Mỗi vùng chứa `text_source` bằng `caption` hoặc `ocr_colophon` và tọa độ pixel theo thứ tự `[ymin, xmin, ymax, xmax]` trên ảnh gốc. Xem `detected_boxes` để đối chiếu OCR thô.

`percentage` (Similarity) là số vị trí chữ Hán–Nôm trong caption đã được gắn vào khung xuất ra, chia cho tổng số chữ Hán–Nôm trong caption đã chuẩn hóa. Phần chữ khớp một phần vẫn hiện để đối chiếu. JSONL ghi số chữ khớp OCR trong `caption_characters_matched` và số chữ đã gắn khung trong `caption_characters_used`. Trên ảnh thật, `verify` là `true` khi điểm trên 90%. Đánh giá **Sai** hoặc **Cần sửa** giữ `verify: false`. Khi đối chiếu giản thể và phồn thể, app vẫn giữ chữ gốc của caption trong nhãn.

## Chạy toàn bộ phần YC1 được giao

Trong thư mục YC1, lệnh tải ảnh đọc `facebook.toml` và dùng phiên Facebook trong `cookies.json` cùng thư mục. `--continue-after-saved` tiếp tục sau dòng lớn nhất đã có ảnh. Để thử lại các dòng thiếu trong một đoạn đã tải, bỏ cờ này và giới hạn đoạn bằng `--start` và `--end`. Khi Facebook báo giới hạn truy cập, script dừng. Nếu Facebook gửi `Retry-After` hợp lệ, script lưu mốc chờ đó.

```powershell
& .\.venv\Scripts\python.exe -X utf8 .\scripts\yc1_fetch_first.py `
  .\input\valid.jsonl `
  --start 92645 --end 185291 --continue-after-saved `
  --images-dir .\output\yc1_first_photos_92645_185291
```

Khi có ảnh để gửi đến dịch vụ OCR đã cấu hình trong `.streamlit/secrets.toml` của YC1 hoặc biến môi trường, dùng lệnh sau.

Để batch dùng Model Studio, đặt `YC1_QWEN_PROVIDER = "model-studio"` và `YC1_MODEL_STUDIO_MODEL` trong `.streamlit/secrets.toml`, cùng với `DASHSCOPE_API_KEY` và `DASHSCOPE_WORKSPACE_ID` của workspace Singapore. Với Token Plan, dùng `YC1_QWEN_PROVIDER = "token-plan"` và `YC1_TOKEN_PLAN_MODEL`. Cờ `--qwen-provider` ghi đè cấu hình cho một lần chạy.

Để chạy OCR qua Ollama trên máy, đặt `YC1_QWEN_PROVIDER = "local"` và `YC1_LOCAL_QWEN_MODEL = "qwen3.5:9b"`, hoặc truyền `--qwen-provider local`. Tải model bằng `ollama pull qwen3.5:9b`. Batch kiểm tra Ollama và model tại `127.0.0.1:11434` trước khi mở checkpoint. Lượt local gửi ảnh đã lưu tới Ollama và đưa ca dưới ngưỡng vào diện duyệt.

```powershell
& .\.venv\Scripts\python.exe -X utf8 .\scripts\yc1_batch.py `
  .\input\valid.jsonl --group-id 322453387859386 --start 92645 --end 185291 `
  --output-dir .\output\yc1_run_92645_185291 --retry --local-images-only `
  --local-images .\output\yc1_first_photos_92645_185291
```

Tệp `results.jsonl` chứa các bản ghi đã xử lý cùng trạng thái ảnh và OCR. Ảnh lưu trong `images/`. Tệp `retry.jsonl` ghi các trường hợp chưa lấy được ảnh hoặc có lỗi API. Lệnh chạy tiếp dùng cùng thư mục đầu ra để đọc checkpoint. `--retry` xử lý lại các lỗi đã ghi khi có ảnh tương ứng. Ảnh đầu bổ sung thủ công cũng đặt tên theo số dòng nguồn, ví dụ `92645.jpg`.

Với `--local-images-only --interleave`, batch xen kẽ một bài lỗi cũ chưa có điểm hoặc khung với một bài mới chưa có bản ghi OCR. Khi một bên hết bài, batch xử lý tiếp bên còn lại. Dùng `--interleave` thay cho `--retry` hoặc `--retry-unscored`.

## Xác minh nhãn trong tệp JSONL

Trên Streamlit, mở tab **Xác minh JSONL**, tải tệp `.jsonl` và các ảnh tương ứng, rồi chọn **Xác minh và tạo ground_truth**. Mỗi lượt nhận tối đa 25 bản ghi. Nếu trường `image` là `/images/mau.jpg`, tải ảnh có tên `mau.jpg`. Tên tệp tải lên cần phân biệt được giữa các ảnh trong lượt. Có thể xem kết quả và tải JSONL trực tiếp từ tab này.

Để Gemini đối chiếu bổ sung trên Streamlit Community Cloud, thêm `GEMINI_API_KEY` trong **Settings → Secrets** của app. Tab xác minh dùng `gemini-2.5-flash` mặc định, hoặc model chỉ định bằng `GEMINI_MODEL`. `DASHSCOPE_TOKEN_PLAN_KEY` dùng cho Qwen ở lượt OCR đầu.

Chọn **Tạo nhãn ưu tiên caption** để giữ caption đã lọc chữ Hán–Nôm làm `label`. Nếu dữ liệu gốc lưu caption trong `label`, app dùng trường đó khi `caption` vắng mặt. Qwen dùng để đối chiếu và ghi khung vào `ground_truth`. Gemini đối chiếu bổ sung khi Qwen gặp lỗi hoặc điểm Qwen dưới 90%, nếu đã cấu hình khóa Gemini. Điểm thấp đưa bản ghi vào diện cần duyệt, vẫn giữ nhãn caption. Khi caption rỗng, không có chữ Hán–Nôm hoặc đã được xác nhận `caption_relevance: "irrelevant"`, hệ thống dùng OCR thay thế dựa trên vùng có Qwen và Gemini đồng thuận về chữ và vị trí. Ảnh hoặc bằng chứng thiếu sẽ giữ bản ghi trong hàng chờ.

Với dữ liệu lớn, dùng `--caption-first --caption-only` ở lượt đầu để chuẩn hóa caption và đánh dấu `ocr_required` cho các bản ghi cần OCR. Lượt này không gọi API và chạy được khi chưa có ảnh. Để thử OCR trên một lô có đủ ảnh, dùng `--caption-first` cùng phạm vi `--start` và `--end`. Có thể đưa các dòng `ocr_required` vào một tệp riêng rồi chạy `--caption-first` để bổ sung nhãn OCR.

Ví dụ chạy lại phần chuẩn hóa từ dòng 92645 đến 185291, tính từ 1 và gồm cả hai đầu.

```powershell
& .\.venv\Scripts\python.exe .\scripts\yc1_verify_jsonl.py .\input\valid.jsonl --caption-first --caption-only --start 92645 --end 185291 --output .\output\caption_92645_185291.jsonl
```

Mỗi dòng đầu vào cần có `label` và `image`. Đặt ảnh cạnh tệp JSONL theo đường dẫn tương đối trong `image`, ví dụ `/images/mau.jpg`. Dùng `--image-root` nếu ảnh nằm dưới thư mục khác.

Để thử local, đặt cấu hình trong `.streamlit/secrets.toml` của YC1. Nếu cùng biến đã được đặt trong môi trường, script ưu tiên giá trị ở môi trường.

```toml
DASHSCOPE_TOKEN_PLAN_KEY = "khóa Alibaba Token Plan"
GEMINI_API_KEY = "khóa Gemini"
GEMINI_MODEL = "gemini-2.5-flash"
```

`GEMINI_MODEL` là tùy chọn, mặc định là `gemini-2.5-flash`. Với lệnh xác minh bên dưới, Gemini có thể chạy khi điểm Qwen dưới 90% hoặc khi Qwen xử lý lỗi. Xem `ocr_evidence.gemini` và `ocr_errors.gemini` trong tệp xuất.

```powershell
& .\.venv\Scripts\python.exe .\scripts\yc1_verify_jsonl.py .\input\valid.jsonl --start 99999 --end 99999 --output .\output\99999_verified.jsonl
```

Nếu dòng 99999 thiếu `image`, lưu ảnh đúng bài Facebook và tạo một JSONL một dòng có `post_id`, `url`, `label` và `image` dạng `/images/ten-anh.jpg`. Đặt ảnh trong thư mục `images/` cạnh JSONL, sau đó chạy với tệp một dòng và bỏ `--start`, `--end`. Có thể tra ID bài bằng [post_url.py](scripts/post_url.py). [Bài Facebook của mẫu 99999](https://www.facebook.com/groups/322453387859386/posts/3084169121687785/)

Bỏ `--start` và `--end` để xử lý toàn bộ tệp. Mỗi lượt dùng một đường dẫn đầu ra mới. Chương trình giữ nguyên `label` đầu vào và chỉ dùng chữ Hán–Nôm khi đối chiếu. `percentage` là số chữ Hán–Nôm của nhãn đã được gắn vào các khung trong `ground_truth`, chia cho tổng số chữ Hán–Nôm trong `label`. Các vị trí trong nhãn chỉ được tính một lần. Điểm đúng 90% giữ `verify: false`.

Lượt đầu dùng `qwen3.8-max` trên Token Plan. Dùng `--qwen-model` để chọn model Qwen khác trong gói. Khi khung Qwen bao phủ dưới 90% nhãn hoặc Qwen lỗi, chương trình thử Gemini nếu có cấu hình. Điểm cuối tính từ các khung được chọn sau khi gộp. `ocr_score_source` ghi model cung cấp khung hoặc `merged` khi dùng khung từ cả hai. Lỗi từng API được ghi trong `ocr_errors`. Nếu không API nào trả kết quả, ảnh thiếu hoặc nhãn thiếu chữ Hán–Nôm, tỷ lệ là `null`.

Mỗi vùng `ground_truth` chứa chữ cắt từ `label`, tọa độ pixel `bounding_box: [ymin, xmin, ymax, xmax]` trên ảnh gốc và `ocr_sources` để đối chiếu. Chương trình ưu tiên vùng được nhiều model xác nhận rồi bổ sung các đoạn nhãn còn thiếu. Nếu chỉ một phần chữ của khung khớp, chương trình để vùng đó cho người duyệt vì kết quả OCR chưa cung cấp tọa độ riêng cho từng chữ.

## Xử lý danh sách bài viết

Chọn **Link Facebook**. Dán link bài nhóm Facebook, tải tệp TXT mã hóa UTF-8, hoặc chọn **Thêm 11 bài của thầy**. Mỗi lượt nhận tối đa 25 bài. Link dạng `/groups/<id>/posts/<id>` hoặc `/groups/<id>/permalink/<id>` được chuẩn hóa và loại trùng trước khi chạy. App mở từng bài và lấy ảnh đính kèm đầu tiên theo thứ tự của bài. Khi Facebook không cung cấp thứ tự, có thể chọn **Ảnh trên máy** để nạp ảnh đầu tiên đã mở từ bài viết.

Bấm **Bắt đầu**. Kết quả từng bài xuất hiện ngay khi xử lý xong. Bảng tổng hợp bên dưới các thẻ duyệt hiện trạng thái, caption, nhãn, số box, `percentage` và `verify`. **Tải JSONL cả lượt** xuất các bài có ảnh và trạng thái duyệt hiện tại.

## Chạy bằng Docker

Từ thư mục YC1.

```sh
docker build -t projectck-yc1 .
docker run --rm -p 127.0.0.1:8501:8501 projectck-yc1
```

Để nộp, mở tunnel từ máy chạy app bằng `cloudflared tunnel --url http://localhost:8501` hoặc `ngrok http 8501`. Giữ app và tunnel chạy trong thời gian thầy test. Khi chạy container, có thể truyền cấu hình bằng `docker run --env-file <tệp-cục-bộ> …`. Giữ khóa API và cookie Facebook ngoài repo.

- [Danh sách URL của thầy](reference/詩情畫意筆墨結緣.txt)
- [Repo Streamlit tham khảo](https://github.com/DucMinhNgo/claude-fb-streamlit)

## Triển khai trên Streamlit Community Cloud

Trong [Streamlit Community Cloud](https://share.streamlit.io/), tạo app từ GitHub với các thông số sau.

| Trường | Giá trị |
|---|---|
| Repository | `liltommy142/NLP` |
| Branch | `projectck/yc1-streamlit` |
| Main file path | `projectCK/yc1/scripts/streamlit_app.py` |
| Python | `3.12` |

Đặt quyền truy cập app là public để thầy mở URL `.streamlit.app`. **Mẫu minh họa** chạy ngay sau khi mở app. Lưu khóa dùng chung trong **Settings → Secrets** trước khi chuyển người dùng sang bản này.
