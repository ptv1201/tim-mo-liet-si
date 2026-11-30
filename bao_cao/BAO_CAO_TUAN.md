# Báo cáo xử lý góp ý – tuần 26/11/2026

Năm góp ý của thầy và những gì đã làm cho từng góp ý. Mỗi phần có: vấn đề, cách giải quyết, file code, cách kiểm tra và kết quả đo được.

| # | Góp ý | Kết quả |
|---|---|---|
| 1 | Các luật được áp dụng cần ghi rõ nguyên nhân cụ thể (luật, mốc lịch sử…) | Danh mục 37 luật (26 luật so khớp M01–M26, 11 quy tắc duyệt D01–D11). Mỗi luật có nguyên nhân và căn cứ. Mỗi cặp khớp ghi lại luật nào đã quyết định điểm của nó. |
| 2 | Dữ liệu test, chấm điểm để đánh giá hệ thống | Lệnh `evaluate_matching` với 3 phép đo. Phép đo đã phát hiện và sửa một lỗi báo nhầm: precision từ 0,75 lên 1,0. |
| 3 | Xử lý trường hợp nhập file Excel | Nhập file Excel/CSV **bất kỳ**: tự nhận dòng tiêu đề và tên cột, xử lý 13 trường hợp file lỗi hay gặp. Có xem trước, có API cho quản trị viên. |
| 4 | Đăng bài đơn giản không theo form | Màn hình "Đăng nhanh" một ô. Máy đọc ra họ tên, năm, quê, đơn vị để người đăng xem lại trước khi gửi. |
| 5 | Xử lý liên hệ khi tìm kiếm trên thanh tìm kiếm ra kết quả | Nút "Liên hệ người cung cấp" trên kết quả tìm kiếm. Yêu cầu đi qua người đăng rồi qua người kiểm duyệt; không ai thấy số điện thoại của ai. Dữ liệu admin nhập (không có người cung cấp) được xử lý riêng (luật D11). |

Kiểm thử: **90 test backend** (62 cũ + 28 mới) và **25 test Android** (20 cũ + 5 mới), tất cả đều đạt.

---

## 1. Các luật được áp dụng cần ghi rõ nguyên nhân cụ thể

### Vấn đề

Trước đây các con số trong công thức (35 điểm cho tên, chặn ở 45, ở 55, lệch năm 2…) chỉ có chú thích ngắn trong code. Người duyệt nhìn điểm 55 không biết vì sao là 55. Hội đồng hỏi "vì sao Thái Bình và Hưng Yên bị coi là khác nhau?" thì không có căn cứ văn bản để trả lời.

### Cách giải quyết

**a) Một danh mục luật duy nhất.** File `backend/matching/rules.py` gồm 35 luật. Mỗi luật có các phần sau:

| Phần | Ý nghĩa | Ví dụ (luật M09) |
|---|---|---|
| `effect` | Luật làm gì, con số cụ thể | Độ giống tỉnh = 0,3 thay vì 1,0 |
| `reason` | Vì sao cần | Liệt sĩ hy sinh trước 2025 nên quê ghi theo tỉnh cũ; hai tỉnh cũ khác nhau là hai quê khác nhau |
| `basis` | Căn cứ | Nghị quyết 202/2025/QH15: Thái Bình nhập vào Hưng Yên; Hà Nam và Nam Định nhập vào Ninh Bình |
| `kind` | Loại căn cứ | Văn bản pháp luật / Mốc lịch sử / Thống kê dữ liệu thật / Đặc điểm nghiệp vụ |
| `where` | Vị trí trong code | `matching/scoring.py::_province_sim` |

**b) Các nhóm căn cứ:**

| Loại căn cứ | Các luật | Ví dụ căn cứ |
|---|---|---|
| Văn bản pháp luật | M08, M09, M11, D01, D04–D08, D10, D11 | NQ 202/2025/QH15 (34 tỉnh); NQ 15/2008/QH12 (Hà Tây nhập Hà Nội); NĐ 13/2023/NĐ-CP; Luật BVDLCN 91/2025/QH15; Điều 174 BLHS 2015; Pháp lệnh 02/2020/UBTVQH14; NĐ 131/2021/NĐ-CP; NĐ 147/2024/NĐ-CP |
| Mốc lịch sử | M07, M10 | 20 tỉnh hợp nhất sau 1975 kèm thời gian tồn tại (Hà Nam Ninh 1976–1991, Nghệ Tĩnh 1976–1991, Bình Trị Thiên 1976–1989…); các cuộc kháng chiến 1945–1989 |
| Thống kê dữ liệu thật | M04, M05, M12, M14, M15, M18, M19, M21, M22, M24 | 438 bản ghi "Nguyễn Văn An", 50 người trong số đó hy sinh năm 1972; 3.055 bản ghi tên "An"; 10.009 mộ "Lạc danh"; chỉ 17,7% bản ghi có quê |
| Đặc điểm nghiệp vụ / tiếng Việt | M01–M03, M06, M13, M16, M17, M20, M23, D02, D03, D09 | Điều 26 BLDS 2015 (họ, chữ đệm, tên); khai tăng tuổi để nhập ngũ; ký hiệu phiên hiệu f/e/d/c |

**c) Mỗi cặp ghi lại luật đã áp dụng.** Hàm `scoring.score()` trả thêm `breakdown["rules"]`. Ví dụ với cặp "Nguyễn Văn An, 1950, Hà Nam Ninh" và "Nguyễn An, 1951, Nam Định":

```
88.2 điểm, rules: M15, M16, M03 (thiếu tên đệm), M08 (quy đổi tỉnh), M10:ha nam ninh, M06 (năm sinh lệch 1)
```

**d) Hiện cho người duyệt xem.** Trang quản trị web (duyệt cặp) và API app (`GET /api/mod/matches/{id}/` → `rules`) hiện mục **"Vì sao điểm là X"**. Mỗi luật mở ra đủ: tác dụng, nguyên nhân, chi tiết (ví dụ "Tỉnh Hà Nam Ninh tồn tại 1976–1991, gồm Hà Nam + Nam Định + Ninh Bình"), căn cứ. Cặp chấm trước khi có danh mục luật thì được tính lại luật từ hồ sơ hiện tại. Danh mục đầy đủ công khai ở `GET /api/rules/`.

### Phát hiện khi làm: 26.789 mộ không rõ tên vẫn tham gia so khớp

Đếm "tên" phổ biến nhất trong kho thì 5 tên đứng đầu đều không phải tên người:

