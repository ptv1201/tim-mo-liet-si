# Đề cương quyển báo cáo đồ án tốt nghiệp

**Đề tài:** Hệ thống hỗ trợ tìm kiếm thông tin mộ liệt sĩ – thu thập, so khớp dữ liệu và kết nối thân nhân

Mỗi mục ghi ba thứ:
- **Nội dung:** viết gì;
- **Chất liệu có sẵn:** lấy từ file nào trong dự án;
- **Hình/bảng nên có.**

Số trang là gợi ý cho quyển khoảng 70–80 trang, chưa tính phụ lục.

> Trước khi viết, hãy đối chiếu với **mẫu đề cương của khoa/trường**. Nếu trường quy định tên và số chương, hãy giữ nội dung dưới đây nhưng sắp vào đúng khung đó.

---

## Các trang đầu

- Bìa, bìa phụ
- Lời cam đoan, lời cảm ơn
- Tóm tắt đồ án (khoảng 1 trang): bài toán, giải pháp, kết quả chính kèm con số (600.459 bản ghi, 93,7% tìm lại đúng mộ, 90 + 25 test)
- Mục lục, danh mục hình, danh mục bảng
- Danh mục từ viết tắt: API, CSDL, ER, LLM, MVI, ND, NQ, OCR…

---

## Mở đầu (khoảng 4 trang)

| Mục | Nội dung | Chất liệu có sẵn |
|---|---|---|
| 1. Lý do chọn đề tài | Khoảng 1,2 triệu liệt sĩ, nhiều mộ chưa rõ tên hoặc chưa tìm được thân nhân. Thông tin rải rác ở website, nhóm Facebook, file Excel. Thân nhân phần lớn là người cao tuổi và dễ bị lừa ("ngoại cảm", thu phí chỉ mộ). | `BAO_CAO.md`, `Phân tích nghiệp vụ_Phạm Thường Vi.pptx` |
| 2. Mục tiêu | Gom dữ liệu nhiều nguồn; so khớp tự động có người duyệt; kết nối thân nhân với người biết thông tin một cách an toàn; chống lừa đảo; tuân thủ quy định bảo vệ dữ liệu cá nhân. | |
| 3. Đối tượng và phạm vi | Đối tượng: thân nhân, cựu chiến binh, nhân chứng, người quản lý nghĩa trang, tình nguyện viên, người kiểm duyệt. Phạm vi: hệ thống chỉ **gợi ý**, không xác định danh tính chính thức. | `community/models.py::ProviderRole` |
| 4. Phương pháp thực hiện | Khảo sát nguồn dữ liệu → thu thập → làm sạch → thiết kế thuật toán so khớp → xây dựng hệ thống → đánh giá bằng dữ liệu có nhãn và dữ liệu thật. | |
| 5. Đóng góp chính | (1) Kho hơn 600.000 bản ghi từ 4 nguồn; (2) công thức so khớp cho tên/địa danh tiếng Việt có xét tỉnh cũ – mới, mỗi luật kèm căn cứ; (3) quy trình kết nối liên hệ có kiểm duyệt; (4) bộ công cụ đánh giá. | |
| 6. Bố cục quyển | Tóm tắt nội dung từng chương trong 1–2 câu. | |

---

## Chương 1. Tổng quan và khảo sát (khoảng 10 trang)

### 1.1. Bối cảnh bài toán
- Thực trạng tìm mộ liệt sĩ; các bên liên quan và nhu cầu của từng bên.
- Vì sao khó: tên trùng nhiều, giấy tờ thời chiến ghi sai hoặc thiếu, địa danh đổi qua nhiều lần sáp nhập, mộ đã được quy tập về nơi khác.
- **Hình:** sơ đồ các bên liên quan (thân nhân, cựu chiến binh, nghĩa trang, cơ quan nhà nước, tình nguyện viên).

### 1.2. Khảo sát các giải pháp hiện có
- **Bảng so sánh:**
  - Đối tượng so sánh: nguoiduado.vn, chinhsachquandoi.gov.vn, nhóm Facebook tìm mộ, tra cứu thủ công qua Sở Nội vụ / nghĩa trang.
  - Tiêu chí: nguồn dữ liệu, cách tìm, có so khớp tự động không, có kết nối người với người không, kiểm soát lừa đảo, bảo vệ dữ liệu cá nhân.
- **Chất liệu:** `crawler/crawl_nguoiduado.py` (mô tả cách trang hoạt động), `crawler/crawl_facebook_group.py`, `QUY_TRINH_DU_LIEU.md` (mục các nguồn).

