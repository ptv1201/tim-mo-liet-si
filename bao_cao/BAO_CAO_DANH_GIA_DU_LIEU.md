# Báo cáo tổng hợp: đánh giá dữ liệu thu thập được

*Số liệu đo trên cơ sở dữ liệu ngày 11/12/2026 và cập nhật ngày 17/12/2026, sau khi nạp đủ các nguồn, gộp trùng (luật D15, D16), tách lại các bản ghi gộp mâu thuẫn và sửa luật D17 để chỉ chặn xung đột nội dung.*

## Tóm tắt

- Kho có **947.258 dòng nguồn** từ **6 nguồn**, cộng **610 bài đăng** của một nhóm Facebook tìm mộ.
- Sau khi gộp các dòng cùng ghi một liệt sĩ, tìm kiếm hiện **815.280 bản ghi**. Có 131.978 dòng trùng được ẩn sau bản ghi đại diện; dòng nguồn không bị xóa.
- **48.902 bản ghi đại diện là bản ghi tổng hợp**: trường bản ghi này để trống được điền từ nguồn khác, chủ yếu là vị trí mộ, cấp bậc và quê.
- **Các nguồn bổ sung cho nhau, nhưng cũng chép lại nhau nhiều:**
  - 70,4% bản ghi đọc từ ảnh đã có ở nguồn khác;
  - 31,5% danh sách mộ nguoiduado theo nghĩa trang đã có ở nguồn khác.
- **Các nguồn thường ghi khác nhau về cùng một người.** Trong 154.897 cặp máy từng tự gộp, 17% có trường hai bên ghi khác nhau về nội dung (nghĩa trang, quê, ngày hy sinh…). Vì vậy máy chỉ còn tự gộp khi không có mâu thuẫn (D17). Đã tách lại 27.487 bản ghi.
- **Hạn chế lớn nhất là độ tin cậy:**
  - 0 bản ghi đã được xác minh;
  - nguồn lớn nhất (583.582 dòng) chưa rõ nguồn gốc file;
  - 24.559 cặp đang chờ người duyệt; 23.873 cặp xung đột nội dung đã được đóng là "không gộp" theo D17.

## 1. Các nguồn dữ liệu

| # | Nguồn | Cách thu thập | Số dòng | Loại | Ghi chú |
|---|---|---|---:|---|---|
| 1 | Danh sách mộ liệt sĩ (file Excel ~600.000 dòng) | Lệnh `import_mo_liet_si` | 583.582 | Cộng đồng | Chưa rõ nguồn gốc file |
| 2 | nguoiduado.vn – danh sách mộ theo nghĩa trang | Crawler `crawl_nguoiduado_nghiatrang.py` | 251.619 | Cộng đồng (tình nguyện) | 536/873 nghĩa trang có bảng danh sách. Không lấy ảnh bia mộ |
| 3 | File danh sách đính kèm bài đăng (Google Sheet) | Tự tải từ link trong bài (D13) | 51.877 | Cộng đồng | Một file 20 sheet, 74.745 dòng |
| 4 | Danh sách đọc từ ảnh bài Facebook | DeepSeek đọc ảnh (D12) | 43.303 | Cộng đồng | Đã đọc 2.982 ảnh, đang tạm dừng |
| 5 | chinhsachquandoi.gov.vn – cựu chiến binh cung cấp | Crawler `crawl_lietsi.py` | 9.694 | **Nhà nước** | Nguồn nhà nước duy nhất |
| 6 | nguoiduado.vn – hồ sơ theo đơn vị | Crawler `crawl_nguoiduado.py` | 7.183 | Cộng đồng (tình nguyện) | |
| | **Tổng** | | **947.258** | | |
| | *Bài đăng nhóm Facebook* | Crawler `crawl_facebook_group.py` | *610 bài* | Bài đăng | Đã qua kiểm duyệt |

Mọi lệnh nạp đều **nạp tăng dần theo mã băm dòng**: chạy lại thì dòng giống hệt được bỏ qua. Ví dụ, nạp lại nguoiduado lần hai cho kết quả "thêm 0, cập nhật 0".

