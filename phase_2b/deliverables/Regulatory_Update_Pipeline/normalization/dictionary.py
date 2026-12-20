"""Curated subject index. Document families are not applicability decisions."""

from regbase import *

AUTH = {
    "SKDS": "Báo Sức khỏe và Đời sống",
    "QUACERT": "Trung tâm Chứng nhận Phù hợp (QUACERT)",
    "CHC": "Cục Hóa chất",
    "BGTVT": "Bộ Giao thông vận tải",
    "CP": "Chính phủ",
    "TTG": "Thủ tướng Chính phủ",
    "QH": "Quốc hội",
    "VPQH": "Văn phòng Quốc hội",
    "VPCP": "Văn phòng Chính phủ",
    "BNNMT": "Bộ Nông nghiệp và Môi trường",
    "BNNPTNT": "Bộ Nông nghiệp và Phát triển nông thôn",
    "BXD": "Bộ Xây dựng",
    "BTP": "Bộ Tư pháp",
    "BCT": "Bộ Công Thương",
    "BTC": "Bộ Tài chính",
    "HQ": "Cục Hải quan",
    "BKHCN": "Bộ Khoa học và Công nghệ",
    "BYT": "Bộ Y tế",
    "BTTTT": "Bộ Thông tin và Truyền thông",
    "BTNMT": "Bộ Tài nguyên và Môi trường",
    "CPVTM": "Cục Phòng vệ thương mại",
    "CD": "Cục Quản lý Dược",
    "CATTP": "Cục An toàn thực phẩm",
    "ASEAN": "Hiệp hội các quốc gia Đông Nam Á",
    "TVPL": "Thư Viện Pháp Luật",
    "WCO": "Tổ chức Hải quan Thế giới",
    "UNASSIGNED": "Chưa xác định cơ quan ban hành",
}


def authority(n):
    if "/QH" in n:
        return "QH"
    if "VPQH" in n:
        return "VPQH"
    return n.rsplit("-", 1)[-1].upper() if n.rsplit("-", 1)[-1].upper() in AUTH else "UNASSIGNED"


def kind(n):
    if "VBHN" in n:
        return "CONSOLIDATION"
    return next(
        (
            v
            for k, v in {
                "/TT-": "CIRCULAR",
                "/NĐ-": "DECREE",
                "/QĐ-": "DECISION",
                "/QH": "LAW",
                "/NQ-": "RESOLUTION",
                "/TB-": "NOTICE",
            }.items()
            if k in n
        ),
        "OTHER",
    )


def slug(n):
    p = n.split("/")
    code = authority(n)
    if "/NĐ-" in n:
        code = "ND"
    if "/NQ-" in n:
        code = "NQ"
    if "VBHN" in n:
        code = "HN" + code
    if "QĐ-" in n:
        code = "QD" + code
    return code + p[0] + ("." + p[1][-2:] if p[1].isdigit() else "")


