# Quy trình xử lý dữ liệu – Hỗ trợ thân nhân tìm kiếm mộ liệt sĩ

Tài liệu này mô tả dữ liệu đi qua hệ thống thế nào: từ nguồn, qua nhập, chuẩn hoá, trích xuất, so khớp, kiểm duyệt, rồi tới điện thoại người dùng. Có thêm phần nói khi nào gọi DeepSeek, gọi thế nào, tốn bao nhiêu, và cách cập nhật dữ liệu sau khi app đã phát hành.

---

## 1. Tổng quan

```
 NGUỒN                      NHẬP (tăng dần)          CHUẨN HOÁ / TRÍCH XUẤT        SO KHỚP                 KIỂM DUYỆT            NGƯỜI DÙNG
 ─────────────────────      ───────────────────      ──────────────────────        ──────────────          ─────────────         ───────────
 chinhsachquandoi (CSV) ─┐                           MartyrRecord                  MatchItem (khoá)        Hàng chờ cặp khớp     App Android
 nguoiduado.vn (CSV)  ───┼─► lệnh import_* ────────► (bản ghi có cấu trúc) ──┐     ─► tìm ứng viên ──►     (điểm ≥ 60)      ──►  (luôn lấy dữ
 File Excel 583k mộ  ────┘   + mã băm từng dòng                               ├──►  ─► chấm điểm 0–100   người duyệt xác        liệu mới từ
                                                                             │     ─► MatchPair (cache)   nhận → Case,           máy chủ)
 Bài đăng trên app  ──────► kiểm duyệt trước ───► Post ─► Extraction ────────┘                            gửi thông báo
 Nhóm Facebook (thử) ─────► import_facebook ────► (chờ duyệt, đã che SĐT)     (luật; DeepSeek chỉ khi cần)
```

Nguyên tắc chung:

1. **Dữ liệu có cấu trúc thì không cần AI.** CSV và Excel đã có cột Họ tên, Năm sinh, Quê… nên chỉ cần đọc cột rồi chuẩn hoá. Không gọi DeepSeek.
2. **Chỉ làm lại phần thay đổi.** Mỗi bước đều có mã băm hoặc số phiên bản. Dữ liệu không đổi thì bỏ qua.
3. **Máy chỉ gợi ý, người quyết định.** Không có cặp khớp nào tự công bố. Người kiểm duyệt phải xác nhận trước khi thân nhân được báo.

---

## 2. Nguồn dữ liệu

| Nguồn | Số bản ghi | Cách lấy | Loại nguồn trong app |
|---|---:|---|---|
| chinhsachquandoi (danh sách liệt sĩ) | ~9.700 | file CSV `lietsi_data.csv` → `import_lietsi_ccb` | Nhà nước |
| nguoiduado.vn (hồ sơ theo đơn vị) | ~7.200 | crawler Selenium `crawler/crawl_nguoiduado.py` → CSV → `import_nguoiduado` | Cộng đồng (tình nguyện) |
| Danh sách mộ ~600.000 (Excel) | ~583.600 | `import_mo_liet_si` | Cộng đồng + ghi chú "nguồn gốc chưa xác minh" |
| Nhóm Facebook (thử nghiệm) | 500 bài | crawler Selenium `crawler/crawl_facebook_group.py` → `import_facebook` | Bài đăng **chờ duyệt**, đã che SĐT, không lưu tên tác giả |
| Người dùng đăng trên app | – | form đăng bài | Bài đăng, phải duyệt trước khi hiện |

Dữ liệu thô nằm ở `crawl_data/`. Thư mục này **không đưa lên GitHub** vì có số điện thoại và địa chỉ người cung cấp.

---

## 3. Nhập dữ liệu (import)

Cả 3 lệnh nhập dùng chung lớp `matching/importing.py → RecordSync`.

