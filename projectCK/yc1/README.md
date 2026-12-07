# YC1 · Duyệt nhãn ảnh

App dùng Qwen Token Plan (`qwen3.8-flash`) để phát hiện các vùng chữ Hán–Nôm. Caption đã chuẩn hóa được ghi vào `label` sau khi người duyệt chọn **Khớp ảnh**. Khi caption rỗng hoặc không liên quan, bản ghi để trống `label` và giữ trạng thái cần nhãn thay thế.

## Chạy trên máy

Từ thư mục gốc của repo, cài Python 3.12 và chạy lệnh trong môi trường ảo.

```sh
python -m pip install -r projectCK/yc1/requirements.txt
python -m streamlit run projectCK/yc1/scripts/streamlit_app.py --server.port=8501
```

Mở [Streamlit trên máy](http://localhost:8501). Chọn **Mẫu minh họa** để kiểm tra luồng duyệt và tải JSONL ngay. Mẫu này dùng box chuẩn bị sẵn và xuất `verify: false`.

Để kiểm tra mẫu thật, chọn một trong 11 URL trong **Danh sách của thầy**. Nhập Qwen (Token Plan) API Key và bấm **Bắt đầu** để lấy ảnh, điền caption và phát hiện box trong một lượt. Chọn **Chỉ lấy ảnh và caption** nếu chưa cần phát hiện box. Nếu Facebook không trả ảnh hoặc bài có nhiều ảnh, mở bài bằng tài khoản có quyền xem và tải đúng ảnh lên từ máy. Chọn **Ảnh khác** để nhập URL của bài công khai ngoài danh sách hoặc tải ảnh từ máy. Để đối chiếu ảnh gốc và ảnh có box, dùng **Hiện khung chữ**. Mục **Chữ và tọa độ từng vùng** hiển thị kết quả nhận dạng tách riêng với caption. Nút **Tải ảnh đang duyệt** lưu đúng ảnh ứng với tọa độ trong JSONL. Nhập Qwen (Token Plan) API Key vào ô mật khẩu của phiên hoặc cấu hình biến môi trường `DASHSCOPE_TOKEN_PLAN_KEY` trước khi chạy app. Khi bấm **Bắt đầu**, app gửi ảnh đến Qwen. Caption được xử lý trong app. Nếu caption có lời dẫn hoặc bình giải ngoài ảnh, chép phần chữ khớp ảnh vào ô **Đoạn caption khớp ảnh**. Sau khi nhập hoặc sửa caption, chọn một trong ba nút duyệt để cập nhật bản ghi xuất.

JSONL lưu một dòng cho mỗi ảnh được duyệt. `detected_boxes` chứa các box Qwen phát hiện theo thứ tự tọa độ pixel `[ymin, xmin, ymax, xmax]`. `ground_truth` chứa vùng chữ khớp trọn với một phần nhãn. `percentage` chỉ được tính khi đã chọn nhãn và có kết quả box.

## Xử lý danh sách bài viết

Chọn **Nhập nhiều link**. Dán link bài nhóm Facebook, tải tệp TXT mã hóa UTF-8, hoặc chọn **Thêm 11 bài của thầy**. Mỗi lượt nhận tối đa 25 bài. Link dạng `/groups/<id>/posts/<id>` hoặc `/groups/<id>/permalink/<id>` được chuẩn hóa và loại trùng trước khi chạy.

Nhập Qwen (Token Plan) API Key nếu muốn phát hiện box, rồi bấm **Bắt đầu xử lý danh sách**. Bảng kết quả hiển thị trạng thái, caption, nhãn và số box của từng bài. Chọn một bài để duyệt trực tiếp trên ảnh. **Tải JSONL cả lượt** xuất các bài có ảnh và trạng thái duyệt hiện tại.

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

Đặt quyền truy cập app là public để thầy mở URL `.streamlit.app`. **Mẫu minh họa** chạy ngay sau khi mở app. Muốn phát hiện box trên ảnh thật thì nhập Qwen (Token Plan) API Key vào ô mật khẩu của phiên.