DOM = {
    "GENERAL_CUSTOMS": (
        "Thủ tục hải quan",
        "BTC HQ",
        "Khai, kiểm tra, phân loại và thông quan",
        "QH54.14 HNVPQH156.26 QH90.25 QH133.25 QH11.26 ND08.15 ND59.18 ND167.25 BTC38.15 BTC39.18 BTC121.25 BTC142.26 BTC154.26 BTC176.26 BTC85.26 ND417.26 QDTTG31.26 NQ49.26 BTC31.22 BTC72.22",
    ),
    "IMPORT_POLICY": (
        "Chính sách nhập khẩu",
        "BCT BTC",
        "Phạm vi quản lý và thủ tục nhập",
        "QH05.17 ND292.26 ND69.18 BCT48.26 QDTTG31.26 NQ49.26",
    ),
    "EXPORT_POLICY": (
        "Chính sách xuất khẩu",
        "BCT BTC",
        "Điều kiện xuất và nước đến",
        "QH05.17 ND292.26 ND69.18 BCT48.26 BNNPTNT01.24 BYT08.25",
    ),
    "PROHIBITED_GOODS": (
        "Hàng cấm",
        "BCT BKHCN",
        "Xét mô tả, mã, tình trạng và loại giao dịch",
        "ND292.26 BCT48.26 BCT12.18 BCT08.23 BCT26.26 BTTTT11.18 BKHCN63.26 BKHCN26.25 BKHCN71.26",
    ),
    "RESTRICTED_GOODS": (
        "Hàng hạn chế",
        "BCT",
        "Hạn ngạch, kim cương thô và biện pháp hạn chế",
        "ND292.26 BCT48.26 BCT11.22 BCT61.25",
    ),
    "IMPORT_LICENSE": (
        "Giấy phép nhập khẩu",
        "BCT BYT BKHCN",
        "Chỉ xét khi có danh mục hoặc căn cứ cấp phép",
        "ND292.26 BCT48.26 BKHCN26.25 BKHCN71.26 ND26.26 ND98.21 ND163.25",
    ),
    "EXPORT_LICENSE": (
        "Giấy phép xuất khẩu",
        "BCT",
        "Giấy phép và cơ chế quản lý hàng xuất",
        "ND292.26 BCT48.26 ND26.26",
    ),
    "CONDITIONAL_TRADE": (
        "Kinh doanh có điều kiện",
        "BCT",
        "Điều kiện hoạt động và giao dịch đặc thù",
        "QH05.17 ND292.26 BCT48.26 HNBCT73.26 HNBCT74.26 BCT11.22 BCT61.25",
    ),
    "SPECIALIZED_INSPECTION": (
        "Kiểm tra chuyên ngành",
        "BTC BNNMT BYT BCT",
        "Trình tự kiểm tra trước và sau thông quan",
        "BTC121.25 BNNPTNT01.24 BNNMT22.26 ND37.26 BCT34.26",
    ),
    "QUALITY_INSPECTION": (
        "Kiểm tra chất lượng",
        "BKHCN BCT BNNMT BXD",
        "Mức rủi ro và phương thức theo sản phẩm",
        "BXD41.26 BXD10.24 QH78.25 ND37.26 BCT33.26 BCT34.26 BKHCN36.26 BNNMT27.26 BNNMT44.26 BXD49.26 BYT27.26",
    ),
    "TECHNICAL_CONFORMITY": (
        "Hợp quy và quy chuẩn kỹ thuật",
        "BKHCN BCT BNNMT BXD",
        "Phân biệt chứng nhận, công bố, thử nghiệm",
        "HNBCT145.26 BCT37.26 BCT51.20 QDBCT3352 BXD41.26 BXD10.24 BXD04.23 BXD89.26 HNBCT138.26 HNBCT139.26 HNBNNMT125.26 BNNPTNT16.22 BNNPTNT22.23 BNNMT63.26 BCT78.26 BCT80.26 HNBCT143 HNBCT144.26 BKHCN14.26 BKHCN36.26 BCT33.26 BXD49.26 BGTVT54.24 BXD71.25 BXD45.26 HNBXD80.26 BNNMT27.26 BNNMT44.26 ND37.26 BTNMT43.24",
    ),
    "FOOD_SAFETY": (
        "An toàn thực phẩm",
        "BYT BCT BNNMT",
        "Danh mục, cơ chế kiểm tra và trường hợp miễn",
        "HNBCT138.26 HNBCT139.26 ND15.18 QH55.10 ND46.26 NQ15.26 BYT15.24 QDBYT988 BYT27.26 BCT28.26 BNNMT22.26 BNNPTNT01.24 BYT08.25",
    ),
    "PLANT_QUARANTINE": (
        "Kiểm dịch thực vật",
        "BNNMT",
        "Vật thể, mục đích và phân tích nguy cơ",
        "BNNPTNT14.24 QH41.13 BNNPTNT01.24 BNNPTNT33.14 BNNMT07.26 BNNMT75.25 BNNMT28.26",
    ),
    "ANIMAL_QUARANTINE": (
        "Kiểm dịch động vật",
        "BNNMT",
        "Động vật trên cạn, thủy sản và sản phẩm",
        "BNNPTNT01.24 BNNMT01.26 QH79.15 BNNMT03.26 BNNMT52.26 BNNPTNT18.24",
    ),
    "CHEMICAL_MANAGEMENT": (
        "Quản lý hóa chất",
        "BCT BYT",
        "Định danh hóa học, nồng độ và mục đích",
        "HNBCT145.26 BCT37.26 BCT51.20 QDBCT3352 BCT78.26 BCT80.26 HNBCT143 HNBCT144.26 QH69.25 ND24.26 ND26.26 BYT16.24 BNNMT75.25 BNNMT28.26",
    ),
    "ENVIRONMENTAL_PROTECTION": (
        "Môi trường và tái chế",
        "BNNMT",
        "Phế liệu, quy chuẩn và trách nhiệm tái chế",
        "QDTTG13.23 ND08.22 ND05.25 ND110.26 QH72.20 BNNMT24.26 BTNMT43.24",
    ),
    "MEDICAL_DEVICE_MANAGEMENT": (
        "Thiết bị y tế",
        "BYT",
        "Mục đích y tế, phân loại và điều kiện lưu hành",
        "ND98.21 ND07.23 ND04.25 BYT19.24",
    ),
    "PHARMACEUTICAL_MANAGEMENT": ("Dược", "BYT", "Thuốc, nguyên liệu và đăng ký lưu hành", "ND163.25 BYT09.24"),
    "COSMETICS_MANAGEMENT": (
        "Mỹ phẩm",
        "BYT",
        "Công dụng, phân định thuốc và công bố mỹ phẩm",
        "BYT09.24 BYT06.11 BYT34.25",
    ),
    "TELECOMMUNICATIONS": (
        "Viễn thông và công nghệ số",
        "BKHCN",
        "Vô tuyến, sản phẩm công nghệ số, hàng đã qua sử dụng",
        "BKHCN36.26 BTTTT11.18 BKHCN63.26 BKHCN71.26 BKHCN26.25",
    ),
    "USED_MACHINERY": (
        "Máy móc đã qua sử dụng",
        "BKHCN",
        "Dây chuyền, tuổi máy, điều kiện và giám định",
        "BKHCN56.26 QDTTG18.19 QDTTG28.22 ND292.26",
    ),
    "ENERGY_EFFICIENCY": (
        "Hiệu suất và nhãn năng lượng",
        "BCT BXD",
        "Thiết bị thuộc danh mục và mốc bắt buộc",
        "ND30.26 BCT52.25 BXD81.26 BXD69.25",
    ),
    "ORIGIN_REQUIREMENTS": (
        "Xuất xứ hàng hóa",
        "BCT BTC",
        "Khai báo, chứng nhận, kiểm tra, ưu đãi",
        "ND206.25 BTC33.23 BTC124.26 BCT22.16 BCT19.20 ND31.18 ND126.22 BTC121.25",
    ),
    "TARIFF_POLICY": (
        "Biểu thuế và ưu đãi",
        "BTC",
        "Đối chiếu biểu gốc với từng lần sửa đổi và điều kiện",
        "ND206.25 ND26.23 ND144.24 ND73.25 ND72.26 NQ25.26 ND108.25 ND199.25 ND201.26 ND126.22 BCT48.26",
    ),
    "TRADE_REMEDIES": (
        "Phòng vệ thương mại",
        "BCT CPVTM",
        "Từng vụ, mô tả hàng, xuất xứ, nhà sản xuất và kỳ",
        "ND86.25 BCT26.25 QDBCT1959 QDBCT2948 QDBCT3334 BTC33.23",
    ),
    "TAX_APPLICABILITY": (
        "Đối tượng, chế độ thuế",
        "BTC",
        "Căn cứ áp dụng, không tính tiền thuế",
        "QH107.16 ND181.25 QH48.24 ND144.26 ND359.25 ND421.26 QH66.25 QH108.25 QH90.25 ND134.16 ND18.21 ND182.25 BTC86.26 ND174.25 QDTTG01.25 ND254.26 BTC91.26",
    ),
    "EXEMPTIONS": (
        "Miễn, giảm và ngoại lệ",
        "BTC",
        "Điều kiện hưởng, căn cứ và hồ sơ",
        "QH107.16 ND134.16 ND18.21 ND182.25 BTC86.26 ND313.25 ND119.26 BTC121.25 ND15.18",
    ),
    "DOCUMENT_REQUIREMENTS": (
        "Thành phần hồ sơ",
        "BTC HQ",
        "Nộp, xuất trình, lưu giữ hoặc phục vụ thủ tục riêng",
        "BTC38.15 BTC39.18 BTC121.25 BTC33.23 BTC86.26 BTC142.26 ND254.26 ND70.25 BTC91.26",
    ),
    "OTHER": ("Lĩnh vực khác", "UNASSIGNED", "Chưa phân nhóm, cần nhận diện cơ quan quản lý", ""),
}


