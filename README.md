# ZEIKAN · Giai đoạn 1

ZEIKAN nhận bộ chứng từ đường biển, trích xuất từng tài liệu, đối chiếu dữ liệu và lưu bản nháp khai báo nhập hoặc xuất khẩu. Người lập có thể tra cứu HS trong hội thoại độc lập hoặc nhập mã đã biết trên một dòng hàng. Giai đoạn này kết thúc ở API hoàn thiện bản nháp. Vue và giao diện người dùng thuộc giai đoạn 2.

## Dùng ngay

| Điểm truy cập | Mục đích |
| --- | --- |
| [Swagger qua Cloudflare](https://zeikan-api.thanhpham1108-work.workers.dev/docs) | Đọc và gọi API qua HTTPS |
| [Swagger trên máy chủ](http://127.0.0.1:8021/docs) | Dùng khi đang ở chính máy Mac chạy dịch vụ |
| [OpenAPI trực tuyến](https://zeikan-api.thanhpham1108-work.workers.dev/openapi.json) · [Bản trong dự án](docs/api/openapi.json) | Hợp đồng OpenAPI 3.1 cho client |
| [Trạng thái HTTP](https://zeikan-api.thanhpham1108-work.workers.dev/health) | Kiểm tra tuyến tới FastAPI mà không truy vấn PostgreSQL |
| [Luồng gọi API](docs/api/README.md) | Ví dụ tạo hồ sơ, xem nguồn, chọn hóa đơn, nhập HS và xử lý chênh lệch |
| [Kiến trúc và vận hành](docs/architecture/phase-1.md) · [Bảng ánh xạ](docs/architecture/mapping.md) | Thành phần, điều kiện áp dụng và giới hạn |
| [Nhật ký thiết lập](docs/architecture/setup-changes.md) | Các thay đổi trên máy, Neon, Cloudflare và trong dự án |

1. Mở `.local/login.json` trên máy chủ. Trên Finder, nhấn **Command + Shift + .** để hiện thư mục ẩn. Tệp nằm ngoài Git và chứa thông tin đăng nhập riêng.
2. Trong Swagger, mở `POST /api/v1/auth/login`, bấm **Try it out**, dán nội dung JSON vào phần thân yêu cầu và bấm **Execute**.
3. Sao chép **giá trị** `access_token`, bấm **Authorize**, dán token vào ô Bearer rồi xác nhận. Phiên có thời hạn 8 giờ.
4. Gọi `GET /api/v1/ready` để xem trạng thái PostgreSQL, kho tệp, worker và danh mục HS. Khi xong, gọi `POST /api/v1/auth/logout` để thu hồi token.

Chỉ nhập thông tin đăng nhập tại đúng hai địa chỉ Swagger trên. Không chuyển tệp đăng nhập, token hoặc chuỗi kết nối cho client khác. Tài liệu API công khai. Dữ liệu nghiệp vụ yêu cầu phiên hợp lệ.

**Giới hạn hosting** — Cloudflare Worker giữ URL cố định. FastAPI, OCR và kho tệp gốc chạy trên Mac, nên máy cần thức, có mạng và chạy dịch vụ. [Workers VPC](https://developers.cloudflare.com/workers-vpc/) đang trong giai đoạn beta miễn phí cho mọi gói Workers. [Workers Free](https://developers.cloudflare.com/workers/platform/pricing/) và [Neon Free](https://neon.com/docs/introduction/plans) có hạn mức. Dự án này không tự nâng gói. R2 đám mây cần [kích hoạt đăng ký](https://developers.cloudflare.com/r2/get-started/). Bản hiện tại dùng Miniflare lưu bền vững trên máy, chưa tạo bucket R2 thật.

## Điều khiển trên máy đã thiết lập

Chạy từ thư mục gốc của dự án. Lệnh `start` khởi động tiến trình nền cho phiên vận hành hiện tại. Sau khi khởi động lại máy, dùng lại lệnh này để nối vào URL cố định.

```sh
.venv/bin/python scripts/serve.py status
.venv/bin/python scripts/serve.py start --tunnel
.venv/bin/python scripts/serve.py stop
```

Dùng `start` không kèm `--tunnel` để chỉ mở HTTP cục bộ. Cơ sở dữ liệu vẫn theo cấu hình hiện hành. Dùng `run` để chạy ở foreground. Lệnh `stop` chỉ dừng nhóm tiến trình của dự án. Không có lịch chạy hoặc dịch vụ tự khởi động khi đăng nhập. Xem nhật ký riêng tại `.local/stack.log`.

## Cài lại trên macOS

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

Dữ liệu tiếng Việt dùng [mô hình tessdata_fast của Tesseract](https://github.com/tesseract-ocr/tessdata_fast). Không chạy macro trong Excel. PDF có văn bản dùng PyMuPDF, ảnh và trang quét dùng Tesseract. Tệp `.msg` do người dùng tải lên được đọc cùng tệp đính kèm. Hệ thống không kết nối hộp thư.

### Cơ sở dữ liệu phát triển

Máy đã liên kết sẵn [dự án Neon](https://console.neon.tech/app/projects/polished-glitter-78587821/) với nhánh `zeikan-dev`. Trên máy mới có quyền, dùng Neon CLI để chọn lại **nhánh hiện có**. Chỉ chạy khối này khi cần cấu hình từ đầu. Lệnh tạo tài khoản sẽ giữ nguyên tài khoản đã tồn tại.

```sh
npm install --global neon@9.22.2
neon login
neon checkout zeikan-dev --project-id polished-glitter-78587821
export PYTHONPATH=backend
.venv/bin/python -m zeikan.bootstrap files
.venv/bin/alembic upgrade head
.venv/bin/python -m zeikan.bootstrap user
.venv/bin/python scripts/serve.py start
```

Trước khi tái kết nối URL đám mây từ máy khác, cần chuyển kho gốc và token Tunnel riêng qua kênh bảo mật, đồng thời dừng kết nối trên máy cũ. Dùng [hướng dẫn vận hành](docs/architecture/phase-1.md) để tránh hai máy phục vụ hai kho tệp khác nhau. Không dùng tài khoản hoặc dữ liệu production.

### Kiểm tra cách ly

```sh
.venv/bin/python scripts/check.py
.venv/bin/python scripts/check.py --samples
.venv/bin/python scripts/export_openapi.py --check
.venv/bin/ruff check backend scripts
```

Lệnh đầu tạo PostgreSQL tạm trên Unix socket riêng và Miniflare cục bộ. Lệnh thứ hai chạy thêm hai thư mục `INPUTS` gốc của đề tài 01, chỉ in thống kê và xóa môi trường thử sau khi chạy. Dữ liệu mẫu không được đóng gói cùng mã nguồn. Khi không có bộ mẫu, dùng lệnh đầu. Các ca kiểm tra bao gồm trùng tệp, sửa đồng thời, mất lượt xử lý, quyền theo đơn vị, hóa đơn thay thế, chênh lệch đóng gói và xác nhận HS.

**Phạm vi dữ liệu** — Trên máy chủ đã triển khai, văn bản OCR, trường trích xuất, lịch sử hội thoại và tờ khai được lưu trên nhánh Neon dev. Chỉ tải lên dữ liệu được phép lưu tại đó. Với hai bộ tài liệu của đề thi, dùng lệnh cách ly ở trên. Hệ thống không gửi chứng từ cho API AI bên ngoài.

## Công cụ AI và phạm vi nghiệp vụ

OpenAI Codex và các trợ lý lập trình của Codex được dùng để phân tích, xây dựng, kiểm thử và rà soát mã. Khi vận hành, Tesseract thực hiện OCR cục bộ, bộ quy tắc ánh xạ và đối chiếu, trình tra cứu tìm từ khóa và ngữ cảnh trong [danh mục HS ngoại tuyến](backend/zeikan/hs/README.md). Người lập xác nhận mã cho từng dòng. Không có LLM trả phí, tính thuế hay truyền tờ khai tới Hải quan. Các điều kiện bắt buộc trong hồ sơ là quy tắc mô phỏng hai tình huống của đề bài.
