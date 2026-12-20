"""Explicit research dispositions, including the cells without any scoped candidate."""

from normalization.build import *
from functools import lru_cache

DIRECTIONS = ("IMPORT", "EXPORT")
PRIORITY_DOMAINS = {
    "PROHIBITED_GOODS",
    "TRADE_REMEDIES",
    "CHEMICAL_MANAGEMENT",
    "IMPORT_LICENSE",
    "EXPORT_LICENSE",
    "TAX_APPLICABILITY",
}
CASES = [
    (
        "SEPARATOR",
        "HIGH",
        "85079092",
        "BXD49.26",
        "moto_parts",
        "Vách ngăn có cùng nhóm 85.07 với ắc quy, nhưng không phải ắc quy hoàn chỉnh.",
        "Phạm vi quy chuẩn phụ thuộc sản phẩm thực nhập.",
        "Yêu cầu nhầm chứng nhận hoặc bỏ sót quản lý riêng của bộ phận.",
        "Tấm ngăn nhập rời hoặc bộ phận đi theo bộ hoàn chỉnh.",
        "Đối chiếu vật liệu, mô tả kỹ thuật và quy cách đóng gói. Giữ ngoài tập ắc quy hoàn chỉnh khi nhập rời.",
        "Có văn bản quản lý riêng nào áp cho tấm ngăn nhập rời đúng vật liệu và công dụng này?",
    ),
    (
        "TRADE_MODE",
        "HIGH",
        "85071092",
        "ND292.26",
        "transit_ban",
        "Phụ lục V ghi ắc quy đã sử dụng trong phạm vi giao dịch cụ thể.",
        "Mã hàng không cho biết hàng mới hay đã qua sử dụng.",
        "Nhầm kinh doanh tạm nhập tái xuất với xuất khẩu thông thường.",
        "Xuất thông thường, kinh doanh tạm nhập tái xuất hoặc chuyển khẩu.",
        "Đọc hợp đồng và tuyến vận chuyển cùng Điều 13, kiểm tra điều kiện loại trừ.",
        "Có dữ kiện nào cho thấy giao dịch thuộc diện chuyển khẩu hoặc kinh doanh tạm nhập tái xuất hàng đã dùng?",
    ),
    (
        "EPR",
        "HIGH",
        "85071095",
        "ND110.26",
        "battery_epr",
        "Xác định chủ thể chịu trách nhiệm và lượng sản phẩm thực đưa ra thị trường trong nước.",
        "Chưa biết luồng kinh doanh, sản phẩm lắp kèm và phân bổ trách nhiệm.",
        "Tính trùng hoặc đưa báo cáo theo năm vào hồ sơ hải quan.",
        "Sản xuất để xuất khẩu, bán nội địa hoặc tích hợp trong thiết bị.",
        "Đọc Điều 4, 6 và 7, tách trách nhiệm theo kỳ của doanh nghiệp.",
        "Dữ liệu nào xác định lượng bán nội địa, lượng xuất và trách nhiệm của nhà cung cấp linh kiện?",
    ),
    (
        "HS_CROSSWALK",
        "HIGH",
        None,
        "BTTTT11.18",
        "it_old",
        "Mã sản phẩm CNTT ở danh mục cũ chưa có chứng cứ tương quan 8 số.",
        "Có thể tách, gộp hoặc thay đổi phạm vi.",
        "Bỏ sót hoặc gán sai cấm nhập.",
        "Giữ mã cũ hoặc nối theo bảng tương quan có xác nhận.",
        "Xác minh bản tương quan cấp quốc gia và hiệu lực cho thời điểm giao dịch.",
        "Dùng bảng tương quan 8 số nào cho hồ sơ trước mốc 2027?",
    ),
    (
        "FOOD_TIME",
        "HIGH",
        None,
        "NQ15.26",
        "food_standard",
        "Cơ chế kiểm tra thực phẩm phụ thuộc việc tạm ngưng và điều kiện chấm dứt.",
        "Cần rà pháp luật mới, điều khoản chuyển tiếp và ngày hồ sơ.",
        "Chọn nhầm chế độ kiểm tra hoặc miễn.",
        "Áp nhánh tiếp tục theo NĐ15 hoặc chế độ mới có đủ điều kiện.",
        "Rà Điều 1, 2 NQ15 trước khi xác nhận ở ngày cụ thể.",
        "Đã có đủ văn bản làm chấm dứt tạm ngưng cho ngày, loại hàng và hồ sơ đang xét chưa?",
    ),
    (
        "AGRO_CHECK",
        "HIGH",
        None,
        "BNNPTNT01.24",
        "agro_pre",
        "Cột kiểm dịch, chất lượng và an toàn thực phẩm bị tách khi đọc bảng nhiều phần.",
        "Bãi bỏ một phần chỉ liên quan kiểm tra chất lượng.",
        "Nhầm thời điểm kiểm tra và loại chứng từ.",
        "Còn kiểm dịch, an toàn thực phẩm hoặc chuyển sang quản lý theo mức rủi ro.",
        "So dòng và dấu đánh trên bản công bố với TT27 và TT44 năm 2026.",
        "Với từng dòng có nhiều dấu đánh, nghĩa vụ nào còn giữ trước hoặc sau thông quan?",
    ),
    (
        "AD20",
        "HIGH",
        None,
        "QDBCT1959",
        "ad20",
        "Phạm vi AD20 phụ thuộc quy cách, nước xuất xứ, nhà sản xuất và các quyết định rà soát.",
        "Chưa khép kín chuỗi quyết định về miễn trừ và thay đổi.",
        "Xác định sai biện pháp phòng vệ.",
        "Nằm trong diện, ngoài phạm vi mô tả hoặc có miễn trừ còn hiệu lực.",
        "Kiểm tra hồ sơ vụ việc và quyết định mới nhất theo ngày.",
        "Đã có quyết định điều chỉnh, miễn trừ hoặc biện pháp liên quan nào thay đổi phạm vi cụ thể?",
    ),
    (
        "AD25",
        "HIGH",
        None,
        "QDBCT2948",
        "ad_inquiry",
        "Quyết định khởi xướng điều tra mới là mốc theo dõi.",
        "Chưa xác nhận có biện pháp tạm thời hoặc chính thức ở kỳ tra cứu.",
        "Nhầm điều tra với phát sinh thuế.",
        "Đang điều tra, có quyết định áp dụng khác hoặc chấm dứt.",
        "Tra cứu quyết định tiếp theo của Bộ Công Thương.",
        "Tại thời điểm hỏi có quyết định riêng nào áp dụng cho sản phẩm và nhà sản xuất này?",
    ),
    (
        "FTA",
        "HIGH",
        None,
        "ND126.22",
        "atiga",
        "Chưa mã hóa toàn bộ tiêu chí xuất xứ cụ thể cho từng dòng ATIGA.",
        "Mã, nước gửi và C/O riêng lẻ chưa chứng minh đủ tiêu chí.",
        "Sai ưu đãi hoặc yêu cầu trùng chứng từ.",
        "Nộp C/O, chứng từ tự chứng nhận hợp lệ hoặc dữ liệu điện tử được chấp nhận.",
        "Đối chiếu tiêu chí theo mặt hàng, tuyến vận tải, thời kỳ và ngoại lệ.",
        "Cần xác minh quy tắc mặt hàng và hình thức chứng minh xuất xứ nào cho lô thực tế?",
    ),
    (
        "CHEMISTRY",
        "HIGH",
        None,
        "ND26.26",
        "chemical_permit",
        "Giấy phép và khai báo là hai thủ tục có ngoại lệ khác nhau.",
        "Hỗn hợp nhiều chất cần đối chiếu tên, mã CAS, nhóm và phần trăm khối lượng.",
        "Áp sai ngưỡng hoặc miễn nhầm cả hai thủ tục.",
        "Từng hoạt chất thuộc nhóm khác nhau, hoặc hóa chất trong sản phẩm được loại trừ.",
        "Rà hồ sơ thành phần theo từng chất và đối chiếu Điều 6, 21.",
        "Có quy tắc chuyên ngành nào về cộng gộp hoặc cách xác nhận tỷ lệ từng hoạt chất với hỗn hợp này?",
    ),
    (
        "COSMETICS",
        "HIGH",
        None,
        "BYT06.11",
        "cosmetic_notice",
        "Chưa khép kín lịch sử sửa đổi và cơ chế xuất trình phiếu công bố.",
        "Mỹ phẩm, dược phẩm và mẫu thử khác nhau về thủ tục.",
        "Thiếu hoặc yêu cầu thừa phiếu công bố.",
        "Lưu hành thông thường hoặc sử dụng đặc biệt.",
        "Bổ sung căn cứ hiện hành và xác minh cơ chế nộp qua hệ thống.",
        "Cơ quan hải quan hiện kiểm tra số tiếp nhận theo kênh nào và với trường hợp nào cần xuất trình?",
    ),
    (
        "ELECTRONIC",
        "MEDIUM",
        None,
        "BTC121.25",
        "im_invoice",
        "Cùng một chứng từ có thể được nộp, xuất trình, lưu giữ hoặc trao đổi điện tử.",
        "Tình trạng tích hợp phụ thuộc kênh và đơn vị tiếp nhận.",
        "Buộc tải lên trùng tài liệu.",
        "Nộp bản giấy, dữ liệu điện tử hoặc xuất trình theo yêu cầu.",
        "Kiểm tra từng hình thức và thời điểm trước khi sinh danh sách.",
        "Bằng chứng nào xác nhận cơ quan đã nhận dữ liệu điện tử để loại bước nộp trùng?",
    ),
    (
        "USED_PARTS",
        "HIGH",
        None,
        "BCT48.26",
        "used_parts",
        "Bộ phận đã sử dụng có thể không có dòng mã riêng trong danh mục.",
        "Sản phẩm gốc, công dụng và ngoại lệ có thể thay đổi kết quả.",
        "Bỏ sót trường hợp hạn chế hoặc mở rộng lệnh cấm.",
        "Bộ phận của hàng thuộc danh mục hoặc linh kiện đa dụng.",
        "Phân biệt tình trạng hàng và sản phẩm gốc theo ghi chú Phụ lục I.",
        "Chứng cứ nào đủ để nối một linh kiện đa dụng với sản phẩm thuộc danh mục?",
    ),
    (
        "ORIGIN_AUTO",
        "MEDIUM",
        None,
        "BTC33.23",
        "origin_control",
        "Phụ lục V dùng tên ô tô thuộc Chương 87 kèm loại trừ.",
        "Nhóm mã chỉ giúp tìm kiếm, không bao phủ mọi cấu hình xe.",
        "Thiếu căn cứ xuất xứ hoặc yêu cầu nhầm.",
        "Ô tô thuộc phạm vi, cấu hình được loại trừ hoặc nhóm khác.",
        "Xác nhận loại xe thực tế và sửa đổi theo thời điểm.",
        "Có nhóm và cấu hình xe nào ngoài các nhóm đã sàng lọc cần bổ sung?",
    ),
    (
        "MOTO_REPORT",
        "MEDIUM",
        None,
        "BXD45.26",
        "moto_parts_test",
        "Nhánh dưới 15 chiếc yêu cầu thêm căn cứ cùng kiểu loại.",
        "Cần phân biệt số lượng hàng, lượng mẫu và sản phẩm đã được chứng nhận.",
        "Yêu cầu sai báo cáo thử nghiệm.",
        "Đủ bằng chứng cùng kiểu loại, thuộc diện dịch vụ được miễn hoặc cần báo cáo.",
        "Đối chiếu Điều 25 và chứng cứ kiểu loại, tách phần được miễn.",
        "Chấp nhận những tài liệu đối chiếu kiểu loại nào và tính số lượng theo lô hay theo hồ sơ?",
    ),
]


