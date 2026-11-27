# Bài 5 – Nghiệp vụ: ai làm gì, bài đăng đi qua những bước nào

Mục tiêu: kể lại được trọn vẹn một câu chuyện, từ lúc thân nhân đăng bài đến lúc được kết nối với người biết chỗ chôn. Biết code nào lo từng bước.

---

## 5.1. Hai loại "vai trò": rất dễ nhầm

Dự án có **hai** khái niệm vai trò hoàn toàn khác nhau.

### Loại 1 – Vai trò người cung cấp thông tin (`ProviderRole`)
Người dùng **tự chọn** khi đăng ký:

| Mã | Nghĩa |
|---|---|
| `relative` | Thân nhân liệt sĩ |
| `veteran` | Cựu chiến binh |
| `witness` | Nhân chứng |
| `caretaker` | Người quản lý nghĩa trang |
| `volunteer` | Tình nguyện viên |
| `other` | Khác |

Vai trò này **chỉ là thông tin**, để người đọc biết tin đến từ ai: lời một cựu chiến binh cùng đơn vị đáng tin hơn một người không quen biết. Nó **không cho thêm quyền gì**.

### Loại 2 – Vai trò hệ thống (`user` / `moderator` / `admin`)
Đây mới là **quyền hạn**. Xem [community/roles.py](../backend/community/roles.py).

| Vai trò | Ai | Làm được gì |
|---|---|---|
| **Người dùng** (`user`) | Mọi người | Đăng bài, bình luận, tìm kiếm, báo cáo, chặn |
| **Kiểm duyệt viên** (`moderator`) | Thuộc nhóm "Kiểm duyệt viên" | Thêm: duyệt bài, xem xét cặp khớp, xử lý báo cáo, xác minh bản ghi, xem liên hệ riêng tư |
| **Quản trị viên** (`admin`) | Thuộc nhóm "Quản trị viên" hoặc là superuser | Thêm: cấp/thu quyền kiểm duyệt, khoá/mở khoá tài khoản, bấm quét so khớp |

Quyền **cộng dồn**: quản trị viên làm được mọi việc của kiểm duyệt viên. Code:
```python
def is_admin(user) -> bool:
    return bool(user and user.is_authenticated and user.is_active
                and (user.is_superuser or _in_group(user, ADMIN_GROUP)))

def is_moderator(user) -> bool:
    return is_admin(user) or _in_group(user, MODERATOR_GROUP)   # là admin thì cũng là moderator
```
- `Group` (nhóm) là tính năng có sẵn của Django: tạo nhóm, xếp người vào nhóm.
- `_in_group` hỏi CSDL "người này thuộc những nhóm nào", rồi **nhớ lại** kết quả (`user._group_names`) để lần sau khỏi hỏi lại.

Cách chia quyền theo vai trò như vậy có tên chuyên môn là **RBAC** (Role-Based Access Control, phân quyền dựa trên vai trò).

**Cấp quyền kiểm duyệt** (`set_moderator`): thêm người đó vào nhóm "Kiểm duyệt viên", và đặt `is_staff = True` để họ vào được trang web `/admin/`.

---

## 5.2. Câu chuyện đầy đủ: từ bài đăng đến kết nối

Nhân vật:
- **Bà Lan**: thân nhân, đang tìm mộ chú là liệt sĩ Nguyễn Văn An.
- **Ông Bình**: cựu chiến binh, biết một ngôi mộ ở nghĩa trang Trường Sơn có thể là của liệt sĩ An.
- **Chị Hoa**: kiểm duyệt viên.
- **Anh Minh**: quản trị viên.

### Bước 1 – Bà Lan đăng bài "tìm mộ"
- App gửi `POST /api/posts/` với `kind = "seeking"`.
- Máy chủ lưu bài với `review_status = "pending"` (chờ duyệt).
- Hàm `notify_moderators_new_post` ([notify.py](../backend/community/notify.py)) tạo thông báo "Bài mới chờ kiểm duyệt" cho mọi kiểm duyệt viên.
- Lúc này **chỉ bà Lan thấy bài** (nhờ `get_queryset`, Bài 4). Bài **chưa** được đưa vào so khớp.

### Bước 2 – Ông Bình đăng bài "cung cấp thông tin"
Tương tự, `kind = "providing"`. Ông điền tên nghĩa trang, vị trí mộ, **di vật** (bi đông khắc tên), **lời kể** vị trí chôn cất. Bài cũng ở trạng thái chờ duyệt.

### Bước 3 – Chị Hoa duyệt hai bài
App gửi `POST /api/mod/posts/{id}/review/` với `action = "approve"` hoặc `"reject"`. Code trong [mod_api.py](../backend/community/mod_api.py):
```python
if act == "reject" and not note:
    return _bad("Cần ghi lý do từ chối để người đăng sửa lại.")
post.review_status = ReviewStatus.APPROVED if act == "approve" else ReviewStatus.REJECTED
post.reviewed_by, post.reviewed_at, post.review_note = request.user, timezone.now(), note
post.save()
log_action(request.user, f"post_{act}", post, note=note)       # ghi nhật ký
notify(post.author, ..., "Bài của bạn đã được duyệt", ...)      # báo cho tác giả
```
- **Từ chối bắt buộc ghi lý do**, để người đăng biết sửa chỗ nào.
- Ghi lại **ai duyệt, lúc nào**.
- Ghi **nhật ký** (`AuditLog`).
- Báo kết quả cho tác giả.

