# YC1 · Duyệt nhãn ảnh

App dùng Qwen để phát hiện các vùng chữ Hán–Nôm. Caption đã chuẩn hóa được ghi vào `label` sau khi người duyệt chọn **Khớp ảnh**. Khi caption rỗng hoặc không liên quan, bản ghi để trống `label` và giữ trạng thái cần nhãn thay thế.

## Cấu hình khóa dùng chung

Quản trị viên lưu khóa Alibaba Token Plan trong **Settings → Secrets** của app trên Streamlit Community Cloud. App dùng endpoint Token Plan và mặc định gọi model `qwen3.8-max`.

```toml
DASHSCOPE_TOKEN_PLAN_KEY = "khóa Alibaba Token Plan"
```

Khách mở app và bấm **Bắt đầu** để dùng khóa chung. App xử lý caption tại máy chủ và lưu tên model thực tế trong `box_model`. Nếu tài khoản Token Plan hỗ trợ một model nhận ảnh khác, quản trị viên có thể đặt `YC1_TOKEN_PLAN_MODEL`. Khi tự chạy, có thể dùng biến môi trường tương ứng hoặc tệp `.streamlit/secrets.toml` cục bộ đã được bỏ qua khi commit.

## Chạy trên máy

Từ thư mục gốc của repo, cài Python 3.12 và chạy lệnh trong môi trường ảo.

```sh
python -m pip install -r projectCK/yc1/requirements.txt
python -m streamlit run projectCK/yc1/scripts/streamlit_app.py --server.port=8501
```

Mở [Streamlit trên máy](http://localhost:8501). Chọn **Mẫu minh họa** rồi bấm **Bắt đầu** để thử duyệt và tải JSONL. Mẫu này dùng các khung chữ có sẵn và xuất `verify: false`.

Để thử ảnh thật, dán link bài công khai trong **Link Facebook** hoặc bật **Thêm 11 bài của thầy**. Chọn **Ảnh trên máy** nếu đã tải ảnh và muốn nhập caption trực tiếp. Tắt **Chạy Qwen** nếu chỉ muốn nạp ảnh và caption. Mỗi bài hiện ngay khi xử lý xong. Khi cả lượt hoàn tất, tất cả bài có thể duyệt trực tiếp trên cùng trang.

Trong từng bài, dùng **Hiện khung chữ** để so với ảnh gốc. Khi caption có lời dẫn hoặc bình giải, nhập đoạn có trên ảnh vào **Đoạn caption khớp ảnh** rồi chọn **Khớp ảnh**. Các vùng khớp trọn đưa vào **Nhãn cuối có tọa độ** và `ground_truth`. JSONL lưu tọa độ pixel theo thứ tự `[ymin, xmin, ymax, xmax]` trên ảnh gốc.

`percentage` là số chữ Hán–Nôm từ caption thực sự đưa vào `ground_truth`, chia cho tổng số chữ Hán–Nôm của caption gốc. App hiện tỷ lệ ước tính khi đã có OCR nhưng còn chờ duyệt. Sau khi duyệt, ảnh thật có `verify: true` nếu tỷ lệ đã chốt trên 90%. Khi dùng nhãn OCR thay thế, tỷ lệ là 0% nếu caption có chữ Hán–Nôm, hoặc `null` nếu caption thiếu chữ để tính.

## Tạo nhãn thay thế bằng Qwen và Gemini

Để bật nhãn thay thế, đặt thêm `GEMINI_API_KEY` trên máy chủ. Model mặc định là `gemini-flash-latest` và có thể đổi qua `GEMINI_MODEL`.

Trong thẻ kết quả của ảnh, nút **Đối chiếu hai kết quả OCR** xuất hiện khi caption rỗng hoặc đã chọn **Không liên quan**. App dùng kết quả Qwen đã có cho ảnh đang duyệt và gọi Gemini. Nếu ảnh chưa chạy Qwen, nút này gọi cả hai API. Mỗi đề xuất chỉ gồm vùng có cùng chữ sau chuẩn hóa và có độ chồng lấp box (IoU) từ 0,5.

Hãy kiểm tra ảnh rồi chọn **Xác nhận nhãn thay thế**. Trước khi xác nhận, JSONL chứa `label_candidate` nếu có đề xuất và để trống `label`. Sau khi xác nhận, JSONL ghi `label_source: "ocr_consensus"` và các vùng được đồng thuận vào `ground_truth`. Nếu hai API chưa thống nhất, `label` vẫn trống. Có thể tạo nhãn thay thế cho từng ảnh trong cả chế độ một ảnh và chế độ danh sách.

## Xử lý danh sách bài viết

Chọn **Link Facebook**. Dán link bài nhóm Facebook, tải tệp TXT mã hóa UTF-8, hoặc chọn **Thêm 11 bài của thầy**. Mỗi lượt nhận tối đa 25 bài. Link dạng `/groups/<id>/posts/<id>` hoặc `/groups/<id>/permalink/<id>` được chuẩn hóa và loại trùng trước khi chạy.

Bấm **Bắt đầu**. Kết quả từng bài xuất hiện ngay khi xử lý xong. Bảng tổng hợp bên dưới các thẻ duyệt hiện trạng thái, caption, nhãn, số box, `percentage` và `verify`. **Tải JSONL cả lượt** xuất các bài có ảnh và trạng thái duyệt hiện tại.

## Chạy bằng Docker

Từ thư mục gốc của repo.

```sh
docker build -f projectCK/yc1/Dockerfile -t projectck-yc1 projectCK
docker run --rm -p 127.0.0.1:8501:8501 projectck-yc1
```

Để nộp, mở tunnel từ máy chạy app bằng `cloudflared tunnel --url http://localhost:8501` hoặc `ngrok http 8501`. Giữ app và tunnel chạy trong thời gian thầy test. Khi chạy container, có thể truyền cấu hình bằng `docker run --env-file <tệp-cục-bộ> …`. Giữ khóa API và cookie Facebook ngoài repo.

- [Danh sách URL của thầy](../reference/詩情畫意筆墨結緣.txt)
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
