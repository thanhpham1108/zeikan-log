# Tìm kiếm tại chỗ · thử nghiệm 1.1

Tra cứu được cả 11.414 mã tám số ở dạng liền và dạng có dấu chấm. Tiền tố 480429 trả hai dòng cùng cha. Tìm kiếm chỉ lập danh sách ứng viên đọc lại.

Trên 384 lần tìm lại nhãn lá có sẵn, mỗi lần có một bản ghi nguồn làm đích. Không gộp các câu tổng hợp vào phép đo này.

| Phương pháp | Đúng dòng ở vị trí 1 | Trong 5 dòng đầu | Trong 10 dòng đầu | MRR |
|---|---:|---:|---:|---:|
| BM25 ban đầu | 341/384 | 378/384 | 382/384 | 0.9274 |
| Theo nút | 361/384 | 383/384 | 384/384 | 0.9638 |

## Bốn cặp câu tổng hợp không có nhãn

Mỗi cặp gồm câu có dấu và câu không dấu cùng chủ đề. Nội dung hai câu có thể khác nhau. Giữ nguyên cả tám câu gốc và để gold trống. Đã tham khảo nhóm này khi điều chỉnh tìm kiếm. Cần chuyên gia gán nhãn độc lập trước khi đo độ chính xác phân loại.

| ID | Câu đưa vào | BM25 ban đầu · 5 mã | Theo nút · 5 mã |
|---|---|---|---|
| 1a | Ngựa sống dùng cho mục đích chăn nuôi | 90221400, 90222100, 43040020, 90221990, 90222900 | 01012100, 01012900, 43039020, 43040020, 90222100 |
| 1b | ngua song loai nhap khau | 01019000, 01031000, 01039100, 01039200, 73079290 | 01012900, 01012100, 01013090, 01019000, 01013010 |
| 2a | Mật ong tự nhiên nguyên chất đóng chai | 04090000, 04069000, 17029020, 04063000, 04079090 | 04090000, 17029020, 17021100, 17029030, 17022000 |
| 2b | mat ong rung nguyen chat | 17029020, 04090000, 17025000, 17021900, 17022000 | 04090000, 17029020, 17029030, 17021100, 17021900 |
| 3a | Ắc quy khởi động axit-chì 12V, kích thước 242x175x190 mm | 85491119, 85491111, 85491112, 85071010, 85071099 | 85071092, 85071095, 85071096, 85072094, 85072095 |
| 3b | binh ac quy de xe o to axit chi 12V 242x175x190mm | 87089940, 85491119, 85491111, 85491112, 85491199 | 85071092, 85071095, 85071096, 85072094, 85072095 |
| 4a | Áo sơ mi nam dài tay, thành phần 100% cotton | 62052090, 61051000, 62052020, 62052010, 62053090 | 62052020, 62052010, 62052090, 61051000, 62053010 |
| 4b | ao so mi cotton 100% nam | 62052090, 61051000, 62052020, 62052010, 62053090 | 62052020, 62052010, 62052090, 61051000, 62053010 |

### Thông tin cần đối chiếu trước khi thu hẹp phạm vi

| ID | Chủ đề | Điểm cần làm rõ trong ví dụ |
|---|---|---|
| 1a | Ngựa sống | Chăn nuôi có nghĩa là nuôi để nhân giống hay mục đích khác? Có bằng chứng về giống thuần chủng không? |
| 1b | Ngựa sống | Việc nhập khẩu chưa cho biết giống và mục đích. Có phải ngựa thuần chủng để nhân giống không? |
| 2a | Mật ong | Mô tả đã nêu tự nhiên, nguyên chất và đóng chai. Thành phần thực tế có xác nhận điều này không? |
| 2b | Mật ong | Mật ong rừng có pha chất tạo ngọt hay mật nhân tạo không? Chưa nêu quy cách đóng gói. |
| 3a | Ắc quy | Dùng cho thiết bị nào? Xác nhận tình trạng sử dụng, loại động cơ, điện áp danh định, dung lượng Ah và chiều cao không kể đầu cực, tay cầm. |
| 3b | Ắc quy | Cụm de xe có nghĩa là đề xe không? Xác nhận loại động cơ, tình trạng bình, dung lượng Ah và cách đo chiều cao. |
| 4a | Áo sơ mi | Đã biết dài tay và 100% cotton. Vải dệt kim, móc hay dệt theo cách khác? Có kỹ thuật in hoặc kiểu áo đặc thù không? |
| 4b | Áo sơ mi | Chưa nêu kết cấu dệt, kiểu in, kiểu áo và độ dài tay. Cần phân biệt dệt kim hoặc móc với kết cấu khác. |

