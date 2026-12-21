# Mô hình dữ liệu và nghiên cứu nghiệp vụ

[Sản phẩm](../README.md) · [Vận hành](development.md) · [Kiến trúc](architecture/phase-1.md)

Các số liệu sau ghi nhận kết quả ở mốc nghiên cứu. Mức độ bao phủ trong tài liệu và trong ứng dụng thử nghiệm có thể khác nhau.

Kho mã cung cấp [từ điển dữ liệu](../phases/deliverables/Data_Dictionary.redacted.xlsx) và mẫu đầu ra [HTML](architecture/templates/zeikan-output-tkx-tkn.html) · [Excel](architecture/templates/zeikan-output-tkx-tkn.xlsx) · [bảng trường](architecture/templates/zeikan-truong-dau-ra.xlsx) đã ẩn dữ liệu lô hàng. Chứng từ gốc và các bộ dữ liệu nội bộ được lưu riêng.

## Mốc nghiên cứu ngày 20/12/2026

**Bản nội bộ đã chạy được với hồ sơ giả lập.** Có thể trình diễn tra cứu HS, tìm căn cứ theo ngày, kiểm tra chứng từ theo dòng hàng và đối chiếu phép tính. Chưa có liên kết pháp lý nào được phê duyệt để tự quyết định nghĩa vụ hoặc thông quan.

| Phần | Mở tài liệu | Kết quả và giới hạn |
| --- | --- | --- |
| 1 · Mô hình tờ khai | [Từ điển](../phases/deliverables/Data_Dictionary.redacted.xlsx) · [ERD](../phases/deliverables/ERD.pdf) · [DBML](../phases/deliverables/Database_Schema.dbml) | 25 bảng, 231 cột, 24 quan hệ. Gồm 183 thuộc tính nghiệp vụ và 48 trường kỹ thuật. |
| 2 · Nghiên cứu nghiệp vụ | [Quy tắc](../phases/phase_2/deliverables/Business_Rules.xlsx) · [Chứng từ](../phases/phase_2/deliverables/Document_Requirement_Matrix.xlsx) · [Căn cứ](../phases/phase_2/deliverables/Regulatory_References.xlsx) | Rà soát 183/183 thuộc tính theo cả hai chiều. Trong 561 quy tắc có 363 quy tắc được xác minh theo từng loại bằng chứng, 42 quy tắc tính và 125 yêu cầu chứng từ. Có 38 khoảng trống thiết kế và 29 vấn đề cần xác nhận, trong đó 8 vấn đề trọng yếu. |
| 2A · Danh mục HS | [Tra cứu và tái tạo](../phases/vietnam-hs-codes/README.vi.md) · [Chất lượng](../phases/vietnam-hs-codes/reports/quality_report.md) | 11.414 mã tám chữ số, 16.877 nút phân cấp Việt – Anh. Bản dữ liệu 1.0.0, danh mục VN-TT31-2022. |
| 2B · Cơ sở quy định | [Báo cáo](../phases/phase_2b/deliverables/Regulatory_Report.md) · [Lược đồ](../phases/phase_2b/deliverables/Regulatory_Schema.dbml) · [Quy trình cập nhật](../phases/phase_2b/deliverables/Regulatory_Update_Pipeline/README.md) | Bản 2026.12.20-r2 gồm 153 hồ sơ văn bản, 227 quy tắc ứng viên và 62.382 liên kết HS. Có 32.348/662.012 ô theo mã, lĩnh vực và chiều giao dịch có ứng viên. |
| 2C · Bộ máy quyết định | [Báo cáo](../phases/phase_2c/deliverables/Phase_2C_Report.md) · [Kiểm toán](../phases/phase_2c/deliverables/Pre_Implementation_Audit.xlsx) · [Quy tắc](../phases/phase_2c/deliverables/Business_Rules.xlsx) · [Phép tính](../phases/phase_2c/deliverables/Calculation_Rules.xlsx) · [Bảng quyết định](../phases/phase_2c/deliverables/Decision_Tables.xlsx) | 266 mã gồm 39 quy tắc kỹ thuật và quy trình cùng 227 ứng viên pháp lý từ 2B. Có 270 phiên bản, 20 công thức và 12 bảng với 99 tổ hợp. |