## 2. Chất lượng từng nguồn: tỷ lệ bản ghi có từng trường (%)

| Nguồn | Năm sinh | Năm hy sinh | Quê quán | Đơn vị | Nghĩa trang | Vị trí mộ | Nơi hy sinh |
|---|---:|---:|---:|---:|---:|---:|---:|
| Danh sách mộ (Excel) | 43,5 | 79,5 | **16,9** | 9,0 | **100** | 70,1 | 0 |
| nguoiduado theo nghĩa trang | 56,5 | 83,7 | **86,1** | 46,3 | **100** | 39,9 | 0 |
| File đính kèm bài đăng | 84,6 | 90,5 | 98,6 | 3,0 | 59,6 | 0 | 68,5 |
| Đọc từ ảnh | 62,1 | 89,7 | 95,1 | 1,1 | 18,2 | 0,7 | 0,7 |
| chinhsachquandoi.gov.vn | 0 | 100 | 95,9 | 0* | 77,6 | 0 | 84,3 |
| nguoiduado theo đơn vị | 46,3 | 98,7 | 97,8 | **94,7** | **0** | 0 | 99,5 |

\* Cột "đơn vị" của chinhsachquandoi là đơn vị **tiếp nhận** thông tin (Bộ CHQS tỉnh), không phải đơn vị chiến đấu, nên không dùng để so khớp.

**Nhận xét**
- **Hai nhóm nguồn có hai nửa thông tin khác nhau:**
  - danh sách mộ cho biết *mộ ở đâu* (nghĩa trang, vị trí mộ);
  - hồ sơ theo đơn vị và nguồn nhà nước cho biết *người đó là ai* (quê, đơn vị, nơi hy sinh).
- Người tìm mộ thường chỉ nhớ tên, quê, đơn vị, đúng phần mà file Excel thiếu (chỉ 16,9% có quê).
- **Nguồn mới nguoiduado theo nghĩa trang là cầu nối tốt nhất:** vừa có nghĩa trang (100%) vừa có quê (86,1%).
- **Năm hy sinh** là trường đầy đủ nhất (80–100%), nên là kênh tìm ứng viên chính sau tên.
- **Năm sinh** thiếu nhiều và thường lệch do khai tăng tuổi để nhập ngũ, nên công thức chỉ cho trọng số 10 và cho lệch tới 5 năm.
- Danh sách **đọc từ ảnh** chủ yếu là danh sách liệt sĩ theo quê (95,1% có quê), ít khi ghi nghĩa trang (18,2%).
- **Tên cha mẹ** gần như không có (dưới 2%). Trường này rất mạnh để phân biệt người nhưng hiếm khi dùng được.

## 3. Trùng lặp giữa các nguồn

### 3.1. Mức trùng theo nguồn

| Nguồn | Số dòng | Đã gộp với nguồn khác | Tỷ lệ |
|---|---:|---:|---:|
| Đọc từ ảnh | 43.303 | 30.466 | **70,4%** |
| nguoiduado theo nghĩa trang | 251.619 | 79.343 | **31,5%** |
| chinhsachquandoi.gov.vn | 9.694 | 2.036 | 21,0% |
| Danh sách mộ (Excel) | 583.582 | 93.852 | 16,1% |
| File đính kèm bài đăng | 51.877 | 4.237 | 8,2% |
| nguoiduado theo đơn vị | 7.183 | 460 | 6,4% |

*"Đã gộp" gồm cả bản ghi bị ẩn sau bản ghi đại diện và bản ghi làm đại diện cho bản ghi khác.*

- Danh sách mộ được chép lại qua nhiều nơi. Cùng một danh sách nghĩa trang có thể có trong file Excel, trên nguoiduado và trong ảnh đăng lên nhóm Facebook.
- Ngay trong nguồn ảnh cũng có khoảng 3.900 bản ghi trùng, vì cùng một danh sách được đăng ở nhiều bài.
- Hồ sơ theo đơn vị ít trùng (6,4%) vì đây là loại thông tin khác (người, không phải mộ). Đây là nguồn khó thay thế.

