"""Typed candidates require pinpoint evidence. Other co-citations stay neutral."""

from normalization.structure import *
from normalization.dictionary import DOM, AUTH
from mapping.evidence import address

# Source, locator, target, operation, scope, optional exact target address, optional end.
LINKS = [
    (
        "QH11.26",
        "p58",
        "QH54.14",
        "AMENDS",
        "Thay nội dung Điều 24 về hồ sơ hải quan. Đối chiếu thời hạn dùng tờ khai tại điểm a khoản 1, ngày áp dụng theo Điều 2 và chuyển tiếp tại Điều 3.",
        "p12.l21",
    ),
    (
        "QH11.26",
        "p68",
        "QH54.14",
        "AMENDS",
        "Thay nội dung Điều 25 về thời hạn nộp hồ sơ từ 01/03/2027. Đối chiếu Điều 24 mới khi xét thời hạn sử dụng tờ khai.",
        "p13.l3",
    ),
    (
        "QDBCT3352",
        "p3.l7",
        "BCT37.26",
        "CORRECTS",
        "Khoản 2 Điều 1 sửa số thứ tự và điểm của Sửa đổi 01:2026 QCVN 08:2020/BCT. Đọc cả các điểm a, b, c.",
    ),
    (
        "BCT37.26",
        "p2.ocr26",
        "BCT51.20",
        "AMENDS",
        "Điều 3, Phụ lục III. Căn cứ gốc về hàm lượng chì trong sơn.",
    ),
    (
        "BCT37.26",
        "p20.ocr31",
        "BCT51.20",
        "PARTIALLY_REPEALS",
        "Mục VI của bản sửa đổi bãi bỏ Phụ lục A. Danh mục mới dẫn chiếu Thông tư 33/2026/TT-BCT.",
    ),
    ("BCT37.26", "p19.ocr19", "BCT33.26", "REFERENCES", "Danh mục sản phẩm làm căn cứ xác định các loại sơn. "),
    (
        "BXD10.24",
        "seg2.p116",
        "BXD04.23",
        "PARTIALLY_REPEALS",
        "Mục 1.4.3 và các phần 3, 4, 5 của QCVN 16:2023/BXD.",
    ),
    (
        "BXD10.24",
        "seg2.p117",
        "BXD04.23",
        "AMENDS",
        "Tên và mã trong Bảng 1. Kiểm tra tiếp Thông tư 41.",
        None,
        "2026-07-01",
    ),
    (
        "BXD41.26",
        "p131",
        "BXD04.23",
        "PARTIALLY_REPEALS",
        "Bãi bỏ phạm vi quy định, thay tên hàng và mã HS Bảng 1 bằng Phụ lục II và III.",
    ),
    ("BXD41.26", "p132", "BXD10.24", "REPEALS", "Khoản 3 Điều 18. Xem chuyển tiếp tại Điều 17."),
    (
        "BXD89.26",
        "p2.l3",
        "BXD04.23",
        "REPEALS",
        "Mốc 01/07/2027, kiểm tra bảo lưu chứng nhận và nội dung phải đánh giá bổ sung.",
    ),
    ("BNNPTNT22.23", "seg2.p262", "BNNPTNT16.22", "AMENDS", "Sửa quy định quản lý QCVN về keo dán gỗ."),
    (
        "BNNMT63.26",
        "p39.l6",
        "BNNPTNT22.23",
        "REPEALS",
        "Điều 21. Cần rà soát chuyển tiếp từng quy định sửa đổi.",
    ),
    (
        "BNNMT63.26",
        "p39.l17",
        "BNNPTNT16.22",
        "AMENDS",
        "Thay tên cơ quan và chức danh trong quy chuẩn về keo dán gỗ.",
    ),
    ("BCT61.25", "seg2.p31", "BCT11.22", "REFERENCES", "Dẫn chiếu phương thức đấu giá đường."),
    ("BCT61.25", "seg2.p19", "ND206.25", "REFERENCES", "Dẫn chiếu danh mục và số lượng hạn ngạch tại phụ lục."),
    (
        "BTC72.22",
        "seg2.p18",
        "BTC31.22",
        "SUSPENDS",
        "Ngưng từ ngày 01/12 đến hết 29/12/2022.",
        None,
        "2022-12-30",
    ),
    (
        "NQ15.26",
        "p14",
        "ND46.26",
        "SUSPENDS",
        "Đọc thời điểm chấm dứt tạm ngưng tại Điều 1, không giả định ngày kết thúc.",
    ),
    ("NQ15.26", "p17", "ND15.18", "EXTENDS", "Tiếp tục áp dụng trong khoảng tạm ngưng theo Điều 1."),
    ("ND292.26", "p578", "ND69.18", "REPLACES", "Thay thế từ 05/09/2026, đối chiếu hồ sơ chuyển tiếp."),
    ("BCT48.26", "p157", "BCT12.18", "REPEALS", "Bãi bỏ với bảo lưu chuyển tiếp tại Điều 21."),
    (
        "BCT48.26",
        "p170",
        "BCT12.18",
        "EXTENDS",
        "Danh mục thiết bị y tế đã qua sử dụng, xét bản sửa đổi năm 2023.",
        None,
        "2027-01-01",
    ),
    ("BKHCN63.26", "p30", "BTTTT11.18", "REPLACES", "Danh mục sản phẩm đã qua sử dụng từ năm 2027."),
    (
        "BKHCN71.26",
        "p49",
        "BKHCN26.25",
        "REPLACES",
        "Hiệu lực từ năm 2027. Xác định lại đối tượng sản phẩm theo văn bản mới.",
    ),
    ("BNNMT52.26", "p682", "BNNMT01.26", "REPEALS", "Kiểm dịch động vật trên cạn, kèm quy định chuyển tiếp."),
    ("BNNMT52.26", "p683", "BNNMT03.26", "REPEALS", "Kiểm dịch động vật thủy sản, kèm quy định chuyển tiếp."),
    (
        "BNNMT27.26",
        "p39",
        "BNNPTNT01.24",
        "PARTIALLY_REPEALS",
        "Phần kiểm tra chất lượng trong các phụ lục được chỉ ra. Đối chiếu ngày được sửa bởi TT44.",
    ),
    (
        "BNNMT44.26",
        "p34",
        "BNNMT27.26",
        "AMENDS",
        "Thay ngày dẫn chiếu của Thông tư 01/2024 trong khoản 3 Điều 6.",
        "p39",
    ),
    ("BNNMT44.26", "p14", "BNNMT27.26", "AMENDS", "Yêu cầu quản lý thuốc thú y theo nhóm liên quan."),
    ("BNNPTNT18.24", "seg3.p17", "BNNPTNT01.24", "AMENDS", "Nội dung thuốc thú y theo Điều 2."),
    ("BNNMT28.26", "p9", "BNNMT75.25", "AMENDS", "Khoản 1 Điều 1 và nội dung phụ lục thuốc bảo vệ thực vật."),
    ("QDBYT988", "seg2.p14", "BYT15.24", "CORRECTS", "Đính chính tại Điều 1, đối chiếu nội dung loại trừ."),
    ("BYT34.25", "p4.l33", "BYT06.11", "AMENDS", "Điểm a khoản 2 Điều 35 về nghiên cứu, kiểm nghiệm."),
    (
        "ND07.23",
        "p4.ocr43",
        "ND98.21",
        "AMENDS",
        "Điểm e khoản 1 và nội dung bổ sung tại khoản 2 Điều 48.",
        "p41.ocr34",
    ),
    ("ND04.25", "seg2.p12", "ND98.21", "AMENDS", "Điều khoản về quản lý thiết bị y tế được nêu tại Điều 1."),
    ("BXD45.26", "p10.l4", "BGTVT54.24", "AMENDS", "Điểm e khoản 1 Điều 10, báo cáo thử nghiệm.", "seg3.p254"),
    (
        "BXD45.26",
        "p10.l9",
        "BGTVT54.24",
        "AMENDS",
        "Điểm đ khoản 2 Điều 10, trường hợp miễn báo cáo.",
        "seg3.p260",
    ),
    ("BXD71.25", "p299", "BGTVT54.24", "AMENDS", "Phạm vi sửa đổi trong chương nêu tại dòng này."),
    (
        "BXD69.25",
        "p62",
        "BGTVT54.24",
        "PARTIALLY_REPEALS",
        "Quy định liên quan nhãn năng lượng, đối chiếu Điều 16 và khoản 9 Điều 19.",
    ),
    ("ND167.25", "seg2.p18", "ND08.15", "AMENDS", "Các thủ tục thuộc Điều 1, rà soát cả Nghị định 59/2018."),
    ("BTC121.25", "p26", "BTC38.15", "AMENDS", "Các khoản tại Điều 1, bao gồm hồ sơ hải quan."),
    (
        "BTC124.26",
        "p17",
        "BTC33.23",
        "AMENDS",
        "Bổ sung khoản 10 Điều 15 về kiểm tra xuất xứ trên cơ sở rủi ro.",
    ),
    ("ND05.25", "seg7.p336", "ND08.22", "AMENDS", "Nội dung giấy phép đối với phế liệu nhập khẩu."),
    (
        "ND144.24",
        "seg2.p19",
        "ND26.23",
        "AMENDS",
        "Biểu thuế xuất khẩu và nhập khẩu theo từng phụ lục sửa đổi.",
    ),
    ("ND73.25", "seg2.p19", "ND26.23", "AMENDS", "Dòng thuế nhập khẩu ưu đãi sửa đổi."),
    ("ND108.25", "p1.l44", "ND26.23", "AMENDS", "Dòng thuế xuất khẩu sửa đổi theo thời kỳ."),
    ("ND199.25", "seg2.p17", "ND26.23", "AMENDS", "Đối chiếu điều kiện và dòng biểu tại phụ lục."),
    ("ND201.26", "p17", "ND26.23", "AMENDS", "Nhóm mã xuất khẩu được sửa đổi."),
    (
        "ND72.26",
        "p16",
        "ND26.23",
        "AMENDS",
        "Biểu tạm thời đối với một số mặt hàng xăng dầu.",
        None,
        "2026-07-01",
    ),
    ("NQ25.26", "p15", "ND72.26", "EXTENDS", "Kéo dài thời hạn đến hết ngày 30/06/2026.", "p19", "2026-07-01"),
    ("ND359.25", "p30", "ND181.25", "AMENDS", "Điều khoản sửa đổi hướng dẫn thuế GTGT."),
    ("ND144.26", "p1.ocr26", "ND181.25", "AMENDS", "Các điểm, khoản của Điều 4 về thuế GTGT."),
    ("ND421.26", "p15", "ND181.25", "SUPERSEDES", "Chỉ thay Phụ lục II của văn bản đã sửa đổi."),
]
DATE_NOTES = {
    "BYT09.24": "Ngày theo khoản 1 Điều 4 bản sao y trang 3. Phải xác định riêng tình trạng sửa đổi và tác động của danh mục quản lý theo rủi ro.",
    "BCT51.20": "Mốc theo Điều 2, nhìn trực tiếp trên trang đầu bản ký công khai. Danh mục phụ lục cũ đã bị bãi bỏ theo Thông tư 37/2026.",
    "QDBCT3334": "Điều 3 và ngày ký trên ảnh trang 1. Tin Bộ Công Thương nêu hai ngày 11 và 18/12. Dùng 11/12/2026 của quyết định đính kèm. Chỉ khởi xướng điều tra.",
    "QDBCT3352": "Điều 2, ngày ký trên trang 1 của tệp đính chính đăng kèm Thông tư 37/2026. Dùng ngày 11/12/2026.",
    "BXD04.23": "Phạm vi từng phần thay đổi theo Thông tư 10/2024 và 41/2026. Bãi bỏ từ 01/07/2027 theo khoản 2 Điều 2 Thông tư 89/2026.",
    "BXD10.24": "Hết hiệu lực theo khoản 3 Điều 18 Thông tư 41/2026/TT-BXD.",
    "BNNPTNT22.23": "Cổng ghi 30/12/2022 trước ngày ký. Dùng ngày 01/02/2024 ghi tại seg2.p296, đối chiếu 125/VBHN-BNNMT. Mốc cuối theo Điều 21 Thông tư 63/2026.",
    "ND119.26": "Điều 6 khoản 3 ghi 01/01/2026 trước ngày ký. Phải rà soát hồi tố và đối tượng trước khi sử dụng.",
    "ND206.25": "Khoản 1 Điều 9. Đọc khoản 2 riêng cho tờ khai từ 24/02/2025 đến trước ngày ký để xem xét nộp thừa.",
    "BCT61.25": "Khoản 1 Điều 5. Đối chiếu khoản 2 cho hàng đã đăng ký từ 24/02/2025.",
    "BTC31.22": "Đã xét khoảng ngưng 01–29/12/2022 tại TT72. Mốc nối theo Phase 2A.",
    "BTC72.22": "Cửa sổ ngưng theo Điều 1. Rà riêng điều khoản chuyển tiếp.",
    "ND69.18": "Theo khoản 1 điều hiệu lực, dùng ngày ký khi metadata khác. Hết kỳ theo NĐ292.",
    "ND292.26": "Xem các Điều chuyển tiếp và hiệu lực, mô tả tại Phụ lục V không áp cho mọi giao dịch.",
    "ND72.26": "Ngày cuối đã tính gia hạn theo NQ25. Từ 01/07 phải tra lại nguồn thuế.",
    "NQ25.26": "Khoản 1 Điều 3 quy định đến hết ngày 30/06/2026.",
    "ND15.18": "Kiểm tra NQ15 và luật sửa đổi khi dùng. Khoảng trước khi tạm ngưng còn cần xác minh.",
    "ND46.26": "Tạm ngưng theo NQ15, điều kiện chấm dứt phụ thuộc văn bản mới.",
    "BNNMT44.26": "Xét ngày ký theo điều khoản thi hành. Đọc cùng TT27.",
    "BTNMT43.24": "Khoản 1 hiệu lực sau 06 tháng kể từ ngày ký, cần kiểm tra điều khoản chuyển tiếp.",
    "QDBCT2948": "Ngày ký theo Quyết định. Đây là khởi xướng điều tra.",
    "QDBCT1959": "Điều 3. Kỳ áp dụng biện pháp cần xét quyết định về sau.",
    "BNNPTNT01.24": "Ghi nhận bãi bỏ từng phần về chất lượng. Còn phải kiểm tra văn bản áp dụng riêng.",
    "ND174.25": "Thời gian giảm thuế ghi trong nghị định, kiểm tra từng phụ lục và thời điểm.",
}


