# Báo cáo tiến độ (bổ sung)

**Sinh viên:** Phạm Thường Vi – 20226097
**Mã nguồn:** https://github.com/ptv1201/tim-mo-liet-si (riêng tư)

Phần dưới đây là những việc đã làm thêm sau báo cáo lần trước.

## 1. Thu thập dữ liệu nhóm Facebook (thử nghiệm)

- **Crawler:** viết bằng Selenium (`crawler/crawl_facebook_group.py`). Đã lấy **500 bài mới nhất** gồm chữ và **1.105 ảnh** từ một nhóm công khai về tìm mộ liệt sĩ.
  - Người dùng tự đăng nhập trong cửa sổ Chrome, script không đọc hay lưu mật khẩu.
  - Script cuộn trang chậm và có thời gian nghỉ ngẫu nhiên.
  - Chạy lại được: bài nào đã lấy thì bỏ qua.
- **Bảo vệ dữ liệu cá nhân** (luôn bật, không tắt được):
  - che số điện thoại, email, số tài khoản và địa chỉ nhà trước khi ghi ra file;
  - **không lưu tên hay link trang cá nhân** người đăng, chỉ lưu một mã ẩn danh;
  - chỉ lấy ảnh trong nội dung bài, bỏ ảnh đại diện.
- **Nhập vào app** (`import_facebook`):
  - mọi bài vào trạng thái **chờ kiểm duyệt** và đứng tên một tài khoản hệ thống đại diện cho nhóm;
  - hệ thống tự đoán loại bài: 396 bài tìm mộ, 104 bài cung cấp thông tin;
  - hệ thống tự trích họ tên, năm sinh, quê… để kiểm duyệt viên đọc nhanh hơn.
- **Đã thử trên app:** duyệt 6 bài mẫu, sau đó chạy quét so khớp.
- **Lưu ý:** dữ liệu này chỉ dùng để thử nghiệm. Muốn công khai cần có sự đồng ý của quản trị nhóm và của người đăng.

## 2. Ghi rõ nguồn gốc dữ liệu Excel

583.582 mộ trong file Excel chưa xác định được nguồn. Vì vậy, các bản ghi này được xếp vào nhóm **nguồn cộng đồng** và gắn ghi chú *"Nguồn gốc file chưa được xác minh; cần đối chiếu với nghĩa trang hoặc cơ quan chức năng"*. Ghi chú hiện ngay trên app.

## 3. Tài liệu quy trình xử lý dữ liệu

File `QUY_TRINH_DU_LIEU.md` mô tả đầy đủ các bước: nguồn → nhập → chuẩn hoá → trích xuất → so khớp → kiểm duyệt → thông báo.

## 4. Dùng AI (DeepSeek) có kiểm soát

- **Khi nào gọi:** chỉ trong 2 trường hợp:
  - bài viết tự do mà form còn thiếu thông tin;
  - các cặp khớp "sát ngưỡng" (50–80 điểm), tối đa 50 cặp mỗi lượt quét.
- **Không gọi** khi nhập CSV/Excel, khi tìm kiếm, khi chấm điểm.
- **Cách gọi:** trả về JSON, nội dung đã che số điện thoại/email trước khi gửi. Mỗi nội dung chỉ gọi một lần vì kết quả được lưu lại.
- **Kết quả AI** chỉ điền vào ô còn trống. Người kiểm duyệt vẫn là người quyết định.
- **Chi phí ước tính:** khoảng 5–10 đ mỗi lần gọi. Với 1.000 lần/ngày thì khoảng $6–12/tháng. Hệ thống tự ghi lại số lần gọi và số token đã dùng.

## 5. Màn hình đăng bài: hướng dẫn người dùng ghi đúng

- **Thẻ lời khuyên:** điền vào đúng ô, ghi tên đủ dấu, ghi năm đủ 4 chữ số, ghi quê theo dạng xã – huyện – tỉnh, ghi đơn vị dạng E24/F304, chép lại chữ trên giấy báo tử thay vì chỉ đăng ảnh. Nội dung thẻ do máy chủ cung cấp nên sửa được mà không cần cập nhật app.
- **Thanh "Đã điền x/5 thông tin chính":** báo còn thiếu ô nào. Khi đủ, hệ thống so khớp ngay từ các ô đã điền mà **không cần gọi AI**.

## 6. Cập nhật dữ liệu và app sau khi phát hành

- **Nhập tăng dần:** mỗi dòng dữ liệu nguồn có một mã băm nội dung. Khi nạp lại file:
  - dòng mới thì được thêm;
  - dòng bị sửa thì cập nhật đúng dòng đó;
  - dòng giống hệt lần trước thì bỏ qua;
  - dòng không còn trong file thì vẫn giữ lại.
- **Kiểm tra trên dữ liệu thật:** nạp lại file nguoiduado lần thứ hai báo *thêm 0, cập nhật 0, giữ nguyên 7.183*, không ghi lại dòng nào.
- **App tự cập nhật, người dùng không phải thao tác:**
  - dữ liệu luôn lấy từ máy chủ;
  - màn hình tìm kiếm tự tải lại khi người dùng quay lại app;
  - máy chủ điều khiển lời khuyên, thông báo chung và phiên bản tối thiểu. Bản app quá cũ sẽ bị yêu cầu cập nhật qua Google Play.

## 7. Kiểm thử

**62 test backend** và **20 unit test Android**, tất cả đều đạt (lần trước là 39 và 14). Các test mới kiểm tra:
- nhập tăng dần;
- luật "form đủ thì không gọi AI";
- kiểm tra phiên bản app;
- thanh độ đầy đủ.
