"""Evidence register. Unconfirmed terms deliberately stay unknown."""

from common import *

ref = read(META / "reference.json")
links = {
    "IP": "https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-160-2026-vbhn-lq-vpqh-470657/69077.htm",
    "GAZ": "https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2025/9/46004/58589-1-20251257-125802-2025-tt-vpcp.pdf#page=2",
    "WCO": "https://www.wcoomd.org/en/copyright.aspx",
    "ASEAN": "https://asean.org/disclaimer/",
    "BERNE": "https://www.wipo.int/wipolex/en/text/283698",
    "HUB": "https://huggingface.co/terms-of-service",
}
U = "Chưa xác minh"
L = "LICENSE_UNKNOWN"
P = "PERMISSION_REQUIRED"
R = "REDISTRIBUTION_RESTRICTED"
I = "INTERNAL_USE_ONLY"
C = "REDISTRIBUTION_CONFIRMED"
inventory = []
rights = []


def audit(k, subject, link, status, why, access=U, auto=U, process=U, sell=U, derive=U):
    rights.append(
        dict(
            ID=k,
            content=subject,
            access=access,
            automated_acquisition=auto,
            internal_use=process,
            redistribution=status,
            commercial=sell,
            derived_publication=derive,
            basis=why,
            evidence=link,
        )
    )


def register(
    k,
    title,
    org,
    url,
    kind,
    fmt,
    edition,
    scope,
    lang,
    status=L,
    why="Chỉ tra cứu. Chưa xác nhận điều khoản tái phân phối.",
    pub=None,
    start=None,
    access="Tra cứu thông tin, chưa thử tải loạt",
    api=U,
):
    files = [s for s in sources() if s["id"] == k or (k == "TT31" and s["id"].startswith("GAZ-"))]
    if files:
        access = "Tải trực tiếp, không đăng nhập"
    inventory.append(
        dict(
            ID=k,
            name=title,
            organization=org,
            official_url=url,
            direct_url=files[0]["url"]
            if len(files) == 1
            else "Xem Files"
            if files
            else url
            if ".pdf" in url
            else U,
            authority=kind,
            format=fmt,
            edition=edition,
            published=pub or U,
            applicable=start or U,
            coverage_and_reliability=scope,
            language=lang,
            update="Theo văn bản" if kind == "Văn bản" else U,
            API=api,
            authentication="Không yêu cầu khi tải" if files else U,
            rate_limit=U,
            terms=why,
            redistribution=status,
            commercial=U,
            access=access,
        )
    )
    audit(
        k,
        title,
        url,
        status,
        why,
        access,
        "Tải hữu hạn qua liên kết công khai. Không suy rộng sang thu thập tự động liên tục."
        if files
        else U,
        "Đối soát tại chỗ" if files else "Tham khảo",
    )


