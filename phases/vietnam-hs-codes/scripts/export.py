from common import *
import shutil

SETS = ["hs_codes", "hierarchy", "notes", "sources"]


def labels(k, tab):
    # name -> Vietnamese meaning, provenance/derivation, validation
    fields = {
        "record_id": (
            "Định danh phiên bản của dòng hàng",
            "VN + phiên bản + mã",
            "Duy nhất trong hs_codes",
        ),
        "country_code": ("Quốc gia áp dụng", "ISO 3166-1 alpha-2", "VN"),
        "hs_code": (
            "Mã hàng chuẩn hóa",
            "Giữ chữ số, bỏ dấu phân cách",
            "Chuỗi ASCII 8 số ở hs_codes, 2/4/6/8 tại nút có mã",
        ),
        "hs_code_formatted": ("Mã trình bày", "Nhóm 4.2.2", "Bỏ dấu chấm phải thu lại mã chuẩn"),
        "node_id": (
            "Nút trong cây in gốc",
            "Phiên bản + mã, nhãn La Mã hoặc số thứ tự nhóm trong nút cha",
            "Tra cứu trong hierarchy. Quy tắc toàn cục không có nút",
        ),
        "parent_node_id": (
            "Nút cha trực tiếp",
            "Tiêu đề và ngăn xếp độ sâu gạch ngang",
            "Cha có trước, khác chính nó. Gốc để trống",
        ),
        "section_id": ("Phần của danh mục", "Tiêu đề phần", "Số La Mã I–XXI"),
        "node_type": (
            "Kiểu nút in",
            "Vị trí, nhãn, độ dài mã",
            "section, chapter, reserved, subchapter, heading, subheading, group, line",
        ),
        "subchapter_label": (
            "Số phân chương trong chương",
            "Nhãn PHÂN CHƯƠNG",
            "La Mã, chỉ tại subchapter",
        ),
        "dash_depth": (
            "Số gạch ngang đầu mô tả",
            "Đếm dấu trước chữ đầu tiên",
            "Khớp hai cột ngôn ngữ",
        ),
        "hierarchy_depth": (
            "Số cạnh từ nút phần",
            "Dài đường dẫn trừ 1",
            "Gốc bằng 0, con bằng cha + 1",
        ),
        "hierarchy_node_ids": (
            "Đường dẫn định danh nút",
            "Lần theo cha rồi đảo thứ tự",
            "Từ phần tới mã hàng, không lặp",
        ),
        "unit": (
            "Đơn vị dùng để tra cứu",
            "Ưu tiên ô Việt, nếu trống lấy ô Anh",
            "Xem unit_basis và ô gốc. Không tính quy đổi",
        ),
        "unit_basis": ("Cột của đơn vị tra cứu", "Theo nguồn có dữ liệu", "VI hoặc EN"),
        "nomenclature_version": ("Phiên bản pháp lý của danh mục", "Khóa nội bộ gắn TT31", VER),
        "hs_edition": ("Phiên bản HS", "Phụ lục II và hồ sơ tham chiếu", "HS 2022"),
        "ahtn_edition": ("Phiên bản AHTN", "Phụ lục I", "AHTN 2022"),
        "source_id": ("Mã tệp nguồn", "Danh sách tệp có dấu kiểm tra", "Khóa sources"),
        "source_location": (
            "Vị trí dữ liệu",
            "Số đoạn Word tính từ 1, ngăn bằng hai ký tự BEL",
            "Đoạn hoặc khoảng gồm cả hai đầu",
        ),
        "source_order": (
            "Thứ tự nút trong Phụ lục I",
            "Thứ tự phát hành rồi thứ tự đoạn",
            "Số nguyên dương, duy nhất trong cây",
        ),
        "pdf_id": ("Bản PDF cùng kỳ Công báo", "Ghép cặp theo kỳ", "Khóa sources"),
        "pdf_page": (
            "Trang PDF có mã dòng",
            "Đối chiếu cột mã phía Việt",
            "Từ 1, trong số trang tệp",
        ),
        "effective_from": ("Ngày bắt đầu áp dụng", "TT31 và ngưng hiệu lực TT72", "2022-12-30"),
        "effective_to": (
            "Ngày áp dụng cuối cùng nếu đã biết",
            "Văn bản thay thế có hiệu lực",
            "Trống khi chưa rõ. Không trước ngày bắt đầu",
        ),
        "is_active": (
            "Thuộc tập tham chiếu tại ngày chốt",
            "So với mốc phiên bản và kỳ nghiên cứu",
            "Không khẳng định hiệu lực tương lai",
        ),
        "translation_type": (
            "Nguồn gốc cột tiếng Anh",
            "Cột English trong chính phụ lục",
            "OFFICIAL, không dịch máy",
        ),
        "translation_version": ("Kỳ ngôn ngữ Anh", "Cùng kỳ danh mục", VER),
        "translation_source": ("Căn cứ tiếng Anh", "Cùng dòng của bản DOC", "Bằng source_id"),
        "translation_status": (
            "Kiểm tra cặp song ngữ",
            "Đối chiếu cấu trúc dòng",
            "BILINGUAL_ANNEX, chưa thẩm định từ ngữ độc lập",
        ),
        "verification_status": (
            "Tình trạng kiểm tra",
            "Kiểm tra trích xuất và mã",
            "DUAL_CODE_CHECKED, SOURCE_TRANSCRIBED hoặc LOCATOR_ONLY",
        ),
        "note_id": ("Mã khối chú giải hoặc quy tắc", "Phiên bản + phạm vi + loại + số", "Duy nhất"),
        "note_type": (
            "Phạm vi chỉ mục",
            "Tiêu đề chú giải hoặc quy tắc",
            "section_notes, chapter_notes, subheading_notes, general_rule",
        ),
        "note_number": ("Số quy tắc tổng quát", "Phụ lục II", "1–6, để trống cho khối chú giải"),
        "block_sha256": (
            "Dấu kiểm tra đoạn nguồn",
            "SHA-256 khối Word UTF-8 bao gồm định dạng",
            "64 ký tự hex. Thay đổi chưa chứng minh đổi nghĩa",
        ),
        "source_title": ("Kỳ Công báo hoặc tên nguồn đối chiếu", "Hồ sơ nguồn", "Không trống"),
        "url": ("Đường dẫn tải công khai", "Manifest nguồn", "HTTPS"),
        "source_version": (
            "Kỳ của tệp",
            "Phiên bản hoặc ngày ghi trên bảng",
            "Không phải ngày hiệu lực",
        ),
        "published": (
            "Ngày đăng Công báo đã đối chiếu",
            "Mục công bố",
            "Để trống nếu chưa xác minh",
        ),
        "sha256": ("Dấu kiểm tra tệp gốc", "SHA-256 trên tệp nhị phân", "64 ký tự hex"),
        "downloaded_at": (
            "Thời điểm ghi nhận tệp gốc",
            "UTC theo bản lưu đầu tiên",
            "ISO 8601 có múi giờ",
        ),
        "role": (
            "Cách dùng nguồn",
            "Theo loại tài liệu",
            "ANNEX_TEXT, PDF_EVIDENCE, CONTROL_ONLY, EFFECTIVE_DATE",
        ),
    }
    if k in fields:
        return fields[k]
    for t, v in [("heading", "nhóm"), ("subheading", "phân nhóm"), ("chapter", "chương")]:
        if k == t + "_code":
            return (
                "Mã " + v,
                "Tiền tố mã 8 số",
                str({"heading": 4, "subheading": 6, "chapter": 2}[t]) + " chữ số",
            )
        if k == t + "_node_id":
            return (
                "Nút biểu thị phạm vi " + v,
                "Nút in hoặc nút cùng tập hậu duệ",
                "Trên đường dẫn dòng. Đọc cùng " + t + "_basis",
            )
        if k == t + "_basis":
            return (
                "Cách xác định phạm vi " + v,
                "Dựa trên tập dòng và mã in",
                "PRINTED, TERMINAL_SCOPE, HEADING_SCOPE hoặc UNCODED_SCOPE",
            )
    if k.endswith(("_vi", "_en")):
        lang = "Việt" if k.endswith("_vi") else "Anh"
        b = k[:-3]
        title, method, rule = {
            "unit": (
                "Đơn vị",
                "Cột tương ứng, chuẩn Unicode và khoảng trắng",
                "Không tự sửa ký hiệu",
            ),
            "description": (
                "Mô tả nguyên nghĩa",
                "Từ ô gốc, bỏ gạch phân cấp và chuẩn NFC",
                "Giữ ngoại lệ, ngưỡng và dấu SEN",
            ),
            "section_description": ("Tên phần", "Nút đầu đường dẫn", "Khớp phần"),
            "chapter_description": ("Tên chương", "Nút chương", "Khớp chương"),
            "heading_description": (
                "Mô tả phạm vi nhóm",
                "Nút heading_node_id",
                "Xem heading_basis, có thể là nhãn dòng",
            ),
            "subheading_description": (
                "Mô tả phạm vi phân nhóm",
                "Nút subheading_node_id",
                "Xem subheading_basis, có thể là nhãn cùng phạm vi",
            ),
            "hierarchy_path": (
                "Đường dẫn ngữ nghĩa",
                "Danh sách mô tả theo cây gốc",
                "Cùng chiều dài danh sách mã nút",
            ),
            "full_description": ("Mô tả có ngữ cảnh", "Nối đường dẫn bằng >", "Nội dung dẫn xuất"),
            "search_text": (
                "Chuỗi tìm kiếm",
                "Mã chuẩn, mã trình bày, đường dẫn",
                "Không thêm từ khóa suy đoán",
            ),
        }[b]
        return title + " tiếng " + lang, method, rule
    raise KeyError(k)


