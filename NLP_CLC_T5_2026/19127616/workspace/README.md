# CV16 — hướng dẫn thư mục làm việc

Thư mục `19127616` chỉ có hai thư mục: `workspace` để xử lý dữ liệu và `submission` để chuẩn bị bài nộp. Không tạo ZIP tự động.

## Mở gì trước?

- Đối chiếu đang làm: [Text_theo_trang](Text_theo_trang). Mở `ra_anh.html` để xem ảnh và text; tiến độ mới nhất nằm trong `current_batch.json` và `status.json`. HTML là bản xem được tạo theo đợt, có thể chậm hơn text làm việc.
- Sửa đổi có bằng chứng: [Ra_soat_submission_20261129](Ra_soat_submission_20261129). `decisions.json` là nhật ký quyết định; `decision_history.json` giữ lịch sử thay thế.
- Dữ liệu tổng hợp đang xử lý: [Cai_tien_quy_trinh](Cai_tien_quy_trinh), đặc biệt `candidates.json`.
- Bài nộp: `../submission/CV16_19127616`. Các sửa đổi Cap3 mới nhất chưa đồng bộ hết vào bài nộp. Không coi thư mục này là bản đã hoàn tất thẩm định.

## Cấu trúc

| Thư mục | Nội dung |
|---|---|
| `00_Dau_vao/PDF` | PDF gốc Cap1, Cap2 và Cap3; giữ nguyên nội dung |
| `00_Dau_vao/Huong_dan_va_tools` | Hướng dẫn DOCX/PDF và gói công cụ được cung cấp |
| `Cap_01`, `Cap_02`, `Cap_03` | Quy trình từng cặp: `01_OCR` → `02_Doi_chieu` → `03_Ra_loi`; các thư mục bổ sung giữ kết quả thử nghiệm, OCR và ảnh chứng cứ |
| `Text_theo_trang` | Text thô, text đối chiếu từng trang, bảng tiến độ và màn hình xem ảnh |
| `Ra_soat_submission_20261129` | Code đối chiếu, nhật ký sửa, phiên âm đọc trực tiếp và bằng chứng ảnh |
| `Cai_tien_quy_trinh` | Dữ liệu tổng hợp, tách câu, kiểm tra và xuất Excel làm việc |
| `Nop_bai_tool` | Code tạo báo cáo, xuất Excel và kiểm tra bộ bài nộp |
| `Tai_lieu_moi`, `Tham_khao_CV10_CV13` | Công cụ và bài tham khảo; không phải sản phẩm nộp |
| `99_Luu_tru` | Bộ nộp cũ, bản sao, đầu ra cũ và script/ghi chú lịch sử; không dùng làm bản hiện hành |
| `.venv`, `.venv_gpu`, `.gpu_cap02`, `.python`, `.deps`, `.cache` | Môi trường và tài nguyên thực thi. Giữ nguyên vị trí để tiếp tục chạy |

## Lệnh hiện hành

Mở PowerShell tại `workspace`, dùng môi trường đã có:

```powershell
& .\.venv\Scripts\python.exe -X utf8 .\Text_theo_trang\kiem_tra.py
```

Khi đã hoàn thành đợt đối chiếu, đồng bộ bài nộp bằng:

```powershell
& .\.venv\Scripts\python.exe -X utf8 .\Nop_bai_tool\sync_submission.py
```

Lệnh đồng bộ cập nhật dữ liệu, Excel và báo cáo; sau đó vẫn phải xem bố cục đầu ra và đánh giá nội dung. Không tạo ZIP. `dong_goi_nop.py` là thành phần hỗ trợ của quy trình này.

## Lưu ý khi dọn dữ liệu

Không xóa ảnh nguồn/cột chữ, metadata và lịch sử sửa: nhật ký tham chiếu chúng để truy vết và kiểm tra. Không chạy lại các script chép tay một lần để ghi đè tiến độ. Các script cũ trong `99_Luu_tru` chỉ dùng tham khảo, có thể chứa đường dẫn theo cấu trúc trước đây.

Việc sắp xếp thư mục không làm thay đổi kết luận chất lượng: Cap3 vẫn đang đối chiếu. `sap_xep_manifest.json` ghi lại lần di chuyển đầu; `99_Luu_tru/Script_va_ghi_chu_cu` chứa các script và README cũ được gom ở bước sau.
