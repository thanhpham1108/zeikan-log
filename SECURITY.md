# Bảo vệ dữ liệu ZEIKAN

## Nội dung được chia sẻ

- Đường dẫn trình diễn là [trang giới thiệu](https://zeikan-preview.pages.dev/). Phần công khai gồm nội dung giới thiệu, ảnh, video và tệp giả lập.
- Chỉ xuất bản thư mục `frontend/dist/` sau khi dựng. Mọi thứ đưa vào `frontend/public/`, mã JavaScript, biến Vite dùng phía trình duyệt và các yêu cầu mạng đều có thể được người truy cập xem.
- Chỉ dùng dữ liệu giả khi quay video hoặc chụp màn hình. Không quay bước nhập thông tin tài khoản. Kiểm tra cả tên tệp, thanh bên, lịch sử hội thoại và siêu dữ liệu.

## Nội dung cần giữ riêng

- Duy trì quyền truy cập riêng tư cho kho mã, lịch sử Git, quy tắc nghiệp vụ, tài liệu phân tích đối thủ và cấu hình vận hành. Chỉ cấp quyền cho người cần làm việc với dự án.
- Giữ tệp đăng nhập, thông tin kết nối, mã truy cập, khóa riêng, cấu hình máy và bản sao lưu ngoài Git. Kết nối máy mới qua kênh riêng của nhóm.
- Giữ bộ hồ sơ thật, tệp đính kèm, bản quét, kết quả OCR, dữ liệu trích xuất và bản gốc chưa ẩn thông tin ngoài kho mã. Dùng bản đã ẩn dữ liệu và tệp tổng hợp trong ví dụ.
- Swagger và OpenAPI tương tác chỉ phục vụ trên máy phát triển. Kiểm tra quyền truy cập ở máy chủ cho mọi thao tác nghiệp vụ.

## Trước khi đẩy mã

1. Kiểm tra nhánh, địa chỉ remote, các tệp đã đưa vào commit và lịch sử sẽ đẩy. Chỉ đẩy nhánh phát hành đã loại dữ liệu gốc. Nhánh nghiên cứu cục bộ có thể chứa dữ liệu trong commit cũ.
2. Rà lại các tệp nhị phân và thư mục xuất bản. Kiểm tra cả những tệp đã được Git theo dõi trước khi bổ sung quy tắc bỏ qua.
3. Xác nhận kho đích vẫn ở chế độ riêng tư. Cấu hình trong `.gitignore` chỉ giúp ngăn thêm tệp mới, không xóa dữ liệu trong lịch sử.

## Báo cáo sự cố

Báo riêng cho chủ kho hoặc quản trị viên dự án. Cung cấp đường dẫn, thời điểm, phiên bản và các bước tái hiện với dữ liệu giả. Tránh đăng bí mật, nhật ký gốc hay tài liệu khách hàng vào issue, pull request hoặc kênh công khai.

Nếu phát hiện thông tin xác thực đã lộ, thu hồi hoặc thay thế thông tin đó tại dịch vụ cấp phát và rà soát nhật ký truy cập. Khoanh vùng các bản công khai, bản dựng, lịch sử Git và bản sao đã chia sẻ. Phối hợp với chủ kho trước khi thay đổi lịch sử.
