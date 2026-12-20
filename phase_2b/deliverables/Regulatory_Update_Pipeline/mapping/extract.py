"""Evidence-locked appendix profiles. Unknown revisions require revalidation."""

from mapping.hs import *
from normalization.structure import slug, stream
from collections import Counter
from functools import lru_cache
import itertools

# Profiles are tied to the exact document byte digests in config/evidence_lock.json.
# leaf = only expand legally inclusive leaves, never higher context rows.
# exact = emit only actual 8 digit lines; screen = product predicates must be checked.
PROFILES = {
    ("BXD41.26", 4): ("building_high", 2, "screen"),
    ("BXD41.26", 5): ("building_medium", 2, "screen"),
    ("BCT48.26", 3): ("used_consumer", 0, "leaf"),
    ("BCT48.26", 4): ("used_vehicle", 0, "leaf"),
    ("BCT48.26", 5): ("conflict_diamond", 0, "exact"),
    ("BCT48.26", 6): ("rough_diamond", 0, "exact"),
    ("BKHCN36.26", 3): ("mst_high", 3, "screen"),
    ("BKHCN36.26", 4): ("mst_medium", 3, "screen"),
    ("BCT33.26", 3): ("moit_quality", 2, "screen"),
    ("BXD49.26", 3): ("transport_high", 3, "screen"),
    ("BXD49.26", 4): ("transport_medium", 3, "screen"),
    ("BNNMT27.26", 3): ("mae_medium", 2, "leaf"),
    ("BNNMT27.26", 4): ("mae_high", 2, "leaf"),
    ("BNNMT44.26", 2): ("mae_high_vet", 2, "leaf"),
    ("BKHCN56.26", 3): ("equipment_ages", 2, "screen"),
    ("ND292.26", 12): ("uniform", 1, "screen"),
    ("ND201.26", 3): ("export_201", 1, "exact"),
}
QUOTAS = [
    "wto",
    "cptpp",
    "evfta",
    "ukvfta",
    "vifta",
    "eaeu",
    "aanzfta",
    "acfta",
    "ajfta",
    "vcfta",
    "vjepa",
    "laos",
    "cambodia",
]
for k, q in enumerate(QUOTAS, 7):
    PROFILES["BCT48.26", k] = ("quota_" + q, 0, "leaf")
for k in range(3, 8):
    PROFILES["BCT28.26", k] = ("moit_food", 0, "leaf")
AGRO_START = [
    93,
    572,
    611,
    628,
    673,
    1195,
    1320,
    1374,
    1420,
    2354,
    3192,
    3397,
    3462,
    3471,
    3586,
    3615,
    4061,
    4094,
    4296,
    4338,
    4529,
    4853,
    4925,
    4951,
    4985,
    5043,
    5091,
    5112,
    9187,
    9631,
]
AGRO_NAMES = [
    "land_quarantine",
    "livestock",
    "breed_ban",
    "breed_conserve",
    "aqua_quarantine",
    "aquaculture_list",
    "fish_export_conditional",
    "fish_export_ban",
    "plant_quarantine",
    "plant_food",
    "seed",
    "plant_gene_ban",
    "salt",
    "feed",
    "bio_15",
    "bio_16",
    "bio_17",
    "vet",
    "fertilizer",
    "wood_export_ban",
    "wood_export",
    "forest_seed",
    "pesticide",
    "pesticide_ban",
    "fishery",
    "farm_waste",
    "farm_equipment",
    "agro_pre",
    "agro_post",
    "agro_risk_old",
]
# Only fully matching HS exclusions. Partial products in residual codes retain a predicate.
EXCLUDED = {
    "1.T3.R6": ["39269032", "39269041", "39269081"],
    "1.T3.R20": ["43039020"],
    "1.T3.R21": ["43040020"],
    "1.T3.R58": ["61151010"],
    "1.T3.R59": ["62114310", "62129011", "62129091"],
    "1.T3.R68": ["6406"],
    "1.T3.R200": ["85164010", "851680", "851690"],
    "1.T3.R239": ["91059110", "91059910"],
    "1.T4.R3": ["87120010"],
}
COUNT = Counter()


