# Bài 9 – Lấy dữ liệu, nhập 600.000 dòng, và chạy quét nền

Mục tiêu: hiểu dữ liệu đến từ đâu; vì sao nạp lại cùng file không bị nhân đôi; vì sao bấm "Quét so khớp" xong app không bị treo.

---

## Phần A – Dữ liệu đến từ đâu

| Nguồn | Số lượng | Cách lấy | Nhãn trong app |
|---|---|---|---|
| chinhsachquandoi.gov.vn | ~9.700 | File CSV có sẵn | Nguồn chính thống |
| nguoiduado.vn | ~7.200 | Chương trình tự lấy (crawler) | Nguồn cộng đồng |
| File Excel danh sách mộ | ~583.600 | File có sẵn | Nguồn cộng đồng, "nguồn gốc chưa xác minh" |
| Nhóm Facebook | 500 bài | Crawler | Bài đăng chờ duyệt (thử nghiệm) |
| Người dùng app | – | Form đăng bài | Bài đăng chờ duyệt |

Dữ liệu thô nằm trong thư mục `crawl_data/`. Thư mục này **không đưa lên GitHub**, vì chứa số điện thoại và địa chỉ người cung cấp.

### Crawler là gì?
**Crawler** (máy cào dữ liệu) là chương trình **tự động mở trang web và chép dữ liệu**, thay cho người ngồi chép tay.

Trang **nguoiduado.vn** có một điểm khó: nó viết bằng **AngularJS**, kiểu trang mà nội dung **do JavaScript vẽ ra sau khi tải**. Tải trang theo cách thông thường chỉ nhận được một trang gần như trống. Vì vậy dự án dùng **Selenium**: thư viện **điều khiển một trình duyệt Chrome thật**, nên trang được vẽ đầy đủ như khi người dùng mở.

Mẹo tiết kiệm thời gian ([crawler/crawl_nguoiduado.py](../crawler/crawl_nguoiduado.py)): bảng trên trang chỉ hiện 4 cột, nhưng phía sau mỗi dòng có sẵn **đầy đủ dữ liệu** của dòng đó. Script đọc thẳng phần dữ liệu ấy, nên không phải mở từng trang chi tiết.

**Crawl có trách nhiệm:**
- nghỉ 1,5 giây giữa các trang, để không làm quá tải website người khác;
- chạy lại được: dòng nào đã lấy thì bỏ qua, tiếp tục từ chỗ dở;
- ghi rõ nguồn; gắn nhãn "nguồn cộng đồng".

**Crawler Facebook** ([crawler/crawl_facebook_group.py](../crawler/crawl_facebook_group.py)):
- Người dùng **tự đăng nhập** trong cửa sổ Chrome; script không đọc và không lưu mật khẩu.
- **Che ngay lúc lưu**: số điện thoại, email, số tài khoản, địa chỉ.
- **Không lưu tên, không lưu link trang cá nhân** người đăng, chỉ lưu một mã ẩn danh.
- Bài nhập vào ở trạng thái **chờ duyệt**. Đây là dữ liệu thử nghiệm; muốn công khai cần sự đồng ý của quản trị nhóm và người đăng.

---

## Phần B – Nhập dữ liệu: làm sạch từng dòng

Mỗi nguồn có một **lệnh nhập** riêng, ví dụ `python manage.py import_lietsi_ccb file.csv`. Các lệnh nằm ở [backend/matching/management/commands/](../backend/matching/management/commands/).

Mỗi lệnh **làm sạch** dữ liệu theo đặc điểm nguồn đó. Ví dụ thật:

| Dữ liệu gốc | Sau làm sạch | Vì sao |
|---|---|---|
| `' Liệt sĩ: Phạm Văn Lý` | `Phạm Văn Lý` | Bỏ ký tự rác và tiền tố |
| `,,,,Sơn` | `Sơn` | Bỏ dấu phẩy thừa do nhập liệu |
| `Chưa rõ`, `--`, `Không rõ` | (rỗng) | Chỉ là ô giữ chỗ, không có thông tin |
| `26396` (ở cột ngày) | `07/04/1972` | Excel lưu ngày dưới dạng số ngày kể từ năm 1900 |
| `H1 - CS` | cấp bậc `H1`, chức vụ `CS` | Tách hai thông tin dính nhau |
| `Số mộ: 106 - Hàng: - Lô:` | `Số mộ: 106` | Bỏ phần trống |
| Tên "Vô danh" | (bỏ cả dòng) | Không tìm được theo tên |

