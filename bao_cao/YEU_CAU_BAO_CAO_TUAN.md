# Yêu cầu báo cáo tuần tới – đồ án "Tìm mộ liệt sĩ"

Năm yêu cầu thầy giao cho buổi báo cáo tới. Mỗi mục ghi rõ: **cần trình bày gì**, **bằng chứng/số liệu** lấy từ hệ thống, **demo thế nào** và **trạng thái**.

Số liệu đo trên cơ sở dữ liệu thật ngày 26/11/2026.

| # | Yêu cầu | Trạng thái |
|---|---|---|
| 1 | Quy tắc duyệt, thông tin liên kết, tổng hợp | ✅ Đã có, đã bổ sung căn cứ cho từng luật |
| 2 | Đánh giá dữ liệu thu thập | ✅ Có số liệu từng nguồn + bộ test chấm điểm |
| 3 | Thử option nhập dữ liệu text (một box) | ✅ Đã làm (API + màn hình app) |
| 4 | Demo, chạy script quá trình thu thập, cào dữ liệu | ✅ Có kịch bản demo bên dưới |
| 5 | Outline data (chương, mục, nội dung từng mục) | ✅ Dàn ý ở mục 5 |

---

## 1. Quy tắc duyệt, thông tin liên kết, tổng hợp

### 1.1. Cần trình bày

**a) Quy tắc duyệt.** Ai được làm gì, bài nào được công khai, cặp khớp nào được báo cho thân nhân. Mỗi quy tắc phải nêu **nguyên nhân** và **căn cứ** (luật, nghị định, mốc lịch sử, số liệu).

Toàn bộ quy tắc nằm trong một file duy nhất là `backend/matching/rules.py`. App và trang quản trị đọc từ file này qua `GET /api/rules/`.

| Mã | Quy tắc duyệt | Căn cứ chính |
|---|---|---|
| D01 | Mọi bài phải được duyệt trước khi công khai | Nghị định 147/2024/NĐ-CP (thông tin trên mạng) |
| D02 | Sửa bài đã duyệt → phải duyệt lại | Chống lách: đăng sạch rồi sửa thành lừa đảo |
| D03 | Từ chối phải ghi lý do, lý do gửi cho người đăng | Minh bạch, có nhật ký thao tác |
| D04 | Gắn cờ nghi lừa đảo theo từ khóa ("chuyển khoản", "ngoại cảm"…) | Điều 174 Bộ luật Hình sự 2015 |
| D05 | Không công khai số điện thoại, email, địa chỉ | Nghị định 13/2023/NĐ-CP; Luật BVDLCN 91/2025/QH15 |
| D06 | Cặp khớp phải được người duyệt xác nhận rồi mới báo; luôn ghi "GỢI Ý, CHƯA XÁC MINH" | Pháp lệnh 02/2020/UBTVQH14, Nghị định 131/2021/NĐ-CP |
| D07 | Chỉ kết nối liên hệ khi các bên đều đồng ý | Nghị định 13/2023 – Điều 11 (sự đồng ý) |
| D08 | Người dùng tự xóa được tài khoản và dữ liệu | Nghị định 13/2023 – Điều 9 (quyền chủ thể dữ liệu) |
| D09 | Dữ liệu chưa rõ nguồn gốc gắn nhãn "chưa xác minh" | Nguyên tắc ghi nguồn gốc dữ liệu |
| D10 | Liên hệ từ kết quả tìm kiếm đi qua người kiểm duyệt, tối đa 5 yêu cầu/ngày | ND 13/2023; chống thu thập SĐT hàng loạt |
| D11 | Dữ liệu admin nhập không có người cung cấp → không có nút liên hệ, chỉ có "Bước tiếp theo" + "Nhờ hỗ trợ xác minh"; có SĐT người cung cấp → phải xác nhận họ đồng ý mới chuyển | ND 13/2023 Điều 11; 98% bản ghi không có người để liên lạc |

**b) Thông tin liên kết.** Hệ thống nối hai mẩu thông tin nói về cùng một liệt sĩ theo hai kiểu:

- **Cặp khớp (MatchPair):** máy chấm điểm 0–100 theo 24 luật (M01–M26), người duyệt quyết định.
- **Yêu cầu liên hệ (mới):** người tìm thấy một bài hoặc bản ghi trên thanh tìm kiếm, bấm "Liên hệ người cung cấp". Yêu cầu đi qua người đăng rồi qua người kiểm duyệt.

**c) Tổng hợp.** Các cặp đã duyệt được gộp vào một **Hồ sơ liệt sĩ (Case)**. Hồ sơ gộp tên, năm, quê, đơn vị từ mọi nguồn, rồi tự tìm lại ứng viên bằng hồ sơ đã gộp. Hai hồ sơ có chung thành viên thì tự gộp lại làm một (`matching/services.py::merge_into_case`).

### 1.2. Demo