| "Tên" | Số bản ghi |
|---|---:|
| Lạc danh | 10.009 |
| Khuyết danh | 4.027 |
| Mộ LS chưa x.định tên | 2.962 |
| Chưa rõ tên | 2.685 |
| Mộ chưa rõ họ tên | 1.995 |

Đã thêm **luật M05** và hàm `normalize.is_nameless()`. Các mộ này vẫn nằm trong kho và tìm được bằng ô tìm kiếm, nhưng không đem đi so khớp. "Vô danh" chỉ được nhận khi có dấu, để không loại nhầm người tên thật là "Võ Danh".

**Đã áp dụng vào cơ sở dữ liệu** bằng lệnh `python manage.py fix_nameless_records --apply`: tắt so khớp cho 27.094 mộ và xóa 3 cặp chưa duyệt dính tới chúng. Các mộ nhập mới tự áp dụng luật M05.

### Kiểm tra

- `tests/test_week_features.py::RuleTests` (8 test): mọi luật có đủ nguyên nhân và căn cứ; luật được ghi đúng; API `/api/rules/` hoạt động; nhận đúng mộ không rõ tên.

---

## 2. Dữ liệu test, chấm điểm để đánh giá hệ thống

### Cách làm

Lệnh mới `python manage.py evaluate_matching` có ba phép đo:

**(1) Bộ 24 cặp có nhãn** (`backend/matching/eval/gold_pairs.json`): 12 cặp cùng người, 12 cặp khác người. Mỗi cặp mô phỏng một tình huống thật: thiếu tên đệm, lệch năm, tên tỉnh hợp nhất, An/Anh, Thái Bình/Hưng Yên… Lệnh tính precision, recall, F1 ở ngưỡng 60 và quét các ngưỡng 30–90.

**(2) Dữ liệu thật làm nhiễu.** Lấy ngẫu nhiên 300 bản ghi trong kho 600.000 mộ. Mỗi bản ghi được biến thành "bài đăng của thân nhân" bằng cách làm nhiễu như người thật hay ghi:

| Kiểu nhiễu | Tỷ lệ áp dụng |
|---|---:|
| Bỏ tên đệm | 30% |
| Gõ không dấu | 20% |
| Năm sinh lệch 1 năm | 25% |
| Năm hy sinh lệch 1 năm | 15% |
| Chỉ nhớ huyện/tỉnh | 85% |
| Không nhớ quê | 15% |

Sau đó chạy **đúng quy trình thật** của hệ thống (tìm ứng viên + chấm điểm) và xem có tìm lại được mộ gốc không. Hạt giống ngẫu nhiên cố định (seed 42) nên chạy lại cho đúng kết quả cũ.

**(3) Quyết định của người duyệt:** cặp đã duyệt được tính là đúng, cặp bị từ chối là sai.

### Kết quả

**(1) Bộ cặp có nhãn. Phép đo này đã tìm ra lỗi:**

| | Precision | Recall | F1 | Cặp sai |
|---|---:|---:|---:|---|
| Trước (score-v6) | 0,75 | 1,00 | 0,857 | 4 cặp khác người được ≥ 60 điểm |
| Sau (score-v7, thêm luật M24) | **1,00** | **1,00** | **1,00** | 0 |

Bốn cặp bị báo nhầm trước khi sửa:

| Tình huống | Điểm trước | Điểm sau |
|---|---:|---:|
| Cùng tên, cùng năm; Thái Bình / Hưng Yên | 85,0 | 55,0 |
| Cùng tên, cùng năm; Hà Nam / Nam Định | 85,0 | 55,0 |
| Năm sinh lệch 10 năm (1945 / 1955) | 64,3 | 41,2 |
| Cùng tỉnh nhưng khác huyện, khác trung đoàn | 85,8 | 55,0 |

**Nguyên nhân:** công thức cũ chỉ cộng các trường **giống nhau**. Hai trường mâu thuẫn rõ ràng (khác huyện và khác trung đoàn) không làm điểm giảm đủ.

**Cách sửa (luật M24):** đếm **mâu thuẫn cứng** và **mâu thuẫn mềm**.

- Mâu thuẫn cứng: năm sinh lệch hơn 2 năm, khác huyện, cùng cấp đơn vị nhưng khác số hiệu, khác tên cha mẹ.
- Mâu thuẫn mềm: cùng tỉnh mới nhưng khác tỉnh cũ (tính nửa).
- Nếu số bằng chứng mạnh không vượt số mâu thuẫn thì điểm bị chặn ở 55. Cặp đó không vào hàng chờ, nhưng **vẫn hiện khi quét kỹ** (ngưỡng 50) để người duyệt xem.

Ba điểm thiết kế quan trọng:

- **Khác nghĩa trang không tính là mâu thuẫn**, vì hài cốt có thể đã được quy tập về nơi khác.
- **Khác tỉnh cũ chỉ tính nửa**, vì người khai sau 01/07/2025 có thể đã ghi theo tên tỉnh mới. Ví dụ quê Hải Dương nhưng ghi "Hải Phòng": nếu trùng tên cha thì cặp vẫn được 83,8 điểm.
- **Trung đoàn 24 và Sư đoàn 304 không mâu thuẫn**, vì khác cấp: trung đoàn có thể thuộc sư đoàn đó.

Quét ngưỡng (F1) sau khi sửa:

| Ngưỡng | 30 | 40 | 50 | 55 | **60** | 70 | 80 | 85 | 90 |
|---|---|---|---|---|---|---|---|---|---|
| F1 | 0,667 | 0,667 | 0,800 | 0,800 | **1,000** | 1,000 | 1,000 | 0,957 | 0,957 |

Ngưỡng 60 là ngưỡng **thấp nhất** đạt F1 = 1. Chọn ngưỡng thấp nhất để bỏ sót ít nhất.

> ⚠️ **Lưu ý trung thực:** bộ 24 cặp do em tự viết, và công thức đã được chỉnh theo chính bộ này. Vì vậy kết quả 1,0 **không phải** phép đo khách quan; bộ này chủ yếu dùng làm **test hồi quy** (test `test_gold_set_regression` báo lỗi nếu sau này sửa công thức làm sai cặp nào). Phép đo khách quan là phép (2) bên dưới.

**(2) Dữ liệu thật (300 bài giả lập, seed 42):**

| Chỉ số | Kết quả |
|---|---:|
| Tìm lại đúng mộ gốc (≥ 60 điểm) | **93,7%** |
| Mộ gốc đứng đầu danh sách | **73,3%** |
| Số cặp khác lọt ngưỡng, trung bình mỗi bài | 2,34 |
| Số ứng viên phải chấm mỗi bài | 670 (trong 600.000) |
| Thời gian mỗi bài | 0,14 giây |

