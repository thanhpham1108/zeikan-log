# ZEIKAN · Quy trình cập nhật quy định xuất nhập khẩu

**Phase 2B · Hướng dẫn vận hành nội bộ**  
Mốc nghiên cứu **20/12/2026**, phiên bản `2026.12.20-r2`, danh mục `VN-TT31-2022`. Bộ đính kèm ở trạng thái nghiên cứu chờ thẩm định. Chưa có quy tắc được duyệt, chưa bật lịch, chưa có bản hoạt động. Không cần tài khoản Neon, khóa API hoặc mô hình ngôn ngữ.

[Đọc báo cáo](../Regulatory_Report.md) · [Sổ nghiệp vụ](../Regulatory_Knowledge_Base.xlsx) · [Mô hình PostgreSQL](../Regulatory_Schema.dbml) · [Bảng kê dữ liệu](../Regulatory_Dataset/manifest.json)

## 1. Bắt đầu từ gói có sẵn

Đứng trong `phases/phase_2b/deliverables/Regulatory_Update_Pipeline`. Các lệnh dưới đây dùng shell trên macOS hoặc Linux. Bộ điều phối sử dụng khóa tệp POSIX và SQLite có FTS5. Đã thử Python 3.12.14. Tạo môi trường riêng ngoài các tệp bàn giao.

```sh
export PYTHONDONTWRITEBYTECODE=1
uv venv --no-project --python 3.12 ../../working/.venv
uv pip install --python ../../working/.venv/bin/python -r requirements.lock
source ../../working/.venv/bin/activate
python -m regulatory_pipeline --help
python -m regulatory_pipeline validate
python -m regulatory_pipeline index
python -m regulatory_pipeline query regulations --hs 85079092 --direction IMPORT --direct-only --brief
python -m regulatory_pipeline status
```

Nếu đã có môi trường Python, có thể cài bằng `python -m pip install -r requirements.lock`. Gói khóa gồm cả kiểm thử và đọc bảng trên ảnh. Chỉ tra cứu bản xuất thì không cần chạy Tesseract hay tải lại nguồn. Máy khác phải có đúng tệp tham chiếu Phase 1 và 2A. Mã, tên cột và mã chứng từ giữ dạng chuỗi.

| Biến tùy chọn | Mặc định từ thư mục chạy | Nội dung |
|---|---|---|
| `REG_PHASE1` | `../../../deliverables` | Thư mục chứa `Data_Dictionary.xlsx` gốc. |
| `REG_HS` | `../../../vietnam-hs-codes` | Thư mục chứa `data/processed/hs_codes.parquet` gốc. |
| `REG_WORK` | `../../working` | Nguồn đã lấy, chỉ mục cục bộ, nhật ký, bản ứng viên và sổ trạng thái. |
| `REG_OUT` | `../Regulatory_Dataset` | Bản xuất nghiên cứu gồm `manifest.json`, `parquet`, `metadata` và `csv`. |

Đặt các biến **trước** khi khởi động Python. Bao đường dẫn có dấu cách trong dấu nháy. Nên chọn `REG_OUT` mới, chưa tồn tại, khi thử xây dựng lại. Đích và vùng làm việc cần cùng hệ tệp để đổi tên an toàn. Không hướng `REG_OUT` vào dữ liệu đầu vào. Giữ nguyên tệp trong bản đã xuất, kể cả tên tệp. Tệp thêm, thiếu hoặc sai SHA-256 sẽ làm kiểm tra toàn vẹn thất bại.

## 2. Từ mã HS đến bằng chứng

Dùng mã 8 chữ số và chiều `IMPORT` hoặc `EXPORT`. Nếu chỉ có tên hàng, tìm danh sách gợi ý trước. Xác minh phân loại, mô tả, vật liệu, mục đích, tình trạng, xuất xứ, loại hình và ngày thực tế. Gọi `missing` để nhận câu hỏi còn thiếu, sau đó đối chiếu từng phạm vi, ngoại lệ và nơi nộp hồ sơ.

