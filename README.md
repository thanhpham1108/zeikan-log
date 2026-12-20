# ZEIKAN · Hệ thống hỗ trợ khai báo hải quan

Nhánh `main` trên GitHub cung cấp [từ điển dữ liệu](deliverables/Data_Dictionary.redacted.xlsx) và mẫu đầu ra [HTML](docs/architecture/templates/zeikan-output-tkx-tkn.html) · [Excel](docs/architecture/templates/zeikan-output-tkx-tkn.xlsx) · [bảng trường](docs/architecture/templates/zeikan-truong-dau-ra.xlsx) đã ẩn dữ liệu lô hàng. Chứng từ gốc và các bộ dữ liệu nội bộ được lưu riêng.

## Tổng hợp kết quả ngày 20/12/2026

**Bản nội bộ đã chạy được với hồ sơ giả lập.** Có thể trình diễn tra cứu HS, tìm căn cứ theo ngày, kiểm tra chứng từ theo dòng hàng và đối chiếu phép tính. Chưa có liên kết pháp lý nào được phê duyệt để tự quyết định nghĩa vụ hoặc thông quan.

| Phần | Mở tài liệu | Kết quả và giới hạn |
| --- | --- | --- |
| 1 · Mô hình tờ khai | [Từ điển](deliverables/Data_Dictionary.redacted.xlsx) · [ERD](deliverables/ERD.pdf) · [DBML](deliverables/Database_Schema.dbml) | 25 bảng, 231 cột, 24 quan hệ. Gồm 183 thuộc tính nghiệp vụ và 48 trường kỹ thuật. |
| 2 · Nghiên cứu nghiệp vụ | [Quy tắc](phase_2/deliverables/Business_Rules.xlsx) · [Chứng từ](phase_2/deliverables/Document_Requirement_Matrix.xlsx) · [Căn cứ](phase_2/deliverables/Regulatory_References.xlsx) | Rà soát 183/183 thuộc tính theo cả hai chiều. Trong 561 quy tắc có 363 quy tắc được xác minh theo từng loại bằng chứng, 42 quy tắc tính và 125 yêu cầu chứng từ. Có 38 khoảng trống thiết kế và 29 vấn đề cần xác nhận, trong đó 8 vấn đề trọng yếu. |
| 2A · Danh mục HS | [Tra cứu và tái tạo](vietnam-hs-codes/README.vi.md) · [Chất lượng](vietnam-hs-codes/reports/quality_report.md) | 11.414 mã tám chữ số, 16.877 nút phân cấp Việt – Anh. Bản dữ liệu 1.0.0, danh mục VN-TT31-2022. |
| 2B · Cơ sở quy định | [Báo cáo](phase_2b/deliverables/Regulatory_Report.md) · [Lược đồ](phase_2b/deliverables/Regulatory_Schema.dbml) · [Quy trình cập nhật](phase_2b/deliverables/Regulatory_Update_Pipeline/README.md) | Bản 2026.12.20-r2 gồm 153 hồ sơ văn bản, 227 quy tắc ứng viên và 62.382 liên kết HS. Có 32.348/662.012 ô theo mã, lĩnh vực và chiều giao dịch có ứng viên. |
| 2C · Bộ máy quyết định | [Báo cáo](phase_2c/deliverables/Phase_2C_Report.md) · [Kiểm toán](phase_2c/deliverables/Pre_Implementation_Audit.xlsx) · [Quy tắc](phase_2c/deliverables/Business_Rules.xlsx) · [Phép tính](phase_2c/deliverables/Calculation_Rules.xlsx) · [Bảng quyết định](phase_2c/deliverables/Decision_Tables.xlsx) | 266 mã gồm 39 quy tắc kỹ thuật và quy trình cùng 227 ứng viên pháp lý từ 2B. Có 270 phiên bản, 20 công thức và 12 bảng với 99 tổ hợp. |

Hai tệp `Business_Rules.xlsx` có phạm vi riêng. Dùng bản trong `phase_2` để tra nghĩa của thuộc tính, điều kiện và căn cứ. Dùng bản trong `phase_2c` để tra phiên bản mà phần mềm đánh giá. Các số đếm giữa hai bộ có thể giao nhau nên cần báo cáo riêng.

### Chạy thử và kiểm tra

1. Cài môi trường theo [hướng dẫn Decision Engine](phase_2c/deliverables/Decision_Engine/README.md). Từ thư mục `phase_2c/deliverables/Decision_Engine`, chạy lệnh sau với dữ liệu giả lập có sẵn trong Git.

   ```sh
   python -m decision_engine evaluate --fixture ../Test_Suite/fixtures/repository.json --input ../Test_Suite/fixtures/case.json --summary
   ```

   Kết quả mẫu là `REQUIRES_REVIEW` và `NO_CUSTOMS_CLEARANCE`. Điều này cho phép kiểm tra luồng yêu cầu người duyệt ngay cả khi hồ sơ mẫu đủ chứng từ.

2. Để tái lập đầy đủ, khôi phục tệp gốc `deliverables/Data_Dictionary.xlsx` cùng dữ liệu nội bộ dưới `vietnam-hs-codes/data/`, `vietnam-hs-codes/exports/` và `phase_2b/deliverables/Regulatory_Dataset/`. Đối chiếu 12 tệp theo [đường dẫn và SHA-256](phase_2c/deliverables/Decision_Engine/config/pins.json). Sổ `phase_2b/deliverables/Regulatory_Knowledge_Base.xlsx` cũng được giữ ngoài Git. Các tệp làm việc, nguồn thô và chứng từ gốc ở máy nghiên cứu.