Tỷ lệ tìm lại theo kiểu nhiễu:

| Kiểu nhiễu | Số bài | Tìm lại |
|---|---:|---:|
| Ít nhiễu | 120 | 100% |
| Chỉ nhớ huyện/tỉnh | 255 | 100% |
| Bỏ tên đệm | 71 | 95,8% |
| Gõ không dấu | 48 | 91,7% |
| Năm hy sinh lệch 1 | 45 | 88,9% |
| Năm sinh lệch 1 | 28 | 85,7% |
| **Không nhớ quê** | 45 | **57,8%** |

Đọc kết quả:

- Khi thân nhân **không nhớ quê**, chỉ còn tên + năm, nên luật M19 chặn điểm ở 55. Đây là **cố ý**: tên + năm trùng với hàng chục người (50 người "Nguyễn Văn An" hy sinh năm 1972). Cặp vẫn hiện khi quét kỹ.
- "2,34 cặp khác lọt ngưỡng" chưa chắc đều là sai: kho có nhiều mộ trùng giữa các nguồn (1.744 cặp nghi trùng đang chờ duyệt), nên một liệt sĩ có thể xuất hiện 2–3 lần.
- **Giới hạn của phép đo:** chỉ lấy bản ghi có quê quán và năm hy sinh, lấy từ 200.000 bản ghi đầu theo mã; nhiễu do máy tạo ra, chưa phải bài thật của thân nhân.

**(3) Quyết định người duyệt:** mới có 9 cặp được duyệt, 0 cặp bị từ chối, 1.869 cặp còn chờ. Quá ít để kết luận. Cần nhờ người duyệt thật 50 cặp.

Kết quả chi tiết (từng cặp, từng lần trượt) ở `bao_cao/ket_qua_danh_gia.json`.

### Kiểm tra

- Chạy lại: `cd backend` rồi `.venv/Scripts/python manage.py evaluate_matching --sample 300 --decisions`.
- Đổi công thức nên phiên bản tăng từ `score-v6` lên `score-v7`. **Đã chấm lại** toàn bộ 8.893 cặp chưa duyệt bằng công thức mới (quét lại 10.294 mục); cặp đã duyệt giữ nguyên.

### Hàng chờ thay đổi thế nào sau khi chấm lại

| Loại cặp | Chờ duyệt trước | Chờ duyệt sau |
|---|---:|---:|
| Bài đăng ↔ mộ/bản ghi | 125 | **2** |
| Bản ghi ↔ bản ghi (nghi trùng) | 1.744 | **2.651** |

- **Cặp bài đăng giảm mạnh (125 → 2):** đây là tác dụng của luật M24 (mâu thuẫn) và M05 (mộ không rõ tên). Phần lớn bài Facebook chỉ có tên + năm, đúng loại cặp hay báo nhầm. Các cặp này vẫn hiện khi admin bấm **Quét kỹ** (ngưỡng 50).
- **Cặp nghi trùng tăng (1.744 → 2.651):** lần quét lại tìm thêm 917 cặp trùng giữa các nguồn. Kiểm tra ngẫu nhiên thì phần lớn đúng là cùng một người. Ví dụ "Nguyễn Ngọc Quang, 1952/1953, Quảng Yên – Quảng Xương – Thanh Hóa" có ở cả nguoiduado lẫn danh sách mộ; "Tống Văn An, 1943–1969, Hải Anh – Hải Hậu – Hà Nam Ninh" bị ghi 2 lần trong danh sách mộ.
- **Một trường hợp đáng ngờ:** hai bản ghi "Bùi Văn Bình, hy sinh 1968, huyện Như Xuân" nhưng **khác xã** (Mậu Lâm / Thịnh Minh) vẫn được 91,3 điểm. Hướng cải tiến: coi khác xã cũng là mâu thuẫn cứng khi cả hai bên đều ghi xã.

---

## 3. Xử lý trường hợp nhập file Excel

### Vấn đề

Lệnh `import_mo_liet_si` cũ chỉ đọc đúng **một** mẫu file: tiêu đề ở dòng 2, tên cột cố định. File thật từ xã, huyện, nhóm tình nguyện thì mỗi nơi một kiểu.

### Cách giải quyết

Module mới `backend/matching/excel_import.py` đọc file Excel/CSV **bất kỳ**:

| Trường hợp file thật | Xử lý |
|---|---|
| Tiêu đề không ở dòng 1 (có dòng "UBND xã…", dòng trống) | Dò 20 dòng đầu, chọn dòng nhận ra nhiều tên cột nhất |
| Tên cột khác nhau ("Họ và tên", "Tên liệt sĩ", "Ngày hi sinh"…) | Bảng từ đồng nghĩa cho 23 trường, so sau khi bỏ dấu |
| Họ / Tên đệm / Tên tách 3 cột | Ghép lại |
| Quê tách cột Xã / Huyện / Tỉnh | Ghép thành "xã, huyện, tỉnh" |
| Nhiều sheet | Chọn sheet có tiêu đề khớp nhiều nhất (hoặc `--sheet`) |
| Năm là số thực `1950.0`, ô kiểu ngày | Đổi về `1950` và `dd/mm/yyyy` |
| "Chưa rõ", "Không rõ", "-", "?" | Coi là trống |
| Dòng trống, dòng "Tổng cộng", dòng không có tên | Bỏ qua, có đếm theo lý do |
| Năm ngoài 1880 – nay (VD 1755) | Bỏ năm đó, cảnh báo kèm **số dòng** |
| Không có cột mã | Mã = băm nội dung dòng, nên nạp lại không nhân đôi |
| Mộ không rõ tên | Vẫn nhập, không so khớp (luật M05) |
| File `.xls` (Excel 97–2003) | Báo lỗi rõ: "Mở bằng Excel → Lưu thành .xlsx" |
| CSV mã UTF-8 có BOM / Windows-1258 | Thử lần lượt, chuẩn hóa Unicode |

Mọi bản ghi nhập vào đều gắn tên nguồn do người nhập đặt, loại "cộng đồng", trạng thái "chưa xác minh" (luật D09).

**Hai cách dùng:**

- **Lệnh:** `python manage.py import_excel <file> --source "<tên nguồn>"` để xem trước; thêm `--apply` để nhập thật.
- **API cho quản trị viên:** `POST /api/mod/import/` (multipart: `file`, `source`, `dry_run=1|0`). File tối đa 20 MB; file lớn hơn dùng lệnh. Mỗi lần nhập thật được ghi vào nhật ký thao tác.