### 3.2. Cách xử lý trùng

| Luật | Nội dung | Kết quả |
|---|---|---|
| D15 – gộp ngay khi nạp | Mỗi dòng mới được đối chiếu ngay với bản ghi đã có ở mọi nguồn (cùng họ tên, cùng năm hy sinh, năm sinh không lệch). Trùng chắc chắn thì gộp vào chung hồ sơ liệt sĩ, gần giống thì vào hàng chờ | Nạp 251.619 dòng nghĩa trang mất khoảng 45 phút, thay cho lượt quét ước tính 14 giờ |
| Bản ghi tổng hợp | Tìm kiếm hiện **một** bản ghi đại diện (đã xác minh > nhà nước > ghi nhiều trường nhất). Trường bản ghi đại diện để trống được điền từ nguồn khác, ghi rõ nguồn; không ghi đè. Không xóa dòng nguồn | 47.320 bản ghi được bổ sung: vị trí mộ 29.521, cấp bậc 9.372, quê 5.485, chức vụ 4.576, ngày hy sinh 960, năm sinh 460 |
| D16 – duyệt hàng loạt | Cặp nghi trùng từ 99 điểm giữa hai danh sách cộng đồng được duyệt và gộp. Cặp có nguồn nhà nước hoặc bài tìm mộ vẫn để người duyệt | 7.879 cặp (sau đó D17 tách lại các cặp có mâu thuẫn) |
| **D17 – không gộp khi ghi khác nhau** | Máy chỉ tự gộp khi mọi trường hai nguồn cùng ghi đều khớp, so với cả các bản ghi đã có trong hồ sơ. Khác biệt chỉ do cách viết không tính | Tách lại **27.487 bản ghi** khỏi hồ sơ. Sửa 17/12: lỗi gõ ở một cấp địa danh, viết liền/rời, phiên hiệu đơn vị, tên chung QĐNDVN không còn bị tính là xung đột → gộp thêm **6.831 cặp** |

### 3.3. Các nguồn ghi khác nhau về cùng một người (đo cho luật D17)

Luật D17 đã được đo trên **154.897 cặp** máy từng tự gộp (cùng họ tên, cùng năm hy sinh, 100 điểm):
- **So nguyên văn:** 77.105 cặp (50%) khác nhau ở ít nhất một trường. Phần lớn chỉ khác cách viết, ví dụ:
  - "Khai Sơn - Anh Sơn" và "Khai Sơn-Anh Sơn";
  - "Thiệu Hoá" và "Thiệu Hóa";
  - "Hàng: D" và "Khu mộ: 6, Hàng mộ: D, Số mộ: 3";
  - "Hà Tĩnh" và "Nghệ Tĩnh";
  - "NTLS xã Triệu Ái, Quảng Trị" và "NTLS xã Triệu Ái, huyện Triệu Phong, Quảng Trị".
- **Sau khi bỏ khác biệt cách viết:** 26.790 cặp (17%) còn **khác nội dung**:

| Trường | Số cặp ghi khác nhau | Ví dụ |
|---|---:|---|
| Nghĩa trang | 12.970 | "NTLS huyện Mộc Hóa" / "NTLS liên huyện Mộc Hóa & Kiến Tường" |
| Quê quán | 7.841 | "Hông Thuận" / "Hồng Thuận"; "Kim Định" / "Kim Đính" |
| Ngày hy sinh | 4.072 | "20/11/1969" / "12/11/1969" |
| Đơn vị | 2.040 | "D2 Tỉnh đội Gia Lai-Kon Tum" / "Tiểu đoàn 2" |
| Vị trí mộ | 1.939 | "Số mộ 4 – Hàng 8 – Lô 7" / "Lô 4 – Hàng 8 – Số mộ 214" |
| Chức vụ, cấp bậc | 427 | "Trung úy" / "Trung sỹ, Đại đội trưởng" |
| Năm sinh | 99 | 1950 / 1951 |
| Họ tên | 39 | "Bằng" / "Bảng" |