Mỗi bản ghi lưu kèm **nguồn gốc dữ kiện**: nguồn nào, mã trong nguồn, đường dẫn bản gốc, người cung cấp và vai trò, thời điểm thu thập, trạng thái xác minh, và **nội dung gốc nguyên văn** (`raw`). Người dùng bấm được **"Xem nội dung gốc"** để đối chiếu.

Lưu ý nghiệp vụ trong nguồn chinhsachquandoi: cột `DonVi` là đơn vị **tiếp nhận thông tin** (Bộ chỉ huy quân sự tỉnh), **không phải** đơn vị chiến đấu của liệt sĩ. Vì vậy cột này được lưu riêng và **không dùng để so khớp đơn vị**.

---

## Phần C – Nhập tăng dần: nạp lại không bị nhân đôi

### Vấn đề
File Excel 583.000 dòng được cập nhật, thêm 5 dòng mới. Nạp lại cả file thì:
- **Cách ngây thơ**: xoá hết rồi nhập lại 583.000 dòng. Chậm, và mất các liên kết (cặp khớp, hồ sơ, xác minh) đã gắn với bản ghi cũ.
- **Cách đúng**: chỉ thêm 5 dòng mới.

### Cách làm ([matching/importing.py](../backend/matching/importing.py), lớp `RecordSync`)
Mỗi dòng có hai thứ:
- **`source_ref`**: mã của dòng trong nguồn (cột ID). Cho biết "đây là dòng nào".
- **`row_hash`**: **mã băm** (Bài 8) của toàn bộ các cột trong dòng. Cho biết "nội dung dòng có đổi không".

Khi băm, bỏ qua các cột chỉ là số thứ tự (`STT`, `Trang`, `Gốc`), vì chúng đổi mỗi khi file được sắp xếp lại dù nội dung không đổi.

Rồi so với dữ liệu đã có:

| Trường hợp | Xử lý |
|---|---|
| Mã nguồn **chưa có** trong CSDL | **Thêm mới**, lập luôn phiếu so khớp |
| Đã có, mã băm **khác** lần trước | **Cập nhật đúng dòng đó**; phiếu so khớp đổi thì đánh dấu cần quét lại |
| Đã có, mã băm **giống** | **Bỏ qua**, không ghi gì |
| Có trong CSDL nhưng **không còn** trong file mới | **Giữ nguyên**, chỉ báo số lượng (không tự xoá) |

Code:
```python
old = self.existing.get(ref)          # tìm dòng này trong dữ liệu đã có (theo mã nguồn)
if old is None:
    self._new.append(rec)             # chưa có → thêm
elif old[1] != h:                     # có, nhưng mã băm khác → cập nhật
    rec.pk = old[0]
    self._upd.append(rec)
else:
    self.stats.unchanged += 1         # giống hệt → bỏ qua
```

Kết quả thật: nạp lại file nguoiduado lần thứ hai báo **"thêm 0, cập nhật 0, giữ nguyên 7.183"**, không ghi lại dòng nào.

### Tính chất "lũy đẳng" (idempotent)
Chạy lại một lệnh nhiều lần cho **cùng kết quả**, không sinh dữ liệu trùng. Đây là tính chất cần có của mọi quy trình nhập dữ liệu, vì người vận hành có thể lỡ chạy lại. Hai lớp bảo vệ:
1. Luật trên: so mã nguồn và mã băm.
2. Ràng buộc CSDL `unique_together("source", "source_ref")` (Bài 2): kể cả code có lỗi, CSDL cũng không cho lưu trùng.

