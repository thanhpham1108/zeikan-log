---
pretty_name: Vietnam HS Codes — internal reference
language:
- vi
- en
license: unknown
tags:
- customs
- vietnam
- reference-data
configs:
- config_name: hs_codes
  data_files:
  - split: reference
    path: data/processed/hs_codes.parquet
- config_name: hierarchy
  data_files:
  - split: reference
    path: data/processed/hierarchy.parquet
- config_name: notes
  data_files:
  - split: reference
    path: data/processed/notes.parquet
- config_name: sources
  data_files:
  - split: reference
    path: data/processed/sources.parquet
---
# Vietnam HS Codes · tài liệu nội bộ 1.0.0

**Không tải toàn thư mục lên mạng.** [Gói ứng viên](huggingface_release/README.vi.md) chỉ có dữ kiện nguồn. Chưa công bố.

## Mục tiêu và căn cứ

Danh mục Việt – Anh giúp tra cứu mã, duyệt cây, tìm kiếm nhiều ngôn ngữ, đối chiếu phiên bản và liên kết căn cứ cho từng dòng hàng. Nhãn “Loại khác” cần đọc trong nhánh cha. Bộ dữ liệu không quyết định mã pháp lý, thuế suất hay chứng từ cần nộp. Không có bảo chứng chính thức. Cùng tiền tố sáu số vẫn có thể khác dòng ở cấp quốc gia.