law = "Văn bản"
register(
    "TT31",
    "31/2022/TT-BTC • Phụ lục I và II",
    "Bộ Tài chính",
    ref["authority"],
    law,
    "DOC, PDF",
    "HS 2022 / AHTN 2022",
    "Chuẩn chính. 18 cặp số Công báo 523–558. Mã, cây, song ngữ, đơn vị, quy tắc.",
    "VI, EN",
    I,
    "Xem IP, GAZ, WCO, ASEAN. Giữ nội bộ trong khi làm rõ quyền quốc tế.",
    "2022-07-08",
    "2022-12-30",
)
register(
    "TT72",
    "72/2022/TT-BTC",
    "Bộ Tài chính",
    "https://vanban.chinhphu.vn/?docid=206962&pageid=27160",
    law,
    "PDF",
    "2022",
    "Nguồn chính cho thời gian ngưng hiệu lực.",
    "VI",
    I,
    "Chỉ dẫn chiếu ngày, không phát hành tệp ký số.",
    start="2022-12-01",
)
register(
    "MOF",
    "Thông báo ngưng hiệu lực",
    "Bộ Tài chính",
    "https://mof.gov.vn/phap-luat-tai-chinh/van-ban-moi/mofucm260556",
    "Giải thích",
    "HTML",
    "2022",
    "Xác nhận khoảng ngưng.",
    "VI",
)
register(
    "MOIT",
    "Lùi thời gian áp dụng",
    "Bộ Công Thương",
    "https://moit.gov.vn/tin-tuc/thi-truong-trong-nuoc/lui-thoi-gian-ap-dung-danh-muc-hang-hoa-xuat-nhap-khau-viet-nam-moi-den-29-12-2022.html",
    "Giải thích",
    "HTML",
    "2017, 2022",
    "Đối chiếu 65/2017 và 09/2019.",
    "VI",
)
register(
    "STAT",
    "Hồ sơ ATIGA 2022–2027",
    "Bộ Tài chính",
    ref["domestic_counts"],
    "Hồ sơ dự thảo",
    "PDF",
    "AHTN 2022",
    "Đối chứng thống kê, không dùng tạo mã.",
    "VI",
)
register(
    "STAT2",
    "Tờ trình trang 53",
    "Cổng Điện Biên",
    "https://qppl.dienbien.gov.vn/qlvb/vbpq.nsf/3d0f058120469ad34725726600365420/59D2BF87A3FC088C4725882E0038062D/%24file/01.%20TO%20TRINH%20CH%C3%8DNH%20PH%E1%BB%A6.pdf#page=53",
    "Tờ trình",
    "PDF",
    "AHTN 2022",
    "Số đếm 21, 97, 1.228, 4.084, 11.414.",
    "VI",
)
register(
    "HS",
    "Guidance on HS change proposals",
    "WCO",
    ref["international_counts"],
    "Chuẩn quốc tế",
    "PDF",
    "HS 2022",
    "Kiểm chứng 5.612 phạm vi HS6. Không áp thay mã Việt Nam.",
    "EN",
    P,
    links["WCO"],
)
register(
    "TPR",
    "WT/TPR/S/490",
    "WTO",
    "https://www.wto.org/english/news_e/news_docs/S490.pdf#page=71",
    "Thẩm tra",
    "PDF",
    "2026",
    "Kiểm tra 11.414 dòng năm 2026.",
    "EN",
)
register(
    "FUT",
    "Đề xuất danh mục mới",
    "Cổng Chính phủ",
    "https://chinhphu.vn/du-thao-vbqppl/du-thao-thong-tu-ban-hanh-danh-muc-hang-hoa-xuat-khau-nhap-khau-viet-nam-theo-phien-ban-danh-muc-7958",
    "Dự thảo",
    "HTML",
    "AHTN 2028",
    "Theo dõi, loại khỏi bản hiện tại.",
    "VI",
)
register(
    "REF26",
    "170/2026/TT-BTC",
    "Bộ Tài chính",
    "https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/12/170-btc.signed.pdf#page=45",
    law,
    "PDF",
    "2026",
    "Dẫn chiếu danh mục TT31, chỉ là bằng chứng hỗ trợ.",
    "VI",
)
register(
    "PROC",
    "85/2026/TT-BTC",
    "Bộ Tài chính",
    "https://congbao.chinhphu.vn/van-ban/thong-tu-so-85-2026-tt-btc-469982.htm",
    law,
    "HTML",
    "2026",
    "Văn bản thủ tục, không lấy làm danh mục thay thế.",
    "VI",
)
register(
    "RATE",
    "NĐ 26/2023 về biểu thuế",
    "Cổng Chính phủ",
    "https://xaydungchinhsach.chinhphu.vn/chinh-phu-ban-hanh-nghi-dinh-moi-ve-thue-xuat-khau-thue-nhap-khau-uu-dai-119230606180735229.htm",
    "Giải thích",
    "HTML",
    "2023",
    "Chương 98 thuộc biểu thuế riêng. Không thêm vào Phụ lục I.",
    "VI",
)
for k, org, url, v in [
    (
        "HG01",
        "VCCI / Trung tâm WTO",
        "https://trungtamwto.vn/chuyen-de/31581-bieu-thue-xuat-nhap-khau-viet-nam-nam-2026",
        "07/01",
    ),
    ("HG04", "Advantage", "https://advantage.vn/vi/bieu-thue-xuat-nhap-khau-2026/", "05/04"),
]:
    register(
        k,
        "Biểu thuế Hòn Gai " + v,
        org,
        url,
        "Tổng hợp",
        "XLSX",
        "2026 " + v,
        "BT2026. Đối chiếu dòng, nhóm, đơn vị. Hai bản cùng họ, không phải hai căn cứ độc lập.",
        "VI, EN",
        I,
        "Không tái phân phối workbook, chính sách hoặc trích nội dung sang bản chuẩn.",
    )