**Demo với file mẫu "lộn xộn"** (`bao_cao/mau_excel_lon_xon.xlsx`):

```
Sheet 'DS liệt sĩ', tiêu đề ở dòng 3
Cột nhận ra: surname←'Họ', middle←'Tên đệm', given←'Tên', birth←'Năm sinh', commune←'Xã', district←'Huyện',
             province←'Tỉnh', unit←'Đơn vị khi hy sinh', death←'Ngày hi sinh', cemetery←'Nơi an táng'
Cột không dùng: ['STT', 'Ghi chú']
4/6 dòng hợp lệ (1 mộ chưa rõ tên: nhập nhưng không so khớp); bỏ qua: {'thiếu họ tên': 1, 'dòng tổng/ghi chú': 1}
  Dòng 8: năm sinh '1755' không hợp lệ (ngoài 1880–nay), đã bỏ.
```

### Kiểm tra

- `ExcelImportTests` (4 test): xem trước không ghi gì vào cơ sở dữ liệu; nhập 2 lần không nhân đôi; đọc được CSV; báo lỗi `.xls` và file không có cột họ tên; API chỉ cho quản trị viên.

---

## 4. Đăng bài đơn giản không theo form

### Vấn đề

Form đăng bài có hơn 20 ô. Thân nhân thường là người cao tuổi, chỉ muốn chép lại giấy báo tử hoặc kể bằng lời, như cách họ vẫn đăng trên Facebook.

### Cách giải quyết

- **Backend** (`community/quick_post.py`):
  1. Đoán loại bài (tìm mộ / cung cấp) từ từ khóa.
  2. Trích thông tin bằng **đúng bộ luật trích xuất của so khớp**. Bộ luật này miễn phí và cho kết quả ngay; AI chỉ được gọi khi đã bật và văn bản đủ dài.
  3. Tách quê thành xã / huyện / tỉnh và **giữ nguyên dấu** để người đọc dễ xem.
  4. Cảnh báo nếu văn bản có số điện thoại.
  - `POST /api/posts/parse/`: xem trước, chưa lưu.
  - `POST /api/posts/quick/`: đăng bài; có thể gửi kèm các trường người đăng đã sửa lại.
  - Bài **vẫn qua kiểm duyệt** như mọi bài khác. **Nguyên văn** đoạn viết được giữ trong phần mô tả, nên máy trích sai cũng không mất thông tin.
- **App Android** (`presentation/post/QuickPost.kt`): ở màn hình "Đăng bài mới" có nút **"Không muốn điền nhiều ô? Viết một đoạn, máy đọc giúp"**. Màn hình mới gồm: một ô văn bản → nút "Xem máy đọc được gì" → thẻ kết quả (đã đọc được gì, còn thiếu gì, cảnh báo) → nút "Gửi bài".

### Sửa thêm một lỗi cũ của bộ trích xuất

Câu "Nghĩa trang **liệt sĩ Trường Sơn**" bị hiểu "Trường Sơn" là tên người, vì có chữ "liệt sĩ" đứng trước và "Trường" là một họ có thật. Đã sửa: bỏ qua cụm tên đứng ngay sau "nghĩa trang". Phiên bản bộ luật tăng `rules-v4 → rules-v5`, nên lượt quét sau sẽ trích lại 500 bài. Nếu đang bật DeepSeek thì có tốn một ít phí gọi AI.

### Kiểm tra

- `QuickPostTests` (2 test): đọc đúng họ tên, năm, xã/huyện/tỉnh có dấu; bài tạo ra ở trạng thái chờ duyệt; cảnh báo số điện thoại; văn bản quá ngắn bị từ chối.
- Android: `ContactUseCaseTest` – văn bản quá ngắn bị chặn ngay ở app.

---

## 5. Xử lý liên hệ khi tìm kiếm ra kết quả

### Vấn đề

Thân nhân tìm thấy một bài "cung cấp thông tin mộ" hoặc một bản ghi trên thanh tìm kiếm, nhưng không có cách nào liên lạc với người cung cấp. Trước đây kết nối liên hệ chỉ có khi hệ thống tự tạo cặp khớp và người duyệt gửi thông báo. Nhưng nếu công khai số điện thoại thì kẻ gian sẽ thu thập hàng loạt để gọi lừa.

### Cách giải quyết

Bảng mới `ContactRequest` (`community/models.py`) và luồng xử lý trong `community/contact.py`:

```
Bài đăng (người đăng có tài khoản):
  Người tìm bấm "Liên hệ người cung cấp", viết lời nhắn
    → Người đăng nhận thông báo → Đồng ý / Từ chối
    → (đồng ý) Người kiểm duyệt nhận việc, thấy liên hệ riêng tư của HAI bên, chuyển cho nhau
    → Hai bên được báo "Đã kết nối liên hệ"

Bản ghi nguồn / bài nhập từ Facebook (không có tài khoản người đăng):
  Người tìm gửi yêu cầu → thẳng tới người kiểm duyệt (thấy SĐT người cung cấp trong bản ghi,
  hoặc link bài gốc) → liên hệ ngoài hệ thống → đánh dấu "đã chuyển" hoặc "đóng" (phải ghi lý do)
```

**Các luật bảo vệ (D07, D10):**

- API phía người dùng **không bao giờ** trả số điện thoại hay email. Người đăng cũng không thấy số của người tìm.
- Tối đa 5 yêu cầu mỗi ngày mỗi người, cộng thêm giới hạn tần suất 20 yêu cầu/giờ.
- Mỗi bài hoặc bản ghi chỉ có một yêu cầu đang mở cho mỗi người; không gửi được cho bài của chính mình hoặc bài chưa duyệt / đã ẩn.
- App chặn việc ghi số điện thoại vào lời nhắn và hướng sang ô "liên hệ riêng tư".
- Mọi bước đều ghi vào nhật ký thao tác.

**API:**

| Đường dẫn | Ai dùng | Làm gì |
|---|---|---|
| `POST /api/contact-requests/` | Người dùng | Gửi yêu cầu `{post_id \| record_id, message, my_contact}` |
| `GET /api/contact-requests/?box=sent\|received` | Người dùng | Yêu cầu tôi gửi / gửi tới bài của tôi |
| `POST /api/contact-requests/{id}/respond/` | Người đăng | `{"accept": true\|false}` |
| `GET /api/mod/contact-requests/` | Kiểm duyệt | Danh sách chờ chuyển, kèm liên hệ hai bên |
| `POST /api/mod/contact-requests/{id}/act/` | Kiểm duyệt | `{"action": "forwarded"\|"closed", "note"}` |