**Bước 1. Đọc và làm sạch từng dòng**
- Ô trống hoặc giữ chỗ (`--`, `Chưa rõ`, `Không rõ`) được coi là rỗng.
- Ngày kiểu số Excel (VD `26396`) được đổi thành `07/04/1972`. Năm chỉ nhận trong khoảng 1880–2029.
- Bỏ tên "Vô danh", "Chưa rõ họ tên" (~2.000 dòng), vì không thể tìm theo tên.
- Tách "Tên cha / Tên mẹ" ra từ cột người thân. Tách "H1 - CS" thành cấp bậc và chức vụ.
- "Vị trí mộ" như `Số mộ: 106 - Hàng: - Lô:` được rút gọn thành `Số mộ: 106`.

**Bước 2. Băm nội dung dòng (`row_hash`)**
- Mỗi dòng được băm SHA-256 trên toàn bộ các cột. Các cột chỉ là số thứ tự (`STT`, `Trang`, `Gốc`) bị bỏ qua, vì chúng đổi khi file được sắp xếp lại.
- Mã nguồn (`source_ref`: cột Mã/ID) cho biết dòng nào là dòng nào.

**Bước 3. Đồng bộ tăng dần**

| Trường hợp | Xử lý |
|---|---|
| Mã nguồn chưa có trong CSDL | **Thêm mới** và dựng khoá so khớp |
| Đã có, mã băm **khác** lần trước | **Cập nhật đúng dòng đó**. Nếu khoá so khớp đổi thì đánh dấu cần quét lại |
| Đã có, mã băm **giống** lần trước | **Bỏ qua**, không ghi gì |
| Có trong CSDL nhưng file mới không còn | **Giữ nguyên**, chỉ báo số lượng (không tự xoá) |

Ví dụ: nạp lại file Excel 583.000 dòng chỉ thêm 5 dòng, kết quả là `thêm 5, cập nhật 0, giữ nguyên 583.6xx`. Chỉ 5 dòng đó được ghi và so khớp. Các test tự động trong `tests/test_import_nguoiduado.py → IncrementalImportTests` kiểm tra đúng ba trường hợp này.

**Bước 4. Ghi theo lô**: `bulk_create` / `bulk_update` 2.000–5.000 dòng một lần, trong transaction. Đồng thời dựng sẵn `MatchItem` (khoá so khớp) cho từng bản ghi.
- Nguồn nhỏ (CSV): bản ghi mới được đánh dấu *cần quét*, nên lượt quét sau sẽ so chúng với các bài đăng.
- Nguồn rất lớn (Excel 583k): không quét từ phía mộ, vì quá tốn. Thay vào đó, **mọi bài đăng đang mở được đánh dấu quét lại** để tự tìm tới các mộ mới. Việc này chỉ xảy ra khi thực sự có dòng mới hoặc đổi.

---

## 4. Chuẩn hoá (normalize)

File `matching/normalize.py`. Mọi trường được đưa về một dạng chung trước khi so sánh:

- **Tên**: bỏ dấu, viết thường, gộp khoảng trắng. Tách **tên gọi** (chữ cuối, VD "An") để so chặt. Nhận diện họ phổ biến của người Việt.
- **Địa danh**: nhận cả **63 tỉnh cũ** lẫn **34 tỉnh sau sáp nhập 2025**, cùng các tên lịch sử (Hà Nam Ninh, Hà Bắc, Bình Trị Thiên…). Ví dụ "Hà Nam Ninh" → {Hà Nam, Nam Định, Ninh Bình} → tỉnh mới tương ứng. Có thêm huyện và xã.
- **Đơn vị**: "Trung đoàn 24", "E24", "e24" đều thành mã `E24`. "Sư đoàn 304", "F304" thành `F304`. Viết tắt c/d/e/f/qđ cũng được tách.
- **Nghĩa trang**: bỏ các từ chung ("nghĩa trang", "liệt sĩ", "NTLS", "huyện", "xã"…) để chỉ so phần tên riêng.
- **Năm**: chỉ nhận năm có 4 chữ số trong khoảng hợp lý.
- `search_text`: chuỗi không dấu gộp các trường, dùng cho ô tìm kiếm (có chỉ mục `full_name`, tìm trong 600k dòng mất ~0,2 giây).

