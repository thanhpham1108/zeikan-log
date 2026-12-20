from research import *
import openpyxl, textwrap
from openpyxl.styles import PatternFill, Font, Alignment
from openpyxl.utils import get_column_letter


def book(path, tables):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    wb.properties.creator = "Vietnam HS reference build"
    for i, (label, rows) in enumerate(tables.items()):
        ws = wb.create_sheet(label)
        ws.freeze_panes = "B2"
        ws.sheet_view.showGridLines = False
        accent = ["114561", "08685F", "344C87", "6E4E72"][i % 4]
        ws.sheet_properties.tabColor = accent
        cols = list(rows[0])
        ws.append(cols)
        for row in rows:
            ws.append(
                [
                    json.dumps(row[k], ensure_ascii=False) if isinstance(row[k], list) else row[k]
                    for k in cols
                ]
            )
        widths = []
        for j, k in enumerate(cols, 1):
            width = max(14, min(51, max(len(str(r[k])) for r in rows) + 4), min(34, len(k) + 4))
            widths.append(width)
            ws.column_dimensions[get_column_letter(j)].width = width
        for idx, row in enumerate(ws.rows, 1):
            h = 1
            for cell, width in zip(row, widths):
                val = str(cell.value)
                if val.startswith("https://"):
                    cell.hyperlink = val
                cell.font = Font(
                    name="Calibri",
                    size=11,
                    bold=idx == 1,
                    color="FFFFFF" if idx == 1 else "005CA8" if cell.hyperlink else "183149",
                    underline="single" if cell.hyperlink else None,
                )
                color = (
                    accent
                    if idx == 1
                    else "FFEBBE"
                    if val in [P, L, R, I, "Chưa xác minh", "Cần xác minh"]
                    else "ECF4F8"
                    if idx % 2 == 0
                    else "FFFFFF"
                )
                cell.fill = PatternFill("solid", fgColor=color)
                cell.alignment = Alignment(wrap_text=True, vertical="center")
                h = max(h, len(textwrap.wrap(val, int(width * 0.81))))
            ws.row_dimensions[idx].height = max(33, min(390, 16 * h + 11))
        ws.auto_filter.ref = ws.dimensions
        ws.print_title_rows = "1:1"
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
    wb.save(path)
    check = openpyxl.load_workbook(path, read_only=True)
    assert all(
        check[k].max_row == len(v) + 1 and check[k].max_column == len(v[0])
        for k, v in tables.items()
    )
    check.close()


