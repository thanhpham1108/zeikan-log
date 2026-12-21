# ZEIKAN · Decision Engine 1.0.0

Bản tham chiếu Phase 2C chạy cục bộ. Tất cả kết quả mang nhãn `NO_CUSTOMS_CLEARANCE`. Chỉ dùng hồ sơ giả lập để trình diễn. Dữ liệu, mã nguồn và nhật ký ở máy người dùng. Bộ máy không gọi LLM.

## Khởi động

Từ thư mục `phases/phase_2c/deliverables/Decision_Engine`, dùng Python 3.12. Để nguyên cấu trúc thư mục dự án. Chỉ cần một lần cài các phụ thuộc vào môi trường tách biệt.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install ".[test]"
export ZEIKAN_PROJECT_ROOT="$(cd ../../.. && pwd)"
export ZEIKAN_ARCHIVE="$(mktemp -d)/decisions.sqlite3"
```

Có thể đặt `PYTHONPATH=src` khi chạy từ mã nguồn trong môi trường đã có các gói ghi ở pyproject.toml. Gói cài đặt chứa schema, quy tắc và cấu hình. Chế độ nghiên cứu đọc thêm `deliverables/Data_Dictionary.xlsx`, `vietnam-hs-codes` và `phase_2b/deliverables/Regulatory_Dataset` từ thư mục `phases/` (giá trị của `ZEIKAN_PROJECT_ROOT`). Xem đường dẫn và SHA-256 tại [pins.json](config/pins.json). Không sao chép tài sản nguồn sang môi trường công cộng.

## Kiểm thử bằng một lệnh

```sh
python -m pytest -q
```

Chạy lệnh từ Decision_Engine. pytest tìm bộ kiểm thử cùng cấp tại [Test_Suite](../Test_Suite). Bộ đầy đủ cần bản xuất gốc. Khi chỉ có thư mục Phase 2C, có thể chạy riêng kho thử nghiệm.

```sh
python -m decision_engine evaluate --fixture ../Test_Suite/fixtures/repository.json --input ../Test_Suite/fixtures/case.json --summary
```

## Trình diễn trong ba phút

```sh
python -m decision_engine validate --input examples/import_case.json
python -m decision_engine checklist --input examples/shipment.json
python -m decision_engine calculate --input examples/tax_case.json --summary
DECISION_ID=$(python -m decision_engine evaluate --input examples/shipment.json | python -c 'import json,sys; print(json.load(sys.stdin)["decision_id"])')
python -m decision_engine explain --decision-id "$DECISION_ID"
python -m decision_engine replay --decision-id "$DECISION_ID" --summary
python -m decision_engine reevaluate --decision-id "$DECISION_ID" --events examples/events.json --summary
```

- Hồ sơ nhập có mã 01012100. Xem `missing_attributes` và tra `fact_trace` để hỏi dữ kiện cụ thể. Các trường chưa biết về đặc tính hàng không được coi là sai.
- Lô xuất có hai hóa đơn bằng hai đồng tiền. Xem `shipment_checklist` và `covered_by`. Liên kết D1 cho A và B có xác nhận giả lập trên cùng yêu cầu. Không cộng USD với EUR.
- Ví dụ tính tiền cho 2.819,6 VND trước làm tròn. Tất cả định mức và đối tượng chịu thuế đều do ca thử đặt ra. Để xem trung gian, bỏ `--summary`.
- Mã thoát 0 nghĩa là đã xử lý yêu cầu. Kết quả nghiệp vụ nằm trong `overall_status`. Mã 2 dùng cho lỗi đầu vào, tra cứu hoặc kiểm tra bản dữ liệu. Thông báo ghi vào stderr.
- `explain` chỉ đọc bản cũ. `replay` tái hiện bằng cùng mã thực thi, đầu vào, phiên bản và sự kiện. `reevaluate` dùng kho hiện tại. Tệp sự kiện minh họa ca sửa đổi một phần, chỉ có hiệu lực trong lượt CLI truyền tệp. Khi chạy tích hợp, bên gọi phải lưu và truyền đầy đủ sự kiện chưa được giải quyết.

## Kiến trúc và giao diện

[Case](schemas/case.schema.json) → [kiểm tra](src/decision_engine/validation.py) → [chọn phạm vi](src/decision_engine/applicability.py) → [chứng từ](src/decision_engine/documents.py) → [tính toán](src/decision_engine/calculations.py) → [Decision](schemas/decision.schema.json). Các mô-đun cùng nằm trong gói Python để tránh nhiều bản mã. [Registry](src/decision_engine/registry.py) kiểm tra cấu trúc, thẩm quyền, căn cứ và chu trình. [Điều kiện](src/decision_engine/conditions.py) có danh sách phép toán cho phép, giới hạn 12 tầng và 2.048 nút.

[13 hợp đồng](tool_contracts) gồm mô tả, JSON Schema, ví dụ đầu vào và kết quả thực thi, đường dẫn chứng cứ và cách báo lỗi. Gọi qua [api.py](src/decision_engine/api.py). Mọi công cụ trả toàn bộ Decision để giữ quan hệ giữa dòng hàng, tổng lô và các rủi ro. Thuộc tính `focus` của hợp đồng chỉ trường cần đọc trước. `validate_item` kiểm tra dòng tồn tại và trả lô có ngữ cảnh. Dùng một đối tượng Engine cho một bản tham chiếu.

```python
import os
from decision_engine.api import call_tool
from decision_engine.archive import Archive
from decision_engine.codec import read
from decision_engine.engine import Engine