### 1.3. Hạn chế của các giải pháp và bài toán đặt ra
- Mỗi nguồn chỉ có một nửa thông tin. Ví dụ danh sách mộ có nghĩa trang nhưng chỉ 16,9% bản ghi có quê; nguoiduado có quê và đơn vị nhưng không có nghĩa trang.
- Tìm kiếm bằng chữ không nối được hai nửa thông tin đó → cần **so khớp bản ghi**.
- Nhóm Facebook thì lộ số điện thoại công khai, không ai kiểm duyệt.

### 1.4. Khung pháp lý liên quan
- Nghị định 13/2023/NĐ-CP và Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15: dữ liệu cá nhân, sự đồng ý, quyền xóa.
- Nghị quyết 202/2025/QH15: sắp xếp còn 34 tỉnh. Các tỉnh hợp nhất thời 1976–1997.
- Pháp lệnh Ưu đãi người có công 02/2020/UBTVQH14, Nghị định 131/2021/NĐ-CP: việc xác định danh tính liệt sĩ thuộc thẩm quyền nhà nước.
- Nghị định 147/2024/NĐ-CP (thông tin trên mạng); Điều 174 Bộ luật Hình sự (lừa đảo).
- **Chất liệu:** `backend/matching/rules.py` (căn cứ đã ghi sẵn cho từng luật).
- ⚠️ Đối chiếu lại số hiệu, ngày hiệu lực của từng văn bản với bản gốc.

---

## Chương 2. Cơ sở lý thuyết và công nghệ (khoảng 10 trang)

### 2.1. Bài toán so khớp bản ghi (Entity Resolution / Record Linkage)
- Bốn bước: chuẩn hóa → tìm ứng viên (blocking) → so sánh từng trường → quyết định.
- Mô hình Fellegi–Sunter (khái niệm), chấm điểm có trọng số, ngưỡng.
- Độ đo giống nhau của chuỗi: Levenshtein, token set ratio, trigram.
- Độ đo đánh giá: precision, recall, F1, ma trận nhầm lẫn.
- **Chất liệu:** `huong_dan/07_so_khop.md`.

### 2.2. Xử lý tên và địa danh tiếng Việt
- Unicode NFC/NFD, bỏ dấu; cấu trúc họ – chữ đệm – tên (Điều 26 Bộ luật Dân sự 2015).
- Biểu thức chính quy (regex).
- **Chất liệu:** `huong_dan/06_chuan_hoa.md`.

### 2.3. Trích xuất thông tin từ văn bản tự do
- Trích xuất bằng luật và regex; mô hình ngôn ngữ lớn (LLM) và rủi ro "bịa" thông tin; che dữ liệu cá nhân trước khi gửi AI.
- **Chất liệu:** `huong_dan/08_trich_xuat_va_ai.md`.

### 2.4. Công nghệ xây dựng hệ thống
- Django, Django REST Framework, PostgreSQL (pg_trgm).
- Android: Kotlin, Jetpack Compose, Clean Architecture, MVI.
- Docker, Caddy.
- Chỉ trình bày phần **được dùng trong đồ án**, mỗi công nghệ kèm lý do chọn.
- **Chất liệu:** `huong_dan/01`–`04`, `10`, `11`.

---

## Chương 3. Phân tích và thiết kế hệ thống (khoảng 15 trang)

### 3.1. Phân tích yêu cầu
- Tác nhân: khách, người dùng (các vai trò người cung cấp), kiểm duyệt viên, quản trị viên.
- **Biểu đồ use case** tổng quát và chi tiết cho các nhóm: đăng bài, tìm kiếm, liên hệ, kiểm duyệt, quản trị dữ liệu.
- Yêu cầu chức năng (bảng); yêu cầu phi chức năng: tốc độ tìm kiếm, bảo mật, dữ liệu cá nhân, dễ dùng cho người cao tuổi.
- **Chất liệu:** `Phân tích nghiệp vụ_Phạm Thường Vi.pptx`, `huong_dan/05_nghiep_vu.md`.

### 3.2. Quy trình nghiệp vụ
- **Biểu đồ hoạt động / tuần tự:**
  - đăng bài (form đầy đủ và một ô) → kiểm duyệt → so khớp → duyệt cặp → thông báo → đồng ý → kết nối;
  - liên hệ từ kết quả tìm kiếm theo 4 trường hợp (luật D11).
- **Biểu đồ trạng thái:** cặp khớp (MatchPair), yêu cầu liên hệ (ContactRequest).
- **Chất liệu:** `bao_cao/BAO_CAO_TUAN.md` (mục 5), `matching/services.py`, `community/contact.py`.

