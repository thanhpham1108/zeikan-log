# Phạm vi sử dụng và công bố · 20/12/2026

Kết luận vận hành cho bản 1.0.0, cần chuyên gia pháp lý xác nhận trước khi cấp phép. [Bảng đánh giá](license_audit.xlsx) tách truy cập, tải tự động, xử lý tại chỗ, tái phân phối, thương mại và phát hành sản phẩm dẫn xuất. INTERNAL_USE_ONLY là giới hạn do dự án áp dụng thận trọng, không phải giấy phép do tác giả cấp.

## Căn cứ và giới hạn

- [Luật Sở hữu trí tuệ, Điều 15 khoản 2–3](https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-160-2026-vbhn-lq-vpqh-470657/69077.htm) có ngoại lệ đối với các loại văn bản chính thức, bản dịch chính thức và số liệu. Cần phân biệt dữ kiện và văn bản quy phạm với cách trình bày, tuyển chọn hoặc phần do bên khác cung cấp.
- [Thông tư 02/2025/TT-VPCP, Điều 2](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2025/9/46004/58589-1-20251257-125802-2025-tt-vpcp.pdf#page=2) đặt vấn đề bản quyền Công báo điện tử. Khả năng tải miễn phí chưa đủ cơ sở đăng lại tệp và hình thức trình bày. [Công ước Berne, Điều 2(4)](https://www.wipo.int/wipolex/en/text/283698) để các nước quyết định phạm vi bảo hộ văn bản chính thức. Không suy rộng một kết luận trong nước ra toàn cầu.
- Kiểm tra [điều kiện WCO](https://www.wcoomd.org/en/copyright.aspx) đối với tái bản, khai thác cơ sở dữ liệu và [điều kiện ASEAN](https://asean.org/disclaimer/) đối với tài liệu trên trang của họ. Chưa đủ cơ sở để áp nguyên điều kiện từng website lên TT31, cũng chưa xác định quyền cấp lại toàn bộ HS/AHTN và các mô tả bằng tiếng Anh qua nền tảng quốc tế. Không đưa Explanatory Notes hoặc SEN vào gói.
- Hai bảng Excel Hòn Gai là công cụ đối soát cục bộ. Không sao chép trường thuế, chú thích hoặc nội dung biên tập vào bộ chuẩn. Các bộ mang nhãn mở của bên thứ ba chưa chứng minh quyền trên nguồn khác. Không có dịch máy, mô hình hoặc embedding. Dịch và ghép ngữ cảnh vẫn có thể phụ thuộc quyền gốc.
- [Điều khoản Hugging Face](https://huggingface.co/terms-of-service) cần người đăng có quyền cấp cho dịch vụ. Chưa đăng gì. Đã kiểm tra [cấu hình tệp](https://huggingface.co/docs/hub/main/datasets-data-files-configuration) bằng thư viện cục bộ. Không dùng mã từ xa. Phần mềm tự viết chưa chọn giấy phép và cần rà phụ thuộc trước khi phân phối phần mềm.

## Danh sách được giữ trong ứng viên

Chỉ 37 dòng nguồn chính thức. source_id là khóa tự đặt, url là liên kết tệp chính phủ công khai, published là dữ kiện ngày hoặc null, role là nhãn nghiệp vụ tự gán, sha256 là kết quả tính từ byte. Chỉ có các dữ kiện này, tài liệu tự soạn và thông tin kiểm tra gói. REDISTRIBUTION_CONFIRMED áp dụng riêng cho các trường dữ kiện theo đánh giá trên, chưa gán giấy phép mở cho toàn gói. Không có toàn văn và không chuyển quyền đối với đích liên kết.

Loại toàn bộ mã, mô tả, cây, khối chú giải, tệp DOC/PDF/XLSX, hồ sơ thuế, báo cáo nội bộ, dữ liệu khách hàng, scripts và vết xử lý. Kiểm tra sáu tệp được phép, tên miền, tập khóa và nội dung ứng viên. Tách thư mục, bộ lọc Git và .hfignore giúp giảm rủi ro. Không dựa vào chúng để bảo đảm mọi công cụ đều chặn tải. Chỉ xem xét thư mục huggingface_release riêng biệt, sau khi có phê duyệt. Không tải thư mục cha.

## Điều kiện để mở rộng

Trước khi thêm 11.414 dòng, cần kết luận bằng văn bản về phạm vi dữ liệu quốc gia, thành phần WCO/ASEAN, quyền cấp phép lại trên toàn cầu, quyền thương mại, bản dịch và yêu cầu ghi công. Nếu chỉ được công bố một số trường thì dựng phép chiếu mới, kèm kiểm thử giới hạn trường và phiên bản. Xác nhận riêng quyết định công bố và điều kiện sử dụng phần mềm. Không chạy lại lệnh tải hàng loạt khi chưa kiểm tra chính sách nguồn tại thời điểm thao tác.
