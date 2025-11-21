## HiRAG Legal Data Overview

- **Nguồn** `data/` chứa ba kho văn bản pháp luật Việt Nam: `Luat/`, `NghiDinh/`, `NghiQuyet/`, mỗi kho kèm metadata CSV và bản JSON gộp (ví dụ `nghidinh.json` ~392 MB).
- Tệp gốc được lưu theo định dạng PDF/DOC trong từng thư mục; metadata giúp truy ngược liên kết Công Báo, đường dẫn tải về và thông tin hành chính.
- Các trường trong metadata dùng dấu tiếng Việt và định dạng ngày `dd/mm/yyyy`; khi đọc cần bật `dayfirst=True`.

### Thư mục & thành phần

| Đường dẫn | Nội dung chính | Quy mô xấp xỉ |
| --- | --- | --- |
| `data/Luat/` | 238 PDF + 24 DOC luật QH | 262 tệp |
| `data/NghiDinh/` | 2 096 PDF + 45 DOC nghị định CP | 2 141 tệp |
| `data/NghiQuyet/` | 1 956 PDF + 48 DOC(X) nghị quyết QH/CP | 2 005 tệp |
| `data/metadata_luat.csv` | 273 bản ghi luật (2010–2025) | 224 KB |
| `data/metadata_nghi_dinh.csv` | 2 220 bản ghi nghị định (2010–2025) | 3.6 MB |
| `data/metadata_nghi_quyet.csv` | 2 011 bản ghi nghị quyết (2001–2025) | 1.8 MB |
| `data/luat.json`, `nghidinh.json` | Snapshot JSON toàn văn + metadata | 75 MB / 392 MB |

### Schema metadata chuẩn

```1:3:/Users/soc_036/work_dir/NCKH/HiRAG/data/metadata_luat.csv
Tiêu đề,Thuộc tính,Sơ đồ,Nội dung,Tải về,Loại văn bản,"Số, ký hiệu",Ngày ban hành,Trích yếu,Người ký,Ngày hiệu lực,Công báo,Văn bản liên quan,Tên file
Luật 68/2025/QH15,https://congbao.chinhphu.vn/thuoc-tinh-van-ban-so-68-2025-qh15-45553,...
```


| Trường | Diễn giải |
| --- | --- |
| `Tiêu đề` | Tên văn bản theo Công Báo. |
| `Thuộc tính`, `Sơ đồ`, `Nội dung` | URL mô tả, sơ đồ quan hệ và nội dung chính thức. |
| `Tải về` | Mảng URL tải file gốc (ở dạng chuỗi Python literal). |
| `Loại văn bản` | Luật / Nghị định / Nghị quyết. |
| `Số, ký hiệu` | Mã số chính thức (ví dụ `68/2025/QH15`). |
| `Ngày ban hành`, `Ngày hiệu lực` | Chuỗi ngày `dd/mm/yyyy`; giá trị trống gồm văn bản chưa hiệu lực. |
| `Trích yếu` | Tóm tắt nội dung chính. |
| `Người ký` | Người ký ban hành (chuẩn hóa chữ hoa/thường không đồng nhất). |
| `Công báo` | URL tới số Công Báo công bố văn bản. |
| `Văn bản liên quan` | Chuỗi JSON chứa danh sách văn bản căn cứ/dẫn chiếu. |
| `Tên file` | Tên tệp đã tải (thường dạng `YYYY_issuecode_<so>..<ext>`). |

### Số liệu tổng quan

| Corpus | Số văn bản | Khoảng ban hành | Khoảng hiệu lực | Người ký duy nhất | Định dạng tệp (*Tên file*) |
| --- | --- | --- | --- | --- | --- |
| Luật | 273 | 2010-06-16 → 2025-06-27 | 2011-01-01 → 2026-01-01 | 5 | 246 PDF, 27 DOC |
| Nghị định | 2 220 | 2010-06-15 → 2025-09-03 | 1945-01-01 → 2027-07-01 | 19 | 2 174 PDF, 46 DOC |
| Nghị quyết | 2 011 | 2001-12-25 → 2025-08-31 | 2010-06-16 → 2026-06-24 | 27 | 1 956 PDF, 48 DOC(X) |

#### Xu hướng gần đây

- **Luật**: 2024–2025 chiếm 67 văn bản (30/37), tập trung vào sửa đổi luật tố tụng, thuế và tổ chức bộ máy; người ký chủ yếu `Trần Thanh Mẫn`.
- **Nghị định**: 2024–2025 chiếm 403 văn bản; khối lượng lớn liên quan phân cấp, đầu tư công, quản lý ngành; người ký nổi bật `NGUYỄN TẤN DŨNG` (760) và `NGUYỄN XUÂN PHÚC` (754).
- **Nghị quyết**: 2024–2025 có 497 văn bản, phần lớn của Quốc hội/Ủy ban Thường vụ Quốc hội; nhiều văn bản điều chỉnh chương trình lập pháp và dự án hạ tầng quốc gia.

### Ghi chú chất lượng dữ liệu

- `Tên file` đôi khi chứa khoảng trắng kép, ký tự `+`, ký tự Unicode (`Ä\x90` biểu diễn `Đ`) nên cần chuẩn hóa trước khi dùng làm khóa.
- Trường ngày đã có giá trị `NaT` (ví dụ nghị quyết chưa hiệu lực); cần kiểm tra null trước khi tính toán.
- `Văn bản liên quan` lưu dưới dạng chuỗi thể hiện danh sách dict, cần `ast.literal_eval` để bóc tách.
- Ký tự có dấu được viết hoa/thường không thống nhất (ví dụ `NGUYỄN TẤN DŨNG` vs `Nguyễn Tấn Dũng`), nên normalize để tránh đếm trùng.
- Thư mục chứa cả `.doc` cũ; khi xây pipeline OCR/Parser cần nhánh xử lý riêng so với PDF.

### Đề xuất khai thác

- Dùng metadata CSV làm nguồn chuẩn hóa trước khi ingest nội dung PDF/Word vào HiRAG (tên văn bản, ngày hiệu lực, người ký).
- Dựa vào trường `Công báo` để xây graph nguồn-công bố, thuận tiện khi truy vấn ngược số Công Báo → danh sách văn bản.
- Có thể bổ sung chỉ số `năm` và `cơ quan ký` ngay trong CSV (hoặc JSON) để giảm thời gian tiền xử lý khi truy vấn phân tích.
- Khi cần split nội dung, ưu tiên đọc từ `*.doc` (giữ cấu trúc) nếu PDF là scan; metadata `Tải về` giúp tái tải bản chuẩn khi file local hỏng.