for k, title, org, url, fmt, edition, scope, lang in [
    (
        "CUSTOMS",
        "Bản sao TT31",
        "Hải quan Việt Nam",
        "https://files.customs.gov.vn/CustomsCMS/KIEN_GIANG/2022/12/1/2022_523%20%2B%20524_31-2022-TT-BTC..pdf#page=3",
        "PDF",
        "2022",
        "Đối chiếu một số Công báo.",
        "VI, EN",
    ),
    (
        "VNTR",
        "Hướng dẫn tra cứu",
        "Bộ Công Thương",
        "https://vntr.moit.gov.vn/vi/huong-dan-su-dung",
        "HTML",
        U,
        "Tra cứu thương mại, chưa xác nhận tệp toàn bộ.",
        "VI",
    ),
    (
        "VBPL",
        "CSDL văn bản",
        "Bộ Tư pháp",
        "https://vbpl.vn/",
        "HTML",
        U,
        "Không dùng làm nguồn tải.",
        "VI",
    ),
    (
        "ATR",
        "Tariff nomenclature",
        "ASEAN",
        "https://atr.asean.org/index.php/read/tariff-nomenclature/39",
        "HTML",
        "AHTN",
        "Tham chiếu khu vực. Kiểm tra riêng điều khoản chủ thể từng tệp.",
        "EN",
    ),
    (
        "GOV",
        "Dữ liệu quốc gia",
        "Cổng dữ liệu",
        "https://data.gov.vn/",
        "Cổng",
        U,
        "Chưa xác nhận bộ tương đương.",
        "VI",
    ),
    (
        "TRAINS",
        "TRAINS",
        "UNCTAD",
        "https://trainsonline.unctad.org/bulkDataDownload",
        "Bulk",
        U,
        "Dữ liệu thuế, không dùng dựng cây.",
        "EN",
    ),
    (
        "HF",
        "hsclassify-micro-dataset",
        "Mead0w1ark",
        "https://huggingface.co/datasets/Mead0w1ark/hsclassify-micro-dataset",
        "CSV",
        U,
        "Ví dụ học máy đa ngữ. Chưa kiểm chứng đủ dòng quốc gia.",
        "VI, EN, TH",
    ),
    (
        "DP",
        "harmonized-system",
        "DataHub contributors",
        "https://github.com/datasets/harmonized-system/blob/main/datapackage.json",
        "Data Package",
        "2022.0",
        "Chuẩn chung, không kiểm chứng phân tách Việt Nam.",
        "EN",
    ),
    (
        "GH",
        "hs-knowledge-api",
        "ozvietnam",
        "https://github.com/ozvietnam/hs-knowledge-api",
        "Code",
        U,
        "Mã ứng dụng. Tệp biểu thuế nhập riêng.",
        "VI",
    ),
    (
        "KAG",
        "Kaggle search",
        "Kaggle",
        "https://www.kaggle.com/datasets?search=HS%20code",
        "Cổng",
        U,
        "Chưa xác nhận bộ Việt Nam có căn cứ và quyền công bố.",
        "Đa ngữ",
    ),
    (
        "OTS",
        "Open Trade Statistics",
        "Zenodo / M. Vargas",
        "https://zenodo.org/records/13370487",
        "Repository",
        "HS 2012",
        "Luồng thương mại quy đổi. Khác phiên bản và đối tượng.",
        "EN",
    ),
]:
    register(
        k,
        title,
        org,
        url,
        "Tra cứu bổ sung",
        fmt,
        edition,
        scope,
        lang,
        L,
        "Nhãn PDDL do bên đăng công bố. Chưa xác nhận quyền của nội dung gốc."
        if k in ("DP", "HF")
        else "Không nhập liệu. Chưa xác minh quyền tái cấp phép.",
        access="Truy cập không ổn định, gặp 403"
        if k == "VBPL"
        else "Tham khảo chỉ mục hoặc trang. Chưa tải bộ dữ liệu.",
    )
