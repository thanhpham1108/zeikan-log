"""Curated, non-binding requirements. Keys and evidence must be updated together."""

from mapping.logic import *
from mapping.extract import AGRO_NAMES, QUOTAS
from normalization.dictionary import DOM
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Rule:
    code: str
    name: str
    domain: str
    direction: str
    family: str
    anchor: str
    action: str
    when: dict
    groups: list
    stage: str
    typ: str
    sources: list
    exceptions: list = field(default_factory=list)
    documents: list = field(default_factory=list)
    start: Optional[str] = None
    end: Optional[str] = None
    authority: Optional[str] = None

    def exempt(self, name, test, anchor):
        self.exceptions.append((name, test, anchor))
        return self

    def doc(
        self,
        code,
        name,
        anchor=None,
        *,
        role="CUSTOMS_SUBMISSION",
        level="DECLARATION",
        issuer="Theo cơ quan hoặc chủ thể được quy định tại căn cứ kèm theo",
        when=None,
        alt=None,
        electronic="Chưa xác nhận kênh điện tử",
        timing=None,
        validity="Kiểm tra hiệu lực và phạm vi tại thời điểm sử dụng. Chưa xác định thời hạn chung.",
    ):
        self.documents.append(
            dict(
                type_code=code,
                name_vi=name,
                anchor=anchor or self.anchor,
                requirement_role=role,
                document_scope=level,
                issuer_vi=issuer,
                condition=when,
                alternative_vi=alt,
                electronic_vi=electronic,
                timing_vi=timing or STAGES[self.stage],
                validity_vi=validity,
            )
        )
        return self


STAGES = {
    "CUSTOMS": "Khi làm thủ tục hải quan",
    "PRE_CLEARANCE": "Trước thông quan",
    "PRE_TRADE": "Trước khi thực hiện giao dịch",
    "PRE_SHIPMENT": "Trước khi vận chuyển",
    "SPECIALIZED": "Khi làm thủ tục chuyên ngành",
    "POST_CLEARANCE": "Sau thông quan",
    "RETENTION": "Trong thời gian phải lưu giữ hồ sơ",
    "MARKET": "Khi đưa sản phẩm ra thị trường",
    "PREFERENCE": "Khi yêu cầu hưởng ưu đãi",
    "TAX": "Khi khai và đối chiếu chế độ thuế",
    "MONITOR": "Khi rà soát chính sách",
    "PRODUCTION": "Trước khi thực hiện hoạt động sản xuất, gia công",
}