Trang quản trị web cũng có mục **"Yêu cầu liên hệ"**. Bảng tóm tắt kiểm duyệt có thêm số `contact_requests_waiting`.

**App Android:**

- Nút **"Liên hệ người cung cấp"** trên chi tiết bài (bài đã duyệt, không phải của mình) và chi tiết bản ghi.
- Màn hình **"Yêu cầu liên hệ"** (mở từ trang Thông báo), có hai tab "Gửi đến bài của tôi" và "Tôi đã gửi", kèm nút Đồng ý / Từ chối.
- Bấm vào thông báo liên hệ thì mở thẳng màn hình này.

### Khi bên B là dữ liệu do admin nhập (luật D11)

Dữ liệu nhập hàng loạt không có tài khoản người cung cấp, nên **không có "bên B" để hỏi ý kiến trong app**. Đếm trong cơ sở dữ liệu:

| Nguồn | Bản ghi | Có SĐT người cung cấp |
|---|---:|---:|
| Danh sách mộ (Excel) | 583.582 | 0 |
| nguoiduado.vn | 7.183 | 0 |
| chinhsachquandoi.gov.vn | 9.694 | 5.178 |

Khoảng 98% bản ghi không có ai để liên lạc. Vì vậy mỗi đối tượng có thêm trường `contact_mode`, và app xử lý theo 4 trường hợp:

| `contact_mode` | Đối tượng | Bên A bấm gì | Người kiểm duyệt làm gì |
|---|---|---|---|
| `owner` | Bài đăng có tài khoản | "Liên hệ người cung cấp" | Người đăng đồng ý trong app → kiểm duyệt chuyển liên hệ |
| `external` | Bài nhập từ Facebook | "Liên hệ người cung cấp" | Nhắn tác giả qua link bài gốc, **phải xác nhận họ đồng ý** (`provider_consent=true`) mới chuyển được |
| `provider` | Bản ghi có SĐT người cung cấp (cựu chiến binh khai) | "Liên hệ người cung cấp" | Gọi hỏi người cung cấp, **phải xác nhận họ đồng ý** mới chuyển được. Số khai cho cơ quan nhà nước không có nghĩa là đồng ý cho người lạ gọi. |
| `none` | Bản ghi chỉ có thông tin mộ (danh sách mộ, nguoiduado) | **Không có nút liên hệ.** App hiện **"Bước tiếp theo"** và nút **"Nhờ kiểm duyệt hỗ trợ xác minh"** | Đối chiếu với nghĩa trang / cơ quan chức năng, rồi trả **kết quả xác minh** (bắt buộc ghi) cho bên A |

"Bước tiếp theo" do máy chủ tạo từ chính bản ghi (`contact.next_steps`), gồm:

1. Mộ ở đâu (nghĩa trang, khu / hàng / số mộ).
2. Liên hệ ban quản lý nghĩa trang.
3. Liên hệ UBND xã/phường hoặc Sở Nội vụ tỉnh (chính quyền 2 cấp từ 01/07/2025; mảng người có công chuyển về ngành Nội vụ).
4. Mang theo giấy báo tử, Bằng Tổ quốc ghi công.
5. Hỏi thủ tục giám định ADN.
6. Link bản gốc (nếu có).
7. Cảnh báo không trả tiền cho ai.

**Cặp khớp có một bên là bản ghi cũng theo luật này:**

- Bên kia là mộ trong danh sách (`none`): bỏ bước "Đồng ý kết nối". Màn hình "Kết quả khớp" hiện thẳng "Bước tiếp theo"; gọi `give_consent` sẽ bị từ chối với lời giải thích.
- Bên kia là bản ghi có người cung cấp: khi bên A đồng ý, người kiểm duyệt được nhắc gọi hỏi người cung cấp. Trên trang quản trị phải tích ô "Người cung cấp đã đồng ý" mới đánh dấu chuyển liên hệ được. Việc này được ghi vào nhật ký thao tác.

### Kiểm tra

- `ContactModeTests` (4 test):
  - API bản ghi trả đúng `contact_mode` và "bước tiếp theo";
  - bản ghi không có người cung cấp tự thành yêu cầu xác minh; không "chuyển liên hệ" được; phải ghi kết quả;
  - bản ghi có người cung cấp không chuyển được nếu chưa xác nhận đồng ý;
  - cặp khớp với mộ trong danh sách không có bước đồng ý.
- Android: thêm test "nhờ xác minh gửi đúng loại yêu cầu".

### Kiểm tra (luồng liên hệ chung)

- `ContactRequestTests` (4 test): đi đủ luồng (người tìm → người đăng → kiểm duyệt → thông báo); không lộ số điện thoại ở mọi bước; bản ghi nguồn đi thẳng tới kiểm duyệt; đủ các giới hạn (bài của mình, lời nhắn trống, trùng yêu cầu, quá 5 yêu cầu/ngày, bài đã ẩn).
- Android: `ContactUseCaseTest` (4 test).

---

## Dọn dữ liệu demo hôm trước

Bài demo **#501 "Tìm mộ liệt sỹ"** (Nguyễn Văn An, hy sinh 1974, Hải Phòng; tài khoản `app-test@demo.vn`) đã được xóa bằng lệnh mới `python manage.py cleanup_demo_post 501 --apply`. Những thứ bị xóa cùng bài:

