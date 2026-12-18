# Báo cáo tuần – 03/12/2026

Hai nội dung chính:
1. Đánh giá dữ liệu đã thu thập: số lượng, chất lượng từng nguồn, các vấn đề phát hiện được.
2. Hướng dẫn chạy demo crawl dữ liệu nguoiduado.vn, hiển thị cửa sổ Chrome để quan sát.

Số liệu đo trực tiếp trên cơ sở dữ liệu ngày 03/12/2026.

---

## 1. Đánh giá dữ liệu thu thập

### 1.1. Tổng quan các nguồn

Kho hiện có **653.433 bản ghi liệt sĩ** từ 5 nguồn, cộng **610 bài đăng** lấy từ một nhóm Facebook tìm mộ.

| Nguồn | Cách thu thập | Số bản ghi | Loại nguồn |
|---|---|---:|---|
| Danh sách mộ liệt sĩ (file Excel ~600.000 dòng) | Lệnh `import_mo_liet_si` | 583.582 | Cộng đồng, chưa rõ nguồn gốc file |
| File danh sách đính kèm bài đăng (Google Sheet bài #211) | Tự tải file từ link trong bài, nạp nếu có danh sách | 51.877 | Cộng đồng |
| chinhsachquandoi.gov.vn – cựu chiến binh cung cấp | Crawler Selenium `crawl_lietsi.py` | 9.694 | Nhà nước |
| nguoiduado.vn – hồ sơ theo đơn vị | Crawler Selenium `crawl_nguoiduado.py` | 7.183 | Cộng đồng (tình nguyện) |
| Danh sách đọc từ ảnh bài Facebook | DeepSeek đọc ảnh (luật D12) | 1.097 | Cộng đồng |
| *Bài đăng nhóm Facebook* | Crawler `crawl_facebook_group.py` | *610 bài, 5.824 ảnh* | Bài đăng, qua kiểm duyệt |

Bảng trên là số liệu lúc đầu tuần. Sau khi nạp hai nguồn mới (cập nhật 08/12):
- nguồn đọc ảnh: 43.303 bản ghi (mục 1.5);
- nguoiduado theo nghĩa trang: 251.619 bản ghi (mục 1.6);
- kho có **947.258 dòng nguồn**; sau khi gộp trùng, tìm kiếm hiện 798.730 bản ghi.

### 1.2. Chất lượng từng nguồn: tỷ lệ bản ghi có từng trường (%)

| Nguồn | Năm sinh | Năm hy sinh | Quê quán | Đơn vị | Nghĩa trang | Vị trí mộ | Nơi hy sinh |
|---|---:|---:|---:|---:|---:|---:|---:|
| Danh sách mộ (Excel) | 43,5 | 79,5 | **16,9** | 9,0 | **100** | 70,1 | 0 |
| File đính kèm bài đăng | 84,6 | 90,5 | 98,6 | 3,0 | 59,6 | 0 | 68,5 |
| chinhsachquandoi.gov.vn | 0 | 100 | 95,9 | 0* | 77,6 | 0 | 84,3 |
| nguoiduado.vn (theo đơn vị) | 46,3 | 98,7 | 97,8 | **94,7** | **0** | 0 | 99,5 |
| Danh sách đọc từ ảnh | 76,6 | 84,4 | 89,0 | 42,3 | 49,9 | 25,9 | 27,1 |

\* Cột "đơn vị" của chinhsachquandoi là đơn vị **tiếp nhận** thông tin (Bộ CHQS tỉnh), không phải đơn vị chiến đấu, nên không dùng để so khớp.

**Nhận xét:**
- **Các nguồn bổ sung cho nhau.** Đây là lý do cần so khớp:
  - Danh sách mộ cho biết **mộ ở đâu** (100% có nghĩa trang, 70% có vị trí mộ), nhưng chỉ 16,9% ghi quê quán.
  - nguoiduado theo đơn vị có **quê và đơn vị chiến đấu**, nhưng không có nghĩa trang.
  - Người tìm mộ thường chỉ nhớ tên, quê và đơn vị, tức đúng phần danh sách mộ thiếu.
- **Năm hy sinh** là trường đầy đủ nhất (80–100%), nên được dùng làm kênh tìm ứng viên chính sau tên.
- **Năm sinh** thiếu nhiều (0–46% ở 3 nguồn lớn), và thường lệch do khai tăng tuổi để nhập ngũ, nên công thức chỉ cho trọng số 10.
- **Tên cha mẹ** gần như không có (dưới 2%). Trường này rất mạnh để phân biệt người nhưng hiếm khi dùng được.

### 1.3. Các vấn đề chất lượng phát hiện được

| Vấn đề | Số liệu | Xử lý |
|---|---|---|
| Mộ không rõ tên | 27.133 bản ghi. 5 "tên" phổ biến nhất trong kho đều không phải tên người: "Lạc Danh" 8.994, "Mộ LS chưa x/định tên" 2.962, "Khuyết danh" 2.617, "Mộ chưa rỏ họ tên" 1.995, "Chưa rõ tên" 1.921 | Luật M05: vẫn tìm được bằng ô tìm kiếm, nhưng không đem đi so khớp |
| Năm hy sinh bất thường | Khoảng 2.600 bản ghi hy sinh trước 1945 (riêng 1930–1934 có 1.551) và 88 bản ghi sau năm 2000 | Chưa sửa. Nhiều khả năng là nhầm cột năm sinh / năm hy sinh, hoặc lỗi gõ; cần đối chiếu |
| Trùng giữa các nguồn | 2.500 cặp nghi trùng bản ghi – bản ghi đang chờ duyệt; 593 cặp trùng chắc chắn đã tự gộp (luật M27); 2.315 hồ sơ liệt sĩ đã hình thành | Tự gộp cặp 100 điểm cùng họ tên – quê – năm hy sinh; còn lại để người duyệt |
| Tên khác dấu | 524 cặp chờ duyệt có tên giống nhau khi bỏ dấu nhưng khác dấu ("Trí/Tri", "Tám/Tâm") | Luật M28: không bao giờ được 100 điểm, không tự gộp |
| Chưa xác minh | 100% bản ghi (653.433) ở trạng thái "chưa xác minh". Chỉ chinhsachquandoi là nguồn nhà nước | Gắn nhãn trên app; cần hỏi nguồn gốc file Excel 583.582 dòng |
| Thông tin liên hệ người cung cấp | Chỉ 5.178 bản ghi (chinhsachquandoi) có SĐT người cung cấp | Không công khai; dữ liệu sưu tầm chỉ để link bài gốc (luật D11) |

### 1.4. Bài đăng Facebook

- **610 bài**: 595 đã duyệt, 2 chờ duyệt (bài chỉ có ảnh không đọc được), 13 bị trả về. Gồm 396 bài tìm mộ và 214 bài cung cấp thông tin.
- **Chỉ 112/610 bài ghi rõ họ tên liệt sĩ trong phần chữ.** Phần còn lại để thông tin trong ảnh, hoặc gọi theo quan hệ họ hàng ("tìm mộ ông cháu là…"). Vì vậy đọc ảnh là bắt buộc nếu muốn dùng được nguồn này.
- **Tuần này đã crawl thêm 110 bài** của một thành viên tình nguyện chuyên đăng danh sách mộ theo nghĩa trang, gồm 4.719 ảnh. Ví dụ: NTLS Quốc gia Trường Sơn (10.189 mộ, 15 phần), NTLS TP Hồ Chí Minh (5.723 mộ), liệt sĩ quê Thái Bình (8.762), Hải Dương – Hải Hưng (8.147).
  - Lần nhập đầu, máy đoán sai 80 bài là "tìm mộ". Đã sửa luật đoán loại: bài mở đầu bằng "NTLS…" hoặc có "danh sách" kèm nghĩa trang được xếp là "cung cấp thông tin".
  - Cả 110 bài đã được duyệt.

### 1.5. Đọc ảnh bằng DeepSeek (luật D12)

**Đợt 1** (1.096 ảnh của 500 bài đầu):

| Chỉ số | Kết quả |
|---|---|
| Ảnh hữu ích | 872 |
| Ảnh mờ, bỏ qua | 86 |
| Ảnh không có thông tin | 138 |
| Bản ghi nhập được | 1.085 |
| Bản ghi trỏ đúng bài và ảnh gốc | 1.085/1.085 |
| Chi phí | khoảng 0,83 USD |

**Đợt 2** (4.719 ảnh của 110 bài mới): **tạm dừng ngày 04/12** theo yêu cầu chủ dự án, ở 1.886/4.719 ảnh.
- 1.880/1.886 ảnh đọc được danh sách mộ, ra **41.678 người**. Tổng nguồn "đọc từ ảnh" hiện là 43.303 bản ghi.
- Tiến độ theo bài: 31 bài đọc xong, 10 bài đọc dở, 69 bài chưa đọc.
- Thử 1 ảnh của danh sách Hải Dương: đọc đúng 13 người, có họ tên, năm sinh, năm hy sinh, quê.
- Chi phí khoảng 0,0028 USD/ảnh. Lượt quét so khớp mặc định không đọc ảnh nữa (`MATCH_IMAGES_PER_RUN=0`); khi đọc tiếp thì đặt lại 30.

**Trùng lặp của dữ liệu đọc từ ảnh:**
- Nạp lặp: 0. Chạy lại lệnh nạp không nhân đôi bản ghi.
- Khoảng 3.900 bản ghi trùng ngay trong nguồn ảnh, vì cùng danh sách được đăng ở nhiều bài.
- 25.441/43.303 bản ghi (59%) đã có ở nguồn khác, chủ yếu file Excel.
- Sau khi áp luật D15: **28.820 bản ghi gộp ngay**, 5.724 cặp gần giống chờ duyệt. Xem ngẫu nhiên 8 cặp đã gộp, cả 8 đúng là một người.

### 1.6. Nguồn mới: nguoiduado.vn theo nghĩa trang

Trang https://www.nguoiduado.vn/danh-sach-nghia-trang có **873 nghĩa trang** (73 trang, mỗi trang 12 nghĩa trang). Khảo sát cho thấy mỗi nghĩa trang có thể có hai loại dữ liệu:

| Loại dữ liệu | Có ở đâu | Ví dụ |
|---|---|---|
| Ảnh bia mộ (**không thu thập**, kể cả tên file ảnh) | Mọi nghĩa trang | NTLS Quảng Xuân 173 ảnh, NTLS Ba Dốc 815 ảnh |
| Bảng danh sách liệt sĩ | Chỉ các nghĩa trang người quản trị trang đã nạp file (`ImportStatus = 1`) | NTLS Ba Dốc: 1.122 liệt sĩ, 47 trang |

- **Bảng danh sách có đúng phần nguồn theo đơn vị đang thiếu:** nghĩa trang và **vị trí mộ (lô, hàng, số mộ)**. Thử trên 48 dòng của NTLS Ba Dốc: 100% có vị trí mộ, 87,5% có quê, 68,8% có năm hy sinh.
- Nghĩa trang chưa nạp file thì trang chi tiết hiện "Tổng 0 trang". Đó là **không có bảng**, không phải lỗi tải.
- Crawler mới `crawler/crawl_nguoiduado_nghiatrang.py` và lệnh nhập `import_nguoiduado_nghiatrang` (nguồn "nguoiduado.vn – Danh sách mộ theo nghĩa trang").
**Kết quả crawl toàn bộ (xong 04/12):**
- 536/873 nghĩa trang có bảng danh sách; thu được **251.619 liệt sĩ** của 532 nghĩa trang.
- Tỷ lệ có từng trường:

| Năm sinh | Năm hy sinh | Quê quán | Đơn vị | Nghĩa trang | Vị trí mộ | Nơi hy sinh |
|---:|---:|---:|---:|---:|---:|---:|
| 56,5 | 83,7 | **86,1** | 46,3 | **100** | 39,9 | 0 |

- So với file Excel (16,9% có quê), nguồn này **vừa có nghĩa trang vừa có quê** ở phần lớn bản ghi. Vì vậy nó là cầu nối tốt giữa bài tìm mộ (thường chỉ nhớ quê) và vị trí mộ.

**Trùng lặp khi nạp (luật D15):**
- **88.211/251.619 bản ghi (35%) trùng chắc chắn với bản ghi đã có và đã gộp ngay khi nạp.** Phần lớn trùng với file Excel, vì cùng là danh sách mộ theo nghĩa trang.
- Khoảng 32.000 cặp gần giống vào hàng chờ duyệt: 4.077 cặp ở đợt nạp thử và 27.972 cặp ở đợt nạp đầy đủ.
- Không xóa dòng nguồn nào. Tìm kiếm hiện một bản ghi đại diện kèm mục "Nguồn khác cùng ghi nhận".
- Sau cả hai nguồn mới: kho có **947.258 dòng nguồn**, tìm kiếm hiện **798.730** bản ghi (ẩn 148.528 bản ghi đã gộp).

### 1.7. Kết luận

- **Đủ cho bài toán:** kho đủ lớn và đa dạng nguồn để so khớp có ý nghĩa. Thử trên 300 bài giả lập từ dữ liệu thật, hệ thống tìm lại đúng mộ gốc 94,0%.
- **Hạn chế lớn nhất là độ tin cậy:**
  - toàn bộ dữ liệu chưa được đối chiếu với cơ quan nhà nước;
  - nguồn lớn nhất (583.582 dòng) chưa rõ nguồn gốc file.
- **Cần làm tiếp:**
  - kiểm tra khoảng 2.700 bản ghi có năm hy sinh bất thường;
  - nhờ người duyệt thật duyệt mẫu khoảng 200 cặp nghi trùng để đo precision;
  - xin phép quản trị nhóm Facebook trước khi công khai bài lấy từ nhóm.

---

## 2. Hướng dẫn demo: crawl nguoiduado.vn, hiển thị Chrome để quan sát

### 2.1. Chuẩn bị (làm một lần, trước buổi demo)

1. Cài Google Chrome.
2. Cài thư viện cho Python hệ thống:
   ```powershell
   pip install selenium requests
   ```
3. Kiểm tra mạng: trang nguoiduado có thể tải chậm, mỗi trang mất vài giây.
4. Chạy thử các lệnh dưới đây một lần.

Mọi lệnh demo ghi ra file **riêng** (`--out ...demo...`), không lẫn vào dữ liệu thật.

### 2.2. Demo 1: crawl hồ sơ liệt sĩ theo đơn vị (khoảng 2 phút)

```powershell
cd "C:\Users\Admin\Desktop\nhất định thành công\crawler"
python crawl_nguoiduado.py --show --max-pages 1 --out ..\crawl_data\demo_nguoiduado.csv
```

- `--show`: hiện cửa sổ Chrome. Bỏ cờ này thì chạy ẩn.
- `--max-pages 1`: mỗi đơn vị chỉ lấy trang đầu (5 đơn vị × 24 dòng).

**Quan sát trên màn hình và nói gì:**

| Bước | Trên Chrome | Giải thích |
|---|---|---|
| 1 | Trang "Danh sách đơn vị" mở ra; lúc đầu trống, vài giây sau mới hiện | Trang viết bằng **AngularJS**: HTML ban đầu không có dữ liệu, JavaScript tải về sau. Vì vậy phải dùng trình duyệt thật (Selenium), không đọc HTML thường được |
| 2 | Chrome lần lượt mở từng đơn vị (Điện Biên Phủ, F7 Tàu Ô, Sư đoàn 390…) | Script đi qua mọi đơn vị trên trang danh sách |
| 3 | Bảng chỉ hiện 4 cột: họ tên, năm sinh, quê, ngày hy sinh | Nhưng mỗi dòng gắn với một đối tượng dữ liệu đủ ~15 trường (đơn vị, nơi hy sinh, người thân…). Script đọc thẳng qua `angular.element(tr).scope().n`, **không phải mở từng trang chi tiết** |
| 4 | Cửa sổ dòng lệnh in "trang 1/…: 24 dòng, ghi mới 24" | Nghỉ 1,5 giây giữa các trang để không làm nặng máy chủ trang tình nguyện |

**Chạy lại cùng lệnh** để cho thấy việc thu thập tăng dần: lần hai báo "ghi mới 0", vì ID đã có trong file được bỏ qua.

### 2.3. Demo 2: crawl danh sách mộ theo nghĩa trang (nguồn mới, khoảng 3 phút)

```powershell
python crawl_nguoiduado_nghiatrang.py --show --max-cemeteries 3 --max-pages 2 --out ..\crawl_data\demo_nghiatrang.csv
```

| Bước | Trên Chrome | Giải thích |
|---|---|---|
| 1 | Trang "Danh sách nghĩa trang", 12 nghĩa trang mỗi trang | Script đọc tên, tỉnh và cờ "đã có bảng danh sách" của từng nghĩa trang. Ảnh bia mộ không thu thập |
| 2 | Dòng lệnh: "3 nghĩa trang; 1 nghĩa trang có bảng danh sách" | Chỉ nghĩa trang có bảng mới cần vào; nghĩa trang khác chỉ có ảnh |
| 3 | Chrome mở NTLS Ba Dốc, bảng 1.122 liệt sĩ / 47 trang hiện ra sau vài giây | Mỗi dòng có **vị trí mộ** "Lô 3, Hàng 48, Số 19", đúng phần mà nguồn theo đơn vị thiếu |
| 4 | Chrome bấm "»" sang trang 2 | Script bấm nút phân trang như người dùng, chờ dữ liệu trang mới rồi mới đọc |

Kết quả: hai file `demo_nghiatrang.csv` (liệt sĩ) và `demo_nghiatrang_ds.csv` (danh sách nghĩa trang: tên, tỉnh, có bảng hay không, link).

### 2.4. (Tùy chọn) Nhập kết quả demo vào hệ thống: xem trước, không ghi

```powershell
cd ..\backend
.\.venv\Scripts\python.exe manage.py import_nguoiduado ..\crawl_data\demo_nguoiduado.csv --dry-run
.\.venv\Scripts\python.exe manage.py import_nguoiduado_nghiatrang ..\crawl_data\demo_nghiatrang.csv --dry-run
```

Lệnh in số dòng hợp lệ và tỷ lệ có từng trường (năm sinh, quê, vị trí mộ…). Bỏ `--dry-run` thì nhập thật, nhập tăng dần theo mã băm từng dòng. **Không** nhập thật dữ liệu demo vào cơ sở dữ liệu chính.

### 2.5. Lưu ý khi demo

- Nếu trang chậm, cửa sổ Chrome có thể trắng 10–30 giây. Script chờ tối đa 60 giây (đổi bằng `--wait 120`).
- Bấm `Ctrl + C` để dừng bất cứ lúc nào; phần đã lấy vẫn nằm trong file CSV.
- Xóa file demo sau buổi báo cáo: `crawl_data\demo_*.csv`.
