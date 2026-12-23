# projectCK · Đồ án cuối kỳ

| Phần | Công việc | Hướng dẫn |
| --- | --- | --- |
| YC1 | Căn chữ Hán–Nôm từ caption vào khung trên ảnh, duyệt và xuất JSONL | [Streamlit, CLI và Docker](yc1/README.md) |
| YC2 V2 | Kho chính, gộp dữ liệu, cào tiếp và xuất JSONL | [Lệnh gộp và kiểm kê](yc2_v2/README.md#kho-chung-yc2) |
| YC2 V1 | Tìm theo từ khóa, kiểm tra URL cũ, đăng nhập và Docker | [Công cụ V1](yc2/README.md) |
| YC2 Duo | Thu thập hai nhóm song song | [Công cụ Duo](yc2duo/README.md) |
| YC2 Duo V2 | Chạy YC2 V2 song song cho hai nhóm chính thức | [Hướng dẫn Duo V2](yc2_duo_v2/README.md) |

## Kho dữ liệu YC2

Dừng các tiến trình đang cào trước khi gộp. Trong PowerShell tại `projectCK`, chạy với môi trường và cấu hình V2 hiện có.

```powershell
Set-Location .\yc2_v2
& .\.venv\Scripts\python.exe -X utf8 -m yc2_v2 merge --both
```

Mở `yc2_v2/.runs/merged/` để lấy một bản tổng hợp cho mỗi nhóm. Kho tổng hợp gồm cả bài đang chờ kiểm tra và bài bị loại. Xem [cách xuất dữ liệu đã qua bộ lọc V2](yc2_v2/README.md#kiểm-định-và-xuất-jsonl) khi cần báo cáo tiến độ. Các thư mục dữ liệu cũ vẫn là nguồn đối chiếu.

```text
projectCK/
├── reference/         Tài liệu và mã mẫu của giảng viên
├── yc1/               Streamlit, OCR và căn chỉnh caption
├── yc2/               Công cụ V1 và dữ liệu cũ trong .runs/
├── yc2duo/            Duo và kho từng nhóm trong .runs/
└── yc2_v2/
    ├── archives/      Hai JSONL gốc đã có trên Git
    ├── src/yc2_v2/    Mã Python và CLI
    ├── tests/         Kiểm thử ngoại tuyến
    └── .runs/
        ├── crawler.sqlite3   Dữ liệu và checkpoint của nhóm đang cào
        ├── groups/           SQLite riêng của nhóm còn lại khi gộp cả hai
        ├── merged/           Tệp tổng hợp theo nhóm
        └── exports/          Các lần xuất bài đã qua bộ lọc V2
```

## Tài liệu của giảng viên

- [Yêu cầu seminar và báo cáo](reference/LM-code_requirements.pdf)
- [Bảng yêu cầu đồ án](reference/Task_Prj_CK_SN13_CV-web.xlsx)
- [Danh sách 11 bài thử YC1](yc1/reference/詩情畫意筆墨結緣.txt)
- [Mã crawler tham khảo nguyên gốc](reference/code.zip). Giải nén khi cần xem mã mẫu.