---

## 5. Trích xuất thông tin từ bài đăng (extraction)

Bài đăng gồm hai phần: các **ô form** (họ tên, năm sinh, quê, đơn vị…) và **phần mô tả tự do**. File `matching/extract.py` xử lý như sau:

1. **Tầng luật (miễn phí, luôn chạy)**: dùng biểu thức chính quy để bắt "Liệt sĩ Nguyễn Văn A", "sinh năm 1950", "quê …", "hy sinh 1972", "E24/F304", "nghĩa trang …", "tên cha/mẹ …". Có kiểm tra tên hợp lý (phải có họ Việt) và chặn bắt lố (tên không vắt qua dòng, quê dừng ở "hy sinh/nhập ngũ").
2. **Gộp với ô form**: ô form luôn được ưu tiên. Phần trích từ mô tả chỉ bổ sung ô còn trống.
3. **Tầng DeepSeek (tuỳ chọn, chỉ khi cần)**: xem mục 8.
4. **Lưu cache**: kết quả lưu trong bảng `Extraction`, khoá theo `content_hash` (băm nội dung bài) và `extractor_version` (hiện là `rules-v6`). Nội dung bài không đổi thì **không trích lại**. Khi luật được nâng cấp, chỉ cần tăng phiên bản là hệ thống trích lại.

Bình luận cũng được trích như bài đăng nếu có thông tin liệt sĩ.

---

## 6. So khớp (matching)

File `matching/pipeline.py` và `matching/scoring.py`. Admin bấm nút **"Quét so khớp"** để chạy (đã bỏ worker 15 phút). Có hai chế độ: nhanh (chỉ phần thay đổi) và sâu (quét lại toàn bộ).

**6.1. Khoá so khớp (`MatchItem`)**: mỗi bài đăng hoặc bản ghi có một dòng khoá đã chuẩn hoá: tên, tên gọi, tên khác, năm sinh, năm mất, tỉnh mới/cũ, huyện, xã, đơn vị, cha mẹ, nghĩa trang. Khoá có `version` (băm). Khoá không đổi thì không cần quét lại.

**6.2. Tìm ứng viên**: không so 1 bài với cả 600k mộ. Hệ thống lọc qua nhiều kênh có giới hạn (cùng tên đầy đủ, cùng tên gọi + năm, cùng tỉnh + tên gọi, cùng đơn vị…), lấy tối đa 50 ứng viên.

**6.3. Chấm điểm 0–100**

| Tiêu chí | Trọng số |
|---|---:|
| Họ tên | 35 |
| Tỉnh (quê) | 15 |
| Năm sinh | 10 |
| Năm hy sinh | 10 |
| Đơn vị | 10 |
| Huyện / Xã / Cha mẹ / Nghĩa trang | 5 mỗi loại |

Các luật chặn khớp nhầm:
- Tên gọi (chữ cuối, đã bỏ dấu) phải trùng hẳn: "An" ≠ "Anh", "Hồ" ≠ "Thơ". Vì so sau khi bỏ dấu nên "An" và "Ân" được coi là trùng; cách này chịu được lỗi gõ dấu, còn năm, quê, đơn vị và người duyệt sẽ phân biệt tiếp.
- Khác họ thì điểm tên bị giới hạn ở 0,65.
- **Chỉ có trường tên** (hai bên không cùng có trường nào khác để so) thì tối đa 45 điểm, không vào hàng chờ.
- Bằng chứng yếu thì tối đa 55 điểm, cũng chưa vào hàng chờ. Bằng chứng yếu nghĩa là: không có bằng chứng mạnh nào (quê, huyện, xã, đơn vị, cha mẹ, nghĩa trang giống ≥ 0,85) và có ít hơn 2 trường ngoài tên khớp. VD "Nguyễn Văn An, hy sinh 1972" ở cả hai bên: điểm thô 90, nhưng bị chặn còn 55.