def domains(n):
    return [k for k, v in DOM.items() if slug(n) in v[3].split()] or ["OTHER"]


def classify(t, fallback):
    for pat, k in TAGS:
        if pat.search(t):
            return k
    return fallback


TAGS = [
    (re.compile(s, re.I), k)
    for s, k in [
        ("kiểm dịch thực vật", "PLANT_QUARANTINE"),
        ("kiểm dịch động vật|kiểm dịch thủy sản", "ANIMAL_QUARANTINE"),
        ("an toàn thực phẩm", "FOOD_SAFETY"),
        ("xuất xứ hàng|chứng nhận xuất xứ", "ORIGIN_REQUIREMENTS"),
        ("miễn thuế", "EXEMPTIONS"),
        ("chống bán phá giá|phòng vệ thương mại", "TRADE_REMEDIES"),
        ("biểu thuế|thuế suất", "TARIFF_POLICY"),
        ("cấm nhập khẩu|cấm xuất khẩu", "PROHIBITED_GOODS"),
        ("giấy phép nhập khẩu", "IMPORT_LICENSE"),
        ("giấy phép xuất khẩu", "EXPORT_LICENSE"),
        ("hồ sơ hải quan", "DOCUMENT_REQUIREMENTS"),
        ("kiểm tra chất lượng", "QUALITY_INSPECTION"),
        ("chứng nhận hợp quy|công bố hợp quy", "TECHNICAL_CONFORMITY"),
        ("khai báo h[oó][aá] chất", "CHEMICAL_MANAGEMENT"),
    ]
]
