# Hợp đồng API v1

Dùng [Swagger](https://zeikan-api.thanhpham1108-work.workers.dev/docs) để gọi trực tiếp hoặc nhập [openapi.json](openapi.json) vào công cụ phát triển. Dữ liệu ví dụ trong tài liệu này là dữ liệu giả. Các đường dẫn nghiệp vụ bên dưới có tiền tố `/api/v1`.

## Phiên đăng nhập

`POST /auth/login` nhận ba trường `workspace`, `username` và `password` theo định dạng của `.local/login.json`. Phản hồi có `access_token`, `token_type` và `expires_in`. Gửi `Authorization: Bearer <access_token>` trong các yêu cầu tiếp theo. `GET /auth/me` trả về người dùng và quyền. `POST /auth/logout` thu hồi phiên, trả 204.

- `editor` có thể lập và sửa hồ sơ của đơn vị. `viewer` có thể xem hồ sơ, tra HS và giữ hội thoại riêng. Quyết định áp mã vào dòng hàng yêu cầu `editor`.
- Truy vấn sang đơn vị khác trả 404. Hội thoại chỉ người tạo xem được. Người xem hồ sơ cùng đơn vị thấy mã đã xác nhận và lý do nghiệp vụ, không được đọc toàn bộ hội thoại của người khác.
- Đối với dữ liệu nhạy cảm, dùng HTTPS hoặc loopback. Gửi nội dung có độ dài xác định. Giới hạn mặc định là 512 KiB cho JSON. Không ghi token hoặc mật khẩu vào URL.
- `GET /health` nằm ngoài tiền tố và công khai. `GET /api/v1/ready` cần xác thực và kiểm tra các thành phần phía sau.

## Chứng từ

| Thứ tự | Yêu cầu | Kết quả cần dùng |
| --- | --- | --- |
| 1 | `POST /jobs` | Nhận `id` của hồ sơ, `draft_id` và `revision` |
| 2 | `POST /jobs/{job_id}/files` | Gửi các phần multipart cùng tên `files`. Nhận 202 và kết quả riêng cho từng tệp |
| 3 | `GET /tasks/{file_id}` | Thăm dò trạng thái. Dừng khi `READY` hoặc `FAILED` |
| 4 | `GET /jobs/{job_id}` | Liệt kê tệp, các lần xuất hiện, nguồn cha, tài liệu logic và phiên bản mới |
| 5 | `GET /documents/{document_id}/observations` | Nhận loại ban đầu, lý do, ngôn ngữ, chữ, trường và dòng hàng kèm nguồn |
| 6 | `GET /drafts/{draft_id}/mapping` | Xem các hóa đơn, các ứng viên có cùng số và các nguồn có thể điền vào nháp |
| 7 | `POST /drafts/{draft_id}/invoice` | Xác nhận đúng một hóa đơn trước khi lấy danh sách hàng |
| 8 | `GET /drafts/{draft_id}` | Nhận header, dòng, nguồn từng trường, vấn đề và `can_complete` |
| 9 | `PATCH /drafts/{draft_id}` hoặc `PATCH /drafts/{draft_id}/lines/{line_id}` | Bổ sung, sửa hoặc đặt lại trường về null và lưu lý do |
| 10 | `POST /drafts/{draft_id}/complete` | Kiểm tra lại trong giao dịch và ghi trạng thái nội bộ `COMPLETED` |

Mẫu tạo hồ sơ dùng cùng cấu trúc cho hai chiều. Đổi `direction` thành `EXPORT` khi xuất.

```json
{
  "code": "SEA-DEMO-01",
  "business": "Doanh nghiệp minh họa",
  "direction": "IMPORT",
  "procedure": "Nhập đường biển"
}
```

Dùng `Idempotency-Key` riêng cho từng lần tạo hồ sơ hoặc gửi lô tệp. Nếu mất kết nối, gửi lại cùng nội dung, cùng khóa và cùng thứ tự tệp. Máy chủ trả biên nhận cũ. Dùng khóa cũ với nội dung mới nhận 409. Khi chủ động tải cùng tệp ở một lần mới, dùng khóa mới. Bản ghi nguồn mới liên kết với cùng byte và cùng tác vụ trong hồ sơ.

Tối đa 30 tệp/lần, 20 MiB/tệp, 64 MiB cho toàn bộ multipart, 150 tệp phân biệt/hồ sơ. Một lô có thể trả cả tệp được nhận và mục `REJECTED`. Nếu tất cả bị loại, phản hồi là 422. `GET /files/{file_id}/content` trả tệp đính kèm dạng nhị phân qua xác thực. Không trả đường dẫn kho hoặc URL bucket.

`POST /tasks/{file_id}/retry` dành cho tệp `FAILED` đang dùng. `PATCH /files/{file_id}` đặt `ignored`. `PATCH /documents/{document_id}` sửa `kind` hoặc `ignored` riêng từng tài liệu. Các thao tác này nhận `expected_revision` và `reason`. Tệp và tài liệu đã loại vẫn có thể xem lại.

## Phiên bản và quyết định

Đọc phiên bản mới từ `GET /drafts/{draft_id}` hoặc `GET /jobs/{job_id}` sau khi tệp xử lý xong. Mỗi thay đổi, kể cả kết quả của worker, đều có thể tăng phiên bản. Các ví dụ sau dùng số phiên bản minh họa. Client phải lấy số mới nhất từ phản hồi thực tế.

Mẫu chọn hóa đơn giữ các bản còn lại trong danh sách chờ xem xét.

```json
{
  "expected_revision": 5,
  "document_id": "11111111-1111-4111-8111-111111111111",
  "other_invoices": "review",
  "replace_lines": false,
  "reason": "Đã đối chiếu hóa đơn với bộ chứng từ."
}
```

- `other_invoices=set_aside` tạm loại các hóa đơn khác đang dùng trong hồ sơ. Chỉ dùng sau khi người lập xác định phạm vi. Nhiều hóa đơn hợp lệ có thể tách thành nhiều hồ sơ.
- Đổi hóa đơn khi đã có dòng hàng cần `replace_lines=true`. Dòng cũ được đánh dấu ngừng dùng, quyết định HS mới thuộc về dòng mới. Trường header nhập tay vẫn được giữ và đối chiếu lại.
- Gửi lại cùng hóa đơn với `replace_lines=false` làm mới các trường header từ chứng từ. Dòng đã sửa được giữ.
- Nếu xung đột phiên bản, đọc lại bản nháp để so sánh trước khi gửi sửa đổi mới. Không tự gửi đè.

Mẫu bổ sung trường chung.

```json
{
  "expected_revision": 6,
  "reason": "Lấy theo hướng dẫn của doanh nghiệp.",
  "fields": {
    "as_of": "2026-12-19",
    "container_required": false,
    "permit_required": false,
    "origin_proof_required": false,
    "total_packages": "12",
    "package_unit": "CTN"
  }
}
```

Chỉ gửi trường đã sửa. Dùng chuỗi thập phân cho số tiền, số lượng và trọng lượng. Dùng ngày ISO `YYYY-MM-DD`. Có thể thêm dòng với `POST /drafts/{draft_id}/lines` và loại dòng với `POST /drafts/{draft_id}/lines/{line_id}/remove`. Không sửa HS qua `fields`.

## Tra HS độc lập hoặc áp mã đã biết

- Đã biết mã, gọi `GET /hs/codes/01012100` nếu muốn xem nguồn rồi xác nhận trực tiếp trên một dòng. Mã luôn là chuỗi 8 chữ số.
- Chưa biết mã, gọi `POST /hs/queries` với `{"question":"Áo thun dệt kim 100% cotton dành cho nam"}`. Phản hồi gồm `answer`, `questions`, `candidates`, `message_id` và `conversation_id`. Khi hỏi tiếp, gửi thêm `conversation_id`.
- `GET /hs/conversations` và `GET /hs/conversations/{conversation_id}/messages` hỗ trợ `offset` và `limit`. Việc tra cứu không tạo hồ sơ.
- Để áp mã, dùng `POST /drafts/{draft_id}/lines/{line_id}/hs-decisions`. Nếu chọn từ hội thoại, bổ sung `message_id` của câu trả lời thực sự chứa mã đó. Bỏ trường này khi nhập trực tiếp.

```json
{
  "expected_revision": 7,
  "code": "61091010",
  "reason": "Đã xem mô tả hàng và trang nguồn danh mục."
}
```

`GET` cùng đường dẫn trả lịch sử quyết định. Thay đổi biểu hiện hàng hóa qua mã hàng, mô tả, thuộc tính hoặc ngày khai làm phát sinh yêu cầu xác nhận lại HS.

## Vấn đề và lịch sử

`GET /rules` trả điều kiện của từng tình huống. `GET /drafts/{draft_id}/issues?blocking_only=true` danh sách vấn đề đang chặn. Nếu `resolvable=true`, gửi `expected_revision`, `fingerprint` và `reason` tới `POST /drafts/{draft_id}/issues/responses`. Dữ liệu thay đổi có thể tạo mã vấn đề mới. Mục thiếu bắt buộc cần được điền trực tiếp.

Để hoàn tất, gửi `{"expected_revision":8}` tới `POST /drafts/{draft_id}/complete`. Nếu còn thiếu, phản hồi 422 kèm `detail.code=NEEDS_REVIEW` và các vị trí. Muốn sửa sau hoàn tất, gọi `POST /drafts/{draft_id}/reopen` với phiên bản và lý do. `GET /drafts/{draft_id}/history` phân trang theo `before` và `limit`, thứ tự phiên bản giảm dần.

`GET /dashboard` tổng hợp theo chiều, trạng thái và tệp lỗi. `GET /dashboard/alerts` cho biết số vấn đề đang chặn và tối đa ba vị trí mỗi hồ sơ đang rà soát. `GET /jobs` hỗ trợ `q`, `direction`, `status`, `page` và `size`.

| HTTP | Client nên xử lý |
| --- | --- |
| 401 / 403 | Đăng nhập lại khi hết phiên hoặc báo thiếu quyền |
| 404 | Kiểm tra mã định danh và phạm vi truy cập |
| 409 | Tải lại dữ liệu, kiểm tra khóa gửi lại, phiên bản hoặc trạng thái thao tác |
| 411 / 413 | Bổ sung độ dài hoặc chia nhỏ yêu cầu |
| 422 | Hiển thị lỗi theo trường, trạng thái tiếp nhận tệp hoặc vấn đề nghiệp vụ |
| 429 / 503 | Chờ theo `Retry-After` khi có, giữ nguyên khóa gửi lại nếu thử lại thao tác hỗ trợ khóa |

Tạo lại hợp đồng từ mã bằng `.venv/bin/python scripts/export_openapi.py` và dùng tùy chọn `--check` để phát hiện sai khác.