1. Mở trang quản trị → **Cặp khớp** → chọn một cặp. Phần mới **"Vì sao điểm là X: các luật đã áp dụng"** liệt kê từng luật, kèm nguyên nhân và căn cứ. Ví dụ: cặp có quê "Hà Nam Ninh" hiện luật M10, kèm dòng "tỉnh Hà Nam Ninh tồn tại 1976–1991, gồm Hà Nam + Nam Định + Ninh Bình".
2. Gọi `GET /api/rules/` để thấy toàn bộ danh mục luật.
3. Đi một vòng duyệt: đăng bài → duyệt → quét so khớp → duyệt cặp → gửi thông báo → hai bên đồng ý → chuyển liên hệ.

---

## 2. Đánh giá dữ liệu thu thập

### 2.1. Chất lượng từng nguồn (tỷ lệ bản ghi có trường đó)

| Nguồn | Số bản ghi | Năm sinh | Năm hy sinh | Quê quán | Đơn vị | Nghĩa trang | Vị trí mộ | Nơi hy sinh |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Danh sách mộ (file Excel, nguồn chưa xác minh) | 583.582 | 43,5% | 79,5% | 16,9% | 9,0% | 100% | 70,1% | 0% |
| chinhsachquandoi.gov.vn (cựu chiến binh khai) | 9.694 | 0% | 100% | 95,9% | 0%* | 77,6% | 0% | 84,3% |
| nguoiduado.vn (hồ sơ theo đơn vị) | 7.183 | 46,3% | 98,7% | 97,8% | 94,7% | 0% | 0% | 99,5% |
| Nhóm Facebook (bài đăng) | 500 bài | – | – | – | – | – | – | – |

\* Cột "Đơn vị" của chinhsachquandoi là đơn vị **tiếp nhận** thông tin (Bộ CHQS tỉnh), không phải đơn vị chiến đấu, nên không dùng để so khớp.

**Nhận xét:**

- **Ba nguồn bổ sung cho nhau.** Danh sách mộ cho biết **mộ ở đâu**, nhưng ít khi ghi quê. Nguồn nguoiduado có **đơn vị và quê**, nhưng không có nghĩa trang. So khớp chính là nối hai nửa thông tin này lại.
- **26.789 mộ không rõ tên** ("Lạc danh" 10.009, "Khuyết danh" 4.027, "Mộ LS chưa x.định tên" 2.962…). Đây là 5 "tên" phổ biến nhất trong kho → đã có luật M05 và đã loại 27.094 mộ này khỏi so khớp (vẫn tìm được bằng ô tìm kiếm).
- **Facebook:** chỉ 112/500 bài ghi rõ họ tên liệt sĩ. 487 bài đang chờ duyệt, 12 đã duyệt, 1 bị từ chối.
- **Trùng giữa các nguồn:** sau khi chấm lại bằng công thức mới, có 2.651 cặp nghi trùng đang chờ duyệt và 9 cặp đã xác nhận trùng.
- **600.459 bản ghi đều "chưa xác minh"**, vì chưa đối chiếu được với cơ quan nhà nước.

### 2.2. Đánh giá chất lượng so khớp bằng dữ liệu test có nhãn

Lệnh: `python manage.py evaluate_matching --sample 300 --decisions --out ../bao_cao/ket_qua_danh_gia.json`.