```sh
python -m regulatory_pipeline query commodity --text "mật ong"
python -m regulatory_pipeline query regulations --hs 85071095 --direction EXPORT --direct-only --at 2024-01-17 --brief
python -m regulatory_pipeline query rules --hs 85071092 --direction EXPORT --rule transit_ban --facts '{"customs_procedure":"DIRECT_EXPORT","new_or_used":"NEW"}' --brief
python -m regulatory_pipeline query missing --hs 85176251 --direction IMPORT --rule wifi_24_power
python -m regulatory_pipeline query documents --hs 17011300 --direction IMPORT --rule sugar_bid --role SPECIALIZED_PROCEDURE
python -m regulatory_pipeline query search --number 41/2026/TT-BXD --article 8 --clause 2
python -m regulatory_pipeline query search --cas 67-64-1 --limit 3
python -m regulatory_pipeline query history --number 11/2026/QH16
python -m regulatory_pipeline query validity --number 46/2026/NĐ-CP --at 2026-12-20
python -m regulatory_pipeline query recent --since 2026-12-01
python -m regulatory_pipeline query verified --hs 85071095 --direction EXPORT
```

| Lệnh `query` | Cách đọc |
|---|---|
| `commodity` | Xếp gợi ý tìm kiếm mô tả tiếng Việt hoặc tiếng Anh từ dữ liệu gốc. Cần phân loại riêng. |
| `regulations` | Giữ cả nhánh có điều kiện sai để giải thích lý do loại. `--direct-only` bỏ quy tắc chung. `--rule` dùng `rule_code`, `--domain` dùng `domain_id`. |
| `rules` | Chọn nhánh còn cần xem. Danh sách rỗng vẫn cần rà soát thêm. |
| `documents` | Chứng từ theo từng căn cứ. Dùng `--role CUSTOMS_SUBMISSION` cho vai trò nộp hải quan. Xem thêm thủ tục chuyên ngành, lưu giữ, xuất trình, hồ sơ ưu đãi và phương án thay thế. |
| `missing` | Đọc `missing_fields` và `by_rule` để hỏi đúng dữ kiện của quy tắc và chứng từ. |
| `search` | Tìm trong các đoạn có dẫn nguồn theo `--text`, `--domain`, `--number`, `--document-type`, `--article`, `--clause`, `--appendix`, `--cas`. Mở rộng thời gian bằng `--include-historical`. |
| `history`, `validity` | Lịch sử trong tập đã thu nhận, quan hệ và trạng thái thời gian sơ bộ của số hiệu. Cần đọc cả điều chỉnh từng phần. |
| `recent` | Sự kiện của bản xuất theo thời điểm ghi nhận, có thể thêm `--include-baseline`. Thay đổi vừa phát hiện ở `working/review_queue` được quản lý riêng. |
| `verified` | Chỉ xét phạm vi có người chịu trách nhiệm phê duyệt trên bản đang hoạt động. Bản bàn giao trả `NO_ACTIVE_RELEASE`. |