def agro(j):
    return AGRO_NAMES[bisect_right(AGRO_START, j) - 1]


def simple_code(s):
    s = norm(s)
    if re.fullmatch(
        r"(?:\d\d\.\d\d|\d{4}\.\d\d(?:\.\d\d)?|\d{8})(?:\s*(?:(?:,|;|hoặc|và|/)\s*)?(?:\d\d\.\d\d|\d{4}\.\d\d(?:\.\d\d)?|\d{8}))*[;,.]?",
        s,
    ):
        return read_codes(s)
    return []


def source_edition(k):
    if k == "BTTTT11.18":
        return "PRE_TT31_UNCONFIRMED"
    if k in ("BCT28.26", "BYT15.24", "BNNPTNT01.24", "BCT33.26", "BKHCN36.26"):
        return NOM
    if k == "ND292.26":
        return "AHTN_2022_CONTEXT"
    return "VN_EDITION_UNCONFIRMED"


def codes_from(k, p, inv):
    j = p["ordinal"]
    l = p["source_location"]
    t = p["normalized_text_vi"]
    meta = json.loads(p["context_json"] or "{}")
    cells = [norm(v) for v in meta.get("cells", [])]
    context = [norm(v) for v in meta.get("context", [])]
    effective = " | ".join(context) if context else t
    tab = int(p["table_number"] or 0)
    o = p.get("row_number") or 0

    def add(name, codes, how="exact", reason=None, raw=None, edition=None):
        if not codes and how not in ("unresolved", "no_code"):
            return
        yield dict(
            group_code=name,
            p=p,
            raw_code=raw or ", ".join(codes) or None,
            codes=codes,
            policy=how,
            edition=edition or source_edition(k),
            explanation=reason,
            scope_vi=effective,
        )

    if k == "BYT09.24" and meta.get("grid"):
        gr = meta["grid"]
        val = gr.get("agreed_code")
        if not 1 <= tab <= 14:
            raise ValueError("Unknown medicine list")
        name = "health_list_" + str(tab)
        evidence = (
            "Bản sao y trang "
            + str(p["source_page"])
            + ", danh mục "
            + str(tab)
            + ". Hai lượt đọc mã cùng dòng. Tên, dạng dùng, vị trí ô gộp và phiên bản pháp luật phải được kiểm tra trên ảnh gốc."
        )
        if gr.get("inspection"):
            ins = gr["inspection"]
            note = (
                "Đã đối chiếu cột mã trên ảnh trang "
                + str(p["source_page"])
                + ". Tên, dạng dùng, chỉ định, nguồn gốc, tiêu đề ô gộp vẫn cần xem lại trên bản gốc."
            )
            if ins["method"] == "SHARED_PREFIX":
                note += " Diễn giải dấu / theo tiền tố chung của hai đuôi. Cần xác nhận trước khi áp dụng."
            if ins["codes"]:
                yield from add(name, ins["codes"].split(), "layout", note, ins["visible_code"], NOM)
            else:
                yield from add(
                    name,
                    [],
                    "unresolved",
                    "Cách ghi mã thiếu số, viết dính hoặc chỉ có phân nhóm. Giữ nguyên và chưa mở rộng.",
                    ins["visible_code"],
                    NOM,
                )
        elif val:
            yield from add(name, [val], "layout", evidence, gr["first"], NOM)
        else:
            yield from add(
                name,
                [],
                "unresolved",
                "Hai lượt đọc cột mã khác nhau, thiếu chữ số hoặc có nhiều mã. Đọc bản sao y tại trang gốc, không đoán mã.",
                gr.get("first") or gr.get("second"),
                NOM,
            )
    if k == "BYT09.24" and meta.get("inspected_row"):
        raw = cells[-1]
        name = "health_list_" + str(tab)
        if raw == "-":
            yield from add(
                name,
                [],
                "no_code",
                "Dòng cuối không có mã cụ thể, đối chiếu hàng thực tế theo nguyên tắc tại Điều 3.",
                None,
                NOM,
            )
        else:
            yield from add(
                name,
                raw.split(),
                "screen",
                "Đã đọc cột mã từ ảnh của bản sao y. Nhãn tóm tắt để tra cứu. Đối chiếu đúng dòng và loại trừ. Không tự suy ra giấy phép.",
                raw,
                NOM,
            )
    if k == "QDBCT3334" and l == "1.p4.ocr21":
        yield from add(
            "ad26",
            ["39076100"],
            "exact",
            "Đối chiếu bản ký, trang 4, mục 2.1. Kiểm tra dạng hàng, chỉ số độ nhớt, mật độ và nước xuất xứ. Khởi xướng điều tra.",
            "3907.61.00",
        )
    if k == "BCT33.26" and l in ("1.T3.R12", "1.T3.R13", "1.T3.R14"):
        yield from add(
            "lead_paint",
            read_codes(cells[2]),
            "exact",
            "Mục 2.5 các loại sơn. Kiểm tra ghi chú và phạm vi QCVN 08:2020/BCT sửa đổi. Không gán cho toàn bộ phân nhóm.",
            cells[2],
        )
    if k == "BCT11.22" and l == "1.seg3.p17":
        yield from add(
            "sugar_auction",
            ["1701"],
            "screen",
            "Chỉ đường thô, đường tinh luyện thuộc phương thức đấu giá, xác minh từng đợt.",
            "17.01",
        )
    if k == "BNNPTNT16.22" and l == "1.seg8":
        yield from add(
            "wood_glue",
            read_codes(t.split("|")[-1]),
            "screen",
            "Ô mã gộp ở Phụ lục A. Đọc toàn bộ danh mục keo theo loại và mô tả, kiểm tra trường hợp loại trừ tại 1.1.2.",
            t.split("|")[-1].strip(),
        )
    if k == "ND206.25" and (hit := re.match(r"^\d+ \| (\d{4}\.\d{2}\.\d{2}) \|", t)):
        raw = hit[1]
        a = canonical(raw)
        if j < 91:
            g = (
                "lao_eggs"
                if a.startswith("0407")
                else "lao_rice_above"
                if a.startswith("1006")
                else "lao_sugar"
            )
        elif j < 410:
            g = "lao_tobacco_above" if a.startswith("2401") else "lao_no_preference"
        else:
            g = "lao_rice" if a.startswith("1006") else "lao_tobacco"
        yield from add(
            g,
            [a],
            "exact",
            "Phải xét đồng thời Điều 4–8. Thuốc lá và gạo xuất hiện ở hai phụ lục theo nhánh trong hoặc vượt hạn ngạch.",
            raw,
        )
    if k in ("ND26.23", "ND144.24", "ND199.25", "ND201.26") and cells:
        detailed = next((c for c in cells[:3] if re.fullmatch(r"\d{4}\.\d\d\.\d\d\.\d\d", c)), None)
        if detailed and (k != "ND26.23" or j < 2666) and (k != "ND201.26" or tab == 3):
            group = {
                "ND26.23": "export_base",
                "ND144.24": "export_144",
                "ND199.25": "export_199",
                "ND201.26": "export_201",
            }[k]
            yield from add(
                group,
                [detailed.replace(".", "")[:8]],
                "tariff_detail",
                "Dòng biểu 10 số. Chỉ dùng 8 số đầu để sàng lọc. Đọc mô tả và kỳ của từng dòng con, không đồng nhất mức thuế với mã 8 số.",
                detailed,
            )
            return
    if k == "BXD69.25" and tab == 3 and o in (2, 3, 4):
        # The vehicle list does not state any HS code. Only a narrow description-based sample is linked.
        if o == 4:
            yield from add(
                "vehicle_label_subset",
                [],
                "no_code",
                "Xe gắn máy hai bánh. Phân loại theo cấu tạo, loại động cơ và chứng cứ. Không tự nối toàn bộ 87.11.",
                edition="DESCRIPTION_ONLY",
            )
            return
        heading = "8703" if o == 2 else "8711"
        phrases = (
            ("o to kieu sedan",) if o == 2 else ("xe mo to khac", "xe mo to va xe scooter", "xe mo to dia hinh")
        )
        text = lambda c: fold(" > ".join(inv.data[c]["full_description_vi"].split(" > ")[3:]))
        vals = [c for c in inv.prefix[heading] if any(w in text(c) for w in phrases) and "ckd" not in text(c)]
        note = (
            "Đối chiếu hẹp theo mô tả Phase 2A. Chỉ chọn "
            + ("một số loại sedan" if o == 2 else "một số mô tô, cần xác minh hai bánh")
            + " ngoài nhánh CKD. Phụ lục không ghi mã HS. Danh sách gợi ý còn thiếu mẫu xe và cấu hình khác, vẫn xét quy tắc chung."
        )
        yield from add("vehicle_label_subset", vals, "description", note, edition="DESCRIPTION_ONLY")
        return
    if (k, tab) in PROFILES and o > 1:
        group, pos, how = PROFILES[k, tab]
        if k == "BKHCN36.26":
            if tab == 3 and 52 < o < 107:
                group = {87: "wifi_24", 90: "wifi_5"}.get(o, "ict_high")
            if tab == 4 and 105 < o < 193:
                group = "ict_lithium" if o in (191, 192) else "ict_medium"
        if k == "BXD49.26" and l == "1.T3.R85":
            group = "moto_battery"
        if len(cells) <= pos:
            return
        cell = cells[pos]
        if not cell or cell in ("-", "–"):
            return
        if "mã số" in cell.lower():
            return
        vals = read_codes(cell)
        if not vals:
            if re.search(r"\d{2}", cell):
                yield from add(group, [], "unresolved", "Cần đối chiếu định dạng ô mã.", cell)
            return
        note = None
        if k == "BXD41.26" and l in ("1.T4.R5", "1.T4.R6", "1.T4.R7"):
            yield from add(
                "building_fill",
                vals,
                "exact",
                "Chỉ giới hạn đối với yêu cầu mới áp dụng từ 01/07/2028 theo khoản 4 Điều 3 Thông tư 89/2026/TT-BXD.",
                cell,
            )
        if k == "BXD41.26" and l == "1.T5.R5":
            vals = read_codes(cell.replace("4411. 92.00", "4411.92.00"))
            note = "Giữ nguyên chuỗi nguồn. Chỉ bỏ khoảng trắng tại 4411. 92.00 để đối chiếu. Không suy diễn số thiếu trong 410.90.00."
            vals.append("4109000")
        if k == "BNNMT27.26" and tab == 3 and 311 <= o and (cells[0].startswith("4.") or not cells[0]):
            note = "Đối chiếu hàng thuốc thú y với Điều 1 Thông tư 44/2026/TT-BNNMT và quy định miễn theo nhóm."
        if k == "BCT48.26" and tab == 5:
            note = "Cột lưu ý chỉ áp dụng với kim cương thô xung đột."
        if k == "BCT48.26" and tab in (3, 4) and len(cells) > 2 and cells[2]:
            note = cells[2]
        if group == "ict_lithium":
            note = "Đối chiếu mục II.6, ghi chú (5) và cột mô tả. Loại pin sạc dự phòng của dòng này. PDF Công báo 405 trang tệp 111 có mã 8507.60.10 chưa tìm thấy ở Phase 2A."
        if k == "BKHCN56.26" and len(cells) >= 4:
            note = "Tuổi tối đa theo dòng, tính bằng năm. Giới hạn ghi trong bảng " + cells[3] + "."
        if k == "BXD49.26" and "hoặc" in cell:
            note = "Hai cách ghi trong một ô, cần xác định phạm vi theo mô tả."
        yield from add(group, vals, how, note, cell)
        return
    if (k, tab) in [("ND292.26", 11), ("BKHCN63.26", 3)] and o > 1:
        c = split_code(cells, 1)
        if c:
            yield from add(
                "transit_ban" if k == "ND292.26" else "digital_future", [c], "leaf", raw=" | ".join(cells[1:4])
            )
        return
    if k == "ND292.26" and 3 <= tab <= 10 and o > 1:
        yield from add(
            [
                "export_ban_list",
                "import_ban_list",
                "designated_import",
                "export_permit_list",
                "import_permit_list",
                "export_cond_list",
                "import_cond_list",
                "cfs_list",
            ][tab - 3],
            [],
            "no_code",
            "Phạm vi mô tả. Phải tra công bố chi tiết của cơ quan được giao trước khi nối mã.",
        )
    if k == "ND26.26" and l == "1.p107":
        yield from add(
            "chemical_declaration",
            ["28", "29"],
            "screen",
            "Xét hóa chất thực tế và khoản 7 Điều 6. Không tự áp với hỗn hợp ngoài hai chương.",
            "chương 28 và chương 29",
        )
    if k == "BKHCN56.26" and l == "1.p16":
        yield from add(
            "used_equipment",
            ["84", "85"],
            "screen",
            "Chỉ sàng lọc máy, thiết bị, dây chuyền đã dùng phục vụ sản xuất tại Việt Nam. Xem các trường hợp loại trừ.",
            "Chương 84 và Chương 85",
        )
    if k == "ND110.26" and l in ("1.T6.R14", "1.T6.R15"):
        islead = l.endswith("14")
        vals = [
            v
            for v in inv.order
            if v.startswith(("850710", "850720") if islead else ("850730", "850750", "850760", "850780"))
        ]
        yield from add(
            "battery_epr",
            vals,
            "description",
            "Đối chiếu tên ắc quy tại Phụ lục I với nhóm 85.07 trong Phase 2A. Không gán nghĩa vụ của sản phẩm hoàn chỉnh cho mã bộ phận.",
            raw=None,
            edition="DESCRIPTION_ONLY",
        )
    if k in ("QDBCT1959", "QDBCT2948") and (
        k == "QDBCT1959" and 44 <= j <= 48 or k == "QDBCT2948" and 32 <= j <= 33
    ):
        vals = read_codes(t.replace("7225.99:90", "7225.99.90"))
        yield from add(
            "ad20" if k == "QDBCT1959" else "ad_inquiry",
            vals,
            "exact",
            "Đã so danh sách mã với tin cùng quyết định của Bộ Công Thương. Bản đính kèm quét, kiểm tra lại thông số và phạm vi nước.",
            raw=t,
        )
    if k == "QDTTG13.23" and len(cells) >= 4:
        c = split_code(cells, len(cells) - 3)
        if c:
            yield from add("scrap_import", [c], raw=" | ".join(cells[-3:]))
    if k == "BCT08.23" and 267 <= j <= 271:
        yield from add(
            "used_medical",
            [cells[0]],
            "screen",
            "Khoản 3 Điều 21 Thông tư 48/2026 giữ phạm vi này đến hết 31/12/2026.",
        )
    if k == "BTC33.23" and j >= 415 and j <= 445 and cells:
        c = canonical(cells[0])
        if c == "87":
            yield from add(
                "origin_control",
                [v for v in inv.order if v[:4] in ("8702", "8703", "8704")],
                "description",
                "Phụ lục V mục III giới hạn ở ô tô và có nhiều loại trừ. Chỉ gợi ý 8702–8704 theo mô tả, nhóm khác chưa phân định. Không áp cả Chương 87.",
                cells[0],
            )
        elif c:
            yield from add(
                "origin_control",
                [c],
                "leaf",
                "Đối chiếu tên nhóm thịt và sản phẩm hoặc than, không mở rộng ngoài mô tả.",
                cells[0],
            )
    if k == "BTTTT11.18" and j > 35 and cells:
        vals = [s for s in cells if s]
        head = next((i for i, x in enumerate(vals) if re.fullmatch(r"\d{4}|\d\d\.\d\d", x)), None)
        if head is not None:
            v = vals[head]
            c = split_code(vals, head) or canonical(v)
            if c:
                yield from add(
                    "it_old",
                    [c],
                    "legacy",
                    "Văn bản trước TT31. Không thay mã tự động, cần bảng tương quan quốc gia.",
                    raw=" | ".join(vals[head : head + 3]),
                )
    if k == "BNNPTNT01.24" and j >= 93:
        g = agro(j)
        if g in ("agro_pre", "agro_post", "agro_risk_old"):
            # Layout of the old binary DOC has fragmented X flags. Preserve separate
            # research evidence, never attach a pre-clearance obligation automatically.
            if not re.search(r"\d{4}\.\d\d\.\d\d", t):
                return
            vals = read_codes(t)
            vals = [v for v in vals if len(v) == 8]
            if vals:
                yield from add(
                    g,
                    vals,
                    "layout",
                    "Các dấu x có thể bị tách trong DOC. Phần kiểm tra chất lượng cần xét bãi bỏ từng phần theo Điều 6 TT27/2026 và Điều 3 TT44/2026.",
                )
            return
        if cells:
            pieces = [c for c in cells if c]
            valid = [c for c in pieces if simple_code(c)]
            # Within enumerated tables, avoid interpreting sequential identifiers or standards as HS.
            valid = [c for c in valid if re.search(r"\d{4}\.\d\d|\d\d\.\d\d|\d{8}", c)]
            if valid:
                vals = list(dict.fromkeys(v for a in valid for v in simple_code(a)))
                yield from add(
                    g,
                    vals,
                    "leaf",
                    "Xét tiêu đề mục, tên loài, công dụng, ghi chú và văn bản chuyên ngành hiện hành.",
                    raw=" | ".join(valid),
                )
        elif re.fullmatch(r"\d{4}\.\d\d\.\d\d", t):
            yield from add(g, [canonical(t)], "layout", "Mã bị tách khỏi dòng mô tả trong tệp DOC.", t)
    if k == "BYT15.24" and j >= 50:
        vals = [v for v in read_codes(t) if len(v) == 8]
        if vals:
            yield from add(
                "health_food",
                vals,
                "exact" if cells else "layout",
                "Xem trường hợp loại trừ tại Điều 3 đã đính chính theo Quyết định 988/QĐ-BYT.",
                raw=t if not cells else next((c for c in cells if re.search(r"\d{4}\.\d\d\.\d\d", c)), t),
            )
    if (
        k in ("BYT19.24", "BYT16.24", "QDTTG31.26")
        and p["source_page"]
        and p["source_page"] >= 3
        and p["extraction_method"] == "OCR_VIE"
    ):
        vals = [v.replace(".", "") for v in re.findall(r"(?<!\d)\d{4}\.\d\d\.\d\d(?!\d)", t)]
        if vals:
            yield from add(
                {"BYT19.24": "medical_list", "BYT16.24": "biocide_list", "QDTTG31.26": "border_office"}[k],
                vals,
                "layout",
                "Mã do OCR gợi ý, cần xem trang gốc và toàn bộ mô tả hàng trước khi dùng.",
                raw=t,
            )
    if k == "ND108.25" and l == "1.p3.l27":
        yield from add(
            "export_108",
            ["252310"],
            "screen",
            "Đối chiếu hai giai đoạn thời gian. Không suy rộng mức thuế từ trích đoạn.",
            raw="2523.10",
        )
    if k == "NQ25.26" and l == "1.p17":
        yield from add(
            "fuel_25", read_codes(t), "exact", "Ba mã theo Điều 2, chú ý thời hạn tại Điều 3.", raw=t
        )
    if k == "ND174.25" and j > 35:
        vals = [v.replace(".", "") for v in re.findall(r"(?<!\d)\d{4}\.\d\d\.\d\d(?!\d)", t)]
        if vals:
            yield from add(
                "vat_exclusion",
                vals,
                "layout",
                "Chỉ là dấu hiệu trong phụ lục. Xác minh tên sản phẩm, điều khoản áp dụng và thời kỳ giảm thuế.",
                raw=t,
            )
    if k in ("ND126.22", "ND26.23", "ND199.25", "ND144.24", "ND73.25", "ND72.26") and cells:
        if k == "ND126.22":
            if j < 67:
                return
            name = "atiga"
        elif k == "ND26.23":
            if j < 254:
                return
            name = (
                "export_base"
                if j < 2666
                else "mfn"
                if j < 22192
                else "chapter98"
                if j < 23752
                else "vehicles"
                if j < 23774
                else "beyond_quota"
            )
        elif k in ("ND73.25", "ND72.26"):
            if j < (32 if k == "ND73.25" else 27):
                return
            name = "import_73" if k == "ND73.25" else "import_72"
        elif k == "ND199.25":
            if j < 30:
                return
            name = "export_199" if j < 54 else "import_199"
        else:
            if j < 24:
                return
            name = "export_144" if j < 50 else "import_144"
        if name == "chapter98":
            vals = [
                v.replace(".", "")
                for v in re.findall(r"(?<!\d)\d{4}\.\d\d\.\d\d(?!\d)", t)
                if not v.startswith("98")
            ]
            if vals:
                yield from add(
                    name,
                    vals,
                    "exact",
                    "Đối chiếu đồng thời mã chương 98 và điều kiện tại Mục II. Không thay dòng quốc gia.",
                    t,
                )
            return
        cell = next(
            (v for v in cells[:3] if re.fullmatch(r"\d{4}\.\d\d(?:\.\d\d)?|\d{8}|\d{2}\.\d\d", v)), None
        )
        if not cell:
            return
        c = canonical(cell)
        if not c:
            return
        if len(c) < 8 and name in ("mfn", "atiga"):
            return
        if c.startswith("98"):
            return
        yield from add(
            name,
            [c],
            "exact" if name in ("mfn", "atiga") else "leaf",
            "Biểu theo từng văn bản. Kiểm tra văn bản sửa đổi, kỳ áp dụng, ký hiệu và chú thích trước khi dùng.",
            cell,
        )