3. Với đủ dữ liệu cục bộ, chạy `python -m pytest -q` ở từng thư mục [2A](vietnam-hs-codes/), [2B](phase_2b/deliverables/Regulatory_Update_Pipeline/) và [2C](phase_2c/deliverables/Decision_Engine/). Lần kiểm tra ngày 20/12 đạt 30/30, 177/177 và 379/379. Bảy ca kiểm cấu trúc HS của 2B vẫn cần `hs_codes.parquet` khi dùng bộ lọc `-m 'not snapshot'`. Khi chỉ có bản Git, có thể chạy `python -m pytest -q tests/test_calendar.py tests/test_changes.py tests/test_formats.py tests/test_publication.py` trong thư mục 2B để kiểm tra 53 ca độc lập.

4. Bảng `12_Test_Cases` của nghiên cứu Phase 2 ghi riêng 581 ca logic đã chạy và đạt, 4 ca rà soát thủ công và 10 ca chờ chuyên gia. Kết quả này đánh giá các tình huống nghiên cứu độc lập với bộ kiểm thử phần mềm của 2C.

### Trước khi dùng cho hồ sơ thực

- **B01** · Chọn nhóm hàng thí điểm, xác nhận mã, mô tả kỹ thuật, văn bản và điều khoản đúng thời kỳ. Với ắc quy kèm bình axit, cần xác nhận cách đóng gói, thành phần và nồng độ.
- **X04** · Chốt cách tách hóa đơn, cơ sở trị giá S/M, đơn vị tính và trường hợp giao thoa miễn giảm. Đối chiếu riêng khoản 3 Điều 18 với Điều 6 đã sửa tại `ISSUE-0017` của Phase 2.
- **X05** · Xác nhận nguồn biểu thuế, tỷ giá có hiệu lực và thứ tự làm tròn. Giữ bước duyệt của chuyên gia trước khi sử dụng số tiền dự tính.

## API bản nháp và vận hành

ZEIKAN nhận bộ chứng từ đường biển, trích xuất từng tài liệu, đối chiếu dữ liệu và lưu bản nháp khai báo nhập hoặc xuất khẩu. Người lập có thể tra cứu HS trong hội thoại độc lập hoặc nhập mã đã biết trên một dòng hàng. Xem [hướng dẫn chạy giao diện Vue](frontend/README.md) để dùng hai mục Chứng từ và HS Code.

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

Dữ liệu tiếng Việt dùng [mô hình tessdata_fast của Tesseract](https://github.com/tesseract-ocr/tessdata_fast). Không chạy macro trong Excel. PDF có văn bản dùng PyMuPDF, ảnh và trang quét dùng PaddleOCR-VL-1.8 khi bật cấu hình bên dưới. Tệp `.msg` do người dùng tải lên được đọc cùng tệp đính kèm. Hệ thống không kết nối hộp thư.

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

OpenAI Codex và các trợ lý lập trình của Codex được dùng để phân tích, xây dựng, kiểm thử và rà soát mã. Khi vận hành, PaddleOCR-VL-1.8 hoặc Tesseract thực hiện OCR cục bộ, bộ quy tắc ánh xạ và đối chiếu, trình tra cứu tìm từ khóa và ngữ cảnh trong [danh mục HS ngoại tuyến](backend/zeikan/hs/README.md). Người lập xác nhận mã cho từng dòng. Không có LLM trả phí, tính thuế hay truyền tờ khai tới Hải quan. Các điều kiện bắt buộc trong hồ sơ là quy tắc mô phỏng hai tình huống của đề bài.

## PaddleOCR-VL-1.8 trên Mac

Trên Mac dùng Apple Silicon, chạy lệnh sau từ thư mục gốc để cài [bản MLX 6-bit của cộng đồng](https://huggingface.co/mlx-community/PaddleOCR-VL-1.8-6bit). Trình cài tạo môi trường Python 3.12 riêng trong `.local/paddle-mlx-env`, tải tệp theo phiên bản cố định vào `.local/paddle-mlx-6bit` và kiểm tra SHA-256.

```sh
.venv/bin/python scripts/install_paddle.py --mlx-6bit
ZEIKAN_TEST_MLX=1 .venv/bin/python -m pytest -q backend/tests/test_paddle.py
```

Đặt một dòng `ZEIKAN_OCR=paddle-mlx-6bit` trong `.local/settings.env` và khởi động lại máy chủ bằng chế độ kết nối đang dùng. Kiểm tra trên hồ sơ mới với ảnh hoặc PDF quét. Nguồn chứng từ sẽ ghi `paddleocr-vl-1.8-mlx-6bit`. Tệp trùng trong cùng hồ sơ giữ kết quả cũ. Excel và trang PDF có lớp chữ rõ được đọc trực tiếp.

Worker chạy Spotting ngoại tuyến trong tiến trình riêng cho mỗi trang cần OCR. MLX dùng ngưỡng bộ nhớ mềm 3 GiB và kiểm tra kích thước đầu vào trước khi suy luận. Tọa độ dùng để ghép hàng và cột. Điểm tin cậy để trống vì mô hình không trả điểm theo từ. Chưa tích hợp PP-DocLayout. Nếu kết quả bị cắt, không hợp lệ hoặc quá hạn, worker thử Tesseract (`ocr`) khi còn đủ thời gian và ghi cảnh báo. Kiểm tra lại mã hàng, số tiền và cột bảng trước khi xác nhận.

Để quay lại [bản Transformers](https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.8), chạy `.venv/bin/python scripts/install_paddle.py` nếu chưa cài, đổi dòng cấu hình thành `ZEIKAN_OCR=paddle-1.8` và khởi động lại. Để chỉ dùng Tesseract, bỏ dòng này và khởi động lại.