- `--at YYYY-MM-DD` là mốc áp dụng. Mặc định lấy ngày chốt nghiên cứu, riêng `verified` lấy ngày tại Việt Nam. `--as-known-at` giới hạn thông tin đã ghi nhận trong bản đang đọc, dùng ngày Việt Nam hoặc thời điểm có múi giờ. Để tái lập đúng một bản lịch sử, chọn thư mục phiên bản đó bằng `REG_OUT`. `verified` chỉ dùng bản hoạt động.
- `--facts` là đối tượng JSON chung. `--rule-facts` nhận đối tượng theo `rule_code`. Xem [279 dữ kiện](../Regulatory_Dataset/metadata/facts_vi.json) và [lược đồ biểu thức](config/condition.schema.json). Dùng boolean thật, đơn vị đúng trường, quốc gia và mã ở dạng chuỗi. Một giá trị bằng 0 khác trường bị thiếu.
- `--scope-matches` nhận ánh xạ từ `scope_id` sang boolean sau đối chiếu mô tả pháp lý của **từng dòng**. Không đặt cờ chung cho cả nhóm. Mặc định, `unmapped_groups` báo các nhóm cần tra riêng. `--include-unmapped` mở các dòng chỉ có mô tả hoặc còn vướng đối chiếu mã, có thể tạo kết quả lớn. `mapping_id` trống biểu thị chưa có liên kết HS trực tiếp hoặc quy định chung.
- `evaluation` là kết quả logic của một nhánh. `APPLICABLE` ở trường này vẫn là giả thuyết trong bản nghiên cứu. `NOT_APPLICABLE` chỉ loại nhánh đang xét. `INSUFFICIENT_INFORMATION` yêu cầu bổ sung dữ kiện. `REQUIRES_EXPERT_REVIEW` yêu cầu xem lại nguồn hoặc điều kiện. Chỉ đọc `verified_requirements` của `verified` khi cần kết quả đã duyệt.
- `conflicts` ghi các nhánh cùng khớp về cấm và giấy phép hoặc thủ tục xin phép đặc biệt. Cờ `OVERLAPPING_CONTROLS` giữ cả hai căn cứ để xác minh ngoại lệ và thẩm quyền. Khi có cờ này, truy vấn `verified` ngừng trả yêu cầu đã duyệt cho giao dịch đó, kể cả khi lọc hẹp. Chưa có cơ chế tự giải quyết mọi xung đột pháp luật. Mảng trống chỉ có nghĩa chưa phát hiện tình huống này trong dữ kiện đã cung cấp.
- `--brief` giảm phần dẫn chiếu bổ sung. Mở `citation` và `scope_citation` để đối chiếu số hiệu, trang, vị trí, bản đọc và SHA-256. Trích đoạn có thể bị rút gọn. Tra toàn văn trong `legal_provisions` theo `provision_version_id`. Không dùng một đoạn tìm kiếm làm căn cứ duy nhất cho quyết định.

## 3. Lấy dữ liệu và chạy một lượt

**Đã có vùng làm việc đầy đủ**. Các lệnh sau dùng bộ nhớ đệm, ghi nhật ký cục bộ và kiểm tra gói hiện tại. Lệnh `once` không tự xuất, duyệt hoặc kích hoạt phiên bản.

```sh
python -m regulatory_pipeline discover --offline
python -m regulatory_pipeline sync --all --offline
python -m regulatory_pipeline check-updates --offline
python -m regulatory_pipeline analyze-impact
python -m regulatory_pipeline once --offline --coverage
python -m regulatory_pipeline validate --raw
python -m regulatory_pipeline status
```

**Dựng vùng làm việc mới**. Cần quyền truy cập từng nguồn, Internet, đủ chỗ lưu bản gốc và bản đọc. Chỉ lấy tài liệu pháp quy công khai từ danh sách cho phép. Các chương trình đọc ảnh dùng cho văn bản pháp quy công khai đã định danh. Không đưa chứng từ khách hàng vào đây.

