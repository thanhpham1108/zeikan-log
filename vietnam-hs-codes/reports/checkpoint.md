# Phase 2A · 20/12/2026 · 1.0.0

- [x] Xem tài liệu Phase 1, giữ riêng thông tin khai báo. Xác định nguồn và quyền sử dụng.
- [x] Lưu 39 tệp, kiểm mã băm, tách DOC, kiểm tra PDF, đối soát hai workbook.
- [x] Dựng cây, tra ngược cha, kiểm tiếng Việt và Anh, lập chỉ mục chú giải.
- [x] Xuất ba định dạng, kiểm đọc lại, nạp PostgreSQL tách biệt.
- [x] Kiểm thử tìm kiếm và thay đổi phiên bản. Chạy sạch hai môi trường với cùng tệp gốc.
- [x] Kiểm gói dữ kiện công khai bằng datasets ngoại tuyến. Không tải lên, không kết nối Neon.

Kết quả, giới hạn và nguồn chứng cứ nằm trong [báo cáo](quality_report.md). Chỉ tiếp tục công bố khi đã kiểm tra quyền và được chủ dự án cho phép. Phase 2B cần tra cứu điều kiện từng văn bản riêng.

## Tra cứu 1.1 · đã kiểm tra

- [x] 21 truy vấn gốc, gồm 8 câu tiếng Việt, còn nguyên nội dung. Kết quả gốc của từng truy vấn và 192 hạng đối chứng tái lập được.
- [x] So 384 lượt tự truy hồi. Giữ nhãn mã chuẩn của tình huống tổng hợp ở trạng thái null. Có thông tin cần xác nhận theo cặp. Kiểm tra thứ tự từ, dấu, nhánh phế thải và trường hợp không có kết quả.
- [x] 40/40 kiểm tra dữ liệu, 30/30 pytest ở cả hai môi trường, 23/23 tệp trùng SHA-256. Không đổi các bảng chuẩn, bản xuất và gói dữ kiện nguồn. Không xuất bản.

Xem [kết quả tra cứu](retrieval_readiness.md) và [các tình huống](synthetic_queries.json).