**6.4. Kết quả**
- Điểm ≥ **60**: cặp vào **hàng chờ duyệt**. Chế độ **Quét kỹ** (admin bấm tay) dùng ngưỡng thấp hơn là 50.
- Hai bản ghi nguồn giống nhau ≥ **85**: nghi **trùng lặp**, cần người duyệt xác nhận trước khi gộp.
- Mọi cặp được lưu trong `MatchPair` cùng phiên bản bộ chấm điểm (`score-v8`). Cặp đã chấm mà hai bên không đổi thì không chấm lại. Cặp người duyệt đã từ chối thì không hiện lại.

---

## 7. Kiểm duyệt và thông báo

1. **Bài đăng** (cả từ app lẫn Facebook) phải được người kiểm duyệt duyệt trước khi hiện công khai. Hệ thống tự che số điện thoại/email trong nội dung và cảnh báo các từ khoá lừa đảo ("chuyển khoản", "phí tìm mộ"…).
2. **Cặp khớp** trong hàng chờ: người duyệt xem hai hồ sơ cạnh nhau cùng lý do chấm điểm, rồi chọn *Xác nhận*, *Từ chối* hoặc *Cần thêm thông tin*.
3. Khi xác nhận, hệ thống tạo **Case** (hồ sơ vụ việc) và gửi **thông báo** cho thân nhân. Thông tin liên hệ chỉ được trao khi hai bên đồng ý.
4. Mọi thao tác được ghi vào **AuditLog** (ai, lúc nào, làm gì).

---

## 8. DeepSeek: khi nào dùng, gọi thế nào, tính phí ra sao

### 8.1. Khi nào được gọi

DeepSeek **chỉ** được gọi trong 2 trường hợp, và chỉ khi máy chủ có `DEEPSEEK_API_KEY`. **Hiện chưa cấu hình key, nên chi phí là 0 đ.** Hệ thống chạy hoàn toàn bằng tầng luật.

**(a) Trích xuất bài đăng / bình luận viết tự do.** Phải thoả *tất cả* điều kiện sau:
- Form **chưa đủ**: thiếu họ tên, hoặc có họ tên nhưng có ít hơn 2 trong 4 nhóm {năm sinh/năm mất, quê quán, đơn vị, nơi an táng}. Form đủ thì **không bao giờ gọi** (hàm `form_is_sufficient`).
- Văn bản có liên quan tới liệt sĩ/tìm mộ (`is_relevant`).
- Văn bản dài hơn 60 ký tự (sau chuẩn hoá).
- Tầng luật bắt được **ít hơn 3** trong 6 thông tin chính (tên, quê, đơn vị, năm sinh, năm mất, nghĩa trang).
- Bài **chưa từng trích** với nội dung này (cache theo `content_hash`). Sửa bài thì mới trích lại.

**(b) Xếp hạng lại cặp "sát ngưỡng"**: cặp đang chờ duyệt có điểm 50–80 và chưa có ý kiến AI. Tối đa **50 cặp mỗi lượt quét**. Kết quả chỉ là *gợi ý* cho người duyệt, không tự quyết.

**Không bao giờ gọi** khi: nhập CSV/Excel (dữ liệu có cấu trúc), tìm kiếm, hiển thị, hoặc chấm điểm thông thường.

### 8.2. Gọi thế nào

File `backend/matching/llm.py → chat_json()`:

```
POST https://api.deepseek.com/chat/completions
Authorization: Bearer <DEEPSEEK_API_KEY>
{
  "model": "deepseek-flash",
  "messages": [
    {"role": "system", "content": <prompt hệ thống CỐ ĐỊNH, ~600 ký tự, mô tả schema JSON>},
    {"role": "user",   "content": <nội dung bài ĐÃ CHE SĐT/email, cắt tối đa 6.000 ký tự>}
  ],
  "response_format": {"type": "json_object"},   // bắt buộc trả JSON
  "temperature": 0,                              // kết quả ổn định
  "max_tokens": 600
}
```

