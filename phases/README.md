# ZEIKAN · Tài liệu theo phase

[Mã nguồn ứng dụng](../README.md) · [Tiến độ và kiểm thử](../docs/project-status.md) · [Mẫu tờ khai](../docs/architecture/templates/)

## Phase 1 · Database Design

Mở [deliverables/](deliverables/) để tra mô hình đầu ra của tờ khai nhập khẩu và xuất khẩu.

| Cần tìm | Mở file |
| --- | --- |
| Định nghĩa và kiểu dữ liệu của từng trường | [Data Dictionary đã ẩn dữ liệu](deliverables/Data_Dictionary.redacted.xlsx) |
| Quan hệ giữa các thực thể | [ERD.pdf](deliverables/ERD.pdf) |
| Cột, khóa và ràng buộc | [Database_Schema.dbml](deliverables/Database_Schema.dbml) |

## Phase 2 · Business Logic

| Phần | Tài liệu | Mã nguồn |
| --- | --- | --- |
| 2 · Quy tắc nghiệp vụ | [Business Rules](phase_2/deliverables/Business_Rules.xlsx) · [Chứng từ cần có](phase_2/deliverables/Document_Requirement_Matrix.xlsx) · [Căn cứ](phase_2/deliverables/Regulatory_References.xlsx) | [Quy tắc của bản web thử nghiệm](../backend/zeikan/rules.py) |
| 2A · HS Code | [Hướng dẫn](vietnam-hs-codes/README.vi.md) · [Báo cáo chất lượng](vietnam-hs-codes/reports/quality_report.md) | [Tạo danh mục](vietnam-hs-codes/scripts/) |
| 2B · Quy định | [Báo cáo](phase_2b/deliverables/Regulatory_Report.md) · [DBML](phase_2b/deliverables/Regulatory_Schema.dbml) | [Regulatory Update Pipeline](phase_2b/deliverables/Regulatory_Update_Pipeline/) |
| 2C · Quyết định và tính toán | [Báo cáo](phase_2c/deliverables/Phase_2C_Report.md) · [Công thức](phase_2c/deliverables/Calculation_Rules.xlsx) · [Bảng quyết định](phase_2c/deliverables/Decision_Tables.xlsx) | [Decision Engine](phase_2c/deliverables/Decision_Engine/) · [Test Suite](phase_2c/deliverables/Test_Suite/) |

**Có hai file `Business_Rules.xlsx`.** Dùng [bản Phase 2](phase_2/deliverables/Business_Rules.xlsx) để tra điều kiện của một trường. Dùng [bản Phase 2C](phase_2c/deliverables/Business_Rules.xlsx) để đối chiếu quy tắc và phiên bản trong Decision Engine chạy cục bộ.

## Khi chuyển từ cấu trúc cũ

Các đường dẫn nghiên cứu cũ có thêm tiền tố `phases/`. Ví dụ, `deliverables/ERD.pdf` chuyển thành `phases/deliverables/ERD.pdf`. Giữ nguyên tên bên trong để khớp với [danh sách đầu vào đã kiểm định](phase_2c/deliverables/Decision_Engine/config/pins.json).

Nếu từng đặt `ZEIKAN_PROJECT_ROOT`, hãy trỏ biến đó tới thư mục `phases/` khi chạy [Decision Engine](phase_2c/deliverables/Decision_Engine/README.md). Chứng từ gốc và dữ liệu nghiên cứu cục bộ được giữ [ngoài Git](../SECURITY.md).