for k, t, org, st, why in [
    (
        "IP",
        "160/2026/VBHN-VPQH • Điều 15",
        "VPQH",
        I,
        "Văn bản quy phạm và bản dịch chính thức, số liệu thuộc trường hợp loại trừ. Kiểm tra nguồn lồng ghép.",
    ),
    (
        "GAZ",
        "02/2025/TT-VPCP • Điều 2",
        "VPCP",
        I,
        "Có quy định về bản quyền Công báo. Không phân phối bản trình bày.",
    ),
    (
        "BERNE",
        "Convention • Article 2(4)",
        "WIPO",
        L,
        "Phạm vi bảo hộ văn bản chính thức phụ thuộc pháp luật quốc gia.",
    ),
    (
        "WCO",
        "Copyright",
        "WCO",
        P,
        "Xin phép tái bản khi thuộc phạm vi WCO. Kiểm tra điều kiện cơ sở dữ liệu.",
    ),
    (
        "ASEAN",
        "Disclaimer",
        "ASEAN",
        R,
        "Giới hạn phi thương mại trên website. Không tự áp sang pháp luật Việt Nam.",
    ),
    (
        "HUB",
        "Terms of Service",
        "Hugging Face",
        L,
        "Cần quyền cấp phép cho nền tảng. Không dùng làm nguồn hàng hóa.",
    ),
]:
    register(
        k,
        t,
        org,
        links[k],
        "Điều khoản",
        "HTML/PDF",
        U,
        why,
        "VI" if k in ("IP", "GAZ") else "EN",
        st,
        why,
    )
for k, t, link, status, why in [
    ("VI", "Cột Việt", links["IP"], I, "Văn bản trong nước, còn rủi ro về cấu trúc quốc tế."),
    (
        "EN",
        "Cột Anh",
        links["WCO"],
        P,
        "Bản song ngữ có sẵn nhưng cần kiểm tra quyền tái bản nền tảng quốc tế.",
    ),
    ("TREE", "Cây, đường dẫn, search_text", links["ASEAN"], I, "Kế thừa mô tả và cấu trúc."),
    (
        "NOTE",
        "Chú giải, GIR, SEN, Explanatory Notes",
        links["WCO"],
        P,
        "Chỉ lập chỉ mục khối trong nước. Không sao chép diễn giải quốc tế.",
    ),
    ("DB", "Cơ sở thương mại", links["WCO"], P, "Không sử dụng. Phải kiểm tra từng hợp đồng."),
    (
        "MT",
        "Bản dịch máy",
        links["IP"],
        L,
        "Không phát sinh. Dịch không tự giải quyết quyền nguồn.",
    ),
    (
        "CODE",
        "Script tự viết",
        "scripts/",
        L,
        "Chưa có quyết định cấp phép phần mềm. Rà riêng phụ thuộc, nhất là PyMuPDF trước khi phân phối.",
    ),
    (
        "META",
        "ID, URL công khai, ngày, vai trò và SHA-256 tự tính",
        links["IP"],
        C,
        "Thông tin thực tế và trường tự lập. Không sao chép nội dung, giao diện hay mô tả. Chưa cấp giấy phép mở cho gói.",
    ),
]:
    audit(
        k,
        t,
        link,
        status,
        why,
        "Trực tiếp" if k != "DB" else U,
        "Tạo tại chỗ" if k in ("CODE", "META", "TREE") else U,
        "Trong phạm vi dự án" if k not in ("MT", "DB") else "Không dùng",
        U,
        "Chỉ trường dữ kiện" if k == "META" else "Chờ xác nhận",
    )