Kết quả đầy đủ ở [BAO_CAO_TUAN.md](BAO_CAO_TUAN.md#2-dữ-liệu-test-chấm-điểm-để-đánh-giá-hệ-thống). Tóm tắt:

| Phép đo | Kết quả |
|---|---|
| Bộ 34 cặp có nhãn, trước khi sửa | precision 0,75 – recall 1,0 – F1 0,857 (4 cặp khác người bị báo nhầm) |
| Bộ 34 cặp có nhãn, sau khi thêm luật M24 | precision 1,0 – recall 1,0 – F1 1,0 |
| 300 bài giả lập từ mộ thật: tìm lại đúng mộ gốc | 93,7% |
| Mộ gốc đứng đầu danh sách | 73,3% |
| Thời gian xử lý | 0,14 giây/bài, 670 ứng viên/bài |

### 2.3. Cần chuẩn bị thêm

- [ ] Nhờ 1–2 người duyệt thật 50 cặp trong hàng chờ, để có precision đo trên người thật. Hiện mới có 9 cặp được duyệt, chưa có cặp nào bị từ chối, và 2.653 cặp đang chờ.
- [ ] Hỏi nguồn gốc file Excel 600.000 mộ. Nếu xác nhận là của cơ quan nhà nước thì đổi sang nguồn chính thống.

---

## 3. Thử option nhập dữ liệu text (một box)

- **App:** màn hình "Đăng bài mới" → nút **"Không muốn điền nhiều ô? Viết một đoạn, máy đọc giúp"** → màn hình **Đăng nhanh**.
- **API:** `POST /api/posts/parse/` (xem trước, chưa lưu) và `POST /api/posts/quick/` (đăng).
- **Demo:** dán đoạn sau, bấm "Xem máy đọc được gì":

  > Gia đình tôi tìm mộ liệt sĩ Nguyễn Văn Hoạt, sinh năm 1950, quê xã Hải Anh, huyện Hải Hậu, Nam Định. Đơn vị Trung đoàn 24 Sư đoàn 304, hy sinh năm 1972 tại Quảng Trị.

  Máy đọc ra:

  | Trường | Giá trị |
  |---|---|
  | Loại bài | Tìm mộ |
  | Họ tên | Nguyễn Văn Hoạt |
  | Năm sinh | 1950 |
  | Năm hy sinh | 1972 |
  | Xã / Huyện / Tỉnh | Hải Anh / Hải Hậu / Nam Định |
  | Đơn vị | E24 F304 |
  | Còn thiếu | Nghĩa trang |

- **Nếu văn bản có số điện thoại:** máy cảnh báo "nên ghi vào ô liên hệ riêng tư".
- **Ngoài văn bản tự do, có thêm nhập file Excel bất kỳ:** `POST /api/mod/import/` hoặc lệnh `import_excel` (xem báo cáo, mục 3).

---

## 4. Demo, chạy script quá trình thu thập, cào dữ liệu

### Kịch bản demo (khoảng 10 phút)

| Bước | Lệnh | Nói gì |
|---|---|---|
| 1 | `cd crawler` rồi `python crawl_nguoiduado.py --max-pages 2 --show` | Trang là AngularJS, HTML trống → phải dùng trình duyệt thật (Selenium). Mỗi dòng đọc **đủ trường** qua `angular.element(tr).scope().n`, không phải mở trang chi tiết. Nghỉ 1,5 giây giữa các trang để không làm nặng máy chủ. |
| 2 | `python crawl_facebook_group.py --limit 20` | Người dùng tự đăng nhập, script không lưu mật khẩu. Số điện thoại, email, số tài khoản được **che trước khi ghi file**. Tên người đăng chỉ lưu dạng mã băm ẩn danh. |
| 3 | `cd ../backend` rồi `.venv/Scripts/python manage.py import_nguoiduado ../crawl_data/nguoiduado_all.csv` | Nhập **tăng dần** theo mã băm từng dòng: chạy lại thì dòng giống hệt được bỏ qua. |
| 4 | `.venv/Scripts/python manage.py import_excel ../bao_cao/mau_excel_lon_xon.xlsx --source "Thử"` | File Excel "lộn xộn": tiêu đề ở dòng 3, họ/tên đệm/tên tách 3 cột, năm "1950.0", "Chưa rõ", dòng "Tổng cộng", năm sai 1755 → máy tự xử lý và báo theo số dòng. |
| 5 | `.venv/Scripts/python manage.py run_matching` | Chuẩn hóa → tìm ứng viên → chấm điểm → đưa vào hàng chờ. |
| 6 | `.venv/Scripts/python manage.py evaluate_matching` | Bộ test chấm điểm: precision/recall/F1. |

**Chuẩn bị trước buổi demo:**

- [ ] Cài Chrome; `pip install selenium requests`.
- [ ] Kiểm tra mạng, vì trang nguoiduado có thể chậm.
- [ ] Đăng nhập Facebook sẵn trong `crawler/.chrome-profile`.
- [ ] Chạy thử các bước 1–6 một lần trước buổi demo.
- [ ] **Không** demo trên cơ sở dữ liệu thật mà không sao lưu. Bài demo xong dọn bằng `python manage.py cleanup_demo_post <mã bài> --apply`.

---

## 5. Outline data (chương, mục, nội dung từng mục)

Đề cương quyển báo cáo đồ án tốt nghiệp nằm ở **[DE_CUONG_DO_AN.md](DE_CUONG_DO_AN.md)**. File đó ghi cho từng mục: nội dung cần viết, chất liệu có sẵn trong dự án, hình/bảng nên có, và phân bổ số trang.

Khung chương:

| Phần | Nội dung chính | Số trang |
|---|---|---:|
| Mở đầu | Lý do, mục tiêu, phạm vi, phương pháp, đóng góp, bố cục | 4 |
| Chương 1. Tổng quan và khảo sát | Bối cảnh; so sánh nguoiduado / chinhsachquandoi / nhóm Facebook / tra cứu thủ công; khung pháp lý | 10 |
| Chương 2. Cơ sở lý thuyết và công nghệ | So khớp bản ghi, xử lý tiếng Việt, trích xuất văn bản, công nghệ sử dụng | 10 |
| Chương 3. Phân tích và thiết kế | Use case, quy trình nghiệp vụ, quy tắc duyệt D01–D11, kiến trúc, ERD, API, bảo mật | 15 |
| **Chương 4. Dữ liệu và giải pháp so khớp** | Thu thập, làm sạch, nhập Excel, đánh giá chất lượng dữ liệu, chuẩn hóa, trích xuất, công thức điểm M01–M26 | **24** |
| Chương 5. Cài đặt, kiểm thử, đánh giá | Triển khai, ảnh màn hình, 90 + 25 test, kết quả đánh giá so khớp, giới hạn | 12 |
| Kết luận, tài liệu tham khảo, phụ lục | | 3 + phụ lục |

Lưu ý: đối chiếu với mẫu đề cương của khoa/trường trước khi viết.
