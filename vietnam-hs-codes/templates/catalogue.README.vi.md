# Vietnam HS Codes · danh mục nguồn

Ứng viên cục bộ chỉ có 37 tham chiếu tệp chính thức, gồm 18 cặp DOC/PDF của [Thông tư 31](https://congbao.chinhphu.vn/van-ban/thong-tu-so-31-2022-tt-btc-37431.htm) và một PDF ký số của [Thông tư 72](https://vanban.chinhphu.vn/?docid=206962&pageid=27160). Không có dòng hàng hóa, mô tả, thuế suất hoặc chú giải. Dùng kiểm tra nguồn, không dùng để phân loại.

Cấu hình `sources`, tập `reference`. Mốc đối chiếu 20/12/2026. Ngày trống là chưa xác minh. Mã băm kiểm tra byte, không xác nhận hiệu lực hay tính xác thực. Liên kết có thể thay đổi. Chưa cấp giấy phép mở. Không có bảo chứng của cơ quan nhà nước. Chưa được duyệt công bố. Khi trích dẫn ghi tên danh mục nguồn Vietnam HS Codes v1.0.0 và dẫn văn bản tương ứng.

```python
from datasets import load_dataset
from pathlib import Path
data = load_dataset(str(Path.cwd()), name="sources", split="reference")
print(data[0]["source_id"], len(data))
```

## Trường dữ liệu