def finalized(x, inv, children):
    p = x["p"]
    codes = x["codes"]
    how = x["policy"]
    g = x["group_code"]
    why = x["explanation"] or "Đối chiếu đầy đủ mô tả, tiêu đề, hạn chế và ghi chú trong phụ lục gốc."
    ed = x["edition"]
    bad = [c for c in codes if c not in inv.prefix]
    strong = [
        c
        for c in codes
        if c not in bad
        and not (len(c) == 8 and c in children and how != "tariff_detail")
        and not (len(c) < 8 and (how == "exact" or how == "leaf" and c in children))
    ]
    if how == "legacy" or how == "unresolved" or bad and not strong:
        typ = "UNRESOLVED"
    elif how == "no_code":
        typ = "DESCRIPTION_ONLY"
    elif not strong:
        typ = "STRUCTURAL"
    elif how == "tariff_detail":
        typ = "MIXED_CONDITIONS"
    elif how == "description":
        typ = "DESCRIPTION_MATCH"
    elif len(strong) > 1:
        typ = "EXPLICIT_LIST"
    elif len(strong[0]) < 8:
        typ = "EXPLICIT_PREFIX"
    else:
        typ = "EXPLICIT_EXACT"
    rule = compiled_scope(
        typ, strong, how in ("leaf", "screen"), basis=why, original_codes=codes, unmatched=bad
    )
    if how == "tariff_detail":
        rule["tariff_line_code"] = x["raw_code"].replace(".", "")
    if g.startswith("quota_"):
        loc = p["source_location"]
        except_codes = {
            **{"1.T" + str(t) + ".R2": ["040711", "040719"] for t in range(7, 18)},
            "1.T12.R3": ["24011040", "24011050"],
            "1.T18.R8": ["17011200"],
            "1.T19.R9": ["240130"],
        }
        if loc in except_codes:
            rule["exclude"] = except_codes[loc]
            why += " Loại theo cột lưu ý của chính dòng này. Mã bị loại gồm " + ", ".join(rule["exclude"]) + "."
    if g in ("used_consumer", "used_vehicle"):
        rule["exclude"] = EXCLUDED.get(p["source_location"], [])
        if p["source_location"] == "1.T3.R6":
            rule["conditional_exclusions"] = [
                "39269039",
                "39269053",
                "39269055",
                "39269059",
                "39269060",
                "39269099",
            ]
    if g == "ict_lithium":
        rule["excluded_by_fact"] = "external_power_bank"
    if g in ("wifi_24", "wifi_5"):
        rule["excluded_by_fact"] = "explosion_protected_communications"
    if g == "moto_battery" and p["source_location"] == "1.T3.R85":
        rule["exclude"] = ["850790"]
        rule["required_fact"] = "accumulator_for_electric_motorcycle"
        why += " Nhóm 85.07 được lọc theo mô tả ắc quy dùng cho mô tô điện, xe gắn máy điện. Loại 8507.90 là bộ phận khi lập ứng viên."
    rule["basis"] = why
    leaves = inv.expand(rule)
    sid = uid("SCOPE", g, p["provision_version_id"])
    status = (
        "CROSSWALK_REQUIRED"
        if how == "legacy" or bad
        else "UNRESOLVED"
        if how == "unresolved"
        else "DESCRIPTION_REVIEW"
        if how in ("no_code", "description")
        else "LAYOUT_REVIEW"
        if how == "layout" or p["extraction_method"].startswith("OCR_")
        else "GROUP_ONLY"
        if typ == "STRUCTURAL"
        else "CANDIDATE"
    )
    return dict(
        scope_id=sid,
        group_code=g,
        provision_version_id=p["provision_version_id"],
        original_expression_vi=x["scope_vi"],
        original_code=x["raw_code"] if ed != "DESCRIPTION_ONLY" else None,
        expression_type=typ,
        expression_json=jsonstr(rule),
        referenced_nomenclature=ed,
        target_nomenclature=NOM,
        alignment_status="EDITION_CITED"
        if ed == NOM and not bad
        else "CORRELATION_REQUIRED"
        if how == "legacy" or bad
        else "DESCRIPTION_ONLY"
        if how in ("no_code", "description")
        else "MEMBERSHIP_ONLY",
        expansion_basis=how.upper(),
        candidate_count=len(leaves),
        review_note_vi=why,
        verification_status=status,
    ), leaves