1. Cài Tesseract có ngôn ngữ `eng`, đã thử với 5.5.5. Dùng `tesseract --list-langs` để xem thư mục dữ liệu. Mô hình tiếng Anh được kiểm tra bằng SHA-256 `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2`.
2. Trong `$REG_WORK/interim/tessdata` đặt `vie.traineddata` từ [tessdata_fast của Tesseract](https://github.com/tesseract-ocr/tessdata_fast/blob/main/vie.traineddata). SHA-256 mong đợi là `79df64caf7bcfb2a27df5042ecb6121e196eada34da774956995747636d5bfa1`. Đối chiếu bằng `shasum -a 256`. Nếu khác, giữ lại tệp đã khóa hoặc thử phiên bản mới trong vùng tách biệt, kiểm tra lại cột mã và các bản chép tay trước khi sử dụng.
3. Đặt đường dẫn mới và chạy các lệnh sau. Tạo thư mục dữ liệu ngôn ngữ, đặt mô hình vào đó trước bước `sync`. Dùng `--fill` khi bị ngắt để tải phần còn thiếu. Mỗi lượt có giới hạn yêu cầu. Nguồn có thể thay đổi, do đó thu thập lại qua mạng có thể cho bản khác.

```sh
export REG_WORK="$PWD/../../working/reproduction"
export REG_OUT="$REG_WORK/output/Regulatory_Dataset"
mkdir -p "$REG_WORK/interim/tessdata"
python -m regulatory_pipeline discover --probe --refresh
python -m regulatory_pipeline sync --fill --ocr-public
python -m regulatory_pipeline status
python -m regulatory_pipeline export --as-of 2026-12-20 --version 2026.12.20-local
python -m regulatory_pipeline validate --raw
python -m regulatory_pipeline analyze-impact
python -m regulatory_pipeline index
python -m scripts.workbook
python -m validation.workbook
```

Sau thử nghiệm, mở shell mới hoặc `unset REG_OUT REG_WORK` trước khi quay lại dữ liệu mặc định. Với ngày nghiên cứu mới, thay `--as-of` và `--version` cho đúng đợt. Không gán nhãn ngày tương lai. Một lần dựng từ bản gốc lưu sẵn có thể dùng lại `raw`, `interim/catalog`, `interim/ocr`, `interim/grids`, `logs` và `SOURCE_REGISTRY.json`. Giữ thêm `interim/http` cho đồng bộ ngoại tuyến. Thư mục `working` chứa tư liệu nội bộ tách khỏi gói bàn giao.

### Các lệnh đồng bộ

| Lệnh | Hành vi |
|---|---|
| `discover` | Đọc ba chỉ mục và hai RSS. `--probe` cập nhật sổ nguồn. Lưu URL mới, thay đổi và URL vắng mặt để rà lại. |
| `sync --incremental` | Kiểm tra hồ sơ cấu hình và hồ sơ theo dõi. Dùng lại nội dung chưa quá hạn. Chỉ phân tích phần thay đổi. |
| `sync --all` | Đối soát toàn bộ danh sách theo dõi, mặc định làm mới từ mạng. `--all --offline` đối chiếu toàn bộ từ bộ nhớ đệm. |
| `check-updates` | Đọc lại chỉ mục trước khi đồng bộ. Có thể dùng `--number 11/2026/QH16` để giới hạn việc lấy văn bản theo số hiệu. |
| `once --coverage` | Một lượt kiểm tra nguồn, đồng bộ, phân tích tác động, kiểm tra bản xuất hiện có và kết xuất trạng thái. |
| `analyze-impact` | Xử lý nốt thay đổi chờ phân tích và ghi `updates.jsonl`, `impacts.jsonl`. Cần bản nền. |
| `status` | JSON ở stdout và `checkpoints/status.json`. Phân biệt lần thử, lần thành công, lần có yêu cầu mạng, mã ảnh hưởng, nguồn cũ, lỗi, chờ duyệt và bản hoạt động. |

Các chế độ `--incremental`, `--refresh`, `--fill` và `--offline` loại trừ nhau. `--refresh` vẫn gửi điều kiện HTTP khi có ETag hoặc Last-Modified. `--fill` chỉ bổ sung tệp thiếu, `--offline` không tải qua mạng. `--ocr-public` chỉ bật trong lần gọi, cần cấu hình ở trên. `--include-discovered N` cho phép lấy tối đa N hồ sơ mới phù hợp từ Công báo và Cổng văn bản, giới hạn bằng cỡ lô. Tin của Bộ Công Thương cần chọn văn bản gốc riêng. Khi thiếu bằng chứng, đầu mối ở `review_queue/discovery.json`.

Dùng `--help` cho từng lệnh. Mã thoát `0` biểu thị lệnh hoàn tất, `1` là lỗi thực thi, `2` gồm lỗi tham số, lỗi từng phần hoặc chờ phân tích. Kiểm tra `failures`, `errors`, `analysis.pending` và nhật ký. Một lượt chạy thành công từ cache không chứng minh nguồn bên ngoài đang hoạt động.

## 4. Thẩm tra và đóng gói

```sh
python -m regulatory_pipeline export
python -m regulatory_pipeline validate --raw
python -m regulatory_pipeline index
python -m scripts.workbook
python -m validation.workbook
python -m regulatory_pipeline stage
python -m pytest -q
```

- `export` lấy hồ sơ đã đọc, kiểm tra nguồn, dựng bản tách biệt, kiểm tra khóa và toàn vẹn trước khi đổi thư mục. Trùng dấu vân tay đầu vào sẽ tái dùng. `--force` dựng lại dù cùng đầu vào. `--allow-incomplete` chỉ dùng trong vùng thử riêng khi chấp nhận thiếu hồ sơ và phải đọc `missing_configured_documents`. Bản nguồn khác khóa bằng chứng không tự kế thừa diễn giải cũ.
- Dữ liệu Parquet có kiểu, `metadata/schema.json` giải thích cột và khóa. JSONB lưu dưới dạng chuỗi JSON trong Parquet. CSV dùng cho rà soát, cần nhập mã làm văn bản và giữ dấu 0. Không nạp CSV đã mở rồi lưu lại bằng Excel làm dữ liệu chuẩn.
- `validate` kiểm tham chiếu, tên bảng, kiểu, khóa, khoảng thời gian, biểu thức điều kiện, mã HS, dẫn chứng, số lượng và SHA-256. `--raw` kiểm thêm tệp nguồn. `index --force` tái tạo chỉ mục FTS5 cục bộ khi lỗi. `scripts.workbook` ghi tệp cạnh thư mục dữ liệu và thay bản sổ cùng tên. Luôn giữ bản làm việc của chuyên gia riêng.
- `python schema.py` sinh lại DBML cạnh thư mục mã nguồn. Tệp chuẩn dùng chú thích `// CHECK` để tương thích bộ đọc DBML cũ. `python schema.py --native-checks` đưa bản có khối `checks` cho DBMLv2 ra stdout, gồm 12 ràng buộc bổ sung. Kiểm tra lại trước khi áp dụng vào cơ sở dữ liệu riêng.
- `stage` hoặc `stage --path "$REG_OUT"` sao chép theo SHA-256 của manifest, đặt `PENDING_VERIFICATION`. Nếu không đặt `REG_OUT`, dùng `stage`. Không sửa trực tiếp tệp đã đưa vào `state/releases`.

### Phê duyệt có người chịu trách nhiệm

Các lệnh sau là **mẫu vận hành sau khi có quyết định của người có thẩm quyền**. Chưa chạy các lệnh phê duyệt hay kích hoạt trên dữ liệu nghiên cứu. Không dùng mã thử để ký duyệt. Khai báo biến shell theo biên bản thực, trong đó `REF` và `OLD_REF` là SHA-256 của hai manifest đã đưa vào vùng chờ. Dùng một trong hai nhánh chấp thuận hoặc từ chối. Một bản chỉ nhận quyết định một lần.

```sh
python -m regulatory_pipeline compare "$OLD_REF" "$REF"
python -m regulatory_pipeline review "$REF" --reviewer "$REVIEWER" --evidence "$EVIDENCE" --rule "$RULE_CODE" --available-on "$GO_LIVE_DATE" --accept --confirm
python -m regulatory_pipeline publish "$REF"
python -m regulatory_pipeline activate-due
python -m regulatory_pipeline resolve "$REF" --event "$EVENT_ID" --reviewer "$REVIEWER" --evidence "$RESOLUTION" --confirm
```

- `compare` liệt kê tệp thay đổi và chênh lệch số dòng. Xem thêm `review_queue/impacts.jsonl` và bản gốc. Trước khi chấp thuận, kiểm tra điều khoản, phụ lục, ngoại lệ, mã, phiên bản danh mục, thời gian chuyển tiếp và toàn bộ nhánh chứng từ. Lặp `--rule` cho từng mã quy tắc đã được duyệt. Phạm vi của quyết định chứa toàn bộ danh sách được dùng trên bản mới, không tự nối danh sách cũ.
- `--available-on` theo ngày Việt Nam, mặc định hôm nay. `publish` đổi con trỏ cục bộ trong giao dịch, hoặc chuyển sang `SCHEDULED` nếu chưa đến ngày. `activate-due` là bước chủ động riêng cho bản đã duyệt đến hạn. Lịch thu thập không gọi bước này. `resolve` cần bản hoạt động có chứa sửa đổi và phạm vi duyệt liên quan để gỡ chặn. Phải có bằng chứng xử lý cả tác động chưa giới hạn được.
- Từ chối một bản chờ bằng `python -m regulatory_pipeline review "$REF" --reviewer "$REVIEWER" --evidence "$EVIDENCE" --reject --confirm`. Sau khi sửa, tạo bản mới với định danh và nguồn đã cập nhật.
- Khôi phục bằng `python -m regulatory_pipeline rollback "$OLD_REF"` khi bản cũ đã được duyệt và ở trạng thái `SUPERSEDED`. Lệnh đổi con trỏ, vô hiệu kết quả cũ và mở lại các điểm chặn cần đối chiếu. Kiểm tra `status` và mẫu truy vấn ngay sau chuyển. Cơ chế này chỉ ở máy cục bộ. Sổ lưu định danh người duyệt do người vận hành nhập, chưa tích hợp xác thực tổ chức hoặc chữ ký số.

## 5. Cập nhật có kiểm soát

1. `connectors` và `collectors` chỉ tải từ máy chủ được cấu hình, giữ siêu dữ liệu HTTP và tệp theo SHA-256. Ba nguồn có chỉ mục và hai liên kết cố định. Không suy luận bãi bỏ khi trang lỗi hoặc một mục vắng khỏi danh sách. Dùng hồ sơ bổ sung có phép nếu nguồn yêu cầu đăng nhập.
2. `parsers` đọc tài liệu, tách bảng, giữ ngữ cảnh và phần có dấu hiệu lỗi bố cục. `normalization/structure.py` định địa chỉ theo tệp, trang, bảng và phân cấp. `normalization/graph.py` lưu liên hệ được chỉ định tách khỏi dẫn chiếu đơn thuần.
3. `change_detection` so sánh mã kiểm tra, dữ liệu chuẩn hóa, mốc thời gian và từng nút của văn bản. Trong khi chưa xác định ảnh hưởng, khóa câu trả lời đã lưu. `impact_analysis` theo các quan hệ trực tiếp, gián tiếp, ngoại lệ và dòng hàng. Khi có đủ căn cứ mới thu hẹp phần cần kiểm tra. Không tự coi sửa chữ là thay đổi nghĩa pháp lý đã xác minh.
4. `mapping` kiểm phiên bản, biểu thức, tập mã hợp lệ, bằng chứng và điều kiện. Với tài liệu mới hoặc khác bản khóa, xem `review_queue/candidates`. Cập nhật cấu hình hồ sơ, địa chỉ nguồn, chính sách, điều kiện và các ca thử trong một phiên bản riêng. Không chỉ thay dấu băm trong `config/evidence_lock.json`. Đối chiếu lại chỉ dẫn ngoại lệ, bản gốc và các quy tắc phụ thuộc trước khi lập bản mới.
5. `normalization/release.py` lưu bản cũ vào `archives` khi thay bản nghiên cứu đã kiểm tra. `state/ledger.sqlite` lưu các lần quan sát, cập nhật, phụ thuộc, bản đã đóng gói và lịch sử thao tác. `retrieval` dùng SQL, FTS5, quan hệ và đánh giá điều kiện. Đăng ký phụ thuộc bộ đệm bằng `Ledger.register_cache`, gọi `cache_valid` trước khi dùng lại. Chưa sinh embedding.

### Lịch và tài nguyên

Xem [chính sách](config/policy.json), [mẫu cron](scheduling/cron.example) và xem trước bằng `python -m scheduling.calendar_job`. Cấu hình bàn giao `schedule_enabled=false`. `python -m scheduling.calendar_job --run` chỉ thực hiện một lượt nếu lịch được bật và đến kỳ. Hiện không có tác vụ nền. Khi được ủy quyền riêng, người vận hành đặt đường dẫn tuyệt đối đúng cho môi trường Python và thư mục chạy, kiểm tra hỗ trợ `CRON_TZ` của hệ điều hành, rồi mới bật lịch đã thống nhất.

| Thông số | Mặc định |
|---|---|
| Múi giờ và mốc mẫu | Asia/Ho_Chi_Minh, 06 giờ 15 mỗi ngày. |
| Tần suất | Chỉ mục và hồ sơ 24 giờ, đối soát 7 ngày, kiểm tra bản xuất mỗi 30 ngày. |
| Ngân sách | 480 lượt cho một bộ thu, lô 100 hồ sơ, tối đa 2 luồng, tối thiểu 1,1 giây mỗi máy chủ. Lịch đề nghị xét thêm tối đa 12 hồ sơ mới mỗi lượt. |
| Lỗi | Tối đa 3 lần thử, tăng khoảng chờ từ 1,5 giây, thời hạn kết nối 12 giây và đọc 55 giây. Giới hạn mỗi tệp 95.000.000 byte. Lượt thăm dò nguồn có cấu hình riêng. |
| Cảnh báo | Ngưỡng cũ 72 giờ. Mức HIGH trở lên ghi `logs/local_alerts.jsonl`. Không gửi ra ngoài. Ngân sách LLM bằng 0. |

## 6. Khôi phục và kiểm thử

| Hiện tượng | Khắc phục và xác minh |
|---|---|
| Mất mạng, 403, 429, lỗi chứng chỉ | Giữ bản đã lưu. Đợi thời hạn cho phép, chạy `sync --fill` cho tệp thiếu hoặc `check-updates --refresh --number "$NUMBER"` khi được truy cập lại. Không bỏ xác minh TLS hay vượt kiểm soát. |
| Tải dang dở | Giữ `interim/http` với `.part` và `.partmeta`. Bộ thu nối tiếp khi máy chủ hỗ trợ phạm vi và có định danh bản hợp lệ. Khi thiếu bằng chứng, tải lại an toàn. |
| Lỗi OCR hoặc phân tích | Xem `logs/parse_errors.jsonl`, xác minh tệp nguồn và ngôn ngữ. Thử lại `sync --offline --ocr-public --number "$NUMBER"` rồi `analyze-impact`. Không gỡ chặn thủ công chỉ vì đọc lại được tệp. |
| Tiến trình bị ngắt | Giữ nguyên `state`, `checkpoints` và dữ liệu thô. Khi tiến trình cũ đã kết thúc, chạy lại cùng lệnh. Khóa tệp tự giải phóng. Rà `status`, bản ghi `INTERRUPTED` và số sự kiện chưa phân tích. |
| Lỗi giữa hai bước đổi thư mục | Đọc `checkpoints/refresh-*.json` và `logs/export_failures.jsonl`. Chạy lại `export` với đúng đích để phục hồi bản cũ nếu đích bị thiếu. Nếu cần, dựng ở đích trống và đối chiếu trước khi thay. |
| Bản xuất hoặc chỉ mục hỏng | Dùng bản lưu có manifest nguyên vẹn, kiểm `validate --raw` khi có tệp gốc, rồi `index --force`. Không sửa SHA để vượt kiểm tra. Bản được duyệt đã lưu độc lập trong sổ phiên bản. |
| Đổi danh mục HS | Tạo bộ tham chiếu và phiên bản mới tách biệt. Phân tích tách, gộp và tương quan theo căn cứ chính thức. Chạy lại các phép mở rộng phạm vi, kiểm thử và rà soát chênh lệch. |

Sao lưu đồng bộ `raw`, `interim`, `SOURCE_REGISTRY.json`, `checkpoints`, `logs`, `state`, `review_queue` và `archives` khi không còn luồng ghi. Với SQLite đang mở, dùng cơ chế backup của SQLite. Giữ quyền đọc theo phạm vi nội bộ và khôi phục đúng đường dẫn các bản đã lưu. Không ghi đè bản gốc Phase 1 và 2A.

```sh
python -m pytest -q -m 'not snapshot'
python -m pytest -q -m snapshot
python -m pytest -q
python -m validation.workbook
```

Các bài thử không gọi dịch vụ ngoài. Kiểm thử bản xuất cần dữ liệu kèm theo và tham chiếu của dự án. Kiểm thử thay đổi, phê duyệt, giao dịch và quay lui dùng thư mục tạm. Kiểm tra trực tuyến riêng được ghi trong [báo cáo](../Regulatory_Report.md). Khi thay phiên bản, cập nhật số liệu kỳ vọng có căn cứ trước khi xem kết quả hồi quy.