def scalar(v):
    if isinstance(v, date):
        return v.isoformat()
    return v


def encode(v):
    return (
        json.dumps(v, ensure_ascii=False, separators=(",", ":"))
        if isinstance(v, list)
        else scalar(v)
    )


def run():
    schema = {}
    for tab in SETS:
        base = OUT / (tab + ".parquet")
        a = pq.read_table(base)
        rows = a.to_pylist()
        for fmt in ["parquet", "csv", "jsonl"]:
            (Path("exports") / fmt).mkdir(exist_ok=True, parents=True)
        shutil.copyfile(base, Path("exports/parquet") / base.name)
        with (
            open("exports/jsonl/" + tab + ".jsonl", "w", encoding="utf8") as jl,
            open("exports/csv/" + tab + ".csv", "w", encoding="utf8", newline="") as f,
        ):
            cw = csv.writer(f)
            cw.writerow(a.column_names)
            for r in rows:
                jl.write(
                    json.dumps(r, default=scalar, ensure_ascii=False, separators=(",", ":")) + "\n"
                )
                cw.writerow([encode(v) for v in r.values()])
        fields = []
        for f in a.schema:
            k = f.name
            title, method, rule = labels(k, tab)
            vals = a[k]
            ex = next((encode(r[k]) for r in rows if r[k] != None), None)
            typ = (
                "list[string]"
                if pa.types.is_list(f.type)
                else "date"
                if pa.types.is_date(f.type)
                else str(f.type)
            )
            source = (
                "Source manifest"
                if tab == "sources"
                else "Appendix I/II"
                if tab == "notes"
                else "Appendix I + hierarchy"
            )
            if k.startswith("effective_") or k == "is_active":
                source = "TT31 + TT72"
            fields.append(
                dict(
                    field=k,
                    type=typ,
                    description=title,
                    nullable=bool(vals.null_count) or k in ("unit_vi", "published", "effective_to"),
                    derivation=method,
                    source=source,
                    example=ex,
                    constraints=rule,
                )
            )
        schema[tab] = fields
    write(META / "schema.json", schema)


if __name__ == "__main__":
    run()
