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
# Vietnam HS Codes · internal reference 1.0.0

**Local research copy. Do not upload this directory.** The separate [catalogue candidate](huggingface_release/README.md) contains metadata only. Nothing has been published or approved for release.

## Purpose and limits

Vietnamese and English reference data for hierarchical browsing, exact and prefix lookup, multilingual retrieval, version comparison and future evidence linking. A short terminal label such as “Other” needs a parent. This build retains the terminal and the complete route to it. It supports research on administrative declarations, not model training labels, tariff rates, legal classification, automatic document requirements or official advice. No government endorsement. Same HS6 does not establish equivalence of national subdivisions.

## Edition and authority

[Ministry of Finance Circular 31/2022/TT-BTC](https://congbao.chinhphu.vn/van-ban/thong-tu-so-31-2022-tt-btc-37431.htm), issued 8 June 2022, Annex I, HS 2022 and AHTN 2022. Application starts 30 December 2022 after the [suspension](https://mof.gov.vn/phap-luat-tai-chinh/van-ban-moi/mofucm260556). Open end means no verified end at the 20 December 2026 research cutoff. Recheck current law on the transaction date. See [edition evidence](research/nomenclature_reference.md), [inventory](research/source_inventory.xlsx) and [file hashes](metadata/source_manifest.json).

## Configurations and construction

One reference split per configuration. No arbitrary ML splits. Parquet is canonical. CSV and JSONL are UTF-8 equivalents.

| Configuration | Rows | Unit of observation |
|---|---:|---|
| hs_codes | 11,414 | VN + nomenclature version + eight digits |
| hierarchy | 16,877 | One published structural or commodity row, including leaves |
| notes | 140 | Block locator or interpretation rule, no note text |
| sources | 39 | Original file, including two controls |

Read 18 Gazette DOC main stories as ordered bilingual cells. The raw segments remain in data/interim. Join four broken cell boundaries, merge continued headings, normalize NFC and whitespace and move structural dashes into their own depth. Reconstruct by section, chapter, subchapter, indentation and source order. A group without a code gets a parent-scoped ordinal. Preserve all source qualifiers. Context strings and search text are deterministic derivatives. English comes from the parallel column of the same legal annex, marked OFFICIAL for provenance. No machine translation, no independent certification of each term.

21 sections, 97 chapter positions (77 reserved), 33 subchapters, 2,273 uncoded groups, 1,228 distinct headings and 5,612 HS6 prefixes. Printed 4/6-digit rows number 1,059 and 1,980 respectively. PRINTED refers to a standalone row. TERMINAL_SCOPE, HEADING_SCOPE and UNCODED_SCOPE point to an existing leaf, heading or uncoded group with the same descendant set. No invented labels. For 480429 read both child rows.

Example VN:VN-TT31-2022:01012100 retains 0101.21.00, “Loại thuần chủng để nhân giống” and “Pure-bred breeding animals”. The five-node route includes horses. Source GAZ-41004 segment 36, GAZ-41003 PDF page 4. Never treat a bare terminal as the whole definition.

## Quality, gaps and bias

The main code set equals the 11,414 national codes independently indexed from Gazette PDF and both 2026 controls. All leaves have both official descriptions, derived paths and DOC/PDF locators. All 16,856 non-root links resolve. See [quality](reports/quality_report.md), [coverage](reports/coverage_report.xlsx), [retrieval](reports/retrieval_readiness.md). The administrative subtotal 4,084 remains unexplained. One Vietnamese unit is absent for 53012100, with English kg retained separately. Notes have no independently verified completeness denominator. Government terminology and repeated ancestors can bias lexical search toward generic matches. No external product relevance labels or semantic model. Hòn Gai checks share lineage. They cannot independently certify the source.

## Local search experiment 1.1

[Retrieval diagnostics](reports/retrieval_readiness.md) compare whole-path BM25 with scoring within the hierarchy. Four pairs of Vietnamese probes retain their original spelling, phrasing, missing details and null relevance labels. Use the result list to inspect source pages. Neither the original names nor the stored paths are edited. Short names or contradictory attributes can cause mismatches. Self-retrieval measures how often the source row is recovered, not classification of new products.

Use `python scripts/retrieval.py --language en 0101.21.00` for a bilingual lookup or `python scripts/retrieval.py --prefix 0101 "other"` for a scoped search. Add `--baseline` to an unscoped text search to repeat the original ranking. Running without a query rebuilds the internal diagnostics. No client records or external model services are used.

## Rights, attribution and version policy

Only local research use is planned. Zero commodity rows cleared for republication. Do not redistribute third-party files, text, translations or derivative paths without clearance. There is no software or dataset licence grant. See [rights assessment](research/redistribution_assessment.md). Cite “Vietnam HS Codes, local reference 1.0.0, VN-TT31-2022” with Circular 31 and the exact Gazette volume and page. Include Circular 72 for the effective date. The [changelog](CHANGELOG.md) and [versions](metadata/version_manifest.json) distinguish code, source, language and release versions. Check legislation separately at each update. Rebuild in a new directory and keep prior snapshots immutable. No scheduled tasks.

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

## Feature dictionary · Vietnamese definitions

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