Hai tệp `Business_Rules.xlsx` có phạm vi riêng. Dùng bản trong [Phase 2](../phases/phase_2/deliverables/) để tra nghĩa của thuộc tính, điều kiện và căn cứ. Dùng bản trong [Phase 2C](../phases/phase_2c/deliverables/) để tra phiên bản mà phần mềm đánh giá. Các số đếm giữa hai bộ có thể giao nhau nên cần báo cáo riêng.

### Chạy thử và kiểm tra

1. Cài môi trường theo [hướng dẫn Decision Engine](../phases/phase_2c/deliverables/Decision_Engine/README.md). Từ thư mục `phases/phase_2c/deliverables/Decision_Engine`, chạy lệnh sau với dữ liệu giả lập có sẵn trong Git.

   ```sh
   python -m decision_engine evaluate --fixture ../Test_Suite/fixtures/repository.json --input ../Test_Suite/fixtures/case.json --summary
   ```

   Kết quả mẫu là `REQUIRES_REVIEW` và `NO_CUSTOMS_CLEARANCE`. Điều này cho phép kiểm tra luồng yêu cầu người duyệt ngay cả khi hồ sơ mẫu đủ chứng từ.

2. Để tái lập đầy đủ, khôi phục tệp gốc `phases/deliverables/Data_Dictionary.xlsx` cùng dữ liệu nội bộ dưới `phases/vietnam-hs-codes/data/`, `phases/vietnam-hs-codes/exports/` và `phases/phase_2b/deliverables/Regulatory_Dataset/`. Đối chiếu 12 tệp theo [đường dẫn và SHA-256](../phases/phase_2c/deliverables/Decision_Engine/config/pins.json). Sổ `phases/phase_2b/deliverables/Regulatory_Knowledge_Base.xlsx` cũng được giữ ngoài Git. Các tệp làm việc, nguồn thô và chứng từ gốc ở máy nghiên cứu.

3. Với đủ dữ liệu cục bộ, chạy `python -m pytest -q` ở từng thư mục [2A](../phases/vietnam-hs-codes/), [2B](../phases/phase_2b/deliverables/Regulatory_Update_Pipeline/) và [2C](../phases/phase_2c/deliverables/Decision_Engine/). Lần kiểm tra ngày 20/12 đạt 30/30, 177/177 và 379/379. Bảy ca kiểm cấu trúc HS của 2B vẫn cần `hs_codes.parquet` khi dùng bộ lọc `-m 'not snapshot'`. Khi chỉ có bản Git, có thể chạy `python -m pytest -q tests/test_calendar.py tests/test_changes.py tests/test_formats.py tests/test_publication.py` trong thư mục 2B để kiểm tra 53 ca độc lập.

4. Bảng `12_Test_Cases` của nghiên cứu Phase 2 ghi riêng 581 ca logic đã chạy và đạt, 4 ca rà soát thủ công và 10 ca chờ chuyên gia. Kết quả này đánh giá các tình huống nghiên cứu độc lập với bộ kiểm thử phần mềm của 2C.

### Trước khi dùng cho hồ sơ thực

- **B01** · Chọn nhóm hàng thí điểm, xác nhận mã, mô tả kỹ thuật, văn bản và điều khoản đúng thời kỳ. Với ắc quy kèm bình axit, cần xác nhận cách đóng gói, thành phần và nồng độ.
- **X04** · Chốt cách tách hóa đơn, cơ sở trị giá S/M, đơn vị tính và trường hợp giao thoa miễn giảm. Đối chiếu riêng khoản 3 Điều 18 với Điều 6 đã sửa tại `ISSUE-0017` của Phase 2.
- **X05** · Xác nhận nguồn biểu thuế, tỷ giá có hiệu lực và thứ tự làm tròn. Giữ bước duyệt của chuyên gia trước khi sử dụng số tiền dự tính.
