# Kiểm định Vietnam HS Codes 1.0.0

**Đạt cho tra cứu nội bộ theo phiên bản đã chọn.** Chưa đủ căn cứ phát hành bảng hàng hóa. Bản này không có biểu thuế, bộ quy tắc chứng từ hoặc kết luận phân loại. Xem [căn cứ pháp lý](../research/nomenclature_reference.md), [quyền sử dụng](../research/redistribution_assessment.md) và [bảng độ phủ](coverage_report.xlsx).

## Độ phủ và tiêu chí

| Đối tượng | Kết quả | Cách kiểm |
|---|---|---|
| Mã quốc gia | 11.414 / 11.414 · 100% | So tập mã cột Việt trên 1.768 trang PDF thuộc 18 tệp TT31 với 18 tệp DOC, kiểm tra thêm tổng từ hồ sơ Bộ Tài chính và WTO |
| Sai khác mã | Thiếu 0, dư 0, trùng 0, sai định dạng 0 | Kiểm tra chuỗi tám chữ số, dấu chấm, số 0 đầu, thứ tự, vị trí in và so từng chương |
| Cấu trúc | 21/21 phần, 97/97 vị trí chương, 96 chương có hàng | Chương 77 dự phòng, không có dòng Chương 98 |
| Tiền tố | 1.228/1.228 nhóm, 5.612/5.612 HS6 | So số đếm, kiểm tập lá của từng phạm vi. Không đối sánh danh mục WCO từng mã |
| Nút | 16.877 gồm 33 phân chương, 2.273 nhóm không mã và 11.414 lá | Không tạo nút giả cho tiền tố đã được một nút khác biểu thị |
| Quan hệ | 16.856/16.856 cạnh hợp lệ, 11.414/11.414 đường dẫn | Không mồ côi, không chu trình, không nhảy chương, đủ toàn bộ tổ tiên. Mỗi đường dẫn có 3–9 nút |
| Mô tả Việt, Anh, ngữ cảnh, nguồn | 11.414/11.414 cho từng chỉ tiêu | So raw DOC, nhãn của cùng nút, bảng kiểm và căn cứ PDF. Dịch máy 0 |
| Đơn vị Việt | 11.413/11.414 | Mã 53012100 dùng đơn vị dẫn từ cột Anh |
| Chú giải | 140 vị trí · độ phủ chưa xác minh | 9 khối phần, 87 khối chương, 38 khối phân nhóm và 6 quy tắc. Chưa có mẫu số cho toàn văn, từng khoản và liên kết chéo |
| Phát hành | 0/11.414 dòng hàng | Chỉ có dữ kiện nguồn cho 37/39 tệp trong thư mục riêng |

## Phương pháp kiểm tra độc lập theo định dạng

1. Xác minh SHA-256 và dung lượng 39 tệp trước xử lý. Tách ô từ cấu trúc nhị phân DOC, lưu nguyên đoạn logic. Đọc mã in bằng PyMuPDF với vị trí cột Việt trên các trang đặt ngang trong khung dọc. Ngưỡng y1 ≥ 750 chỉ áp dụng bố cục này. Có đúng một lần xuất hiện cho từng mã ở cột đó. Không đếm các mã lặp phía Anh, viện dẫn trong phần chữ hay số trang. Có 10 mã phía Anh dính đơn vị ở lớp chữ PDF trên GAZ-41030 trang 66–67. Cột Việt và hai ô mã trong DOC đủ để kiểm.
2. Kiểm cả tập và nội dung từng dòng với BT2026 trong HG01 và HG04. Mỗi bản có 11.414 mã trong phạm vi, không có mã lệch. So hai ngôn ngữ sau chuẩn hóa NFC, khoảng trắng và gạch cấp. Kiểm riêng mức gạch. Cả 5.312 dòng nhóm in và nhóm không mã đều khớp thứ tự, mức gạch và nội dung khi bỏ khoảng trắng và khác biệt hoa thường. Loại 72 gạch đầu dòng thuộc chú giải ở mỗi bản, ghi từng hàng trong [nhật ký](control_exclusions.csv). Hai bản cùng họ, không phải hai xác nhận pháp lý độc lập.
3. Kiểm lại chữ số, ngoại lệ và định lượng bằng đối sánh nguyên nội dung chuẩn hóa với ô nguồn, kiểm tra cấu trúc và số định danh riêng. So từng giá trị và kiểu sau khi giải mã CSV, JSONL, Parquet cho cả bốn cấu hình. Mọi đường dẫn song ngữ là duy nhất theo chuỗi nút. Nhãn lá trùng nhau được giữ riêng.
4. Đọc lại các tệp Excel, kiểm hàng, cột, bộ lọc, cố định tiêu đề và công thức ngoài ý muốn. Nạp ngoại tuyến bằng datasets cho bốn cấu hình nội bộ và một cấu hình ứng viên. Thử lệnh Python trong cả hai cặp README. Đối chiếu danh sách tệp, trường và miền URL trong gói ứng viên. Không đưa hồ sơ khách hàng vào đường xử lý.
5. Đã nhập CSV qua psql vào máy chủ PostgreSQL cục bộ riêng chỉ qua Unix socket, sau đó dừng máy chủ. Nhận 11.414, 16.877, 140 và 39 dòng. Mã 01012100 giữ tám ký tự, danh sách JSON có năm nút. Chưa truy cập Neon, chưa thử đường truyền hoặc quyền trên dịch vụ đám mây.