Sau khi duyệt, bài hiện công khai và **được đưa vào kho so khớp**.

### Bước 4 – Anh Minh bấm "Quét so khớp"
Máy chạy so khớp (Bài 7) và thấy bài bà Lan với bài ông Bình giống nhau ở nhiều điểm: cùng tên, cùng đơn vị E24, năm hy sinh trùng. Kết quả là một **cặp khớp** (`MatchPair`) 88 điểm, trạng thái `pending` (chờ duyệt).

### Bước 5 – Chị Hoa xem xét cặp khớp
Màn hình đặt **hai bài cạnh nhau**, so từng trường (tên, năm sinh, quê, đơn vị…). Mỗi dòng được tô màu: **xanh** = giống, **vàng** = hơi giống, **đỏ** = khác. Chị Hoa có ba lựa chọn:
- **Duyệt**: chị thấy đúng là một người.
- **Duyệt & gửi thông báo**: duyệt, đồng thời báo luôn cho hai bên.
- **Từ chối**: chị thấy là hai người khác nhau. Phải ghi lý do, để lần sau hệ thống không đề xuất lại nhầm.

### Bước 6 – Hệ thống gửi thông báo cho bà Lan và ông Bình
Nội dung thông báo ([services.py](../backend/matching/services.py), hàm `send_notification`):
> "Người kiểm duyệt thấy bài "…" có thể nói về cùng một liệt sĩ. Đây là GỢI Ý, CHƯA XÁC MINH. Hãy kiểm tra kỹ và không chuyển tiền cho bất kỳ ai."

Thông báo **không** chứa số điện thoại của bên kia.

### Bước 7 – Hai bên đồng ý kết nối
Mỗi người bấm **"Đồng ý kết nối"** (`POST /api/matches/{id}/consent/`). Khi **cả hai** đã đồng ý, hệ thống báo cho kiểm duyệt viên.

### Bước 8 – Chị Hoa chuyển liên hệ
Chị Hoa xem được số điện thoại hai bên (chỉ kiểm duyệt viên mới xem được). Chị gửi liên hệ cho hai bên, rồi bấm **"Đã chuyển liên hệ"**. Hệ thống ghi thời điểm `contact_shared_at` và báo cho hai bên.

---

## 5.3. Các trạng thái của cặp khớp (MatchPair)

Một cặp khớp đi qua các trạng thái sau. Hãy hình dung như đèn giao thông, mỗi lúc chỉ ở **một** trạng thái:

```
                 điểm < 60
   (máy tạo) ──────────────► auto_low (điểm thấp, không hiện cho người duyệt)
       │
       │ điểm ≥ 60
       ▼
    pending (chờ duyệt) ──── Từ chối ────► rejected (bị từ chối)
       │                                    │ (tự mở lại nếu sau này điểm tăng ≥ 10)
       │ Duyệt                              ▼
       ▼                                  pending
    approved (đã duyệt, gom vào hồ sơ Case)
       │
       │ Gửi thông báo
       ▼
    notified (đã báo hai bên) ── cả hai đồng ý ──► (chờ chuyển liên hệ) ──► contact_shared_at được ghi
```

Mỗi bước có **luật canh gác** trong [services.py](../backend/matching/services.py):

| Muốn làm | Chỉ được khi | Nếu sai |
|---|---|---|
| Duyệt (`approve`) | Đang `pending`, `auto_low` hoặc `rejected` | "Cặp này đã được duyệt hoặc đã gửi thông báo." |
| Gửi thông báo | Đang `approved` | "Phải duyệt cặp trước khi gửi thông báo." |
| Gửi thông báo lần 2 | **Không bao giờ** | "Cặp này đã gửi thông báo rồi." |
| Từ chối | Chưa `notified` | "Đã gửi thông báo cho thân nhân, không thể từ chối." |
| Đồng ý kết nối | Đang `notified` | "Cặp khớp chưa được gửi thông báo." |
| Đánh dấu đã chuyển liên hệ | Mọi bên đều đã đồng ý | "Chưa đủ sự đồng ý của các bên." |

Gọi sai thứ tự thì code "ném" `ModerationError`, API trả `400` kèm câu báo lỗi. Cách làm này có tên chuyên môn là **máy trạng thái** (state machine): một đối tượng chỉ được chuyển giữa các trạng thái theo những đường đã quy định.

---

## 5.4. Hồ sơ liệt sĩ (Case)

Khi chị Hoa **duyệt** một cặp, hàm `merge_into_case` cho hai bên vào chung **một hồ sơ** (`Case`), giống bỏ hai tờ giấy vào chung một bìa hồ sơ. Ba trường hợp:
- Hai bên chưa thuộc hồ sơ nào → **tạo hồ sơ mới**.
- Một bên đã có hồ sơ → bên kia **vào cùng hồ sơ đó**.
- Hai bên thuộc **hai hồ sơ khác nhau** → **gộp hai hồ sơ**, giữ hồ sơ có nhiều thành viên hơn.