### 3.3. Quy tắc kiểm duyệt
- Bảng D01–D11: quy tắc, nguyên nhân, căn cứ.
- **Chất liệu:** `matching/rules.py`, `bao_cao/YEU_CAU_BAO_CAO_TUAN.md` (mục 1).

### 3.4. Kiến trúc tổng thể
- **Hình:** sơ đồ thành phần (app Android ↔ Caddy ↔ Django ↔ PostgreSQL; crawler; lệnh nhập dữ liệu; tiến trình quét so khớp).
- Kiến trúc app: presentation → domain ← data.

### 3.5. Thiết kế cơ sở dữ liệu
- **Hình:** sơ đồ ERD gồm MartyrRecord, Post, Comment, MatchItem, MatchPair, Case, CaseMember, ContactRequest, Notification, AuditLog, Extraction.
- Lý do của các thiết kế chính: tách MatchItem khỏi dữ liệu gốc; `row_hash` để nhập tăng dần; `version` để không chấm lại cặp không đổi.
- **Chất liệu:** `huong_dan/02_co_so_du_lieu.md`, `matching/models.py`, `community/models.py`.

### 3.6. Thiết kế API và giao diện
- Bảng nhóm API: công khai / người dùng / kiểm duyệt / quản trị.
- Ảnh phác thảo các màn hình chính.
- **Chất liệu:** docstring đầu `community/mod_api.py`.

### 3.7. Thiết kế bảo mật và bảo vệ dữ liệu cá nhân
- Bảng mối đe dọa → biện pháp; đối chiếu từng yêu cầu của Nghị định 13/2023.
- **Chất liệu:** `huong_dan/12_bao_mat_trien_khai_test.md`.

---

## Chương 4. Dữ liệu và giải pháp so khớp (khoảng 22–25 trang – chương trọng tâm)

### 4.1. Nguồn dữ liệu và thu thập
- Bảng 4 nguồn: ai cung cấp, định dạng, số lượng, mức tin cậy, nguồn chính thống hay cộng đồng.
- Crawler nguoiduado: trang dùng AngularJS nên cần Selenium; đọc dữ liệu từ scope; nghỉ 1,5 giây giữa các trang.
- Crawler Facebook: người dùng tự đăng nhập; che dữ liệu cá nhân trước khi ghi file; tên người đăng chỉ lưu dạng mã băm ẩn danh.
- Tính hợp pháp và đạo đức khi thu thập: ghi nguồn, không công khai liên hệ.

### 4.2. Làm sạch và nhập dữ liệu
- Các lỗi dữ liệu thật và cách xử lý: tiền tố "Liệt sĩ/Đ/c", "Chưa rõ", năm dạng số thực, vị trí mộ rỗng, ý nghĩa thật của cột "Đơn vị".
- Nhập tăng dần bằng mã băm dòng: chạy lại không nhân đôi.
- Nhập file Excel bất kỳ: bảng 13 trường hợp file lỗi hay gặp.
- **Chất liệu:** `matching/importing.py`, `matching/excel_import.py`, `bao_cao/BAO_CAO_TUAN.md` (mục 3).

### 4.3. Đánh giá chất lượng dữ liệu
- **Bảng:** tỷ lệ có từng trường theo từng nguồn.
- 26.789 mộ không rõ tên; 98% bản ghi không có người cung cấp; số cặp nghi trùng giữa các nguồn; toàn bộ dữ liệu chưa xác minh.
- Kết luận: ba nguồn **bổ sung cho nhau**, đó là lý do cần so khớp.
- **Chất liệu:** `bao_cao/YEU_CAU_BAO_CAO_TUAN.md` (mục 2.1).

### 4.4. Chuẩn hóa
- Tên: bỏ dấu, bỏ tiền tố danh xưng, tách tên chính.
- Địa danh: 63 tỉnh cũ → 34 tỉnh mới; 20 tỉnh hợp nhất sau 1975; tập "tỉnh cũ" dùng để phân biệt Thái Bình với Hưng Yên.
- Phiên hiệu đơn vị: f/e/d/c.

### 4.5. Trích xuất từ văn bản tự do
- Luật trích xuất; khi nào mới gọi AI; bộ nhớ đệm theo mã băm nội dung.
- Đăng bài một ô.
- Lỗi đã gặp và cách sửa (ví dụ "Nghĩa trang liệt sĩ Trường Sơn" bị hiểu là tên người).

### 4.6. Tìm ứng viên và chấm điểm
- Tìm ứng viên nhiều kênh: chấm khoảng 670 ứng viên thay vì 600.000 bản ghi.
- Công thức: trọng số, độ phủ, các luật chặn M17–M24.
- **Bảng luật M01–M26:** tác dụng, nguyên nhân, căn cứ.
- 4 ví dụ tính tay.
- Ngưỡng 30 / 50 / 60 / 85 và lý do chọn.
- **Chất liệu:** `matching/scoring.py`, `matching/rules.py`, `huong_dan/07_so_khop.md`.