**Nhận xét:** nhiều khác biệt là **lỗi chép tay hoặc gõ sai** (Hông/Hồng, Kim Định/Kim Đính). Cũng có trường hợp **một liệt sĩ được ghi ở hai nghĩa trang** (cất bốc, quy tập), hoặc **hai người khác nhau trùng họ tên và năm hy sinh**. Máy không phân biệt được các trường hợp này, nên phải để người xem. Đây cũng là bằng chứng cho thấy dữ liệu cộng đồng cần được đối chiếu trước khi dùng.

## 4. Các vấn đề chất lượng khác

| Vấn đề | Số liệu | Xử lý |
|---|---|---|
| Mộ không rõ tên ("Lạc danh", "Khuyết danh", "Mộ LS chưa x/định tên"…) | 27.704 bản ghi | Luật M05: vẫn tìm được bằng ô tìm kiếm, nhưng không đem đi so khớp |
| Năm hy sinh bất thường | 3.867 bản ghi trước 1945 và 184 bản ghi sau 2000 | Chưa sửa. Nhiều khả năng là nhầm cột năm sinh / năm hy sinh hoặc gõ sai; cần đối chiếu |
| Tên khác dấu ("Trí/Tri", "Tám/Tâm") | Hàng trăm cặp | Luật M28: không bao giờ được 100 điểm, không tự gộp |
| Chưa xác minh | **0/947.258** bản ghi đã xác minh. Chỉ 9.694 dòng là nguồn nhà nước | Gắn nhãn "chưa xác minh" trên app; cần hỏi nguồn gốc file Excel 583.582 dòng |
| Thông tin liên hệ người cung cấp | Chỉ khoảng 5.200 bản ghi (chinhsachquandoi) có số điện thoại người cung cấp | Không công khai. Dữ liệu sưu tầm chỉ để link bài gốc (D11) |

## 5. Bài đăng Facebook và đọc ảnh

- **Bài đăng:**
  - 610 bài: 595 đã duyệt, 2 chờ duyệt, 13 bị trả về;
  - 396 bài tìm mộ, 214 bài cung cấp thông tin.
- **Chỉ 112/610 bài ghi rõ họ tên liệt sĩ trong phần chữ.** Phần còn lại để thông tin trong ảnh, hoặc gọi theo quan hệ họ hàng ("tìm mộ ông cháu là…"). Vì vậy đọc ảnh là bắt buộc nếu muốn dùng được nguồn này.
- **Đọc ảnh bằng DeepSeek:**

| Đợt | Ảnh đã đọc | Ảnh đọc được | Kết quả | Chi phí |
|---|---:|---:|---|---|
| 1 (500 bài đầu) | 1.096 | 872 | 1.085 bản ghi, 100% trỏ đúng bài và ảnh gốc | ~0,83 USD |
| 2 (110 bài danh sách mộ) | 1.886 / 4.719 | 1.880 | 41.678 người | ~0,0028 USD/ảnh |

- Đợt 2 **đang tạm dừng** theo yêu cầu, còn 2.833 ảnh chưa đọc (69 bài chưa đọc, 10 bài đọc dở). Đọc tiếp ước tính khoảng 8 USD.
- Ảnh danh sách đọc rất chính xác: thử 1 ảnh danh sách Hải Dương, đọc đúng 13/13 người. Tuy nhiên **70% số người đọc được đã có ở nguồn khác** (mục 3.1), nên lợi ích chính của đợt này là **xác nhận chéo**, không phải thêm người mới.

## 6. Hàng chờ duyệt và so khớp

*Số liệu ngày 17/12/2026, sau lượt quét nhanh 229.777 mục và sau khi sửa D17.*