- Prompt hệ thống giữ cố định để DeepSeek **cache** phần đầu. Phần cache hit rẻ hơn khoảng 50 lần.
- Nếu trả về rỗng thì thử lại 1 lần. JSON lỗi hoặc mạng lỗi thì bỏ qua và dùng kết quả tầng luật. Hệ thống không bao giờ hỏng vì AI.
- Kết quả AI **chỉ điền ô còn trống**, không ghi đè ô form người dùng nhập. Mọi cặp khớp vẫn phải qua người duyệt.
- Không gửi tên tác giả, SĐT hay email lên DeepSeek.
- Số lần gọi và số token được cộng dồn theo mục đích (`extract` / `rerank`) trong `JobState "llm_usage"` (xem trong Django admin → Job states).

### 8.3. Tính phí

Bảng giá `deepseek-flash` (USD / 1 triệu token, theo trang giá DeepSeek):

| | Cache hit (đầu vào) | Cache miss (đầu vào) | Đầu ra |
|---|---:|---:|---:|
| Giờ cao điểm | $0,006 | $0,30 | $1,20 |
| Giờ thấp điểm (giảm 50%) | $0,003 | $0,15 | $0,60 |

Giờ cao điểm: 01:00–04:00 và 06:00–10:00 UTC, thứ 2–6. Theo giờ Việt Nam là **08:00–11:00 và 13:00–17:00**. Các giờ khác và cuối tuần là thấp điểm.

Ước tính cho **một lần trích xuất** (~750 token đầu vào, ~150 token đầu ra):
- Cao điểm: 750 × 0,30/10⁶ + 150 × 1,20/10⁶ ≈ **$0,0004** (~10 đ)
- Thấp điểm: ≈ **$0,0002** (~5 đ)

| Kịch bản | Số lần gọi | Chi phí ước tính |
|---|---:|---:|
| 500 bài Facebook (khoảng nửa số bài cần AI) | ~250 | $0,05 – 0,10 |
| 1 lượt rerank tối đa | 50 | ~$0,01 – 0,02 |
| App phát hành, 1.000 lần gọi/ngày | 30.000/tháng | **$6 – 12/tháng** |
| Nhập 583k mộ từ Excel | 0 | $0 |

Cách giữ chi phí thấp đã được làm sẵn:
1. Form đủ thì không gọi.
2. Mỗi nội dung chỉ gọi một lần (cache).
3. Prompt cố định để hưởng giá cache hit.
4. Giới hạn 6.000 ký tự và 600 token đầu ra.
5. Rerank tối đa 50 cặp mỗi lượt.
6. Quét thủ công nên admin kiểm soát được thời điểm, có thể chọn giờ thấp điểm.

### 8.4. Ở app: hướng người dùng ghi sao cho ít phải gọi AI

Màn hình **Đăng bài** có:
- **Thẻ "💡 Ghi thế nào để tìm nhanh, chính xác"**: lời khuyên lấy từ máy chủ (`/api/app-config/` → `post_tips`), admin sửa được mà không cần cập nhật app. Ví dụ: điền vào đúng ô thay vì gộp vào mô tả; ghi họ tên đủ dấu; năm 4 chữ số; quê dạng xã – huyện – tỉnh; đơn vị dạng E24/F304; **chép lại chữ trên giấy báo tử/bia mộ dạng text thay vì chỉ đăng ảnh**; mô tả chỉ để kể thêm điều chưa có ô; không ghi SĐT.
- **Thanh "Đã điền x/5 thông tin chính"**: dùng đúng luật `form_is_sufficient` của máy chủ. Khi chưa đủ, thanh nhắc cụ thể còn thiếu ô nào.
- Gợi ý ngay trên phần mô tả: thông tin nào đã có ô riêng thì nên điền vào ô đó.

---

## 9. Cập nhật sau khi phát hành