## Đọc mẫu và các ngoại lệ

| Mã hoặc sự kiện | Bằng chứng và quyết định |
|---|---|
| 01012100 | GAZ-41003 tr. 4. Ngựa thuần chủng, đơn vị kg/con và kg/unit. Giữ chữ số 0 đầu. |
| 03055400 | GAZ-41003 tr. 48. Mô tả dài nhiều dòng, giữ tên loài và danh sách Latin. |
| 24041910, 68151920 | GAZ-41009 tr. 34 và GAZ-41030 tr. 38. Kiểm nhãn hàng có nguyên liệu thay thế thuốc lá và vật liệu xây dựng. |
| 39173291 | GAZ-41018 tr. 10. Đường dẫn chín nút, giữ dấu SEN và đơn vị. |
| 48042910, 48042990 | Hai lá cùng nhóm không mã của giấy kraft, dùng UNCODED_SCOPE. |
| 53012100 | GAZ-41024 tr. 31, GAZ-41025 đoạn 382. Đã xem ô Việt trống trên bản in, giữ null và đánh dấu nguồn EN cho kg. |
| 97069000 | GAZ-41056 tr. 48. Nhãn chung cần toàn bộ nhánh cha để diễn giải. |

[Nhật ký trích xuất](../metadata/extraction_issues.csv) có 23 sự kiện. Bốn chỗ nối đoạn do ô rỗng thuộc nhóm 15.18 (GAZ-41006 tr. 52), nhánh trước 40118031 và 401512 (GAZ-41018 tr. 54 và 61), và 53012100. Bốn tiêu đề tiếp trang là Phần IX, Chương 73, 84, 85. Một tiêu đề phân chương 39.I tiếp trang. Mười hai lần bỏ dấu tách ô khỏi nhãn Anh, một lần chuẩn khoảng trắng mã 84564020 và một cảnh báo đơn vị Việt. Giữ raw_segment để truy nguyên. Đọc mẫu không thay thế thẩm định pháp lý toàn bộ thuật ngữ.

## Còn mở và phạm vi sử dụng

Hai điểm trong [danh sách ngoại lệ](unresolved_issues.csv) gồm quy ước số 4.084 phân nhóm và đơn vị Việt mã 53012100. Không chuẩn hóa cưỡng bức. Chưa xác minh toàn bộ chú giải hoặc quyền tái phân phối. 

### Tra cứu 1.1

[Báo cáo thử nghiệm](retrieval_readiness.md) có 21 câu tổng hợp chưa gán nhãn. Tám câu tiếng Việt ghép thành bốn cặp theo chủ đề. Cặp câu có dấu và không dấu cũng khác một số chi tiết sản phẩm. Không dùng chúng để ước tính tác động riêng của dấu tiếng Việt.