Tính chất "bắc cầu": nếu bài A là cùng người với bài B, và B là cùng người với bản ghi C, thì cả A, B, C cùng một hồ sơ.

Hồ sơ gộp **nhiều thông tin hơn** từng bài riêng lẻ: bài A có quê, bản ghi C có đơn vị. Lần quét sau, hệ thống dùng hồ sơ gộp để tìm thêm, và có thể tìm ra những bản ghi mà từng bài riêng lẻ không tìm được.

---

## 5.5. Chống lừa đảo, báo cáo, chặn, khoá tài khoản

**Tự gắn cờ lừa đảo.** Mỗi lần lưu bài hoặc bình luận, hàm `scam_hits` ([normalize.py](../backend/matching/normalize.py)) dò các từ: "chuyển khoản", "chuyển tiền", "đặt cọc", "lệ phí", "phí tìm", "số tài khoản", "ngoại cảm", "gọi hồn", "momo", "thẻ cào"… Dò trên bản **không dấu**, nên viết "chuyen khoan" vẫn bị bắt. Ví dụ chạy thật:
```
scam_hits("Cần chuyển khoản đặt cọc trước")  →  ['chuyen khoan', 'dat coc']
```
Bài có cờ thì hiện nhãn cảnh báo. Kiểm duyệt viên có bộ lọc riêng "bài nghi lừa đảo". Ngoài ra, mọi danh sách bài đều kèm câu: *"Cảnh giác lừa đảo: không chuyển tiền, đặt cọc hay trả phí cho bất kỳ ai hứa chỉ mộ…"*

**Báo cáo vi phạm.** Người dùng báo cáo bài hoặc bình luận, bắt buộc có lý do. Kiểm duyệt viên chọn **ẩn** hoặc **bỏ qua**.

**Chặn người dùng.** Bà Lan chặn một người thì:
- bà không thấy bài và bình luận của người đó;
- người đó không bình luận được vào bài của bà;
- bà không nhận thông báo do người đó gây ra.

**Khoá tài khoản** (chỉ quản trị viên, bắt buộc ghi lý do):
```python
target.is_active = False
target.save(update_fields=["is_active"])
Token.objects.filter(user=target).delete()   # xoá vé → bị đăng xuất NGAY trên mọi thiết bị
```

**Nhật ký (AuditLog).** Mọi thao tác kiểm duyệt (duyệt bài, từ chối, duyệt cặp, gửi thông báo, khoá tài khoản, quét so khớp…) đều ghi một dòng: **ai – làm gì – với cái gì – lúc nào – chi tiết**. Khi có tranh cãi, xem lại được ai đã quyết định. Trên trang admin, nhật ký **không cho thêm, không cho xoá**.

---

## Tự kiểm tra

1. Hai loại vai trò khác nhau thế nào?
2. Kể 8 bước của câu chuyện bà Lan – ông Bình.
3. Vì sao từ chối bài hoặc từ chối cặp khớp phải ghi lý do?
4. Có gửi thông báo cho cùng một cặp hai lần được không? Vì sao?
5. Khoá tài khoản thì người đó bị đăng xuất ngay bằng cách nào?

<details>
<summary>Đáp án</summary>

1. Vai trò người cung cấp (thân nhân, cựu chiến binh…) chỉ là thông tin, không cho quyền. Vai trò hệ thống (người dùng, kiểm duyệt viên, quản trị viên) mới quyết định quyền hạn.
2. Đăng bài tìm mộ → đăng bài cung cấp → kiểm duyệt viên duyệt bài → quản trị viên quét so khớp → kiểm duyệt viên xem xét cặp → gửi thông báo → hai bên đồng ý → kiểm duyệt viên chuyển liên hệ.
3. Từ chối bài: để người đăng biết cần sửa gì. Từ chối cặp: để ghi lại vì sao hai bên khác người, tránh đề xuất lại nhầm.
4. Không. Code báo lỗi "Cặp này đã gửi thông báo rồi", tránh làm phiền và gây hiểu lầm cho thân nhân.
5. Xoá token của người đó. Mọi request sau đều trả 401, app tự đưa về màn hình đăng nhập.
</details>

## Nói khi bảo vệ

> "Hệ thống phân quyền theo vai trò với ba mức: người dùng, kiểm duyệt viên, quản trị viên, dùng Group của Django. Bài đăng được kiểm duyệt trước khi công khai. Cặp khớp do máy gợi ý phải được kiểm duyệt viên xem xét. Mỗi cặp đi theo một máy trạng thái chặt chẽ: chờ duyệt, đã duyệt, đã thông báo; không thể gửi thông báo hai lần hay từ chối sau khi đã báo. Thông tin liên hệ chỉ được chuyển khi cả hai bên đồng ý, qua người kiểm duyệt làm trung gian. Mọi thao tác đều ghi nhật ký."

⬅️ [Bài 4](04_api_drf.md) · ➡️ [Bài 6 – Chuẩn hoá dữ liệu](06_chuan_hoa.md)
