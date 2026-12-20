# ZEIKAN · Quy định xuất nhập khẩu theo mã HS

**Phase 2B · Bản 2026.12.20-r2 · Chốt nghiên cứu ngày 20/12/2026 theo giờ Việt Nam**  
**Hoàn thành phần kỹ thuật, cần thẩm định nghiệp vụ.** Sử dụng nội bộ. Chưa có bản pháp lý đã phê duyệt hoặc lịch giám sát đang hoạt động.

[Sổ rà soát](Regulatory_Knowledge_Base.xlsx) · [Bảng kê và mã kiểm tra](Regulatory_Dataset/manifest.json) · [Lược đồ quan hệ](Regulatory_Schema.dbml) · [Hướng dẫn chạy và khôi phục](Regulatory_Update_Pipeline/README.md)

## 1. Kết quả dùng được ngay

Có thể dùng **11.414 mã HS** để tìm căn cứ, duyệt phụ lục, hỏi thêm dữ kiện về hàng hóa và lập danh sách chứng từ **dự kiến**. Người duyệt cần chọn đúng chiều giao dịch, thời điểm, loại hình và mô tả cụ thể. Hiện có **0 quy tắc được phê duyệt** để tự quyết định nghĩa vụ.

| Nội dung đã kiểm tra | Kết quả tại mốc nghiên cứu |
|---|---|
| Nguồn và bằng chứng | 24 đầu mối, 15 truy cập được, 5 lấy được tài liệu thật. Thu 153 số hiệu và 261 tệp, kiểm tra định danh và toàn vẹn trên cả 153 hồ sơ. |
| Cấu trúc pháp lý | 210.791 nút, gồm 4.346 nút điều, 831 nút phụ lục và 96.592 nút bảng. 895 vị trí chứng cứ khác nhau trong 2.149 liên kết giữa quy tắc và điều khoản. |
| Điều kiện | 227 quy tắc ứng viên, 418 biểu thức điều kiện, 161 ngoại lệ. 153 dòng yêu cầu liên quan 117 loại chứng từ và 88 quy tắc. |
| Ánh xạ | 62.382 dòng qua các kỳ, gồm 61.064 dòng nằm trong khoảng ngày của bản nghiên cứu, 70 dòng đã qua kỳ và 1.248 dòng thuộc kỳ sau. |
| Mức bao phủ | 11.414 mã có liên kết nhập, 3.236 mã có liên kết xuất. Có 7.952 mã với ít nhất một liên kết ngoài lĩnh vực biểu thuế. Chỉ 32.348 trên 662.012 ô theo mã, lĩnh vực và chiều có ứng viên trực tiếp. |
| Phần cần làm tiếp | 37 câu hỏi nghiệp vụ, 5.425 nhóm công việc theo chương, lĩnh vực và chiều. Cả 11.414 mã còn phạm vi cần nghiên cứu hoặc điều kiện cần xác định. |
| Đối chiếu kỹ thuật | 1.053.636 dòng trong 31 bảng, 312 cột, 53 khóa ngoại, 177/177 ca kiểm thử đạt. Kết quả được kiểm tra lại trong môi trường Python sạch và nạp thử PostgreSQL cục bộ. |

**Điểm cần lưu ý khi đọc tỷ lệ 100 %.** Hai biểu thuế tạo liên kết rất rộng ở chiều nhập. Khi bỏ riêng hai nhánh `mfn` và `atiga` còn 8.803 mã có ứng viên. Khi bỏ cả lĩnh vực biểu thuế còn 7.952 mã. Tỷ lệ ô có liên kết trực tiếp chỉ đạt **4,886 %**. Một dòng trong danh mục thuế không đủ để kết luận về giấy phép, kiểm dịch hoặc danh sách hồ sơ của một lô cụ thể.

### Hướng dẫn đọc nhanh

1. Trong sổ Excel, bắt đầu ở `12_HS_Coverage`. Tìm mã dạng văn bản đủ tám chữ số. Xem tiếp `05_Regulatory_Domains` theo chiều nhập hoặc xuất và `07_HS_Mapping` theo quy tắc, kỳ, phạm vi.
2. Đọc điều kiện và ngoại lệ ở trang 09 và 10, rồi mới xem vai trò chứng từ ở trang 08. Tra điều khoản gốc từ trang 04, quan hệ tại trang 11. Kiểm tra mốc thời gian trước khi dùng biểu mẫu.
3. Nếu chưa có dòng ở trang 07, dùng [bộ truy vấn](Regulatory_Update_Pipeline/README.md) hoặc bảng `rule_hs_mappings`. Trang 07 là phần trích chọn. Nếu vẫn chưa có dòng, kiểm tra quy định chung, nhóm mô tả chưa có mã, tương quan danh mục và khoảng trống nguồn.
4. Dùng trang 15 để xử lý câu hỏi nghiệp vụ và trang 17 để bổ sung dữ kiện cần hỏi cho Phase 2C. Xem cách đo tại trang 16.

## 2. Phạm vi nguồn và chất lượng chứng cứ

### 2.1. Nguồn đã kết nối

