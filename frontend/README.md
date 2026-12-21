# ZEIKAN · Giao diện web

[Trang giới thiệu](https://zeikan-preview.pages.dev/) · [Hướng dẫn và video 50 giây](https://zeikan-preview.pages.dev/#huong-dan) · [Không gian làm việc](https://zeikan-preview.pages.dev/#/chung-tu)

Trang chủ giới thiệu giải pháp logistics bằng tiếng Việt. Khách có thể xem các ảnh cảng, thử đối chiếu số lượng và xem ba ví dụ về mã HS ngay trong trình duyệt. Các ví dụ minh họa dùng dữ kiện cố định. Theo dõi lô hàng là định hướng phát triển. Trang giới thiệu hoạt động độc lập với máy chủ nghiệp vụ.

Chọn **Thử tạo tờ khai** để vào `#/chung-tu`. Thao tác này mới tải không gian làm việc và khôi phục phiên nếu có. Tạo tờ khai bằng AI đang được nâng cấp. Luồng thử với tệp mẫu và hội thoại HS riêng vẫn yêu cầu tài khoản. Sau khi đăng xuất thành công, trình duyệt trở về trang giới thiệu.

## Hướng dẫn trong giao diện

Từ trang chủ chọn **Xem hướng dẫn**. Trong không gian làm việc, nút **Hướng dẫn** mở thẻ riêng để bạn giữ nguyên hồ sơ đang sửa. Chọn một mốc trong video để phát từ bước đó.

| Thời điểm | Thao tác |
| --- | --- |
| 00:00 | Tạo hồ sơ và gửi tệp mẫu |
| 00:11 | Xem nguồn, chọn hóa đơn và bổ sung dữ liệu |
| 00:27 | Tìm mã HS, xem nguồn và xác nhận cho dòng hàng |
| 00:39 | Đối soát và hoàn tất bản nháp nội bộ |

Video không có lời thoại. Chỉ dẫn tiếng Việt được chèn trực tiếp vào hình. Mục **Dữ liệu điền thử cho hồ sơ nhập khẩu** cung cấp các giá trị còn thiếu trong tệp mẫu. Trình duyệt chỉ tải MP4 sau khi người xem chọn phát hoặc chọn một chương. Khi thay video, dùng môi trường thử tạm với dữ liệu giả, bỏ qua bước nhập mật khẩu, kiểm tra từng cảnh và cập nhật mốc thời gian trong [UserGuide.vue](src/landing/UserGuide.vue).

## Thử trong vài phút

1. Chọn **Thử tạo tờ khai**, sau đó chọn **Điền từ tệp login.json**, chọn `.local/login.json` từ thư mục dự án rồi bấm **Đăng nhập**. Trên macOS, dùng **⌘ ⇧ .** để hiện thư mục ẩn. Có thể điền ba ô bằng tay. Trình duyệt đọc tệp tại máy và gửi ba trường đến API khi đăng nhập. Giữ kín tệp này.
2. Ở **Chứng từ**, chọn nhập khẩu hoặc xuất khẩu rồi bấm **Dùng tệp mẫu** và **Tạo hồ sơ và gửi 1 tệp**. Tệp Excel minh họa có hóa đơn DEMO-2026-01 và phiếu đóng gói cho 30 áo thun. Không dùng chứng từ thật hoặc thông tin khách hàng để thử.
3. Chọn **Xem nguồn** để đối chiếu các ô và giá trị trích xuất. Nhấn **Chọn hóa đơn**, ghi lý do và xác nhận để đưa thông tin vào bản nháp. Nếu có nhiều hóa đơn, kiểm tra phiên bản trước khi quyết định. Mặc định các hóa đơn khác vẫn chờ xem xét.
4. Chọn **Đến dòng hàng và mã HS**. Có thể nhập mã 8 số đã biết hoặc chọn **Hỏi HS Code**, gửi câu hỏi, kiểm tra mô tả và nguồn rồi chọn **Áp vào dòng**. Thử mã `61091010` với dữ liệu giả. Ghi căn cứ và xác nhận. Khi thay ngày khai hay đặc điểm hàng, cần rà lại mã.
5. **Đối soát** cho biết trường còn thiếu và các chênh lệch. Bổ sung thông tin hoặc giải trình khi được phép. **Lịch sử** hiển thị các lần sửa. **Hoàn tất bản nháp** chỉ đánh dấu nội bộ sau khi giải quyết các mục chặn. Hệ thống không truyền tờ khai cho hải quan.
6. Có thể vào **HS Code** ngay từ đầu và hỏi mã hoặc mô tả hàng. Ví dụ, thử `Tra mã HS 0101.21.00`. Hội thoại dùng danh mục và logic tra cứu có sẵn trong API. Người lập quyết định áp mã sau khi xem nguồn và đối chiếu hàng thực tế.

Mỗi lần tạo hồ sơ sẽ ghi dữ liệu vào nhánh phát triển. Bộ mẫu cố ý thiếu một số trường và mã HS để thử luồng bổ sung. Tệp MSG được tải lên như một tệp chứng từ. Ứng dụng không kết nối hộp thư.

## Môi trường

- Bản build gọi [API v1](../docs/api/README.md) qua Worker và Cloudflare Tunnel. Tài liệu tương tác chỉ mở trên máy phát triển. Trình duyệt giữ token trong phiên của thẻ. Đăng xuất để thu hồi phiên.
- Máy Mac cần thức, có mạng và chạy FastAPI, worker đọc tệp, Miniflare và trình kết nối. Từ thư mục gốc dùng `.venv/bin/python scripts/serve.py status`. Nếu đã dừng, dùng `.venv/bin/python scripts/serve.py start --tunnel`. Xem [hướng dẫn máy chủ](../docs/development.md).
- Tệp gốc ở kho R2 cục bộ trong `.local`. Dữ liệu trích xuất và hội thoại lưu trên nhánh `zeikan-dev` của Neon. Chưa kích hoạt dịch vụ R2 trên cloud hay container trả phí.
- Origin được cho phép là `https://zeikan-preview.pages.dev` trong `ZEIKAN_ALLOWED_ORIGINS` của máy chủ. Dùng đúng địa chỉ này để thử. Các URL riêng theo bản deploy không được cấp quyền gọi API.

## Phát triển và kiểm tra

Cài môi trường máy chủ theo README ở thư mục gốc. Trong `frontend/` dùng Node.js 22.13+ hoặc 24+ và npm.

```sh
npm ci
npm run dev
```

Vite chạy trên loopback, chuyển tiếp `/api/v1/` đến FastAPI tại `127.0.0.1:8021`. Dữ liệu vẫn vào máy chủ đang chạy. Lệnh `npm run schema` cập nhật kiểu TypeScript từ [OpenAPI](../docs/api/openapi.json).

```sh
npm run build
npm test
```

Bộ kiểm thử cần PostgreSQL 17 cục bộ, phụ thuộc Python và Node của thư mục gốc và Google Chrome trên macOS hoặc Chromium của Playwright. Khi thiếu trình duyệt thử nghiệm, dùng `npx playwright install chromium`. Bộ kiểm thử khởi chạy PostgreSQL qua socket riêng, Miniflare, FastAPI, worker, Vite và tài khoản tạm. Các tiến trình và thư mục tạm được thu dọn sau khi chạy.

## Xuất bản

Dự án Cloudflare Pages `zeikan-preview` dùng Direct Upload với nhánh `preview`. Chỉ đưa nội dung `frontend/dist/` vừa build lên Pages, kèm tệp cấu hình `_headers`. Không đưa thư mục gốc, khóa, tệp đăng nhập hoặc dữ liệu nghiên cứu vào thư mục public. Bản thử độc lập với lịch sử Git và không tự triển khai khi commit.

## Nguồn ảnh

Ảnh được lưu trong `src/assets/` dưới dạng WebP. Các liên kết địa điểm trên trang dẫn tới nguồn gốc của ảnh.

| Tệp | Tác giả và địa điểm | Giấy phép |
|---|---|---|
| `harbor.webp` | [Nathan Cima, Cảng container quốc tế Hải Phòng](https://unsplash.com/photos/a-large-ship-in-the-water-2JNNpq4nGls) | [Unsplash](https://unsplash.com/license) |
| `customs.webp` | [James Heming, Barcelona](https://www.pexels.com/photo/aerial-photography-of-blue-and-red-cargo-containers-on-a-pier-4570835/) | [Pexels](https://www.pexels.com/license/) |
| `freight.webp` | [K, Seattle](https://www.pexels.com/photo/parked-trucks-and-cargo-containers-on-port-13766346/) | [Pexels](https://www.pexels.com/license/) |
| `cai-mep.webp` | [Huy Hoang Tran, Cái Mép](https://www.pexels.com/photo/cai-mep-international-container-terminal-at-sunset-36469801/) | [Pexels](https://www.pexels.com/license/) |
