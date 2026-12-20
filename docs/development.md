# Thiết lập và vận hành ZEIKAN

[Giao diện và video](../frontend/README.md) · [Hợp đồng API](api/README.md) · [Kiến trúc](architecture/phase-1.md) · [Bảo vệ dữ liệu](../SECURITY.md)

## Hai phần chạy độc lập

Trang giới thiệu, video và các ví dụ là tệp tĩnh trên Cloudflare Pages. Dùng lệnh trong [README](../README.md) để phát triển riêng giao diện.

Không gian làm việc cần API và phiên đăng nhập. Cloudflare Worker chuyển tiếp các yêu cầu tới FastAPI trên máy chủ qua Tunnel. Máy cần thức, có mạng và chạy đủ các tiến trình. Mất kết nối không làm mất trang giới thiệu. Tệp người dùng tải lên nằm trong kho Miniflare cục bộ. Bản thử chưa bật lưu trữ R2 trên đám mây hay container trả phí.

## Điều khiển trên máy đã thiết lập

Từ thư mục gốc, kiểm tra trạng thái trước khi khởi động.

```sh
.venv/bin/python scripts/serve.py status
```

| Mục đích | Lệnh |
| --- | --- |
| Mở dịch vụ trên máy | `.venv/bin/python scripts/serve.py start` |
| Mở cả đường kết nối từ Cloudflare | `.venv/bin/python scripts/serve.py start --tunnel` |
| Dừng nhóm tiến trình của dự án | `.venv/bin/python scripts/serve.py stop` |

Chế độ cục bộ vẫn dùng cơ sở dữ liệu trong cấu hình hiện tại. Để đổi chế độ, dừng dịch vụ rồi khởi động lại. Sau khi khởi động lại máy cần mở lại dịch vụ. Nhật ký nằm tại `.local/stack.log`.

### Kiểm tra kết nối

