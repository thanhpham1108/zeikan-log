# Nhật ký thiết lập giai đoạn 1

Cấu hình dưới đây áp dụng cho môi trường phát triển ZEIKAN. Các URL chứa thông tin đăng nhập, token và mật khẩu được giữ ngoài tài liệu.

## Neon và MCP

| Thành phần | Thay đổi |
| --- | --- |
| Liên kết | Dùng [hướng dẫn khởi tạo](https://neon.com/get-started/prompt.md) và [skill Neon chính thức](https://neon.com/.well-known/agent-skills/neon/SKILL.md). Cài Neon CLI 9.22.2 qua npm, đăng nhập OAuth, dùng agent ID `codex` |
| Phạm vi | Tổ chức `org-quiet-shape-20995183`, [project polished-glitter-78587821](https://console.neon.tech/app/projects/polished-glitter-78587821/). Sử dụng project hiện có. Không tạo project mới |
| Nhánh | Tạo nhánh chỉ kế thừa schema `zeikan-dev` từ `production`, chọn nhánh bằng Neon CLI. ID `br-muddy-morning-biux002o`. Nhánh dev hiện không có ngày hết hạn. Không chạy migration hay ghi dữ liệu ứng dụng trên production |
| Dữ liệu | Chạy Alembic tới `0002`, tạo 16 bảng ứng dụng, bảng phiên bản, đơn vị ZEIKAN và tài khoản `manager` với quyền `editor`. Đã dọn riêng các bản ghi và tệp giả phục vụ kiểm tra HTTPS |
| Cấu hình dự án | Neon CLI tạo `neon.ts`, `@neon/config`, `@neon/env`, `package.json` và khóa npm. Cấu hình giữ Neon Auth tắt. Quy tắc 7 ngày trong `neon.ts` chỉ dành cho nhánh phụ mới tạo thông qua chính sách đó, không áp vào nhánh dev đã tồn tại |
| Agent skills | Cài `neon`, `neon-postgres`, `neon-auth`, `neon-realtime`, `neon-ai-gateway`, `neon-functions`, `neon-object-storage` dưới `.agents/skills/` và tạo `skills-lock.json`. Bảy tệp SKILL.md đã được đối chiếu với nguồn Neon. Việc cài hướng dẫn không bật các dịch vụ đó |
| MCP | Thêm `Neon` giới hạn theo project và `cloudflare` trong `.codex/config.toml`. Cả hai dùng OAuth, đã kết nối. Giữ cấu hình Codex và danh sách skill toàn cục có sẵn |
| Biến riêng | `.neon` giữ liên kết. `.env.local` chứa `DATABASE_URL`, `DATABASE_URL_UNPOOLED`, `NEON_BRANCH`, `NEON_BRANCH_ID`, `NEON_FUNCTION_HOST_SUFFIX`. `.local/settings.env` ghim nhánh và endpoint để tránh chuyển nhầm khi chạy API hoặc Alembic |

Lệnh khởi tạo đã dùng ở thư mục dự án.

```sh
neon init -y --agent codex --org-id org-quiet-shape-20995183 --project-id polished-glitter-78587821 --mcp-config-location project --mcp-auth oauth --mcp-project-scoped
```

## Cloudflare

- Tạo Worker `zeikan-api`, bật [địa chỉ workers.dev cố định](https://zeikan-api.thanhpham1108-work.workers.dev/docs), tắt URL preview. Mã Worker và cấu hình nằm ở `infra/gateway.mjs` và `infra/wrangler.jsonc`. Bản triển khai sử dụng Cloudflare MCP.
- Tạo Tunnel do Cloudflare quản lý và một VPC Service HTTP, cùng tên `zeikan-dev-api`. Binding `API` của Worker chỉ nối tới cổng 8021 trên loopback của máy chủ. Token riêng của Tunnel nằm trong `.local/zeikan-tunnel.token`. Không mở cổng R2 hoặc cổng PostgreSQL ra Internet.
- Không thay đổi DNS, không tạo Pages, không bật Workers Paid, Containers hoặc đăng ký R2. Hiện [Workers VPC miễn phí trong giai đoạn beta](https://developers.cloudflare.com/workers-vpc/). Tệp gốc dùng mô phỏng R2 của Miniflare cục bộ và chưa có bản sao trên R2 đám mây.

## Máy và mã nguồn

| Vị trí | Nội dung đã thêm |
| --- | --- |
| Homebrew | Tesseract 5.5.5, PostgreSQL 17, cloudflared 2026.12.0 và các thư viện phụ thuộc. PostgreSQL cục bộ phục vụ kiểm tra qua Unix socket. Không bật dịch vụ Homebrew chạy khi đăng nhập |
| Python | Python 3.11 trong `.venv`, `.python-version`, `pyproject.toml`, `uv.lock` và nhóm phụ thuộc kiểm thử. Bộ chứng chỉ certifi dùng cho TLS tới Neon |
| Node | Miniflare 5, Swagger UI Dist 5.36 và phụ thuộc từ Neon CLI. Swagger được phục vụ cùng máy chủ API |
| `backend/zeikan/` | FastAPI, auth, SQLAlchemy, xử lý tải tệp và gửi lặp, worker, OCR, ánh xạ, đối chiếu, chỉnh sửa nháp, danh mục và hội thoại HS, kiểm tra trạng thái |
| `backend/migrations/`, `alembic.ini` | Schema, hai migration và cấu hình kết nối trực tiếp |
| `infra/` | Worker Cloudflare, cấu hình binding, cầu nối Miniflare riêng và kiểm tra tuyến HTTP |
| `scripts/` | Khởi động, dừng và theo dõi nhóm tiến trình, kiểm tra cách ly, xuất hợp đồng API |
| `backend/tests/` | Ca thử độc lập và kiểm tra hai thư mục INPUTS gốc khi có tùy chọn `--samples` |
| `.local/` | `login.json`, pin nhánh, token lưu trữ, token Tunnel, dữ liệu R2, bộ ngôn ngữ Tesseract Anh và Việt, khóa tiến trình, tín hiệu worker, trạng thái và nhật ký |
| `.gitignore` | Loại thông tin đăng nhập, trạng thái máy, môi trường, dữ liệu bộ đề, tệp nén và bộ nhớ đệm khỏi Git |
| Tài liệu | README, OpenAPI JSON, luồng gọi, kiến trúc, ánh xạ và nhật ký này. [Phiếu phương án B riêng](outputs/01a28d07-b23f-7a20-9258-f383360a3123/phieu-danh-gia-option-b.xlsx) giữ nguyên bản mẫu gốc |

Homebrew đã cài thêm các thư viện phụ thuộc cho OCR và PostgreSQL gồm `json-c`, `libunistring`, `gettext`, `fontconfig`, `pcre2`, `glib`, `xorgproto`, `libxau`, `libxdmcp`, `libxcb`, `libx11`, `libxext`, `libxrender`, `lzo`, `pixman`, `cairo`, `graphite2`, `harfbuzz`, `giflib`, `jpeg-turbo`, `webp`, `lz4`, `zstd`, `libtiff`, `little-cms2`, `openjpeg`, `leptonica`, `libb2`, `libarchive`, `fribidi`, `libdatrie`, `libthai`, `pango` và `krb5`.

## Dữ liệu và phạm vi

Hai bộ INPUTS được xử lý trong môi trường kiểm tra cục bộ. Không sửa tệp gốc hoặc tải chúng lên dịch vụ AI. Thử nghiệm HTTPS dùng dữ liệu giả trong đơn vị riêng. Dữ liệu thật do người dùng tải lên API đang chạy sẽ tạo bản ghi và bằng chứng trích xuất trên Neon dev, byte gốc ở máy. Bản này chưa có giao diện sản phẩm, không truyền dữ liệu tới Hải quan và chưa cấu hình sao lưu tệp ngoài máy.

Git đang ở nhánh `design-ai-automation-architecture`, chưa có remote. Không push mã hoặc dữ liệu. Các tệp nghiên cứu và thiết kế có sẵn được giữ nguyên.
