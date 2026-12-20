# ZEIKAN · Báo cáo tiến độ Phase 2C

**Chốt ngày 20/12/2026 · Bản 2026.12.20-c1 · Dùng nội bộ**

## Tóm tắt để báo cáo ngày 21/12

Đã hoàn thành bản chạy cục bộ phục vụ trình diễn và tích hợp thử Phase 2D. Phần mềm tra mã HS theo phiên bản, tìm căn cứ theo ngày, hỏi thêm đặc tính hàng, lập danh sách chứng từ theo dòng và ước tính tiền khi có đủ tham chiếu. Đã kiểm tra cả lô nhập và xuất, nhiều hóa đơn, nhiều tiền tệ, bản thay thế và thay đổi quy định.

| Chỉ tiêu | Kết quả đã đo |
|---|---|
| Kiểm toán đầu vào | 11.414 mã HS, 153 văn bản, 210.791 nút cấu trúc và 183 chỉ tiêu nghiệp vụ |
| Quy tắc | 266 mã phân biệt, gồm 39 kỹ thuật và quy trình cùng 227 mã pháp lý ứng viên. Bốn bản gia hạn đưa tổng lên 270 phiên bản |
| Phép tính và quyết định | 20 công thức, 12 bảng quyết định với 99 tổ hợp, 13 giao diện cho trợ lý |
| Chất lượng | **379/379 kiểm thử đạt**. Không lỗi, không bỏ qua. Chạy 8 lệnh kiểm tra từ gói cài đặt. Ba hồ sơ cho kết quả giống nhau giữa Parquet và PostgreSQL 17.12 |
| Tốc độ | Trung vị 1,27 giây cho 1.000 dòng khác mã trên Apple M2, trong phạm vi hồ sơ và cảnh báo liên quan |
| Giới hạn vận hành | **0/62.382 liên kết HS đã được duyệt pháp lý**. Ba rủi ro P0 đã được cô lập. Chưa triển khai lên Neon, chưa bật theo dõi định kỳ |

**Đề xuất cho buổi báo cáo** — Trình diễn một lô xuất có hai mã hàng, hai hóa đơn và hai đồng tiền. Cho xem liên kết của cùng chứng từ với hai mặt hàng. Sau đó đổi trạng thái quy định để minh họa việc yêu cầu kiểm tra lại. Chỉ dùng kết quả thuế giả lập để giải thích cách tính.

## 1. Cách đọc kết quả

- [Kiểm toán đầu vào](Pre_Implementation_Audit.xlsx) có 11 trang, gồm 17 phát hiện, 32 dòng bổ sung và 39 đánh giá khả năng sử dụng.
- [Sổ quy tắc](Business_Rules.xlsx) có 14 trang. Lọc Rule ID ở trang 02, tra chứng từ và ngoại lệ ở trang 08–09, xem 183 chỉ tiêu ở trang 12.
- [Sổ tính](Calculation_Rules.xlsx) có 15 trang. Mỗi công thức có điều kiện, giả định, ví dụ và kiểm thử. Trang 13–14 dùng để trình bày.
- [Bảng quyết định](Decision_Tables.xlsx) có 12 trang. Mỗi tổ hợp trong miền đã khai báo có đúng một kết quả.
- [Phần mềm và hướng dẫn chạy](Decision_Engine/README.md) cùng [bộ kiểm thử](Test_Suite/) chứa ví dụ, nhật ký kiểm thử, phép đo và hợp đồng JSON. Mọi kết quả đều ghi rõ giới hạn thẩm quyền.

## 2. Kiểm toán trước triển khai

### Danh mục HS và dữ liệu tờ khai

Đối chiếu 25 bảng, 231 định danh cột trong từ điển, DBML, ERD và tham chiếu 2B. Trong đó 48 trường kỹ thuật được giữ riêng, 173 mục nghiệp vụ có nhãn nguồn và 10 mục cần xác minh nghĩa. Mã đại diện tờ khai không thay mã hàng của từng dòng. Chiều IMP/EXP được chuẩn hóa sang IMPORT/EXPORT khi tính điều kiện.

