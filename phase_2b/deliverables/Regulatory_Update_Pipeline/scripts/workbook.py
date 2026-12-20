"""Regenerate a Vietnamese research workbook from a single verified export."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
import json, math, re, tempfile, os
from urllib.parse import urlparse
import xlsxwriter
from regbase import OUT, WORK, CFG, TZ, valid_on, read, filehash, write, norm
from dataset_io import rows
from mapping.hs import Inventory, PHASE2A
from mapping.logic import leaves
from validation.integrity import integrity

NAMES = """01_Overview 02_Data_Sources 03_Legal_Documents 04_Legal_Provisions 05_Regulatory_Domains 06_Regulatory_Rules 07_HS_Mapping 08_Document_Requirements 09_Conditions 10_Exceptions 11_Legal_Relationships 12_HS_Coverage 13_Change_History 14_Impact_Analysis 15_Review_Required 16_Data_Quality 17_Schema_Gaps""".split()
MAPPING = "Mapping ID|HS Code|Nomenclature Version|Vietnamese Commodity Description|Regulatory Domain|Import or Export|Document Number|Article|Clause|Appendix|Rule ID|Mapping Type|Original Legal Scope|Additional Conditions|Exclusions|Applicable Requirements|Document Requirements|Effective From|Effective To|Official Source URL|Last Verified|Verification Status|Review Notes"
REVIEW = "Issue ID|Priority|HS Code|Regulatory Document|Problem Description|Legal Ambiguity|Potential Business Impact|Possible Interpretations|Recommended Resolution|Specific Question for Customs Specialist|Supporting Sources"
TITLES = [
    "Tổng quan",
    "Nguồn tra cứu",
    "Văn bản và phiên bản",
    "Đoạn trích và vị trí dẫn chiếu",
    "Phạm vi theo lĩnh vực",
    "Quy tắc cần thẩm định",
    "Đối chiếu mã HS",
    "Hồ sơ và chứng từ",
    "Điều kiện áp dụng",
    "Ngoại lệ",
    "Quan hệ giữa các văn bản",
    "Mức độ bao phủ từng mã",
    "Lịch sử thay đổi",
    "Phạm vi chịu tác động",
    "Câu hỏi cho chuyên gia",
    "Chất lượng và giới hạn",
    "Dữ kiện cần bổ sung",
]
NAVY = "#102B46"
TEAL = "#096B6B"
BLUE = "#2C5780"
INK = "#1A354C"
GOLD = "#97510C"
RUST = "#983D2B"
GROUP = [NAVY, BLUE, BLUE, BLUE, TEAL, TEAL, TEAL, TEAL, TEAL, TEAL, BLUE, TEAL, BLUE, BLUE, RUST, GOLD, GOLD]


@dataclass(frozen=True)
class Link:
    url: str
    text: str = "Mở nguồn ↗"


def link(url, title="Mở nguồn ↗"):
    return Link(url, title) if url and urlparse(url).scheme in ("https", "http") else None


def cut(text, limit=446):
    if not text:
        return ""
    txt = norm(text)
    return txt if len(txt) <= limit else txt[: limit - 2].rstrip() + " …"


def join(xs, sep=" · "):
    return sep.join(str(x) for x in dict.fromkeys(xs) if x is not None and x != "")


def day(x):
    if isinstance(x, datetime):
        return x.astimezone(TZ).strftime("%Y-%m-%d %H:%M")
    return x.isoformat() if isinstance(x, date) else x


def nfmt(x):
    return f"{x:,}".replace(",", ".")


def index(rs, k):
    return {r[k]: r for r in rs}


def group(rs, k):
    o = defaultdict(list)
    for row in rs:
        o[row[k]].append(row)
    return o


def values(d, keys):
    return [d[k] for k in keys.split()]


def cond_vi(x, labels):
    op = x["operator"]
    if "conditions" in x:
        elems = [cond_vi(p, labels) for p in x["conditions"]]
        if op == "NOT":
            return "không (" + elems[0] + ")"
        return "(" + (" VÀ " if op == "AND" else " HOẶC ").join(elems) + ")"
    text = labels[x["field"]]
    a = x.get("value")
    if op == "EXISTS":
        return "Có dữ kiện «" + text + "»"
    if type(a) == bool and op == "EQUALS":
        return text if a else "Không thỏa «" + text + "»"
    op = {
        "EQUALS": "=",
        "NOT_EQUALS": "≠",
        "IN": "thuộc",
        "NOT_IN": "không thuộc",
        "GREATER_THAN": ">",
        "LESS_THAN": "<",
        "AT_LEAST": "≥",
        "AT_MOST": "≤",
        "BETWEEN": "trong khoảng (kể cả hai đầu)",
        "PREFIX_MATCH": "bắt đầu bằng",
    }[op]
    return " ".join([text, op, ", ".join(str(y) for y in a) if isinstance(a, list) else str(a)])


def gap(name):
    if name in ("hs_code", "origin_country", "trade_direction", "registration_date", "declaration_registered"):
        ids = {
            "hs_code": "0164",
            "origin_country": "0177",
            "trade_direction": "0002",
            "registration_date": "0015",
            "declaration_registered": "0015",
        }
        notes = {
            "trade_direction": "Chuẩn hóa giá trị theo IMPORT / EXPORT.",
            "hs_code": "Giữ dạng chuỗi ở cấp dòng. Kiểm tra phiên bản danh mục theo ngày. Không dùng mã hàng đại diện.",
            "origin_country": "Mã khai xuất xứ ở dòng hàng chưa chứng minh tiêu chí xuất xứ ưu đãi.",
            "registration_date": "Rà ngữ nghĩa ngày đăng ký theo từng thủ tục và múi giờ.",
            "declaration_registered": "Có thời điểm đăng ký là tín hiệu. Thiếu ngày không chứng minh chưa đăng ký.",
        }
        return (
            "REFERENCE",
            ids[name],
            "Dòng hàng" if name in ("hs_code", "origin_country") else "Tờ khai",
            notes[name],
        )
    if name == "matches_legal_description":
        return (
            "PER_SCOPE",
            "0164 0167",
            "Dòng hàng × phạm vi",
            "Lưu kết quả so khớp cho từng scope_id, bằng chứng và người thẩm định. Không tái sử dụng cờ cho mọi dòng.",
        )
    if name in (
        "customs_procedure",
        "standard_customs_dossier",
        "vehicle_parts_procedure",
        "oil_service_vessel_case",
    ):
        return (
            "CONTEXT_ONLY",
            "0009 0010",
            "Thủ tục",
            "Mã loại hình là gợi ý. Kiểm tra chủ thể, giao dịch thực và chế độ đặc thù.",
        )
    if name in (
        "express_delivery_service",
        "exporting_country",
        "direct_transport_satisfied",
        "transport_mode",
        "atiga_direct_consignment",
        "transport_context",
    ):
        return (
            "CONTEXT_ONLY",
            "0085 0087 0088",
            "Lô hàng và chặng",
            "Xác nhận nước gửi, tuyến thực tế, hợp đồng và phương thức. Không dùng nước xuất xứ thay nước xuất khẩu.",
        )
    if name in ("chemical_mass_kg", "parts_count_pieces"):
        return (
            "CONTEXT_ONLY",
            "0168 0169 0170 0171",
            "Dòng hàng và đơn vị",
            "Lưu lượng gốc, đơn vị, cơ sở và hệ số quy đổi được xác nhận. Phân biệt số lượng tính thuế và khối lượng cả bì.",
        )
    if name in (
        "viscosity_ml_per_g",
        "density_g_per_cm3",
        "mass_percent",
        "lead_content_ppm",
        "wifi_24_eirp_mw",
        "wifi_5_eirp_mw",
    ):
        return (
            "NEW_FACT",
            "0167",
            "Chỉ tiêu thử của lô",
            "Giữ giá trị thập phân, đơn vị, mẫu, phương pháp thử và ngày thử. Không suy ra từ mô tả hàng.",
        )
    if any(
        w in name
        for w in [
            "permit",
            "certificate",
            "license",
            "proof",
            "permission",
            "authorization",
            "cpp",
            "letter_held",
            "co_form",
            "certif",
            "inspection_method",
        ]
    ):
        return (
            "EVIDENCE_NEEDED",
            "0037 0038",
            "Chứng từ × phạm vi",
            "Mã tham chiếu chỉ hỗ trợ tìm hồ sơ. Kiểm tra loại, chủ thể, lô được bao phủ, số lượng và thời hạn.",
        )
    if any(w in name for w in ["quota", "auction", "preference", "regime", "origin_rules", "origin_qualified"]):
        return (
            "NEW_FACT",
            "",
            "Chế độ và kỳ",
            "Xác định kế hoạch, kỳ hạn, điều kiện và chứng cứ phân bổ hoặc hưởng ưu đãi của lô.",
        )
    if any(
        w in name
        for w in [
            "previous",
            "prior",
            "window",
            "already_",
            "current_",
            "still_valid",
            "_due",
            "year",
            "effective",
            "registered",
            "market",
        ]
    ):
        return (
            "TIME_CONTEXT",
            "",
            "Mốc thời gian và phiên bản",
            "Lưu lịch sử theo sự kiện. Ghi riêng ngày khai, ngày phát sinh sự kiện và ngày có bằng chứng.",
        )
    if any(
        w in name
        for w in [
            "article",
            "art7",
            "confirm",
            "special",
            "requir",
            "waiv",
            "eligib",
            "exception",
            "exemp",
            "scope",
            "exclu",
            "legacy",
            "prohibit",
            "ban",
            "regulation",
            "annex",
            "notice",
            "procedure",
            "appl",
            "measure",
            "list",
            "case",
            "condition",
            "control",
            "regulat",
            "qcvn",
            "inspection",
            "entitled",
        ]
    ):
        return (
            "EXPERT_CHECK",
            "",
            "Kết luận theo căn cứ",
            "Lưu bằng chứng, căn cứ, phạm vi, người và thời điểm xác nhận. Khi chưa đủ dữ kiện cần hỏi lại.",
        )
    return (
        "NEW_FACT",
        "0167",
        "Hàng hóa hoặc giao dịch",
        "Xác nhận theo từng quy tắc và đối tượng. Cần chứng cứ bổ sung, không tự suy từ tên hoặc mã hàng.",
    )


class Book:
    def __init__(self, target, m):
        self.w = xlsxwriter.Workbook(
            str(target), {"strings_to_formulas": False, "strings_to_urls": False, "strings_to_numbers": False}
        )
        self.w.set_properties(
            {
                "title": "Cơ sở tra cứu quy định xuất nhập khẩu",
                "subject": "Nghiên cứu nội bộ về phạm vi pháp lý và mã HS",
                "author": "ZEIKAN • Phase 2B",
            }
        )
        self.m = m
        self.counts = {}
        self.fmt_cache = {}
        self.sheets = [self.w.add_worksheet(s) for s in NAMES]
        for i, ws in enumerate(self.sheets):
            ws.hide_gridlines(2)
            ws.set_zoom(85 if i else 90)
            ws.set_tab_color(GROUP[i])
            ws.set_landscape()
            ws.set_paper(8)
            ws.set_margins(0.32, 0.32, 0.44, 0.5)
            ws.set_footer("&LZEIKAN     /     2B     •     Nghiên cứu nội bộ&R&P     /     &N")
            ws.set_default_row(23)
            ws.fit_to_pages(1 if i in (0, 4, 11, 15) else 2, 0)
        self.deltas = [
            (word, self.fmt(bg_color=bg, font_color=fg, bold=True))
            for word, bg, fg in [
                ("HIGH", "#FCE4DE", RUST),
                ("CRITICAL", "#FCE4DE", RUST),
                ("CHECK_FAILED", "#FCE4DE", RUST),
                ("RESTRICTED", "#FCE4DE", RUST),
                ("OPEN", "#FFF0D4", GOLD),
                ("MEDIUM", "#FFF0D4", GOLD),
                ("REVIEW", "#FFF0D4", GOLD),
                ("PENDING", "#FFF0D4", GOLD),
                ("UNRESOLVED", "#FFF0D4", GOLD),
                ("CANDIDATE", "#E1EFF9", BLUE),
                ("REACHABLE", "#DCF3E8", TEAL),
            ]
        ]

    def fmt(self, **k):
        token = tuple(sorted(k.items()))
        if token not in self.fmt_cache:
            self.fmt_cache[token] = self.w.add_format(
                dict({"font_name": "Calibri", "font_size": 11, "font_color": INK, "valign": "vcenter"}, **k)
            )
        return self.fmt_cache[token]

    def field(self, ws, row, col, width, title, x):
        pale = "#F1F6FA" if row % 2 == 0 else "#FFFFFF"
        number = type(x) in (float, int)
        code = title.endswith(" ID") or title in (
            "HS Code",
            "Rule Code",
            "Domain ID",
            "Field",
            "Source ID",
            "Chapter",
        )
        if code:
            pale = "#E7F1F5" if row % 2 == 0 else "#F3F8FA"
        fmt = self.fmt(
            text_wrap=True,
            bg_color=pale,
            font_color=TEAL if code else INK,
            bold=title in ("HS Code", "Rule Code"),
            font_size=10 if code else 11,
            align="right" if number else "left",
            indent=1,
            bottom=1,
            bottom_color="#DEEBF0",
            num_format="#,##0.00" if type(x) == float else "#,##0" if number else "@",
        )
        if isinstance(x, Link):
            f = self.fmt(
                text_wrap=True,
                bg_color=pale,
                font_color="#005D89",
                underline=1,
                indent=1,
                bottom=1,
                bottom_color="#DEEBF0",
            )
            rc = ws.write_url(row, col, x.url, f, x.text, x.url[:240])
            if rc:
                raise ValueError((rc, x.url))
            x = x.text
        elif x is None or x == "":
            ws.write_blank(row, col, None, fmt)
            return 1
        elif number:
            ws.write_number(row, col, x, fmt)
            return 1
        else:
            x = day(x)
            x = str(x)
            if len(x) > 32767:
                raise ValueError("Oversized cell")
            if ws.write_string(row, col, x, fmt):
                raise ValueError((row, col))
        return sum(max(1, math.ceil(len(t) / max(8, (width - 3) * 0.90))) for t in x.splitlines())

    def table(self, n, headers, widths, records, note, denom=None, freeze=2):
        i = n - 1
        ws = self.sheets[i]
        heads = headers.split("|")
        w = len(heads)
        if w != len(widths):
            raise ValueError((n, w, len(widths)))
        rows_ = list(records)
        total = len(rows_)
        ws.freeze_panes(3, freeze)
        ws.repeat_rows(0, 2)
        ws.repeat_columns(0, freeze - 1)
        for j, d in enumerate(widths):
            ws.set_column(j, j, d)
        ws.set_row(0, 34)
        ws.set_row(1, 40)
        ws.set_row(2, 38)
        pos = next((j for j in range(2, w) if sum(widths[: j + 1]) > 126), w - 1)
        for y, c in [(0, NAVY), (1, "#E7F1F4")]:
            ws.set_row(y, 34 if not y else 40, self.fmt(bg_color=c))
        ws.write_url(
            0,
            0,
            "internal:'01_Overview'!A1",
            self.fmt(font_color="white", bg_color=GROUP[i], bold=True, align="center"),
            "‹  Mục lục",
        )
        show = nfmt(total) + " dòng" if denom in (None, total) else nfmt(total) + " / " + nfmt(denom) + " dòng"
        ws.merge_range(
            0,
            1,
            0,
            pos,
            f"  {n:02d}    /    {TITLES[i]}      •      {show}",
            self.fmt(font_color="white", bg_color=NAVY, font_size=14, bold=True),
        )
        ws.merge_range(
            1,
            0,
            1,
            pos,
            "  " + note,
            self.fmt(font_color=INK, bg_color="#E7F1F4", font_size=11, text_wrap=True, indent=1),
        )
        hdr = self.fmt(
            bg_color=GROUP[i],
            bold=True,
            font_color="white",
            text_wrap=True,
            align="left",
            indent=1,
            bottom=2,
            bottom_color="#72C7C1",
        )
        for j, t in enumerate(heads):
            ws.write_string(2, j, t, hdr)
        for z, rec in enumerate(rows_, 3):
            if len(rec) != w:
                raise ValueError((n, z, len(rec), w))
            lines = max(self.field(ws, z, j, widths[j], heads[j], v) for j, v in enumerate(rec))
            ws.set_row(z, min(395, max(32, 9 + 16 * lines)))
        ws.autofilter(2, 0, 2 + total, w - 1)
        for j, t in enumerate(heads):
            if t in (
                "Priority",
                "Status",
                "Verification Status",
                "Severity",
                "Availability",
                "Review Priority",
                "Scope Status",
                "Temporal Status",
                "Decision",
                "Impact Status",
            ):
                for word, f in self.deltas:
                    ws.conditional_format(
                        3,
                        j,
                        2 + total,
                        j,
                        {
                            "type": "text",
                            "criteria": "containing",
                            "value": word,
                            "format": f,
                            "stop_if_true": True,
                        },
                    )
        self.counts[NAMES[i]] = dict(rows=total, source_total=denom or total, note=note, cols=w)

    def finish(self):
        ws = self.sheets[0]
        m = self.m
        counts = m["counts"]
        cv = m["coverage"]
        for j, k in enumerate((31, 30, 15, 16, 32, 20)):
            ws.set_column(j, j, k)
        ws.set_row(0, 39)
        ws.set_row(1, 29)

        def bar(row, text, bg, fg="white", size=12, height=32):
            ws.set_row(row, height)
            ws.merge_range(
                row,
                0,
                row,
                5,
                text,
                self.fmt(font_color=fg, font_size=size, bg_color=bg, bold=True, text_wrap=True, indent=1),
            )

        bar(0, "ZEIKAN     /     2B        Quy định xuất nhập khẩu theo mã HS", NAVY, size=18, height=42)
        bar(
            1,
            f"Nội bộ    •    {m['nomenclature_version']}    /    Bản {m['dataset_version']}    /    Chốt nghiên cứu {m['research_cutoff']}    /    Giờ Việt Nam",
            TEAL,
        )
        for j, (label, num, accent) in enumerate(
            [
                ("MÃ HS TRONG DANH MỤC", cv["inventory"], BLUE),
                ("LIÊN KẾT ỨNG VIÊN", counts["rule_hs_mappings"], TEAL),
                ("QUY TẮC ĐÃ DUYỆT", m["legal_approvals"], RUST),
            ]
        ):
            ws.merge_range(
                2,
                j * 2,
                2,
                2 * j + 1,
                label,
                self.fmt(bold=True, bg_color="#E5F0F4", font_color=accent, align="center", font_size=10),
            )
            ws.merge_range(
                3,
                j * 2,
                3,
                2 * j + 1,
                num,
                self.fmt(
                    bold=True,
                    bg_color="#F3F8FA",
                    font_color=accent,
                    align="center",
                    font_size=22,
                    num_format="#,##0",
                ),
            )
        ws.set_row(2, 22)
        ws.set_row(3, 36)
        bar(
            4,
            "Cần chuyên gia thẩm định    •    Các liên kết chỉ gợi ý điều cần kiểm tra. Thiếu kết quả không chứng minh hàng được miễn, được phép hoặc bị cấm.",
            "#FCE9D9",
            RUST,
            11,
            38,
        )
        bar(
            5,
            f"{nfmt(cv['mapped'])} mã có ứng viên, gồm {nfmt(cv['outside_tariff'])} mã có liên kết ngoài lĩnh vực biểu thuế. Chỉ {nfmt(cv['mapped_cells'])} / {nfmt(cv['total_cells'])} tổ hợp mã × lĩnh vực × chiều có liên kết trực tiếp.",
            "#E7F1F4",
            INK,
            11,
            37,
        )
        for j, t in enumerate(["Mở trang", "Nội dung", "Dòng xem", "Tập nền", "Phạm vi", "Hình thức"]):
            ws.write(6, j, t, self.fmt(bg_color=NAVY, font_color="white", indent=1, bold=True))
        ws.set_row(6, 26)
        ws.freeze_panes(7, 1)
        desc = [
            "Khả năng truy cập và quyền dùng",
            "Số hiệu, mốc thời gian và bản gốc",
            "Địa chỉ dẫn chiếu của quy tắc",
            "29 lĩnh vực theo hai chiều",
            "Phạm vi, hành động và căn cứ",
            "Lọc mã rồi đối chiếu dòng nguồn",
            "Nơi nộp, thời điểm và phương án",
            "Diễn giải và biểu thức kiểm tra",
            "Phạm vi loại trừ có điều kiện",
            "Gồm cả viện dẫn chưa phân loại",
            "Tổng hợp theo mã từ ma trận",
            "Mốc thu thập và sửa đổi",
            "Gộp theo sự kiện, loại và mức độ",
            "Vấn đề ưu tiên chờ xác nhận",
            "Mẫu số, cách đo và điểm hạn chế",
            "Đối chiếu khả năng của Phase 1",
        ]
        for i, key in enumerate(NAMES[1:], 1):
            r = 6 + i
            ws.set_row(r, 32)
            s = self.counts[key]
            q = s["rows"]
            d = s["source_total"]
            bg = "#EAF2F6" if i % 2 else "#F8FBFC"
            ws.write_url(
                r,
                0,
                "internal:'" + key + "'!A1",
                self.fmt(bg_color=bg, font_color=GROUP[i], underline=1, bold=True, indent=1),
                key,
            )
            kind = "Tổng hợp" if i + 1 in (12, 14) else "Trích chọn" if d != q else "Đầy đủ trong tập"
            for j, v in enumerate((TITLES[i], q, d, desc[i - 1], kind), 1):
                ws.write(
                    r,
                    j,
                    v,
                    self.fmt(
                        font_size=10 if j > 3 else 11,
                        bg_color=bg,
                        num_format="#,##0",
                        text_wrap=True,
                        indent=1,
                        bold=j == 1,
                        font_color=RUST if i == 14 else INK,
                    ),
                )
        ws.autofilter(6, 0, 22, 5)
        bar(
            23,
            "Cách đọc    /    07 chọn liên kết tiêu biểu. Tra toàn bộ dòng trong Regulatory_Dataset/parquet. 04 trích căn cứ của quy tắc. Dấu … chỉ văn bản rút gọn.",
            "#E7F1F4",
            INK,
            11,
            38,
        )
        bar(
            24,
            "Từ ngày đầu đến trước ngày cuối. Ô trống chỉ thông tin chưa có hoặc không được ghi riêng. Mốc kiểm tra truy cập khác với mốc duyệt nghiệp vụ.",
            "#E7F1F4",
            INK,
            11,
            35,
        )
        bar(
            25,
            "Mẫu theo chiều    /    85079092 nhập khẩu    •    85071092, 85071095 xuất khẩu. Kiểm tra loại hình và ngày khai trước khi lập danh sách chứng từ.",
            TEAL,
            size=11,
            height=36,
        )
        bar(26, "Bản dữ liệu    /    " + self.digest, NAVY, size=10, height=24)
        ws.activate()
        self.w.close()
        return self.counts


def compose(root, path):
    root = Path(root)
    manifest = read(root / "manifest.json")
    tot = manifest["counts"]
    at = manifest["research_cutoff"]
    if filehash(PHASE2A) != manifest["reference_hashes"]["phase_2a"]:
        raise ValueError("Nomenclature does not match export")

    def meta(k):
        return read(root / "metadata" / (k + ".json"))

    def rs(k, cols=None):
        return rows(root, k, cols)

    inv = Inventory()
    codelook = {v["record_id"]: c for c, v in inv.data.items()}
    docs = index(rs("legal_documents"), "document_id")
    versions = index(rs("legal_document_versions"), "document_version_id")
    auth = index(rs("regulatory_authorities"), "authority_id")
    assets = group(rs("source_assets"), "document_version_id")
    sources = index(rs("regulatory_sources"), "source_id")
    aliases = meta("facts_vi")
    domains = index(rs("regulatory_domains"), "domain_id")
    rv = index(rs("regulatory_rules"), "rule_version_id")
    links = group(rs("rule_sources"), "rule_version_id")
    prim = {
        k: next(z["provision_version_id"] for z in a if z["evidence_role"] == "PRIMARY")
        for k, a in links.items()
    }
    citations = group(rs("rule_sources"), "provision_version_id")
    conds = index(rs("rule_conditions"), "condition_id")
    trig = {c["rule_version_id"]: c for c in conds.values() if c["condition_role"] == "TRIGGER"}
    req = group(rs("document_requirements"), "rule_version_id")
    dt = index(rs("document_types"), "type_code")
    exc = group(rs("rule_exceptions"), "rule_version_id")
    edges = list(rs("legal_relationships"))
    evid = {x["evidence_id"] for x in edges}
    issues = list(rs("review_queue"))
    events = index(rs("regulatory_change_events"), "change_event_id")
    counts = Counter()
    codes = defaultdict(set)
    example = {}
    samples = set(meta("sample_checks"))
    extra = set(
        "01012100 04090000 17011200 17011300 28011000 30049099 32091090 33049930 39076100 72193200 85071092 85071095 85079092".split()
    )
    extra.update(codelook[q["record_id"]] for q in issues if q["record_id"])
    chosen = {}
    scoped = defaultdict(set)
    for m in rs("rule_hs_mappings"):
        rid = m["rule_version_id"]
        code = codelook[m["record_id"]]
        r = rv[rid]
        f = day(m["effective_from"])
        e = day(m["effective_to"])
        counts[rid] += 1
        if valid_on(at, f, e):
            for dr in ["IMPORT", "EXPORT"] if r["trade_direction"] == "BOTH" else [r["trade_direction"]]:
                scoped[code, dr].add(rid)
        k = (rid, code[:2], m["mapping_type"], f, e)
        if k not in example or code < codelook[example[k]["record_id"]]:
            example[k] = m
        if code in samples or code in extra and (rid, code, m["mapping_type"]) not in codes[code]:
            chosen[m["mapping_id"]] = m
            codes[code].add((rid, code, m["mapping_type"]))
    for m in example.values():
        chosen[m["mapping_id"]] = m
    sids = {a["scope_id"] for a in chosen.values()}
    scopes = {s["scope_id"]: s for s in rs("scope_expressions") if s["scope_id"] in sids}
    wanted = set(citations) | evid | {s["provision_version_id"] for s in scopes.values()}
    parts = {
        d["provision_version_id"]: d
        for d in rs(
            "legal_provisions",
            "provision_version_id document_version_id asset_id source_location source_page article_number clause_number point_number appendix_number table_number row_number heading_vi original_text_vi provision_type extraction_method verification_status".split(),
        )
        if d["provision_version_id"] in wanted
    }
    if not wanted <= set(parts):
        raise ValueError("Missing citations")
    byasset = index(rs("source_assets"), "asset_id")

    def number(id_):
        return docs[id_]["document_number"] if id_ else ""

    def doc(pid):
        return versions[parts[pid]["document_version_id"]]

    def ref(pid):
        return number(doc(pid)["document_id"])

    def file(pid):
        p = parts[pid]
        a = byasset[p["asset_id"]]
        url = a["direct_url"].split("#")[0]
        if a["file_type"] == "pdf" and p["source_page"]:
            url += "#page=" + str(p["source_page"])
        return link(
            url, "Tệp " + str(a["ordinal"]) + (" • tr. " + str(p["source_page"]) if p["source_page"] else "")
        )

    def official(pid):
        d = doc(pid)
        return None if d["source_id"] == "SKDS" else link(d["source_url"], ref(pid))

    def src(pid):
        return link(doc(pid)["source_url"], ref(pid))

    def near(pid):
        return ref(pid) + " • " + parts[pid]["source_location"]

    def describe(c):
        return cond_vi(json.loads(c["condition_json"]), aliases)

    def except_vi(rid):
        return join(a["description_vi"] for a in exc[rid])

    def need(rid):
        return join(dt[q["type_code"]]["name_vi"] for q in req[rid])

    def phase(rs_, k="rule_version_id"):
        return join(rv[a[k]]["rule_code"] for a in rs_)

    b = Book(path, manifest)
    b.digest = filehash(root / "manifest.json")
    b.table(
        2,
        "Source ID|Nguồn|Availability|Cơ quan|Phân loại|URL|Lần kiểm tra (VN)|HTTP|Kết nối|Định dạng|Phạm vi|Phương pháp|API|Xác thực|Tần suất|Tự động hóa|Tái phân phối|Thương mại|Hạn mức|Giới hạn|Độ tin cậy|Lịch sử|Quan sát|Địa chỉ gốc",
        [18, 36, 24, 29, 26, 19, 24, 11, 26, 24, 34, 43, 25, 25, 29, 21, 20, 20, 36, 30, 37, 35, 48, 69],
        (
            [
                s["source_id"],
                s["source_name_vi"],
                s["availability"],
                auth[s["authority_id"]]["authority_name_vi"],
                s["authority_class"],
                link(s["url"]),
                s["checked_at"],
                s["http_status"],
            ]
            + values(
                s,
                "integration formats scope_vi strategy_vi api_status authentication frequency_vi automated_access redistribution commercial_use rate_limit_vi completeness_vi reliability_vi history_vi observations_vi url",
            )
            for s in sources.values()
        ),
        "Truy cập được một trang chỉ chứng minh khả năng tiếp cận tại thời điểm thử. Cột kết nối cho biết mức tự động hóa.",
        freeze=1,
    )

    def documents():
        for v, d in sorted(versions.items(), key=lambda a: number(a[1]["document_id"])):
            doc_ = docs[d["document_id"]]
            items = assets[v]
            a_id = doc_["issuing_authority_id"]
            yield (
                [
                    doc_["document_number"],
                    d["title_vi"],
                    d["source_id"],
                    link(d["source_url"]),
                    auth[a_id]["authority_name_vi"],
                    doc_["legal_character"],
                    doc_["document_type"],
                ]
                + values(
                    d,
                    "signed_on published_on reported_start effective_from effective_to temporal_status temporal_note_vi verification_status checked_at known_from",
                )
                + [
                    len(items),
                    sum(t["source_pages"] or 0 for t in items if t["is_primary"]),
                    sum(t["ocr_pages"] or 0 for t in items if t["is_primary"]),
                    d["rights_class"],
                    d["document_id"],
                    v,
                    d["snapshot_hash"],
                    d["source_url"],
                ]
            )

    b.table(
        3,
        "Document Number|Tên văn bản|Source ID|Nguồn|Cơ quan ban hành|Tính chất|Loại|Ngày ký|Ngày công bố|Mốc từ cổng|Từ ngày|Trước ngày|Temporal Status|Lưu ý hiệu lực|Verification Status|Kiểm tra (VN)|Ghi nhận (VN)|Số tệp|Trang PDF chính|Trang OCR|Quyền sử dụng|Document ID|Version ID|SHA-256 bộ tệp|Địa chỉ gốc",
        [27, 64, 17, 18, 29, 27, 19, 16, 16, 16, 16, 16, 27, 52, 27, 24, 24, 12, 14, 14, 23, 32, 34, 54, 69],
        documents(),
        "Phân biệt ngày ký, công bố, hiệu lực, thời điểm hệ thống ghi nhận và thời điểm kiểm tra. Không suy hiệu lực từ ngày tải.",
        freeze=1,
    )

    def provisions():
        for pid in sorted(citations, key=lambda a: (ref(a), parts[a]["source_location"])):
            p = parts[pid]
            yield (
                [
                    ref(pid),
                    p["source_location"],
                    cut(p["original_text_vi"], 615),
                    file(pid),
                    p["provision_type"],
                ]
                + values(
                    p,
                    "article_number clause_number point_number appendix_number table_number row_number source_page extraction_method verification_status",
                )
                + [
                    join(j["evidence_role"] for j in citations[pid]),
                    cut(phase(citations[pid]), 289),
                    pid,
                    p["document_version_id"],
                    p["asset_id"],
                ]
            )

    b.table(
        4,
        "Document Number|Vị trí nguồn|Trích nội dung tiếng Việt|Xem bản gốc|Loại nút|Điều|Khoản|Điểm|Phụ lục|Bảng|Dòng|Trang|Cách đọc|Verification Status|Vai trò|Quy tắc sử dụng|Provision Version ID|Document Version ID|Asset ID",
        [26, 24, 74, 18, 20, 13, 12, 12, 15, 12, 12, 11, 25, 23, 26, 39, 34, 34, 32],
        provisions(),
        "Tất cả vị trí được rule_sources viện dẫn trực tiếp. Dấu … biểu thị trích đoạn. Đọc cả tiêu đề, ngoại lệ, phụ lục và bản ký trong hồ sơ nguồn.",
        tot["legal_provisions"],
    )

    def domain_rows():
        for d in meta("domain_coverage"):
            dom = domains[d["domain_id"]]
            u = d["status_counts"]
            yield (
                [dom["domain_name_vi"], d["trade_direction"], d["domain_id"]]
                + values(
                    d,
                    "documents active_general_rules active_scoped_rules inventory mapped codes_with_document_link verified",
                )
                + [
                    u.get(k, 0)
                    for k in (
                        "REQUIRES_EXPERT_REVIEW",
                        "PARTIALLY_RESEARCHED",
                        "INSUFFICIENT_INFORMATION",
                        "DISCOVERED",
                        "NOT_RESEARCHED",
                    )
                ]
                + [dom["scope_vi"]]
            )

    b.table(
        5,
        "Lĩnh vực|Chiều|Domain ID|Văn bản|Quy tắc chung|Quy tắc theo danh mục|Tổng HS|Có ứng viên|Có gợi ý chứng từ|Đã duyệt|Cần chuyên gia|Rà một phần|Thiếu dữ kiện|Đã phát hiện|Chưa nghiên cứu|Phạm vi",
        [34, 15, 34, 12, 14, 16, 14, 14, 15, 13, 15, 14, 15, 14, 15, 47],
        domain_rows(),
        "Mỗi dòng tính trên cùng danh mục mã. Một mã có thể xuất hiện ở nhiều lĩnh vực. Không cộng số mã giữa các dòng.",
    )

    def rule_rows():
        for k, r in sorted(rv.items(), key=lambda a: (a[1]["domain_id"], a[1]["rule_code"])):
            p = prim[k]
            yield [
                r["rule_code"],
                r["rule_name_vi"],
                domains[r["domain_id"]]["domain_name_vi"],
                r["trade_direction"],
                r["action_vi"],
                src(p),
                parts[p]["source_location"],
                r["commodity_scope"],
                r["requirement_type"],
                r["business_stage"],
                r["effective_from"],
                r["effective_to"],
                r["temporal_status"],
                r["verification_status"],
                cut(describe(trig[k]), 523),
                cut(except_vi(k), 410),
                cut(need(k), 413),
                counts[k],
                len(links[k]),
                r["rule_id"],
                k,
                r["domain_id"],
                r["known_from"],
            ]

    b.table(
        6,
        "Rule Code|Tên quy tắc|Lĩnh vực|Chiều|Cần làm rõ|Căn cứ|Vị trí|Phạm vi hàng|Loại|Giai đoạn|Từ ngày|Trước ngày|Temporal Status|Verification Status|Điều kiện chính|Loại trừ|Chứng từ liên quan|Liên kết HS|Dẫn chiếu|Rule ID|Rule Version ID|Domain ID|Ghi nhận (VN)",
        [32, 47, 35, 14, 58, 26, 22, 28, 23, 20, 15, 15, 28, 23, 57, 50, 49, 16, 14, 34, 34, 29, 24],
        rule_rows(),
        "Quy tắc chung phải kiểm tra theo thủ tục kể cả khi không có liên kết trực tiếp đến mã. Điều kiện chi tiết ở 09 và ngoại lệ ở 10.",
        freeze=1,
    )

    sample_index = meta("sample_checks")

    def order_mapping(a):
        c = codelook[a["record_id"]]
        r = rv[a["rule_version_id"]]
        rank = 2 if c not in samples else 0 if r["rule_code"] in sample_index[c]["direct_candidates"] else 1
        return rank, c, r["rule_code"], a["mapping_id"]

    def mapping():
        for m in sorted(chosen.values(), key=order_mapping):
            k = m["rule_version_id"]
            r = rv[k]
            c = codelook[m["record_id"]]
            s = scopes[m["scope_id"]]
            q = s["provision_version_id"]
            p = prim[k]
            a = parts[p]
            t = parts[q]
            note = s["review_note_vi"] or ""
            if c in samples:
                hint = (
                    "Cùng chiều mẫu."
                    if r["rule_code"] in sample_index[c]["direct_candidates"]
                    else "Chiều dùng để so sánh hoặc kỳ khác mẫu."
                )
                note = hint + " " + note
            if c in samples and r["rule_code"] == "transit_ban":
                note = (
                    "Rà kinh doanh tạm nhập tái xuất, chuyển khẩu và hàng đã qua sử dụng. Xuất trực tiếp hàng mới không kích hoạt nhánh này. "
                    + note
                )
            elif c == "85079092" and r["domain_id"] == "USED_MACHINERY":
                note = (
                    "Sàng lọc theo chương 85. Cần xác định hàng nhập có thực sự thuộc máy, thiết bị hoặc dây chuyền đã qua sử dụng. "
                    + note
                )
            spec = json.loads(s["expression_json"])
            base = except_vi(k)
            if spec.get("exclude"):
                base = join([base, "Loại các mã hoặc tiền tố " + join(spec["exclude"], ", ")])
            if spec.get("conditional_exclusions"):
                base = join(
                    [base, "Kiểm tra loại trừ có điều kiện với " + join(spec["conditional_exclusions"], ", ")]
                )
            if doc(p)["source_id"] == "SKDS":
                note = "Bản sao tham khảo. Chưa tải được tệp trên CSDL quốc gia. " + note
            yield [
                m["mapping_id"],
                c,
                inv.data[c]["nomenclature_version"],
                inv.data[c]["full_description_vi"],
                r["domain_id"],
                r["trade_direction"],
                ref(p),
                a["article_number"],
                a["clause_number"],
                t["appendix_number"],
                r["rule_id"],
                m["mapping_type"],
                cut(s["original_expression_vi"], 420),
                cut(describe(trig[k]), 420),
                cut(base, 320),
                r["action_vi"],
                cut(need(k), 340),
                m["effective_from"],
                m["effective_to"],
                official(p),
                m["last_verified"],
                m["verification_status"],
                cut(note, 365),
                r["rule_code"],
                s["original_code"],
                s["verification_status"],
                near(p),
                near(q),
                file(q),
                q,
                s["scope_id"],
                k,
                m["record_id"],
                doc(p)["source_id"],
                doc(q)["checked_at"],
            ]

    b.table(
        7,
        MAPPING
        + "|Rule Code|Mã ghi trong văn bản|Scope Status|Vị trí điều khoản|Vị trí dòng phụ lục|Tệp phạm vi|Provision Version ID|Scope ID|Rule Version ID|Record ID|Source ID|Kiểm tra nguồn (VN)",
        [
            31,
            15,
            22,
            56,
            32,
            16,
            25,
            12,
            12,
            14,
            33,
            24,
            57,
            56,
            45,
            53,
            45,
            16,
            16,
            27,
            17,
            23,
            52,
            32,
            26,
            23,
            36,
            36,
            21,
            33,
            35,
            34,
            35,
            16,
            23,
        ],
        mapping(),
        "Ứng viên chưa duyệt. PROHIBITED_GOODS là nhóm cần kiểm tra. Chỉ kết luận sau khi xét loại hình, mô tả, thời điểm và ngoại lệ. Xem điều kiện ở cột N.",
        tot["rule_hs_mappings"],
    )

    def doc_rows():
        for k, items in req.items():
            r = rv[k]
            for v in items:
                p = v["provision_version_id"]
                cid = v["condition_id"]
                yield [
                    r["rule_code"],
                    dt[v["type_code"]]["name_vi"],
                    v["requirement_role"],
                    v["document_scope"],
                    r["trade_direction"],
                    v["timing_vi"],
                    v["issuer_vi"],
                    v["validity_vi"],
                    v["alternative_vi"],
                    v["electronic_vi"],
                    describe(conds[cid]) if cid else "Theo điều kiện của quy tắc.",
                    src(p),
                    parts[p]["source_location"],
                    file(p),
                    v["verification_status"],
                    v["type_code"],
                    v["requirement_id"],
                    r["rule_id"],
                    k,
                    cid,
                    p,
                ]

    b.table(
        8,
        "Rule Code|Chứng từ|Vai trò|Cấp hồ sơ|Chiều|Thời điểm|Chủ thể cấp hoặc lập|Hiệu lực cần kiểm tra|Phương án thay thế|Hình thức điện tử|Điều kiện riêng|Căn cứ|Vị trí|Xem nguồn|Verification Status|Loại chứng từ|Requirement ID|Rule ID|Rule Version ID|Condition ID|Provision Version ID",
        [32, 49, 29, 24, 14, 39, 41, 44, 49, 45, 52, 27, 24, 19, 26, 33, 35, 34, 34, 35, 34],
        doc_rows(),
        "Phân biệt nộp cho hải quan, thực hiện thủ tục chuyên ngành, lưu giữ và chứng minh điều kiện. Không cộng tất cả chứng từ thành một bộ bắt buộc.",
        freeze=1,
    )
    uses = defaultdict(set)
    ops = defaultdict(set)
    options = defaultdict(set)

    def conditions():
        for c in conds.values():
            k = c["rule_version_id"]
            r = rv[k]
            x = json.loads(c["condition_json"])
            for leaf in leaves(x):
                f = leaf["field"]
                uses[f].add(k)
                ops[f].add(leaf["operator"])
                a = leaf.get("value", "")
                for v in a if isinstance(a, list) else [a]:
                    options[f].add(str(v))
            yield [
                r["rule_code"],
                c["condition_role"],
                describe(c),
                join(json.loads(c["fields_json"]), ", "),
                src(prim[k]),
                parts[prim[k]]["source_location"],
                c["condition_id"],
                r["rule_id"],
                k,
                c["schema_version"],
                c["condition_json"],
            ]

    b.table(
        9,
        "Rule Code|Vai trò|Biểu thức đọc theo nghiệp vụ|Tên dữ kiện|Văn bản|Vị trí chính|Condition ID|Rule ID|Rule Version ID|Phiên bản|Biểu thức JSON",
        [33, 19, 75, 47, 26, 21, 35, 34, 33, 14, 95],
        conditions(),
        "Đọc từ trong ngoặc ra. VÀ cần đủ các vế, HOẶC cần ít nhất một vế. Thiếu dữ kiện không được thay bằng số 0 hoặc giá trị sai.",
        freeze=1,
    )

    def exceptions():
        for k, items in exc.items():
            r = rv[k]
            for v in items:
                p = v["provision_version_id"]
                yield [
                    r["rule_code"],
                    v["description_vi"],
                    describe(conds[v["condition_id"]]),
                    src(p),
                    parts[p]["source_location"],
                    file(p),
                    r["trade_direction"],
                    v["verification_status"],
                    v["exception_id"],
                    r["rule_id"],
                    v["condition_id"],
                    p,
                    k,
                ]

    b.table(
        10,
        "Rule Code|Phạm vi ngoại lệ|Khi nào cần xét|Văn bản|Vị trí|Tệp nguồn|Chiều|Verification Status|Exception ID|Rule ID|Condition ID|Provision Version ID|Rule Version ID",
        [32, 62, 57, 29, 20, 18, 15, 25, 34, 34, 35, 34, 34],
        exceptions(),
        "Ngoại lệ chỉ thay đổi nhánh tương ứng. Nếu chưa đủ chứng cứ, cần thu thập bổ sung trước khi xác nhận miễn hoặc loại trừ.",
        freeze=1,
    )

    def relations():
        for e in sorted(
            edges,
            key=lambda x: (
                x["relationship_type"] == "REFERENCES",
                x["relationship_type"],
                x["source_version_id"],
            ),
        ):
            p = e["evidence_id"]
            yield [
                ref(p),
                e["relationship_type"],
                number(e["target_document_id"]),
                e["relationship_level"],
                e["scope_vi"],
                e["effective_from"],
                e["effective_to"],
                src(p),
                parts[p]["source_location"],
                file(p),
                e["verification_status"],
                e["relationship_id"],
                p,
                e["target_provision_version_id"],
                e["source_version_id"],
            ]

    b.table(
        11,
        "Văn bản nguồn|Quan hệ|Văn bản đích|Cấp|Phạm vi cần đọc|Từ ngày|Trước ngày|Nguồn|Vị trí|Mở tệp|Verification Status|Relationship ID|Provision Version ID|Target Provision ID|Source Version ID",
        [28, 24, 29, 21, 47, 16, 16, 29, 21, 19, 25, 34, 34, 34, 34],
        relations(),
        "Quan hệ REFERENCES chỉ là tín hiệu viện dẫn. Tách các trường hợp thay thế, sửa đổi, bãi bỏ, đính chính và tạm ngưng.",
    )

    def coverage():
        for code in inv.order:
            a = scoped[code, "IMPORT"]
            z = scoped[code, "EXPORT"]
            u = a | z
            types = sorted({rv[k]["domain_id"] for k in u})
            yield [
                code,
                code[:2],
                inv.data[code]["full_description_vi"],
                len(a),
                len(z),
                len([k for k in u if rv[k]["domain_id"] != "TARIFF_POLICY"]),
                len([k for k in u if req[k]]),
                0,
                len(types),
                join(types, ", "),
                cut(join(sorted(rv[k]["rule_code"] for k in a), ", "), 454),
                cut(join(sorted(rv[k]["rule_code"] for k in z), ", "), 387),
                inv.data[code]["record_id"],
                at,
            ]

    b.table(
        12,
        "HS Code|Chapter|Mô tả đầy đủ theo Phase 2A|Ứng viên nhập|Ứng viên xuất|Ngoài chính sách biểu thuế|Gắn chứng từ|Đã duyệt|Số lĩnh vực|Lĩnh vực có liên kết|Quy tắc nhập|Quy tắc xuất|Record ID|Ngày rà soát",
        [16, 12, 61, 15, 15, 18, 14, 12, 13, 52, 60, 51, 35, 16],
        coverage(),
        "Đếm phiên bản quy tắc khác nhau có liên kết trong kỳ. Hai chiều có thể trùng. Số 0 ở đây chỉ là kết quả đếm trong bộ dữ liệu. Ma trận chi tiết ở hs_regulatory_coverage.",
        tot["hs_regulatory_coverage"],
    )

    def changes():
        for key, e in sorted(
            events.items(),
            key=lambda a: (
                a[1]["change_type"] == "BASELINE_OBSERVED",
                a[1]["change_type"],
                a[1]["document_id"],
            ),
        ):
            yield [
                number(e["document_id"]),
                e["change_type"],
                number(e["target_document_id"]),
                e["review_priority"],
                e["interpretation_status"],
                e["effective_from"],
                e["detected_at"],
                link(e["evidence_url"]),
                cut(e["affected_provisions_json"], 360),
                e["old_reference"],
                e["new_reference"],
                key,
                e["new_version_id"],
            ]

    b.table(
        13,
        "Văn bản|Loại sự kiện|Văn bản đích|Review Priority|Status|Mốc hiệu lực|Ghi nhận (VN)|Bằng chứng|Dẫn chiếu ảnh hưởng|Mốc cũ|Mốc mới|Event ID|Version ID",
        [27, 27, 28, 16, 26, 16, 24, 19, 45, 44, 44, 34, 34],
        changes(),
        "BASELINE_OBSERVED chỉ là ghi nhận lần đầu. Các quan hệ lịch sử được phục dựng từ văn bản, khác với phát hiện thay đổi trực tuyến.",
    )

    def impacts():
        agg = defaultdict(list)
        for z in rs("regulatory_update_impacts"):
            agg[tuple(values(z, "change_event_id entity_type severity action_vi verification_status"))].append(
                z
            )
        for (ev, ty, level, action, st), items in sorted(agg.items()):
            e = events[ev]
            keys = sorted(str(i["entity_id"]) for i in items)
            yield [
                number(e["document_id"]),
                number(e["target_document_id"]),
                e["change_type"],
                ty,
                level,
                len(items),
                join(keys[:4], ", ") + (" …" if len(keys) > 4 else ""),
                action,
                e["effective_from"],
                st,
                ev,
                link(e["evidence_url"]),
            ]

    b.table(
        14,
        "Văn bản nguồn|Văn bản đích|Thay đổi|Đối tượng|Severity|Số dòng gốc|Ví dụ khóa|Việc cần làm|Từ ngày|Impact Status|Event ID|Bằng chứng",
        [27, 28, 22, 26, 16, 13, 41, 54, 16, 25, 34, 19],
        impacts(),
        "Gộp theo sự kiện, loại đối tượng, mức độ, hành động và trạng thái. HS_HEADING là nhóm bốn số, không phải số mặt hàng bị áp chính sách.",
        tot["regulatory_update_impacts"],
    )

    def review():
        for v in sorted(
            issues, key=lambda x: (x["priority"] != "HIGH", x["record_id"] is None, x["conflict_type"])
        ):
            yield (
                [v["issue_id"], v["priority"], codelook.get(v["record_id"]), number(v["document_id"])]
                + values(v, "problem_vi ambiguity_vi impact_vi interpretations_vi resolution_vi question_vi")
                + [
                    link(v["supporting_url"], "Mở căn cứ ↗"),
                    v["status"],
                    v["conflict_type"],
                    v["domain_id"],
                    rv.get(v["rule_version_id"], {}).get("rule_code"),
                    v["supporting_url"],
                ]
            )

    b.table(
        15,
        REVIEW + "|Status|Conflict Type|Domain ID|Rule Code|URL",
        [32, 14, 15, 30, 48, 48, 42, 39, 50, 55, 22, 16, 32, 29, 37, 65],
        review(),
        "Mỗi dòng là một câu hỏi cần ý kiến chuyên môn. Ô HS trống nếu vấn đề thuộc cả nhóm, không gán một mã đại diện thay thế.",
    )
    b.table(
        16,
        "Metric ID|Định nghĩa|Tử số|Mẫu số|Tỷ lệ (%)|Phạm vi|Loại trừ|Cách kiểm tra|Giới hạn",
        [23, 41, 14, 14, 14, 38, 39, 46, 47],
        (
            values(
                v,
                "metric_id definition_vi numerator denominator percent scope_vi exclusions_vi method_vi limitations_vi",
            )
            for v in meta("quality_metrics")
        ),
        "Mẫu số chỉ thuộc phạm vi nêu trên từng dòng. Chưa xác định tổng số văn bản điều chỉnh xuất nhập khẩu trên toàn quốc.",
        freeze=1,
    )
    att = index(rs("phase1_attributes"), "attribute_id")

    def gaps():
        for field in sorted(uses, key=lambda s: (-len(uses[s]), s)):
            k, ln, scope, task = gap(field)
            names = ["ATTR-" + i for i in ln.split()]
            related = sorted(rv[i]["rule_code"] for i in uses[field])
            yield [
                field,
                aliases[field],
                k,
                scope,
                task,
                len(uses[field]),
                join(names),
                join(att[j]["business_name_vi"] for j in names),
                join(sorted(ops[field])),
                cut(join(sorted(options[field]), ", "), 248),
                cut(join(related, ", "), 340),
            ]

    b.table(
        17,
        "Field|Nghĩa dữ kiện|Đối chiếu Phase 1|Cấp dữ liệu|Cần giữ hoặc xác minh|Quy tắc dùng|Khóa tham khảo|Tên trường liên quan|Phép kiểm tra|Giá trị trong biểu thức|Ví dụ quy tắc",
        [38, 47, 25, 29, 52, 13, 29, 35, 24, 37, 40],
        gaps(),
        "Các trường Phase 1 là gợi ý về ngữ cảnh. Giá trị nêu là hằng số đang xét, không phải toàn bộ miền giá trị. Thiếu bằng chứng cần để chưa xác định.",
        freeze=1,
    )
    return b.finish()


def build(root=OUT, target=None):
    root = Path(root)
    target = Path(target or root.parent / "Regulatory_Knowledge_Base.xlsx")
    integrity(root)
    if read(root / "manifest.json")["legal_approvals"]:
        raise ValueError("This renderer targets research snapshots only")
    target.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        tmp = Path(folder) / target.name
        cnt = compose(root, tmp)
        from zipfile import ZipFile

        with ZipFile(tmp) as z:
            assert z.testzip() is None
        os.replace(tmp, target)
    write(
        WORK / "checkpoints/workbook.json",
        dict(manifest=filehash(root / "manifest.json"), sha256=filehash(target), sheets=cnt),
    )
    print(len(cnt) + 1, "sheets,", target.stat().st_size, "bytes")


if __name__ == "__main__":
    build()