def issues(b):
    bycode = {r["rule_code"]: r for r in b.rules.values()}
    cases = CASES.copy()
    cases.append(
        (
            "PAINT_SCOPE",
            "HIGH",
            None,
            "BCT37.26",
            "paint_import",
            "Sơn có thể đồng thời thuộc diện quản lý của nhiều ngành.",
            "Mã 3209.10.90 xuất hiện ở danh mục sơn và sơn tường dạng nhũ tương, mục tiêu của mỗi quy chuẩn khác nhau.",
            "Có thể bỏ sót một bộ chỉ tiêu hoặc yêu cầu trùng chứng từ.",
            "Cùng sản phẩm đáp ứng hai phạm vi hoặc chỉ một phạm vi theo công dụng.",
            "Đối chiếu thành phần, mô tả thương mại, công dụng và quy chuẩn của từng bộ.",
            "Khi nào có thể dùng chung kết quả thử hoặc chứng từ hợp quy giữa hai thủ tục?",
        )
    )
    cases.extend(
        [
            (
                "LAO_LIMIT",
                "HIGH",
                None,
                "BCT61.25",
                "lao_rice_quota",
                "Thời hạn nêu tại danh mục tổng hợp và văn bản thực hiện song phương khác nhau.",
                "Thông tư 48 ghi đến hết 31/12/2030. Thông tư 61 và Nghị định 206 kết thúc ngày 24/02/2030.",
                "Áp ưu đãi sau thời hạn của căn cứ cụ thể.",
                "Danh mục quản lý có thể còn hiệu lực khi chính sách riêng hết kỳ.",
                "Giữ riêng ba khoảng. Dừng gợi ý ưu đãi sau 24/02/2030 và yêu cầu kiểm tra văn bản kế tiếp.",
                "Phương án xử lý từ 25/02/2030 có căn cứ thực hiện mới nào?",
            ),
            (
                "LAO_PERMIT",
                "HIGH",
                None,
                "BCT61.25",
                "lao_tobacco_quota",
                "Thủ tục cấp phép nhập lá thuốc lá còn viện dẫn văn bản cũ.",
                "Điều 4 dẫn Nghị định 69/2018 và Thông tư 12/2018, cần xử lý sau 05/09/2026.",
                "Có thể dùng sai mẫu hoặc sai thẩm quyền.",
                "Hồ sơ chuyển tiếp hoặc hồ sơ mới theo cơ chế thay thế.",
                "Đối chiếu Điều 21 Thông tư 48/2026, Nghị định 292/2026 và hồ sơ phân giao của kỳ.",
                "Mẫu, cơ quan xử lý và nhánh chuyển tiếp nào dùng cho lô theo hạn ngạch này?",
            ),
            (
                "CONSTRUCTION",
                "HIGH",
                None,
                "BXD89.26",
                "building_fill_transition",
                "Chứng nhận cũ và phép thử mới có thể cùng liên quan một lô.",
                "Phải xác định phần thay đổi theo từng yêu cầu kỹ thuật và thời điểm lấy mẫu.",
                "Bỏ sót đánh giá bổ sung hoặc yêu cầu thử lại quá mức.",
                "Giữ kết quả cũ, đánh giá bổ sung, hoặc áp thời gian chuyển tiếp riêng.",
                "Đối chiếu từng chỉ tiêu, biên bản lấy mẫu, công trình và hiệu lực chứng nhận.",
                "Chỉ tiêu nào được sử dụng lại và bộ bằng chứng nào chứng minh ngày lấy mẫu?",
            ),
            (
                "WOOD_GLUE",
                "MEDIUM",
                None,
                "BNNPTNT16.22",
                "wood_glue_conformity",
                "Ô mã dùng chung cho nhiều loại keo dán gỗ.",
                "Phân loại theo thành phần và công dụng trong Phụ lục A, cần xét cả cơ chế quản lý mới.",
                "Yêu cầu sai chứng nhận cho keo dùng vào mục đích khác.",
                "Sản phẩm thuộc phạm vi, hàng mẫu được loại trừ hoặc keo có công dụng khác.",
                "Đối chiếu phiếu kỹ thuật, mô tả loại keo và mục 1.1 trước khi xác nhận.",
                "Tài liệu nào đủ chứng minh công dụng và điều kiện phương thức 5 hoặc 7?",
            ),
        ]
    )
    cases.extend(
        [
            (
                "LITHIUM_SCOPE",
                "HIGH",
                "85076031",
                "BKHCN36.26",
                "ict_lithium_phone",
                "Mục II.6 Phụ lục II nêu nhiều thiết bị ở tiêu đề, cột mô tả nói về điện thoại và loại pin dự phòng.",
                "Trang tệp PDF 111 của Công báo 405 ghi cả 8507.60.31 và 8507.60.10. Mã thứ hai không có trong danh mục chuẩn đang dùng.",
                "Mở rộng nhầm tới pin máy tính, pin dự phòng hoặc bỏ sót pin điện thoại.",
                "Phạm vi theo mô tả cụ thể, đính chính mã hoặc tương quan theo phiên bản.",
                "Không thay 8507.60.10 bằng mã lân cận. Kiểm tra văn bản đính chính, hướng dẫn và ghi chú (5).",
                "Cần áp dụng mô tả và mã nào cho pin rời máy tính, điện thoại và máy tính bảng?",
            ),
            (
                "WIFI_INTEGRATION",
                "HIGH",
                "85176251",
                "BKHCN36.26",
                "wifi_24_power",
                "Bộ phát Wi-Fi và hàng tích hợp có thể cùng được mô tả bằng chức năng vô tuyến.",
                "Cách áp dụng ghi chú (1), (2), (12), (13) phụ thuộc chức năng chính, băng tần và quy chuẩn.",
                "Nhầm diện chứng nhận, tự đánh giá hoặc phạm vi tạm ngưng yêu cầu thử.",
                "Thiết bị thu phát độc lập, bộ phận tích hợp hoặc thiết bị phòng nổ.",
                "Đối chiếu hồ sơ kỹ thuật từng băng và chế độ của hàng chính trước khi lập hồ sơ.",
                "Chứng cứ nào xác định EIRP, chức năng chính và phương thức đánh giá của từng quy chuẩn?",
            ),
            (
                "VEHICLE_SCOPE",
                "MEDIUM",
                None,
                "BXD69.25",
                "vehicle_energy_index",
                "Phụ lục I dùng tên phương tiện, không công bố mã trong bảng.",
                "Nhiều phân nhóm còn chứa xe có cấu hình khác nhau.",
                "Sót xe hoặc áp nhầm thủ tục dán nhãn cho hàng đã dùng.",
                "Ô tô con, mô tô hai bánh, xe gắn máy hai bánh hoặc phương tiện ngoài danh mục.",
                "Kiểm tra đăng kiểm, số bánh, kiểu loại, tình trạng và quy định chuyển tiếp.",
                "Dùng tiêu chuẩn phân loại nào để khóa phạm vi xe ngoài những mô tả đã gợi ý?",
            ),
            (
                "MEDICINAL_PURPOSE",
                "HIGH",
                "04090000",
                "BYT09.24",
                "health_list_11",
                "Mật ong dạng lỏng có mặt ở danh mục dược liệu, dòng 223, trang tệp 167.",
                "Tên và mã chưa xác định mục đích làm thuốc.",
                "Có thể áp nhầm yêu cầu quản lý dược cho hàng thực phẩm hoặc ngược lại.",
                "Sử dụng làm thuốc, thực phẩm hoặc mục đích khác.",
                "Xem hồ sơ công dụng, tiêu chuẩn sản phẩm và điều khoản loại trừ.",
                "Chứng cứ nào đủ để xác nhận lô hàng được dùng làm dược liệu?",
            ),
            (
                "BYT_SCOPE",
                "HIGH",
                None,
                "BYT09.24",
                "health_list_7",
                "Một số ô ghi đến phân nhóm, bị thiếu đuôi hoặc viết dính. Ví dụ trang 25, 44, 45, 63 và 120.",
                "Không rõ có chủ ý bao trùm toàn phân nhóm hay cần đính chính.",
                "Có thể gán sai mã hoặc bỏ sót sản phẩm.",
                "Phạm vi cấp nhóm, nhiều mã trong một ô hoặc lỗi in.",
                "Tra bản đính chính và hướng dẫn phân loại. Giữ nguyên biểu thức, chưa mở rộng.",
                "Với từng dòng trên, mã nào và mô tả nào được cơ quan quản lý xác nhận?",
            ),
            (
                "BYT_UNLISTED",
                "MEDIUM",
                None,
                "BYT09.24",
                "health_unlisted",
                "Chưa tìm thấy dòng trong dữ liệu có thể do thiếu chứng cứ.",
                "Điều 3 phân biệt hàng chưa nằm trong danh mục với khác biệt khi phân loại.",
                "Kích hoạt nhầm yêu cầu thông báo sau thông quan.",
                "Ngoài danh mục, sai mã hoặc còn thiếu dữ kiện về sản phẩm.",
                "Kiểm tra toàn văn và công dụng trước khi khai confirmed_unlisted_in_byt09.",
                "Đơn vị chuyên môn nào xác nhận và tiếp nhận văn bản cho từng loại sản phẩm?",
            ),
            (
                "PAINT_DATE",
                "HIGH",
                None,
                "BCT51.20",
                "paint_lead_review_90",
                "Ngày nhập khẩu có thể khác ngày đưa sản phẩm ra thị trường.",
                "Cần xác định lộ trình giới hạn chì và xử lý hàng tồn khi đổi ngưỡng.",
                "Có thể dùng sai mức đánh giá mẫu thử.",
                "Theo ngày đưa ra thị trường hoặc quy định chuyển tiếp áp dụng cho lô.",
                "Kiểm tra quy chuẩn gốc, sửa đổi và hồ sơ lưu thông của lô.",
                "Mốc nào chi phối đối với lô nhập trước 01/07/2027 nhưng lưu thông sau mốc này?",
            ),
            (
                "FILING_TRANSITION",
                "MEDIUM",
                None,
                "QH11.26",
                "filing_validity_2027",
                "Một hồ sơ đăng ký và sử dụng tại hai phía ngày 01/03/2027.",
                "Điều và đối tượng điều chỉnh thời hạn nộp thay đổi, có thủ tục riêng.",
                "Sai mốc thời gian hoặc dẫn sai điều.",
                "Đã đăng ký theo luật cũ hoặc phát sinh thao tác mới theo luật sửa đổi.",
                "Xem Điều 3, quy định chuyên biệt và hướng dẫn thi hành trước khi xử lý tự động.",
                "Dùng căn cứ nào cho từng thao tác của hồ sơ kéo dài qua ngày hiệu lực?",
            ),
        ]
    )
    for cas, page, num in [("10037-74-3", 12, 135), ("7746-08-4", 39, 634), ("10118-77-6", 83, 207)]:
        if "ND24.26" not in b.ok:
            continue
        cases.append(
            (
                "CAS_" + cas,
                "HIGH",
                None,
                "ND24.26",
                "chemical_permit",
                f"Mã CAS {cas} không đạt kiểm tra chữ số cuối ở dòng {num}, trang PDF {page}.",
                "Bản DOCX và PDF cho cùng chuỗi. Không được tự sửa theo tên hóa chất.",
                "Nhầm chất trong quá trình rà danh mục.",
                "Sai số in, bản đính chính hoặc chuỗi định danh cần làm rõ.",
                "Giữ nguyên bằng chứng, chặn tra cứu tự động theo mã sai, hỏi cơ quan chuyên môn.",
                f"Có bản đính chính hoặc xác nhận chính thức cho mã {cas} tại dòng {num} chưa?",
            )
        )
    for k, count in sorted(b.crosswalk.items()):
        if k == "BTTTT11.18":
            continue
        cases.append(
            (
                "EDITION_" + k,
                "HIGH",
                None,
                k,
                None,
                f"{count} tham chiếu không khớp tập tiền tố Phase 2A.",
                "Mã in, bố cục, phiên bản danh mục và đính chính có thể khác nhau.",
                "Sót yêu cầu khi tìm bằng mã hiện hành.",
                "Lỗi gõ, thay đổi danh mục hoặc mã dùng ở phiên bản khác.",
                "Xem hs_code_crosswalks và đối chiếu từng dòng với nguồn có thẩm quyền.",
                "Căn cứ chính thức nào xác nhận tương quan hoặc sửa các mã chưa khớp?",
            )
        )
    for code, prio, hs, k, rule, problem, ambiguity, impact, interp, resolution, question in cases:
        if k not in b.docs:
            continue
        r = bycode.get(rule, {})
        d = b.docs[k]
        b.add(
            "review_queue",
            issue_id=uid("ISSUE", code),
            priority=prio,
            record_id=b.inv.data[hs]["record_id"] if hs else None,
            document_id=d["document_id"],
            domain_id=r.get("domain_id") or domains(d["number"])[0],
            rule_version_id=r.get("rule_version_id"),
            conflict_type=code,
            problem_vi=problem,
            ambiguity_vi=ambiguity,
            impact_vi=impact,
            interpretations_vi=interp,
            resolution_vi=resolution,
            question_vi=question,
            supporting_url=d["url"],
            status="OPEN",
        )
    for gap in b.gaps:
        b.add(
            "review_queue",
            issue_id=uid("ISSUE", gap),
            priority="HIGH",
            record_id=None,
            document_id=None,
            domain_id=None,
            rule_version_id=None,
            conflict_type="UNPROFILED_REVISION",
            problem_vi="Chưa thể kế thừa bản quy tắc " + gap["rule"],
            ambiguity_vi=jsonstr(gap),
            impact_vi="Tạm dừng kết luận.",
            interpretations_vi="Bằng chứng thay đổi hoặc thiếu nguồn.",
            resolution_vi="Cập nhật địa chỉ và kiểm tra quy tắc trước khi khóa phiên bản mới.",
            question_vi="Bằng chứng mới có thay đổi phạm vi, điều kiện hoặc ngoại lệ không?",
            supporting_url=None,
            status="OPEN",
        )


