# Vietnam HS Codes · tài liệu nội bộ 1.0.0

**Không tải toàn thư mục lên mạng.** [Gói ứng viên](huggingface_release/README.vi.md) chỉ có dữ kiện nguồn. Chưa công bố.

## Mục tiêu và căn cứ

Danh mục Việt – Anh giúp tra cứu mã, duyệt cây, tìm kiếm nhiều ngôn ngữ, đối chiếu phiên bản và liên kết căn cứ cho từng dòng hàng. Nhãn “Loại khác” cần đọc trong nhánh cha. Bộ dữ liệu không quyết định mã pháp lý, thuế suất hay chứng từ cần nộp. Không có bảo chứng chính thức. Cùng tiền tố sáu số vẫn có thể khác dòng ở cấp quốc gia.

[Thông tư 31/2022/TT-BTC](https://congbao.chinhphu.vn/van-ban/thong-tu-so-31-2022-tt-btc-37431.htm) ngày 08/06/2022, Phụ lục I, HS 2022, AHTN 2022. Dùng từ 30/12/2022 sau [khoảng ngưng hiệu lực](https://mof.gov.vn/phap-luat-tai-chinh/van-ban-moi/mofucm260556). Ngày kết thúc trống khi chưa có căn cứ tại mốc nghiên cứu 20/12/2026. Kiểm tra lại theo ngày giao dịch. Xem [căn cứ](research/nomenclature_reference.md), [nguồn](research/source_inventory.xlsx) và [mã băm](metadata/source_manifest.json).

## Cấu trúc và cách dựng

Mỗi cấu hình chỉ có tập reference. Parquet là bản chuẩn, CSV và JSONL dùng UTF-8. hs_codes có 11.414 dòng tám số khóa theo quốc gia, phiên bản và mã. hierarchy có 16.877 nút gồm cả lá. notes có 140 vị trí khối chú giải và quy tắc, không có toàn văn. sources có 39 tệp, gồm hai tệp đối chiếu.

Đọc ô song ngữ theo thứ tự từ 18 bản DOC Công báo, lưu đoạn gốc tại data/interim. Nối bốn đoạn do ô rỗng, nhận diện tiêu đề tiếp trang, chuẩn NFC và khoảng trắng, tách gạch ngang để xác định độ sâu. Dựng cây theo phần, chương, phân chương, thứ tự và gạch đầu dòng. Nút không mã đánh thứ tự trong cha. Mô tả lá giữ các điều kiện, đường dẫn và chuỗi tìm kiếm là dữ liệu dẫn xuất. OFFICIAL cho biết tiếng Anh có trong phụ lục cùng dòng. Không dịch máy, chưa thẩm định riêng từng thuật ngữ.

21 phần, 97 vị trí chương kể cả 77 dự phòng, 33 phân chương, 2.273 nhóm không mã, 1.228 tiền tố nhóm và 5.612 tiền tố HS6. PRINTED là hàng in riêng (1.059 nhóm và 1.980 phân nhóm). TERMINAL_SCOPE, HEADING_SCOPE và UNCODED_SCOPE chỉ nút lá, nhóm bốn số hoặc nhóm không mã có cùng tập dòng bên dưới. Không chèn dòng giả. Tiền tố 480429 có hai dòng con.

Ví dụ VN:VN-TT31-2022:01012100 mang mã 0101.21.00, “Loại thuần chủng để nhân giống” và “Pure-bred breeding animals”. Đường dẫn năm nút xác định nhóm ngựa. GAZ-41004 đoạn 36 và PDF GAZ-41003 trang 4.

## Kiểm tra và giới hạn

Tập 11.414 mã trùng tập mã cột Việt PDF cùng hai bảng kiểm năm 2026. Đủ hai ngôn ngữ, đường dẫn và vị trí DOC/PDF cho mọi dòng. 16.856 cạnh có cha hợp lệ. [Chất lượng](reports/quality_report.md), [độ phủ](reports/coverage_report.xlsx), [tra cứu](reports/retrieval_readiness.md). Chưa rõ quy ước thống kê 4.084. Mã 53012100 trống đơn vị Việt, dùng kg từ cột Anh có đánh dấu. Chưa có mẫu số cho chú giải. Thuật ngữ pháp lý và từ chung ở cấp cha gây thiên lệch khi tra tên thương mại. Hai bản Hòn Gai cùng nguồn. Chưa có nhãn chuyên gia hoặc mô hình ngữ nghĩa.

## Tra cứu tại chỗ · thử nghiệm 1.1

[Báo cáo tìm kiếm](reports/retrieval_readiness.md) so cách tính BM25 trên cả đường dẫn với cách tính theo từng nút. Tám câu tiếng Việt vẫn giữ nguyên cách diễn đạt, có ghi rõ thông tin cần bổ sung và chưa gán nhãn mã đúng. Dùng danh sách ứng viên để xem lại trang nguồn. Các chỉ số tìm lại dòng có sẵn chưa đánh giá được hàng mới.

Dùng `python scripts/retrieval.py --language en 0101.21.00` để xem đường dẫn tiếng Anh và `python scripts/retrieval.py --prefix 0101 "loại khác"` để tìm trong một phạm vi. Thêm `--baseline` cho câu tra chữ không giới hạn tiền tố để xem cách xếp hạng ban đầu. Chạy không kèm câu hỏi để dựng lại báo cáo. Toàn bộ bước này chạy cục bộ, không dùng hồ sơ khách hàng.

## Quyền sử dụng và bảo trì

Chưa có dòng hàng nào được duyệt tái phân phối. Giữ nội bộ các tệp, bản dịch và đường dẫn. Chưa cấp quyền mở cho dữ liệu hay mã phần mềm. Xem [đánh giá quyền](research/redistribution_assessment.md). Trích dẫn “Vietnam HS Codes, bản nội bộ 1.0.0, VN-TT31-2022”, kèm Thông tư 31, số Công báo và trang, dẫn Thông tư 72 khi nói về hiệu lực. [Lịch sử](CHANGELOG.md) và [phiên bản](metadata/version_manifest.json) tách bản dữ liệu, nguồn, ngôn ngữ và quy trình. Mỗi lần cập nhật kiểm tra văn bản mới, dựng thư mục riêng và giữ bản cũ. Không có lịch tự chạy.