def extract(d, inv, work=WORK, approved_lock=None):
    k = slug(d["number"])
    lock = read(CFG / "evidence_lock.json") if approved_lock is None else approved_lock
    if d["snapshot"] != lock.get(k, {}).get("snapshot"):
        return
    rows = []
    children = defaultdict(set)
    for p in stream(d, work):
        for x in codes_from(k, p, inv):
            for c in x["codes"]:
                if x["policy"] == "tariff_detail":
                    children[x["group_code"]].add(c)
                for size in (2, 4, 6):
                    if len(c) > size:
                        children[x["group_code"]].add(c[:size])
            rows.append(x)
    for row in rows:
        yield finalized(row, inv, children[row["group_code"]])


def map_type(scope, code):
    original = json.loads(scope["expression_json"])
    if scope["expression_type"] == "DESCRIPTION_MATCH":
        return "DESCRIPTION_MATCH"
    if code not in original["codes"]:
        return "HIERARCHY_EXPANSION"
    return scope["expression_type"]


if __name__ == "__main__":
    from parsers.material import catalog

    inv = Inventory()
    for d in catalog():
        ctr = defaultdict(Counter)
        codes = defaultdict(set)
        bad = defaultdict(list)
        for x, vs in extract(d, inv):
            g = x["group_code"]
            ctr[g][x["verification_status"]] += 1
            codes[g].update(vs)
            if x["verification_status"] == "CROSSWALK_REQUIRED":
                bad[g].append(x["original_code"])
        for g, c in ctr.items():
            print(slug(d["number"]), g, len(codes[g]), dict(c), bad[g][:3], flush=True)
