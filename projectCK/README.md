# projectCK · Đồ án cuối kỳ

| Phần | Công việc | Hướng dẫn |
| --- | --- | --- |
| YC1 | Căn chữ Hán–Nôm từ caption vào khung trên ảnh, duyệt và xuất JSONL | [Streamlit, CLI và Docker](yc1/README.md) |
| YC2 | Thu thập bài Facebook, kiểm tra dữ liệu và tiếp tục từ checkpoint | [PowerShell, định dạng JSONL và Docker](yc2/README.md) |
| YC2 V2 | Collector một nhóm, SQLite và checkpoint nguyên tử | [Kiến trúc, cài đặt và CLI](yc2_v2/README.md) |

## Cấu trúc thư mục

```text
projectCK/
├── reference/      Tài liệu và mã mẫu của giảng viên
├── yc1/
│   ├── scripts/    Streamlit, chuẩn hóa caption và xác minh JSONL
│   ├── input/      JSONL và ảnh gốc, tạo trên máy khi cần
│   └── output/     JSONL đã xử lý, tạo khi chạy
├── yc2/
    ├── code/                Lệnh chạy Python và thư viện dùng chung trong core/
    ├── tests/               Kiểm thử checkpoint và lọc trùng
    ├── keyword/             Trích xuất và xếp hạng từ khóa
    └── .runs/
        ├── legacy_raw/      Kho thô cần xác minh
        ├── new_crawl/       Phiên cào và checkpoint
        └── final_valid/     clean.jsonl và báo cáo kiểm định
└── yc2_v2/                  Bản xây mới độc lập cho một nhóm Facebook
    ├── src/yc2_v2/          Parser, crawler, SQLite, policy và CLI
    ├── tests/               Unit, integration và browser test ngoại tuyến
    └── .runs/               Database, phiên, log và bản xuất cục bộ
```

## Tài liệu của giảng viên

- [Yêu cầu seminar và báo cáo](reference/LM-code_requirements.pdf)
- [Bảng yêu cầu đồ án](reference/Task_Prj_CK_SN13_CV-web.xlsx)
- [Danh sách 11 bài thử YC1](reference/詩情畫意筆墨結緣.txt)
- [Mã crawler tham khảo nguyên gốc](reference/code.zip). Giải nén khi cần xem mã mẫu.