[Thông tư 31/2022/TT-BTC](https://congbao.chinhphu.vn/van-ban/thong-tu-so-31-2022-tt-btc-37431.htm) ngày 08/06/2022, Phụ lục I, HS 2022, AHTN 2022. Dùng từ 30/12/2022 sau [khoảng ngưng hiệu lực](https://mof.gov.vn/phap-luat-tai-chinh/van-ban-moi/mofucm260556). Ngày kết thúc trống khi chưa có căn cứ tại mốc nghiên cứu 20/12/2026. Kiểm tra lại theo ngày giao dịch. Xem [căn cứ](research/nomenclature_reference.md), [nguồn](research/source_inventory.xlsx) và [mã băm](metadata/source_manifest.json).

## Cấu trúc và cách dựng

Mỗi cấu hình chỉ có tập reference. Parquet là bản chuẩn, CSV và JSONL dùng UTF-8. hs_codes có 11.414 dòng tám số khóa theo quốc gia, phiên bản và mã. hierarchy có 16.877 nút gồm cả lá. notes có 140 vị trí khối chú giải và quy tắc, không có toàn văn. sources có 39 tệp, gồm hai tệp đối chiếu.

Đọc ô song ngữ theo thứ tự từ 18 bản DOC Công báo, lưu đoạn gốc tại data/interim. Nối bốn đoạn do ô rỗng, nhận diện tiêu đề tiếp trang, chuẩn NFC và khoảng trắng, tách gạch ngang để xác định độ sâu. Dựng cây theo phần, chương, phân chương, thứ tự và gạch đầu dòng. Nút không mã đánh thứ tự trong cha. Mô tả lá giữ các điều kiện, đường dẫn và chuỗi tìm kiếm là dữ liệu dẫn xuất. OFFICIAL cho biết tiếng Anh có trong phụ lục cùng dòng. Không dịch máy, chưa thẩm định riêng từng thuật ngữ.

21 phần, 97 vị trí chương kể cả 77 dự phòng, 33 phân chương, 2.273 nhóm không mã, 1.228 tiền tố nhóm và 5.612 tiền tố HS6. PRINTED là hàng in riêng (1.059 nhóm và 1.980 phân nhóm). TERMINAL_SCOPE, HEADING_SCOPE và UNCODED_SCOPE chỉ nút lá, nhóm bốn số hoặc nhóm không mã có cùng tập dòng bên dưới. Không chèn dòng giả. Tiền tố 480429 có hai dòng con.

Ví dụ VN:VN-TT31-2022:01012100 mang mã 0101.21.00, “Loại thuần chủng để nhân giống” và “Pure-bred breeding animals”. Đường dẫn năm nút xác định nhóm ngựa. GAZ-41004 đoạn 36 và PDF GAZ-41003 trang 4.

## Kiểm tra và giới hạn

Tập 11.414 mã trùng tập mã cột Việt PDF cùng hai bảng kiểm năm 2026. Đủ hai ngôn ngữ, đường dẫn và vị trí DOC/PDF cho mọi dòng. 16.856 cạnh có cha hợp lệ. [Chất lượng](reports/quality_report.md), [độ phủ](reports/coverage_report.xlsx), [tra cứu](reports/retrieval_readiness.md). Chưa rõ quy ước thống kê 4.084. Mã 53012100 trống đơn vị Việt, dùng kg từ cột Anh có đánh dấu. Chưa có mẫu số cho chú giải. Thuật ngữ pháp lý và từ chung ở cấp cha gây thiên lệch khi tra tên thương mại. Hai bản Hòn Gai cùng nguồn. Chưa có nhãn chuyên gia hoặc mô hình ngữ nghĩa.

## Tra cứu tại chỗ · thử nghiệm 1.1

[Báo cáo tìm kiếm](reports/retrieval_readiness.md) so cách tính BM25 trên cả đường dẫn với cách tính theo từng nút. Tám câu tiếng Việt vẫn giữ nguyên cách diễn đạt, có ghi rõ thông tin cần bổ sung và chưa gán nhãn mã đúng. Dùng danh sách ứng viên để xem lại trang nguồn. Các chỉ số tìm lại dòng có sẵn chưa đánh giá được hàng mới.

Dùng `python scripts/retrieval.py --language en 0101.21.00` để xem đường dẫn tiếng Anh và `python scripts/retrieval.py --prefix 0101 "loại khác"` để tìm trong một phạm vi. Thêm `--baseline` cho câu tra chữ không giới hạn tiền tố để xem cách xếp hạng ban đầu. Chạy không kèm câu hỏi để dựng lại báo cáo. Toàn bộ bước này chạy cục bộ, không dùng hồ sơ khách hàng.

## Quyền sử dụng và bảo trì

Chưa có dòng hàng nào được duyệt tái phân phối. Giữ nội bộ các tệp, bản dịch và đường dẫn. Chưa cấp quyền mở cho dữ liệu hay mã phần mềm. Xem [đánh giá quyền](research/redistribution_assessment.md). Trích dẫn “Vietnam HS Codes, bản nội bộ 1.0.0, VN-TT31-2022”, kèm Thông tư 31, số Công báo và trang, dẫn Thông tư 72 khi nói về hiệu lực. [Lịch sử](CHANGELOG.md) và [phiên bản](metadata/version_manifest.json) tách bản dữ liệu, nguồn, ngôn ngữ và quy trình. Mỗi lần cập nhật kiểm tra văn bản mới, dựng thư mục riêng và giữ bản cũ. Không có lịch tự chạy.

## Rebuild / Dựng lại

Python 3.12, curl, working directory phases/vietnam-hs-codes. Từ thư mục dự án, dùng môi trường riêng.

```sh
uv venv --python 3.12 .venv
uv pip install -p .venv/bin/python -r requirements.lock
source .venv/bin/activate
python scripts/run.py --all --offline
python -m pytest -q
python scripts/check_updates.py
python scripts/compare_versions.py data/processed data/processed
python scripts/retrieval.py "mat ong"
```

Use --offline with the pinned raw snapshot. Only if permitted, omit --offline to fetch missing public attachments with curl. Changed bytes stop the build. Do not run optimized Python. The numbered order is download_sources, inspect_sources, extract, normalize, build_hierarchy, enrich_descriptions, references, export, validate_dataset, retrieval, workbooks and package_data (each under scripts with .py extension). The public projection follows validation. Research Markdown records manual evidence. No translation step is needed. For a new edition use a separate working copy with fresh data and version identifiers. Review parser layout, hashes, date and reference counts first.

Giữ --offline khi có đủ tệp gốc. Chỉ bỏ cờ này nếu được phép tải các tệp còn thiếu. Thay đổi mã băm sẽ dừng chạy. Các bước trên có thể chạy lẻ bằng Python. Không cần dịch máy. Mỗi kỳ mới thay hồ sơ nguồn, mốc hiệu lực, số chuẩn, kiểm tra bố cục và dựng trong bản sao riêng.

```python
from datasets import load_dataset
from pathlib import Path
import pyarrow.parquet as pq
table = pq.read_table("data/processed/hs_codes.parquet", filters=[("hs_code", "=", "01012100")])
print(table["full_description_vi"][0].as_py())
lines = load_dataset(str(Path.cwd()), name="hs_codes", split="reference")
print(lines[0]["hs_code"])
```

### PostgreSQL / Neon

Use a fresh, authorized staging schema and psql from this folder. Inspect the generated commands before connecting. Dùng schema thử trống đã được cấp quyền, xem lệnh trước khi chạy. Không ghi thông tin đăng nhập vào dự án.

```sh
python scripts/postgres_import.py
python scripts/postgres_import.py | psql -X "$DATABASE_URL"
```

Client-side `\copy` reads CSV in column order. Codes are text, lists are JSON arrays in jsonb, dates ISO and unquoted empty values NULL. In Excel import via Data → From Text/CSV, use UTF-8 and force codes and identifiers to Text before loading. Trong Excel chọn Dữ liệu → Từ văn bản/CSV và đặt kiểu văn bản cho mã trước khi nạp. Tránh mở CSV bằng nhấp đúp.

### Updates / Cập nhật

`python scripts/check_updates.py --online` optionally compares previously authorized URLs once and quarantines different bytes under data/pending. No automatic promotion. This cannot discover new laws. Compare two processed folders using compare_versions.py OLD NEW. Optional --concordance CSV columns are old_code,new_code,operation,evidence. Use split, merge or rename only after independent verification. Evidence must be supplied by the maintainer. A changed hash or group ordinal can reflect layout alone.

Chế độ online tùy chọn chỉ so các URL cũ một lần. Không tự thay bản dữ liệu và không phát hiện văn bản mới ngoài danh sách. Khi so hai kỳ chỉ xác nhận tách, gộp, đổi tên bằng bảng đối chiếu có chứng cứ. Kiểm tra lại số thứ tự nhóm vì bố cục có thể đổi.

## Từ điển trường

### hs_codes

| Field | Type | Nullable | Definition · derivation | Constraints |
|---|---|---|---|---|
| `record_id` | string | False | Định danh phiên bản của dòng hàng · VN + phiên bản + mã | Duy nhất trong hs_codes |
| `country_code` | string | False | Quốc gia áp dụng · ISO 3166-1 alpha-2 | VN |
| `hs_code` | string | False | Mã hàng chuẩn hóa · Giữ chữ số, bỏ dấu phân cách | Chuỗi ASCII 8 số ở hs_codes, 2/4/6/8 tại nút có mã |
| `hs_code_formatted` | string | False | Mã trình bày · Nhóm 4.2.2 | Bỏ dấu chấm phải thu lại mã chuẩn |
| `section_id` | string | False | Phần của danh mục · Tiêu đề phần | Số La Mã I–XXI |
| `chapter_code` | string | False | Mã chương · Tiền tố mã 8 số | 2 chữ số |
| `heading_code` | string | False | Mã nhóm · Tiền tố mã 8 số | 4 chữ số |
| `subheading_code` | string | False | Mã phân nhóm · Tiền tố mã 8 số | 6 chữ số |
| `node_id` | string | False | Nút trong cây in gốc · Phiên bản + mã, nhãn La Mã hoặc số thứ tự nhóm trong nút cha | Tra cứu trong hierarchy. Quy tắc toàn cục không có nút |
| `parent_node_id` | string | False | Nút cha trực tiếp · Tiêu đề và ngăn xếp độ sâu gạch ngang | Cha có trước, khác chính nó. Gốc để trống |
| `hierarchy_node_ids` | list[string] | False | Đường dẫn định danh nút · Lần theo cha rồi đảo thứ tự | Từ phần tới mã hàng, không lặp |
| `heading_basis` | string | False | Cách xác định phạm vi nhóm · Dựa trên tập dòng và mã in | PRINTED, TERMINAL_SCOPE, HEADING_SCOPE hoặc UNCODED_SCOPE |
| `heading_node_id` | string | False | Nút biểu thị phạm vi nhóm · Nút in hoặc nút cùng tập hậu duệ | Trên đường dẫn dòng. Đọc cùng heading_basis |
| `heading_description_vi` | string | False | Mô tả phạm vi nhóm tiếng Việt · Nút heading_node_id | Xem heading_basis, có thể là nhãn dòng |
| `heading_description_en` | string | False | Mô tả phạm vi nhóm tiếng Anh · Nút heading_node_id | Xem heading_basis, có thể là nhãn dòng |
| `subheading_basis` | string | False | Cách xác định phạm vi phân nhóm · Dựa trên tập dòng và mã in | PRINTED, TERMINAL_SCOPE, HEADING_SCOPE hoặc UNCODED_SCOPE |
| `subheading_node_id` | string | False | Nút biểu thị phạm vi phân nhóm · Nút in hoặc nút cùng tập hậu duệ | Trên đường dẫn dòng. Đọc cùng subheading_basis |
| `subheading_description_vi` | string | False | Mô tả phạm vi phân nhóm tiếng Việt · Nút subheading_node_id | Xem subheading_basis, có thể là nhãn cùng phạm vi |
| `subheading_description_en` | string | False | Mô tả phạm vi phân nhóm tiếng Anh · Nút subheading_node_id | Xem subheading_basis, có thể là nhãn cùng phạm vi |
| `section_description_vi` | string | False | Tên phần tiếng Việt · Nút đầu đường dẫn | Khớp phần |
| `chapter_description_vi` | string | False | Tên chương tiếng Việt · Nút chương | Khớp chương |
| `description_vi` | string | False | Mô tả nguyên nghĩa tiếng Việt · Từ ô gốc, bỏ gạch phân cấp và chuẩn NFC | Giữ ngoại lệ, ngưỡng và dấu SEN |
| `hierarchy_path_vi` | list[string] | False | Đường dẫn ngữ nghĩa tiếng Việt · Danh sách mô tả theo cây gốc | Cùng chiều dài danh sách mã nút |
| `full_description_vi` | string | False | Mô tả có ngữ cảnh tiếng Việt · Nối đường dẫn bằng > | Nội dung dẫn xuất |
| `search_text_vi` | string | False | Chuỗi tìm kiếm tiếng Việt · Mã chuẩn, mã trình bày, đường dẫn | Không thêm từ khóa suy đoán |
| `section_description_en` | string | False | Tên phần tiếng Anh · Nút đầu đường dẫn | Khớp phần |
| `chapter_description_en` | string | False | Tên chương tiếng Anh · Nút chương | Khớp chương |
| `description_en` | string | False | Mô tả nguyên nghĩa tiếng Anh · Từ ô gốc, bỏ gạch phân cấp và chuẩn NFC | Giữ ngoại lệ, ngưỡng và dấu SEN |
| `hierarchy_path_en` | list[string] | False | Đường dẫn ngữ nghĩa tiếng Anh · Danh sách mô tả theo cây gốc | Cùng chiều dài danh sách mã nút |
| `full_description_en` | string | False | Mô tả có ngữ cảnh tiếng Anh · Nối đường dẫn bằng > | Nội dung dẫn xuất |
| `search_text_en` | string | False | Chuỗi tìm kiếm tiếng Anh · Mã chuẩn, mã trình bày, đường dẫn | Không thêm từ khóa suy đoán |
| `unit` | string | False | Đơn vị dùng để tra cứu · Ưu tiên ô Việt, nếu trống lấy ô Anh | Xem unit_basis và ô gốc. Không tính quy đổi |
| `unit_basis` | string | False | Cột của đơn vị tra cứu · Theo nguồn có dữ liệu | VI hoặc EN |
| `hs_edition` | string | False | Phiên bản HS · Phụ lục II và hồ sơ tham chiếu | HS 2022 |
| `ahtn_edition` | string | False | Phiên bản AHTN · Phụ lục I | AHTN 2022 |
| `is_active` | bool | False | Thuộc tập tham chiếu tại ngày chốt · So với mốc phiên bản và kỳ nghiên cứu | Không khẳng định hiệu lực tương lai |
| `unit_vi` | string | True | Đơn vị tiếng Việt · Cột tương ứng, chuẩn Unicode và khoảng trắng | Không tự sửa ký hiệu |
| `unit_en` | string | False | Đơn vị tiếng Anh · Cột tương ứng, chuẩn Unicode và khoảng trắng | Không tự sửa ký hiệu |
| `nomenclature_version` | string | False | Phiên bản pháp lý của danh mục · Khóa nội bộ gắn TT31 | VN-TT31-2022 |
| `translation_type` | string | False | Nguồn gốc cột tiếng Anh · Cột English trong chính phụ lục | OFFICIAL, không dịch máy |
| `translation_source` | string | False | Căn cứ tiếng Anh · Cùng dòng của bản DOC | Bằng source_id |
| `translation_version` | string | False | Kỳ ngôn ngữ Anh · Cùng kỳ danh mục | VN-TT31-2022 |
| `translation_status` | string | False | Kiểm tra cặp song ngữ · Đối chiếu cấu trúc dòng | BILINGUAL_ANNEX, chưa thẩm định từ ngữ độc lập |
| `effective_from` | date | False | Ngày bắt đầu áp dụng · TT31 và ngưng hiệu lực TT72 | 2022-12-30 |
| `effective_to` | date | True | Ngày áp dụng cuối cùng nếu đã biết · Văn bản thay thế có hiệu lực | Trống khi chưa rõ. Không trước ngày bắt đầu |
| `source_id` | string | False | Mã tệp nguồn · Danh sách tệp có dấu kiểm tra | Khóa sources |
| `source_location` | string | False | Vị trí dữ liệu · Số đoạn Word tính từ 1, ngăn bằng hai ký tự BEL | Đoạn hoặc khoảng gồm cả hai đầu |
| `source_order` | int64 | False | Thứ tự nút trong Phụ lục I · Thứ tự phát hành rồi thứ tự đoạn | Số nguyên dương, duy nhất trong cây |
| `pdf_id` | string | False | Bản PDF cùng kỳ Công báo · Ghép cặp theo kỳ | Khóa sources |
| `pdf_page` | int64 | False | Trang PDF có mã dòng · Đối chiếu cột mã phía Việt | Từ 1, trong số trang tệp |
| `verification_status` | string | False | Tình trạng kiểm tra · Kiểm tra trích xuất và mã | DUAL_CODE_CHECKED, SOURCE_TRANSCRIBED hoặc LOCATOR_ONLY |

### hierarchy

| Field | Type | Nullable | Definition · derivation | Constraints |
|---|---|---|---|---|
| `node_id` | string | False | Nút trong cây in gốc · Phiên bản + mã, nhãn La Mã hoặc số thứ tự nhóm trong nút cha | Tra cứu trong hierarchy. Quy tắc toàn cục không có nút |
| `parent_node_id` | string | True | Nút cha trực tiếp · Tiêu đề và ngăn xếp độ sâu gạch ngang | Cha có trước, khác chính nó. Gốc để trống |
| `hierarchy_depth` | int64 | False | Số cạnh từ nút phần · Dài đường dẫn trừ 1 | Gốc bằng 0, con bằng cha + 1 |
| `node_type` | string | False | Kiểu nút in · Vị trí, nhãn, độ dài mã | section, chapter, reserved, subchapter, heading, subheading, group, line |
| `subchapter_label` | string | True | Số phân chương trong chương · Nhãn PHÂN CHƯƠNG | La Mã, chỉ tại subchapter |
| `hs_code` | string | True | Mã hàng chuẩn hóa · Giữ chữ số, bỏ dấu phân cách | Chuỗi ASCII 8 số ở hs_codes, 2/4/6/8 tại nút có mã |
| `section_id` | string | False | Phần của danh mục · Tiêu đề phần | Số La Mã I–XXI |
| `description_vi` | string | False | Mô tả nguyên nghĩa tiếng Việt · Từ ô gốc, bỏ gạch phân cấp và chuẩn NFC | Giữ ngoại lệ, ngưỡng và dấu SEN |
| `description_en` | string | False | Mô tả nguyên nghĩa tiếng Anh · Từ ô gốc, bỏ gạch phân cấp và chuẩn NFC | Giữ ngoại lệ, ngưỡng và dấu SEN |
| `dash_depth` | int64 | False | Số gạch ngang đầu mô tả · Đếm dấu trước chữ đầu tiên | Khớp hai cột ngôn ngữ |
| `unit_vi` | string | True | Đơn vị tiếng Việt · Cột tương ứng, chuẩn Unicode và khoảng trắng | Không tự sửa ký hiệu |
| `unit_en` | string | True | Đơn vị tiếng Anh · Cột tương ứng, chuẩn Unicode và khoảng trắng | Không tự sửa ký hiệu |
| `source_id` | string | False | Mã tệp nguồn · Danh sách tệp có dấu kiểm tra | Khóa sources |
| `source_location` | string | False | Vị trí dữ liệu · Số đoạn Word tính từ 1, ngăn bằng hai ký tự BEL | Đoạn hoặc khoảng gồm cả hai đầu |
| `source_order` | int64 | False | Thứ tự nút trong Phụ lục I · Thứ tự phát hành rồi thứ tự đoạn | Số nguyên dương, duy nhất trong cây |
| `pdf_id` | string | False | Bản PDF cùng kỳ Công báo · Ghép cặp theo kỳ | Khóa sources |
| `pdf_page` | int64 | True | Trang PDF có mã dòng · Đối chiếu cột mã phía Việt | Từ 1, trong số trang tệp |
| `nomenclature_version` | string | False | Phiên bản pháp lý của danh mục · Khóa nội bộ gắn TT31 | VN-TT31-2022 |
| `translation_type` | string | False | Nguồn gốc cột tiếng Anh · Cột English trong chính phụ lục | OFFICIAL, không dịch máy |
| `translation_source` | string | False | Căn cứ tiếng Anh · Cùng dòng của bản DOC | Bằng source_id |
| `translation_version` | string | False | Kỳ ngôn ngữ Anh · Cùng kỳ danh mục | VN-TT31-2022 |
| `translation_status` | string | False | Kiểm tra cặp song ngữ · Đối chiếu cấu trúc dòng | BILINGUAL_ANNEX, chưa thẩm định từ ngữ độc lập |
| `verification_status` | string | False | Tình trạng kiểm tra · Kiểm tra trích xuất và mã | DUAL_CODE_CHECKED, SOURCE_TRANSCRIBED hoặc LOCATOR_ONLY |
| `effective_from` | date | False | Ngày bắt đầu áp dụng · TT31 và ngưng hiệu lực TT72 | 2022-12-30 |
| `effective_to` | date | True | Ngày áp dụng cuối cùng nếu đã biết · Văn bản thay thế có hiệu lực | Trống khi chưa rõ. Không trước ngày bắt đầu |

### notes

| Field | Type | Nullable | Definition · derivation | Constraints |
|---|---|---|---|---|
| `note_id` | string | False | Mã khối chú giải hoặc quy tắc · Phiên bản + phạm vi + loại + số | Duy nhất |
| `node_id` | string | True | Nút trong cây in gốc · Phiên bản + mã, nhãn La Mã hoặc số thứ tự nhóm trong nút cha | Tra cứu trong hierarchy. Quy tắc toàn cục không có nút |
| `note_type` | string | False | Phạm vi chỉ mục · Tiêu đề chú giải hoặc quy tắc | section_notes, chapter_notes, subheading_notes, general_rule |
| `note_number` | string | True | Số quy tắc tổng quát · Phụ lục II | 1–6, để trống cho khối chú giải |
| `source_id` | string | False | Mã tệp nguồn · Danh sách tệp có dấu kiểm tra | Khóa sources |
| `source_location` | string | False | Vị trí dữ liệu · Số đoạn Word tính từ 1, ngăn bằng hai ký tự BEL | Đoạn hoặc khoảng gồm cả hai đầu |
| `nomenclature_version` | string | False | Phiên bản pháp lý của danh mục · Khóa nội bộ gắn TT31 | VN-TT31-2022 |
| `effective_from` | date | False | Ngày bắt đầu áp dụng · TT31 và ngưng hiệu lực TT72 | 2022-12-30 |
| `effective_to` | date | True | Ngày áp dụng cuối cùng nếu đã biết · Văn bản thay thế có hiệu lực | Trống khi chưa rõ. Không trước ngày bắt đầu |
| `verification_status` | string | False | Tình trạng kiểm tra · Kiểm tra trích xuất và mã | DUAL_CODE_CHECKED, SOURCE_TRANSCRIBED hoặc LOCATOR_ONLY |
| `block_sha256` | string | False | Dấu kiểm tra đoạn nguồn · SHA-256 khối Word UTF-8 bao gồm định dạng | 64 ký tự hex. Thay đổi chưa chứng minh đổi nghĩa |

### sources

| Field | Type | Nullable | Definition · derivation | Constraints |
|---|---|---|---|---|
| `source_id` | string | False | Mã tệp nguồn · Danh sách tệp có dấu kiểm tra | Khóa sources |
| `source_title` | string | False | Kỳ Công báo hoặc tên nguồn đối chiếu · Hồ sơ nguồn | Không trống |
| `url` | string | False | Đường dẫn tải công khai · Manifest nguồn | HTTPS |
| `source_version` | string | False | Kỳ của tệp · Phiên bản hoặc ngày ghi trên bảng | Không phải ngày hiệu lực |
| `published` | date | True | Ngày đăng Công báo đã đối chiếu · Mục công bố | Để trống nếu chưa xác minh |
| `sha256` | string | False | Dấu kiểm tra tệp gốc · SHA-256 trên tệp nhị phân | 64 ký tự hex |
| `downloaded_at` | string | False | Thời điểm ghi nhận tệp gốc · UTC theo bản lưu đầu tiên | ISO 8601 có múi giờ |
| `role` | string | False | Cách dùng nguồn · Theo loại tài liệu | ANNEX_TEXT, PDF_EVIDENCE, CONTROL_ONLY, EFFECTIVE_DATE |