def rules():
    out = []

    def add(
        code,
        name,
        domain,
        direction,
        family,
        anchor,
        action,
        when=None,
        groups="",
        stage="CUSTOMS",
        typ="CHECK",
        sources="",
        start=None,
        end=None,
        authority=None,
    ):
        if not when:
            when = cond("within_legal_scope")
        tests = (
            [cond("trade_direction", direction)]
            if direction != "BOTH"
            else [IN("trade_direction", "IMPORT", "EXPORT")]
        )
        tests.append(when)
        if groups:
            tests.append(cond("matches_legal_description"))
        rule = Rule(
            code,
            name,
            domain,
            direction,
            family,
            anchor,
            action,
            AND(*tests),
            groups.split(),
            stage,
            typ,
            sources.split(),
            start=start,
            end=end,
            authority=authority,
        )
        out.append(rule)
        return rule

    def customs(code, name, dr, p, act, test, *refs):
        return add(
            code,
            name,
            "DOCUMENT_REQUIREMENTS",
            dr,
            "BTC121.25",
            "p" + str(p),
            act,
            test if test == cond("standard_customs_dossier") else AND(cond("standard_customs_dossier"), test),
            typ="DOCUMENT",
            sources="p49 p50 " + " ".join("p" + str(i) for i in refs),
        )

    for dr, prefix, offset in [("EXPORT", "ex", 0), ("IMPORT", "im", 10)]:
        word = "xuất khẩu" if dr == "EXPORT" else "nhập khẩu"
        customs(
            prefix + "_entry",
            "Tờ khai " + word,
            dr,
            52 + offset,
            "Chuẩn bị tờ khai cho nhánh hồ sơ "
            + word
            + " theo Điều 16. Kiểm tra thủ tục riêng trước khi áp dụng.",
            cond("standard_customs_dossier"),
        ).doc(
            "customs_declaration",
            "Tờ khai hải quan",
            issuer="Người khai hải quan",
            electronic="Theo chế độ khai điện tử hoặc trường hợp được khai giấy.",
        )
        r = customs(
            prefix + "_invoice",
            "Hóa đơn " + word,
            dr,
            53 + offset,
            "Dùng hóa đơn thương mại hoặc chứng từ tương đương nếu người mua phải thanh toán. Phân biệt việc lập hóa đơn và nghĩa vụ nộp.",
            cond("buyer_must_pay"),
            *([54] if offset == 0 else [64, 65, 66, 67]),
        )
        r.doc(
            "commercial_invoice",
            "Hóa đơn thương mại",
            level="INVOICE",
            issuer="Bên bán",
            alt="Chứng từ có giá trị tương đương. "
            + (
                "Xem thêm hóa đơn do người bán tại Việt Nam phát hành khi chỉ định nhận từ nước ngoài."
                if offset
                else "Kiểm tra điều kiện hóa đơn điện tử trước thời điểm khai."
            ),
        )
        if not offset:
            r.exempt(
                "Không nộp nếu hóa đơn thương mại điện tử hợp lệ theo căn cứ dẫn chiếu đã được cấp trước thời điểm khai.",
                AND(cond("qualifying_einvoice"), cond("invoice_before_filing")),
                "p54",
            )
        else:
            r.exempt(
                "Hàng nhập để thực hiện hợp đồng gia công cho thương nhân nước ngoài.",
                cond("inward_processing_foreign_principal"),
                "p66",
            ).exempt(
                "Không có hóa đơn và người mua không phải thanh toán.",
                AND(cond("invoice_absent"), cond("buyer_must_pay", False)),
                "p67",
            )
        customs(
            prefix + "_license",
            "Chứng từ cho phép " + word,
            dr,
            70 if offset else 55,
            "Xác định giấy phép hoặc văn bản cho phép tương ứng và cách cơ quan hải quan tiếp nhận dữ liệu.",
            cond("sector_permission_required"),
            467,
        ).doc(
            prefix + "_permit",
            "Giấy phép " + word,
            issuer="Cơ quan cấp phép có thẩm quyền",
            alt="Văn bản cho phép "
            + word
            + (" hoặc chứng từ phân giao hạn ngạch theo điểm d." if offset else "."),
            electronic="Tra cứu cơ chế tiếp nhận giấy phép qua hệ thống, tránh nộp lại khi đã đáp ứng quy định.",
        )
        customs(
            prefix + "_inspection",
            "Chứng từ kiểm tra chuyên ngành khi " + word,
            dr,
            71 if offset else 56,
            "Xác định chứng từ theo lĩnh vực và phương thức kiểm tra. Tách hồ sơ đăng ký kiểm tra với thông báo kết quả hoặc miễn kiểm tra.",
            cond("specialized_evidence_required"),
            473,
        ).doc(
            "specialized_result",
            "Chứng từ kiểm tra chuyên ngành",
            issuer="Cơ quan, tổ chức kiểm tra theo quy định chuyên ngành",
            level="SHIPMENT",
            alt="Thông báo miễn, thông báo kết quả hoặc chứng từ được phép thay thế theo quy định cụ thể.",
            electronic="Đối chiếu dữ liệu một cửa và dịch vụ công theo thủ tục tương ứng.",
        )
        customs(
            prefix + "_eligibility",
            "Điều kiện của chủ thể " + word,
            dr,
            72 if offset else 57,
            "Đối chiếu chứng từ chứng minh điều kiện theo pháp luật đầu tư khi chủ thể thuộc diện phải có.",
            cond("investment_eligibility_required"),
        ).doc("operator_eligibility", "Chứng từ chứng minh đủ điều kiện", level="BUSINESS_PARTY")
        customs(
            prefix + "_agency",
            "Hợp đồng ủy thác " + word,
            dr,
            76 if offset else 58,
            "Nộp hợp đồng nếu ủy thác và hàng thuộc diện phải có chứng từ giấy phép, kiểm tra hoặc đủ điều kiện tương ứng.",
            AND(
                cond("entrusted_trade"),
                OR(
                    cond("sector_permission_required"),
                    cond("specialized_evidence_required"),
                    cond("investment_eligibility_required"),
                ),
            ),
        ).doc(
            "entrustment", "Hợp đồng ủy thác", level="MULTIPLE_ITEMS", issuer="Các bên ủy thác và nhận ủy thác"
        )
        for code, label, pos, condfield, doccode, docname in [
            (
                "absent",
                "Thương nhân nước ngoài không có hiện diện",
                77 if offset else 59,
                "nonresident_exercising_right",
                "trading_rights",
                "Giấy chứng nhận đăng ký quyền xuất khẩu, quyền nhập khẩu",
            ),
            (
                "fdi",
                "Doanh nghiệp có vốn đầu tư nước ngoài",
                78 if offset else 60,
                "fdi_exercising_right",
                "investment_document",
                "Giấy chứng nhận đầu tư về hoạt động mua bán hàng hóa",
            ),
        ]:
            customs(
                prefix + "_" + code,
                label + " thực hiện quyền " + word,
                dr,
                pos,
                "Xác định tư cách, quyền "
                + word
                + " và lần đầu làm thủ tục tại cùng một cơ quan. Kiểm tra chỉ tiêu khai tham chiếu nếu đã nộp.",
                cond(condfield),
                79 if offset else 60,
            ).doc(
                doccode,
                docname,
                level="BUSINESS_PARTY",
                alt="Chứng từ tương đương nếu pháp luật cho phép." if code == "fdi" else None,
            ).exempt(
                "Đã nộp lần đầu tại cùng cơ quan hải quan, kiểm tra thay đổi và yêu cầu khai tham chiếu.",
                cond("already_submitted_same_office"),
                "p79" if offset else "p60",
            )
    shipping = customs(
        "im_transport",
        "Vận đơn hoặc chứng từ tương đương",
        "IMPORT",
        68,
        "Kiểm tra phương thức, tuyến và các thông tin tối thiểu của chứng từ vận tải.",
        IN("transport_mode", "SEA", "AIR", "RAIL", "INLAND_WATER", "MULTIMODAL"),
        69,
    )
    shipping.doc(
        "transport_document",
        "Vận đơn",
        level="SHIPMENT",
        issuer="Người vận chuyển hoặc chủ thể phát hành hợp lệ",
        alt="Chứng từ vận tải tương đương có đủ nội dung theo điểm c.",
    )
    shipping.exempt(
        "Qua cửa khẩu biên giới đường bộ, bưu chính, chuyển phát nhanh, mua bán khu phi thuế quan với nội địa hoặc hành lý người nhập cảnh.",
        IN("transport_context", "LAND_BORDER", "POST", "EXPRESS", "FREE_ZONE_DOMESTIC", "PASSENGER_BAGGAGE"),
        "p68",
    ).exempt(
        "Tàu dịch vụ không thương mại phục vụ thăm dò, khai thác dầu khí dùng bản khai hàng hóa.",
        cond("oil_service_vessel_case"),
        "p69",
    )
    customs(
        "im_manifest",
        "Bản khai hàng hóa thay vận đơn",
        "IMPORT",
        69,
        "Nộp bản khai hàng hóa cho nhánh dầu khí vận chuyển trên tàu dịch vụ không phải tàu thương mại.",
        cond("oil_service_vessel_case"),
    ).doc("cargo_manifest", "Bản khai hàng hóa", level="SHIPMENT", issuer="Chủ thể khai vận tải")
    customs(
        "im_value",
        "Tờ khai trị giá",
        "IMPORT",
        73,
        "Kiểm tra trường hợp phải khai trị giá và hình thức khai.",
        cond("valuation_declaration_required"),
    ).doc(
        "valuation_declaration",
        "Tờ khai trị giá",
        issuer="Người khai hải quan",
        electronic="Dữ liệu điện tử hoặc hai bản giấy theo trường hợp áp dụng.",
    )
    customs(
        "im_complex",
        "Danh mục máy liên hợp, tổ hợp hoặc máy tháo rời",
        "IMPORT",
        75,
        "Đối chiếu danh mục nhập khẩu kèm phiếu theo dõi trừ lùi theo nhánh phân loại.",
        OR(
            AND(
                cond("combined_machine"), OR(*[cond("hs_code", h, "PREFIX_MATCH") for h in ("84", "85", "90")])
            ),
            cond("unassembled_machine_classification"),
        ),
    ).doc("machinery_list", "Danh mục máy móc, thiết bị nhập khẩu", level="MULTIPLE_ITEMS").doc(
        "deduction_sheet", "Phiếu theo dõi trừ lùi", level="MULTIPLE_ITEMS"
    )
    origin = "ORIGIN_REQUIREMENTS"
    add(
        "origin_export",
        "Khai xuất xứ hàng xuất khẩu",
        origin,
        "EXPORT",
        "BTC33.23",
        "seg3.p46",
        "Khai xuất xứ hàng hóa theo quy định. Tách trường hợp có văn bản xác định trước khỏi nghĩa vụ nộp chứng nhận.",
        cond("export_origin_declaration_scope"),
        typ="DECLARE",
        sources="seg3.p47 seg3.p48 seg3.p51",
    )
    for suffix, label, loc, when, groups, more in [
        (
            "preference",
            "Yêu cầu thuế nhập khẩu ưu đãi đặc biệt",
            111,
            cond("claims_special_tariff"),
            "",
            "seg3.p126 seg3.p127 seg3.p128 seg3.p129 seg3.p130",
        ),
        (
            "sanctions",
            "Thông báo về hàng hóa chịu biện pháp cấm vận",
            112,
            cond("sanctions_origin_notice"),
            "",
            "seg3.p134",
        ),
        (
            "control",
            "Hàng thuộc Phụ lục V cần kiểm soát xuất xứ",
            113,
            cond("origin_control_list_match"),
            "origin_control",
            "seg3.p134 seg86.p8",
        ),
        (
            "notice",
            "Thông báo kiểm soát xuất xứ theo ngành",
            113,
            cond("sector_origin_notice"),
            "",
            "seg3.p134",
        ),
        (
            "remedy",
            "Phòng vệ, hạn ngạch thuế quan hoặc hạn chế số lượng",
            114,
            cond("current_origin_measure"),
            "",
            "seg3.p135 seg3.p136 seg3.p139",
        ),
    ]:
        act = "Xác định chứng từ xuất xứ theo đúng căn cứ. " + (
            {
                "preference": "Kiểm tra điều ước, hạn bổ sung, hiệu lực và cơ chế bảo lãnh nếu thiếu.",
                "remedy": "Đối chiếu quyết định đang áp dụng, bảo lãnh và điều kiện bổ sung trong 30 ngày.",
            }.get(suffix, "Cần chứng từ tại thời điểm làm thủ tục, xem khoản 2 Điều 12.")
        )
        r = add(
            "origin_" + suffix,
            label,
            origin,
            "IMPORT",
            "BTC33.23",
            "seg3.p" + str(loc),
            act,
            when,
            groups,
            typ="DOCUMENT",
            sources="seg3.p110 seg3.p115 seg3.p118 seg3.p119 seg3.p140 seg3.p141 BTC121.25:p74 " + more,
        )
        r.doc(
            "origin_proof",
            "Chứng từ chứng nhận xuất xứ hàng hóa",
            role="PREFERENCE" if suffix == "preference" else "CUSTOMS_SUBMISSION",
            level="MULTIPLE_ITEMS",
            issuer="Chủ thể có thẩm quyền theo điều ước và cơ chế chứng nhận",
            alt="Chứng nhận hoặc tự chứng nhận theo điều ước"
            + (
                " thành viên."
                if suffix == "preference"
                else ", hoặc chứng nhận không ưu đãi đủ điều kiện khoản 3 Điều 15."
            ),
            electronic="Xét kênh dữ liệu được công nhận. Nghĩa vụ khai thông tin có thể còn dù miễn nộp.",
        )
        r.exempt(
            "Điều ước áp dụng quy định được miễn nộp chứng từ.", cond("treaty_waives_submission"), "seg3.p115"
        )
        r.exempt(
            "Đã cấp qua hệ thống được công nhận và đủ điều kiện không phải nộp. Vẫn khai thông tin.",
            cond("recognized_origin_data_exchange"),
            "seg3.p140",
        )
    add(
        "origin_retain",
        "Lưu và xuất trình chứng từ xuất xứ",
        origin,
        "IMPORT",
        "BTC33.23",
        "seg3.p142",
        "Lưu bản gốc, bản chính và xuất trình khi cơ quan hải quan yêu cầu theo trường hợp quy định.",
        cond("origin_proof_used"),
        stage="RETENTION",
        typ="RETAIN",
        sources="seg3.p143",
    ).doc("origin_proof", "Chứng từ chứng nhận xuất xứ hàng hóa", role="RETENTION", level="MULTIPLE_ITEMS")
    tax = "EXEMPTIONS"
    for j, c, title, fieldname in [
        (475, "entrustment", "Hợp đồng ủy thác", "tax_entrustment"),
        (
            476,
            "tender",
            "Hợp đồng cung cấp hàng hóa theo văn bản trúng thầu hoặc chỉ định thầu",
            "tax_contractor",
        ),
        (477, "petroleum", "Hợp đồng liên quan đến hoạt động dầu khí", "tax_petroleum"),
        (478, "financial_lease", "Hợp đồng cho thuê tài chính", "tax_finance_lease"),
        (479, "transfer", "Chứng từ chuyển nhượng hàng miễn thuế", "tax_transfer"),
        (480, "paper_exemption", "Danh mục miễn thuế và phiếu theo dõi trừ lùi", "paper_exemption_list"),
        (482, "pm_exemption", "Quyết định miễn thuế của Thủ tướng", "pm_exemption_required"),
    ]:
        add(
            "tax_" + c,
            "Hồ sơ miễn thuế · " + title,
            tax,
            "IMPORT" if j in (477, 478) else "BOTH",
            "BTC86.26",
            "p" + str(j),
            "Kiểm tra điều kiện nhánh miễn thuế, nội dung chứng từ và cơ chế nộp theo điểm tương ứng tại khoản 2 Điều 28.",
            AND(cond("claims_tax_exemption"), cond(fieldname)),
            stage="TAX",
            typ="DOCUMENT",
            sources="p472 p473 p474",
        ).doc(c, title, role="EXEMPTION", level="MULTIPLE_ITEMS")

    add(
        "tax_vehicle_statement",
        "Tự khai phương tiện vận tải chuyên dùng",
        tax,
        "IMPORT",
        "BTC86.26",
        "p483",
        "Xác định đúng các điểm được dẫn của Điều 16 Luật thuế xuất khẩu, thuế nhập khẩu và trách nhiệm tự khai. Kiểm tra yêu cầu xác nhận khi có giao thoa văn bản.",
        AND(cond("claims_tax_exemption"), cond("special_transport_tax_case")),
        stage="TAX",
        typ="DECLARE",
        sources="p472 p474",
    )
    tariff = "TARIFF_POLICY"
    for g, code, ref, label, dr, tr, refs in [
        (
            "mfn",
            "ND26.23",
            "seg10.p37",
            "Biểu nhập khẩu ưu đãi, Phụ lục II Mục I",
            "IMPORT",
            cond("mfn_regime"),
            "seg10.p35 seg10.p38",
        ),
        (
            "export_base",
            "ND26.23",
            "seg10.p27",
            "Biểu thuế xuất khẩu gốc, Phụ lục I",
            "EXPORT",
            cond("export_tariff_row_match"),
            "seg10.p28 seg10.p32",
        ),
        (
            "chapter98",
            "ND26.23",
            "seg10.p39",
            "Điều kiện riêng của Chương 98",
            "IMPORT",
            cond("eligible_special_chapter98"),
            "13.seg1241.p1",
        ),
        (
            "vehicles",
            "ND26.23",
            "seg10.p24",
            "Xe ô tô chở người đã qua sử dụng",
            "IMPORT",
            AND(cond("new_or_used", "USED"), cond("used_car_tariff_scope")),
            "14.seg1504.p7 14.seg1504.p14",
        ),
        (
            "beyond_quota",
            "ND26.23",
            "seg10.p25",
            "Thuế ngoài hạn ngạch",
            "IMPORT",
            cond("outside_quota"),
            "14.seg1515.p6",
        ),
        (
            "export_144",
            "ND144.24",
            "seg2.p19",
            "Sửa biểu xuất khẩu năm 2024",
            "EXPORT",
            cond("export_tariff_row_match"),
            "seg3.p3",
        ),
        (
            "import_144",
            "ND144.24",
            "seg2.p19",
            "Sửa biểu nhập khẩu năm 2024",
            "IMPORT",
            cond("mfn_regime"),
            "seg2.p23 seg30.p1",
        ),
        (
            "export_199",
            "ND199.25",
            "seg2.p17",
            "Sửa biểu xuất khẩu tháng 7/2025",
            "EXPORT",
            cond("export_tariff_row_match"),
            "seg3.p4",
        ),
        (
            "import_199",
            "ND199.25",
            "seg2.p17",
            "Sửa biểu nhập khẩu tháng 7/2025",
            "IMPORT",
            cond("mfn_regime"),
            "seg20.p3",
        ),
        (
            "export_201",
            "ND201.26",
            "p18",
            "Sửa biểu xuất khẩu tháng 7/2026",
            "EXPORT",
            cond("export_tariff_row_match"),
            "p17 p19",
        ),
        (
            "export_108",
            "ND108.25",
            "p1.l44",
            "Xuất khẩu clanhke xi măng",
            "EXPORT",
            cond("export_tariff_row_match"),
            "p3.l27 p3.l31",
        ),
    ]:
        add(
            g,
            label,
            tariff,
            dr,
            code,
            ref,
            "Tra dòng và chú thích trong đúng kỳ. Kiểm tra văn bản sửa đổi, quy định riêng và mã nước trước khi xác định mức. Chỉ dẫn tới nguồn thuế suất.",
            tr,
            g,
            "TAX",
            "RATE_SOURCE",
            refs,
            authority="BTC",
        )
    atiga = AND(
        cond("preference_scheme", "ATIGA"),
        cond("atiga_origin_qualified"),
        cond("atiga_direct_consignment"),
        OR(
            IN("exporting_country", "BN", "KH", "ID", "LA", "MY", "MM", "PH", "SG", "TH"),
            cond("from_vietnam_non_tariff_zone"),
        ),
    )
    r = add(
        "atiga",
        "Điều kiện tra thuế ưu đãi đặc biệt ATIGA",
        tariff,
        "IMPORT",
        "ND126.22",
        "seg11.p30",
        "Xét đúng biểu từng năm, nơi nhập từ, quy tắc xuất xứ, vận chuyển trực tiếp và chứng từ. Nhánh từ khu phi thuế quan Việt Nam áp dụng Điều 5.",
        atiga,
        "atiga",
        "PREFERENCE",
        "RATE_SOURCE",
        "seg11.p20 seg11.p21 seg11.p27 seg11.p28 seg11.p29 seg11.p32 seg11.p33 seg11.p34 seg11.p35 seg11.p36 seg11.p37 seg11.p38 seg11.p39 seg11.p40 seg11.p41 seg11.p42 seg11.p43 seg11.p45 BTC33.23:seg3.p111",
        end="2028-01-01",
        authority="BTC",
    )
    r.doc(
        "atiga_proof",
        "Chứng từ xuất xứ ATIGA",
        "seg11.p43",
        role="PREFERENCE",
        level="MULTIPLE_ITEMS",
        issuer="Cơ quan cấp hoặc chủ thể được phép chứng nhận theo ATIGA",
        alt="C/O mẫu D hoặc chứng từ chứng nhận xuất xứ đáp ứng hiệp định và pháp luật hiện hành.",
        electronic="Đối chiếu e-Form D hoặc kênh được công nhận, không yêu cầu nộp trùng.",
    )
    r.exempt(
        "Dòng có dấu sao tại kỳ tương ứng không được hưởng thuế suất ATIGA.",
        cond("atiga_starred_for_year"),
        "seg11.p29",
    )
    add(
        "vat_exclusion",
        "Kiểm tra nhóm loại trừ giảm thuế GTGT",
        "TAX_APPLICABILITY",
        "IMPORT",
        "ND174.25",
        "seg2.p14",
        "Đối chiếu sản phẩm, phụ lục loại trừ và điều kiện áp dụng. Không quyết định mức thuế bằng mã HS.",
        cond("vat_reduction_scope"),
        "vat_exclusion",
        "TAX",
        "CHECK",
        "seg2.p15 seg2.p16 seg2.p17 seg2.p31",
        authority="BTC",
    )
    # Foreign trade controls. General entries have no manufactured links to all HS codes.
    for dr, prefix in [("IMPORT", "import"), ("EXPORT", "export")]:
        label = "nhập khẩu" if dr == "IMPORT" else "xuất khẩu"
        add(
            prefix + "_ban_list",
            "Hàng cấm " + label,
            "PROHIBITED_GOODS",
            dr,
            "ND292.26",
            "p52",
            "Đối chiếu danh mục theo cơ quan quản lý, mã và mô tả chi tiết, kiểm tra cơ chế cho phép đặc biệt.",
            cond("ministry_prohibition_confirmed"),
            prefix + "_ban_list",
            "PRE_TRADE",
            "PROHIBITION",
            "p50 p51 p53 p589 p593 p595",
        ).exempt("Đã được phép đúng phạm vi của trường hợp đặc biệt.", cond("special_ban_authorization"), "p53")
        add(
            prefix + "_permit_list",
            "Danh mục theo giấy phép " + label,
            dr + "_LICENSE",
            dr,
            "ND292.26",
            "p46",
            "Tra văn bản cấp bộ và điều kiện riêng cho từng loại hàng trong Phụ lục III.",
            cond("sector_permission_required"),
            prefix + "_permit_list",
            "PRE_TRADE",
            "LICENSE",
            "p84 p85 p608 p613 p615",
        ).doc(
            ("im" if dr == "IMPORT" else "ex") + "_permit",
            "Giấy phép " + label,
            role="SPECIALIZED_PROCEDURE",
            level="MULTIPLE_ITEMS",
            issuer="Theo cột cơ quan có thẩm quyền tại Phụ lục III",
        )
        add(
            prefix + "_cond_list",
            "Điều kiện " + label,
            "CONDITIONAL_TRADE",
            dr,
            "ND292.26",
            "p47",
            "Tra điều kiện chuyên ngành và trách nhiệm chủ thể tại Phụ lục III.",
            cond("sector_condition_scope"),
            prefix + "_cond_list",
            "PRE_TRADE",
            "CHECK",
            "p84 p85 p616 p617",
        )
    add(
        "special_ban_application",
        "Xin phép đặc biệt đối với hàng thuộc danh mục cấm",
        "CONDITIONAL_TRADE",
        "BOTH",
        "ND292.26",
        "p54",
        "Kiểm tra đối tượng, mục đích luật định, cơ quan có thẩm quyền và thành phần hồ sơ từng ngành trước khi xin phép.",
        cond("special_ban_application"),
        stage="PRE_TRADE",
        typ="APPLICATION",
        sources="p53 p55 p56 p57 p58",
    ).doc(
        "special_request",
        "Đơn đề nghị xuất khẩu, nhập khẩu hàng cấm",
        "p55",
        role="SPECIALIZED_PROCEDURE",
        alt="Mẫu số 01 Phụ lục VII hoặc mẫu chuyên ngành theo quy định.",
    ).doc(
        "use_plan", "Thuyết minh kế hoạch sử dụng và quy trình quản lý", "p56", role="SPECIALIZED_PROCEDURE"
    ).doc(
        "prior_license_report",
        "Báo cáo về giấy phép đã cấp",
        "p57",
        role="SPECIALIZED_PROCEDURE",
        when=cond("prior_license_reporting_case"),
    )
    add(
        "designated_import",
        "Chỉ định thương nhân nhập khẩu",
        "IMPORT_POLICY",
        "IMPORT",
        "ND292.26",
        "p81",
        "Xác định cơ quan chỉ định, chủ thể và hàng tại Phụ lục II.",
        cond("designated_trader_scope"),
        "designated_import",
        "PRE_TRADE",
        "CHECK",
        "p82 p600",
    )
    add(
        "cfs_list",
        "Thẩm quyền quản lý CFS",
        "DOCUMENT_REQUIREMENTS",
        "BOTH",
        "ND292.26",
        "p92",
        "Xác định cơ quan có thẩm quyền đối với giấy chứng nhận lưu hành tự do. Phải kiểm tra yêu cầu cụ thể tại văn bản chuyên ngành.",
        cond("cfs_sector_requirement"),
        "cfs_list",
        "SPECIALIZED",
        "CHECK",
        "p91 p94 p620 p574",
    ).doc(
        "cfs",
        "Giấy chứng nhận lưu hành tự do",
        role="CONDITIONAL",
        level="PRODUCT_REGISTRATION",
        validity="Đối chiếu hạn đã cấp và điều khoản chuyển tiếp tại khoản 3 Điều 64.",
    )
    add(
        "transit_ban",
        "Cấm kinh doanh tạm nhập tái xuất, chuyển khẩu theo danh mục",
        "PROHIBITED_GOODS",
        "BOTH",
        "ND292.26",
        "p136",
        "Kiểm tra loại giao dịch và mô tả từng dòng Phụ lục V, gồm tình trạng đã qua sử dụng khi dòng quy định. Hàng nhập kinh doanh thông thường không kích hoạt điều kiện này.",
        AND(
            IN("customs_procedure", "TEMP_IMPORT_REEXPORT_BUSINESS", "MERCHANTING"),
            OR(
                NOT(OR(cond("hs_code", "850710", "PREFIX_MATCH"), cond("hs_code", "850720", "PREFIX_MATCH"))),
                cond("new_or_used", "USED"),
            ),
        ),
        "transit_ban",
        "PRE_TRADE",
        "PROHIBITION",
        "p135 p137 p636 p641 p642 p643",
    ).exempt(
        "Chuyển khẩu vận chuyển thẳng từ nước xuất đến nước nhập, không qua cửa khẩu Việt Nam.",
        AND(cond("customs_procedure", "MERCHANTING"), cond("direct_no_vn_border")),
        "p137",
    )
    add(
        "uniform",
        "Gia công quân phục cho lực lượng vũ trang nước ngoài",
        "EXPORT_LICENSE",
        "EXPORT",
        "ND292.26",
        "p358",
        "Xác định sản phẩm quân phục và giấy phép của Ủy ban nhân dân cấp tỉnh.",
        cond("foreign_military_uniform_contract"),
        "uniform",
        "PRODUCTION",
        "LICENSE",
        "p359 p360 p361 p650",
    ).exempt(
        "Hàng dệt may trong danh mục nhưng không phải quân phục cho đối tượng nêu tại Điều 39.",
        cond("not_military_uniform"),
        "p360",
    ).doc(
        "uniform_permit",
        "Giấy phép gia công quân phục",
        issuer="Ủy ban nhân dân cấp tỉnh",
        role="SPECIALIZED_PROCEDURE",
        level="MULTIPLE_ITEMS",
    )
    for g, label in [("used_consumer", "Hàng tiêu dùng"), ("used_vehicle", "Phương tiện")]:
        add(
            g,
            label + " đã qua sử dụng thuộc diện cấm nhập",
            "PROHIBITED_GOODS",
            "IMPORT",
            "BCT48.26",
            "p32",
            "Đối chiếu mã theo độ sâu của danh mục và phạm vi cột lưu ý, kiểm tra cả phụ tùng, linh kiện đã dùng.",
            AND(cond("new_or_used", "USED"), cond("annex_notes_satisfied")),
            g,
            "PRE_TRADE",
            "PROHIBITION",
            "p33 p34 p192 p199 p200 p201 p202 p203 p204 ND292.26:p52",
            authority="BCT",
        ).exempt(
            "Trường hợp được cho phép đặc biệt đã được xác minh.",
            cond("special_ban_authorization"),
            "ND292.26:p53",
        )
    add(
        "used_parts",
        "Phụ tùng, linh kiện của hàng thuộc danh mục cấm",
        "PROHIBITED_GOODS",
        "IMPORT",
        "BCT48.26",
        "p203",
        "Xác định sản phẩm gốc và phân loại bộ phận theo thực tế nếu không có mã riêng trong danh mục.",
        AND(cond("new_or_used", "USED"), cond("part_of_banned_used_product")),
        stage="PRE_TRADE",
        typ="PROHIBITION",
        sources="p32 p192 ND292.26:p52",
    )
    add(
        "used_medical",
        "Chuyển tiếp danh mục thiết bị y tế đã qua sử dụng",
        "PROHIBITED_GOODS",
        "IMPORT",
        "BCT48.26",
        "p170",
        "Kiểm tra đúng thiết bị y tế trong danh mục cũ được tiếp tục áp dụng và thời hạn chuyển tiếp.",
        AND(cond("medical_device"), cond("new_or_used", "USED")),
        "used_medical",
        "PRE_TRADE",
        "TRANSITION",
        "BCT08.23:seg230.p2 BCT08.23:seg3.p11",
        end="2027-01-01",
    )
    add(
        "conflict_diamond",
        "Cấm xuất nhập khẩu kim cương thô xung đột",
        "PROHIBITED_GOODS",
        "BOTH",
        "BCT48.26",
        "p36",
        "Phụ lục II giới hạn ở kim cương thô xung đột. Xác minh định nghĩa tại khoản 3 Điều 3.",
        cond("conflict_diamond"),
        "conflict_diamond",
        "PRE_TRADE",
        "PROHIBITION",
        "p35 p246 p253 T5.R2",
    )
    kp = AND(cond("rough_diamond"), cond("conflict_diamond", False))
    add(
        "kp_member",
        "Giao dịch kim cương thô với thành viên Kimberley",
        "RESTRICTED_GOODS",
        "BOTH",
        "BCT48.26",
        "p83",
        "Kiểm tra đối tác thuộc danh sách thành viên tại thời điểm giao dịch.",
        kp,
        "rough_diamond",
        "PRE_TRADE",
        "CHECK",
        "p38 p84 p262",
    )
    add(
        "kp_pack",
        "Đóng gói và niêm phong lô kim cương thô",
        "CONDITIONAL_TRADE",
        "BOTH",
        "BCT48.26",
        "p88",
        "Đóng gói và niêm phong trước vận chuyển.",
        kp,
        "rough_diamond",
        "PRE_SHIPMENT",
        "PACKAGING",
        "p83 p262",
    )
    add(
        "kp_present",
        "Xuất trình chứng nhận KP nhập khẩu",
        "DOCUMENT_REQUIREMENTS",
        "IMPORT",
        "BCT48.26",
        "p87",
        "Xuất trình khi làm thủ tục hải quan và theo dõi bước xác nhận nhập sau thông quan.",
        kp,
        "rough_diamond",
        "CUSTOMS",
        "DOCUMENT",
        "p83 p86",
    ).doc(
        "kp_certificate",
        "Giấy chứng nhận KP",
        role="PRESENTATION",
        issuer="Cơ quan có thẩm quyền của thành viên xuất khẩu",
        level="SHIPMENT",
    )
    add(
        "kp_confirmation",
        "Xác nhận nhập khẩu kim cương thô",
        "CONDITIONAL_TRADE",
        "IMPORT",
        "BCT48.26",
        "p96",
        "Nộp một bộ hồ sơ trong 05 ngày làm việc kể từ ngày thông quan.",
        kp,
        "rough_diamond",
        "POST_CLEARANCE",
        "APPLICATION",
        "p90 p91 p92 p93 p94",
    ).doc(
        "kp_import_form",
        "Bản kê khai trực tuyến đề nghị xác nhận",
        "p92",
        role="SPECIALIZED_PROCEDURE",
        level="SHIPMENT",
        electronic="Trực tuyến",
    ).doc(
        "kp_certificate",
        "Giấy chứng nhận KP",
        "p93",
        role="SPECIALIZED_PROCEDURE",
        level="SHIPMENT",
        issuer="Cơ quan có thẩm quyền nước xuất khẩu",
        electronic="01 bản gốc",
    ).doc(
        "customs_declaration",
        "Tờ khai hải quan",
        "p94",
        role="SPECIALIZED_PROCEDURE",
        electronic="01 bản điện tử đã thông quan",
    )
    add(
        "kp_issue",
        "Xin cấp Giấy chứng nhận KP cho lô xuất",
        "EXPORT_LICENSE",
        "EXPORT",
        "BCT48.26",
        "p85",
        "Đề nghị cơ quan cấp phép cấp tỉnh cấp chứng nhận trước khi xuất khẩu.",
        kp,
        "rough_diamond",
        "PRE_TRADE",
        "LICENSE",
        "p83 p99 p100 p101 p102 p103 p104 p112",
    ).doc(
        "kp_certificate",
        "Giấy chứng nhận KP",
        role="CONDITIONAL",
        level="SHIPMENT",
        issuer="Ủy ban nhân dân cấp tỉnh",
        validity="02 tháng kể từ ngày cấp theo khoản 3 Điều 15.",
    ).doc(
        "kp_export_form",
        "Bản kê khai thông tin theo Phụ lục VIII",
        "p101",
        role="SPECIALIZED_PROCEDURE",
        level="SHIPMENT",
        electronic="Trực tuyến",
    ).doc(
        "commercial_invoice",
        "Hóa đơn thương mại",
        "p102",
        role="SPECIALIZED_PROCEDURE",
        level="INVOICE",
        issuer="Bên bán",
        electronic="01 bản sao điện tử",
    ).doc(
        "packing_list",
        "Phiếu đóng gói",
        "p103",
        role="SPECIALIZED_PROCEDURE",
        level="SHIPMENT",
        electronic="01 bản sao điện tử",
    ).doc(
        "processing_contract",
        "Hợp đồng và định mức gia công đã đăng ký",
        "p104",
        role="SPECIALIZED_PROCEDURE",
        level="MULTIPLE_ITEMS",
        when=cond("registered_processing_contract"),
        electronic="01 bản sao điện tử",
    )
    for i, q in enumerate(QUOTAS):
        a = "p" + str(289 + i + (1 if i == 12 else 0))
        add(
            "quota_" + q,
            "Hạn ngạch thuế quan theo " + q.upper(),
            "RESTRICTED_GOODS",
            "IMPORT",
            "BCT48.26",
            "p43",
            "Đối chiếu cam kết, đối tượng được phân giao, lượng, giấy tờ và ghi chú từng dòng. Không đồng nhất với cấm nhập khẩu.",
            AND(cond("quota_scheme", q.upper()), cond("annex_notes_satisfied")),
            "quota_" + q,
            "PRE_TRADE",
            "QUOTA",
            "p42 p44 p48 p279 p285 p286 p287 " + a + (" p301" if i == 11 else " p303" if i == 12 else ""),
            end="2031-01-01" if i == 11 else "2027-01-01" if i == 12 else None,
        )

    add(
        "import_73",
        "Sửa biểu nhập khẩu tháng 3/2025",
        tariff,
        "IMPORT",
        "ND73.25",
        "seg2.p19",
        "Tra dòng sửa đổi tại Phụ lục và kiểm tra các lần điều chỉnh sau.",
        cond("mfn_regime"),
        "import_73",
        "TAX",
        "RATE_SOURCE",
        "seg2.p31",
        authority="BTC",
    )
    # Chemicals are keyed by substance and mixture, not inferred from a tariff alone.
    ch = "CHEMICAL_MANAGEMENT"
    r = add(
        "chemical_declaration",
        "Khai báo hóa chất nhập khẩu",
        ch,
        "IMPORT",
        "ND26.26",
        "p107",
        "Xác định hóa chất, chương hàng, lượng và quy định miễn. Khai trên Cổng thông tin một cửa quốc gia trước thông quan.",
        cond("is_chemical"),
        "chemical_declaration",
        "PRE_CLEARANCE",
        "DECLARE",
        "p108 p109 p110 p111 p112 p116 p121 p122 p123 p124 p125 p126 ND24.26:p18",
        authority="BCT",
    )
    r.doc(
        "chemical_form",
        "Thông tin khai báo hóa chất nhập khẩu",
        "p109",
        role="SPECIALIZED_PROCEDURE",
        issuer="Tổ chức, cá nhân nhập khẩu",
        electronic="Cổng thông tin một cửa quốc gia",
    )
    r.doc(
        "commercial_invoice",
        "Hóa đơn thương mại",
        "p110",
        role="SPECIALIZED_PROCEDURE",
        level="INVOICE",
        issuer="Bên bán",
        alt="Giấy báo hàng về cảng cho hàng phi thương mại không có hóa đơn theo điểm d.",
        validity="Bản gốc và bản dịch tiếng Việt có xác thực của tổ chức nếu phát hành bằng tiếng nước ngoài.",
    )
    r.doc("safety_sheet", "Phiếu an toàn hóa chất", "p111", role="SPECIALIZED_PROCEDURE", level="ITEM")
    r.exempt(
        "Hóa chất cần kiểm soát đặc biệt đã được cấp phép nhập khẩu.",
        cond("special_chemical_permit_granted"),
        "p122",
    )
    r.exempt("Hóa chất cấm đã được cấp phép nhập khẩu.", cond("banned_chemical_permit_granted"), "p123")
    r.exempt(
        "Nhập dưới 10 kg hóa chất thuộc khoản 1. Chuẩn hóa khối lượng theo kg trước khi xét.",
        cond("chemical_mass_kg", 10, "LESS_THAN"),
        "p124",
    )
    r.exempt(
        "Dưới 01 kg hóa chất mới để thử nghiệm, đánh giá đặc tính hóa lý.",
        AND(cond("chemical_mass_kg", 1, "LESS_THAN"), cond("new_chemical_test")),
        "p125",
    )
    r.exempt(
        "Hỗn hợp nằm ngoài Chương 28, 29 nhưng chứa hóa chất thuộc hai chương.",
        cond("mixture_outside_28_29"),
        "p126",
    )
    sc = add(
        "chemical_permit",
        "Giấy phép xuất nhập khẩu hóa chất cần kiểm soát đặc biệt",
        ch,
        "BOTH",
        "ND26.26",
        "p277",
        "Đối chiếu tên hóa chất và mã CAS theo danh mục, nhóm kiểm soát và nồng độ khối lượng. Kiểm tra các điều kiện riêng của hoạt động.",
        AND(cond("special_control_chemical"), IN("chemical_group", "1", "2")),
        stage="PRE_CLEARANCE",
        typ="LICENSE",
        sources="p275 p278 p279 p280 p281 p282 p283 p284 p285 p286 p458 p462 p463 p464 p465 p466 p467 p468 ND24.26:p48",
        authority="BCT",
    )
    sc.doc(
        "chemical_permit",
        "Giấy phép xuất khẩu, nhập khẩu hóa chất cần kiểm soát đặc biệt",
        issuer="Bộ Công Thương",
        level="MULTIPLE_ITEMS",
        role="CONDITIONAL",
    )
    sc.doc(
        "chemical_application", "Văn bản đề nghị cấp giấy phép hóa chất", "p281", role="SPECIALIZED_PROCEDURE"
    ).doc(
        "commercial_invoice",
        "Hóa đơn thương mại",
        "p282",
        issuer="Bên bán",
        level="INVOICE",
        role="SPECIALIZED_PROCEDURE",
        validity="Kiểm tra bản gốc và bản dịch tiếng Việt có xác thực nếu lập bằng tiếng nước ngoài.",
    ).doc("safety_sheet", "Phiếu an toàn hóa chất", "p283", role="SPECIALIZED_PROCEDURE", level="ITEM")
    sc.doc(
        "movement_report",
        "Báo cáo tình hình xuất nhập khẩu, mua bán, sử dụng và tồn trữ",
        "p284",
        role="SPECIALIZED_PROCEDURE",
        level="BUSINESS_PARTY",
        when=cond("chemical_report_case"),
    )
    sc.doc(
        "producer_permit",
        "Giấy phép sản xuất hóa chất cần kiểm soát đặc biệt",
        "p285",
        role="SPECIALIZED_PROCEDURE",
        level="BUSINESS_PARTY",
        when=cond("chemical_producer_case"),
    ).doc(
        "dealer_permit",
        "Giấy phép kinh doanh hóa chất cần kiểm soát đặc biệt",
        "p286",
        role="SPECIALIZED_PROCEDURE",
        level="BUSINESS_PARTY",
        when=cond("chemical_dealer_case"),
    )
    sc.exempt(
        "Trong hỗn hợp, nồng độ nhóm 1 dưới 1% hoặc nhóm 2 dưới 5% tính theo khối lượng.",
        AND(
            cond("is_mixture"),
            OR(
                AND(cond("chemical_group", "1"), cond("mass_percent", 1, "LESS_THAN")),
                AND(cond("chemical_group", "2"), cond("mass_percent", 5, "LESS_THAN")),
            ),
        ),
        "p458",
    )
    sc.exempt(
        "Hóa chất chứa trong nhóm sản phẩm khoản 6 Điều 21. Xác minh dạng hàng và công dụng.",
        cond("article21_6_product"),
        "p462",
    )
    add(
        "biocide_list",
        "Chế phẩm diệt côn trùng, diệt khuẩn gia dụng và y tế",
        ch,
        "BOTH",
        "BYT16.24",
        "p1.ocr39",
        "Đối chiếu công dụng, thành phần và mô tả chế phẩm, phân biệt với thuốc bảo vệ thực vật.",
        cond("household_or_medical_biocide"),
        "biocide_list",
        "PRE_TRADE",
        "LIST_CHECK",
        "p1.ocr33 p1.ocr47",
    )
    # Quality controls. Entries representing group membership are not generic submission requirements.
    for g, f, anc, more, label in [
        ("mst_high", "BKHCN36.26", "p22", "p23 p24 p25 p32 p33 p34 p48", "Khoa học và Công nghệ · rủi ro cao"),
        (
            "mst_medium",
            "BKHCN36.26",
            "p28",
            "p29 p30 p31 p32 p33 p34 p48",
            "Khoa học và Công nghệ · rủi ro trung bình",
        ),
        (
            "mae_medium",
            "BNNMT27.26",
            "p28",
            "p29 p33 p41 p42 p43",
            "Nông nghiệp và Môi trường · rủi ro trung bình",
        ),
        ("mae_high", "BNNMT27.26", "p31", "p32 p33 p41 p42 p43", "Nông nghiệp và Môi trường · rủi ro cao"),
        (
            "mae_high_vet",
            "BNNMT44.26",
            "p32",
            "BNNMT27.26:p32 BNNMT27.26:p41 p38",
            "Thuốc thú y và vắc xin bổ sung nhóm rủi ro cao",
        ),
        ("transport_high", "BXD49.26", "p23", "p22 p24 p25", "Xây dựng · rủi ro cao"),
        ("transport_medium", "BXD49.26", "p27", "p26 p28", "Xây dựng · rủi ro trung bình"),
        ("moit_quality", "BCT33.26", "p20", "p19 p21 p22 p23 p32", "Công Thương · hai mức rủi ro"),
    ]:
        add(
            g,
            label,
            "QUALITY_INSPECTION",
            "IMPORT",
            f,
            anc,
            "Kiểm tra mô tả kỹ thuật, mức rủi ro và biện pháp quản lý trên đúng dòng. Kiểm tra QCVN thay thế, miễn giảm và chuyển tiếp trước khi lập hồ sơ.",
            AND(cond("technical_scope_confirmed"), cond("current_qcvn_confirmed")),
            {
                "mst_high": "mst_high ict_high wifi_24 wifi_5",
                "mst_medium": "mst_medium ict_medium ict_lithium",
            }.get(g, g),
            "SPECIALIZED",
            "LIST_CHECK",
            more,
        )
    add(
        "ict_scope",
        "Sản phẩm công nghệ thông tin và viễn thông theo hai mức rủi ro",
        "TELECOMMUNICATIONS",
        "IMPORT",
        "BKHCN36.26",
        "p33",
        "Xem mục II của đúng phụ lục. So khớp toàn bộ mô tả, chức năng tích hợp và ghi chú với từng quy chuẩn. Cùng mã có thể dẫn đến nhiều dòng cần kiểm tra.",
        AND(cond("ict_product"), cond("technical_scope_confirmed")),
        "ict_high ict_medium ict_lithium wifi_24 wifi_5",
        "SPECIALIZED",
        "LIST_CHECK",
        "p22 p23 p28 p29 p32 p34 T3.R52 T4.R105 p84 p85 p95 p96 p97",
    )
    add(
        "ict_integrated",
        "Thiết bị công nghệ thông tin tích hợp thành phần rủi ro cao",
        "TELECOMMUNICATIONS",
        "IMPORT",
        "BKHCN36.26",
        "p95",
        "Kiểm tra nhánh quản lý theo mức trung bình khi thỏa điều kiện tích hợp của ghi chú (12). Vẫn phải rà quy chuẩn của cả hàng chính và chức năng tích hợp.",
        AND(cond("ict_product"), cond("integrates_high_risk_ict_component")),
        "ict_medium ict_lithium",
        "SPECIALIZED",
        "INTEGRATED_PRODUCT",
        "T3.R52 T4.R105 p28 p29 p34 p96",
    )
    li = add(
        "ict_lithium_phone",
        "Pin lithium rời cho điện thoại di động trong danh mục rủi ro trung bình",
        "TELECOMMUNICATIONS",
        "IMPORT",
        "BKHCN36.26",
        "T4.R191",
        "Đối chiếu cột mô tả với tiêu đề, thiết bị sử dụng và ghi chú (5). Rà yêu cầu an toàn tại Điều 2.6 QCVN 101:2020/BTTTT. Xét công bố trước lưu thông, không suy ra bộ nộp hải quan.",
        AND(cond("detachable_phone_battery"), cond("placed_on_vn_market")),
        "ict_lithium",
        "MARKET",
        "CONFORMITY",
        "p28 p29 p30 p32 p33 p34 p47 p88 p97 T4.R105 T4.R190 T4.R192 BKHCN14.26:p127 BKHCN14.26:p132 BKHCN14.26:p133 BKHCN14.26:p134 BKHCN14.26:p135 BKHCN14.26:p136",
    )
    li.exempt(
        "Pin sạc dự phòng dùng để nạp điện cho thiết bị theo cột mô tả.", cond("external_power_bank"), "T4.R191"
    )
    li.doc(
        "ict_conformity_declaration",
        "Bản đăng ký công bố hợp quy cho thiết bị công nghệ thông tin và viễn thông",
        "BKHCN14.26:p129",
        role="SPECIALIZED_PROCEDURE",
        level="PRODUCT_REGISTRATION",
        issuer="Tổ chức hoặc cá nhân chịu trách nhiệm công bố",
        electronic="Xem khoản 2 Điều 13 Thông tư 14/2026/TT-BKHCN.",
        alt="Xác định phương thức chứng nhận hoặc tự đánh giá và tài liệu đi kèm theo từng quy chuẩn.",
        timing="Trước khi lưu thông trên thị trường.",
    )
    for group, band, anchor in [("wifi_24", "2,4 GHz", "T3.R87"), ("wifi_5", "5 GHz", "T3.R90")]:
        test = (
            AND(
                cond("wifi_transceiver"),
                cond("wifi_24_band_confirmed"),
                cond("wifi_24_eirp_mw", [60, 200], "BETWEEN"),
            )
            if group == "wifi_24"
            else AND(
                cond("wifi_transceiver"), cond("wifi_5_band_confirmed"), cond("wifi_5_eirp_mw", 60, "AT_LEAST")
            )
        )
        radio = add(
            group + "_power",
            "Thiết bị thu phát Wi-Fi " + band + " theo công suất EIRP",
            "TELECOMMUNICATIONS",
            "IMPORT",
            "BKHCN36.26",
            anchor,
            "Kiểm tra đúng dải tần và EIRP từng băng. Phân biệt chứng nhận, công bố và kiểm tra chất lượng. Xem riêng ghi chú (1), (2), (12), (13). Việc tạm ngưng yêu cầu thử trong điều kiện khắc nghiệt đối với hàng tích hợp không miễn toàn bộ nghĩa vụ.",
            test,
            group,
            "SPECIALIZED",
            "TECHNICAL_CHECK",
            "T3.R52 p22 p23 p24 p32 p33 p34 p47 p84 p85 p89 p95 p96 p97 BKHCN14.26:p127 BKHCN14.26:p129 BKHCN14.26:p130 BKHCN14.26:p132 BKHCN14.26:p133 BKHCN14.26:p134 BKHCN14.26:p135 BKHCN14.26:p136 BKHCN14.26:p178",
        )
        radio.exempt(
            "Thiết bị thông tin phòng nổ theo ghi chú (2).", cond("explosion_protected_communications"), "p85"
        )
        radio.doc(
            "ict_conformity_declaration",
            "Bản đăng ký công bố hợp quy cho thiết bị công nghệ thông tin và viễn thông",
            "BKHCN14.26:p129",
            role="SPECIALIZED_PROCEDURE",
            level="PRODUCT_REGISTRATION",
            issuer="Tổ chức hoặc cá nhân chịu trách nhiệm công bố",
            electronic="Qua Cơ sở dữ liệu quốc gia về tiêu chuẩn, đo lường, chất lượng. Xem quy định khi hạ tầng chưa đáp ứng.",
            alt="Mẫu Phụ lục IV. Rà phương thức đánh giá từng quy chuẩn và quy định sản phẩm tích hợp.",
        )
        radio.doc(
            "conformity",
            "Giấy chứng nhận hợp quy",
            "BKHCN14.26:p134",
            when=cond("ict_certificate_route"),
            role="SPECIALIZED_PROCEDURE",
            level="PRODUCT_REGISTRATION",
            issuer="Tổ chức chứng nhận hợp quy",
            electronic="Bản điện tử, đúng quy chuẩn áp dụng.",
            alt="Xét từng quy chuẩn. Chứng nhận và tự đánh giá là các nhánh có điều kiện riêng.",
        )
        radio.doc(
            "ict_self_assessment",
            "Báo cáo tự đánh giá hợp quy và kết quả thử nghiệm tương ứng",
            "BKHCN14.26:p135",
            when=cond("ict_self_assessment_allowed"),
            role="SPECIALIZED_PROCEDURE",
            level="PRODUCT_REGISTRATION",
            issuer="Chủ thể tự đánh giá và tổ chức thử nghiệm đủ điều kiện",
            alt="Mẫu Phụ lục V. Phải có căn cứ cho phép nhánh tự đánh giá theo đúng quy chuẩn.",
        )
    add(
        "telecom",
        "Phạm vi quản lý thiết bị viễn thông và vô tuyến",
        "TELECOMMUNICATIONS",
        "IMPORT",
        "BKHCN36.26",
        "p32",
        "Phân định loại thiết bị, chức năng, băng tần, công suất và quy chuẩn ghi tại đúng dòng. Chỉ đưa dòng phù hợp mô tả vào kiểm tra.",
        AND(cond("radio_or_telecom_equipment"), cond("technical_scope_confirmed")),
        stage="SPECIALIZED",
        typ="CHECK",
        sources="p22 p28 p33 p34",
    )
    add(
        "mae_vet_amend",
        "Yêu cầu sửa đổi đối với nhóm thuốc thú y",
        "TECHNICAL_CONFORMITY",
        "IMPORT",
        "BNNMT44.26",
        "p14",
        "Đọc lại cột yêu cầu quản lý tại các mục 4.1 đến 4.4. Kiểm tra loại sản phẩm và giá trị của giấy chứng nhận lưu hành.",
        cond("veterinary_group_4_changed"),
        stage="SPECIALIZED",
        typ="AMENDMENT",
        sources="p16 p17 p18 p19 p20 p21 p24 p29 BNNMT27.26:p28",
    ).exempt(
        "Thuốc thú y dược phẩm thuộc đúng nhóm được miễn và có giấy chứng nhận lưu hành còn hiệu lực, áp riêng nội dung được miễn.",
        cond("vet_certificate_exemption_scope"),
        "p20",
    )
    quality = add(
        "quality_dossier",
        "Đăng ký kiểm tra hàng rủi ro cao đã có chứng nhận hợp quy",
        "TECHNICAL_CONFORMITY",
        "IMPORT",
        "ND37.26",
        "p940",
        "Đăng ký kiểm tra theo nhánh hàng nhập đã có chứng nhận, sau khi đối chiếu chế độ chuyên ngành và trường hợp miễn, giảm.",
        AND(cond("high_risk_quality_procedure"), cond("conformity_certificate_held")),
        stage="SPECIALIZED",
        typ="APPLICATION",
        sources="p938 p939 p941 p942 p943 p944 p945 p997",
        authority="BKHCN",
    )
    quality.doc(
        "quality_registration",
        "Đăng ký kiểm tra chất lượng theo Mẫu số 1 Phụ lục VII",
        "p941",
        role="SPECIALIZED_PROCEDURE",
        level="SHIPMENT",
        issuer="Tổ chức, cá nhân nhập khẩu",
    )
    quality.doc(
        "conformity",
        "Giấy chứng nhận hợp quy",
        "p942",
        role="SPECIALIZED_PROCEDURE",
        issuer="Tổ chức đánh giá sự phù hợp được chỉ định",
        level="PRODUCT_REGISTRATION",
    ).doc(
        "product_photo",
        "Ảnh hoặc bản mô tả đặc tính và nội dung nhãn",
        "p943",
        role="SPECIALIZED_PROCEDURE",
        level="ITEM",
        when=cond("labelling_required"),
    ).doc(
        "supplementary_label",
        "Mẫu nhãn phụ",
        "p944",
        role="SPECIALIZED_PROCEDURE",
        level="ITEM",
        when=AND(cond("labelling_required"), cond("main_label_incomplete")),
    )
    quality.exempt(
        "Chỉ loại trừ khi có căn cứ miễn kiểm tra theo Điều 86, không đồng nhất miễn và giảm.",
        cond("quality_inspection_waived"),
        "p997",
    )
    add(
        "health_medium",
        "Thực phẩm, dụng cụ và vật liệu tiếp xúc trực tiếp ở mức rủi ro trung bình",
        "QUALITY_INSPECTION",
        "IMPORT",
        "BYT27.26",
        "p14",
        "Đối chiếu nhóm sản phẩm và quy chuẩn, kiểm tra riêng căn cứ an toàn thực phẩm.",
        cond("moh_medium_risk_list"),
        stage="SPECIALIZED",
        typ="LIST_CHECK",
        sources="p16 T3.R1",
    )
    add(
        "border_office",
        "Hàng làm thủ tục tại cửa khẩu nhập",
        "IMPORT_POLICY",
        "IMPORT",
        "QDTTG31.26",
        "p1.ocr44",
        "Xác định dòng hàng, tuyến cửa khẩu, ngoại lệ và quy định riêng theo dự án trước khi xác định nơi làm thủ tục.",
        cond("entry_location_rule_in_scope"),
        "border_office",
        "PRE_TRADE",
        "CHECK",
        "p3.ocr13 p3.ocr34",
    )
    add(
        "it_old",
        "Danh mục công nghệ thông tin đã dùng trước năm 2027",
        "PROHIBITED_GOODS",
        "IMPORT",
        "BTTTT11.18",
        "seg3.p17",
        "Kiểm tra ngoại lệ, mã theo kỳ gốc và thủ tục xin phép. Chặn suy diễn tương đương mã qua các phiên bản.",
        AND(cond("new_or_used", "USED"), cond("legacy_nomenclature_reviewed")),
        "it_old",
        "PRE_TRADE",
        "PROHIBITION",
        "seg3.p22 seg3.p23 seg3.p24 BKHCN63.26:p30",
    )
    add(
        "digital_future",
        "Danh mục sản phẩm công nghệ số từ 2027",
        "PROHIBITED_GOODS",
        "IMPORT",
        "BKHCN63.26",
        "p21",
        "Kiểm tra độ sâu mã, thiết bị đã dùng, hàng tân trang, linh kiện và cột ghi chú.",
        AND(IN("new_or_used", "USED", "REFURBISHED"), cond("annex_notes_satisfied")),
        "digital_future",
        "PRE_TRADE",
        "PROHIBITION",
        "p22 p23 p24 p25 p26 p27 p29 p30 p31",
    ).exempt(
        "Đáp ứng đầy đủ tiêu chí và mục đích dự án thuộc điểm e.", cond("digital_project_exemption"), "p27"
    ).exempt(
        "Giấy phép đã cấp còn hiệu lực, đúng phạm vi chuyển tiếp.", cond("prior_digital_permission"), "p31"
    )
    machinery = "USED_MACHINERY"
    machine = AND(
        cond("new_or_used", "USED"),
        cond("production_in_vietnam"),
        cond("not_prohibited"),
        cond("within_machine_scope"),
    )

    def equipment_rule(c, n, a, what, test, group, src, typ="CHECK"):
        return (
            add(
                c,
                n,
                machinery,
                "IMPORT",
                "BKHCN56.26",
                a,
                what,
                AND(machine, test),
                group,
                "PRE_CLEARANCE",
                typ,
                "p16 p17 p18 p19 p20 p21 p22 p23 p24 p25 p26 p27 p221 p224 p225 p226 " + src,
            )
            .exempt(
                "Loại hình và nhóm thiết bị ngoài phạm vi tại khoản 2 Điều 1.",
                cond("equipment_art1_excluded"),
                "p17",
            )
            .exempt("Máy thuộc danh mục mức rủi ro cao theo điểm i.", cond("machine_high_risk_list"), "p26")
            .exempt(
                "Có văn bản quy phạm pháp luật quản lý chuyên ngành theo điểm k.",
                cond("machine_specialized_regulation"),
                "p27",
            )
            .exempt(
                "Hồ sơ, tờ khai hoặc chứng thư thuộc điều khoản chuyển tiếp phải theo chế độ tương ứng.",
                cond("prior_equipment_procedure"),
                "p226",
            )
        )

    equipment_rule(
        "equipment_general",
        "Điều kiện nhập máy móc, thiết bị đã sử dụng",
        "p54",
        "Đối chiếu tuổi thiết bị, tiêu chuẩn sản xuất và nhánh ngoại lệ. Không áp mốc 10 năm cho mọi máy.",
        cond("individual_machine"),
        "used_equipment",
        "p53 p55 p94",
    )
    equipment_rule(
        "equipment_ages",
        "Tuổi thiết bị theo Phụ lục I",
        "p54",
        "Tra tuổi tối đa của lĩnh vực và đúng mô tả dòng. Tuổi thiết bị là thông tin riêng, cần biết năm sản xuất.",
        AND(cond("individual_machine"), cond("manufacture_year", op="EXISTS")),
        "equipment_ages",
        "T3.R1 p53",
    )
    line = equipment_rule(
        "production_line",
        "Hồ sơ nhập dây chuyền đã qua sử dụng",
        "p61",
        "Xét dây chuyền theo thủ tục Điều 7, tách thủ tục tại Điều 8.",
        cond("art7_production_line"),
        "used_equipment",
        "p44 p63 p64 p65 p69",
        "DOCUMENT",
    )
    line.doc(
        "enterprise_registration", "Bản sao Giấy chứng nhận đăng ký doanh nghiệp", "p63", level="BUSINESS_PARTY"
    ).doc(
        "inspection_certificate",
        "Chứng thư giám định",
        "p65",
        level="MULTIPLE_ITEMS",
        issuer="Tổ chức giám định được chỉ định",
    )
    docs = equipment_rule(
        "equipment_documents",
        "Hồ sơ nhập máy móc, thiết bị đã sử dụng",
        "p83",
        "Xác định nước sản xuất và giấy xác nhận của nhà sản xuất để chọn đúng chứng từ giám định.",
        cond("machine_article9"),
        "used_equipment",
        "p84 p85 p86 p87 p88 p89",
        "DOCUMENT",
    )
    docs.doc(
        "enterprise_registration", "Bản sao Giấy chứng nhận đăng ký doanh nghiệp", "p85", level="BUSINESS_PARTY"
    )
    group7 = IN("manufacturing_country", "US", "GB", "FR", "DE", "IT", "CA", "JP", "KR")
    docs.doc(
        "manufacturer_confirmation",
        "Xác nhận năm và tiêu chuẩn sản xuất",
        "p87",
        when=AND(group7, cond("manufacturer_letter_held")),
        level="ITEM",
        issuer="Nhà sản xuất",
        validity="Bản chính hợp pháp hóa lãnh sự, kèm bản dịch tiếng Việt, theo điều kiện tại điểm b.",
        alt="Chứng thư giám định khi không có giấy xác nhận và đủ điều kiện.",
    )
    docs.doc(
        "inspection_certificate",
        "Chứng thư giám định",
        "p87",
        when=OR(NOT(group7), cond("manufacturer_letter_held", False)),
        level="ITEM",
        issuer="Tổ chức giám định được chỉ định",
        validity="Đúng nội dung dẫn chiếu tại điểm b khoản 1 Điều 9.",
    )

    # Food controls. Keep notification, registration, inspection and dossier separate.
    food = "FOOD_SAFETY"

    def food_exempt(r):
        for i, (label, flag) in enumerate(
            [
                ("Đã được cấp Giấy tiếp nhận đăng ký bản công bố sản phẩm.", "product_registration_received"),
                (
                    "Hành lý, sản phẩm phục vụ chuyến đi hoặc quà biếu, tặng trong định mức theo khoản 2.",
                    "passenger_or_allowance_gift",
                ),
                ("Phục vụ cá nhân thuộc diện ưu đãi, miễn trừ ngoại giao.", "diplomatic_personal_use"),
                (
                    "Quá cảnh, chuyển khẩu, trung chuyển, tạm nhập tái xuất hoặc gửi kho ngoại quan.",
                    "food_transit_or_warehouse",
                ),
                (
                    "Mẫu thử nghiệm, nghiên cứu với số lượng phù hợp và có xác nhận.",
                    "confirmed_research_sample",
                ),
                ("Sản phẩm trưng bày hội chợ, triển lãm.", "exhibition_only"),
                (
                    "Chỉ dùng sản xuất, gia công xuất khẩu hoặc sản xuất nội bộ, không tiêu thụ trong nước.",
                    "export_or_internal_only",
                ),
                ("Tạm nhập bán tại cửa hàng miễn thuế.", "duty_free_temporary"),
                ("Phục vụ yêu cầu khẩn cấp theo chỉ đạo của Chính phủ hoặc Thủ tướng.", "government_emergency"),
            ],
            137,
        ):
            r.exempt(
                label + " Kiểm tra cảnh báo an toàn thực phẩm.",
                AND(cond(flag), cond("food_alert", False)),
                "ND15.18:seg2.p" + str(i),
            )
        return r

    fsrc = "ND15.18:seg2.p136 ND15.18:seg2.p166 ND15.18:seg2.p171 NQ15.26:p14 NQ15.26:p17"
    food_exempt(
        add(
            "moit_food",
            "Kiểm tra an toàn thực phẩm thuộc Bộ Công Thương",
            food,
            "IMPORT",
            "BCT28.26",
            "p20",
            "Đối chiếu nhóm sản phẩm, mã và thẩm quyền. Xác định phương thức kiểm tra sau khi xét diện miễn.",
            cond("moit_food_scope"),
            "moit_food",
            "PRE_CLEARANCE",
            "INSPECTION",
            "p13 p15 p17 p21 p27 p59 p60 p61 " + fsrc,
        )
    ).exempt(
        "Đối chiếu hồ sơ đã nộp trước mốc hiệu lực, kể cả trường hợp lựa chọn theo quy định chuyển tiếp.",
        cond("food_previous_procedure"),
        "p27",
    )
    food_exempt(
        add(
            "health_food",
            "Kiểm tra an toàn thực phẩm thuộc Bộ Y tế",
            food,
            "IMPORT",
            "BYT15.24",
            "seg3.p23",
            "Kiểm tra mục đích thực phẩm và phạm vi danh mục đã đính chính. Lưu ý cả trường hợp ngoài danh mục có cảnh báo.",
            cond("moh_food_scope"),
            "health_food",
            "PRE_CLEARANCE",
            "INSPECTION",
            "seg3.p19 seg3.p24 seg3.p25 seg3.p26 seg3.p29 QDBYT988:seg2.p15 QDBYT988:seg2.p16 " + fsrc,
        )
    ).exempt(
        "Hàng không dùng làm thực phẩm, phụ gia hoặc chất hỗ trợ chế biến theo điểm b.",
        cond("nonfood_use"),
        "seg3.p27",
    ).exempt(
        "Dụng cụ, bao gói không chứa và không tiếp xúc trực tiếp thực phẩm.",
        cond("noncontact_package"),
        "seg3.p28",
    )
    add(
        "food_alert",
        "Thực phẩm ngoài danh mục có cảnh báo hoặc không đạt",
        food,
        "IMPORT",
        "BYT15.24",
        "seg3.p24",
        "Kiểm tra thông báo, phạm vi quản lý và lịch sử không đạt theo điểm b khoản 3 Điều 3 sau đính chính.",
        AND(
            cond("moh_food_scope"),
            cond("outside_moh_food_list"),
            OR(cond("food_alert"), cond("prior_food_failure")),
        ),
        stage="PRE_CLEARANCE",
        typ="INSPECTION",
        sources="seg3.p29 QDBYT988:seg2.p15 " + fsrc,
    )
    food_exempt(
        add(
            "plant_food",
            "Thực phẩm nguồn gốc thực vật nhập khẩu",
            food,
            "IMPORT",
            "BNNPTNT01.24",
            "seg3.p23",
            "Xác định cơ quan phụ trách và phương thức kiểm tra theo thời điểm tiếp nhận. Phân biệt kiểm dịch thực vật.",
            cond("plant_food_scope"),
            "plant_food",
            "PRE_CLEARANCE",
            "LIST_CHECK",
            "seg3.p44 BNNMT22.26:p41 BNNMT22.26:p42 BNNMT22.26:p43 " + fsrc,
        )
    )
    add(
        "food_self",
        "Tự công bố sản phẩm thực phẩm",
        food,
        "IMPORT",
        "ND15.18",
        "seg2.p49",
        "Xác định sản phẩm thuộc diện tự công bố theo Điều 4 và chuẩn bị hồ sơ Điều 5.",
        cond("food_self_declaration_scope"),
        stage="MARKET",
        typ="DECLARE",
        sources="seg2.p50 seg2.p52 seg2.p53 seg2.p54 NQ15.26:p17",
    ).doc(
        "food_self_declaration",
        "Bản tự công bố sản phẩm",
        "seg2.p53",
        role="SPECIALIZED_PROCEDURE",
        level="PRODUCT_REGISTRATION",
        issuer="Tổ chức, cá nhân sản xuất, kinh doanh",
    ).doc(
        "food_test",
        "Phiếu kết quả kiểm nghiệm an toàn thực phẩm",
        "seg2.p54",
        role="SPECIALIZED_PROCEDURE",
        level="PRODUCT_REGISTRATION",
        validity="Kiểm tra thời hạn 12 tháng tính đến ngày nộp và phòng kiểm nghiệm phù hợp.",
    ).exempt(
        "Chỉ sản xuất, gia công xuất khẩu hoặc phục vụ sản xuất nội bộ, không tiêu thụ trong nước.",
        cond("export_or_internal_only"),
        "seg2.p50",
    )
    r = add(
        "food_register",
        "Đăng ký bản công bố sản phẩm nhập khẩu",
        food,
        "IMPORT",
        "ND15.18",
        "seg2.p67",
        "Xét các nhóm tại Điều 6, phân biệt tự công bố và đăng ký bản công bố sản phẩm.",
        cond("food_registration_scope"),
        stage="SPECIALIZED",
        typ="REGISTRATION",
        sources="seg2.p68 seg2.p69 seg2.p70 seg2.p71 seg2.p72 seg2.p73 seg2.p74 seg2.p75 seg2.p76 seg2.p77 NQ15.26:p17",
    )
    for i, c, l in [
        (73, "food_registration", "Bản công bố sản phẩm"),
        (74, "food_export_health", "Chứng nhận lưu hành, xuất khẩu hoặc y tế"),
        (75, "food_test", "Phiếu kết quả kiểm nghiệm an toàn thực phẩm"),
        (76, "food_science", "Bằng chứng khoa học về công dụng"),
        (77, "gmp", "Chứng nhận cơ sở đạt GMP hoặc tương đương"),
    ]:
        r.doc(
            c,
            l,
            "seg2.p" + str(i),
            role="SPECIALIZED_PROCEDURE",
            level="PRODUCT_REGISTRATION",
            when=cond("health_supplement") if i == 77 else None,
            alt="CFS, giấy chứng nhận xuất khẩu hoặc giấy chứng nhận y tế theo điểm b." if i == 74 else None,
            validity="Kiểm tra thời hạn 12 tháng tính đến ngày nộp và điều kiện phòng kiểm nghiệm."
            if i == 75
            else "Theo yêu cầu riêng của Điều 7 và hồ sơ công bố.",
        )
    for low in (False, True):
        code = "food_reduced" if low else "food_standard"
        r = food_exempt(
            add(
                code,
                "Hồ sơ kiểm tra " + ("giảm" if low else "thông thường hoặc chặt"),
                food,
                "IMPORT",
                "ND15.18",
                "seg2.p185" if low else "seg2.p189",
                "Chọn hồ sơ theo phương thức đã xác định và ngành quản lý, kiểm tra thời điểm chuyển tiếp.",
                AND(
                    cond("food_import_control"),
                    (
                        cond("food_inspection_method", "REDUCED")
                        if low
                        else IN("food_inspection_method", "NORMAL", "TIGHT")
                    ),
                ),
                stage="SPECIALIZED",
                typ="APPLICATION",
                sources="seg2.p184 seg2.p195 " + fsrc,
            )
        )
        r.doc(
            "food_self_declaration",
            "Bản tự công bố sản phẩm",
            "seg2.p186" if low else "seg2.p191",
            level="PRODUCT_REGISTRATION",
            role="SPECIALIZED_PROCEDURE",
            issuer="Tổ chức, cá nhân sản xuất, kinh doanh",
        )
        if low:
            r.doc(
                "reduced_food_proof",
                "Bằng chứng đủ điều kiện kiểm tra giảm",
                "seg2.p187",
                level="MULTIPLE_ITEMS",
                role="SPECIALIZED_PROCEDURE",
                alt="Ba thông báo đạt liên tiếp theo phương thức thông thường hoặc căn cứ thay thế quy định tại điểm b khoản 1 Điều 18.",
                when=cond("reduced_proof_case"),
            )
        else:
            r.doc(
                "food_inspection_form",
                "Đăng ký kiểm tra thực phẩm nhập khẩu Mẫu 04",
                "seg2.p190",
                level="SHIPMENT",
                role="SPECIALIZED_PROCEDURE",
            ).doc(
                "food_prior_results",
                "Ba thông báo đạt liên tiếp theo phương thức chặt",
                "seg2.p192",
                level="MULTIPLE_ITEMS",
                role="SPECIALIZED_PROCEDURE",
                when=cond("tight_to_normal"),
            ).doc(
                "packing_list",
                "Phiếu đóng gói",
                "seg2.p193",
                level="SHIPMENT",
                role="SPECIALIZED_PROCEDURE",
                electronic="Bản sao theo quy định.",
            )
        r.doc(
            "food_safety_cert",
            "Chứng nhận đáp ứng quy định về an toàn thực phẩm",
            "seg2.p188" if low else "seg2.p194",
            level="SHIPMENT",
            role="SPECIALIZED_PROCEDURE",
            issuer="Cơ quan có thẩm quyền nước xuất khẩu",
            when=cond("food_export_country_certificate_case"),
        )
    # Quarantine and agricultural product groups.
    plant = "PLANT_QUARANTINE"
    animal = "ANIMAL_QUARANTINE"
    plantcase = cond("plant_quarantine_object")
    add(
        "plant_quarantine",
        "Kiểm dịch thực vật nhập khẩu",
        plant,
        "IMPORT",
        "QH41.13",
        "p15.l8",
        "Xác định vật thể, tình trạng xử lý, dịch hại, bao bì và điều kiện nguồn gốc. Đối chiếu danh mục Bộ và sửa đổi thủ tục trước khi yêu cầu chứng từ.",
        plantcase,
        "plant_quarantine",
        "SPECIALIZED",
        "INSPECTION",
        "p15.l10 p15.l12 p15.l14 BNNPTNT14.24:seg3.p9 BNNPTNT01.24:seg3.p22 BNNPTNT33.14:p2.l25 BNNPTNT33.14:p2.l28 BNNPTNT33.14:p2.l30",
        authority="BNNMT",
    ).doc(
        "plant_certificate",
        "Giấy chứng nhận kiểm dịch thực vật của nước xuất khẩu",
        "p15.l10",
        role="SPECIALIZED_PROCEDURE",
        level="SHIPMENT",
        issuer="Cơ quan kiểm dịch thực vật có thẩm quyền của nước xuất khẩu",
    ).doc(
        "plant_registration",
        "Giấy đăng ký kiểm dịch thực vật",
        "BNNPTNT33.14:p2.l26",
        role="SPECIALIZED_PROCEDURE",
        level="SHIPMENT",
        issuer="Chủ vật thể",
    )
    add(
        "plant_risk",
        "Vật thể thuộc diện phải phân tích nguy cơ dịch hại",
        plant,
        "IMPORT",
        "QH41.13",
        "p15.l19",
        "Xác định đối tượng cần phân tích và giấy phép trước khi nhập. Không áp yêu cầu giấy phép cho mọi vật thể kiểm dịch.",
        AND(plantcase, cond("pest_risk_list")),
        "plant_quarantine",
        "PRE_TRADE",
        "LICENSE",
        "p15.l16 p16.l3 BNNPTNT14.24:seg3.p24 BNNPTNT14.24:seg3.p30 BNNPTNT33.14:p2.l33",
        authority="BNNMT",
    ).doc(
        "plant_permit",
        "Giấy phép kiểm dịch thực vật nhập khẩu",
        role="SPECIALIZED_PROCEDURE",
        level="MULTIPLE_ITEMS",
        issuer="Cơ quan có thẩm quyền về bảo vệ và kiểm dịch thực vật",
    ).exempt(
        "Đối chiếu diện miễn phân tích nguy cơ, không suy rộng thành miễn kiểm dịch.",
        cond("pest_risk_assessment_exempt"),
        "BNNPTNT14.24:seg3.p30",
    )
    land = AND(cond("terrestrial_quarantine_object"), cond("in_quarantine_procedure"))
    add(
        "land_register",
        "Đăng ký kiểm dịch động vật trên cạn nhập khẩu",
        animal,
        "IMPORT",
        "BNNMT01.26",
        "p8.l21",
        "Chọn mẫu đăng ký theo loại hàng. Kiểm tra giấy phép khác khi loài, sản phẩm thuộc quản lý riêng.",
        land,
        "land_quarantine",
        "SPECIALIZED",
        "REGISTRATION",
        "p2.l37 p8.l22 p8.l23 p8.l25 p8.l27 p8.l28 p8.l32 BNNPTNT01.24:seg3.p14 BNNMT52.26:p682",
    ).doc(
        "land_register_19",
        "Đơn đăng ký kiểm dịch Mẫu 19",
        "p8.l23",
        role="SPECIALIZED_PROCEDURE",
        level="SHIPMENT",
        when=cond("meat_and_bone_meal", False),
    ).doc(
        "land_meal_20",
        "Đơn đăng ký Mẫu 20 cho bột thịt xương",
        "p8.l28",
        role="SPECIALIZED_PROCEDURE",
        level="SHIPMENT",
        when=cond("meat_and_bone_meal"),
    ).doc(
        "other_authorization",
        "Văn bản, giấy phép quản lý liên quan",
        "p8.l25",
        role="SPECIALIZED_PROCEDURE",
        level="ITEM",
        when=cond("additional_permit_required"),
    )
    add(
        "land_declare",
        "Khai báo kiểm dịch lô động vật, sản phẩm trên cạn",
        animal,
        "IMPORT",
        "BNNMT01.26",
        "p8.l34",
        "Phân biệt đơn khai báo cho lô với bước đăng ký. Đối chiếu chứng thư của cơ quan xuất khẩu.",
        land,
        "land_quarantine",
        "SPECIALIZED",
        "DECLARE",
        "p8.l35 p8.l37 p8.l41 p9.l3 BNNMT52.26:p682",
    ).doc(
        "land_notice", "Đơn khai báo kiểm dịch Mẫu 3", "p8.l35", role="SPECIALIZED_PROCEDURE", level="SHIPMENT"
    ).doc(
        "animal_certificate",
        "Giấy chứng nhận kiểm dịch của nước xuất khẩu",
        "p8.l37",
        role="SPECIALIZED_PROCEDURE",
        level="SHIPMENT",
        issuer="Cơ quan nước xuất khẩu",
        electronic="Chứng nhận điện tử khi hai cơ quan thống nhất. Đối chiếu việc nộp bản gốc theo nhánh giấy.",
    )
    add(
        "land_export",
        "Kiểm dịch động vật trên cạn xuất khẩu theo yêu cầu",
        animal,
        "EXPORT",
        "BNNMT01.26",
        "p6.l34",
        "Xác định yêu cầu nơi đến hoặc chủ hàng và mẫu cho động vật hoặc sản phẩm.",
        AND(cond("terrestrial_quarantine_object"), cond("export_quarantine_requested")),
        "land_quarantine",
        "PRE_SHIPMENT",
        "REGISTRATION",
        "p6.l36 p6.l38 BNNPTNT01.24:seg3.p46",
    ).doc(
        "land_export_request",
        "Đơn đăng ký kiểm dịch xuất khẩu",
        "p6.l36",
        level="SHIPMENT",
        role="SPECIALIZED_PROCEDURE",
        alt="Chọn mẫu 2a cho động vật hoặc 2b cho sản phẩm động vật.",
    )
    add(
        "aqua_import",
        "Kiểm dịch thủy sản nhập tiêu thụ trong nước",
        animal,
        "IMPORT",
        "BNNMT03.26",
        "p8.l7",
        "Xác định dạng hàng, nguồn, mục đích tiêu thụ, mẫu đã thỏa thuận và chế độ bảo vệ loài.",
        AND(cond("aquatic_quarantine_object"), cond("domestic_consumption")),
        "aqua_quarantine",
        "SPECIALIZED",
        "REGISTRATION",
        "p2.l41 p8.l9 p8.l10 p8.l12 p8.l16 p8.l28 BNNPTNT01.24:seg3.p18 BNNMT52.26:p683",
    ).doc(
        "aqua_register",
        "Đăng ký kiểm dịch nhập khẩu Mẫu 02 TS",
        "p8.l10",
        level="SHIPMENT",
        role="SPECIALIZED_PROCEDURE",
        electronic="Kiểm tra kênh một cửa hoặc dịch vụ công theo Điều 11.",
    ).doc(
        "sample_certificate",
        "Bản chụp mẫu chứng nhận kiểm dịch xuất khẩu",
        "p8.l12",
        level="SHIPMENT",
        role="SPECIALIZED_PROCEDURE",
        when=cond("certificate_template_not_agreed"),
    ).doc(
        "cites",
        "Bản chụp Giấy phép CITES có xác nhận",
        "p8.l16",
        level="ITEM",
        role="SPECIALIZED_PROCEDURE",
        when=cond("cites_species"),
    )
    add(
        "aqua_export",
        "Kiểm dịch thủy sản xuất không làm thực phẩm",
        animal,
        "EXPORT",
        "BNNMT03.26",
        "p6.l24",
        "Phân biệt nhánh xuất làm thực phẩm tại Điều 9 và nhánh mục đích khác tại Điều 10.",
        AND(cond("aquatic_quarantine_object"), cond("nonfood_use"), cond("export_quarantine_requested")),
        "aqua_quarantine",
        "PRE_SHIPMENT",
        "INSPECTION",
        "p6.l16 p6.l26 p6.l28 p6.l30 BNNPTNT01.24:seg3.p46",
    ).doc(
        "aqua_notice",
        "Đơn khai báo kiểm dịch Mẫu 03 TS",
        "p6.l28",
        level="SHIPMENT",
        role="SPECIALIZED_PROCEDURE",
    )
    for g, code, label, anchor, word, kind_ in [
        ("land_quarantine", "live", "động vật trên cạn", "p154", "Mẫu 18", "LIVE"),
        ("land_quarantine", "product", "sản phẩm động vật trên cạn", "p188", "Mẫu 19", "PRODUCT"),
        ("aqua_quarantine", "aqua", "động vật và sản phẩm thủy sản", "p507", "Mẫu 02 TS", "AQUATIC"),
    ]:
        add(
            "quarantine_2027_" + code,
            "Đăng ký từ 2027 cho " + label,
            animal,
            "IMPORT",
            "BNNMT52.26",
            anchor,
            "Đối chiếu hồ sơ đăng ký theo chế độ mới, xét giấy chứng nhận và hồ sơ đã tiếp nhận trước ngày chuyển đổi.",
            AND(cond("quarantine_category", kind_), cond("in_quarantine_procedure")),
            g,
            "SPECIALIZED",
            "REGISTRATION",
            "p674 p675 p678 p679 p682 p683",
        ).doc(
            "registration_2027_" + code,
            "Đơn đăng ký kiểm dịch " + word,
            role="SPECIALIZED_PROCEDURE",
            level="SHIPMENT",
        ).exempt(
            "Hồ sơ đã tiếp nhận và thuộc nhánh xử lý theo quy định cũ.",
            cond("prior_quarantine_application"),
            "p674",
        )

    # Mục thuộc Phụ lục I được tách theo hình thức quản lý, không suy từ mã sang nghĩa vụ.
    for i, label, dom, dr, predicate, action in [
        (
            2,
            "Động vật khác trong chăn nuôi",
            "CONDITIONAL_TRADE",
            "BOTH",
            "other_livestock",
            "Kiểm tra loài và mục đích chăn nuôi.",
        ),
        (
            3,
            "Giống vật nuôi cấm xuất khẩu",
            "PROHIBITED_GOODS",
            "EXPORT",
            "prohibited_breed",
            "Đối chiếu giống cụ thể và cơ chế ngoại lệ theo pháp luật chăn nuôi.",
        ),
        (
            4,
            "Giống vật nuôi cần bảo tồn",
            "RESTRICTED_GOODS",
            "BOTH",
            "conserved_breed",
            "Xác định giống cần bảo tồn. Không đồng nhất bảo tồn với cấm xuất.",
        ),
        (
            6,
            "Loài thủy sản được phép kinh doanh",
            "CONDITIONAL_TRADE",
            "BOTH",
            "aquaculture_species",
            "Xác định tên khoa học, mục đích và điều kiện kinh doanh tại Việt Nam.",
        ),
        (
            7,
            "Thủy sản xuất khẩu có điều kiện",
            "EXPORT_POLICY",
            "EXPORT",
            "regulated_fish_species",
            "Đối chiếu tên loài, kích thước và điều kiện ghi tại dòng tương ứng.",
        ),
        (
            8,
            "Thủy sản cấm xuất khẩu",
            "PROHIBITED_GOODS",
            "EXPORT",
            "prohibited_fish_species",
            "Đối chiếu loài và trạng thái của sản phẩm.",
        ),
        (
            11,
            "Giống cây trồng",
            "IMPORT_POLICY",
            "IMPORT",
            "plant_seed",
            "Phân loại tình trạng công nhận lưu hành của giống.",
        ),
        (
            12,
            "Nguồn gen cây trồng cấm xuất khẩu",
            "PROHIBITED_GOODS",
            "EXPORT",
            "prohibited_germplasm",
            "Xác định vật liệu mang nguồn gen theo danh mục.",
        ),
        (
            13,
            "Muối",
            "IMPORT_POLICY",
            "IMPORT",
            "salt_product",
            "Phân biệt muối ăn, muối biến tính và các mục đích khác. So riêng hạn ngạch.",
        ),
        (
            14,
            "Thức ăn chăn nuôi thương mại",
            "CONDITIONAL_TRADE",
            "IMPORT",
            "commercial_feed",
            "Xác minh thông tin sản phẩm công bố trên cổng của cơ quan quản lý.",
        ),
        (
            15,
            "Chất cấm dùng trong thức ăn chăn nuôi",
            "CHEMICAL_MANAGEMENT",
            "BOTH",
            "livestock_feed_use",
            "Kiểm tra thành phần và mục đích sử dụng cụ thể.",
        ),
        (
            16,
            "Chất dùng trong nuôi trồng thủy sản",
            "CHEMICAL_MANAGEMENT",
            "BOTH",
            "fishery_input_use",
            "Xác định hoạt chất, vi sinh vật và mục đích sử dụng được phép.",
        ),
        (
            17,
            "Chất cấm sử dụng trong thủy sản",
            "CHEMICAL_MANAGEMENT",
            "BOTH",
            "prohibited_aquaculture_use",
            "Kiểm tra hoạt chất, công dụng và phạm vi cấm sử dụng.",
        ),
        (
            18,
            "Thuốc và nguyên liệu thuốc thú y",
            "IMPORT_POLICY",
            "IMPORT",
            "veterinary_product",
            "Đối chiếu danh mục sửa đổi, lưu hành và thủ tục thú y.",
        ),
        (
            19,
            "Phân bón",
            "IMPORT_POLICY",
            "IMPORT",
            "fertilizer_product",
            "Xác định tình trạng lưu hành và diện cấp phép.",
        ),
        (
            20,
            "Gỗ rừng tự nhiên trong nước cấm xuất",
            "PROHIBITED_GOODS",
            "EXPORT",
            "domestic_natural_round_or_sawn_wood",
            "Xác minh nguồn gốc và quy cách gỗ tròn hoặc gỗ xẻ.",
        ),
        (
            21,
            "Hồ sơ lâm sản hợp pháp",
            "DOCUMENT_REQUIREMENTS",
            "EXPORT",
            "regulated_timber_export",
            "Kiểm tra bộ chứng từ theo loại gỗ, nguồn gốc, chủ lâm sản và chế độ bảo vệ loài.",
        ),
        (
            22,
            "Giống cây trồng lâm nghiệp",
            "CONDITIONAL_TRADE",
            "BOTH",
            "forest_reproductive_material",
            "Đối chiếu nguồn giống, loài và mục đích trao đổi giống.",
        ),
        (
            23,
            "Thuốc bảo vệ thực vật",
            "CHEMICAL_MANAGEMENT",
            "IMPORT",
            "plant_protection_product",
            "Đối chiếu hoạt chất và danh mục được sử dụng, quy định chuyển tiếp, diện cần giấy phép.",
        ),
        (
            24,
            "Thuốc bảo vệ thực vật cấm sử dụng",
            "CHEMICAL_MANAGEMENT",
            "BOTH",
            "banned_pesticide_use",
            "Tách lệnh cấm sử dụng tại Việt Nam và điều kiện xuất, nhập theo mục đích.",
        ),
        (
            25,
            "Khai thác thủy sản",
            "CONDITIONAL_TRADE",
            "BOTH",
            "fishery_gear",
            "Tra quy định đối với nghề và loại ngư cụ.",
        ),
        (
            26,
            "Xử lý chất thải chăn nuôi",
            "ENVIRONMENTAL_PROTECTION",
            "BOTH",
            "livestock_waste_treatment",
            "Định danh công dụng, thành phần và quy định còn hiệu lực.",
        ),
        (
            27,
            "Máy, thiết bị nông nghiệp",
            "SPECIALIZED_INSPECTION",
            "IMPORT",
            "agricultural_equipment",
            "Kiểm tra loại máy và chế độ kiểm tra chuyên ngành hiện tại.",
        ),
    ]:
        g = AGRO_NAMES[i - 1]
        extra = {
            18: " BNNPTNT18.24:seg3.p17",
            23: " BNNMT75.25:p7 BNNMT28.26:p9",
            24: " BNNMT75.25:p7 BNNMT28.26:p9",
        }.get(i, "")
        r = add(
            "ag_" + g,
            label,
            dom,
            dr,
            "BNNPTNT01.24",
            "seg3.p" + str(13 + i),
            action,
            cond(predicate),
            g,
            "PRE_TRADE",
            "LIST_CHECK",
            "seg3.p12 seg3.p13 seg3.p44 seg3.p45 seg3.p46" + extra,
            authority="BNNMT",
        )
        if i == 21:
            r.doc("timber_origin", "Hồ sơ lâm sản hợp pháp", role="SUPPORTING_EVIDENCE", level="SHIPMENT")
    for g, pos, word in [("agro_pre", 41, "trước"), ("agro_post", 42, "sau")]:
        add(
            g,
            "Rà soát kiểm tra " + word + " thông quan",
            "SPECIALIZED_INSPECTION",
            "IMPORT",
            "BNNPTNT01.24",
            "seg3.p" + str(pos),
            "Đối chiếu dấu đánh trong từng cột bản gốc và việc bãi bỏ từng phần về chất lượng. Chưa xác định loại kiểm tra từ vị trí mã.",
            AND(cond("inspection_column_confirmed"), cond("inspection_branch_still_valid")),
            g,
            "MONITOR",
            "LAYOUT_CHECK",
            "BNNMT27.26:p39 BNNMT44.26:p34",
            authority="BNNMT",
        )
    for code, label, loc, sub, form, refs in [
        ("pesticide", "thuốc bảo vệ thực vật", 20, 23, "03", "p27 p30 p34"),
        ("seed", "giống cây trồng", 167, 169, "28", "p168"),
        ("fertilizer", "phân bón", 223, 225, "33", "p224"),
    ]:
        r = add(
            "permit_" + code,
            "Thủ tục nhập khẩu " + label,
            "IMPORT_LICENSE",
            "IMPORT",
            "BNNMT07.26",
            "p" + str(loc),
            "Xác định đúng nhánh cấp phép. Bổ sung thành phần hồ sơ riêng theo mục đích nhập và sản phẩm.",
            cond(code + "_permit_case"),
            code,
            "SPECIALIZED",
            "LICENSE",
            refs,
        )
        r.doc(
            code + "_request",
            (
                "Văn bản đề nghị nhập khẩu "
                if code == "seed"
                else "Đơn đăng ký nhập khẩu "
                if code == "fertilizer"
                else "Đơn đề nghị cấp Giấy phép nhập khẩu "
            )
            + label
            + " (Mẫu "
            + form
            + ")",
            "p" + str(sub),
            role="SPECIALIZED_PROCEDURE",
            level="MULTIPLE_ITEMS",
        )
        if code == "fertilizer":
            r.doc(
                "fertilizer_spec", "Tờ khai kỹ thuật Mẫu 34", "p226", role="SPECIALIZED_PROCEDURE", level="ITEM"
            ).doc(
                "fertilizer_safety",
                "Văn bản về chất lượng, sử dụng, an toàn và yếu tố hạn chế",
                "p227",
                role="SPECIALIZED_PROCEDURE",
                level="ITEM",
                issuer="Nhà sản xuất",
            )
    env = "ENVIRONMENTAL_PROTECTION"
    add(
        "scrap_import",
        "Điều kiện nhập phế liệu làm nguyên liệu sản xuất",
        env,
        "IMPORT",
        "QDTTG13.23",
        "seg2.p11",
        "Đối chiếu danh mục, cơ sở sản xuất của chính người nhập, công suất, quy chuẩn và điều khoản chuyển tiếp. Xác minh loại, khối lượng được phép.",
        cond("imported_scrap"),
        "scrap_import",
        "PRE_SHIPMENT",
        "CHECK",
        "seg2.p12 seg2.p13 seg40.p1 ND08.22:seg12.p766 ND08.22:seg12.p799 ND05.25:seg7.p336 ND05.25:seg7.p337 QH72.20:seg2.p907 QH72.20:seg2.p908 QH72.20:seg2.p909 QH72.20:seg2.p910 BTNMT43.24:p2.l20",
        authority="BNNMT",
    ).doc(
        "environment_permit",
        "Giấy phép môi trường có nội dung nhập phế liệu",
        "ND05.25:seg7.p336",
        level="MULTIPLE_ITEMS",
        role="SUPPORTING_EVIDENCE",
        alt="Xem phạm vi giấy phép thành phần và điều khoản chuyển tiếp.",
    ).doc(
        "scrap_deposit",
        "Chứng cứ ký quỹ bảo vệ môi trường",
        "QH72.20:seg2.p912",
        level="SHIPMENT",
        role="SUPPORTING_EVIDENCE",
        timing="Đối chiếu phương thức vận tải và mốc ký quỹ trước khi dỡ hàng hoặc nhập cảnh.",
    ).doc(
        "scrap_commitment",
        "Cam kết tái xuất hoặc xử lý phế liệu",
        "QH72.20:seg2.p913",
        role="SUPPORTING_EVIDENCE",
        level="MULTIPLE_ITEMS",
    )
    epr = AND(cond("listed_accumulator"), cond("placed_on_vn_market"))
    for report in (False, True):
        r = add(
            "battery_plan" if report else "battery_epr",
            "Đăng ký kế hoạch và báo cáo tái chế" if report else "Trách nhiệm tái chế ắc quy",
            env,
            "IMPORT",
            "ND110.26",
            "p76" if report else "p37",
            "Đối chiếu phương thức thực hiện và trách nhiệm theo từng năm. Không đưa hồ sơ tái chế vào bộ nộp hải quan."
            if report
            else "So mô tả Phụ lục I với sản phẩm hoàn chỉnh, bộ phận cấu thành và chủ thể chịu trách nhiệm. Không mặc định áp ngưỡng doanh thu bao bì cho mọi sản phẩm.",
            epr,
            "battery_epr",
            "MARKET",
            "REPORT" if report else "CHECK",
            "p36 p37 p50 p52 p54 p57 p58 p63 p75 BNNMT24.26:T3.R19",
            authority="BNNMT",
        ).exempt(
            "Các trường hợp xuất khẩu, tạm nhập, tái xuất, nghiên cứu hoặc học tập thuộc điểm a.",
            cond("epr_excluded_purpose"),
            "p51",
        )
        if report:
            r.exempt("Chọn đóng góp tài chính theo khoản 2 Điều 7.", cond("epr_financial_route"), "p77").doc(
                "recycling_plan",
                "Đăng ký kế hoạch và báo cáo kết quả tái chế",
                "p76",
                role="PERIODIC_REPORT",
                level="ENTERPRISE",
                timing="Trước ngày 01/4 hằng năm theo kỳ quy định tại Điều 7.",
            )

    med = "MEDICAL_DEVICE_MANAGEMENT"
    add(
        "medical_list",
        "Phân loại thiết bị y tế theo danh mục",
        med,
        "BOTH",
        "BYT19.24",
        "p2.ocr4",
        "Xác định sản phẩm thực tế, phân loại và số lưu hành. Xem đúng cột mã trên ảnh gốc. Tách hoạt động tra danh mục khỏi điều kiện cấp phép.",
        cond("medical_device"),
        "medical_list",
        "PRE_TRADE",
        "LIST_CHECK",
        "p2.ocr10 ND07.23:p4.ocr27 ND07.23:p4.ocr28",
    )
    add(
        "medical_permit",
        "Giấy phép nhập khẩu thiết bị y tế theo Điều 48",
        med,
        "IMPORT",
        "ND07.23",
        "p4.ocr30",
        "Chỉ xét trường hợp thuộc khoản 1 Điều 48 dùng tại Việt Nam. Đối chiếu hồ sơ bổ sung theo từng mục đích. Kiểm tra lại các điều khoản chuyển tiếp.",
        AND(cond("medical_device"), cond("for_use_in_vietnam"), cond("medical_article48_case")),
        "medical_list",
        "SPECIALIZED",
        "LICENSE",
        "p4.ocr31 p4.ocr43 p4.ocr47 p4.ocr48 p4.ocr49 p5.ocr5 p5.ocr6 ND98.21:p41.ocr34",
        authority="BYT",
    ).doc(
        "medical_permit",
        "Giấy phép nhập khẩu thiết bị y tế",
        "p4.ocr31",
        role="SUPPORTING_EVIDENCE",
        level="MULTIPLE_ITEMS",
    ).doc(
        "medical_investment",
        "Quyết định phê duyệt liên quan đến dự án đầu tư",
        "p5.ocr8",
        role="SPECIALIZED_PROCEDURE",
        level="MULTIPLE_ITEMS",
        when=cond("medical_oda_investment"),
        alt="Đối chiếu từng loại dự án và văn bản viện trợ theo điểm o.",
    )
    cos = "COSMETICS_MANAGEMENT"
    add(
        "cosmetic_notice",
        "Phiếu công bố mỹ phẩm nhập khẩu",
        cos,
        "IMPORT",
        "BYT06.11",
        "p22.l5",
        "Kiểm tra số tiếp nhận còn hiệu lực và thay đổi thủ tục qua các văn bản sửa đổi. Xác nhận cơ chế xuất trình hiện hành với chuyên gia.",
        cond("cosmetic_product"),
        stage="CUSTOMS",
        typ="DOCUMENT",
        sources="p22.l6 BYT34.25:p4.l33",
    ).doc(
        "cosmetic_notice",
        "Phiếu công bố sản phẩm mỹ phẩm có số tiếp nhận",
        "p22.l8",
        role="PRESENTATION",
        level="ITEM",
        issuer="Cục Quản lý Dược cấp số tiếp nhận",
    ).exempt(
        "Trường hợp đặc biệt trong khoản 2, đối chiếu điều kiện và mục đích.",
        cond("cosmetic_special_case"),
        "p22.l11",
    )
    add(
        "cosmetic_sample",
        "Nhập mỹ phẩm để nghiên cứu, kiểm nghiệm",
        cos,
        "IMPORT",
        "BYT34.25",
        "p4.l33",
        "Kiểm tra số lượng mẫu, nơi tiếp nhận và hạn chế sử dụng theo điểm a sửa đổi.",
        AND(cond("cosmetic_product"), cond("cosmetic_research_testing")),
        stage="SPECIALIZED",
        typ="DOCUMENT",
        sources="p4.l41 BYT06.11:p22.l11",
    ).doc(
        "cosmetic_research_order",
        "Đơn hàng nhập khẩu mẫu 14-MP",
        role="SPECIALIZED_PROCEDURE",
        level="MULTIPLE_ITEMS",
        electronic="Nếu nộp trực tuyến, kiểm tra bản điện tử được ký đúng thẩm quyền.",
    )
    r = add(
        "rare_drug",
        "Cấp phép nhập khẩu thuốc hiếm",
        "PHARMACEUTICAL_MANAGEMENT",
        "IMPORT",
        "ND163.25",
        "seg6.p726",
        "Đối chiếu đồng thời danh mục thuốc hiếm và việc được phép lưu hành ở ít nhất một nước. Khi chưa đủ tiêu chí phải kiểm tra khả năng tiếp nhận hồ sơ.",
        AND(
            cond("rare_drug_application"), cond("listed_rare_drug"), cond("authorized_in_at_least_one_country")
        ),
        stage="SPECIALIZED",
        typ="LICENSE",
        sources="seg6.p728 seg6.p729 seg6.p738 seg6.p739",
        authority="BYT",
    )
    for pos, code, n in [
        (731, "rare_order", "03 bản chính đơn hàng nhập khẩu, Mẫu 15, 16 hoặc 17"),
        (732, "pharma_cpp", "Giấy chứng nhận sản phẩm dược phẩm"),
        (733, "rare_specs", "Tiêu chuẩn chất lượng và phương pháp kiểm nghiệm"),
        (734, "foreign_label", "Mẫu nhãn và hướng dẫn tại nước sản xuất hoặc xuất khẩu"),
        (735, "vn_label", "02 bộ mẫu nhãn dự kiến và hướng dẫn tiếng Việt"),
        (736, "controlled_report", "Báo cáo kết quả kinh doanh thuốc thuộc diện báo cáo"),
        (737, "pharma_gmp", "Chứng nhận thực hành tốt sản xuất hoặc giấy phép sản xuất"),
    ]:
        r.doc(
            code,
            n,
            "seg6.p" + str(pos),
            role="SPECIALIZED_PROCEDURE",
            level="ITEM",
            when=cond("drug_business_report_case")
            if pos == 736
            else cond("production_standard_already_on_cpp", False)
            if pos == 737
            else None,
            alt="Đối chiếu xác nhận trên CPP theo điểm g khoản 2." if pos == 737 else None,
        )
    energy = "ENERGY_EFFICIENCY"
    vehicle = IN("energy_vehicle_type", "PASSENGER_CAR", "TWO_WHEEL_MOTORCYCLE", "TWO_WHEEL_MOPED")
    vehref = "p12 p13 p14 p15 p16 p18 p22 p23 p24 p26 p28 p29 p30 p31 p32 p35 p39 p40 p41 p57 p58 T3.R2 T3.R3 T3.R4 p76 p77 p78 p79 p80 p81 p82"

    def vehicle_exemptions(r):
        for there, title, when in [
            (
                "p15",
                "Thuộc phạm vi quản lý của Bộ Quốc phòng hoặc Bộ Công an.",
                cond("defence_or_police_vehicle"),
            ),
            (
                "p16",
                "Tạm nhập tái xuất, quá cảnh, chuyển khẩu hoặc phương tiện của cơ quan ngoại giao, lãnh sự.",
                cond("vehicle_article1_b_case"),
            ),
            (
                "p77",
                "Nghiên cứu hoặc trưng bày, giới thiệu đúng mục đích tại điểm a.",
                cond("vehicle_research_or_display"),
            ),
            ("p78", "Nhập khẩu theo quyết định riêng của Thủ tướng.", cond("vehicle_specific_pm_decision")),
            ("p79", "Phương tiện đã qua sử dụng nhập khẩu.", cond("new_or_used", "USED")),
            ("p80", "Phương tiện sản xuất, lắp ráp để xuất khẩu.", cond("vehicle_built_for_export")),
            (
                "p81",
                "Phương tiện sản xuất, lắp ráp từ phương tiện đã dán nhãn năng lượng.",
                cond("built_from_energy_labelled_vehicle"),
            ),
        ]:
            r.exempt(title, when, there)
        return r

    ve = vehicle_exemptions(
        add(
            "vehicle_energy",
            "Công bố dán nhãn năng lượng của phương tiện",
            "ENERGY_EFFICIENCY",
            "IMPORT",
            "BXD69.25",
            "p31",
            "Đối chiếu đúng loại xe ở Phụ lục I và Điều 1. Xét hồ sơ gửi Cục Đăng kiểm Việt Nam và mẫu nhãn ghi mức tiêu thụ. Xem nhánh công nhận nhãn nước ngoài trước khi chọn thủ tục.",
            vehicle,
            stage="MARKET",
            typ="LABEL",
            sources=vehref,
        )
    )
    ve.doc(
        "vehicle_energy_notice",
        "Giấy công bố dán nhãn năng lượng phương tiện",
        "p32",
        role="SPECIALIZED_PROCEDURE",
        level="PRODUCT_REGISTRATION",
        issuer="Cơ sở hoặc doanh nghiệp thuộc phạm vi Điều 7",
        when=cond("domestic_vehicle_label_filing"),
        electronic="Trực tiếp, bưu điện hoặc môi trường điện tử.",
        alt="Mẫu tại Phụ lục III. Kiểm tra riêng Điều 8.",
    )
    ve.doc(
        "vehicle_energy_test",
        "Báo cáo thử nghiệm mức tiêu thụ năng lượng phương tiện",
        "p22",
        role="SUPPORTING_EVIDENCE",
        level="PRODUCT_REGISTRATION",
        issuer="Phòng thử nghiệm theo Điều 6",
        alt="Căn cứ đối chiếu mức tiêu thụ ghi trên nhãn. Xác định thành phần hồ sơ riêng theo Điều 7.",
    )
    vehicle_exemptions(
        add(
            "vehicle_energy_index",
            "Tìm loại phương tiện có thể cần nhãn năng lượng",
            "ENERGY_EFFICIENCY",
            "IMPORT",
            "BXD69.25",
            "p24",
            "Đây là gợi ý hẹp theo tên hàng. Xác nhận kiểu xe, số bánh, tình trạng sử dụng và ngoại lệ. Sau đó tra quy tắc vehicle_energy ngay cả khi tra theo mã không có kết quả.",
            vehicle,
            "vehicle_label_subset",
            "MARKET",
            "DESCRIPTION_SCREEN",
            vehref,
        )
    )
    vehicle_exemptions(
        add(
            "vehicle_foreign_label",
            "Nhãn phụ cho phương tiện có nhãn nước ngoài được công nhận",
            energy,
            "IMPORT",
            "BXD69.25",
            "p41",
            "Rà căn cứ công nhận theo điều ước. Kiểm tra bản dịch tiếng Việt và vị trí sát nhãn nước ngoài.",
            AND(vehicle, cond("vehicle_treaty_recognition")),
            stage="MARKET",
            typ="LABEL",
            sources=vehref,
        )
    )
    vehicle_exemptions(
        add(
            "vehicle_old_label",
            "Chuyển tiếp nhãn năng lượng phương tiện đã in",
            energy,
            "IMPORT",
            "BXD69.25",
            "p58",
            "Rà điều kiện về kiểu loại đã có chứng nhận phù hợp trước ngày hiệu lực. Nhãn đã in theo quy định cũ được xem xét đến hết 31/12/2027.",
            AND(vehicle, cond("vehicle_pre2026_certificate"), cond("prior_label_printed")),
            stage="MARKET",
            typ="TRANSITION",
            sources=vehref,
            end="2028-01-01",
        )
    )
    for suffix, title, anchor, refs, begin in [
        (
            "existing",
            "Thiết bị gia dụng, công nghiệp và văn phòng thuộc diện bắt buộc",
            "seg3.p25",
            "seg3.p29 seg3.p30",
            None,
        ),
        (
            "next",
            "Bếp từ, bếp hồng ngoại, lò vi sóng, đèn LED đường phố và máy tính để bàn",
            "seg3.p27",
            "seg3.p26 seg3.p31 seg3.p32",
            "2027-01-01",
        ),
    ]:
        add(
            "energy_" + suffix,
            title,
            energy,
            "IMPORT",
            "BCT52.25",
            anchor,
            "Xác minh đúng loại thiết bị, công suất, quy chuẩn và cơ chế dán nhãn khi đưa ra thị trường. Tách nhóm tự nguyện.",
            cond("energy_group_" + suffix),
            stage="MARKET",
            typ="LABEL",
            sources=refs,
            start=begin,
        )
    for i, yr in [(1, 2029), (2, 2031)]:
        add(
            "construction_energy_" + str(i),
            "Dán nhãn năng lượng vật liệu xây dựng nhóm " + str(i),
            energy,
            "IMPORT",
            "BXD81.26",
            "p" + str(39 + i),
            "Tra đúng nhóm Phụ lục I. Trước mốc bắt buộc, văn bản khuyến khích thực hiện.",
            cond("construction_energy_group", str(i)),
            stage="MARKET",
            typ="LABEL",
            sources="p39 p42",
            start=f"{yr}-01-01",
        )
    remedies = "TRADE_REMEDIES"
    add(
        "ad20",
        "Phòng vệ với thép cán nóng thuộc AD20",
        remedies,
        "IMPORT",
        "QDBCT1959",
        "p2.ocr9",
        "Xem quy cách, loại trừ, xuất xứ, nhà sản xuất và các quyết định rà soát, thay đổi, miễn trừ trước khi dùng. Mốc kết thúc dự kiến theo thời hạn 05 năm.",
        AND(cond("origin_country", "CN"), cond("hot_rolled_ad20"), cond("producer", "", "EXISTS")),
        "ad20",
        "TAX",
        "REMEDY",
        "p2.ocr10 p2.ocr22 p11.ocr31 p11.ocr32 p11.ocr33 p11.ocr35 p11.ocr36 p11.ocr37 p11.ocr39 BCT26.25:seg2.p107 BCT26.25:seg2.p121",
        start="2025-07-06",
        end="2030-07-06",
    ).doc(
        "ad_origin",
        "Chứng từ chứng nhận xuất xứ hàng hóa",
        "p11.ocr38",
        level="SHIPMENT",
        alt="Xem các trường hợp tự chứng nhận đủ điều kiện tại mục 5 của thông báo.",
    ).exempt(
        "Đã xác nhận hiệu lực và phạm vi miễn trừ cụ thể.", cond("valid_ad20_exemption"), "BCT26.25:seg2.p107"
    )
    add(
        "ad_inquiry",
        "Điều tra thép không gỉ cán nguội AD25",
        remedies,
        "IMPORT",
        "QDBCT2948",
        "p1.ocr29",
        "Chỉ theo dõi quá trình điều tra. Không dùng quyết định khởi xướng để kết luận có thuế.",
        AND(IN("origin_country", "CN", "ID", "TW"), cond("cold_rolled_stainless_ad25")),
        "ad_inquiry",
        "MONITOR",
        "INVESTIGATION",
        "p1.ocr30 p1.ocr31 p1.ocr32 p1.ocr33 p2.ocr3",
        start="2026-11-06",
    )
    add(
        "import_72",
        "Biểu tạm thời đối với một số mặt hàng xăng dầu",
        tariff,
        "IMPORT",
        "ND72.26",
        "p16",
        "Tách thời hạn gốc và gia hạn. Kiểm tra quy tắc ưu tiên khi có khác biệt trong tháng 5 và 6/2026.",
        cond("mfn_regime"),
        "import_72",
        "TAX",
        "RATE_SOURCE",
        "p19 p20 NQ25.26:p15 NQ25.26:p19 NQ25.26:p20",
        end="2026-07-01",
        authority="BTC",
    )
    add(
        "fuel_25",
        "Một số nguyên liệu sản xuất xăng dầu tháng 5 và 6/2026",
        tariff,
        "IMPORT",
        "NQ25.26",
        "p17",
        "Đối chiếu mã và kỳ cụ thể. Từ tháng 7/2026 kiểm tra lại biểu được dẫn và các sửa đổi.",
        cond("mfn_regime"),
        "fuel_25",
        "TAX",
        "RATE_SOURCE",
        "p16 p19 p20",
        end="2026-07-01",
        authority="BTC",
    )
    moto = AND(cond("accumulator_for_electric_motorcycle"), cond("vehicle_parts_procedure"))
    source = "BXD49.26:T3.R85 BXD45.26:p7.l27 BXD45.26:p10.l3 HNBXD80.26:p255 HNBXD80.26:p256 HNBXD80.26:p264 HNBXD80.26:p265 HNBXD80.26:p266 HNBXD80.26:p267 HNBXD80.26:p268 BXD71.25:p299"
    r = add(
        "moto_parts",
        "Đăng ký kiểm tra ắc quy dùng cho mô tô điện, xe gắn máy điện",
        "TECHNICAL_CONFORMITY",
        "IMPORT",
        "BGTVT54.24",
        "seg3.p247",
        "Đối chiếu đúng loại phụ tùng thuộc dòng 3, quy chuẩn QCVN 91:2024/BGTVT, nhánh cấp theo lô hoặc kiểu loại và hồ sơ điện tử. Xem riêng báo cáo thử nghiệm tại điểm e.",
        moto,
        "moto_battery",
        "SPECIALIZED",
        "APPLICATION",
        source,
        start="2026-07-01",
        authority="BXD",
    )
    delayed = "Trong 15 ngày làm việc kể từ ngày thông quan hoặc được phép đưa hàng về bảo quản theo điểm b khoản 2 Điều 10."
    for j, c, n in [
        (249, "parts_request", "Bản đăng ký kiểm tra chất lượng phụ tùng nhập khẩu"),
        (250, "parts_information", "Thông tin phụ tùng và ảnh chụp theo kiểu loại"),
        (251, "parts_cop", "Thông báo kết quả đánh giá COP đạt yêu cầu"),
        (252, "parts_invoice", "Hóa đơn thương mại kèm danh mục hàng hóa"),
        (253, "parts_entry", "Tờ khai nhập khẩu hoặc thông tin tờ khai điện tử"),
    ]:
        r.doc(
            c,
            n,
            "seg3.p" + str(j),
            role="SPECIALIZED_PROCEDURE",
            level="ITEM" if j in (250, 251) else "SHIPMENT",
            timing=delayed
            if j in (250, 253)
            else "Trước khi làm thủ tục cấp giấy chứng nhận."
            if j == 251
            else None,
            when=cond("parts_type_certification") if j == 251 else None,
            electronic="Hồ sơ điện tử ghi số và ngày, tháng, năm tờ khai."
            if j == 253
            else "Kiểm tra phương thức tại Điều 9.",
        )
    r = add(
        "moto_parts_test",
        "Báo cáo thử nghiệm phụ tùng nhập khẩu sau sửa đổi",
        "TECHNICAL_CONFORMITY",
        "IMPORT",
        "BXD45.26",
        "p10.l4",
        "Đối chiếu khoản 1 và 2 Điều 10 sau sửa đổi. Chỉ miễn thành phần báo cáo thử nghiệm khi đủ điều kiện.",
        moto,
        "moto_battery",
        "SPECIALIZED",
        "DOCUMENT",
        source + " BGTVT54.24:seg3.p259",
        authority="BXD",
    )
    r.doc(
        "parts_test",
        "Báo cáo thử nghiệm phụ tùng",
        role="SPECIALIZED_PROCEDURE",
        level="ITEM",
        timing="Trước khi làm thủ tục cấp giấy chứng nhận.",
        alt="Kiểm tra nhánh người được cấp báo cáo theo Nghị định 116/2017/NĐ-CP.",
    )
    r.exempt(
        "Phục vụ triệu hồi, sửa chữa, thay thế hoặc bảo hành đúng chủ thể.",
        cond("parts_authorized_service"),
        "p10.l9",
    )
    r.exempt(
        "Dưới 15 chiếc và có một trong ba căn cứ cùng kiểu loại.",
        AND(
            cond("parts_count_pieces", 15, "LESS_THAN"),
            OR(
                cond("same_type_part_tested_or_certified"),
                cond("same_type_part_on_certified_vehicle"),
                cond("same_type_part_foreign_test_or_cert"),
            ),
        ),
        "p10.l9",
    )
    auction = add(
        "sugar_bid",
        "Hồ sơ tham gia đấu giá hạn ngạch nhập khẩu đường",
        "RESTRICTED_GOODS",
        "IMPORT",
        "BCT11.22",
        "seg3.p77",
        "Xác minh thông báo của kỳ đấu giá, lập một túi hồ sơ niêm phong theo Điều 11. Phân biệt đường thô để tinh luyện với đường tinh luyện dùng trực tiếp làm nguyên liệu.",
        AND(
            cond("quota_auction"),
            OR(
                AND(cond("sugar_type", "RAW"), cond("refines_raw_sugar")),
                AND(cond("sugar_type", "REFINED"), cond("direct_production_input")),
            ),
        ),
        "sugar_auction",
        "PRE_TRADE",
        "APPLICATION",
        "seg3.p17 seg3.p18 seg3.p23 seg3.p24 seg3.p25 seg3.p76 seg3.p78 seg3.p79 seg3.p82",
    )
    for key_, label, a in [
        ("bid_ballot", "Phiếu bỏ giá theo mẫu, trong phong bì niêm phong riêng", "seg3.p78"),
        (
            "bid_registration",
            "Bản sao đăng ký kinh doanh, doanh nghiệp, đầu tư hoặc tương đương có xác nhận, đóng dấu của thương nhân",
            "seg3.p80",
        ),
        ("bid_deposit", "Bản sao có xác nhận và đóng dấu về nộp tiền đặt trước", "seg3.p81"),
    ]:
        auction.doc(
            key_,
            label,
            a,
            role="SPECIALIZED_PROCEDURE",
            level="BUSINESS_PARTY",
            timing="Trong đợt đấu giá được thông báo.",
        )
    la = AND(cond("origin_country", "LA"), cond("exporting_country", "LA"), cond("quota_scheme", "LAOS"))
    for g, name, p, more, test, act in [
        (
            "lao_tobacco",
            "Lá thuốc lá",
            29,
            "seg2.p19 seg2.p25",
            AND(cond("tobacco_production_or_processing_license"), cond("for_domestic_cigarette_production")),
            "Kiểm tra giấy phép nhập theo hạn ngạch và điều kiện giấy phép sản xuất hoặc chế biến, đối chiếu văn bản thay Nghị định 69/2018 và phân quyền hiện hành.",
        ),
        (
            "lao_rice",
            "Lúa gạo",
            30,
            "seg2.p21 seg2.p26",
            cond("rice_import_demand"),
            "Xác nhận lượng được trừ lùi tự động tại cơ quan hải quan. Dữ liệu chưa có số dư hạn ngạch.",
        ),
        (
            "lao_sugar",
            "Đường",
            31,
            "seg2.p22 seg2.p23 seg2.p27 BCT11.22:seg3.p23",
            OR(cond("direct_production_input"), cond("refines_raw_sugar")),
            "Kiểm tra đấu giá theo Thông tư 11/2022 và lượng trong hạn ngạch WTO của năm áp dụng.",
        ),
    ]:
        a = add(
            g + "_quota",
            name + " xuất xứ Lào và cách phân giao",
            "RESTRICTED_GOODS",
            "IMPORT",
            "BCT61.25",
            "seg2.p" + str(p),
            act,
            AND(la, test),
            g,
            "CUSTOMS" if p == 30 else "PRE_TRADE",
            "QUOTA",
            more + " seg2.p33 seg2.p34 ND206.25:seg3.p46 BCT48.26:p300 BCT48.26:p301",
        )
        if p == 29:
            a.doc(
                "lao_tobacco_permit",
                "Giấy phép nhập khẩu theo hạn ngạch đối với lá thuốc lá xuất xứ Lào",
                role="SPECIALIZED_PROCEDURE",
                level="BUSINESS_PARTY",
            )
            a.doc(
                "tobacco_qualification",
                "Giấy phép sản xuất sản phẩm thuốc lá hoặc chế biến nguyên liệu thuốc lá",
                "seg2.p25",
                role="ELIGIBILITY_PROOF",
                level="BUSINESS_PARTY",
            )
    lao_claim = AND(
        cond("origin_country", "LA"), cond("exporting_country", "LA"), cond("preference_scheme", "VN_LA")
    )
    lao_proof = AND(lao_claim, cond("meets_lao_origin_rules"), cond("direct_transport_satisfied"))
    a = add(
        "lao_proof",
        "Điều kiện xuất xứ trong Hiệp định thương mại Việt Nam và Lào",
        "ORIGIN_REQUIREMENTS",
        "IMPORT",
        "ND206.25",
        "seg3.p46",
        "Đối chiếu điều kiện vận chuyển trực tiếp và C/O mẫu S do cơ quan có thẩm quyền của Lào cấp cho các nhánh Điều 4, 5, 7.",
        AND(lao_claim, cond("within_articles_4_5_or_7")),
        stage="PREFERENCE",
        typ="DOCUMENT",
        sources="seg3.p44 seg3.p45 seg3.p48 seg3.p49",
    )
    a.doc(
        "co_form_s",
        "Giấy chứng nhận xuất xứ hàng hóa mẫu S",
        issuer="Cơ quan có thẩm quyền của Lào",
        level="SHIPMENT",
        role="PREFERENCE_PROOF",
    )
    for g, p, name, state, act, src in [
        ("lao_rice", 35, "Gạo trong hạn ngạch", "IN", "Đối chiếu điều kiện và xác nhận trừ lùi.", 36),
        ("lao_rice_above", 36, "Gạo vượt hạn ngạch", "OVER", "Kiểm tra nhánh Điều 5 khi đáp ứng Điều 8.", 35),
        (
            "lao_tobacco",
            38,
            "Lá thuốc lá trong hạn ngạch",
            "IN",
            "Kiểm tra điều kiện tại Điều 8 và yêu cầu của Bộ Công Thương.",
            39,
        ),
        (
            "lao_tobacco_above",
            39,
            "Lá thuốc lá vượt hạn ngạch",
            "OVER",
            "Đánh dấu loại trừ ưu đãi theo Hiệp định này cho phần vượt.",
            38,
        ),
        (
            "lao_sugar",
            41,
            "Đường trong hạn ngạch",
            "IN",
            "Kiểm tra Điều 8 và hạn ngạch khi tra biểu ưu đãi.",
            42,
        ),
        (
            "lao_sugar",
            42,
            "Đường vượt hạn ngạch",
            "OVER",
            "Rà soát loại trừ ưu đãi theo Hiệp định này cho phần vượt.",
            41,
        ),
        (
            "lao_eggs",
            29,
            "Nhóm trứng tại Phụ lục I",
            None,
            "Xem đồng thời Điều 5 và Điều 8, kiểm tra trường hợp so sánh ATIGA và MFN.",
            30,
        ),
        (
            "lao_no_preference",
            32,
            "Các dòng Phụ lục II ngoài lá thuốc lá",
            None,
            "Không gợi ý ưu đãi theo Hiệp định này. Đối chiếu chính xác danh mục loại trừ.",
            31,
        ),
    ]:
        test = lao_claim if p in (32, 39, 42) else AND(lao_proof, cond("co_form_s_valid"))
        if state:
            test = AND(test, cond("quota_position", state))
        add(
            g + "_" + str(p),
            name + " theo Hiệp định Việt Nam và Lào",
            "TARIFF_POLICY",
            "IMPORT",
            "ND206.25",
            "seg3.p" + str(p),
            act,
            test,
            g,
            "PREFERENCE",
            "TARIFF_REFERENCE",
            "seg3.p" + str(src) + " seg3.p27 seg3.p29 seg3.p30 seg3.p44 seg3.p45 seg3.p46 seg3.p48",
        )
    add(
        "lao_residual",
        "Tra diện ngoài ba phụ lục của Hiệp định Việt Nam và Lào",
        "TARIFF_POLICY",
        "IMPORT",
        "ND206.25",
        "seg3.p27",
        "Phải xác nhận độc lập rằng hàng nằm ngoài cả ba phụ lục và có đủ căn cứ Điều 8. Thiếu ánh xạ không chứng minh hàng nằm ngoài danh mục.",
        AND(lao_proof, cond("co_form_s_valid"), cond("confirmed_outside_lao_annexes")),
        stage="PREFERENCE",
        typ="TARIFF_REFERENCE",
        sources="seg3.p43 seg3.p46 seg3.p48",
    )
    add(
        "lao_transition",
        "Rà soát nộp thừa đối với tờ khai trước ngày Nghị định 206 có hiệu lực",
        "TARIFF_POLICY",
        "IMPORT",
        "ND206.25",
        "seg3.p49",
        "Rà ngày đăng ký gốc, toàn bộ điều kiện hưởng và mức đã nộp. Thực hiện đối chiếu sau khi Nghị định có hiệu lực.",
        AND(
            lao_claim,
            cond("registration_date", ["2025-02-24", "2025-07-14"], "BETWEEN"),
            cond("excess_duty_paid"),
        ),
        stage="POST_CLEARANCE",
        typ="CHECK",
        sources="seg3.p48 BCT61.25:seg2.p34",
    )
    glue = add(
        "wood_glue_conformity",
        "Công bố hợp quy keo dán gỗ",
        "TECHNICAL_CONFORMITY",
        "IMPORT",
        "BNNPTNT16.22",
        "seg5.p45",
        "Đối chiếu phạm vi keo và formaldehyde tự do, tổ chức thử nghiệm, phương thức chứng nhận, ghi nhãn và bao gói. Kiểm tra chuyển tiếp tại Điều 3.",
        cond("wood_adhesive"),
        "wood_glue",
        "MARKET",
        "CONFORMITY",
        "seg3.p16 seg5.p12 seg5.p46 seg5.p48 seg5.p50 seg5.p51 seg5.p54 seg5.p55 seg5.p65 seg5.p83 BNNPTNT22.23:seg2.p266",
    )
    glue.exempt(
        "Mẫu thử, hàng mẫu, triển lãm hội chợ, tạm nhập tái xuất hoặc quá cảnh theo 1.1.2.",
        IN("goods_purpose", "TEST_SAMPLE", "SAMPLE", "EXHIBITION_FAIR", "TEMPORARY_REEXPORT", "TRANSIT"),
        "seg5.p13",
    )
    glue.doc(
        "glue_declaration",
        "Bản công bố hợp quy keo dán gỗ",
        role="SPECIALIZED_PROCEDURE",
        level="PRODUCT_REGISTRATION",
    )
    glue.doc(
        "glue_method_5",
        "Giấy chứng nhận hợp quy keo theo phương thức 5",
        "seg5.p51",
        role="ELIGIBILITY_PROOF",
        level="PRODUCT_REGISTRATION",
        when=AND(cond("conformity_method", "5"), cond("iso_9001_2015_issuer_eligible")),
        validity="03 năm từ ngày ký. Kiểm tra điều kiện của nhà sản xuất và giám sát.",
    )
    glue.doc(
        "glue_method_7",
        "Giấy chứng nhận hợp quy keo theo phương thức 7",
        "seg5.p55",
        role="ELIGIBILITY_PROOF",
        level="SHIPMENT",
        when=cond("conformity_method", "7"),
        validity="Chỉ có giá trị cho từng lô tương ứng.",
    )
    for risk, vi, a, b, how in [
        ("high", "cao", "p92", "p29", "Chứng nhận của tổ chức được Bộ Xây dựng chỉ định."),
        (
            "medium",
            "trung bình",
            "p93",
            "p30",
            "Chứng nhận hoặc tự đánh giá dựa trên kết quả thử nghiệm đủ điều kiện tại điểm b khoản 2 Điều 12.",
        ),
    ]:
        g = "building_" + risk
        r = add(
            g + "_declaration",
            "Công bố hợp quy vật liệu xây dựng rủi ro " + vi,
            "TECHNICAL_CONFORMITY",
            "IMPORT",
            "BXD41.26",
            a,
            how
            + " Xác nhận quy chuẩn tương ứng đã có hiệu lực, thủ tục và hồ sơ trước khi lưu thông. Xử lý sản phẩm chế tạo riêng theo nhánh riêng.",
            AND(
                cond("building_material"),
                cond("corresponding_qcvn_effective"),
                cond("project_specific_manufacture", False),
            ),
            g,
            "MARKET",
            "CONFORMITY",
            b + " p32 p33 p49 p50 p70 p90 p94 p95 p124 p126 p127 p131",
        )
        r.doc(
            "building_declaration",
            "Bản công bố hợp quy vật liệu xây dựng",
            "p95",
            role="SPECIALIZED_PROCEDURE",
            level="PRODUCT_REGISTRATION",
            alt=how,
        )
        r.exempt(
            "Không phải thực hiện lại công bố khi đủ căn cứ tại Điều 86 Nghị định 37/2026 và khoản 4 Điều 8.",
            AND(cond("already_declared"), cond("article_86_no_repeat_confirmed")),
            "p70",
        ) if risk == "medium" else None
        cert = add(
            g + "_method2",
            "Vật liệu xây dựng rủi ro " + vi + " theo phương thức 2 từ QCVN 16:2026/BXD",
            "TECHNICAL_CONFORMITY",
            "IMPORT",
            "BXD89.26",
            "2.p27.l38" if risk == "high" else "2.p27.l41",
            "Đối chiếu phạm vi ISO 9001 của cơ sở nước ngoài và phương thức được phép theo từng sản phẩm. Rà chứng nhận cũ, ngày lấy mẫu, yêu cầu mới hoặc thay đổi và mốc riêng của vật liệu san lấp.",
            AND(
                cond("qcvn_16_2026_requirement_due"),
                cond("conformity_method", "2"),
                cond("foreign_manufacturer_iso9001_in_scope"),
            ),
            g,
            "SPECIALIZED",
            "CONFORMITY",
            "p1.l45 p2.l3 p2.l7 p2.l11 p2.l13 p2.l29 p3.l3 2.p27.l3 2.p27.l14 2.p27.l32 BXD41.26:" + a,
        )
        cert.doc(
            "construction_method_2",
            "Giấy chứng nhận hợp quy vật liệu xây dựng theo phương thức 2",
            role="ELIGIBILITY_PROOF",
            level="PRODUCT_REGISTRATION",
            validity="Tối đa 01 năm, giám sát từng lô nhập."
            if risk == "high"
            else "Tối đa 03 năm. Hai lần giám sát liên tiếp cách nhau tối đa 12 tháng.",
        )
    add(
        "building_check",
        "Kiểm tra chất lượng vật liệu xây dựng nhập khẩu rủi ro cao",
        "QUALITY_INSPECTION",
        "IMPORT",
        "BXD41.26",
        "p68",
        "Kiểm tra thẩm quyền Sở Xây dựng, hồ sơ theo Điều 83 Nghị định 37/2026 và chế độ miễn, giảm. Xem thêm quy định bảo vệ môi trường với các dòng có dấu **.",
        AND(cond("building_material"), cond("high_risk_quality_procedure")),
        "building_high",
        "SPECIALIZED",
        "CHECK",
        "p29 p64 p66 p67 p69 p70 p71 p127 p148 p149 ND37.26:p938",
    ).exempt(
        "Miễn kiểm tra đúng đối tượng được xác nhận theo Điều 86. Giảm kiểm tra cần xét riêng.",
        cond("article_86_full_waiver_confirmed"),
        "p70",
    )
    add(
        "building_fill_transition",
        "Yêu cầu kỹ thuật mới đối với ba vật liệu san lấp",
        "TECHNICAL_CONFORMITY",
        "IMPORT",
        "BXD89.26",
        "p3.l3",
        "Chỉ áp dụng mốc này cho yêu cầu kỹ thuật mới thuộc số 4, 5, 6 Bảng 1 và phụ lục C, D, E. Các yêu cầu khác xét riêng.",
        AND(cond("used_as_fill"), cond("new_fill_technical_requirements")),
        "building_fill",
        "MARKET",
        "CONFORMITY",
        "p1.l45 p2.l7 p2.l11 2.p27.l14 BXD41.26:p149",
        start="2028-07-01",
    )
    add(
        "ad26_inquiry",
        "Điều tra PET từ Trung Quốc, vụ AD26",
        "TRADE_REMEDIES",
        "IMPORT",
        "QDBCT3334",
        "p1.ocr23",
        "Theo dõi thông báo và quyết định tiếp theo. Xác minh dạng hàng, mật độ, độ nhớt và xuất xứ. Thời kỳ điều tra là kỳ thu thập dữ liệu, không phải thời gian áp thuế.",
        AND(
            cond("origin_country", "CN"),
            cond("pet_form_in_notice"),
            cond("viscosity_ml_per_g", 78, "AT_LEAST"),
            cond("density_g_per_cm3", [1.3, 1.4], "BETWEEN"),
        ),
        "ad26",
        "MONITOR",
        "INVESTIGATION",
        "p1.ocr24 p1.ocr25 p1.ocr26 p1.ocr29 p4.ocr16 p4.ocr17 p4.ocr18 p4.ocr19 p4.ocr20 p4.ocr21 p4.ocr22 p4.ocr25 p4.ocr26 p7.ocr18",
    )
    pt = add(
        "paint_import",
        "Sơn nhập khẩu thuộc quy chuẩn giới hạn hàm lượng chì",
        "TECHNICAL_CONFORMITY",
        "IMPORT",
        "BCT37.26",
        "p20.ocr3",
        "Khi đưa ra thị trường Việt Nam, kiểm tra quy chuẩn, công bố hợp quy và đánh giá theo phương thức 1 với hàng nhập khẩu. Đối chiếu lộ trình tại Bảng 1 của quy chuẩn gốc. Phải rà đúng sản phẩm, phương pháp thử và thời điểm.",
        AND(cond("paint_for_vietnamese_market"), cond("paint_qcvn_08_scope")),
        "lead_paint",
        "MARKET",
        "CONFORMITY",
        "p2.ocr24 p2.ocr26 p2.ocr37 p19.ocr18 p19.ocr19 p19.ocr25 p19.ocr41 p19.ocr42 p19.ocr44 p20.ocr4 p20.ocr10 p20.ocr14 p20.ocr16 p20.ocr17 p20.ocr18 p20.ocr19 p20.ocr31",
    )
    pt.doc(
        "paint_conformity",
        "Bản công bố hợp quy đối với sơn",
        "p20.ocr15",
        role="SPECIALIZED_PROCEDURE",
        level="PRODUCT_REGISTRATION",
        electronic="Cơ sở dữ liệu quốc gia về tiêu chuẩn, đo lường, chất lượng.",
        alt="Nộp trực tiếp hoặc bưu chính khi hạ tầng chưa đáp ứng hoặc xảy ra sự cố kỹ thuật theo quy định.",
    )
    for num, title, loc in [
        (1, "Thuốc độc và nguyên liệu độc làm thuốc", 14),
        (2, "Dược chất gây nghiện", 17),
        (3, "Dược chất hướng thần", 20),
        (4, "Tiền chất dùng làm thuốc", 23),
        (5, "Thuốc, dược chất thuộc danh mục chất cấm trong một số lĩnh vực", 26),
        (6, "Chất phóng xạ sử dụng trong ngành y tế", 30),
        (7, "Dược chất và bán thành phẩm", 33),
        (8, "Thuốc đơn thành phần dược chất", 36),
        (9, "Thuốc phối hợp", 39),
        (10, "Vắc xin", 42),
        (11, "Dược liệu làm thuốc", 45),
        (12, "Chất chiết xuất từ dược liệu và tinh dầu làm thuốc", 48),
        (13, "Thuốc cổ truyền và thuốc dược liệu", 51),
        (14, "Mỹ phẩm", None),
    ]:
        test = cond("cosmetic_product") if num == 14 else cond("human_medicinal_use")
        code = "health_list_" + str(num)
        r = add(
            code,
            "Danh mục " + str(num) + " · " + title,
            "COSMETICS_MANAGEMENT" if num == 14 else "PHARMACEUTICAL_MANAGEMENT",
            "BOTH",
            "BYT09.24",
            "p2.ocr" + str(loc) if loc else "p3.ocr1",
            "Đối chiếu tên, dạng dùng, thành phần và mục đích với đúng dòng. Tra theo pháp luật hải quan khi phân loại khác nhau. Việc có mã không tự xác lập nghĩa vụ xin phép.",
            test,
            code,
            "CUSTOMS",
            "CLASSIFICATION",
            "p2.ocr3 p2.ocr4 p2.ocr5 p2.ocr7 p3.ocr4 p3.ocr6 p3.ocr8 p3.ocr9 p3.ocr19 p3.ocr21 p3.ocr23 p3.ocr25 p3.ocr27",
        )
        if num != 14:
            r.exempt(
                "Tá dược, vỏ nang và hàng ngoài phạm vi dùng làm thuốc cho người theo khoản 2 Điều 1.",
                cond("excluded_excipient_or_capsule_shell"),
                "p2.ocr3",
            )
        if num == 14:
            r.exempt(
                "Đối chiếu từng dòng nếu sản phẩm được cấp số đăng ký hoặc cấp phép nhập khẩu là thuốc.",
                cond("specific_medicine_exclusion_in_cosmetics_row"),
                "p201.ocr1",
            )
    add(
        "health_unlisted",
        "Thông báo cho Bộ Y tế về hàng chưa có trong danh mục",
        "PHARMACEUTICAL_MANAGEMENT",
        "BOTH",
        "BYT09.24",
        "p3.ocr11",
        "Khai mã theo pháp luật hải quan. Sau thông quan, kiểm tra trách nhiệm gửi văn bản cho đơn vị chuyên môn thuộc Bộ Y tế. Không tự kích hoạt vì dữ liệu nhận dạng thiếu.",
        AND(OR(cond("human_medicinal_use"), cond("cosmetic_product")), cond("confirmed_unlisted_in_byt09")),
        stage="POST_CLEARANCE",
        typ="NOTIFICATION",
        sources="p3.ocr12 p3.ocr13 p3.ocr14 p3.ocr15 p3.ocr16 p3.ocr17",
    ).doc(
        "health_unlisted_notice",
        "Văn bản gửi Bộ Y tế về thuốc, nguyên liệu hoặc mỹ phẩm chưa được liệt kê",
        "p3.ocr15",
        role="SPECIALIZED_PROCEDURE",
        level="MULTIPLE_ITEMS",
        issuer="Tổ chức, cá nhân xuất khẩu, nhập khẩu",
        timing="Sau thông quan.",
    )
    for prior, family, source, im, ex, validity in [
        (True, "QH54.14", "p13.l3 p13.l4 p13.l11 p13.l15 p13.l17 p13.l21", "p13.l9", "p13.l5", "p13.l13"),
        (False, "QH11.26", "p57 p58 p59 p68 p71 p246 p248", "p70", "p69", "p60"),
    ]:
        era = "2014" if prior else "2027"
        start = None if prior else "2027-03-01"
        end = "2027-03-01" if prior else None
        obj = "tờ khai" if prior else "hồ sơ"

        def time_rule(label, title, direction, loc, action, cond_tree):
            add(
                "filing_" + label + "_" + era,
                title,
                "GENERAL_CUSTOMS",
                direction,
                family,
                loc,
                action,
                cond_tree,
                stage="CUSTOMS",
                typ="TIME_LIMIT",
                sources=source,
                start=start,
                end=end,
            )

        time_rule(
            "import",
            "Thời hạn nộp " + obj + " nhập khẩu",
            "IMPORT",
            im,
            "Đối chiếu ngày hàng đến cửa khẩu với ngày nộp "
            + obj
            + ". Xét trường hợp nộp trước ngày đến hoặc trong 30 ngày kể từ ngày đến. Kiểm tra thủ tục áp dụng riêng.",
            cond("standard_customs_dossier"),
        )
        for express, hours in [(True, 2), (False, 4)]:
            desc = "chuyển phát nhanh" if express else "theo diện thông thường"
            time_rule(
                "express" if express else "export",
                "Thời hạn nộp " + obj + " xuất khẩu " + desc,
                "EXPORT",
                ex,
                "Đối chiếu thời điểm tập kết, địa điểm đã thông báo và giờ phương tiện xuất cảnh. Nhánh "
                + desc
                + " có mốc chậm nhất "
                + str(hours)
                + " giờ trước khi xuất cảnh.",
                AND(cond("standard_customs_dossier"), cond("express_delivery_service", express)),
            )
        time_rule(
            "validity",
            "Thời hạn dùng tờ khai đã đăng ký",
            "BOTH",
            validity,
            "Rà khoảng 15 ngày kể từ ngày đăng ký để sử dụng tờ khai làm thủ tục. Tách mốc này khỏi ngày nộp và ngày hàng đến.",
            AND(cond("standard_customs_dossier"), cond("declaration_registered")),
        )
    for limit, first, last, line in [(600, "2026-07-01", "2027-07-01", 6), (90, "2027-07-01", None, 11)]:
        add(
            "paint_lead_review_" + str(limit),
            "Kiểm tra kết quả thử chì trong sơn trên " + str(limit) + " ppm",
            "TECHNICAL_CONFORMITY",
            "IMPORT",
            "BCT51.20",
            "p6.ocr" + str(line),
            "Tín hiệu cần rà khi kết quả thử vượt giới hạn theo Bảng 1. Đối chiếu thời điểm lưu thông, phương pháp thử và ngày bắt đầu của quy chuẩn. Bằng giới hạn không kích hoạt cảnh báo vượt ngưỡng.",
            AND(
                cond("paint_for_vietnamese_market"),
                cond("paint_qcvn_08_scope"),
                cond("market_window_confirmed"),
                cond("lead_content_ppm", limit, "GREATER_THAN"),
            ),
            "lead_paint",
            "MARKET",
            "TECHNICAL_CHECK",
            "p1.ocr36 p5.ocr47 p6.ocr2 p6.ocr4 p6.ocr8 p6.ocr9 p6.ocr11 p6.ocr12 BCT37.26:p19.ocr18 BCT37.26:p19.ocr19 BCT37.26:p20.ocr31",
            start=first,
            end=last,
        )
    return out
