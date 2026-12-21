<p align="center">
  <img src="frontend/public/mark.svg" width="72" height="70" alt="" />
</p>

<h1 align="center">ZEIKAN</h1>

<p align="center"><strong>Giải pháp logistics cho doanh nghiệp xuất nhập khẩu</strong></p>

<p align="center">
  <a href="https://zeikan-preview.pages.dev/">Trang giới thiệu</a> ·
  <a href="https://zeikan-preview.pages.dev/#huong-dan">Hướng dẫn 50 giây</a> ·
  <a href="https://zeikan-preview.pages.dev/#/chung-tu">Thử tạo tờ khai</a>
</p>

ZEIKAN giúp người lập tờ khai đối chiếu hóa đơn với phiếu đóng gói, tra cứu mã HS và chuẩn bị bản nháp nhập khẩu hoặc xuất khẩu. Khi hai chứng từ ghi số lượng khác nhau, người lập có thể mở dữ liệu gốc để kiểm tra trước khi xác nhận.

> **Bản thử nghiệm** · Chỉ sử dụng tệp mẫu. Tính năng tự động tạo tờ khai bằng AI đang được nâng cấp. ZEIKAN lưu bản nháp nội bộ và chưa truyền hồ sơ tới cơ quan hải quan.

## Tìm nhanh trong dự án

**[Mở mục lục theo phase](phases/README.md)** · [Phase 1 · Database Design](phases/deliverables/) · [Phase 2 · Business Rules](phases/phase_2/deliverables/) · [Tiến độ và giới hạn](docs/project-status.md)

| Công việc | Giao diện Vue | Backend FastAPI |
| --- | --- | --- |
| Tạo hồ sơ, nhận chứng từ | [NewJob.vue](frontend/src/declarations/NewJob.vue) | [jobs.py](backend/zeikan/routes/jobs.py) · [ingest.py](backend/zeikan/ingest.py) |
| Kiểm tra bản nháp | [DraftView.vue](frontend/src/declarations/DraftView.vue) | [drafts.py](backend/zeikan/routes/drafts.py) · [rules.py](backend/zeikan/rules.py) |
| Tra mã HS và xác nhận cho từng dòng | [HSChat.vue](frontend/src/hs/HSChat.vue) · [ConfirmHS.vue](frontend/src/hs/ConfirmHS.vue) | [hscode.py](backend/zeikan/routes/hscode.py) · [Danh mục](backend/zeikan/hs/) |
| Đăng nhập | [Workspace.vue](frontend/src/Workspace.vue) | [auth.py](backend/zeikan/routes/auth.py) |

- **Trang giới thiệu** · Mở [landing/](frontend/src/landing/) để sửa nội dung, video hướng dẫn và ví dụ. [App.vue](frontend/src/App.vue) chọn giữa trang giới thiệu và không gian làm việc.
- **Xử lý file** · Từ [worker.py](backend/zeikan/worker.py), theo [reader.py](backend/zeikan/reader.py) đến [extraction/](backend/zeikan/extraction/) để tìm cách đọc chứng từ và điền trường.
- **Dữ liệu ứng dụng** · Xem [models.py](backend/zeikan/models.py) và [migrations/](backend/migrations/) cho các bảng đang chạy. Mô hình tờ khai của Phase 1 nằm trong [ERD](phases/deliverables/ERD.pdf).
- **Chạy và kiểm thử** · [scripts/](scripts/) chứa lệnh vận hành. [infra/](infra/) chứa cấu hình và mã Cloudflare. Xem [hướng dẫn cài đặt](docs/development.md).

## Trải nghiệm sản phẩm

| Bạn muốn làm gì? | Bắt đầu ở đâu? |
| --- | --- |
| Xem cách xử lý chênh lệch | [Mở hồ sơ minh họa](https://zeikan-preview.pages.dev/#chung-tu-ai) và thử thay phiếu đóng gói. |
| Tìm hiểu mã HS | [Chọn một mặt hàng mẫu](https://zeikan-preview.pages.dev/#ma-hs) và xem mô tả đi kèm. |
| Thử lập một bộ hồ sơ | [Xem hướng dẫn](https://zeikan-preview.pages.dev/#huong-dan), sau đó đăng nhập và chọn **Dùng tệp mẫu**. |

Trang giới thiệu, ví dụ và video mở tự do. Tài khoản thử nghiệm cho phép vào không gian làm việc theo quyền được cấp.

### Chứng từ

1. Chọn chiều khai báo, kiểm tra thông tin doanh nghiệp và gửi tệp mẫu.
2. Mở **Xem nguồn** để đối chiếu số hóa đơn, mặt hàng, số lượng và trị giá.
3. Chọn hóa đơn, bổ sung thông tin còn thiếu và kiểm tra mã HS từng dòng.
4. Mở **Đối soát**, xử lý các mục bắt buộc rồi hoàn tất bản nháp. Có thể mở lại hồ sơ và xem lịch sử thay đổi.

### Tra cứu mã HS

Mở **HS Code** để tra cứu trước khi tạo hồ sơ, hoặc chọn **Hỏi HS Code** ngay tại dòng hàng. Mô tả chất liệu, công dụng và đặc điểm hàng hóa. Đọc nguồn tham khảo trước khi xác nhận mã. Người lập chịu trách nhiệm về lựa chọn cuối cùng.

## Chạy trang giới thiệu trên máy

Dùng Node.js 22.13+ hoặc 24+ và npm. Chạy từ thư mục gốc của dự án.

```sh
cd frontend
npm ci
npm run dev
```

Mở địa chỉ Vite in ra trong terminal. Trang giới thiệu và video chạy độc lập. Đăng nhập, tạo hồ sơ và hội thoại HS cần máy chủ ứng dụng.

## Tài liệu cho nhóm phát triển

| Tài liệu | Nội dung |
| --- | --- |
| [Giao diện web](frontend/README.md) | Hướng dẫn sử dụng, kiểm thử trình duyệt, xuất bản và nguồn ảnh |
| [Thiết lập và vận hành](docs/development.md) | Môi trường phát triển, cách chạy API, dừng dịch vụ và cấu hình OCR |
| [Hợp đồng API](docs/api/README.md) | Luồng xử lý chứng từ, phiên đăng nhập và bản nháp |
| [Hồ sơ nghiên cứu](docs/project-status.md) | Mô hình dữ liệu, quy tắc nghiệp vụ, danh mục HS và giới hạn đã ghi nhận |
| [Bảo vệ dữ liệu](SECURITY.md) | Phạm vi công khai, dữ liệu cần giữ riêng và xử lý khi có sự cố |

Kho mã dành cho nhóm dự án. Khi giới thiệu sản phẩm, hãy chia sẻ [trang ZEIKAN](https://zeikan-preview.pages.dev/) và dùng dữ liệu minh họa.
