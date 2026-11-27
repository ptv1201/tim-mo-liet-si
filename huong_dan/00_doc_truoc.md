# Bài 0 – Đọc trước: học thế nào và dự án là gì

## 0.1. Cách học bộ tài liệu này

Bộ tài liệu chia thành nhiều **bài nhỏ**, mỗi bài một chủ đề. Hãy học **theo thứ tự**, vì bài sau dùng kiến thức của bài trước.

| Bài | Chủ đề | Thời gian gợi ý |
|---|---|---|
| [Bài 0](00_doc_truoc.md) | Đọc trước, bức tranh lớn | 20 phút |
| [Bài 1](01_web_hoat_dong.md) | Web hoạt động thế nào (app nói chuyện với máy chủ) | 45 phút |
| [Bài 2](02_co_so_du_lieu.md) | Cơ sở dữ liệu: dữ liệu được cất ở đâu | 45 phút |
| [Bài 3](03_python_django.md) | Python và Django: viết máy chủ | 60 phút |
| [Bài 4](04_api_drf.md) | Django REST Framework: làm "cửa giao tiếp" API | 60 phút |
| [Bài 5](05_nghiep_vu.md) | Nghiệp vụ: ai làm gì, bài đăng đi qua những bước nào | 45 phút |
| [Bài 6](06_chuan_hoa.md) | Chuẩn hoá: bỏ dấu, tên tỉnh cũ/mới, đơn vị | 60 phút |
| [Bài 7](07_so_khop.md) | So khớp: máy chấm điểm "có phải cùng một người không" | 90 phút |
| [Bài 8](08_trich_xuat_va_ai.md) | Trích xuất thông tin từ văn bản, dùng AI | 45 phút |
| [Bài 9](09_nhap_du_lieu_va_quet.md) | Nhập 600.000 dòng dữ liệu, chạy quét nền | 45 phút |
| [Bài 10](10_kotlin_android.md) | Kotlin và Android cơ bản | 60 phút |
| [Bài 11](11_kien_truc_app.md) | Kiến trúc app: Clean Architecture, MVVM/MVI | 90 phút |
| [Bài 12](12_bao_mat_trien_khai_test.md) | Bảo mật, đưa lên máy chủ, kiểm thử | 60 phút |
| [Bài 13](13_cau_hoi_bao_ve.md) | Câu hỏi hội đồng và cách trả lời | 60 phút |

