# Từ chứng từ đến bản nháp

Bộ quy tắc `sea-1` là mô hình cho hai tình huống nhập và xuất đường biển trong đề tài 01. Danh sách bắt buộc này phục vụ bản mô phỏng. Việc áp dụng cho từng loại hình thực tế cần người phụ trách nghiệp vụ xác nhận. [Hợp đồng API](../api/README.md) · [Mã quy tắc](../../backend/zeikan/rules.py) · [Kiểu dữ liệu](../../backend/zeikan/contracts.py)

## Nguồn và bản chuẩn

- Một tệp có thể sinh nhiều tài liệu. Mỗi sheet Excel được đọc riêng, PDF có thể tách thành các nhóm trang, tệp đính kèm trong MSG giữ liên kết về tệp cha.
- `documents.evidence` giữ loại nhận diện, lý do, tín hiệu nội dung, ngôn ngữ, phương pháp đọc, văn bản và các quan sát. Mỗi trường có `raw`, `value`, `locator` và `confidence`. Độ tin cậy OCR thuộc khoảng 0–1 khi có. Nguồn văn bản hoặc Excel không có điểm sẽ trả null.
- `documents.kind` là loại đang dùng sau khi người lập có thể phân loại lại. Thay đổi loại hoặc bỏ qua không ghi đè quan sát gốc. Cần xem lại các trường nháp nếu nguồn bị loại.
- `drafts` và `line_items` lưu giá trị chuẩn bằng cột có kiểu. `provenance` giữ liên kết tới tài liệu, người sửa hoặc quyết định HS. `draft_events` giữ lịch sử từng phiên bản. Mốc và vị trí minh họa có thể là `sheet:Invoice!F8` hoặc `page:2:row:8`.
- Khi chọn hóa đơn, trường có trên hóa đơn được ưu tiên trong phạm vi nó cung cấp. Với nguồn bổ sung, chỉ tự điền khi những giá trị có mặt cùng khớp sau chuẩn hóa. Mâu thuẫn được trả ra để người lập xử lý. Giá trị đã chỉnh tay được giữ. Nếu không đọc được, để trống.

## Ma trận nguồn

| Loại | Dữ liệu có thể chuyển vào header | Cách dùng khác |
| --- | --- | --- |
| `INVOICE` | `invoice_number`, `invoice_date`, `exporter`, `importer`, `country_of_origin`, `currency`, `total_amount`, `incoterm`, `payment_method`, `invoice_kind` | Tạo dòng từ hóa đơn được xác nhận. Các hóa đơn khác chờ quyết định |
| `PACKING_LIST` | `invoice_number`, `total_packages`, `gross_weight`, `net_weight`, `container_number`, `package_unit`, `weight_unit` | Ghép mã hàng hoặc mô tả khi duy nhất. So lượng, đơn vị, mô tả, xuất xứ và trọng lượng khi có đủ căn cứ |
| `BOOKING` | `booking_number`, `vessel`, `voyage`, `port_of_loading`, `port_of_discharge`, `container_number`, `etd`, `eta` | Kế hoạch vận tải và các bản cập nhật |
| `BILL_OF_LADING` | `bl_number`, `container_number`, `vessel`, `voyage`, hai cảng, `eta`, `etd`, `gross_weight`, `total_packages`, `shipper`, `consignee` | Không mặc định rằng người gửi là người bán hoặc người nhận là người mua |
| `ARRIVAL_NOTICE` | `eta`, hai cảng, `consignee`, `vessel`, `voyage`, `bl_number`, `container_number` | Đối chiếu với vận đơn |
| `EDO` | `bl_number`, `container_number`, `port_of_discharge`, `consignee`, `vessel` | Bổ sung dữ liệu giao hàng |
| `SI` | `vessel`, `voyage`, `container_number`, hai cảng, `shipper`, `consignee` | Các bản SI sửa đổi được giữ riêng |
| `VGM` và `CONTAINER_DETAIL` | Số container. VGM có thể bổ sung `shipper` và `booking_number` | `verified_gross_mass` là khối lượng có cả vỏ container, tách riêng với trọng lượng cả bì hàng hóa |
| `BOM` | Tham khảo | Các dòng vật tư giữ `product_code`, `material_code`, `consumption_norm` và khi có, tên, đơn vị, trọng lượng, hao hụt và HS của vật tư |
| `ISF`, danh mục sản phẩm, phiếu cân, chứng từ kho, tài liệu giám sát, thư và nguồn còn lại | Tham khảo | Giữ quan sát theo tài liệu. `UNKNOWN` yêu cầu phân loại hoặc loại có lý do |