def coverage(b):
    bydom = Counter()
    domains_summary = []
    chapters = []
    scope_gap = Counter()
    direct = set()
    review = set()
    condition = set()
    docset = set()
    outside = set()
    without_bases = set()
    bydir = defaultdict(set)
    for code, dom, dr in b.rollup:
        rs = b.rollup[code, dom, dr]
        direct.add(code)
        bydir[dr].add(code)
        if any(b.unresolved[r] for r in rs):
            condition.add(code)
        if any(b.rule_docs[r] for r in rs):
            docset.add(code)
        if any(b.rules[r]["rule_code"] not in ("mfn", "atiga") for r in rs):
            without_bases.add(code)
        if dom != "TARIFF_POLICY":
            outside.add(code)
        if rs & b.high or dom in PRIORITY_DOMAINS:
            review.add(code)
    docs_by = defaultdict(set)
    for k, doms in b.domains.items():
        for dom in doms:
            docs_by[dom].add(k)
    all_candidates = {}
    cells = Counter()
    flags = Counter()
    ch = defaultdict(Counter)
    all_status = Counter()

    @lru_cache(maxsize=32768)
    def arrays(rules):
        return jsonstr(rules), jsonstr(sorted({f for r in rules for f in b.unresolved[r]}))

    for dom in DOM:
        for dr in DIRECTIONS:
            by = Counter()
            specific = set()
            doc_codes = 0
            general = sorted(b.general[dom, dr])
            for c in b.inv.order:
                record = b.inv.data[c]["record_id"]
                candidates = tuple(sorted(b.rollup.get((c, dom, dr), ())))
                rules_json, missing = arrays(candidates)
                if candidates:
                    if dom in PRIORITY_DOMAINS or any(rid in b.high for rid in candidates):
                        st = "REQUIRES_EXPERT_REVIEW"
                        gap = "Rà soát mô tả, ngoại lệ, bản gốc và hiệu lực theo giao dịch."
                    elif dom == "TARIFF_POLICY":
                        st = "PARTIALLY_RESEARCHED"
                        gap = "Đã tìm thấy dòng biểu. Kiểm tra kỳ, sửa đổi, xuất xứ và ưu đãi."
                    else:
                        st = "INSUFFICIENT_INFORMATION"
                        gap = "Thiếu dữ kiện sản phẩm, điều kiện giao dịch hoặc xác nhận phạm vi."
                    specific.update(candidates)
                    doc_codes += int(any(b.rule_docs[r] for r in candidates))
                elif general:
                    st = "DISCOVERED"
                    gap = "Có quy tắc chung. Chưa có kết luận riêng cho mã và chiều này."
                else:
                    st = "NOT_RESEARCHED"
                    gap = "Chưa có ứng viên theo mã ở ô này. Cần rà danh mục và yêu cầu theo mô tả."
                if not candidates:
                    scope_gap[c[:2], dom, dr] += 1
                by[st] += 1
                all_status[st] += 1
                if candidates:
                    ch[c[:2]]["mapped_cells"] += 1
                b.add(
                    "hs_regulatory_coverage",
                    coverage_id="COV-" + compact_id(record, dom, dr, b.at),
                    record_id=record,
                    domain_id=dom,
                    trade_direction=dr,
                    reference_date=b.at,
                    research_status=st,
                    candidate_count=len(candidates),
                    applicable_count=0,
                    candidate_rules_json=rules_json,
                    applicable_rules_json="[]",
                    unresolved_conditions_json=missing,
                    last_research_on=b.at if candidates else None,
                    verification_status="NOT_VERIFIED",
                    gap_vi=gap,
                )
            domains_summary.append(
                dict(
                    domain_id=dom,
                    trade_direction=dr,
                    documents=len(docs_by[dom]),
                    inventory=len(b.inv.order),
                    mapped=len(b.inv.order) - by["NOT_RESEARCHED"] - by["DISCOVERED"],
                    codes_with_document_link=doc_codes,
                    active_scoped_rules=len(specific),
                    active_general_rules=len(general),
                    verified=0,
                    status_counts=dict(by),
                )
            )
    for chapter in sorted({c[:2] for c in b.inv.order}):
        codes = set(b.inv.prefix[chapter])
        chapters.append(
            dict(
                chapter_code=chapter,
                inventory=len(codes),
                mapped=len(codes & direct),
                import_candidates=len(codes & bydir["IMPORT"]),
                export_candidates=len(codes & bydir["EXPORT"]),
                outside_tariff=len(codes & outside),
                document_candidates=len(codes & docset),
                high_review=len(codes & review),
                mapped_cells=ch[chapter]["mapped_cells"],
                total_cells=len(codes) * 2 * len(DOM),
                verified=0,
            )
        )
    queue = [
        dict(
            chapter=c,
            domain_id=d,
            trade_direction=dr,
            unmapped_count=n,
            status="OPEN",
            priority="HIGH" if d in PRIORITY_DOMAINS or c == "85" else "NORMAL",
            method="Tra danh mục gốc, điều kiện và sửa đổi. Không coi ô trống là miễn.",
        )
        for (c, d, dr), n in sorted(scope_gap.items())
    ]
    write(b.root / "metadata/domain_coverage.json", domains_summary)
    write(b.root / "metadata/chapter_coverage.json", chapters)
    write(b.root / "metadata/research_queue.json", queue)
    return dict(
        inventory=len(b.inv.order),
        reviewed=len(direct),
        mapped=len(direct),
        unmapped=len(b.inv.order) - len(direct),
        import_mapped=len(bydir["IMPORT"]),
        export_mapped=len(bydir["EXPORT"]),
        outside_tariff=len(outside),
        excluding_mfn_atiga=len(without_bases),
        with_document_link=len(docset),
        high_review=len(review),
        unresolved_conditions=len(condition),
        verified=0,
        under_investigation=len(b.inv.order),
        mapped_cells=sum(x["mapped"] for x in domains_summary),
        total_cells=sum(all_status.values()),
        statuses=dict(all_status),
        chapters=len(chapters),
        domain_count=len(DOM),
        open_group_tasks=len(queue),
    )