Đọc lại trong [Phụ lục I của Thông tư 31](https://congbao.chinhphu.vn/van-ban/thong-tu-so-31-2022-tt-btc-37431.htm) theo mã tệp ở [hồ sơ nguồn](../metadata/source_manifest.json). Các điểm dưới đây là quan sát trên nhánh danh mục, chưa tạo quy tắc pháp lý hoặc câu trả lời chuẩn.

- GAZ-41003 tr. 4 phân biệt ngựa thuần chủng để nhân giống với nhánh còn lại. Trật tự của hai ứng viên không giải quyết được điều kiện giống.
- GAZ-41003 tr. 76 và GAZ-41006 tr. 69 cho thấy cả mô tả mật tự nhiên lẫn mô tả mật nhân tạo có thể chứa cụm 'mật ong tự nhiên'.
- GAZ-41047 tr. 2 có các mốc về điện áp, 200 Ah và chiều cao không kể đầu cực, tay cầm. Không suy ra chiều cao theo định nghĩa này từ chuỗi kích thước. Đối chiếu thêm tr. 91 nếu là phế liệu và GAZ-41050 tr. 90 nếu là giá đỡ.
- GAZ-41027 tr. 35 và 65 có hai nhánh áo sơ mi bằng bông. Cả hai nhánh có thể xuất hiện ở năm kết quả đầu. Chưa đủ dữ kiện để ưu tiên một trong hai. Quy cách đóng gói mật và độ dài tay áo là chi tiết mô tả, chưa chứng minh là tiêu chí bắt buộc của các nhánh này.

## Các tình huống còn lại

| ID | Câu đưa vào | BM25 ban đầu · 5 mã | Theo nút · 5 mã |
|---|---|---|---|
| Q01 | 0101.21.00 | 01012100 | 01012100 |
| Q02 | 480429 | 48042910, 48042990 | 48042910, 48042990 |
| Q11 | electric vehicle battery | 85076039, 85076032, 85076033, 85076031, 76042110 | 85076031, 85076032, 85076033, 85076039, 85079092 |
| Q12 | PVC | 84771031 | 39042110, 39042120, 39042190, 39042210, 39042220 |
| Q13 | natural honey | 04090000, 04069000, 17029020, 04063000, 04079090 | 04090000, 17029020, 17021100, 17021900, 17022000 |
| Q14 | rubber surgical gloves | 40151290, 40151210, 40151990, 40151910, 61161010 | 40151210, 40151290, 40151910, 40151990, 61161010 |
| Q15 | găng tay | 62160010, 61161010, 40151990, 62160099, 40151910 | 61161010, 42032110, 40151210, 40151290, 40151910 |
| Q16 | găng tay y tế bằng cao su | 40151290, 40151210, 40151990, 40151910, 40159090 | 40151290, 40151210, 40151990, 40151910, 61161010 |
| Q17 | áo thun | 62023010, 62013010, 62024010, 62014010, 62022010 | 62092030, 62093030, 61091010, 61091020, 61099010 |
| Q18 | loại khác | 10019999, 10059099, 10019991, 10019919, 40169999 | ∅ |
| Q19 | paper sack kraft unbleached | 48042190, 48042110, 48042990, 48042910, 48043110 | 48042110, 48042190, 48042910, 48042990, 48041100 |
| Q20 | bleached sack kraft paper | 48042990, 48042190, 48042910, 48042110, 48043110 | 48042110, 48042190, 48042910, 48042990, 48103130 |
| Q21 | USB-C charger 65W | 84864090, 84864030, 84869049, 84864070, 84864010 | ∅ |

## Đo khả năng tìm lại bản ghi

Mỗi mẫu dùng riêng nhãn lá từng ngôn ngữ, đích là dòng đã trích. Nhóm dài nhất lấy nhãn Việt dài nhất mỗi chương, hòa chọn dòng đầu như lần đo gốc. Nhóm duy nhất loại dòng đã chọn, chỉ lấy nhãn có ít nhất hai từ và chỉ xuất hiện một lần ở từng cột Việt và Anh. Mỗi chương đủ điều kiện lấy một dòng theo SHA-256 nhỏ nhất của record_id. Cả hai phương pháp dùng chung truy vấn và đích. Nếu không có kết quả, đóng góp vào mỗi chỉ số bằng 0.

| Mẫu | Cột | Phương pháp | Số câu | Top 1 | Recall@5 | Recall@10 | MRR |
|---|---|---|---:|---:|---:|---:|---:|
| Dài nhất | vi | BM25 ban đầu | 96 | 0.875 | 0.990 | 1.000 | 0.920 |
| Dài nhất | vi | Theo nút | 96 | 0.927 | 1.000 | 1.000 | 0.957 |
| Dài nhất | en | BM25 ban đầu | 96 | 0.854 | 0.979 | 0.990 | 0.909 |
| Dài nhất | en | Theo nút | 96 | 0.927 | 0.990 | 1.000 | 0.956 |
| Duy nhất | vi | BM25 ban đầu | 96 | 0.927 | 0.990 | 1.000 | 0.949 |
| Duy nhất | vi | Theo nút | 96 | 0.948 | 1.000 | 1.000 | 0.970 |
| Duy nhất | en | BM25 ban đầu | 96 | 0.896 | 0.979 | 0.990 | 0.931 |
| Duy nhất | en | Theo nút | 96 | 0.958 | 1.000 | 1.000 | 0.973 |

Nhãn dài hoặc duy nhất dễ truy hồi hơn tên thương mại. Nhãn trùng có thể cho nhiều đích hợp lý. Không dùng các chỉ số trên để đánh giá độ chính xác khai báo. Xem [thứ hạng từng câu](self_retrieval.csv) và [bộ truy vấn tổng hợp](synthetic_queries.json).

## Cách xếp hạng và giới hạn

1. BM25 ban đầu tính trên hai đường dẫn nối liền (k1=1,2, b=0,75). Bản theo nút chấm từng nhãn riêng, giảm ảnh hưởng của tên phần, chương và các cụm lặp. Giữ lần khớp mạnh nhất của từng cụm 1–3 từ trên đường dẫn. Dùng hệ số bão hòa 0,4, chuẩn độ dài 10 từ và b=0,2. Ưu tiên phần đầu tên hàng, nhãn ngắn khớp đầu truy vấn và các dòng có đủ từ khóa ở các cấp khác nhau. Đồng điểm sắp theo mã, không suy ra xác suất.
2. Chỉ bản dùng tra cứu bỏ dấu và chuẩn hóa ắc quy/ắc qui, 12V/12 V, một số cách viết thông dụng như áo thun, PVC và số nhiều tiếng Anh. Với bình ắc quy, de xe có thể được thử theo nghĩa khởi động, cần xác nhận nếu không dấu. Xem trường search_terms trong tệp JSON. Không chèn từ vào dữ liệu chuẩn, không ánh xạ sẵn câu hỏi sang mã.
3. Nhãn chung 'loại khác' cần tiền tố để duyệt. Cụm phủ định như unbleached hoặc mô tả 'Other' vẫn có thể làm hai câu về giấy kraft trả thứ hạng như nhau. Truy vấn nhiều từ kèm số cần ít nhất hai từ khớp đủ mạnh. Ví dụ USB-C charger 65W được để trống vì riêng từ chargers chỉ dẫn đến dòng nêu trên 100 kVA. Bộ tìm kiếm chưa kiểm tra tương thích các ngưỡng kỹ thuật. Kết quả dựa trên từ vựng song ngữ, chưa thử mô hình vector hoặc hybrid.

## Chạy tại thư mục dự án

~~~sh
python scripts/retrieval.py "ắc quy khởi động axit chì 12V"
python scripts/retrieval.py --prefix 0101 "loại khác"
python scripts/retrieval.py --baseline "mật ong tự nhiên"
python scripts/retrieval.py --language en 0101.21.00
~~~