| Loại cặp | Đang chờ duyệt | Ghi chú |
|---|---:|---|
| Bản ghi ↔ bản ghi (nghi trùng) | 24.268 | Chủ yếu 80–98 điểm (dưới ngưỡng tự gộp) và cặp có nguồn nhà nước |
| Bài tìm mộ ↔ bản ghi | 291 | 127 cặp từ 90 điểm |

- **Vì sao hàng chờ vẫn lớn:**
  - Mọi cặp nghi trùng từ 99 điểm giữa hai nguồn cộng đồng mà không xung đột đã được tự gộp (D16 nay là một nhánh của luật tự gộp M27, chạy ngay khi chấm và khi nạp).
  - Lần đo đầu, D17 chặn 30.706 cặp từ 99 điểm; khoảng 7.100 cặp trong đó chỉ khác cách viết hoặc gõ sai một chữ (Hộp Đức / Hợp Đức, D4 - E174 / D4E174). Sau khi sửa D17, **6.831 cặp được gộp thêm**.
  - **23.873 cặp từ 99 điểm có xung đột nội dung thật** (nghĩa trang 10.808, ngày hy sinh 4.070, quê 2.786, vị trí mộ 1.938, đơn vị 1.437) đã được **đóng là "không gộp"** theo quyết định ngày 17/12/2026. Mỗi bản ghi vẫn hiện riêng trong tìm kiếm; người duyệt mở lại được nếu thấy là cùng một người. Các cặp có nguồn nhà nước vẫn để người duyệt.
  - 18.990 cặp 90–98 điểm nằm dưới ngưỡng tự gộp; 16.140 trong số đó cũng có xung đột.
- **Nên xem mẫu khoảng 200 cặp đã đóng vì khác nghĩa trang**, để biết đó là cất bốc quy tập (cùng một người) hay hai người cùng tên. Nếu phần lớn là cùng một người thì nên mở lại nhóm này.
- **Bài tìm mộ ↔ bản ghi** là kết quả có giá trị nhất với người dùng. Có 127 cặp từ 90 điểm đang chờ người xem để báo cho gia đình.
- Lượt so khớp nhanh cho bản ghi mới (nguồn nghĩa trang và các bản ghi vừa tách) **đã xong**: quét 229.777 mục, thêm 90 cặp vào hàng chờ, không còn mục nào chưa quét.

## 7. Kết luận và đề xuất

**Đánh giá chung**
- **Đủ cho bài toán.** Kho gần một triệu dòng từ sáu nguồn, các nguồn bổ sung cho nhau đúng phần còn thiếu: mộ ở đâu và người đó là ai. Thử trên 300 bài giả lập từ dữ liệu thật, hệ thống tìm lại đúng mộ gốc 94,0%.
- **Trùng lặp nhiều nhưng đã kiểm soát được.** Gộp ngay khi nạp, bản ghi tổng hợp và luật D17 giúp mỗi liệt sĩ hiện một lần mà không gộp ẩu.
- **Độ tin cậy là hạn chế lớn nhất:**
  - chưa bản ghi nào được xác minh;
  - nguồn lớn nhất chưa rõ gốc;
  - 17% cặp trùng có thông tin mâu thuẫn giữa các nguồn.

**Cần làm tiếp (theo thứ tự ưu tiên)**
1. Duyệt các cặp **bài tìm mộ ↔ bản ghi** từ 90 điểm, để báo kết quả cho gia đình.
2. Nhờ người duyệt thật duyệt mẫu khoảng 200 cặp nghi trùng, để đo precision và quyết định có nới D17 cho trường nghĩa trang hay không.
3. Hỏi rõ nguồn gốc file Excel 583.582 dòng; đối chiếu một mẫu với cổng thông tin liệt sĩ chính thức.
4. Kiểm tra khoảng 4.000 bản ghi có năm hy sinh bất thường.
5. Quyết định có đọc tiếp 2.833 ảnh còn lại (khoảng 8 USD) hay không. Lợi ích chủ yếu là xác nhận chéo.
6. Xin phép quản trị nhóm Facebook trước khi công khai bài lấy từ nhóm.