def note(k, d):
    return DATE_NOTES.get(
        k,
        "Văn bản hợp nhất để tra cứu, xác định hiệu lực theo văn bản được hợp nhất."
        if "VBHN" in d["number"]
        else "Mốc từ nguồn công bố. Chưa xác nhận toàn bộ sửa đổi, bãi bỏ hoặc điều khoản riêng.",
    )


def resolve_pairs(documents, locked):
    for source, loc, target, op, label, *args in LINKS:
        if source not in locked or target not in locked:
            continue
        target_loc, end = (args + [None, None])[:2]
        yield (
            source,
            address(source, loc),
            target,
            op,
            label,
            address(target, target_loc) if target_loc else None,
            end,
        )


CAS_LISTS = {
    "3": "Phụ lục I · Hóa chất cơ bản",
    "4": "Phụ lục II · Sản xuất, kinh doanh có điều kiện",
    "5": "Phụ lục III · Kiểm soát đặc biệt, nhóm 1",
    "6": "Phụ lục III · Kiểm soát đặc biệt, nhóm 2",
    "7": "Phụ lục IV · Kế hoạch phòng ngừa, ứng phó sự cố",
}


def cas_rows(p):
    if p["table_number"] not in CAS_LISTS:
        return
    cells = json.loads(p["context_json"] or "{}").get("cells", [])
    if len(cells) < 4:
        return
    for cas in sorted(set(re.findall(r"(?<!\d)\d{2,7}-\d\d-\d(?!\d)", cells[3]))):
        dig = cas.replace("-", "")
        ok = sum(i * int(v) for i, v in enumerate(dig[-2::-1], 1)) % 10 == int(dig[-1])
        pid = p["provision_version_id"]
        yield dict(
            chemical_id=uid("CAS", pid, cas),
            provision_version_id=pid,
            cas_number=cas,
            checksum_valid=ok,
            list_name_vi=CAS_LISTS[p["table_number"]],
            verification_status="CANDIDATE" if ok else "CHECK_DIGIT_REVIEW",
        )