### Ghi theo lô
Ghi từng dòng một thì mỗi dòng là **một lần đi tới CSDL**: 583.000 lần, rất chậm. Thay vào đó, máy gom **2.000 dòng** rồi ghi **một lần** (`bulk_create`, `bulk_update`), trong một giao dịch. Giống chở hàng bằng xe tải thay vì xách từng món. Kết quả: nhập 583.000 dòng mất khoảng 6 phút.

### Lập sẵn phiếu so khớp lúc nhập
Mỗi bản ghi được lập phiếu so khớp (Bài 7) **ngay lúc nhập**, nên lượt quét sau không phải lập lại.
- Nguồn **nhỏ** (vài nghìn dòng): bản ghi mới được đánh dấu "cần quét", lượt quét sau so chúng với các bài đăng.
- Nguồn **rất lớn** (583.000 mộ): **không** quét từ phía mộ, vì quá tốn. Thay vào đó, các bài đăng sẽ **tự tìm tới** các mộ khi bài được quét.

---

## Phần D – Quét so khớp chạy nền

### Vấn đề
Một lượt quét có thể mất **vài phút**. Nhưng một request HTTP không được chờ lâu như vậy: máy chủ cắt sau 60 giây, và app sẽ hiện "đang tải…" mãi.

### Cách giải: làm nền, báo tiến độ
Giống gửi đồ đi giặt: tiệm đưa bạn **phiếu hẹn** rồi giặt trong lúc bạn về nhà. Bạn gọi điện hỏi "xong chưa?" khi cần.

([matching/runner.py](../backend/matching/runner.py))
1. Quản trị viên bấm **"Quét so khớp"** → app gửi `POST /api/mod/matching/` với `mode = "quick"` hoặc `"deep"`.
2. Máy chủ **khởi động một luồng nền** (thread, xem dưới) để quét, rồi **trả lời ngay** `202 Accepted` ("đã nhận, đang làm").
3. App cứ vài giây lại hỏi `GET /api/mod/matching/` để xem tiến độ, ví dụ "So khớp: 1.250 mục".
4. Xong thì trạng thái chuyển thành `done` kèm thống kê.

**Thread (luồng) là gì?** Một chương trình có thể làm nhiều việc **song song**. Mỗi "dòng việc" chạy song song gọi là một luồng. Luồng chính tiếp tục trả lời request, luồng nền lo việc quét.

### Ba cơ chế an toàn

**1. Khoá: chỉ một lượt quét tại một thời điểm.**
Trạng thái `running` được lưu trong `JobState`. Có ai bấm quét khi đang có lượt chạy thì nhận `409 Conflict` kèm câu "Đang có một lượt quét chạy, vui lòng đợi." Nhờ vậy hai lượt quét không tranh nhau ghi cùng dữ liệu.

**2. Nhịp tim (heartbeat): phát hiện lượt quét đã "chết".**
- Một luồng phụ ghi thời gian hiện tại vào `JobState` **mỗi 15 giây**, giống mạch đập.
- Nếu máy chủ tắt hoặc khởi động lại giữa chừng, luồng quét chết, nhịp tim **ngừng**.
- Khi có người hỏi trạng thái mà nhịp tim **quá 90 giây** không cập nhật, hệ thống kết luận lượt quét đã bị gián đoạn. Nó đổi trạng thái thành `failed` kèm lời giải thích, và **mở lại nút quét**.
- Không có cơ chế này, trạng thái sẽ kẹt ở `running` mãi, và không ai bấm quét được nữa.

**3. Nút Dừng: huỷ an toàn.**
- Bấm Dừng → hệ thống ghi một **cờ** `manual_run_cancel`.
- Trong lúc quét, cứ khoảng 50 mục, vòng quét lại **kiểm tra cờ**. Thấy cờ thì dừng gọn gàng.
- Phần đã quét **được giữ lại**, lần sau quét tiếp.

### Hai chế độ quét
| Chế độ | Quét gì | Ngưỡng |
|---|---|---|
| **Nhanh** (`quick`) | Chỉ những gì **mới hoặc vừa đổi** (phiếu "bẩn") | 60 |
| **Kỹ** (`deep`) | Mọi **bài đăng** còn mở (không quét lại 600.000 mộ) | 50 (thấp hơn để không bỏ sót) |