def run():
    Path("research").mkdir(exist_ok=True)
    book(
        "research/source_inventory.xlsx",
        {
            "Sources": inventory,
            "Files": [
                {
                    k: s.get(k)
                    for k in [
                        "id",
                        "version",
                        "issue",
                        "original_filename",
                        "url",
                        "published",
                        "method",
                        "downloaded_at",
                        "bytes",
                        "sha256",
                        "path",
                    ]
                }
                for s in sources()
            ],
        },
    )
    book(
        "research/license_audit.xlsx",
        {
            "Rights": rights,
            "File scope": [
                dict(
                    id=s["id"],
                    audit_id="TT31" if s["id"].startswith("GAZ") else s["id"],
                    url=s["url"],
                    public_fields="None" if s["id"].startswith("HG") else "Metadata only",
                )
                for s in sources()
            ],
        },
    )
    book(META / "data_dictionary.xlsx", read(META / "schema.json"))
    v = read(REP / "validation_results.json")
    a = load(OUT / "hs_codes.parquet")
    nd = load(OUT / "hierarchy.parquet")
    n = len(a)
    metrics = []

    def add(name, num, den, why):
        metrics.append(
            dict(
                metric=name,
                observed=num,
                reference=den,
                coverage=f"{num / den:.2%}" if den else "Chưa xác minh",
                basis=why,
            )
        )

    add(
        "Mã 8 số",
        n - len(v["unexpected"]),
        ref["lines"],
        "Tập cột Việt PDF và số đối chứng. Không tính Chương 98.",
    )
    add("Phần", v["node_counts"]["section"], ref["sections"], "Phụ lục I")
    add(
        "Chương kể cả dự phòng",
        len(v["chapters"]) + v["node_counts"]["reserved"],
        ref["chapter_slots"],
        "Có 96 chương phát sinh dòng và 77 dự phòng.",
    )
    add("Nhóm", v["prefixes"]["4"], ref["headings"], "Tiền tố in và ngầm định")
    add(
        "Phân nhóm HS6",
        v["prefixes"]["6"],
        ref["hs6"],
        "Tiền tố so số WCO. Chưa diễn giải thống kê 4.084.",
    )
    add(
        "Quan hệ cha con",
        sum(bool(x["parent_node_id"]) for x in nd),
        len(nd) - ref["sections"],
        "Nút không phải phần có cha hợp lệ",
    )
    for key, label in [
        ("description_vi", "Tiếng Việt"),
        ("description_en", "Tiếng Anh chính thức"),
        ("full_description_vi", "Ngữ cảnh VI"),
        ("full_description_en", "Ngữ cảnh EN"),
        ("unit_vi", "Đơn vị VI gốc"),
        ("source_location", "Truy nguyên DOC"),
        ("pdf_page", "Truy nguyên PDF"),
        ("hierarchy_node_ids", "Đường dẫn mã hàng"),
    ]:
        add(
            label,
            sum(bool(r[key]) for r in a),
            n,
            "Kiểm trường và quan hệ trong validation_results.json",
        )
    add(
        "Dịch máy",
        sum(r["translation_type"] == "MACHINE_TRANSLATED" for r in a),
        n,
        "Không cần dịch thêm",
    )
    add(
        "Chú giải và quy tắc",
        sum(v["notes"].values()),
        None,
        "Số vị trí khối, chưa có tổng số chú giải độc lập",
    )
    add("Dòng hàng đủ căn cứ công bố", 0, n, "Chưa xác minh quyền đối với toàn bảng")
    add(
        "Dữ kiện nguồn công khai",
        sum(s["id"] != "HG01" and s["id"] != "HG04" for s in sources()),
        len(sources()),
        "Loại hai tệp kiểm soát",
    )
    p = read(INT / "pdf_index.json")
    pdf = {c for c, ls in p.items() if any(x[3] >= 750 for x in ls)}
    chapters = []
    controls = [set(read(INT / (k + ".json"))["lines"]) for k in ("HG01", "HG04")]
    for i in range(1, 98):
        code = f"{i:02}"
        get = lambda z: {k for k in z if k[:2] == code}
        target = get(pdf)
        actual = get(r["hs_code"] for r in a)
        chapters.append(
            dict(
                chapter=code,
                status="Dự phòng" if code == "77" else "Có mã",
                PDF=len(target),
                DOC=len(actual),
                missing=len(target - actual),
                extra=len(actual - target),
                HG01_diff=len(actual ^ get(controls[0])),
                HG04_diff=len(actual ^ get(controls[1])),
                headings=len({x[:4] for x in actual}),
                hs6=len({x[:6] for x in actual}),
            )
        )
    book(
        REP / "coverage_report.xlsx",
        {
            "Coverage": metrics,
            "Chapters": chapters,
            "Checks": v["results"],
            "Tree": [dict(type=k, count=num) for k, num in v["node_counts"].items()],
        },
    )
    csvw(
        REP / "unresolved_issues.csv",
        [
            dict(
                id="Q01",
                scope="HS6",
                observation="4.084 ở tờ trình, 5.612 tiền tố, 1.980 hàng in riêng.",
                handling="Dùng 5.612 tiền tố, giữ 1.980 nút in. Đề nghị cơ quan lập biểu giải thích quy ước đếm.",
                evidence=ref["domestic_counts"],
            ),
            dict(
                id="Q02",
                scope="53012100",
                observation="Đơn vị Việt trống, Anh và hai đối chứng ghi kg.",
                handling="unit_vi null, unit kg từ EN. Xác nhận trước khi bắt buộc nhập đơn vị.",
                evidence="GAZ-41024 p.31 / GAZ-41025 segment 382",
            ),
        ],
    )


if __name__ == "__main__":
    run()