- 934 cặp khớp của bài, trong đó có cặp #9823 đã gửi thông báo và bên bài đăng đã bấm đồng ý chia sẻ liên hệ;
- 3 thông báo liên quan (#21, #22, #23);
- hồ sơ liệt sĩ #13. Bản ghi nguồn trong hồ sơ được tách ra và đánh dấu "cần quét lại".

Bản sao lưu những gì đã xóa nằm ở `backend/media/cleanup_backups/demo_501_20261126-150451.json`. Nhật ký thao tác cũ được giữ nguyên (không sửa lịch sử), có thêm một dòng `demo_cleanup`. Tài khoản `app-test@demo.vn` được giữ lại để tiếp tục dùng thử app.

Lần demo sau: đăng bài thử → demo xong → chạy `cleanup_demo_post <mã bài>` để xem trước, rồi thêm `--apply`.

---

## Việc còn chờ

| Việc | Vì sao chưa làm | Cách làm |
|---|---|---|
| Trích lại 500 bài bằng bộ luật trích xuất mới (rules-v5) | Lượt quét thường chỉ trích lại bài có nội dung đổi; trích lại toàn bộ có thể tốn phí AI nếu đang bật DeepSeek | `.venv/Scripts/python manage.py run_matching --full` (lâu vì dựng lại cả 600.000 bản ghi) |
| Thêm luật "khác xã là mâu thuẫn" | Phát hiện khi kiểm tra cặp nghi trùng sau lần chấm lại | Sửa `scoring.conflicts`, thêm cặp vào `gold_pairs.json` |
| Người duyệt thật duyệt khoảng 50 cặp để đo precision thật | Cần người | Trang quản trị → Cặp khớp |
| Đối chiếu số hiệu văn bản pháp luật với bản gốc | Số hiệu ghi theo hiểu biết, cần kiểm tra trước khi đưa vào báo cáo chính thức | Tra cứu trên cổng văn bản pháp luật |
| Màn hình kiểm duyệt yêu cầu liên hệ trong app Android | Hiện người kiểm duyệt dùng trang quản trị web | Thêm tab vào màn hình Kiểm duyệt |


---

## Cập nhật 27/11/2026: duyệt bài Facebook, sửa luật chấm điểm (score-v8), gộp bản ghi trùng

### 1. Duyệt bài Facebook đang chờ

- Lệnh mới `python manage.py approve_imported_posts --apply --actor <email>` duyệt **358/420** bài Facebook đang chờ.
- Giữ lại **62 bài "chỉ có ảnh"**: tiêu đề hệ thống ghi "chỉ có ảnh", hoặc phần chữ dưới 60 ký tự mà máy không đọc ra họ tên / năm / đơn vị nào. Thông tin của các bài này nằm trong ảnh, cần người đọc ảnh rồi chép ra chữ.
- Mỗi bài duyệt đều ghi nhật ký thao tác.
- **Sửa lỗi:** bài vừa được duyệt trước đây có thể **không được so khớp**, vì máy chỉ đánh dấu "cần quét" khi khóa so khớp thay đổi. Đã sửa trong `pipeline.upsert_item_for_post`.

### 2. Vấn đề người dùng phát hiện: lệch tên đệm

Đo trên hàng chờ sau khi chạy so khớp bằng công thức cũ (score-v7):

| | Cặp bài đăng chờ duyệt | Trong đó khác tên đệm |
|---|---:|---:|
| score-v7 | 208 | **118 (57%)**, điểm 87–92 |
| score-v8 | 81 | **0** |

Ví dụ các cặp sai trước đây: "Nguyễn Văn Sơn" / "Nguyễn Thanh Sơn" (92,2 điểm), "Nguyễn Ngọc Dũng" / "Nguyễn Đức Dũng" (91,2), "Nguyễn Trọng Du" / "Nguyễn Văn Du" (87,4).

**Nguyên nhân:** so chuỗi thông thường thấy hai tên này giống khoảng 80%, vì họ và tên chính đều trùng. Nhưng họ và tên chính của người Việt trùng rất nhiều, nên **tên đệm mới là phần phân biệt người**.

### 3. Thay đổi trong công thức chấm điểm (score-v7 → score-v8)

| Luật | Trước | Sau | Lý do |
|---|---|---|---|
| **M25 (mới)** tên đệm | Khác tên đệm vẫn ~0,8 | Cả hai ghi tên đệm mà khác nhau → độ giống tên ≤ 0,6 → điểm ≤ 40. Một bên thiếu tên đệm, hoặc lồng nhau ("Văn Hữu" / "Hữu"), vẫn ≥ 0,85 | Họ + tên trùng nhiều; tên đệm phân biệt người |
| **M06** năm sinh | Cho lệch 2 năm (0 / 1 / 2 năm = 1,0 / 0,7 / 0,4) | Cho lệch tới **5 năm**: 1,0 / 0,9 / 0,8 / 0,6 / 0,4 / 0,2; lệch hơn 5 năm là mâu thuẫn | Khai tăng tuổi để nhập ngũ (hồ sơ ghi sớm hơn năm sinh thật 1–3 năm), tuổi mụ, âm lịch |
| **M26 (mới)** năm hy sinh | Như năm sinh | Chặt hơn: 1,0 / 0,8 / 0,4; lệch hơn 2 năm là **mâu thuẫn cứng**. Trọng số 10 → **15** | Có ở 80–100% bản ghi, ít sai hơn năm sinh |
| **M13** đơn vị | Chỉ đọc E/F/D/C, trọng số 10; khác cấp (E24 / F304) bị chấm 0 | Đọc thêm Quân khu, Binh trạm, **Đoàn 559** (kể cả ô chỉ ghi "559"), Huyện / Xã / Tỉnh đội, **hòm thư** ("HT 810 860 A10 S21 Y27 C41" → ht810, ht860, c41 và nguyên chuỗi). Khác cấp = không so được (không trừ điểm). Trọng số **15** | 26.451/59.478 bản ghi có ghi đơn vị nhưng trước đây máy không đọc ra phiên hiệu nào |
| M24 mâu thuẫn | 4 loại | Thêm: năm hy sinh lệch > 2, khác tỉnh hoàn toàn | |

Về **hòm thư**: máy chỉ đọc **cách ghi** (số hòm thư, ký hiệu phân đội), **không** tự đổi số hòm thư ra tên sư đoàn, vì chưa có bảng tra nào đã xác minh nguồn. Khác số hòm thư cũng không tính là mâu thuẫn, vì hòm thư thay đổi theo thời gian và chiến trường.

Sau khi đổi cách đọc đơn vị, khóa so khớp của 13.612 bản ghi thay đổi (lệnh mới `refresh_match_keys`).

### 4. Đánh giá lại

**Bộ cặp có nhãn**, mở rộng từ 24 lên **34 cặp**: thêm 3 cặp khác tên đệm, 1 cặp tên đệm lồng nhau, 1 cặp khai tăng tuổi 3 năm, các cặp Đoàn 559, huyện đội, năm hy sinh lệch 4 năm, cùng cấp trung đoàn khác số, khác cấp.

| | Precision | Recall | F1 | Cặp sai |
|---|---:|---:|---:|---|
| score-v7 | 0,80 | 0,94 | 0,865 | 3 cặp khác tên đệm (92,5 điểm), năm hy sinh lệch 4 năm (85,7), bỏ sót cặp cùng huyện đội |
| score-v8 | **1,00** | **1,00** | **1,00** | 0 |

(Vẫn lưu ý: bộ cặp này do em tự viết nên chủ yếu dùng làm test hồi quy.)

**300 bài giả lập từ mộ thật** (seed 42), có thêm kiểu nhiễu "khai tăng tuổi 1–3 năm":

| Chỉ số | Kết quả |
|---|---:|
| Tìm lại đúng mộ gốc (≥ 60 điểm) | **94,7%** |
| Mộ gốc đứng đầu danh sách | 66,0% |
| Cặp sai lọt ngưỡng, trung bình mỗi bài | **1,4** (trước 2,34) |
| Trong đó do khác tên đệm | **0** |
| Khai tăng tuổi 1–3 năm: tìm lại | 85,7% |
| Không nhớ quê: tìm lại | 64,3% |

Lưu ý khi so sánh với lần trước:
- Bộ nhiễu đã thêm một kiểu mới nên mẫu không giống hệt lần trước.
- Tỷ lệ "đứng đầu danh sách" giảm (73,3% → 66,0%) chủ yếu vì kho có nhiều bản ghi trùng của cùng một người, chấm điểm ngang nhau. Khi đó bản trùng có thể đứng trước bản gốc, nhưng vẫn là đúng người.

### 5. Gộp các cặp nghi trùng bản ghi – bản ghi có điểm 100

- Lệnh mới `python manage.py merge_duplicate_records --apply --actor <email>` đã **gộp 1.800 cặp** vào **1.814 hồ sơ liệt sĩ**.
- Gộp nghĩa là duyệt cặp và đưa hai bản ghi vào chung một hồ sơ. **Không xóa bản ghi nào.**
- Nguồn của các cặp đã gộp:

| Nguồn | Số cặp |
|---|---:|
| chinhsachquandoi – chinhsachquandoi | 1.022 (phần lớn do cùng một cựu chiến binh khai hai lần) |
| Danh sách mộ – danh sách mộ | 469 |
| nguoiduado – nguoiduado | 168 |
| nguoiduado – danh sách mộ | 94 |
| chinhsachquandoi – danh sách mộ | 35 |
| chinhsachquandoi – nguoiduado | 14 |

- **Không gộp** mộ không rõ tên. Ví dụ "02 đ/c không nhớ tên" cũng được 100 điểm, nên đã bổ sung luật M05 nhận diện các dạng "không nhớ tên", "02 đ/c…".
- Tên chỉ có một chữ ("Cường") chỉ gộp khi cùng một người cung cấp. Có 2 cặp được để lại cho người duyệt xem.
- Số liệu "quyết định của người duyệt" (1.811 cặp đã duyệt) giờ phần lớn là **gộp tự động**, nên không còn dùng để đo precision của người duyệt thật được.

Hàng chờ sau cập nhật:

| Loại cặp | Chờ duyệt | Đã duyệt |
|---|---:|---:|
| Bài đăng ↔ mộ/bản ghi | 81 | – |
| Bản ghi ↔ bản ghi | 1.011 | 1.811 |

### 6. Các sửa khác trong đợt này

- **Gõ không dấu:** máy đọc được "sinh nam 1950", "que Hai Hau Nam Dinh" (trước chỉ nhận chữ có dấu). Câu chỉ có "hy sinh năm 1972" không còn bị đọc nhầm thành năm sinh. Bộ luật trích xuất lên `rules-v6`.
- **App – đăng bài kiểu Facebook:**
  - nút "+ Đăng bài" mở thẳng màn hình một ô;
  - lối sang form đầy đủ là thẻ lớn "📝 Điền theo mẫu từng ô", chữ to, viền đậm, có lời giải thích; nút chính cao 56dp cho người lớn tuổi.
- **App – liên hệ ngay trên kết quả tìm kiếm:**
  - thẻ bài đăng và thẻ bản ghi có người cung cấp: nút "Liên hệ người cung cấp";
  - thẻ bản ghi do admin nhập: "Xem bước tiếp theo" và "Nhờ kiểm duyệt hỗ trợ xác minh" (luật D11).
- **Cơ sở dữ liệu SQLite:** tăng thời gian chờ khóa lên 30 giây. Trước đây lượt quét nền bị lỗi "database is locked" khi người kiểm duyệt đang duyệt trên app.

### 7. Lệnh dùng trong đợt này (theo thứ tự)

```
approve_imported_posts --apply --actor admin@demo.vn
run_matching                                # so khớp với luật cũ, lấy mốc so sánh
refresh_match_keys --units --posts --open-pairs
run_matching                                # chấm lại bằng score-v8
merge_duplicate_records --apply --actor admin@demo.vn
evaluate_matching --sample 300 --decisions --out ../bao_cao/ket_qua_danh_gia.json
```

Còn lại: 3.244 mục thuộc các hồ sơ vừa gộp được đánh dấu quét lại (để tìm ứng viên bằng hồ sơ đã gộp). Lượt quét định kỳ sau sẽ xử lý.

---

## Cập nhật 27/11/2026 (tối): 3 nút cập nhật dữ liệu nguồn cho quản trị viên

App → Kiểm duyệt → **📥 Dữ liệu** (chỉ quản trị viên thấy). Màn hình "Cập nhật dữ liệu nguồn" có 3 nút lớn:

| Nút | Máy chủ làm gì | Thời gian |
|---|---|---|
| 🔄 Cập nhật nguoiduado.vn | Chạy `crawler/crawl_nguoiduado.py --refresh`: đơn vị nào có thêm liệt sĩ thì đọc lại từ trang 1, bỏ qua ID đã có → ghi thêm vào `crawl_data/nguoiduado_all.csv` → `import_nguoiduado` | 10–40 phút |
| 🔄 Cập nhật chinhsachquandoi.gov.vn | Chạy `crawler/crawl_lietsi.py --update --headless`: duyệt các trang danh sách, **chỉ mở trang chi tiết của ID chưa có** → ghi thêm vào `crawl_data/lietsi_data.csv` → `import_lietsi_ccb` | 30–60 phút |
| 📄 Nhập file Excel/CSV | Chọn file trên điện thoại → đặt tên nguồn → **Xem trước** (cột nhận ra, số dòng hợp lệ, cảnh báo theo số dòng, vài dòng đầu) → **Nhập** (chạy nền) | vài giây – vài phút |

**Cơ chế chung** (`backend/matching/data_jobs.py`, giống lượt quét so khớp):
- Chạy nền trên máy chủ, chỉ một tác vụ một lúc. Có nhịp tim 15 giây; máy chủ khởi động lại thì tác vụ được báo "bị gián đoạn".
- App hiện tiến độ ("trang 12/970: 10 dòng, 2 mới") và nhật ký, cập nhật mỗi 3 giây. Có nút **Dừng**.
- Nhập **tăng dần**: dòng giống hệt bỏ qua; chỉ khi có bản ghi mới hoặc đổi thì các bài đăng đang mở mới được đánh dấu quét lại. Sau đó bấm "Quét nhanh" để so khớp.
- Dừng giữa chừng thì phần đã cào vẫn nằm trong file CSV; lần sau bấm lại sẽ bỏ qua các ID đã có.
- API: `GET/POST /api/mod/data-jobs/` (`{"kind": "nguoiduado"|"chinhsachquandoi"}`, `{"action": "cancel"}`); `POST /api/mod/import/` (`dry_run=1` xem trước, `dry_run=0` nhập nền, file tối đa 50 MB).

**Sửa crawler chinhsachquandoi** (`crawler/crawl_lietsi.py`):
- Thêm chế độ `--update`, `--headless`, `--max-pages`, `--stop-after-known`. Chạy không tham số thì vẫn như cũ.
- Phát hiện lỗi: Chrome mới tự nâng `http://` lên `https://`, mà trang chỉ chạy http, nên chạy ẩn nhận về trang trống. Đã tắt tính năng tự nâng cấp.
- Không tải được trang danh sách nào thì báo **lỗi** chứ không báo "xong, thêm 0".

**Đã chạy thử thật:** chinhsachquandoi 2 trang → 20 dòng đều đã có, 0 mới, CSV không bị ghi trùng, nhập giữ nguyên 9.693 dòng. nguoiduado chạy ẩn đọc được 5 đơn vị, 24 dòng mỗi trang.

**Yêu cầu máy chủ:** cần Google Chrome và một Python có Selenium (tự tìm, hoặc đặt biến `CRAWLER_PYTHON`). Máy chủ Docker hiện chưa cài Chrome, nên 2 nút cào lại chỉ chạy được khi backend chạy trên máy có Chrome; nút nhập Excel chạy được ở mọi nơi.

Test: thêm 4 test `DataJobTests`, gồm một test chạy **đúng đường đi thật** (tiến trình con → CSV → lệnh nhập) bằng crawler giả, không cần Chrome. Backend: 94 test đều đạt.


## Cập nhật 29–30/11/2026: đọc ảnh bài đăng bằng DeepSeek (luật D12)

**Mục đích:** nhiều bài Facebook chỉ có thông tin trong ảnh (giấy báo tử, lý lịch, bia mộ, danh sách nghĩa trang). Đọc các ảnh này để (a) bổ sung ô còn trống của bài tìm mộ, (b) nhập danh sách mộ thành dữ liệu đóng góp cộng đồng.

**Cách làm** (`backend/matching/image_reader.py`, mô hình `deepseek-flash`, tắt thinking):
- Mỗi ảnh gửi kèm **tiêu đề và loại bài của chính bài đó**. Không gửi nội dung bài, để model không chép chữ trong bài sang như thể đọc từ ảnh.
- Model trả JSON: loại ảnh, đọc được không, hữu ích không, danh sách người (tên, năm sinh, năm hy sinh, quê, đơn vị, nơi an táng…).
- Bỏ các trường hợp sau:
  - ảnh mờ hoặc không có thông tin;
  - người chỉ đọc được một chữ tên;
  - người chỉ có tên mà không có thông tin nào khác.
- Số điện thoại và địa chỉ chi tiết bị che.
- Kết quả lưu 1–1 với ảnh (`ImageReading`), kèm mã băm nội dung, nên ảnh đã đọc không đọc lại.
- **Bài tìm mộ:** chỉ bổ sung từ giấy tờ của người **trùng tên với liệt sĩ của bài**. Nếu nhiều ảnh ghi khác nhau (VD năm hy sinh), bỏ trường đó.
- **Bài danh sách:**
  - Gồm bài cung cấp thông tin, bài có tiêu đề ghi "danh sách", hoặc bài mà ảnh có từ 3 bia mộ trở lên.
  - Mỗi người đọc được thành một bản ghi nguồn "Đóng góp cộng đồng – danh sách đọc từ ảnh bài Facebook", trạng thái **chưa xác minh**.
  - Mã bản ghi `p{bài}-i{ảnh}-{dòng}` trỏ ngược về đúng bài và ảnh gốc.
  - Với bài bị xếp nhầm là "tìm mộ" (VD "GỬI VỀ QUÊ HƯƠNG NINH BÌNH" kèm ảnh nhiều bia mộ): chỉ nhập người đọc từ **bia mộ hoặc danh sách**, và bỏ người trùng tên liệt sĩ mà bài đang tìm.

**Kết quả chạy thật (1.096 ảnh của 500 bài, 64 phút):**

| Chỉ số | Số lượng |
|---|---|
| Ảnh hữu ích | 872 |
| Ảnh mờ / không đọc được | 86 |
| Ảnh đọc được nhưng không có thông tin | 138 |
| Lỗi | 0 |
| Loại ảnh | bia mộ 484 · giấy báo tử 113 · lý lịch 108 · danh sách 63 · giấy tờ khác 103 |
| Bản ghi cộng đồng nhập từ ảnh | **1.085** |
| Bài có ảnh hữu ích (hồ sơ so khớp được dựng lại) | 336 |
| Chi phí | khoảng **$0,83** theo giá cao điểm (thực tế thấp hơn vì chạy ngoài giờ cao điểm); 1,0 triệu token vào (55% trúng cache), 0,57 triệu token ra |

**Kiểm tra ảnh gắn đúng bài:**
- 1.085/1.085 bản ghi có `post_id` và `image_id` trỏ đúng một ảnh thuộc đúng bài đó.
- Tên trong mọi bản ghi đều có trong kết quả đọc của chính ảnh gốc.
- Có 21 bài tìm mộ mà ảnh chỉ có người **khác tên** với liệt sĩ của bài; các bài này không bị bổ sung nhầm.
- 47 người đọc từ giấy báo tử hoặc lý lịch trong bài tìm mộ không được nhập thành "mộ đã tìm thấy".

**So khớp sau khi nhập:** 262 cặp mới vào hàng chờ duyệt.
- 255 cặp là bản ghi từ ảnh **nghi trùng** với bản ghi đã có, phần lớn là mộ đã có trong nguoiduado hoặc chinhsachquandoi.
- 7 cặp nối bản ghi từ ảnh với bài đăng.

**Lệnh:**
- `python manage.py read_post_images [--limit N] [--post ID] [--show]` để đọc ảnh mới.
- `python manage.py read_post_images --reimport` để nhập lại từ kết quả đã đọc, không gọi API.
- Mỗi lượt quét so khớp tự đọc tối đa `MATCH_IMAGES_PER_RUN` (mặc định 30) ảnh mới.

Test: thêm 4 test `ImageReadingTests`, gồm trường hợp bài bị xếp nhầm loại và ảnh của bài khác không bị tính vào. Backend: 99 test đều đạt.