### 9.1. Dữ liệu từ các nguồn luôn được cập nhật
- **Nạp lại file y hệt, chỉ thêm vài dòng**: chỉ các dòng mới được thêm, dữ liệu cũ không bị nhập lại (mục 3). Dòng bị sửa ở nguồn thì cập nhật đúng dòng đó. Dòng biến mất khỏi file thì được giữ lại, chỉ báo số lượng. Muốn xoá thì người quản trị xoá có chủ đích.
- **Crawler chạy lại được**: `crawl_nguoiduado.py` và `crawl_facebook_group.py` ghi tiếp vào file. Sau đó chạy lại lệnh `import_*` tương ứng, và chỉ phần mới được ghi.
- **Lệnh cập nhật định kỳ** (có thể đặt lịch trên VPS, VD mỗi tuần):
  ```bash
  python manage.py import_lietsi_ccb ../crawl_data/lietsi_data.csv
  python manage.py import_nguoiduado ../crawl_data/nguoiduado_all.csv
  python manage.py import_mo_liet_si "../crawl_data/<file mới>.xlsx"
  ```
  Sau đó admin bấm **Quét so khớp (nhanh)**. Lượt này chỉ xử lý bản ghi và bài đăng mới hoặc đổi.
- Lưu ý: lần nạp lại **đầu tiên** sau khi thêm tính năng này sẽ điền mã băm cho toàn bộ dữ liệu cũ (một lần duy nhất, Excel mất vài phút). Từ lần sau mới bỏ qua được.

### 9.2. App trên điện thoại tự cập nhật, người dùng không phải thao tác
- **Dữ liệu**: app không lưu bản sao dữ liệu mà luôn hỏi máy chủ. Dữ liệu mới nhập là người dùng thấy ngay. Màn hình tìm kiếm **tự tải lại** khi người dùng quay lại app sau hơn 60 giây. Số thông báo và việc chờ duyệt được làm mới mỗi lần màn hình hiện lại.
- **Nội dung hiển thị điều khiển từ máy chủ** (`GET /api/app-config/`, sửa trong Django admin → Job states → `app_config`):
  - `post_tips`: lời khuyên đăng bài
  - `announcement`: dòng thông báo chung hiện trên đầu app
  - `latest_version_code`: có bản mới thì hiện banner nhắc nhẹ
  - `min_version_code`: bản quá cũ (VD API đã đổi) thì hiện màn hình **bắt buộc cập nhật**, có nút mở Play Store
  - `update_url`: link Play Store
- **Bản app mới**: phát hành qua Google Play. Play Store mặc định **tự cập nhật app** khi máy có Wi-Fi, nên người dùng không cần làm gì. `min_version_code` là lớp bảo vệ cho máy tắt tự cập nhật.
- **Tương thích ngược**: khi đổi API, chỉ thêm trường mới, không xoá trường cũ. Chỉ nâng `min_version_code` khi bắt buộc.

### 9.3. Thay đổi luật so khớp hoặc trích xuất
- Tăng `RULE_VERSION` (trích xuất) hoặc `SCORER_VERSION` (chấm điểm). Lượt quét sau sẽ tự làm lại những gì bị ảnh hưởng.
- Các cặp người duyệt đã xác nhận hoặc từ chối được giữ nguyên.

---

## 10. Dữ liệu được lưu ở đâu

| Thứ | Nơi lưu |
|---|---|
| CSDL khi chạy thử trên máy | `backend/db.sqlite3` (~600 MB) |
| CSDL khi chạy trên VPS | PostgreSQL trong Docker (volume `pgdata`), có pg_trgm để tìm gần đúng |
| Ảnh bia mộ / giấy tờ | `backend/media/` (VPS: volume `media`) |
| Dữ liệu thô đã crawl | `crawl_data/` (chỉ ở máy, không lên GitHub) |
| Cấu hình app, thống kê DeepSeek, mốc quét | bảng `JobState` (`app_config`, `llm_usage`, watermark) |
