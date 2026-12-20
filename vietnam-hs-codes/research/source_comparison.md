# So sánh và lựa chọn nguồn

Tra cứu theo tên văn bản, HS/AHTN, mã tám số, biểu thuế, file XLSX, open data, Vietnam HS dataset và API. Xem địa chỉ và phạm vi ở [sổ nguồn](source_inventory.xlsx). Ô chưa xác minh không có nghĩa là dịch vụ hoặc giấy phép không tồn tại.

| Nguồn | Vai trò | Giới hạn |
|---|---|---|
| [Công báo](https://congbao.chinhphu.vn/van-ban/thong-tu-so-31-2022-tt-btc-37431.htm) | Đọc các ô DOC có thứ tự, đối chiếu mã ở PDF cùng số | Hai biểu diễn của một văn bản. Bản PDF không độc lập về pháp lý. |
| [VNTR](https://vntr.moit.gov.vn/vi/huong-dan-su-dung), Hải quan, VBPL, data.gov.vn | Tra cứu và đối chiếu | Chưa xác minh bản CSV/XLSX/API có đủ cấp, song ngữ và quyền sử dụng tương đương. Gặp giới hạn truy cập ở VBPL. |
| [VCCI](https://trungtamwto.vn/chuyen-de/31581-bieu-thue-xuat-nhap-khau-viet-nam-nam-2026) và [Advantage](https://advantage.vn/vi/bieu-thue-xuat-nhap-khau-2026/) | Hai bản Excel Hòn Gai có nhiều trường bổ trợ, kiểm tra theo BT2026 | Cùng họ dữ liệu, có chính sách, dòng giải thích và Chương 98 ngoài đối tượng. Không dùng để bổ sung nội dung thiếu. |
| [ATR](https://atr.asean.org/index.php/read/tariff-nomenclature/39), WCO, WTO, UNCTAD | Cấp quốc tế, phạm vi áp dụng, số đếm và kiểm tra kỳ | Cần phân biệt phiên bản, ngôn ngữ và dòng quốc gia. |
| [Hugging Face](https://huggingface.co/datasets/Mead0w1ark/hsclassify-micro-dataset), [Data Package](https://github.com/datasets/harmonized-system/blob/main/datapackage.json), Kaggle, [GitHub](https://github.com/ozvietnam/hs-knowledge-api), [Zenodo](https://zenodo.org/records/13370487) | Tham khảo bộ học máy, mã ứng dụng, mã chung và luồng thương mại | Chưa xác nhận nguồn thay thế đủ 8 số, kiểm chứng được toàn cây và quyền phát hành. Nhãn PDDL của bên đăng không xác lập quyền trên các nguồn khác. |

Giữ nguyên từng tệp, mã băm SHA-256, ngày lưu UTC, tên gốc và URL ở [manifest](../metadata/source_manifest.json). Ngày xuất bản chưa biết để null. Không dùng ngày trên tên file thay ngày công bố. Không chạy macro, không vượt kiểm soát truy cập. PDF được đọc lớp chữ và vị trí, không OCR. Mỗi đoạn Word bắt đầu từ 1 sau khi tách theo hai ký tự BEL. Mỗi trang PDF tính từ 1 trong chính tệp, không theo số trang in trên giấy.

Các phụ lục quốc gia là nguồn duy nhất của nội dung hàng hóa. Chỉ mục chú giải giữ chỗ bắt đầu khối, loại và mã băm. Chú giải phân nhóm trỏ về phạm vi bắt đầu, chưa phân giải từng phân nhóm được viện dẫn. Giữ dấu SEN trong mô tả, chưa có toàn văn chú giải bổ sung hay quyết định phân loại gắn từng mã. Không trộn lời bình WCO, tài liệu SEN hoặc hướng dẫn của đơn vị biên soạn biểu thuế.
