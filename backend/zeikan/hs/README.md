# Danh mục HS Việt Nam ngoại tuyến

`lookup(code)` nhận mã Việt Nam 8 số dưới dạng chuỗi và trả về mục danh mục hoặc `None`. `respond(question, history)` nhận câu hỏi tiếng Việt và các lượt hội thoại trước đó. Kết quả gồm `answer`, `candidates` và `questions`. Mỗi mục trả về gồm mã, mô tả tiếng Việt, URL trang nguồn và phiên bản danh mục. Giữ số 0 đầu khi lưu hoặc truyền mã.

## Nguồn và phạm vi

Bản dữ liệu bao gồm 11.414 mã 8 chữ số trong Phụ lục I Thông tư 31/2022/TT-BTC, danh mục AHTN 2022 của Việt Nam. Thông tư ban hành ngày 08/06/2022. Danh mục áp dụng từ ngày 30/12/2022 sau thời gian ngưng hiệu lực theo Thông tư 72/2022/TT-BTC. [Thông tư và 18 tập PDF từ Công báo](https://congbao.chinhphu.vn/van-ban/thong-tu-so-31-2022-tt-btc-37431/41003.htm) [Thông tư 72/2022/TT-BTC](https://vanban.chinhphu.vn/?classid=1&docid=206962&pageid=27160) [Số lượng dòng và thời gian áp dụng do Bộ Công Thương công bố](https://moit.gov.vn/tin-tuc/thi-truong-trong-nuoc/lui-thoi-gian-ap-dung-danh-muc-hang-hoa-xuat-nhap-khau-viet-nam-moi-den-29-12-2022.html)

`ahtn2022.tsv` lưu mã dưới dạng văn bản, mô tả tiếng Việt và tiếng Anh theo cấp bậc trong bảng, chỉ số tập PDF từ 0 và số trang PDF từ 1. Dấu `›` phân cách mô tả nhóm, phân nhóm và dòng chi tiết. Nguồn trỏ tới trang có mã 8 số. Các mô tả ở cấp cha có thể nằm trên trang trước. Khi trích xuất, khoảng trắng và dấu đầu dòng được chuẩn hóa, và một số chỉ dấu chú giải in trên dòng được chuyển về cuối mô tả. Tập tin PDF gốc là tài liệu đối chiếu.

Tra cứu văn bản dùng đối sánh từ và cụm từ, có hỗ trợ tiếng Việt có dấu hoặc không dấu, và đặt câu hỏi để người dùng bổ sung đặc tính hàng. Mỗi lượt trả về tối đa 6 mã để đối chiếu. Việc phân loại, xác định thuế suất và kiểm tra các ngưỡng định lượng, thành phần hoặc công suất cần đối chiếu với văn bản áp dụng. Cập nhật danh mục khi có sửa đổi hoặc phiên bản mới.

## Tái tạo bản dữ liệu

Tải 18 PDF theo thứ tự trong `sources.txt` vào một thư mục tạm với tên `00.pdf` đến `17.pdf`, sau đó chạy lệnh dưới đây từ thư mục gốc. Script dùng PyMuPDF để đọc bảng song ngữ, nối các dòng mô tả kéo dài qua trang, đối chiếu mã giữa hai cột, so mã trích xuất với mã quan sát trực tiếp trong PDF và xác nhận đủ 11.414 mã duy nhất. Tra cứu dùng thư viện chuẩn Python và dữ liệu cục bộ.

```sh
.venv/bin/python backend/zeikan/hs/build_catalog.py /path/to/cong-bao-pdfs
```