**Mẹo học:**
1. Đọc một bài. Gặp đoạn code, mở đúng file đó trong dự án (bấm vào link) và nhìn tận mắt.
2. Cuối mỗi bài có phần **"Tự kiểm tra"**. Che đáp án, tự trả lời thành tiếng, rồi mới xem đáp án.
3. Cuối mỗi bài có phần **"Nói khi bảo vệ"**: vài câu mẫu để tập nói. Đừng học thuộc, hãy nói lại theo cách của mình.
4. Không hiểu một từ nào, xem [bảng thuật ngữ ở cuối Bài 13](13_cau_hoi_bao_ve.md#bảng-thuật-ngữ).

---

## 0.2. Dự án giải quyết vấn đề gì? (kể như một câu chuyện)

Bà Lan có người chú là liệt sĩ, hy sinh năm 1972. Gia đình chỉ biết: tên **Nguyễn Văn An**, sinh khoảng **1950**, quê **Hải Hậu, Nam Định**, đơn vị **E24**. Bà muốn tìm mộ chú.

Khó khăn của bà Lan:
- Dữ liệu về liệt sĩ nằm **rải rác** ở nhiều nơi: website nhà nước, website tình nguyện, file Excel danh sách mộ, nhóm Facebook.
- Mỗi nơi **viết một kiểu**: "Nguyễn Văn An", "Nguyen Van An", "Đ/c An", "Liệt sĩ: Nguyễn Văn An".
- **Tên tỉnh đã đổi**: thời đó quê chú ghi là "Hà Nam Ninh" (tỉnh cũ gộp Hà Nam, Nam Định, Ninh Bình). Từ năm 2025, Nam Định lại sáp nhập vào tỉnh Ninh Bình mới.
- Có người **biết chỗ chôn** (một cựu chiến binh cùng đơn vị), nhưng bà Lan không biết người đó là ai.
- Có kẻ **lừa đảo**: "chuyển khoản cho tôi, tôi chỉ mộ".

Ứng dụng của dự án làm 4 việc:
1. **Gom dữ liệu** từ nhiều nguồn về một chỗ (hơn 600.000 bản ghi).
2. **Chuẩn hoá**: đưa mọi cách viết về một dạng chung, để "Nguyen Van An" và "Liệt sĩ: Nguyễn Văn An" được hiểu là cùng một tên.
3. **Tự gợi ý**: máy so bài của bà Lan với mọi dữ liệu, chấm điểm từ 0 đến 100 xem "có thể là cùng một người không".
4. **Người kiểm duyệt quyết định**: máy chỉ gợi ý. Một người thật (kiểm duyệt viên) xem lại, thấy đúng thì mới báo cho bà Lan. Muốn kết nối với người cung cấp thông tin thì cả hai bên phải đồng ý.

Ghi nhớ câu này, vì đây là tinh thần của cả đồ án: **"Máy gợi ý, người quyết định."**

---

## 0.3. Bức tranh lớn: ví dụ nhà hàng

Hãy tưởng tượng hệ thống là một **nhà hàng**:

| Trong nhà hàng | Trong dự án | Là gì |
|---|---|---|
| Khách ngồi bàn | **App Android** trên điện thoại | Nơi người dùng bấm, xem |
| Thực đơn | **API** (danh sách các "món" được gọi) | Quy định app được yêu cầu những gì |
| Người phục vụ | **Giao thức HTTP** | Mang yêu cầu vào bếp, mang kết quả ra |
| Nhà bếp | **Backend** (máy chủ, viết bằng Django) | Nơi xử lý thật sự |
| Kho nguyên liệu | **Cơ sở dữ liệu** (CSDL) | Nơi cất mọi dữ liệu |
| Quản lý nhà hàng | **Kiểm duyệt viên / quản trị viên** | Người duyệt, quyết định |

Một lần bà Lan tìm kiếm sẽ diễn ra như sau:
1. Bà gõ "nguyen van an" vào ô tìm kiếm trên app (khách gọi món).
2. App gửi yêu cầu qua Internet tới máy chủ (người phục vụ mang phiếu vào bếp).
3. Máy chủ tìm trong cơ sở dữ liệu (bếp lấy nguyên liệu trong kho).
4. Máy chủ gửi kết quả về (người phục vụ mang món ra).
5. App vẽ danh sách kết quả lên màn hình (khách nhận món).

App **không tự cất dữ liệu**. Nó chỉ cất "vé vào cửa" (gọi là **token**, học ở Bài 1) và địa chỉ máy chủ. Mọi thứ khác đều hỏi máy chủ.

**Vì sao làm vậy?**
- Mọi điện thoại thấy **cùng một dữ liệu**, luôn mới nhất.
- Luật quan trọng (ai được xem số điện thoại, ai được duyệt bài) nằm ở máy chủ. Người dùng không thể sửa app để lách luật.
- Sau này làm thêm trang web hay app iPhone chỉ cần dùng lại cùng máy chủ.

---

## 0.4. Dự án gồm những thư mục nào

```
nhất định thành công/
├── backend/        ← "nhà bếp": máy chủ viết bằng Python + Django
│   ├── config/     ← cấu hình chung (cài đặt, danh sách đường dẫn)
│   ├── community/  ← phần "mạng xã hội": tài khoản, bài đăng, bình luận, kiểm duyệt
│   ├── matching/   ← phần "xử lý dữ liệu": chuẩn hoá, so khớp, nhập dữ liệu
│   └── tests/      ← các bài kiểm tra tự động
├── android/        ← "bàn ăn": app điện thoại viết bằng Kotlin
├── crawler/        ← chương trình tự động lấy dữ liệu từ website
├── deploy/         ← file cấu hình để đưa lên máy chủ thật
└── docker-compose.yml ← "công thức" khởi động cả hệ thống trên máy chủ
```

Mỗi bài học sau sẽ đi vào một phần.

---

## Tự kiểm tra

1. Dự án giúp ai, làm gì? Nói trong 3 câu.
2. Vì sao app không tự lưu dữ liệu mà luôn hỏi máy chủ?
3. Câu "tinh thần" của đồ án là gì?

<details>
<summary>Đáp án</summary>

1. Giúp thân nhân tìm mộ liệt sĩ. Hệ thống gom dữ liệu từ nhiều nguồn, chuẩn hoá, tự gợi ý các trường hợp có thể khớp. Kiểm duyệt viên xác nhận trước khi báo cho thân nhân.
2. Để mọi người thấy cùng một dữ liệu mới nhất, và để luật bảo mật nằm ở máy chủ, không ai sửa app mà lách được.
3. "Máy gợi ý, người quyết định."
</details>

## Nói khi bảo vệ

> "Đề tài của em là ứng dụng hỗ trợ thân nhân tìm mộ liệt sĩ. Khó khăn lớn nhất là dữ liệu nằm rải rác, mỗi nơi viết một kiểu, tên tỉnh lại thay đổi qua các thời kỳ. Hệ thống của em gom hơn 600.000 bản ghi, chuẩn hoá chúng về một dạng chung, rồi tự chấm điểm để gợi ý các cặp có thể là cùng một liệt sĩ. Kiểm duyệt viên là người xác nhận cuối cùng trước khi thân nhân nhận thông báo."

➡️ Tiếp theo: [Bài 1 – Web hoạt động thế nào](01_web_hoat_dong.md)