Bản 2A 1.0.0, VN-TT31-2022, HS 2022/AHTN 2022. Đã đối chiếu tập mã Word, PDF công báo và hai bảng đối chứng. Cả 11.414/11.414 mã có mặt, không trùng, gồm 942 mã bắt đầu bằng 0. Có 21 phần, 96 chương có mã, 1.228 tiền tố nhóm, 5.612 tiền tố phân nhóm và 16.877 nút. Đã so 28.470 dòng trên bốn bảng qua Parquet, CSV, JSONL, PostgreSQL, kiểm tra 39 tài sản và 1.768 trang PDF. Độ khớp 100% chỉ đo tập mã. Việc phân loại cần mô tả và thông tin thực tế theo [Luật Hải quan](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/54-vbhn-vpqh.pdf#page=15).

Mốc tra cứu từ 30/12/2022 được xác định sau khi đối chiếu [Thông tư 31/2022/TT-BTC](https://congbao.chinhphu.vn/van-ban/thong-tu-so-31-2022-tt-btc-37431.htm) và [Thông tư 72/2022/TT-BTC](https://datafiles.chinhphu.vn/cpp/files/vbpq/2022/12/72-btc.signed.pdf). Đã xác minh 50 chuỗi Việt hoặc Anh kéo sang trang tiếp theo của 28 mã và bổ sung trang kết thúc trong [lớp hiệu chỉnh](Decision_Engine/config/hs_pages.json). Giữ nguyên bản nguồn. 140 chú giải mới có vị trí tra cứu. Chưa xác nhận quyền phân phối toàn bộ bản song ngữ.

### Căn cứ pháp lý và cập nhật

Bản 2B 2026.12.20-r2 có 31 bảng, 1.053.636 dòng, 53 khóa ngoại. Có 153 văn bản và 153 phiên bản trong lát cắt. Trong 210.791 nút có 4.346 điều và 96.592 dòng bảng. Có 261 tài sản nguồn, 2.149 liên kết căn cứ tới 895 vị trí phân biệt. Kiểm tra 418 điều kiện, 161 ngoại lệ, 153 yêu cầu thuộc danh mục 117 loại chứng từ, 279 dữ kiện điều kiện. Có 206 quy tắc nguồn trong kỳ cần đối chiếu, 4 chuyển tiếp, 15 tương lai và 2 hết kỳ. Hai mã có thêm bốn phiên bản cho quý III và IV. Theo ngày thử 14/12 có 212 phiên bản nguồn và bổ sung trong kỳ, chưa xác nhận tất cả có hiệu lực thực tế.

Đã tái tạo 62.382 liên kết HS gồm 54.465 ứng viên và 7.917 cần chuyên gia. Có 61.064 liên kết trong kỳ của bản nguồn. **32.348/662.012 ô có ứng viên, tương đương 4,886%**. Mẫu số là 11.414 mã × 29 lĩnh vực × 2 chiều. Mỗi ô chỉ đếm một lần. Quy tắc chung được xét riêng. Các mã có ít nhất một liên kết trong kỳ gồm 11.414 mã nhập và 3.236 mã xuất. Loại lĩnh vực biểu thuế còn 7.952 mã phân biệt trong hai chiều. Có 93 dòng chuyển đổi mã chưa xử lý với 56 mã nguồn phân biệt. Khoảng trống không chứng minh hàng được miễn quản lý.

Đã chạy lại 30 kiểm thử 2A, 177 kiểm thử 2B, 52 kiểm thử Python và 3 kiểm thử Node của hệ thống hiện có trong môi trường tách biệt. Đối chiếu 10 tình huống thay đổi bổ sung. Dựng lại 2A khớp 23 dấu kiểm. Bản 2B khớp 53/55 tệp, hai khác biệt do 32 dòng lịch sử đồng bộ và 686 thời điểm rà soát. Đã thử lại thành công 5/5 chỉ mục công khai, nhận 206 lượt liệt kê trước loại trùng. Lượt lặp trong thời hạn bộ nhớ đệm phát sinh 0 yêu cầu mới. Trong danh mục 24 đầu mối, có 15 truy cập được, 7 lỗi và 2 hạn chế hoặc cần thao tác thủ công. Chưa có bản hoạt động được phê duyệt. Không có lịch tự động.

## 3. Phạm vi nghiệp vụ đã triển khai

**Từ mã HS đến chứng từ.** Đối chiếu mã, phiên bản, ngày và chiều. Tra điều khoản theo danh mục và điều kiện chung. Đánh giá riêng đặc tính, mô tả trong từng phạm vi, ngoại lệ và yêu cầu chứng từ. Giữ UNKNOWN khi thiếu dữ kiện có thể làm đổi kết quả. Một giấy có thể bao phủ nhiều mặt hàng khi có liên kết và xác nhận cho từng dòng. Cùng loại giấy vẫn giữ riêng từng yêu cầu. Cần kiểm tra cơ quan cấp, hiệu lực, bản thay thế và chứng cứ xác minh. Nguồn nghiên cứu về hồ sơ gồm [Điều 16 được sửa đổi tại Thông tư 121/2025/TT-BTC](https://congbao.chinhphu.vn/van-ban/thong-tu-so-121-2025-tt-btc-468755.htm). Ví dụ, nghĩa vụ thanh toán và gia công cho thương nhân nước ngoài có thể làm thay đổi nhánh xét hóa đơn.

**Tính tiền.** Giá đơn vị, số lượng (1), số lượng (2), lượng chịu thuế, thành tiền, tổng hóa đơn, trị giá khai và trị giá tính được lưu riêng. Dùng Decimal với độ chính xác trung gian 160 chữ số. Không cộng nhiều tiền tệ, lấy số thiếu làm 0, tự đổi đơn vị, tự chọn tỷ giá hay biểu thuế. Phép tính độc lập vẫn có thể trả kết quả. Nếu còn khoản chưa biết thì giữ trống tổng phụ thuộc. Cơ sở nghiên cứu gồm [quy định trị giá hải quan](https://vbpl.vn/FileData/TW/Lists/vbpq/Attachments/142279/VBHN%20s%E1%BB%91%2021%20ng%C3%A0y%2023.4.2020.pdf), [Điều 21 về tỷ giá được sửa đổi tại Nghị định 167/2025/NĐ-CP](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-167-2025-nd-cp-45351.htm), [Luật Thuế xuất khẩu, thuế nhập khẩu](https://vanban.chinhphu.vn/?docid=184599&pageid=27160) và [khoản 2 Điều 5 Nghị định 181/2025/NĐ-CP](https://congbao.chinhphu.vn/tai-ve-van-ban-so-181-2025-nd-cp-45379-57344?format=pdf#page=9).

Trong [ca thử số học](Decision_Engine/examples/tax_case.json), giả định trị giá 10.000 VND. Thuế nhập 500, khoản bổ sung 200, tiêu thụ đặc biệt 1.070, môi trường 100, GTGT 949,6. Tổng 2.819,6 VND trước làm tròn. Các giả định trên được cố ý kết hợp để thử phụ thuộc, không dùng để tư vấn cho mã HS ghi trong ví dụ. Bốn bản bổ sung về xăng dầu giữ riêng từng kỳ theo [Nghị quyết 34/2026/NQ-CP](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/7/34-nqcp.signed.pdf) và [Nghị quyết 43/2026/NQ-CP](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/9/43_2026_nq-cp_30092026_1-signed.signed.pdf). Cần kiểm tra riêng [thay đổi thuế tiêu thụ đặc biệt từ tháng 11](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/11/45_2026_nq-cp_31102026-signed.signed.pdf). Hệ thống giữ nhánh này cho chuyên gia, không gán mặc định.

**Điểm không thể suy ra.** Với hai số cùng đơn vị, việc tráo lượng khai và lượng thực tính có thể vẫn hợp kiểu nếu thiếu chứng từ đối chiếu. Tương tự, không thể chứng minh xuất xứ từ nước gửi hàng, nội dung chứng từ từ tên tệp, hay tính hợp lệ pháp lý từ một cờ VERIFIED. Mã loại hình, cơ quan hải quan và tập đơn vị VNACCS chưa được đối chiếu đầy đủ theo lịch sử. Các liên kết tới danh mục tiền và quốc gia chỉ để kiểm tra tham khảo.

## 4. Xác nhận chất lượng

| Phép kiểm | Kết quả và giới hạn |
|---|---|
| [Bộ kiểm thử](Test_Suite/reports/tests.json) | 379 đạt, 0 lỗi, 0 bỏ qua. Không cộng lại các lần chạy lặp, các ca nguồn hay số lượt benchmark |
| [Phạm vi thực thi](Test_Suite/reports/coverage.json) | 39/39 quy tắc kỹ thuật có lượt chạy, 35 xác minh nội bộ, 4 cần xem xét. 20/20 công thức đã chạy, 5 xác minh về số học nội bộ và 15 phụ thuộc căn cứ |
| Phiên bản pháp lý | 231/231 qua kiểm tra biểu thức và biên thời gian. 222/231 được chọn trong thử nghiệm hồ sơ, gồm thử tương lai có cảnh báo. Tổng lượt phủ phiên bản kỹ thuật và pháp lý là 261/270, tương đương 96,67%. Không đo bao phủ từng dòng mã hay mọi tổ hợp hàng hóa |
| Chín khoảng trống | Danh mục cấm, giấy phép, điều kiện nhập và xuất, chỉ định nhập, CFS và công nghệ thông tin cũ chưa nối mã trực tiếp. Chỉ báo tra thêm. Xem trang 04 của sổ kiểm toán |
| [Gói cài đặt](Test_Suite/reports/cli.json) | Tám lượt gọi gồm kiểm tra, đánh giá, chứng từ, giải thích, tái hiện, xét lại khi thay đổi, tính tiền và kho thử tách biệt. Kiểm tra 13 hợp đồng JSON cả đầu vào, đầu ra và ví dụ |
| [PostgreSQL](Test_Suite/reports/postgres.json) | 17.12 cục bộ, socket riêng. Nạp các cột cần đọc từ bản xuất đã kiểm toán, đối chiếu kết quả ba ca. Chưa đo tải Neon hoặc ghi dữ liệu từ xa |
| Đầu ra | Mở lại 4 workbook, 52 trang, kiểm tra bộ lọc, hàng cố định, 998 liên kết, mã quy tắc, công thức và tổ hợp. Xem trước cả bốn trang tổng quan. So lại 270 tệp đầu vào bằng SHA-256, không thay đổi |

Kiểm tra cuối do Codex thực hiện bằng phép đối chứng, chạy lại và kiểm tra cấu trúc. Đã dùng Sol cho nghiên cứu danh mục, hải quan và thuế, Antigravity cho sáu cặp tình huống giả lập. Copilot CLI không có phiên xác thực dùng được. Không sử dụng Astra theo yêu cầu tiết kiệm. Chưa có xác nhận chuyên gia độc lập.

### Đo hiệu năng cục bộ

Apple M2, RAM 16 GiB, Python 3.12.14. Lô nhập giả lập, miền DOCUMENT_REQUIREMENTS, giữ cảnh báo cấm và giấy phép. Tắt bộ nhớ đệm quyết định, dùng một bản tham chiếu đã nạp. Các số trong bảng dùng dấu chấm thập phân. Không tính ghi nhật ký, mã hóa JSON hoặc truyền mạng. Không có kết nối ngoài hoặc lượt gọi LLM. P95 theo hạng gần trên. RSS là mức lớn nhất quan sát ngay sau lượt chạy, không phải đỉnh cấp phát tức thời.

| Dòng | HS | Lượt | P50 ms | P95 ms | Lượt xét pháp lý | Phép kiểm | Trúng đệm HS | RSS MiB |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | Trùng | 15 | 1.45 | 3.04 | 16 | 143 | 0.0% | 391.5 |
| 1 | Khác nhau | 15 | 1.45 | 1.63 | 16 | 143 | 0.0% | 391.5 |
| 10 | Trùng | 15 | 9.88 | 10.96 | 160 | 1,385 | 90.0% | 391.8 |
| 10 | Khác nhau | 15 | 9.85 | 10.12 | 160 | 1,385 | 0.0% | 391.8 |
| 100 | Trùng | 7 | 91.58 | 92.75 | 1,600 | 13,805 | 99.0% | 384.1 |
| 100 | Khác nhau | 7 | 100.53 | 106.17 | 1,642 | 14,155 | 0.0% | 358.6 |
| 1,000 | Trùng | 5 | 1262.94 | 1282.48 | 16,000 | 138,005 | 99.9% | 483.7 |
| 1,000 | Khác nhau | 5 | 1266.50 | 1272.15 | 16,213 | 139,938 | 0.0% | 480.1 |

Trung vị nạp bản dữ liệu 322,05 ms trong 3 lượt cùng tiến trình. Tra 1.000 mã lần đầu 0,6134 ms và khi đã có trong bộ nhớ 0,1393 ms, trung vị 30 lượt. Chi phí chính nằm ở xét nhiều điều kiện và tạo dấu vết cho từng dòng. Nên dùng lại bản tham chiếu, lọc miền nghiệp vụ phù hợp và phân trang phần giải thích ở tầng hiển thị. Cỡ mẫu nhỏ, đặc biệt chỉ 5 lượt cho 1.000 dòng. Cần đo riêng tải đồng thời và chi phí truyền dữ liệu trước khi đặt cam kết dịch vụ. [Dữ liệu đo chi tiết](Test_Suite/reports/benchmark.json).

## 5. Quyết định cần chuyên gia

| Vấn đề | Ảnh hưởng | Hướng xử lý và người xác nhận |
|---|---|---|
| B01 · liên kết pháp lý, phiên bản và sửa đổi một phần | Thiếu hoặc thừa chứng từ, sai kết luận về giấy phép | Chuyên gia hải quan ưu tiên nhóm hàng chạy thử, kiểm chứng mô tả và điều khoản theo từng kỳ, ký duyệt theo phiên bản. Đối chiếu trang 07–09 của sổ quy tắc |
| X04 · cơ sở trị giá, lượng và miễn giảm | Sai số tiền và tính trùng chi phí | Chuyên gia trị giá, kế toán thuế duyệt từng phương pháp và tình huống giao thoa. Xem trang 15 của sổ tính |
| X05 · nguồn biểu thuế, tỷ giá và làm tròn | Chưa được tự báo số tiền phải nộp | Đơn vị quản trị dữ liệu và chuyên gia thuế chọn nguồn chính thức có hiệu lực, quy trình phê duyệt và kiểm tra lại theo kỳ |
| A03 · quyền khai thác bản song ngữ | Rủi ro khi công bố dữ liệu ra ngoài | Pháp chế xác nhận quyền sử dụng và phân phối từng nguồn trước khi mở cho khách hàng |

## 6. Mức sẵn sàng cho Phase 2D

| Khả năng | Trạng thái | Giới hạn khi trình diễn |
|---|---|---|
| Tra mã HS | READY | Tra cứu theo mã đầy đủ, ngày và bản đã nạp. Không tự phân loại từ mô tả |
| Truy xuất quy định | READY_WITH_LIMITATIONS | 28/29 lĩnh vực có ứng viên. OTHER chưa có quy tắc |
| Danh sách chứng từ | READY_WITH_LIMITATIONS | Theo yêu cầu, phạm vi, từng dòng. Cần xác nhận để chốt nghĩa vụ |
| Phát hiện thiếu thông tin | READY | Trả đường dẫn và trạng thái cho cấu trúc đã hỗ trợ |
| Ước tính thuế | READY_WITH_LIMITATIONS | Chỉ khi có căn cứ tường minh. Tự chọn mức thuế vận hành ở trạng thái NOT_READY |
| Giải thích quy định | READY_WITH_LIMITATIONS | Có tên quy tắc, điều kiện, nguồn và ngày. Cần phân biệt dấu hiệu với kết luận có thẩm quyền |
| Tra cứu lịch sử | READY_WITH_LIMITATIONS | Theo các kỳ và quyết định đã lưu. Không phục dựng thời điểm thiếu dữ liệu nguồn |

**Kết luận** — Có thể bắt đầu tích hợp trợ lý nội bộ với [13 hợp đồng công cụ](Decision_Engine/tool_contracts/). Chưa dùng để tự động duyệt hồ sơ, quyết định miễn nghĩa vụ hay thông báo số tiền chính thức. Bước ưu tiên tiếp theo là thẩm định một nhóm hàng có hồ sơ thực được phép sử dụng và chốt nguồn thuế theo kỳ.

Bản dữ liệu `42b14d3432f9d38b7e0fc73c794d396978330b77fbdce10a09085056453f4b7b`  
Mã thực thi `c4c02d8b2929e193659ccc4a002614e517a989956a48acb5bff6f9030c63501f`