def qa_metrics(b, counts, cv):
    configured = read(CFG / "documents.json")
    accessible = sum(s["availability"] == "REACHABLE" for s in b.reg)
    from connectors.public import DIRECT

    tested = (
        {s["source_id"] for s in b.reg if s["availability"] == "REACHABLE"}
        & (set(ADAPTERS) | set(DIRECT))
        & {d["source_id"] for d in b.ds}
    )
    scope_total = len(configured)
    scope_hit = len({d["number"] for d in b.ds} & {d["number"] for d in configured})
    within = sum(
        1
        for s in b.reg
        if s["availability"] == "REACHABLE"
        and 0
        <= (date.fromisoformat(b.at) - moment(s["checked_at"]).astimezone(TZ).date()).days * 24
        < policy()["stale_hours"]
    )
    n = cv["inventory"]
    r = counts["regulatory_rules"]
    m = counts["rule_hs_mappings"]
    docs = len(b.docs)
    sig = b.technical["SOURCE_ADDRESS_PASS"]
    dimensions = []

    def metric(code, title, x, y, scope, method, note, exclude="Ngoài phạm vi đã nêu"):
        dimensions.append(
            dict(
                metric_id=code,
                definition_vi=title,
                numerator=x,
                denominator=y,
                percent=round(x * 100 / y, 3) if y else None,
                scope_vi=scope,
                exclusions_vi=exclude,
                method_vi=method,
                limitations_vi=note,
            )
        )

    metric(
        "INVENTORY",
        "Mã có đủ ô trạng thái",
        n if cv["total_cells"] == n * 2 * len(DOM) else 0,
        n,
        NOM,
        "Đối chiếu khóa và tích mã × lĩnh vực × chiều.",
        "Có ô chưa đồng nghĩa đã rà nội dung.",
    )
    metric(
        "SOURCES",
        "Nguồn truy cập được",
        accessible,
        len(b.reg),
        "Nguồn được chọn",
        "Phản hồi và tiêu đề trang trong lần thử.",
        "Không chứng minh toàn bộ nội dung hoặc quyền dùng.",
    )
    metric(
        "DOCUMENTS",
        "Văn bản lấy được trong danh sách cấu hình",
        scope_hit,
        scope_total,
        "Hồ sơ định danh trong documents.json",
        "Đối chiếu tập số hiệu, tệp đã tải và biên nhận.",
        "Mẫu số do nghiên cứu chọn. Chưa biết tổng văn bản toàn quốc.",
        "URL bị chặn và văn bản chỉ mới phát hiện chưa nằm trong cấu hình",
    )
    metric(
        "PROVISIONS",
        "Khối đầu vào có bản đọc",
        counts["legal_provisions"] - b.counts["scan_gaps"],
        b.counts["input_blocks"],
        "Khối do bộ đọc tệp chính sinh",
        "Đếm nút cấu trúc sau nhận dạng và tách đoạn.",
        "Không đo độ chính xác các chữ, ranh giới hoặc phần bộ đọc có thể bỏ sót.",
        "Trang trắng, lớp hình không sinh văn bản, bản song song",
    )
    metric(
        "HS_MAP",
        "Mã có ít nhất một ứng viên trong kỳ",
        cv["mapped"],
        n,
        "Cả hai chiều gộp theo mã",
        "Nối khóa Phase 2A và kiểm tra khoảng ngày.",
        "Chịu ảnh hưởng lớn từ hai biểu thuế.",
    )
    metric(
        "NON_TARIFF",
        "Mã có ứng viên ngoài lĩnh vực biểu thuế",
        cv["outside_tariff"],
        n,
        "Hai chiều, không tính TARIFF_POLICY",
        "Đếm mã duy nhất.",
        "Có sàng lọc chương và điều kiện theo mô tả.",
    )
    metric(
        "CELLS",
        "Ô có ứng viên gắn mã",
        cv["mapped_cells"],
        cv["total_cells"],
        "Mỗi mã × lĩnh vực × chiều",
        "Đếm ô có tập quy tắc theo mã khác rỗng.",
        "Không tự trải quy tắc chung ra mọi mã.",
    )
    metric(
        "VERIFIED",
        "Mã có kết quả áp dụng được phê duyệt",
        0,
        n,
        "Theo ngày nghiên cứu",
        "Yêu cầu sự kiện duyệt chuyên môn có phạm vi cụ thể.",
        "Chưa có phê duyệt chuyên môn.",
    )
    metric(
        "DOCUMENT_LINK",
        "Mã có ứng viên gắn chứng từ",
        cv["with_document_link"],
        n,
        "Quy tắc có dòng chứng từ và liên kết HS trong kỳ",
        "Nối qua phiên bản quy tắc.",
        "Đây là phạm vi cần xem xét, không phải nghĩa vụ nộp.",
    )
    metric(
        "TRACE",
        "Quy tắc có chứng cứ phân giải được",
        sig,
        r,
        "Toàn bộ quy tắc ứng viên",
        "Đối chiếu địa chỉ trong bản nguồn đã khóa.",
        "Chưa xác nhận diễn giải hoặc phạm vi pháp lý.",
    )
    metric(
        "DATES",
        "Phiên bản có mốc bắt đầu tham khảo",
        sum(bool(v[0]) for v in b.versions.values()),
        docs,
        "Văn bản thu thập",
        "Đọc metadata và mốc sửa có căn cứ.",
        "Bản hợp nhất không tự có hiệu lực mới.",
    )
    metric(
        "TIME_VERIFIED",
        "Khoảng hiệu lực đã được thẩm định",
        0,
        docs,
        "Văn bản thu thập",
        "Yêu cầu kiểm tra toàn chuỗi, ngoại lệ và chuyển tiếp.",
        "Chưa có xác nhận thời gian độc lập của chuyên gia.",
    )
    metric(
        "CONNECTORS",
        "Nguồn có bộ kết nối đã lấy được hồ sơ",
        len(tested),
        len(b.reg),
        "Danh mục nguồn",
        "Có bộ kết nối lấy tệp thành công, kể cả URL cố định. ",
        "RSS cùng nguồn Công báo chỉ tính một lần.",
    )
    metric(
        "FRESHNESS",
        "Nguồn có lần kiểm tra thành công trong ngưỡng",
        within,
        len(b.reg),
        "Danh mục nguồn",
        "So ngày kiểm tra theo giờ Việt Nam với ngưỡng "
        + str(policy()["stale_hours"])
        + " giờ, làm tròn theo ngày.",
        "Chỉ đo tiếp cận trang. Thay đổi chưa xuất hiện trên nguồn vẫn có thể tồn tại.",
    )
    metric(
        "OPEN",
        "Mã còn phải nghiên cứu",
        cv["under_investigation"],
        n,
        "Tất cả nhóm và hai chiều",
        "Không có mã nào đã duyệt kín mọi phạm vi.",
        "Không biểu thị số vi phạm.",
    )
    metric(
        "REVIEW",
        "Quy tắc cần chuyên gia thẩm định",
        r,
        r,
        "Bộ quy tắc nghiên cứu",
        "Chưa có biên bản duyệt.",
        "Các câu hỏi ưu tiên được nhóm riêng.",
    )
    return dimensions


