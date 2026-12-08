# YC1 · Duyệt nhãn ảnh

App dùng Qwen để phát hiện các vùng chữ Hán–Nôm. Caption đã chuẩn hóa được ghi vào `label` sau khi người duyệt chọn **Khớp ảnh**. Khi caption rỗng hoặc không liên quan, bản ghi để trống `label` và giữ trạng thái cần nhãn thay thế.

## Cấu hình khóa dùng chung

Quản trị viên lưu khóa trong **Settings → Secrets** của app trên Streamlit Community Cloud. Mặc định app dùng model `qwen3-vl-plus` qua DashScope quốc tế (Singapore):

```toml
DASHSCOPE_INTL_API_KEY = "khóa DashScope quốc tế"
```

Khách mở app và bấm **Bắt đầu** để dùng khóa chung. App gửi ảnh đến API đã cấu hình, xử lý caption tại máy chủ và lưu tên model thực tế trong `box_model`.

| `YC1_QWEN_PROVIDER` | Model mặc định | Tên khóa trong Secrets |
|---|---|---|
| `dashscope_intl` (mặc định) | `qwen3-vl-plus` | `DASHSCOPE_INTL_API_KEY` |
| `token_plan` | `qwen3.8-flash` | `DASHSCOPE_TOKEN_PLAN_KEY` |
| `dashscope_cn` | `qwen3-vl-plus` | `DASHSCOPE_API_KEY` |
| `fit` | `Qwen3.6-27B-CTX-256K` | `FIT_API_KEY` |

Có thể đặt `YC1_QWEN_MODEL` để chọn model khác. Với `YC1_QWEN_PROVIDER = "custom"`, đặt `QWEN_CUSTOM_BASE_URL`, `QWEN_CUSTOM_MODEL` và `QWEN_CUSTOM_API_KEY`. Endpoint phải hỗ trợ ảnh qua HTTPS tại `/chat/completions`. Khi tự chạy, dùng các biến môi trường tương ứng hoặc tệp `.streamlit/secrets.toml` cục bộ đã được bỏ qua khi commit.

## Chạy trên máy

Từ thư mục gốc của repo, cài Python 3.12 và chạy lệnh trong môi trường ảo.

```sh
python -m pip install -r projectCK/yc1/requirements.txt
python -m streamlit run projectCK/yc1/scripts/streamlit_app.py --server.port=8501
```

Mở [Streamlit trên máy](http://localhost:8501). Chọn **Mẫu minh họa** để kiểm tra luồng duyệt và tải JSONL ngay. Mẫu này dùng box chuẩn bị sẵn và xuất `verify: false`.

Để kiểm tra mẫu thật, chọn một trong 11 URL trong **Danh sách của thầy** rồi bấm **Bắt đầu**. Chọn **Chỉ lấy ảnh và caption** nếu chưa cần phát hiện box. Nếu Facebook không trả ảnh hoặc bài có nhiều ảnh, mở bài bằng tài khoản có quyền xem và tải đúng ảnh lên từ máy. Chọn **Ảnh khác** để nhập URL của bài công khai ngoài danh sách hoặc tải ảnh từ máy. Để đối chiếu ảnh gốc và ảnh có box, dùng **Hiện khung chữ**. Mục **Chữ và tọa độ từng vùng** hiển thị kết quả nhận dạng tách riêng với caption. Nút **Tải ảnh đang duyệt** lưu đúng ảnh ứng với tọa độ trong JSONL. Nếu caption có lời dẫn hoặc bình giải ngoài ảnh, chép phần chữ khớp ảnh vào ô **Đoạn caption khớp ảnh**. Sau khi nhập hoặc sửa caption, chọn một trong ba nút duyệt để cập nhật bản ghi xuất.

JSONL lưu một dòng cho mỗi ảnh được duyệt. `detected_boxes` chứa các box Qwen phát hiện theo thứ tự tọa độ pixel `[ymin, xmin, ymax, xmax]`. `ground_truth` chứa vùng chữ khớp trọn với một phần nhãn. `percentage` chỉ được tính khi đã chọn nhãn và có kết quả box.

## Tạo nhãn thay thế bằng Qwen và Gemini

Để bật nhãn thay thế, đặt thêm `GEMINI_API_KEY` trên máy chủ. Model mặc định là `gemini-flash-latest` và có thể đổi qua `GEMINI_MODEL`.

Trong **Duyệt kết quả**, nút **Đối chiếu hai kết quả OCR** xuất hiện khi caption rỗng hoặc đã chọn **Không liên quan**. App dùng kết quả Qwen đã có cho ảnh đang duyệt và gọi Gemini. Nếu ảnh chưa chạy Qwen, nút này gọi cả hai API. Mỗi đề xuất chỉ gồm vùng có cùng chữ sau chuẩn hóa và có độ chồng lấp box (IoU) từ 0,5.

Hãy kiểm tra ảnh rồi chọn **Xác nhận nhãn thay thế**. Trước khi xác nhận, JSONL chứa `label_candidate` nếu có đề xuất và để trống `label`. Sau khi xác nhận, JSONL ghi `label_source: "ocr_consensus"` và các vùng được đồng thuận vào `ground_truth`. Nếu hai API chưa thống nhất, `label` vẫn trống. Có thể tạo nhãn thay thế cho từng ảnh trong cả chế độ một ảnh và chế độ danh sách.

## Xử lý danh sách bài viết

Chọn **Nhập nhiều link**. Dán link bài nhóm Facebook, tải tệp TXT mã hóa UTF-8, hoặc chọn **Thêm 11 bài của thầy**. Mỗi lượt nhận tối đa 25 bài. Link dạng `/groups/<id>/posts/<id>` hoặc `/groups/<id>/permalink/<id>` được chuẩn hóa và loại trùng trước khi chạy.

Bấm **Bắt đầu xử lý danh sách**. App gọi Qwen cho từng ảnh tải được khi máy chủ đã có cấu hình Qwen. Bảng kết quả hiển thị trạng thái, caption, nhãn và số box của từng bài. Chọn một bài để duyệt trực tiếp trên ảnh. **Tải JSONL cả lượt** xuất các bài có ảnh và trạng thái duyệt hiện tại.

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