engine = Engine(archive=Archive(os.environ["ZEIKAN_ARCHIVE"]))
first = call_tool("evaluate_shipment", {"case": read("examples/import_case.json")}, engine=engine)
next_result = call_tool("supplement_case", {
    "decision_id": first.decision_id,
    "facts": {"standard_customs_dossier": True},
}, engine=engine)
print(first.decision_id, next_result.decision_id)
print(next_result.missing_attributes[:5])
```

Dùng `facts` cho dữ kiện chung, `items[].facts` cho từng mặt hàng, `rule_facts` theo Rule ID và `scope_matches` theo scope_id. Từ điển Việt nằm tại [facts_vi.json](config/facts_vi.json). `attributes` gắn chỉ tiêu bổ sung với bảng Phase 1 và row_id. Giá trị nguồn không mặc nhiên thay trường có cấu trúc. Đường dẫn provenance phải trùng path trong fact_trace. Phân biệt không có khóa, null, chuỗi rỗng, false, số 0, UNKNOWN và NOT_APPLICABLE. Tiền và lượng dùng chuỗi thập phân hoặc số nguyên, mã HS giữ số 0 đầu.

`legal_effective_date` là ngày nghiệp vụ, `evaluation_date` là ngày đánh giá do hệ thống gọi cấp. `knowledge_at` có múi giờ. Bản chụp này không tái tạo đầy đủ thế giới thông tin trước lúc chốt. Kỳ tham chiếu gồm ngày đầu và loại ngày cuối. Chứng từ còn hiệu lực hết ngày expires_on. Dùng `domains` để thu hẹp yêu cầu, vẫn giữ cảnh báo cấm và giấy phép. Bỏ tham số này để tra toàn bộ miền hiện có. Đừng dùng tổng số dữ kiện thiếu làm danh sách câu hỏi bắt buộc cho mọi lô.

## Cập nhật và lưu vết

- [repositories](src/decision_engine/repository.py) hỗ trợ Parquet, kho giả lập và `Snapshot(PostgresRepository(connection))` với kết nối psycopg sạch, tài khoản đọc và search_path đã kiểm soát. Bảng 2A dùng stage_hs_codes và stage_sources, các bảng 2B giữ tên nguồn. Đối chiếu nội dung theo FIELDS, đọc trong một giao dịch REPEATABLE READ. Không có lệnh ghi lên Neon.
- Dùng `engine.update(*from_phase2b(event, impacts, engine.snapshot))` với bộ chuyển đổi [updates.py](src/decision_engine/updates.py). Cập nhật trả mã các quyết định cần xét lại. Gọi `engine.reevaluate(key)` trên kho đã lưu. Sự kiện lạ được xử lý thận trọng. Dùng `activate` để đổi bản đã kiểm tra, `rollback` để lùi một bước trong tiến trình. Phải giữ gói cũ để chạy lại sau khi khởi động lại. Nếu đổi bản giữa lần đánh giá, kết quả bị từ chối.
- Archive lưu bản đầu vào và kết quả có kiểm tra nội dung. `record_review` ghi thêm ý kiến theo vị trí trong review_queue, không sửa quyết định hoặc cấp thẩm quyền. Nhật ký SQLite cục bộ không mã hóa và không chống quản trị viên thay đổi. Chỉ chạy trên máy riêng được kiểm soát. Bản mẫu không xác thực danh tính người xác nhận, nguồn tỷ giá hoặc chữ ký. Dịch vụ tích hợp phải kiểm soát quyền và thời hạn lưu trước khi nhận hồ sơ thực.
- Chạy `python ../Test_Suite/benchmarks/bench.py` để đo lại. Lệnh ghi kết quả vào ../Test_Suite/reports/benchmark.json. Tệp [coverage.json](../Test_Suite/reports/coverage.json) ghi trạng thái theo mã phiên bản trong đợt kiểm thử đã bàn giao.

Xem [báo cáo](../Phase_2C_Report.md) để biết phạm vi bằng chứng và các giới hạn trước khi tích hợp.
