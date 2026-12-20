# Kiến trúc vận hành giai đoạn 1

[Giao diện thử nghiệm](https://zeikan-preview.pages.dev/) · [OpenAPI](../api/openapi.json) · [Ánh xạ và quy tắc](mapping.md) · [Vận hành](../development.md)

Bản thử nhận chứng từ, tạo bản nháp, hỗ trợ tra cứu HS và lưu quyết định của người lập. Trang giới thiệu và video dùng dữ liệu mẫu, chạy độc lập trên Cloudflare Pages. Không gian làm việc yêu cầu đăng nhập. Luồng nghiệp vụ dừng ở bản nháp nội bộ.

## Thành phần đang chạy

```mermaid
flowchart LR
    C[Client HTTPS] --> W[Cloudflare Worker zeikan-api]
    W --> V[VPC Service HTTP]
    V --> T[Cloudflare Tunnel]
    subgraph MAC[Máy Mac]
        T --> A[FastAPI và Uvicorn 8021]
        A --> S[Miniflare R2 cục bộ 18091]
        A --> H[Danh mục HS ngoại tuyến]
        A -. tín hiệu có việc .-> Q[Worker Python]
        Q --> S
        Q --> X[Trình đọc và Tesseract]
    end
    A --> P[(Neon zeikan-dev)]
    Q --> P
```

| Lớp | Thành phần | Ranh giới |
| --- | --- | --- |
| HTTPS | [Cloudflare Workers](https://developers.cloudflare.com/workers/platform/pricing/), `infra/gateway.mjs` | Chỉ chuyển tiếp API và health. Swagger và lược đồ API ở máy phát triển. Bỏ cookie, giới hạn phương thức và dung lượng. Không lưu cache phản hồi nghiệp vụ |
| Đường kết nối | [Workers VPC Service](https://developers.cloudflare.com/workers-vpc/configuration/vpc-services/) và cloudflared | Binding `API` cố định vào dịch vụ `zeikan-dev-api` trên `127.0.0.1:8021`. Không có tuyến trực tiếp tới PostgreSQL hoặc cổng kho tệp |
| HTTP | FastAPI, Pydantic, SQLAlchemy 2 | Xác thực, phân quyền theo đơn vị, kiểm tra dữ liệu, ghi giao dịch và trả hợp đồng JSON |
| Tác vụ nền | Tiến trình Python riêng, hàng đợi PostgreSQL | Đọc tệp, phân nhóm trang hoặc sheet, OCR, giữ nguồn, tạo tác vụ tệp đính kèm |
| Cơ sở dữ liệu | [Lakebase Postgres trên Neon](https://neon.com/docs/connect/connection-pooling), Alembic | Nhánh `zeikan-dev`, kết nối ứng dụng qua pool, migration trực tiếp. Cả hai dùng xác thực TLS đầy đủ và kiểm tra địa chỉ |
| Lưu byte gốc | Miniflare tại `.local/r2`, cổng riêng có token | Dùng cùng giao diện thao tác đối tượng với bộ lưu S3. Tệp được kiểm tra lại bằng kích thước và SHA-256 khi đọc |
| HS | Danh mục [AHTN 2022 và nguồn Công báo](../../backend/zeikan/hs/README.md) | Tra cứu tại máy, tối đa 6 ứng viên mỗi lượt, trả trang tài liệu tham khảo và câu hỏi bổ sung |

### Giới hạn chi phí và độ sẵn sàng

Máy chủ ứng dụng hiện có **một máy gốc**. Các kết nối Tunnel dự phòng giúp nối tới Cloudflare. Nếu máy ngủ, mất mạng hoặc dừng nhóm tiến trình, địa chỉ Worker vẫn tồn tại nhưng các lệnh cần FastAPI sẽ gián đoạn. Chưa có cân bằng tải giữa nhiều máy gốc. Không chạy container trả phí hoặc máy ảo thuê ngoài.

[Workers VPC](https://developers.cloudflare.com/workers-vpc/) đang miễn phí trong giai đoạn beta. [Hạn mức Workers Free](https://developers.cloudflare.com/workers/platform/pricing/) và [Neon Free](https://neon.com/docs/introduction/plans) áp dụng theo nhà cung cấp. Cần xem lại gói trước khi mở rộng hoặc khi beta kết thúc. Không có cơ chế tự động mua thêm tài nguyên. Chỉ kiểm tra trạng thái PostgreSQL khi xác thực hoặc có nghiệp vụ. Worker có lượt quét phục hồi tối đa một giờ một lần khi không có tác vụ hẹn sớm hơn.

Tài khoản Cloudflare hiện chưa kích hoạt [R2](https://developers.cloudflare.com/r2/get-started/). Chỉ đổi `ZEIKAN_STORAGE` từ `local-r2` sang `r2` sau quyết định riêng về chi phí, bucket riêng và di chuyển tệp. Adapter trong `storage.py` nhận `R2_ACCOUNT_ID`, `R2_BUCKET`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`. Cần sao chép dữ liệu theo đúng object key và kiểm tra digest trước khi chuyển. Thay biến môi trường không tự sao chép dữ liệu.

## Quan hệ dữ liệu

Hai bản migration [0001](../../backend/migrations/versions/0001_zeikan_core.py) và [0002](../../backend/migrations/versions/0002_sea_profiles.py) tạo 16 bảng ứng dụng. Alembic quản lý thêm bảng phiên bản. [Mô hình SQLAlchemy](../../backend/zeikan/models.py) quy định khóa và ràng buộc.

| Nhóm | Bảng | Quan hệ chính |
| --- | --- | --- |
| Quyền | `organizations`, `app_users`, `login_sessions` | Tên đăng nhập duy nhất trong đơn vị, phiên gắn người dùng, chỉ lưu digest token và thời hạn |
| Hồ sơ | `jobs`, `drafts`, `line_items` | Một mã hồ sơ trong đơn vị, một nháp mỗi hồ sơ, một hóa đơn đã chọn, nhiều dòng có vị trí và lịch sử loại |
| Tệp | `file_blobs`, `job_files`, `file_occurrences` | Byte duy nhất theo đơn vị và SHA-256. Mỗi hồ sơ xử lý một lần cho mỗi blob. Mỗi lần xuất hiện giữ tên và liên kết tệp cha |
| Bằng chứng | `documents` | Một tệp có nhiều tài liệu logic. JSONB giữ trường, dòng, phương pháp đọc, vị trí, chữ gốc và ngôn ngữ |
| Đối soát | `draft_events`, `issue_responses`, `request_receipts` | Phiên bản, người thực hiện, lý do, giải trình điều kiện cụ thể và biên nhận chống gửi lặp |
| HS | `hs_conversations`, `hs_messages`, `hs_decisions` | Hội thoại riêng. Quyết định gắn dòng hàng và người xác nhận. Mã nhập tay không cần tin nhắn |

## Trình tự xử lý

1. FastAPI tạo hồ sơ và nháp trong cùng giao dịch. Trình tải nhận nhiều tệp. Kiểm tra phần mở rộng, chữ ký, cấu trúc Office, kích thước và giới hạn giải nén diễn ra trước khi ghi nhận blob.
2. Cùng byte trong một đơn vị dùng chung đối tượng. Một tệp rời và tệp giống hệt nằm trong `.msg` có thể trỏ tới cùng tác vụ của hồ sơ, vẫn giữ cả hai nguồn. Cùng số hóa đơn nhưng khác byte được đưa ra để lựa chọn.
3. Giao dịch ghi hàng đợi rồi phát tín hiệu cục bộ. Worker nhận tác vụ bằng `FOR UPDATE SKIP LOCKED`, gắn mã lượt xử lý và hạn giữ 240 giây. Kết quả muộn của lượt đã hết quyền sẽ bị bỏ. Tác vụ lỗi tạm thời thử tối đa ba lượt. Tệp không đọc được có thể yêu cầu xử lý lại hoặc loại kèm lý do.
4. Trình đọc chạy dưới tiến trình riêng với môi trường tối thiểu, có giới hạn CPU và thời gian 155 giây. Đây là biện pháp tách tải, chưa phải môi trường cách ly hệ điều hành. Mỗi tệp có giới hạn trang, sheet, dòng, ô và văn bản. Cảnh báo được trả về khi vượt ngưỡng.
5. API lưu JSONB bằng chứng, tách biệt với các cột bản nháp. Người lập phân loại lại hoặc loại tài liệu, chọn hóa đơn, chỉnh trường, giải trình chênh lệch và xác nhận HS. API khóa hồ sơ khi ghi và so `expected_revision` để tránh ghi đè đồng thời.
6. Trạng thái hồ sơ đi từ `DRAFT` đến `PROCESSING`, `REVIEW` và `COMPLETED`. Thêm dữ liệu có thể quay về xử lý. Khi hoàn tất, thao tác sửa phải qua mở lại có lý do. Không có kết nối gửi tờ khai thực.

## Vận hành an toàn

- Xem [hướng dẫn vận hành](../development.md) để chạy, dừng và kiểm tra. Trình quản lý chờ kho tệp, API, worker và kết nối Tunnel. Không chạy hai máy chung nhánh nhưng dùng hai kho tệp riêng.
- Token máy chủ, chuỗi kết nối, mật khẩu ban đầu và dữ liệu runtime nằm ngoài Git. Mật khẩu đăng nhập lưu trong DB dưới dạng Argon2. Tài khoản khởi tạo có vai trò `editor`. Chưa có giao diện cấp tài khoản, khôi phục mật khẩu hoặc MFA.
- Khi đổi máy, dừng ghi, sao lưu riêng dữ liệu quan hệ và `.local/r2` theo cùng mốc thời gian. Giữ token và cấu hình trong kênh riêng, khôi phục rồi đối chiếu tệp theo digest. Hiện chưa có lịch sao lưu tự động hoặc diễn tập khôi phục ngoài máy.
- Khi API chậm, kiểm tra `/health` trước, sau đó `/api/v1/ready` bằng phiên hợp lệ. Xem `.local/stack.log` trên máy. Nếu URL có lỗi 503, kiểm tra `scripts/serve.py status` và kết nối mạng của Mac. Cấm đưa nhật ký hoặc chứng từ vào kho mã công khai.
- Cấu hình đúng origin của giao diện trong `ZEIKAN_ALLOWED_ORIGINS`, phân tách bằng dấu phẩy nếu có nhiều địa chỉ. Không dùng wildcard. Trang giới thiệu hoạt động ngay cả khi máy chủ API tạm dừng.