---

## Chương 5. Cài đặt, kiểm thử và đánh giá (khoảng 12 trang)

### 5.1. Cài đặt và triển khai
- Môi trường; Docker Compose (db, web, Caddy); sao lưu.
- **Ảnh chụp màn hình** các chức năng chính: tìm kiếm, đăng bài, đăng nhanh, chi tiết bản ghi kèm "Bước tiếp theo", kiểm duyệt, duyệt cặp kèm "Vì sao điểm là X".

### 5.2. Kiểm thử tự động
- 90 test backend, 25 test Android: bảng theo nhóm chức năng.
- Ví dụ một test viết theo mẫu AAA (Arrange – Act – Assert).

### 5.3. Đánh giá chất lượng so khớp
- **Bộ 34 cặp có nhãn:**
  - trước: precision 0,75 – recall 1,0 – F1 0,857;
  - sau luật M24: 1,0 – 1,0 – 1,0;
  - biểu đồ quét ngưỡng (F1 theo ngưỡng).
- **300 bài giả lập từ mộ thật:** tìm lại 93,7%, đứng đầu 73,3%, 0,14 giây/bài; bảng tỷ lệ tìm lại theo từng kiểu nhiễu.
- **Ảnh hưởng lên hàng chờ:** cặp bài đăng 125 → 2; cặp nghi trùng 1.744 → 2.651.
- Phân tích các trường hợp sai: không nhớ quê (57,8%), cặp khác xã.
- **Chất liệu:** `bao_cao/BAO_CAO_TUAN.md` (mục 2), `bao_cao/ket_qua_danh_gia.json`.

### 5.4. Thảo luận và giới hạn
- Bộ cặp có nhãn do tác giả tự viết, nên chỉ dùng làm test hồi quy.
- Nhiễu do máy tạo, chưa phải bài thật của thân nhân.
- Chưa có đủ quyết định của người duyệt thật.
- Nguồn danh sách mộ chưa xác minh được nguồn gốc.

---

## Kết luận và hướng phát triển (khoảng 3 trang)

- **Kết quả đạt được**, đối chiếu từng mục tiêu ở phần Mở đầu.
- **Hạn chế.**
- **Hướng phát triển:**
  - xác minh nguồn dữ liệu với cơ quan nhà nước;
  - có người duyệt thật để đo precision trên thực tế;
  - luật "khác xã là mâu thuẫn";
  - nhận dạng chữ trên ảnh bia mộ (OCR);
  - kết nối với dữ liệu giám định ADN;
  - màn hình kiểm duyệt yêu cầu liên hệ trên app.

---

## Tài liệu tham khảo

- Văn bản pháp luật: ghi đủ số hiệu, ngày ban hành.
- Tài liệu về record linkage: bài báo Fellegi–Sunter, sách Christen *Data Matching*.
- Tài liệu chính thức của Django, DRF, Android, PostgreSQL pg_trgm, RapidFuzz.
- Các website nguồn dữ liệu, ghi rõ ngày truy cập.
- Trình bày theo chuẩn trích dẫn trường quy định (IEEE hoặc APA).

## Phụ lục

| Phụ lục | Nội dung | Chất liệu |
|---|---|---|
| A | Danh mục đầy đủ 37 luật (M01–M26, D01–D11) kèm căn cứ | `GET /api/rules/` hoặc `matching/rules.py` |
| B | Bộ 34 cặp test có nhãn | `matching/eval/gold_pairs.json` |
| C | Danh sách API | `community/mod_api.py`, `config/urls.py` |
| D | Hướng dẫn cài đặt và chạy | `README.md` |
| E | Bảng 20 tỉnh hợp nhất sau 1975 và thời gian tồn tại | `matching/rules.py::HISTORIC_PROVINCES` |

---

## Phân bổ trang

| Phần | Số trang | Tỷ lệ |
|---|---:|---:|
| Mở đầu | 4 | 5% |
| Chương 1 – Tổng quan, khảo sát | 10 | 13% |
| Chương 2 – Cơ sở lý thuyết | 10 | 13% |
| Chương 3 – Phân tích, thiết kế | 15 | 20% |
| **Chương 4 – Dữ liệu và so khớp** | **24** | **32%** |
| Chương 5 – Cài đặt, kiểm thử, đánh giá | 12 | 15% |
| Kết luận | 3 | 4% |
| **Tổng** | **~78** | |
