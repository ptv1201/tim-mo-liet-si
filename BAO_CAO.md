# Báo cáo: Ứng dụng hỗ trợ thân nhân tìm mộ liệt sĩ

**Sinh viên:** Phạm Thường Vi – 20226097
**Mã nguồn:** https://github.com/ptv1201/tim-mo-liet-si (riêng tư)

## 1. Bài toán

Thân nhân liệt sĩ khó tìm mộ phần vì dữ liệu nằm rải rác, tên địa danh đã thay đổi, lời kể và di vật chưa được đưa vào để tìm kiếm. Ứng dụng kết nối **người tìm mộ** với **người có thông tin** (cựu chiến binh, nhân chứng, người quản lý nghĩa trang). Hệ thống tự gợi ý các trường hợp có thể khớp, còn **kiểm duyệt viên** là người xác nhận cuối cùng.

## 2. Các vai trò

| Vai trò | Làm được gì |
|---|---|
| Người dùng (thân nhân, cựu chiến binh, nhân chứng, quản lý nghĩa trang, tình nguyện viên) | Đăng bài tìm mộ / cung cấp thông tin (kèm di vật, lời kể), bình luận hỏi đáp, tìm kiếm, báo cáo vi phạm |
| Kiểm duyệt viên | Duyệt bài **trước khi** vào kho tìm kiếm; xem xét các cặp hệ thống gợi ý khớp/trùng; xử lý báo cáo; xác minh bản ghi |
| Quản trị viên | Cấp/thu quyền kiểm duyệt, khóa tài khoản đăng sai hoặc spam |

## 3. Những điểm cần trình bày

1. **Dữ liệu thật (hơn 600.000 bản ghi):** 583.582 mộ liệt sĩ theo nghĩa trang (file Excel), 9.694 bản ghi do cựu chiến binh khai báo (chinhsachquandoi.gov.vn), 7.183 hồ sơ theo đơn vị (nguoiduado.vn, crawl bằng Selenium), 500 bài nhóm Facebook (thử nghiệm, chờ kiểm duyệt).
2. **Chuẩn hóa:** tìm kiếm không cần gõ dấu; tên tỉnh cũ (VD "Hà Nam Ninh", "Nghệ Tĩnh") được ánh xạ sang 34 tỉnh sau sáp nhập 2025; bỏ tiền tố như "Đ/c", "Liệt sĩ:".
3. **Tìm kiếm và lọc:** lọc theo nguồn (chính thống / người dùng cung cấp), tỉnh, vai trò người cung cấp; tìm được cả trong di vật và lời kể; có nút xem bản gốc.
4. **So khớp tự động:** điểm 0–100 tính theo các trường (tên, quê, năm sinh, năm hy sinh, đơn vị…). Hệ thống phát hiện **1.468 cặp nghi trùng** trong dữ liệu thật, khoảng 2/3 là cùng một người khai báo hai lần.
5. **Kiểm duyệt trong app:** đặt hai bên cạnh nhau, tô màu từng trường giống hay khác, sau đó Duyệt / Gửi thông báo / Từ chối.
6. **Bảo vệ dữ liệu cá nhân:** số điện thoại không công khai; liên hệ chỉ được chuyển khi cả hai bên đồng ý; có cảnh báo lừa đảo; người dùng tự xóa được tài khoản.
7. **Kiến trúc:** backend Django REST; app Android theo **Clean Architecture + MVVM/MVI**.
8. **Kiểm thử:** 39 test backend và 14 unit test Android, tất cả đều đạt.

### Thứ tự gợi ý khi demo

1. Mở app → màn hình tìm kiếm → chọn **Chính thống** → gõ không dấu "nguyen van hoat".
2. Mở một bản ghi → xem phần **Nguồn của dữ kiện** → bấm **Xem nội dung gốc**.
3. Đăng một bài mới → bài ở trạng thái "Chờ kiểm duyệt".
4. Đăng nhập tài khoản quản trị → **🛡 Duyệt** → duyệt bài vừa đăng.
5. Tab **Cặp khớp** → **Nghi trùng bản ghi** → mở một cặp để xem bảng so sánh.
6. **Người dùng** → cấp quyền kiểm duyệt cho một tài khoản.

## 4. Kiến trúc

```
App Android (Kotlin, Jetpack Compose)          Backend (Django REST)             CSDL
presentation → domain ← data   ── REST/JSON ──►  API + trang quản trị web  ──►  SQLite (máy cá nhân)
(MVVM/MVI)    (use case)  (gọi API)               admin bấm nút quét so khớp     PostgreSQL (máy chủ)
```

- **domain:** model, interface repository, use case chứa luật nghiệp vụ (Kotlin thuần, không phụ thuộc Android).
- **data:** gọi REST API, chuyển JSON thành model.
- **presentation:** mỗi màn hình có một ViewModel với `State`, `Action` và `Effect`; luồng dữ liệu một chiều.

## 5. Dữ liệu được lưu ở đâu?

| Dữ liệu | Khi chạy trên máy cá nhân | Khi triển khai lên máy chủ |
|---|---|---|
| Tài khoản, bài đăng, bình luận, thông báo, ~600.000 bản ghi liệt sĩ, cặp khớp, nhật ký kiểm duyệt | File **SQLite** `backend/db.sqlite3` (~600 MB) | **PostgreSQL** chạy trong Docker, dữ liệu nằm ở volume `pgdata` trên VPS |
| Ảnh bia mộ, giấy tờ người dùng tải lên | Thư mục `backend/media/` | Volume `media`, phục vụ qua Caddy |
| Dữ liệu thu thập gốc (CSV) | `crawl_data/lietsi_data.csv`, **không đưa lên GitHub** vì chứa số điện thoại và địa chỉ của người cung cấp | Chép lên máy chủ thủ công rồi chạy lệnh nhập |
| Bản sao lưu | – | Thư mục `backups/` (giữ 14 bản gần nhất), có thể đẩy lên Cloudflare R2/S3 |
| Trên điện thoại | Chỉ lưu **token đăng nhập** và **địa chỉ máy chủ** (SharedPreferences). Mọi dữ liệu khác lấy từ máy chủ qua API, không lưu trên máy | |

Dữ liệu cá nhân nhạy cảm (số điện thoại, địa chỉ người cung cấp, liên hệ riêng tư) vẫn nằm trong cơ sở dữ liệu nhưng **không trả về qua API công khai**; chỉ kiểm duyệt viên xem được.

## 6. Hạn chế và hướng phát triển

- Chưa có thông báo đẩy (Firebase) và đăng nhập bằng Google/OTP.
- Ngưỡng và trọng số so khớp cần đo lại trên dữ liệu đã được kiểm duyệt.
- Việc xác minh chính thức và giám định ADN nằm ngoài phạm vi hệ thống, cần cơ quan nhà nước.