1. Mở [trạng thái máy chủ](http://127.0.0.1:8021/health). Đường dẫn này chỉ kiểm tra HTTP. Dùng `GET /api/v1/ready` khi đã xác thực để kiểm tra các thành phần phía sau.
2. [Swagger](http://127.0.0.1:8021/docs) và [lược đồ trực tiếp](http://127.0.0.1:8021/openapi.json) chỉ phục vụ trên máy chủ cục bộ. Có thể đọc [hợp đồng phiên bản hiện tại](api/openapi.json) trong kho riêng.
3. Với tài khoản thử nghiệm được cấp, làm theo [luồng gọi API](api/README.md). Không đưa mật khẩu hay token vào đường dẫn, ảnh chụp hoặc nhật ký. Đăng xuất sau khi thử.
4. Nếu web mở được nhưng không đăng nhập được, kiểm tra trạng thái API, Tunnel và origin được phép. Bản Pages chính dùng `https://zeikan-preview.pages.dev`. Địa chỉ riêng của từng lần triển khai không được cấp quyền mặc định.

### Xuất bản

Dựng giao diện từ [thư mục frontend](../frontend/README.md). Chỉ tải `frontend/dist/` cùng cấu hình `_headers` lên Pages. Kiểm tra trang giới thiệu, bốn mốc video và đường vào màn hình đăng nhập. Không cần triển khai lại máy chủ khi chỉ sửa nội dung giới thiệu.

Khi cần cấu hình Worker trên máy mới, sao chép `infra/wrangler.example.jsonc` thành `infra/wrangler.jsonc` tại cùng thư mục và điền mã VPC Service đã cấp qua kênh riêng. Không ghi đè cấu hình có sẵn. Cổng công khai chỉ chuyển tiếp `/health` và nhóm `/api/v1/`. Kiểm tra cổng bằng `node --test infra/gateway.test.mjs` trước khi phát hành.

## Cài lại trên macOS

Cấu hình MCP trong `.codex/config.toml` và các kỹ năng Neon đã cài dưới `.agents/skills/` thuộc từng máy. Kho mã giữ `skills-lock.json` để đối chiếu phiên bản. Các công cụ này chỉ hỗ trợ phát triển, không tham gia xử lý tờ khai.

Cần Python 3.11, uv, Node.js và npm. Môi trường đã dùng Node 26, PostgreSQL 17, Tesseract 5 và cloudflared. Nếu đã có cấu hình, giữ lại `.env.local`, `.neon` và `.local/`. Đặc biệt, `.local/r2/` chứa tệp gốc và không thể tái tạo chỉ từ PostgreSQL.

```sh
brew install tesseract postgresql@17 cloudflared
uv sync --locked
npm ci --include=dev
mkdir -p .local/tessdata
chmod 700 .local
cp "$(brew --prefix)/share/tessdata/eng.traineddata" .local/tessdata/
curl --fail --location https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/vie.traineddata --output .local/tessdata/vie.traineddata
TESSDATA_PREFIX="$PWD/.local/tessdata" tesseract --list-langs
```

Dữ liệu tiếng Việt dùng [mô hình tessdata_fast của Tesseract](https://github.com/tesseract-ocr/tessdata_fast). Không chạy macro trong Excel. PDF có văn bản dùng PyMuPDF, ảnh và trang quét dùng PaddleOCR-VL-1.8 khi bật cấu hình bên dưới. Tệp `.msg` do người dùng tải lên được đọc cùng tệp đính kèm. Hệ thống không kết nối hộp thư.

### Cơ sở dữ liệu phát triển

Chỉ thực hiện trên máy mới có quyền truy cập dự án. Đặt biến `NEON_PROJECT_ID` bằng mã dự án lấy qua kênh nội bộ. Chọn nhánh phát triển đã có. Giữ nguyên thông tin kết nối trên máy đã được cấu hình.

```sh
npm install --global neon@9.22.2
neon login
neon checkout zeikan-dev --project-id "${NEON_PROJECT_ID:?Cần khai báo NEON_PROJECT_ID}"
export PYTHONPATH=backend
.venv/bin/python -m zeikan.bootstrap files
.venv/bin/alembic upgrade head
.venv/bin/python -m zeikan.bootstrap user
.venv/bin/python scripts/serve.py start
```

Trước khi tái kết nối URL đám mây từ máy khác, cần chuyển kho gốc và token Tunnel riêng qua kênh bảo mật, đồng thời dừng kết nối trên máy cũ. Dùng [hướng dẫn vận hành](../docs/architecture/phase-1.md) để tránh hai máy phục vụ hai kho tệp khác nhau. Không dùng tài khoản hoặc dữ liệu production.

### Kiểm tra cách ly

```sh
.venv/bin/python scripts/check.py
.venv/bin/python scripts/export_openapi.py --check
.venv/bin/ruff check backend scripts
```

Các lệnh trên dùng PostgreSQL tạm, Miniflare và hợp đồng đã lưu. Lệnh tùy chọn `.venv/bin/python scripts/check.py --samples` chỉ dành cho máy có hai bộ dữ liệu gốc được phép sử dụng. Không đưa hồ sơ thật vào bản web trình diễn hoặc Git.

Bản thử nghiệm lưu văn bản trích xuất, lịch sử hội thoại và bản nháp trên nhánh phát triển. Chỉ dùng dữ liệu giả khi thử trên web.

## PaddleOCR-VL-1.8 trên Mac

Trên Mac dùng Apple Silicon, chạy lệnh sau từ thư mục gốc để cài [bản MLX 6-bit của cộng đồng](https://huggingface.co/mlx-community/PaddleOCR-VL-1.8-6bit). Trình cài tạo môi trường Python 3.12 riêng trong `.local/paddle-mlx-env`, tải tệp theo phiên bản cố định vào `.local/paddle-mlx-6bit` và kiểm tra SHA-256.

```sh
.venv/bin/python scripts/install_paddle.py --mlx-6bit
ZEIKAN_TEST_MLX=1 .venv/bin/python -m pytest -q backend/tests/test_paddle.py
```

Đặt một dòng `ZEIKAN_OCR=paddle-mlx-6bit` trong `.local/settings.env` và khởi động lại máy chủ bằng chế độ kết nối đang dùng. Kiểm tra trên hồ sơ mới với ảnh hoặc PDF quét. Nguồn chứng từ sẽ ghi `paddleocr-vl-1.8-mlx-6bit`. Tệp trùng trong cùng hồ sơ giữ kết quả cũ. Excel và trang PDF có lớp chữ rõ được đọc trực tiếp.

Worker chạy Spotting ngoại tuyến trong tiến trình riêng cho mỗi trang cần OCR. MLX dùng ngưỡng bộ nhớ mềm 3 GiB và kiểm tra kích thước đầu vào trước khi suy luận. Tọa độ dùng để ghép hàng và cột. Điểm tin cậy để trống vì mô hình không trả điểm theo từ. Chưa tích hợp PP-DocLayout. Nếu kết quả bị cắt, không hợp lệ hoặc quá hạn, worker thử Tesseract (`ocr`) khi còn đủ thời gian và ghi cảnh báo. Kiểm tra lại mã hàng, số tiền và cột bảng trước khi xác nhận.

Để quay lại [bản Transformers](https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.8), chạy `.venv/bin/python scripts/install_paddle.py` nếu chưa cài, đổi dòng cấu hình thành `ZEIKAN_OCR=paddle-1.8` và khởi động lại. Để chỉ dùng Tesseract, bỏ dòng này và khởi động lại.