Bảng trên là danh sách trường được phép nhận từ nguồn. Khả năng đọc cụ thể phụ thuộc mẫu tài liệu, ô có dữ liệu, cấu trúc bảng và chất lượng ảnh. Dòng đóng gói và dòng định mức không được cộng thêm vào trị giá hóa đơn.

## Trường của hai tình huống

Mã hồ sơ `code`, doanh nghiệp `business`, chiều `direction` và loại hình `procedure` được nhập khi tạo hồ sơ. Trường bắt buộc tại bước hoàn tất được trả bởi `GET /api/v1/rules`.

| Phạm vi | Trường |
| --- | --- |
| Cả hai chiều | `as_of`, `customs_office`, `exporter`, `exporter_address`, `exporter_country`, `importer`, `importer_address`, `importer_country` |
| Hóa đơn | `invoice_kind`, `invoice_number`, `invoice_date`, `incoterm`, `currency`, `total_amount` và một `invoice_id` đã xác nhận |
| Kho và vận chuyển | `warehouse_code`, `port_of_loading`, `vessel`, `total_packages`, `package_unit`, `gross_weight`, `weight_unit` |
| Nhập khẩu | Thêm `importer_code`, `bl_number`, `port_of_discharge`, `eta` |
| Xuất khẩu | Thêm `exporter_code`, `final_place`, `etd` |
| Theo điều kiện | Nếu có `bl_number`, cần `bill_kind`. Xác nhận ba cờ `container_required`, `permit_required`, `origin_proof_required`. Khi bật, lần lượt cần `container_number`, `permit_reference`, `origin_proof` |
| Từng dòng | Có ít nhất một dòng đang dùng. Mỗi dòng cần `description`, `quantity`, `unit`, `unit_price`, `amount`, `country_of_origin`, `hs_code` đã xác nhận |
| Trường dòng bổ sung | `item_number`, `attributes`, `quantity2` đi cặp `unit2`, `price_basis`, `gross_weight`, `net_weight` và `weight_unit` khi có trọng lượng |

Giá trị tiền và lượng dùng PostgreSQL `NUMERIC(30,10)`. Giữ nguyên mã HS 8 số bằng chuỗi. Ngày khai thay đổi, hoặc mã hàng, mô tả, đặc tính thay đổi, sẽ yêu cầu xác nhận lại HS. [Danh mục tra cứu](../../backend/zeikan/hs/README.md) là bản dữ liệu theo phiên bản. Người lập kiểm tra trang nguồn trước khi dùng.

## Khi nào phải dừng để xử lý

| Kết quả | Ví dụ | Xử lý |
| --- | --- | --- |
| `MATCH` | Cùng số hóa đơn, cùng lượng và đơn vị hoặc tổng tiền khớp | Có thể tiếp tục |
| `MISSING` | Chưa chọn hóa đơn, thiếu trường bắt buộc hoặc thiếu dòng | Nhập bổ sung, chọn chứng từ hoặc bổ sung tệp |
| `MISMATCH` | Hai nguồn khác giá trị, tổng dòng khác tổng hóa đơn, trọng lượng tịnh lớn hơn cả bì | Sửa số liệu hoặc giải trình khi API cho phép |
| `REVIEW` | Nhiều bản hóa đơn, dòng đóng gói dư hoặc ghép lặp, tệp chưa đọc được, HS chưa xác nhận | Xem lại nguồn, chọn phiên bản hoặc xác nhận có lý do |

Lượng phải dương, số kiện phải là số nguyên dương. Khi có hệ số đơn giá, so `amount` với `quantity × unit_price / price_basis`. Khi không có hệ số, dùng 1. Chênh lệch do làm tròn, giảm giá hoặc phụ phí cần giải trình khi được phép. Không tự quy đổi đơn vị. Các dòng đóng gói không xác định được quan hệ duy nhất có vị trí và nguồn để người lập rà soát.

Một giải trình chỉ áp dụng cho vấn đề có `resolvable=true`. Mã `fingerprint` gắn với hóa đơn và dữ kiện liên quan. Đổi hóa đơn sẽ làm phát sinh yêu cầu xem lại, kể cả khi hai mức chênh tiền giống hệt nhau. Quyết định cuối dựa trên các mục còn `blocking=true` khi máy chủ kiểm tra lại trong giao dịch hoàn tất.