Các cặp đã chấm mà không đổi thì được dùng lại (Bài 7), nên quét kỹ cũng không tốn gấp đôi.

### "Mốc nước" (watermark): chỉ xử lý cái mới
Hệ thống ghi lại **thời điểm bắt đầu lượt quét trước** vào `JobState` (khoá `extract`, `records`). Lượt sau chỉ lấy các bài, bình luận, bản ghi có `updated_at` (Bài 2) **sau mốc đó**. Giống đánh dấu trang sách đang đọc dở.

### Vì sao không dùng công cụ hàng đợi chuyên dụng (Celery)?
Hội đồng có thể hỏi câu này. Trả lời: hệ thống chạy trên **một máy chủ**, chỉ quản trị viên bấm quét, tần suất thấp. Một luồng nền kèm khoá, nhịp tim và cờ huỷ là đủ, và đơn giản hơn nhiều. Khi tải lớn (nhiều máy chủ, quét liên tục) thì chuyển sang Celery kèm Redis.

Hạn chế, nên tự nêu: máy chủ chạy 3 tiến trình Gunicorn (Bài 12). Khoá trong bộ nhớ chỉ có tác dụng trong một tiến trình; việc chống chạy trùng giữa các tiến trình dựa vào trạng thái lưu trong CSDL. Vẫn còn một khe thời gian rất nhỏ nếu hai người bấm đúng cùng lúc. Muốn chặt tuyệt đối thì dùng khoá của CSDL.

---

## Tự kiểm tra

1. Vì sao phải dùng Selenium cho nguoiduado.vn?
2. Crawler Facebook bảo vệ dữ liệu cá nhân bằng những cách nào?
3. Kể 4 trường hợp khi nạp lại file và cách xử lý từng trường hợp.
4. "Lũy đẳng" nghĩa là gì?
5. Vì sao quét so khớp phải chạy nền?
6. Nhịp tim dùng để làm gì? Không có nó thì chuyện gì xảy ra?

<details>
<summary>Đáp án</summary>

1. Trang viết bằng AngularJS, nội dung do JavaScript vẽ ra. Phải dùng trình duyệt thật mới thấy dữ liệu.
2. Người dùng tự đăng nhập, script không đọc mật khẩu; che số điện thoại, email, số tài khoản, địa chỉ ngay khi lưu; không lưu tên, link cá nhân, chỉ lưu mã ẩn danh; bài vào trạng thái chờ duyệt.
3. Mới → thêm; đổi (mã băm khác) → cập nhật đúng dòng; giống → bỏ qua; không còn trong file → giữ nguyên, chỉ báo số lượng.
4. Chạy lại nhiều lần cho cùng kết quả, không sinh dữ liệu trùng.
5. Quét mất vài phút, request HTTP không được chờ lâu như vậy. Chạy nền thì trả lời ngay, app hỏi tiến độ sau.
6. Phát hiện lượt quét đã chết (máy chủ khởi động lại). Không có nó, trạng thái kẹt ở "đang chạy" mãi và không ai quét được nữa.
</details>

## Nói khi bảo vệ

> "Dữ liệu đến từ bốn nguồn, trong đó nguoiduado.vn là trang AngularJS nên em dùng Selenium để thu thập. Việc nhập là tăng dần: mỗi dòng có mã nguồn và mã băm SHA-256 nội dung. Nạp lại cùng file thì chỉ dòng mới được thêm, dòng đổi được cập nhật, dòng giống hệt bỏ qua, nên lệnh có tính lũy đẳng. Dữ liệu được ghi theo lô 2.000 dòng nên 583.000 dòng chỉ mất khoảng 6 phút. Quét so khớp chạy trong luồng nền, có khoá chống chạy trùng, có nhịp tim 15 giây để phát hiện khi máy chủ khởi động lại, và có nút dừng an toàn."

⬅️ [Bài 8](08_trich_xuat_va_ai.md) · ➡️ [Bài 10 – Kotlin và Android](10_kotlin_android.md)