def export_snapshot(root, at=CUTOFF, work=WORK, docs=None, version=None):
    t = time.perf_counter()
    b = Build(root, at, work, docs).core()
    elapsed = time.perf_counter() - t
    issues(b)
    cv = coverage(b)
    cc = b.sink.close()
    if cc["hs_regulatory_coverage"] != len(b.inv.order) * 2 * len(DOM):
        raise ValueError("Incomplete matrix")
    dimensions = qa_metrics(b, cc, cv)
    info = b.root / "metadata"
    write(info / "quality_metrics.json", dimensions)
    write(
        info / "transcriptions.json",
        {h: x for h, x in read(CFG / "transcriptions.json", {}).items() if h in b.raw_hashes},
    )
    write(
        info / "inspected_pages.json",
        {h: x for h, x in read(CFG / "page_inspections.json", {}).items() if h in b.raw_hashes},
    )
    write(
        info / "profile_gaps.json",
        dict(
            unsupported=b.gaps,
            unlinked_scope_groups=sorted(set(b.all_groups) - set(b.by_group)),
            crosswalk_by_document=b.crosswalk,
            groups_needing_review=b.annex_gaps,
        ),
    )
    write(info / "source_inventory.json", b.reg)
    write(
        info / "source_lock.json",
        {k: {"number": d["number"], "snapshot": d["snapshot"], "known": k in b.ok} for k, d in b.docs.items()},
    )
    write(
        info / "temporal_policy.json",
        dict(
            date_range="[effective_from, effective_to)",
            time_range="[known_from, known_to)",
            timezone="Asia/Ho_Chi_Minh",
            interpretation_vi="Ngày đầu bao gồm, ngày cuối loại trừ. Ngày chưa xác minh không phải kết luận còn hiệu lực. Phải kiểm tra bảo lưu và các mốc riêng của từng điều.",
            missing_date_vi="Ngày bỏ trống biểu thị chưa xác định. Riêng văn bản hợp nhất không tự phát sinh ngày hiệu lực.",
        ),
    )
    write(
        info / "rights.json",
        dict(
            access="RESTRICTED_RESEARCH",
            public_files=[],
            redistribution="HOLD",
            commercial_reuse="UNCONFIRMED",
            primary_evidence=RIGHTS_EVIDENCE,
            explanation_vi="Tách quyền đối với văn bản, bản trình bày, dữ liệu tổng hợp, dịch vụ và quyền truy cập tự động. Chưa cấp phép tái phân phối hoặc khai thác thương mại. Tệp tải gốc lưu ngoài bộ xuất.",
        ),
    )
    sample_results = {}
    for code, dr in [("85079092", "IMPORT"), ("85071092", "EXPORT"), ("85071095", "EXPORT")]:

        def codes(direction):
            return sorted(
                {b.rules[rid]["rule_code"] for dom in DOM for rid in b.rollup.get((code, dom, direction), ())}
            )

        sample_results[code] = dict(
            direction=dr,
            reference_date=at,
            direct_candidates=codes(dr),
            comparison_direction="EXPORT" if dr == "IMPORT" else "IMPORT",
            comparison_candidates=codes("EXPORT" if dr == "IMPORT" else "IMPORT"),
            verified=[],
            scope_vi="Chỉ là ứng viên trực tiếp theo chiều và ngày tra cứu. Rà riêng thủ tục chung, phạm vi bằng mô tả, loại hình và phiên bản lịch sử.",
        )
    write(info / "sample_checks.json", sample_results)
    write(
        info / "facts_vi.json",
        {x.split("\t")[0]: x.split("\t")[1] for x in (CFG / "facts_vi.tsv").read_text("utf8").splitlines()[1:]},
    )
    if "BYT09.24" in b.ok:
        from parsers.grid import SIGNED_COPY, profile, inspected_codes, target

        if profile(work):
            write(
                info / "scanned_tables.json",
                dict(
                    source_sha256=SIGNED_COPY,
                    grid_signature=profile(work),
                    page_start=5,
                    page_end=203,
                    geometry_pages=sum(
                        bool(read(x).get("geometry", {}).get("ys"))
                        for x in target(SIGNED_COPY, work).glob("*.json")
                    ),
                    transcriptions=Counter(x["method"] for x in inspected_codes().values()),
                    page_notes_vi={
                        "21": "Dòng 59 nối từ trang 20, Vancomycin, các dạng khác, 3004.20.99.",
                        "22–24": "Đọc riêng nhóm 2844.",
                        "200": "Không thêm mã cho phần thành phần tiếp dòng.",
                        "201–203": "Mỹ phẩm, dòng 21 không ghi mã cụ thể.",
                    },
                    limits_vi="Bản sao từ nguồn tham khảo. Đã đọc cột mã ở những dòng có chỉ dấu bất thường. Văn bản OCR, chú thích, tên, mô tả và căn cứ pháp lý vẫn cần xác nhận. Chỉ tiêu không cho biết tỷ lệ chính xác của nhận dạng.",
                ),
            )
    hashes = checksum_tree(b.root)
    manifest = dict(
        dataset_version=version or VERSION,
        generated_at=b.start_time,
        research_cutoff=at,
        timezone="Asia/Ho_Chi_Minh",
        nomenclature_version=NOM,
        reference_hashes={
            "phase_2a": filehash(PHASE2A),
            "phase_1": filehash(P1_SOURCE),
            "dbml": digest(dbml()),
        },
        sources=[s["source_id"] for s in b.reg],
        source_inventory="metadata/source_inventory.json",
        schema_versions={
            "data": SCHEMA_VERSION,
            "condition": "1.0.0",
            "parser": PARSER,
            "xlsx_parser": SHEET_PARSER,
            "structure": STRUCTURE,
        },
        counts=cc,
        coverage=cv,
        metrics=dimensions,
        extraction=dict(b.counts),
        document_formats=b.formats,
        scope_cache=b.cache_stats,
        technical_checks=b.technical,
        scope_map_types=b.map_status,
        verification_status="STAGING_RESEARCH_ONLY",
        legal_approvals=0,
        licensing_class="INTERNAL_ONLY_NO_REDISTRIBUTION",
        active_monitoring=False,
        files=hashes,
        build_seconds=round(time.perf_counter() - t, 3),
        core_seconds=round(elapsed, 3),
    )
    write(b.root / "manifest.json", manifest)
    return manifest


if __name__ == "__main__":
    m = export_snapshot(WORK / "interim/full_test")
    print(m["coverage"], m["counts"], m["build_seconds"], flush=True)