Trong lần đo đầu, truy vấn ngựa sống trả về cả thiết bị chương 90 và truy vấn ắc quy khởi động trả về phế liệu 8549. Cách xếp hạng theo từng cấp nay đưa hai nhánh ngựa lên trước và trả các ứng viên 850710 ở ba vị trí đầu cho cả hai câu về ắc quy. Các ứng viên phía sau vẫn có thể lạc chủ đề. Khi hỏi về phế liệu hoặc giá đỡ, kiểm thử riêng yêu cầu tên nhánh tương ứng xuất hiện trong kết quả đầu. Một câu chỉ có nhãn chung hoặc câu kèm số liệu nhưng khớp quá ít từ có thể không trả ứng viên.

Trên hai mẫu gồm 192 dòng riêng biệt, mỗi dòng dùng lần lượt nhãn Việt và Anh, số lần trả đúng dòng ở vị trí đầu tăng từ 341 lên 361 trong 384 lần. Trong năm vị trí đầu tăng từ 378 lên 383. Hai nhóm được chọn theo độ dài hoặc tính duy nhất của nhãn. Kết quả còn thiên về văn phong danh mục. Truy vấn tiếng Anh của 03055400 đứng thứ sáu. Chưa đo độ chính xác phân loại hàng mới. Cần kiểm tra điều kiện thực tế, chú giải và nhãn chuyên gia trước khi đưa ra quyết định.

Phase 2B nên liên kết điều kiện theo phiên bản, phạm vi mã hoặc nút, thời gian, chiều nhập/xuất, đặc điểm thực tế và điều khoản nguồn. Tách mã tại dòng hàng với mã đại diện tờ khai. Giữ lý do và tình huống miễn trừ. Tìm kiếm và chatbot nên trả danh sách ứng viên kèm đường dẫn, trang PDF, dữ kiện còn thiếu và cảnh báo hiệu lực. Chưa triển khai các quy tắc này.
## Tái lập và kiểm thử

Đã dựng lại từ đầu với python scripts/run.py --all --offline trên Python 3.12.14 và requirements.lock trong thư mục sạch. Tại thư mục làm việc đã chạy lại các bước tìm kiếm, đóng gói, kiểm định và pytest. Bản sạch bắt đầu từ scripts, templates, tests, tệp khóa, pyproject, ba hồ sơ downloads, source_manifest, reference và bản sao 39 tệp nguồn, không tái dùng dữ liệu trung gian. Mỗi lần có 40/40 [phép kiểm dữ liệu](validation_results.json) và 30/30 kiểm thử pytest đạt, 0 lỗi. Trong đó có thử tình huống giả lập đổi tên, thay đổi quan hệ, tách hoặc gộp mã có bằng chứng, từ chối ánh xạ thiếu bằng chứng và bảo vệ bảng đã chốt. Không có hai kỳ pháp lý thật để kiểm tra chuyển đổi thực tế.

[Đối chiếu SHA-256](rebuild_check.json) trùng 23/23 tệp gồm 4 bảng chuẩn, 12 bản xuất và 7 tệp bổ sung, kể cả kết quả tìm kiếm từng truy vấn. So với lần bàn giao 1.0.0, cả 16 tệp dữ liệu và bản xuất cùng 6 tệp của gói nguồn công khai đều trùng mã băm. So sánh hai thư mục processed bằng compare_versions.py trả danh sách rỗng. Có thể kiểm lại bằng python scripts/verify_rebuild.py ĐƯỜNG_DẪN_THƯ_MỤC_DỰNG_THỨ_HAI. Các workbook đã được mở kiểm tra nội dung và cấu trúc, không tính vào so khớp byte. Chưa kiểm thử tải mới toàn bộ qua Internet trong môi trường thứ hai, chưa đo tính ổn định URL dài hạn hoặc chạy chế độ thăm dò online. Không thiết lập lịch chạy.

Đối chiếu khác định dạng và kiểm thử do người thực hiện tự chạy. Không có vòng duyệt độc lập của Astra. Không có xác nhận nghiệp vụ phân loại của cơ quan hải quan. Bảng số liệu kiểm định theo phạm vi phiên bản đã chọn, không cam kết hiệu lực cho mọi lô hàng.
