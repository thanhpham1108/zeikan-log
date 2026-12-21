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
