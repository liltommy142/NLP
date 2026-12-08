# YC1 · Duyệt nhãn ảnh

App dùng Qwen để phát hiện các vùng chữ Hán–Nôm. Caption đã chuẩn hóa được ghi vào `label` sau khi người duyệt chọn **Khớp ảnh**. Khi caption rỗng hoặc không liên quan, bản ghi để trống `label` và giữ trạng thái cần nhãn thay thế.

## Dùng API key Qwen của bạn

Trong tab **Nguồn dữ liệu**, chọn nơi cấp khóa trong **Nhà cung cấp Qwen** rồi nhập khóa vào ô mật khẩu. Nếu tài khoản dùng model khác, mở **Đổi model Qwen** và nhập Model ID hỗ trợ ảnh mà khóa có quyền gọi.

| Nhà cung cấp | Model mặc định | Biến môi trường tùy chọn |
|---|---|---|
| Alibaba Cloud · Token Plan | `qwen3.8-flash` | `DASHSCOPE_TOKEN_PLAN_KEY` |
| Alibaba Cloud · DashScope quốc tế (Singapore, trả theo lượt) | `qwen3-vl-plus` | `DASHSCOPE_INTL_API_KEY` |
| Alibaba Cloud · DashScope Trung Quốc (Bắc Kinh, trả theo lượt) | `qwen3-vl-plus` | `DASHSCOPE_API_KEY` |
| FIT HCMUS | `Qwen3.6-27B-CTX-256K` | `FIT_API_KEY` |

Khóa nhập trên giao diện chỉ dùng trong phiên và được ưu tiên hơn khóa cấu hình của nhà cung cấp đã chọn. JSONL lưu tên model thực tế trong `box_model`. Yêu cầu gửi ảnh đến API đã chọn để phát hiện box. Caption được xử lý trong app.

Khi tự triển khai với một cổng Qwen khác, đặt `QWEN_CUSTOM_BASE_URL` thành URL gốc HTTPS của API tương thích OpenAI, ví dụ `https://qwen.example.org/v1`. Cổng cần hỗ trợ ảnh dạng data URL tại `/chat/completions`. Có thể đặt `QWEN_CUSTOM_MODEL` làm model mặc định và `QWEN_CUSTOM_API_KEY` làm khóa tùy chọn. Sau đó chọn endpoint do quản trị viên cấu hình trên giao diện. Trên Streamlit Community Cloud, các biến này có thể đặt ở cấp cao nhất trong mục **Secrets** nếu app cần cấu hình dùng chung.

## Chạy trên máy

Từ thư mục gốc của repo, cài Python 3.12 và chạy lệnh trong môi trường ảo.

```sh
python -m pip install -r projectCK/yc1/requirements.txt
python -m streamlit run projectCK/yc1/scripts/streamlit_app.py --server.port=8501
```

Mở [Streamlit trên máy](http://localhost:8501). Chọn **Mẫu minh họa** để kiểm tra luồng duyệt và tải JSONL ngay. Mẫu này dùng box chuẩn bị sẵn và xuất `verify: false`.

Để kiểm tra mẫu thật, chọn một trong 11 URL trong **Danh sách của thầy**, nhập API key rồi bấm **Bắt đầu**. Chọn **Chỉ lấy ảnh và caption** nếu chưa cần phát hiện box. Nếu Facebook không trả ảnh hoặc bài có nhiều ảnh, mở bài bằng tài khoản có quyền xem và tải đúng ảnh lên từ máy. Chọn **Ảnh khác** để nhập URL của bài công khai ngoài danh sách hoặc tải ảnh từ máy. Để đối chiếu ảnh gốc và ảnh có box, dùng **Hiện khung chữ**. Mục **Chữ và tọa độ từng vùng** hiển thị kết quả nhận dạng tách riêng với caption. Nút **Tải ảnh đang duyệt** lưu đúng ảnh ứng với tọa độ trong JSONL. Nếu caption có lời dẫn hoặc bình giải ngoài ảnh, chép phần chữ khớp ảnh vào ô **Đoạn caption khớp ảnh**. Sau khi nhập hoặc sửa caption, chọn một trong ba nút duyệt để cập nhật bản ghi xuất.

JSONL lưu một dòng cho mỗi ảnh được duyệt. `detected_boxes` chứa các box Qwen phát hiện theo thứ tự tọa độ pixel `[ymin, xmin, ymax, xmax]`. `ground_truth` chứa vùng chữ khớp trọn với một phần nhãn. `percentage` chỉ được tính khi đã chọn nhãn và có kết quả box.

## Tạo nhãn thay thế bằng Qwen và Gemini

Trong **Nguồn dữ liệu**, nhập khóa ở mục **Gemini cho nhãn thay thế**. Model mặc định là `gemini-flash-latest`. Có thể đổi Model ID trên giao diện hoặc cấu hình `GEMINI_API_KEY` và `GEMINI_MODEL` khi tự triển khai.

Trong **Duyệt kết quả**, nút **Đối chiếu hai kết quả OCR** xuất hiện khi caption rỗng hoặc đã chọn **Không liên quan**. App dùng kết quả Qwen đã có cho ảnh đang duyệt và gọi Gemini. Nếu ảnh chưa chạy Qwen, nút này gọi cả hai API. Mỗi đề xuất chỉ gồm vùng có cùng chữ sau chuẩn hóa và có độ chồng lấp box (IoU) từ 0,5.

Hãy kiểm tra ảnh rồi chọn **Xác nhận nhãn thay thế**. Trước khi xác nhận, JSONL chứa `label_candidate` nếu có đề xuất và để trống `label`. Sau khi xác nhận, JSONL ghi `label_source: "ocr_consensus"` và các vùng được đồng thuận vào `ground_truth`. Nếu hai API chưa thống nhất, `label` vẫn trống. Có thể tạo nhãn thay thế cho từng ảnh trong cả chế độ một ảnh và chế độ danh sách.

## Xử lý danh sách bài viết

Chọn **Nhập nhiều link**. Dán link bài nhóm Facebook, tải tệp TXT mã hóa UTF-8, hoặc chọn **Thêm 11 bài của thầy**. Mỗi lượt nhận tối đa 25 bài. Link dạng `/groups/<id>/posts/<id>` hoặc `/groups/<id>/permalink/<id>` được chuẩn hóa và loại trùng trước khi chạy.

Chọn nhà cung cấp và nhập API key nếu muốn phát hiện box, rồi bấm **Bắt đầu xử lý danh sách**. Bảng kết quả hiển thị trạng thái, caption, nhãn và số box của từng bài. Chọn một bài để duyệt trực tiếp trên ảnh. **Tải JSONL cả lượt** xuất các bài có ảnh và trạng thái duyệt hiện tại.

## Chạy bằng Docker

Từ thư mục gốc của repo.

```sh
docker build -f projectCK/yc1/Dockerfile -t projectck-yc1 projectCK
docker run --rm -p 127.0.0.1:8501:8501 projectck-yc1
```

Để nộp, mở tunnel từ máy chạy app bằng `cloudflared tunnel --url http://localhost:8501` hoặc `ngrok http 8501`. Giữ app và tunnel chạy trong thời gian thầy test. Với app public, có thể để người kiểm thử tự nhập khóa Qwen theo phiên. Giữ khóa API và cookie Facebook ngoài repo.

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

Đặt quyền truy cập app là public để thầy mở URL `.streamlit.app`. **Mẫu minh họa** chạy ngay sau khi mở app. Để kiểm tra bằng khóa của thầy, chọn **FIT HCMUS** trong **Nhà cung cấp Qwen**, nhập khóa rồi bấm **Bắt đầu**.