| Nguồn | Hồ sơ thu được | Cách lấy và giới hạn |
|---|---:|---|
| [Công báo Chính phủ](https://congbao.chinhphu.vn/van-ban-dang-cong-bao.htm) | 122 | Trang văn bản, tệp thành phần, [RSS văn bản](https://congbao.chinhphu.vn/cac-van-ban-moi-ban-hanh.rss) và [RSS số Công báo](https://congbao.chinhphu.vn/cac-so-cong-bao-moi-dang.rss). Hai luồng thuộc cùng một nguồn. |
| [Cổng Văn bản Chính phủ](https://vanban.chinhphu.vn/) | 26 | Chỉ mục HTML, hồ sơ theo định danh, liên kết bản đính kèm. Kiểm tra riêng ngày ký, đăng và hiệu lực. |
| [Bộ Công Thương](https://moit.gov.vn/) | 3 | Theo dõi chỉ mục. Chọn quyết định đính kèm để đọc phạm vi từng vụ việc. Tin tức dùng làm đầu mối. |
| [QUACERT, bản quy chuẩn về chì trong sơn](https://quacert.gov.vn/static/string/2025/02/21/QCVN%2008%202020%20BCT.pdf) | 1 | Tệp PDF cố định. Cần rà soát sửa đổi và thời điểm áp dụng quy chuẩn. |
| [Bản sao Thông tư 09/2024/TT-BYT](https://suckhoedoisong.qltns.mediacdn.vn/324455921873985536/2024/7/25/thong-tu-09-2024-tt-byt-17218926792951076409205.pdf) | 1 | Bản sao từ nguồn tham khảo Sức khỏe và Đời sống. Giữ riêng trạng thái nguồn và cảnh báo OCR. Chưa đủ căn cứ thay bản chính thức. |

**Phát hiện trên chỉ mục và thu thập tài liệu là hai phép đếm riêng.** Lần làm mới trực tuyến ngày 20/12 kiểm tra 5 địa chỉ, ghi nhận 10 mục Công báo, 50 mục Cổng văn bản, 46 mục Bộ Công Thương và 50 mục mỗi RSS. Tổng cộng 206 lượt xuất hiện, 196 địa chỉ phân biệt trong sổ phát hiện, gồm cả tin tức và số Công báo. Lần so sánh cuối không có mục mới hoặc đổi trong 5 cửa sổ này. Không thể suy ra số văn bản mới trên toàn quốc từ số URL.

Danh sách nghiên cứu định danh riêng 153 số hiệu trong [cấu hình đầu vào](Regulatory_Update_Pipeline/config/documents.json), thu được 153/153. Nguồn gồm 15 luật, 42 nghị định, 73 thông tư, 10 quyết định, 3 nghị quyết và 10 bản hợp nhất. Tệp gốc gồm 116 DOC, 55 DOCX và 90 PDF. Chọn bản đọc chính theo từng phần để hạn chế đếm trùng giữa PDF và bản có thể chỉnh sửa. Mỗi tệp có địa chỉ ban đầu, địa chỉ sau chuyển hướng, dung lượng, thời điểm và SHA-256. Chưa xác định mẫu số toàn bộ văn bản có liên quan tại Việt Nam.

Ba đầu mối theo chủ đề còn lại từ Bộ Công Thương gồm thông tin về biện pháp tự vệ của Anh, rà soát của Hoa Kỳ và [đợt đấu giá đường bổ sung năm 2026](https://moit.gov.vn/tin-tuc/bo-cong-thuong-to-chuc-phan-giao-han-ngach-thue-quan-nhap-khau-duong-bo-sung-nam-2026-theo-phuong-thuc-dau-gia.html). Hai tin đầu cần tách theo thị trường đích. Thông báo về đường nêu kỳ nhận hồ sơ từ 11 đến 19/12/2026. Giữ kỳ này riêng với thủ tục chung trong [11/2022/TT-BCT](https://congbao.chinhphu.vn/van-ban/thong-tu-so-11-2022-tt-bct-37484.htm). Không tự chuyển hạn của một kỳ đấu giá thành nghĩa vụ cố định khi nhập đường.

### 2.2. Những nguồn cần xử lý riêng

- Trang của Hải quan, Bộ Tài chính, Cổng thông tin thương mại quốc gia, Cơ chế một cửa quốc gia, cơ quan chuyên ngành và các đầu mối quốc tế có trong [sổ 24 nguồn](Regulatory_Dataset/metadata/source_inventory.json). Mở được trang chỉ chứng minh khả năng truy cập ở lần thử. Ngoài năm bộ thu nói trên, chưa xác nhận tích hợp ổn định ở cấp hồ sơ.
- Bảy đầu mối chưa xác nhận qua HTTPS gồm Dịch vụ công, Bộ Y tế, Bộ Xây dựng, Cục Quản lý Dược, Cục An toàn thực phẩm, cổng FTA và đầu mối hóa chất. Có lỗi chứng chỉ hoặc kết nối quá hạn. Khi cần, lấy bản ký trên Công báo hoặc yêu cầu đầu mối cung cấp theo quyền hợp lệ. Không tắt xác minh TLS.
- [Dịch vụ tra cứu VBPL](https://ws.vbpl.vn/vbqppl.asmx?op=TimKiemVanBan) có mô tả giao thức. Chưa có kết nối được cấp quyền. [Thư Viện Pháp Luật](https://thuvienphapluat.vn/en/viewcontentleft.aspx?key=20) chỉ được xem xét ở khía cạnh dịch vụ và giấy phép. Chưa sử dụng dịch vụ thương mại để ban hành quy tắc.
- [Điều 15 trong văn bản hợp nhất Luật Sở hữu trí tuệ](https://congbaocdn.chinhphu.vn/180507251028987904/2026/10/6/470657-1791273236_v1_1791273883_signed.pdf#page=14) là một căn cứ để rà soát phạm vi quyền tác giả. Cần xem riêng điều kiện truy cập tự động, bản dịch, bản số hóa, cách tuyển chọn và quyền tái phân phối. [Chính sách dữ liệu](Regulatory_Dataset/metadata/rights.json) hiện để danh sách tệp công bố rỗng, giữ toàn bộ gói ở phạm vi nội bộ và chưa xác nhận quyền khai thác thương mại. Tệp gốc ở ngoài gói. Không kế thừa giấy phép của danh mục HS.

## 3. Từ văn bản đến điều kiện nghiệp vụ

### 3.1. Phương pháp và thời gian

Đọc quy định theo lĩnh vực, tách từng phạm vi và dòng phụ lục, sau đó nối tới tập mã chính thức của Phase 2A. Bước kiểm tra ngược duyệt các mã theo chương, lĩnh vực và hai chiều. Dữ liệu gốc của Phase 1 và 2A được đọc theo khóa đã có. Các thử nghiệm trên mã quan sát ở chứng từ chỉ giữ thông tin cần thiết để kiểm tra phạm vi. Không gửi chứng từ khách hàng tới dịch vụ ngoài.

- **Định danh và chứng cứ.** 153 hồ sơ có ngày ký, 125 có ngày công bố đã ghi nhận, 28 còn thiếu mốc công bố. 143 có mốc bắt đầu tham khảo. Mười bản hợp nhất được dùng để tra cứu, không sinh ngày hiệu lực độc lập. Định danh, toàn vẹn tệp và địa chỉ chứng cứ được kiểm bằng 686 bản ghi kỹ thuật. Việc này chưa chứng thực chữ ký số, tính còn hiệu lực của từng khoản hay cách diễn giải.
- **Hai trục thời gian.** Phạm vi ngày áp dụng dùng `[effective_from, effective_to)`. Thời điểm biết thông tin dùng `[known_from, known_to)`. Bao gồm mốc đầu và loại trừ mốc cuối. Ngày nghiệp vụ theo Việt Nam, thời điểm hệ thống lưu UTC. Ngày cuối trống có thể do chưa biết. Bộ dữ liệu hiện giữ một phiên bản thu nhận cho mỗi số hiệu. Khi cần tái dựng lịch sử kiến thức, mở đúng bản chụp và dùng cả hai tham số thời gian. Không suy đoán hiệu lực quá khứ từ bản mới.
- **Hiệu lực có giới hạn.** 12 phiên bản văn bản có ngày bắt đầu sau mốc nghiên cứu, 18 có sửa đổi cần kiểm tra phạm vi, 6 có mốc thay thế sắp tới. 15 quy tắc đặt cho kỳ sau, 2 đã qua khoảng ngày, 4 cần kiểm tra chuyển tiếp, 206 trong khoảng ngày tham khảo. Chưa có khoảng hiệu lực nào được chuyên gia xác nhận toàn bộ.
- **Dẫn chiếu và tác động.** 2.472 quan hệ gồm 2.422 viện dẫn và 50 quan hệ có kiểu thay đổi cụ thể. Các quan hệ sau gồm 28 sửa đổi, 6 bãi bỏ, 5 bãi bỏ một phần, 3 gia hạn, 3 thay thế, 2 đính chính, 2 tạm ngưng và 1 kế tiếp. Chúng cần được rà lại ở cấp điều khoản. Trong 203 sự kiện, 153 là quan sát nền và 50 là lịch sử dựng lại. Không dùng tổng này để báo số thay đổi mới phát hiện trong ngày.

### 3.2. Những điểm đã kiểm tra theo nghiệp vụ

| Tình huống | Xử lý trong cơ sở tri thức và chứng cứ cần xem |
|---|---|
| Hồ sơ hải quan chung | Đọc Điều 16 của [38/2015/TT-BTC](https://congbao.chinhphu.vn/van-ban/thong-tu-so-38-2015-tt-btc-9949.htm) cùng [121/2025/TT-BTC](https://congbao.chinhphu.vn/van-ban/thong-tu-so-121-2025-tt-btc-468755.htm). Hai chiều có nhánh tờ khai và hóa đơn riêng. Ví dụ, truy vấn `im_invoice` hỏi về nghĩa vụ thanh toán và trường hợp gia công trước khi giữ chứng từ. Đối chiếu thời hạn theo [11/2026/QH16](https://congbao.chinhphu.vn/van-ban/luat-so-11-2026-qh16-470446.htm) và bộ chỉ tiêu [176/2026/TT-BTC](https://vanban.chinhphu.vn/?docid=220636&pageid=27160) khi sang mốc 01/03/2027. |
| Chế độ quản lý ngoại thương | Đặt ranh giới 05/09/2026 giữa [69/2018/NĐ-CP](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-69-2018-nd-cp-26559.htm) và [292/2026/NĐ-CP](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-292-2026-nd-cp-470149.htm). Kiểm tra riêng Điều 64–65, ngày tiếp nhận hồ sơ, thời hạn giấy phép, CFS đã cấp và hướng dẫn chuyển tiếp. Xem thêm [48/2026/TT-BCT](https://congbao.chinhphu.vn/van-ban/thong-tu-so-48-2026-tt-bct-470460.htm). |
| **Nhập 85079092** | Mẫu vách ngăn ắc quy. Có năm nhánh trực tiếp tại ngày chốt, gồm hai nhánh biểu thuế và ba nhánh sàng lọc máy, thiết bị hoặc dây chuyền. Kiểm tra vật liệu, đóng gói, chức năng và tình trạng hàng trước khi dùng [56/2026/TT-BKHCN](https://congbao.chinhphu.vn/van-ban/thong-tu-so-56-2026-tt-bkhcn-470423.htm). Không gán mặc định yêu cầu cho ắc quy hoàn chỉnh hay phụ tùng mô tô. Xem [49/2026/TT-BXD](https://congbao.chinhphu.vn/van-ban/thong-tu-so-49-2026-tt-bxd-469975.htm) và [54/2024/TT-BGTVT](https://congbao.chinhphu.vn/van-ban/thong-tu-so-54-2024-tt-bgtvt-43669.htm). |
| **Xuất 85071092 và 85071095** | Mỗi mã có một nhánh trực tiếp ở chiều xuất tại mốc tra cứu. `transit_ban` cần loại hình kinh doanh tạm nhập tái xuất hoặc chuyển khẩu, tình trạng hàng và mô tả cụ thể ở Phụ lục V của [292/2026/NĐ-CP](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-292-2026-nd-cp-470149.htm). Thử với xuất trực tiếp hoặc hàng mới loại được nhánh này. Thủ tục chung và điều kiện khác vẫn cần kiểm tra. Tách riêng trách nhiệm tái chế, chủ thể và lượng đưa ra thị trường theo [110/2026/NĐ-CP](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-110-2026-nd-cp-469301.htm). |
| Giá trị và xuất xứ | [26/2023/NĐ-CP](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-26-2023-nd-cp-39522.htm) và [126/2022/NĐ-CP](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-126-2022-nd-cp-38868.htm) cung cấp đầu mối biểu thuế. Đối chiếu văn bản sửa đổi, năm, nơi xuất khẩu, xuất xứ thực, vận chuyển và chứng từ theo [33/2023/TT-BTC](https://congbao.chinhphu.vn/van-ban/thong-tu-so-33-2023-tt-btc-39571.htm). Tránh suy ra xuất xứ từ cảng giao hàng. Bộ này không tính số thuế phải nộp. |
| Kiểm dịch, nông nghiệp và thực phẩm | Giữ thông tin trước và sau thông quan trong [01/2024/TT-BNNPTNT](https://congbao.chinhphu.vn/van-ban/thong-tu-so-01-2024-tt-bnnptnt-41292.htm), kiểm tra riêng phần sửa đổi và bãi bỏ. Đối với [46/2026/NĐ-CP](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-46-2026-nd-cp-468886.htm), hiển thị cảnh báo tạm ngưng từ mốc 06/04/2026 theo [15/2026/NQ-CP](https://congbao.chinhphu.vn/van-ban/nghi-quyet-so-15-2026-nq-cp-469344.htm). Cần xác minh điều kiện kết thúc tạm ngưng và thủ tục chuyển tiếp tại ngày thực tế. |
| Dược và mục đích sử dụng | Mật ong `04090000` có thể xuất hiện trong danh mục có mục đích làm dược liệu. Nhánh `health_list_11` cần xác định công dụng. Khi dữ kiện chỉ rõ không dùng làm dược liệu, phép thử loại nhánh này. Nguồn đang là [bản sao cần đối chiếu](https://suckhoedoisong.qltns.mediacdn.vn/324455921873985536/2024/7/25/thong-tu-09-2024-tt-byt-17218926792951076409205.pdf). |
| Hóa chất và sơn | Đối chiếu tên, CAS, nhóm, hỗn hợp, hàm lượng và ngoại lệ theo [24/2026/NĐ-CP](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-24-2026-nd-cp-468796.htm) và [26/2026/NĐ-CP](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-26-2026-nd-cp-468804.htm). Với [QCVN 08:2020/BCT](https://quacert.gov.vn/static/string/2025/02/21/QCVN%2008%202020%20BCT.pdf), thử hai ngưỡng 600 và 90 ppm ở hai phía ngày 01/07/2027. Cần chọn mốc đưa ra thị trường và văn bản sửa đổi. Ngày đăng ký nhập khẩu tự nó chưa đủ. |
| Pin và thiết bị vô tuyến | Trong [36/2026/TT-BKHCN](https://congbao.chinhphu.vn/van-ban/thong-tu-so-36-2026-tt-bkhcn-469968.htm), đối chiếu pin rời, thiết bị sử dụng và pin dự phòng. Dòng in `8507.60.10` chưa có trong Phase 2A, giữ để rà tương quan. Với Wi-Fi, kiểm tra riêng từng băng tần, công suất bức xạ tương đương EIRP và điều kiện thiết bị phòng nổ. |
| Nhãn năng lượng | [69/2025/TT-BXD](https://congbao.chinhphu.vn/van-ban/thong-tu-so-69-2025-tt-bxd-468778.htm) có phạm vi theo loại phương tiện. Tập 54 mã gợi ý được giữ ở mức đối chiếu mô tả. Truy vấn mã không khớp như `87038012` không được nhận liên kết chỉ do lọc theo tên quy tắc. |
| Phòng vệ thương mại | Phân biệt quyết định có biện pháp [1959/QĐ-BCT](https://moit.gov.vn/tin-tuc/quyet-dinh-ap-thue-chong-ban-pha-gia-chinh-thuc-doi-voi-mot-so-san-pham-thep-can-nong-co-xuat-xu-tu-cong-hoa-nhan-dan-tr.html) với đầu mối điều tra AD25 [2948/QĐ-BCT](https://moit.gov.vn/tin-tuc/bo-truong-bo-cong-thuong-ban-hanh-quyet-dinh-dieu-tra-chong-ban-pha-gia-thep-khong-gi-can-nguoi-tu-trung-quoc-indoneisa-.html) và AD26 [3334/QĐ-BCT](https://moit.gov.vn/tin-tuc/cuc-phong-ve-thuong-mai-ban-hanh-ban-cau-hoi-chon-mau-danh-cho-nha-san-xuat-xuat-khau-nuoc-ngoai-trong-vu-viec-dieu-tra-.html). Trước khi xác định nghĩa vụ, cần kiểm tra quyết định áp dụng riêng, nước xuất xứ, sản phẩm, nhà sản xuất và trường hợp loại trừ. |

Ba mã quan sát ở chứng từ được tra tại ngày chốt để kiểm tra hướng liên kết. Đây là bài thử mô hình. Muốn tái lập hồ sơ gốc phải kiểm tra ngày của chính hồ sơ, văn bản có hiệu lực tại ngày đó và dữ kiện thực tế. Xem [kết quả hai chiều](Regulatory_Dataset/metadata/sample_checks.json).

### 3.3. Đọc phụ lục và đối chiếu mã

- Trong tệp chính có 2.878 trang PDF được xử lý và 854 trang có nhận dạng chữ cục bộ. Tài liệu Word được đếm theo khối nội dung. Chỉ số không cộng số trang quy đổi từ Word hay các bản PDF song song. Bộ đọc không còn trang mang cờ `SCAN` chưa xử lý. Vẫn có 90.832 nút cần đối chiếu bố cục, 34.043 nút cần rà nhận dạng. Thiếu lớp văn bản hoặc ranh giới dòng sai có thể làm mất chi tiết quan trọng.
- Riêng bản sao Thông tư 09/2024/TT-BYT có 4.634 dòng bảng và 199 tiêu đề bổ sung để giữ ngữ cảnh. Chúng đã nằm trong 210.791 nút. Trong 1.194 mục có đối chiếu ảnh, ghi nhận 1.176 mục kiểm tra chữ số, 12 cách viết rút gọn theo tiền tố chung, 1 chú thích và 5 trường hợp chưa giải được. Xem [nhật ký bảng quét](Regulatory_Dataset/metadata/scanned_tables.json). Không dùng số lượt đối chiếu làm tỷ lệ đúng của OCR.
- Có 1.361 bản ghi nhận diện CAS. Ba giá trị `10037-74-3`, `7746-08-4` và `10118-77-6` không đạt phép kiểm chữ số. Đã giữ nguyên bản đọc và loại khỏi truy vấn CAS chính xác. Cần văn bản đính chính hoặc xác nhận chính thức trước khi sửa.
- Trong 40.152 biểu thức phạm vi, 11.917 có dẫn phiên bản, 28.001 mới kiểm tra được sự tồn tại của mã trong danh mục đích, 145 theo mô tả và 89 cần đối chiếu phiên bản. Biểu thức chứa nhiều mã có thể đồng thời có mã khớp và mã vướng. [Bảng tương quan](Regulatory_Dataset/csv/hs_code_crosswalks.csv) giữ **93 dòng, 56 chuỗi mã nguồn khác nhau**, chưa gán mã thay thế. [Tương quan HS của WCO](https://www.wcoomd.org/en/topics/nomenclature/instrument-and-tools/hs-nomenclature-2022-edition/correlation-tables-hs-2017-2022.aspx?stf=1) hỗ trợ đối chiếu cấp quốc tế. Tách hoặc gộp dòng 8 số Việt Nam cần căn cứ ở cấp quốc gia.
- Trong 62.382 liên kết có 40.133 tham chiếu đúng mã, 19.099 ứng viên mở rộng theo phân cấp, 2.103 từ danh sách mã, 898 từ đối chiếu mô tả và 149 kết hợp điều kiện. Các nhãn này chỉ mô tả phương pháp. Không chuyển nhóm mô tả thành kết luận phân loại. Không tạo mã mới từ dãy số nguyên. Giữ phạm vi gốc, căn cứ mở rộng, điều kiện loại trừ, phiên bản và xác nhận cho từng dòng.

## 4. Độ phủ và thứ tự nghiên cứu tiếp

### 4.1. Phạm vi theo lĩnh vực

Mỗi chiều có mẫu số **11.414 mã**. Cột nhập và xuất đếm mã khác nhau có ít nhất một liên kết trong khoảng ngày. Cột cuối đếm quy tắc chung theo hai chiều, không trải chúng thành hàng nghìn nghĩa vụ riêng. Số văn bản có thể trùng giữa lĩnh vực. Mọi lĩnh vực đều có **0 kết quả áp dụng được phê duyệt**. Số 0 ở cột mã chỉ cho biết bộ dữ liệu chưa có liên kết trực tiếp ở chiều đó.

| Lĩnh vực | Văn bản | Mã nhập | Mã xuất | Quy tắc chung nhập / xuất |
|---|---:|---:|---:|---:|
| Thủ tục hải quan | 20 | 0 | 0 | 2 / 3 |
| Chính sách nhập khẩu | 7 | 283 | 0 | 0 / 0 |
| Chính sách xuất khẩu | 6 | 0 | 20 | 0 / 0 |
| Hàng cấm | 10 | 1.659 | 252 | 1 / 0 |
| Hàng hạn chế | 5 | 856 | 35 | 0 / 0 |
| Giấy phép nhập khẩu | 8 | 117 | 0 | 0 / 0 |
| Giấy phép xuất khẩu | 3 | 0 | 238 | 0 / 0 |
| Kinh doanh có điều kiện | 8 | 766 | 122 | 1 / 1 |
| Kiểm tra chuyên ngành | 5 | 1.736 | 0 | 0 / 0 |
| Kiểm tra chất lượng | 11 | 3.198 | 0 | 1 / 0 |
| Hợp quy và quy chuẩn kỹ thuật | 30 | 130 | 0 | 2 / 0 |
| An toàn thực phẩm | 13 | 1.061 | 0 | 5 / 0 |
| Kiểm dịch thực vật | 7 | 621 | 0 | 0 / 0 |
| Kiểm dịch động vật | 6 | 655 | 655 | 0 / 0 |
| Quản lý hóa chất | 15 | 1.467 | 892 | 1 / 1 |
| Môi trường và tái chế | 8 | 75 | 22 | 0 / 0 |
| Thiết bị y tế | 4 | 98 | 98 | 0 / 0 |
| Dược | 2 | 349 | 349 | 2 / 1 |
| Mỹ phẩm | 3 | 24 | 24 | 2 / 0 |
| Viễn thông và công nghệ số | 5 | 62 | 0 | 1 / 0 |
| Máy móc đã qua sử dụng | 4 | 2.212 | 0 | 0 / 0 |
| Hiệu suất và nhãn năng lượng | 4 | 54 | 0 | 4 / 0 |
| Xuất xứ hàng hóa | 8 | 937 | 0 | 6 / 1 |
| Biểu thuế và ưu đãi | 11 | 11.414 | 1.532 | 2 / 0 |
| Phòng vệ thương mại | 6 | 37 | 0 | 0 / 0 |
| Đối tượng, chế độ thuế | 17 | 85 | 0 | 0 / 0 |
| Miễn, giảm và ngoại lệ | 9 | 0 | 0 | 8 / 5 |
| Thành phần hồ sơ | 12 | 3 | 210 | 12 / 8 |
| Lĩnh vực khác | 0 | 0 | 0 | 0 / 0 |

Có 28 lĩnh vực gắn với văn bản. Nhóm `OTHER` được dự phòng. Trong 29 nhóm có 24 nhóm gắn trực tiếp với mã nhập và 13 nhóm gắn trực tiếp với mã xuất. Thủ tục chung, miễn giảm, quy định theo mục đích hoặc mô tả có thể áp dụng dù ô trực tiếp trống. Xem [58 dòng theo chiều](Regulatory_Dataset/metadata/domain_coverage.json) và [tổng hợp theo 96 chương có mã](Regulatory_Dataset/metadata/chapter_coverage.json).

### 4.2. Các mẫu số độc lập

| Chỉ tiêu | Tử số / mẫu số | Tỷ lệ | Giới hạn diễn giải |
|---|---:|---:|---|
| Mã có đủ ô trạng thái | 11.414 / 11.414 | 100,0 % | Có ô chưa đồng nghĩa đã rà nội dung. |
| Nguồn truy cập được | 15 / 24 | 62,5 % | Không chứng minh toàn bộ nội dung hoặc quyền dùng. |
| Văn bản lấy được trong danh sách cấu hình | 153 / 153 | 100,0 % | Mẫu số do nghiên cứu chọn. Chưa biết tổng văn bản toàn quốc. |
| Khối đầu vào có bản đọc | 210.791 / 210.791 | 100,0 % | Không đo độ chính xác các chữ, ranh giới hoặc phần bộ đọc có thể bỏ sót. |
| Mã có ít nhất một ứng viên trong kỳ | 11.414 / 11.414 | 100,0 % | Chịu ảnh hưởng lớn từ hai biểu thuế. |
| Mã có ứng viên ngoài lĩnh vực biểu thuế | 7.952 / 11.414 | 69,669 % | Có sàng lọc chương và điều kiện theo mô tả. |
| Ô có ứng viên gắn mã | 32.348 / 662.012 | 4,886 % | Không tự trải quy tắc chung ra mọi mã. |
| Mã có kết quả áp dụng được phê duyệt | 0 / 11.414 | 0,0 % | Chưa có phê duyệt chuyên môn. |
| Mã có ứng viên gắn chứng từ | 11.414 / 11.414 | 100,0 % | Đây là phạm vi cần xem xét, không phải nghĩa vụ nộp. |
| Quy tắc có chứng cứ phân giải được | 227 / 227 | 100,0 % | Chưa xác nhận diễn giải hoặc phạm vi pháp lý. |
| Phiên bản có mốc bắt đầu tham khảo | 143 / 153 | 93,464 % | Bản hợp nhất không tự có hiệu lực mới. |
| Khoảng hiệu lực đã được thẩm định | 0 / 153 | 0,0 % | Chưa có xác nhận thời gian độc lập của chuyên gia. |
| Nguồn có bộ kết nối đã lấy được hồ sơ | 5 / 24 | 20,833 % | RSS cùng nguồn Công báo chỉ tính một lần. |
| Nguồn có lần kiểm tra thành công trong ngưỡng | 15 / 24 | 62,5 % | Chỉ đo tiếp cận trang. Thay đổi chưa xuất hiện trên nguồn vẫn có thể tồn tại. |
| Mã còn phải nghiên cứu | 11.414 / 11.414 | 100,0 % | Không biểu thị số vi phạm. |
| Quy tắc cần chuyên gia thẩm định | 227 / 227 | 100,0 % | Các câu hỏi ưu tiên được nhóm riêng. |

[Chi tiết 16 phép đo](Regulatory_Dataset/metadata/quality_metrics.json) ghi riêng phạm vi, loại trừ, cách đo và giới hạn. Tỷ lệ nguồn, văn bản, nút trích xuất và liên kết HS dùng mẫu số khác nhau. Chưa có mẫu số quốc gia cho mọi văn bản, điều khoản, ngoại lệ hoặc loại hồ sơ.

Ma trận `hs_regulatory_coverage` có 11.414 × 29 × 2 = 662.012 dòng. Trạng thái theo từng ô gồm 401.253 chưa nghiên cứu, 228.411 đã phát hiện tài liệu hoặc nhánh chung, 12.946 rà một phần, 9.516 thiếu dữ kiện và 9.886 cần chuyên gia. Tại cấp mã có 5.716 mã nằm trong nhóm cần ưu tiên rà sâu. Trạng thái và điều kiện có thể khác giữa hai chiều. Không dùng giá trị rỗng để suy ra miễn hoặc được phép.

**Thứ tự xử lý đề xuất**

1. Rà 30 câu hỏi ưu tiên cao trong [37 câu hỏi](Regulatory_Dataset/csv/review_queue.csv), trước hết là điều kiện hàng mẫu, quy tắc cấm, giấy phép, chuyển tiếp, kiểm dịch, hóa chất và bằng chứng gốc. Bảy câu còn lại có mức trung bình.
2. Mở [hàng đợi nghiên cứu](Regulatory_Dataset/metadata/research_queue.json) để tiếp tục theo chương, lĩnh vực và chiều. Có 5.425 nhóm, gồm 1.188 nhóm ưu tiên cao, bao quát 629.664 ô chưa có liên kết. Đây là việc cần phân loại thêm, không hàm ý mọi tổ hợp đều có một quy định chuyên biệt.
3. Đối với phần đã có liên kết, duyệt căn cứ theo dòng và quan hệ sửa đổi. Ưu tiên các nhóm chưa có tương quan mã, quy định công bố nhưng chưa áp dụng và các trường hợp một mã có nhiều mô tả. [Các nhóm cần kiểm tra](Regulatory_Dataset/metadata/profile_gaps.json) tách riêng số lượt theo nguồn.
4. Mỗi kết luận cần ghi mã, phiên bản danh mục, chiều, ngày, loại hình, điều kiện, ngoại lệ, nguồn gốc, người duyệt và phạm vi quyết định. Chỉ xác nhận không có yêu cầu bổ sung khi đã khoanh rõ phạm vi tra cứu và đủ bằng chứng.

## 5. Dữ liệu và khả năng sử dụng với PostgreSQL

Bộ chuẩn để trao đổi là **Parquet** với kiểu dữ liệu, mã SHA-256 và bảng kê. Có thể nạp các bảng cần thiết vào PostgreSQL sau kiểm tra quyền và dung lượng. Sử dụng Excel để rà nghiệp vụ. Chưa ghi dữ liệu lên Neon hoặc hệ thống sản xuất.

| Thành phần | Mục đích và cách nối |
|---|---|
| Danh mục và chủ thể | 27 cơ quan, 24 nguồn, 29 lĩnh vực và 51 liên kết cơ quan với lĩnh vực. `hs_reference.record_id` và `node_id` giữ nguyên định danh Phase 2A. Chỉ lưu khóa, phân cấp, mã và thời gian cần nối. Mô tả tiếng Việt, tiếng Anh đọc tại danh mục gốc. |
| Chứng cứ pháp lý | `legal_documents` → `legal_document_versions` → `source_assets` và `legal_provisions`. Mỗi nút mang khóa logic, khóa phiên bản, địa chỉ tệp, quan hệ cha, nội dung và cách trích. Phụ lục, chú thích, bảng, khoản và điểm dùng chung cây. `legal_time_markers` giữ 1.475 tín hiệu thời gian cần đọc theo ngữ cảnh. |
| Chuỗi tham chiếu | `legal_relationships` giữ nguồn, đích, căn cứ, loại quan hệ và thời gian nếu xác định được. Khi văn bản A sửa B, cần rà đúng điều khoản B, các ngoại lệ và quy tắc liên quan. Không suy ra hết hiệu lực toàn bộ B. |
| Phạm vi hàng hóa | `scope_expressions` giữ nguyên văn và biểu thức đóng. `rule_scopes` nối nhiều quy tắc và phạm vi. `rule_hs_mappings` nối phiên bản quy tắc, phạm vi và `record_id`. Chiều giao dịch lấy từ quy tắc. Một dòng `BOTH` có thể tham gia hai ô. |
| Điều kiện, ngoại lệ và hồ sơ | `regulatory_rules` có `rule_id` và `rule_version_id` riêng, nối nhiều căn cứ qua `rule_sources`. `rule_conditions`, `rule_exceptions` và `document_requirements` tách kích hoạt, loại trừ và chứng từ. Điều kiện lồng dùng [JSON Schema](Regulatory_Dataset/metadata/condition.schema.json) và tập toán tử định trước. Thiếu trường không tự chuyển thành sai. |
| Nối tới tờ khai | Giữ 231 khóa thuộc tính Phase 1, 937 liên kết dự kiến để phân tích tác động và [279 dữ kiện cần định nghĩa](Regulatory_Dataset/metadata/facts_vi.json). Các liên kết hỗ trợ rà trường bị ảnh hưởng. Việc xác định ô nào trong chứng từ đầu vào cung cấp giá trị thuộc Phase 3. |
| Theo dõi và chất lượng | Bảng thay đổi, tác động, kiểm tra, nguồn, hàng đợi và độ phủ phục vụ kiểm toán. Sổ SQLite cục bộ giữ trạng thái cập nhật đang diễn ra, bản đã đưa vào chờ, bằng chứng duyệt và con trỏ hoạt động. |

**Phân biệt chức năng chứng từ.** Trong 153 dòng có 94 dòng dành cho thủ tục chuyên ngành và 31 dòng có vai trò nộp hải quan. Còn lại phục vụ miễn trừ, chứng minh điều kiện, ưu đãi, xuất trình, lưu giữ hoặc báo cáo. Phạm vi có thể là lô hàng, nhiều dòng hàng, sản phẩm, mặt hàng, doanh nghiệp, bên giao dịch, tờ khai hoặc hóa đơn. Nên nhóm theo cùng nghĩa vụ, đối tượng, thời hạn và phương án thay thế trước khi đề nghị người dùng chuẩn bị. Giữ nhiều căn cứ cho cùng chứng từ.

**Các tệp đi cùng nhau.** [Từ điển kỹ thuật](Regulatory_Dataset/metadata/schema.json) mô tả 312 cột, kiểu PostgreSQL, khóa và chỉ mục. Parquet có 31 bảng. Tám CSV là lát cắt thuận tiện cho người rà soát. Excel có 17 trang. Trang 04 hiển thị 895 vị trí chứng cứ của quy tắc. Trang 07 giữ 1.260/62.382 dòng, chọn một đại diện mỗi tổ hợp quy tắc, chương, kiểu và khoảng ngày, thêm mã ưu tiên và toàn bộ ba mã mẫu. Trang 12 gom theo mã, trang 14 gom 10.980 tác động thành 196 dòng. Cột `Last Verified` để trống khi chưa duyệt. Dấu ba chấm báo trích ngắn. Dùng Parquet và tệp gốc để đối chiếu chi tiết.

## 6. Cập nhật và xử lý sự cố

**Đã triển khai và thử tại máy cục bộ.** Lịch ở trạng thái tắt. Không có phiên bản hoạt động, công bố ra ngoài hoặc phê duyệt thật. [Quy trình vận hành](Regulatory_Update_Pipeline/README.md) mô tả đầy đủ cách chạy, giới hạn, kiểm tra và phục hồi.

1. Bộ thu so sánh chỉ mục và siêu dữ liệu, nhận tệp bằng HTTPS, xử lý ETag, thời điểm sửa và tải tiếp khi đủ bằng chứng. Tệp hỏng hoặc trang vắng không ghi đè xác nhận có hiệu lực.
2. Mỗi tài liệu được kiểm tra theo SHA-256, phiên bản bộ đọc và dấu vết đối chiếu. Chênh lệch được phân loại theo hình thức, điều khoản, sửa đổi, thời gian, ngoại lệ, chứng từ, danh sách và mô tả hàng. Nhãn từ thuật toán vẫn cần xác minh.
3. Khi chưa khoanh vùng, hệ thống chặn sử dụng lại kết quả liên quan. Sau phân tích, lần theo điều khoản, phạm vi, quy tắc, mã HS, nhóm hàng, chứng từ, ngoại lệ và trường tờ khai. Đánh dấu cả mục tìm kiếm, bộ đệm và định danh embedding nếu có. Việc cập nhật dấu vết này không đồng nghĩa đã sinh embedding.
4. Tài liệu ngoài cấu hình hoặc sửa đổi chưa đối chiếu được đưa vào hàng đợi. Cần đọc lại bản gốc, bổ sung trích dẫn và điều kiện, tạo phiên bản mới, kiểm thử và đưa vào chờ duyệt. Các đoạn không đổi được tái sử dụng. Một bản xuất mới vẫn ghi đủ bảng Parquet để người nhận có thể đọc độc lập.
5. Trước khi đổi con trỏ cục bộ, phải xác minh manifest, người duyệt, bằng chứng và phạm vi mã quy tắc. Có thể đặt ngày kích hoạt sau phê duyệt. Nếu giao dịch lỗi, bản hoạt động trước đó được giữ. Quay lui buộc rà lại các điểm chặn đã giải quyết. Chưa có hệ thống quản trị người dùng cho môi trường thật.

**Kết quả vận hành đo được.** Đồng bộ tăng dần dùng lại 153/153 hồ sơ. Lượt `once --offline --coverage` dùng lại 417 mục từ bộ nhớ đệm, không tải mới, không còn lỗi hoặc thay đổi chờ phân tích. Sổ xử lý có 3 sự cố đọc ban đầu đã khôi phục được, tách khỏi 37 vấn đề nghiệp vụ. Kết quả phân tích trực tiếp của lượt cuối là 0 thay đổi mới, 0 mã bị đánh dấu mới. Bảng tác động lịch sử gồm 10.524 liên kết theo nhóm HS, 210 theo phiên bản quy tắc, 139 theo chứng từ, 57 theo điều khoản và 50 theo văn bản. Đây là số quan hệ, có thể lặp đối tượng giữa các sự kiện.

**Lịch mẫu.** Lấy giờ Việt Nam, kiểm tra mỗi ngày, đối soát sau 7 ngày, kiểm tra độ phủ sau 30 ngày, cảnh báo nguồn quá 72 giờ. Tối đa 2 luồng, lô 100 hồ sơ, tối đa 480 yêu cầu cho một bộ thu, 3 lần thử, giãn tối thiểu 1,1 giây trên từng máy chủ. Chỉ ghi cảnh báo cục bộ. Cần xem lại tần suất cho từng nguồn trước khi vận hành. Không có bảo đảm cập nhật liên tục sau ngày chốt, nhất là nguồn cố định, cổng bị hạn chế, mục đã rời cửa sổ RSS và đính chính không có trong chỉ mục.

## 7. Kiểm thử và đối chiếu độc lập

| Loại kiểm tra | Kết quả quan sát và giới hạn |
|---|---|
| Trực tuyến | 5/5 bộ thu đã lấy được tệp thật. Ba chỉ mục HTML và hai RSS đọc thành công ở lần làm mới cuối. Chưa quan sát một thay đổi luật mới đi trọn vòng phê duyệt ngoài thực tế. Không dùng mô phỏng để tính số kết nối thành công. |
| Dữ liệu giả lập và kiểm thử cục bộ | **119 ca** ngoài nhóm bản xuất. Kiểm tra phân cấp và dãy mã, số 0 đầu, loại trừ, phép so sánh ngưỡng, thông tin thiếu, sai kiểu, khác chiều, điều kiện logic, thời gian, thêm văn bản, đổi mã, đổi phụ lục, lỗi tạm thời, đồng bộ lặp, ngắt quãng, lỗi đọc, lịch, đổi phiên bản và quay lui. |
| Bản xuất và tình huống đối chiếu | **58 ca** dựa trên dữ liệu đã xuất, có sử dụng dữ kiện giao dịch giả lập. Gồm vách ngăn và ắc quy, hai dải công suất, pin dự phòng, sơn, đường, mật ong, hóa chất, xuất xứ, thời gian chuyển tiếp, tra cứu, chứng cứ, tác động chọn lọc và bộ nhớ đệm cũ. |
| Tổng hồi quy | **177 đạt, 0 lỗi, 0 bỏ qua**. Đã cài lại 24 gói theo tệp khóa rồi chạy toàn bộ trong môi trường mới. Không cộng dồn số lần chạy lặp. Thử thêm 16 lệnh trên 10 dạng truy vấn. |
| Kiểm tra tĩnh | 55 tệp dữ liệu có mã kiểm tra trong manifest. Đối chiếu kiểu cột, khóa chính, khóa ngoại, khóa duy nhất, cặp phạm vi và quy tắc, khoảng ngày, địa chỉ nguồn, tập mã và tệp raw. Dựng lại phép nối độc lập cho cả 662.012 ô. Kiểm tra 93 dòng tương quan, không có mã nguồn còn vướng được dùng như ánh xạ thay thế. |
| DBML và PostgreSQL | Hai bộ đọc `dbml` và `dbmlv2` của `@dbml/core` cùng khớp 31 bảng, 312 tên cột, kiểu, cho phép trống, ghi chú, 53 cặp khóa ngoại và 76 chỉ mục phụ. Bản chuẩn ghi 12 CHECK dưới dạng chú thích để đọc được ở cả hai. Đã sinh biến thể có CHECK thực thi từ cùng nguồn và nạp tất cả bảng vào PostgreSQL 17.12 tạm, chỉ dùng socket riêng. 31 khóa chính, 26 chỉ mục duy nhất ngoài khóa chính, 53 khóa ngoại và 12 CHECK được xác nhận trong danh mục hệ thống. |
| Sổ nghiệp vụ | Đã mở lại 17 trang, kiểm tên, số dòng, bộ lọc, vùng cố định, khóa, tổng hợp, 32 liên kết nội bộ và 10.190 ô có liên kết HTTPS. Đã xem bản kết xuất tổng quan và các vùng mẫu. Kiểm cấu trúc liên kết không bảo đảm URL sẽ hoạt động về sau. |
| Đọc và xử lý thủ công | Đối chiếu bản ký ở các vị trí quan trọng, các mốc chuyển tiếp, dòng nghi ngờ trên ảnh, trường hợp số CAS sai và mã không có trong danh mục. Chưa đối chiếu thủ công từng ký tự trên toàn bộ số trang hoặc duyệt hết 62.382 liên kết. |
| Chưa kiểm thử | Chạy nền dài hạn, API có tài khoản, quy trình thẩm định thật, cổng khách hàng, phân quyền nhiều người, hiệu năng Neon, vector, triển khai từ xa, tự động khai hải quan và tính thuế. |

Các phát hiện đã sửa gồm liên kết theo mô tả bị lẫn vào truy vấn chỉ lọc theo tên quy tắc, mất lý do thiếu phiên bản HS khi truy vấn chứng từ, tái dùng chỉ mục khi tệp tham chiếu đã đổi và mất số 0 đầu trong ngữ cảnh ô gộp của phụ lục Excel. Lỗi ô gộp phát hiện bằng dữ liệu giả lập. Đợt này không có phụ lục XLSX trong 261 tệp tải. Đã kiểm tra lại các trường hợp này. Trường hợp chưa đủ thẩm quyền hoặc có mã chưa giải được vẫn giữ nguyên để rà soát.

## 8. Chi phí và lựa chọn kiến trúc

Số đo ở một máy phát triển cục bộ, không suy từ dung lượng tệp ra hóa đơn dịch vụ. MiB tính theo 1.048.576 byte.

| Hạng mục | Kết quả hoặc giả định |
|---|---|
| Truy cập mạng của bộ thu | 531 phản hồi HTTP và 39 lần lỗi không gắn với một phản hồi cùng lượt, URL và lần thử. Ước tính 570 lượt trong phần nhật ký yêu cầu đã lưu. Gồm cả thử lại và kiểm tra trang, không cộng trùng thông báo chặn. Chưa có tổng cho mọi công cụ nghiên cứu hoặc lượt tra cứu trước khi bật nhật ký. |
| Nguồn văn bản được định danh | 261 tệp, 596,54 MiB, chưa tính trang chỉ mục và bản tạm. Xử lý 153 hồ sơ. Không có phép đo trọn lượt tải từ mạng và OCR từ số 0. |
| Bản xuất | **46,45 MiB** (48.709.891 byte), gồm 44,39 MiB Parquet, 0,31 MiB CSV, 1,73 MiB siêu dữ liệu và manifest. |
| PostgreSQL 17.12 | **579,74 MiB** cho các quan hệ trong thử nghiệm, gồm 370,05 MiB bảng và 209,70 MiB chỉ mục. Thời gian tạo, nạp, phân tích và đo khoảng 25,79 giây. Không tính WAL, sao lưu, lịch sử nhánh, dung lượng trống hay chi phí dịch vụ. |
| Hai bảng lớn | Ma trận độ phủ 271,34 MiB, nút văn bản 211,52 MiB, đã tính chỉ mục của từng bảng. Nếu dung lượng hạn chế, giữ ma trận đầy đủ trong Parquet và chỉ nạp phần phục vụ truy vấn sau khi đo nhu cầu. |
| Tra cứu tại máy | Chỉ mục SQLite và FTS5 282,57 MiB, tạo lại được. Lượt thứ hai sử dụng lại chỉ mục. |
| Vector tùy chọn | Chưa tạo vector. Nếu dùng 768 phần tử float32 mỗi nút, riêng giá trị cần 2,62 MiB cho 895 đoạn dẫn chứng hoặc 617,55 MiB cho mọi nút. Chưa tính khóa, chỉ mục, phiên bản hay đoạn trùng. Chỉ triển khai khi có quyền dùng và đo được lợi ích. |
| Mô hình ngôn ngữ | Bộ thu và quy trình đồng bộ xác định dùng 0 lượt gọi, 0 token đầu vào và 0 token đầu ra. Công sức nghiên cứu, xây dựng và soạn thảo ngoài quy trình không nằm trong chỉ số này. Chưa có phép đo đáng tin cậy cho chi phí các phiên trợ lý. |
| Tăng dần | 3,5409 giây, dùng lại 153/153 hồ sơ và 412 mục HTTP đã lưu, không có yêu cầu mạng. Lượt một lần ngoại tuyến mất 3,532 giây cho đồng bộ và 2,105 giây kiểm tra dữ liệu theo bộ đếm từng bước. |
| Dựng lại | Khi có cache cấu trúc và phạm vi, xuất trong 8,758 giây. Lần xuất liền sau dùng lại bản có cùng đầu vào. Khi phân tích lại toàn bộ từ tệp gốc trong vùng thử tách biệt, thời gian dựng là 59,448 giây. Tính cả kiểm tra toàn vẹn sau khi dựng là 62,626 giây. Dùng lại bản gốc, kết quả OCR và lưới bảng. |
| Tái lập | Dấu vân tay đầu vào, số dòng, chỉ số trích xuất và độ phủ đều trùng. **54/55** tệp trùng SHA-256. Từng giá trị khác trong tệp còn lại chỉ thuộc `verification_records.reviewed_at` của 686 lượt kiểm kỹ thuật. Mỗi giá trị bằng mốc chạy tương ứng. Manifest có thời điểm và thời lượng riêng. |

### So sánh cách nghiên cứu

| Cách làm | Lợi ích | Chi phí hoặc rủi ro |
|---|---|---|
| A. Tra độc lập từng mã | Có thể tập trung vào mô tả của một sản phẩm | Ít nhất 11.414 đầu việc nếu xử lý mỗi mã một lần, dễ lặp văn bản chung và bỏ sót ngoại lệ. Đây là mô hình so sánh, chưa đo chi phí chạy. |
| B. Bắt đầu từ quy định, mở rộng theo phụ lục | Một lần đọc hỗ trợ nhiều mã. Lưu được ngữ cảnh và thay đổi từng dòng | Dễ gán quá rộng nếu chỉ đọc tiền tố. Phải kiểm phát biểu về phạm vi và phiên bản. |
| **C. Bắt đầu từ quy định, kiểm lại có chọn lọc theo mã** | Dùng lại kết quả của B, rà ngược 662.012 ô và ưu tiên nhóm có rủi ro. Đây là phương án đang dùng. | Phải đầu tư xác minh các mã, mô tả và văn bản có xung đột. |
| D. Tra khi có yêu cầu và lưu kết quả đã duyệt | Phù hợp cho nhóm hiếm, có thể hỏi thêm dữ kiện thực tế | Chậm ở lần tra đầu, phải quản lý tuổi dữ liệu và vô hiệu hóa câu trả lời khi có thay đổi. |

**Khuyến nghị cho giai đoạn thử nghiệm.** Dùng C làm nền và D cho yêu cầu mới. Giữ Parquet cùng manifest làm bản đối chiếu. Trên PostgreSQL ưu tiên khóa HS, quy tắc, điều kiện, chứng từ và đoạn trích dùng thường xuyên. Tách tệp gốc khỏi cơ sở dữ liệu phục vụ tra cứu. Chỉ bổ sung chỉ mục vector sau khi có bộ câu hỏi đánh giá độ chính xác, quyền sử dụng và bằng chứng về giới hạn tìm kiếm từ khóa.

## 9. Quyết định cần chuyên gia và bước tiếp theo

| Nhóm quyết định | Việc cần xác nhận trước khi dùng thật |
|---|---|
| Vách ngăn và ắc quy | Mô tả vật liệu, nhập rời hay bộ hoàn chỉnh, công dụng, mới hay đã qua sử dụng, loại hình giao dịch, chủ thể và lượng lưu thông trong nước. |
| Mã và phụ lục | Nguồn tương quan 8 số có thẩm quyền, 5 trường hợp OCR còn vướng, 3 CAS có chữ số sai và các dòng đồng thời có mã hợp lệ và mã chưa khớp. |
| Hiệu lực | Biện pháp chuyển tiếp về thực phẩm, hồ sơ qua ngày thay đổi, giấy phép cũ, chứng nhận cũ, ngưỡng kỹ thuật và ngày đưa ra thị trường. |
| Chứng từ | Phân biệt chứng từ nộp, xuất trình, lưu giữ, dùng chung nhiều mặt hàng hoặc đã có qua kết nối điện tử. Xác minh cơ quan cấp, phương án thay thế và điều kiện miễn. |
| Thuế và phòng vệ | Bằng chứng về xuất xứ, ưu đãi, phạm vi nhà sản xuất, quyết định thực sự có biện pháp và điều kiện loại trừ. |

**Mức sẵn sàng**

- **Phase 2C** có thể xây bộ đánh giá điều kiện, quy tắc hỏi bổ sung, kiểm tra ngoại lệ và kiểm thử phiên bản. Giữ nhánh nghiên cứu tách khỏi nhánh chuyên gia đã duyệt.
- **Xử lý xung đột** giữ hai căn cứ và yêu cầu thẩm định khi cùng khớp một nhánh cấm với một nhánh giấy phép hoặc xin phép đặc biệt. Bộ lọc hiển thị không gỡ chặn này. Ca thử dùng dữ kiện giả lập. Những xung đột về thứ bậc văn bản, phạm vi khác hoặc thẩm quyền vẫn cần chuyên gia.
- **Danh sách chứng từ động** có thể đưa ra gợi ý theo dòng hàng và giao dịch, giữ căn cứ và trạng thái thiếu. Chưa dùng để từ chối hồ sơ hoặc tự xác nhận đã đủ giấy tờ.
- **Trợ lý hải quan và tìm kiếm** có thể kết hợp tra cứu HS chính xác, lọc điều kiện, tìm toàn văn tiếng Việt và truy vết quan hệ. Câu trả lời phải kèm địa chỉ gốc, ngày áp dụng dự kiến, độ mới và lưu ý chưa duyệt. Tránh suy diễn từ độ tương tự ngữ nghĩa.
- **Tự động hóa khai báo** còn cần thẩm định quy tắc, mở rộng nguồn, kiểm soát quyền sử dụng, xác thực người phê duyệt và kiểm tra đầu vào từng lô. Chưa tự tính thuế, gửi tờ khai hoặc đưa ra quyết định pháp lý cho khách hàng.

**Dấu vết bản bàn giao**  
Manifest SHA-256 `54a3cef65374f924e773a66ba998e6f4ecf79739e6dd4a5914f91d70ce0e269b`  
Sổ Excel SHA-256 `0ca93f8e6ce97385daeab3327b4139b69888e24a5509f89cb9c115a8f4468a2e`  
DBML SHA-256 `d227c5244a9dcd3682bb0932a749d4c3a2fcd9188780f4a26b4be370d0648f3f`
