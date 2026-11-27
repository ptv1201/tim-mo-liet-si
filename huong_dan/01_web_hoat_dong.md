# Bài 1 – Web hoạt động thế nào

Mục tiêu: hiểu app điện thoại "nói chuyện" với máy chủ ra sao. Học xong bài này, bạn giải thích được chuyện gì xảy ra khi bấm nút **Đăng nhập**.

---

## 1.1. Client và Server

- **Client** (máy khách) là bên **hỏi**. Ở đây là app Android trên điện thoại.
- **Server** (máy chủ) là bên **trả lời**. Ở đây là chương trình Django chạy trên một máy tính luôn bật (gọi là VPS, tức máy chủ thuê trên mạng).

Một client hỏi, server trả lời. Mỗi lần hỏi–đáp là một vòng. App và server trao đổi hàng chục vòng như vậy khi bạn dùng app.

---

## 1.2. Địa chỉ: URL

Muốn hỏi thì phải biết hỏi ở đâu. Địa chỉ đó gọi là **URL**. Ví dụ:

```
https://timmolietsi.vn/api/posts/12/?kind=seeking
└─┬──┘   └─────┬─────┘└────┬─────┘ └────┬──────┘
  │            │           │            └── tham số (query): "chỉ lấy bài loại tìm mộ"
  │            │           └── đường dẫn (path): "bài đăng số 12"
  │            └── tên miền (domain): máy chủ nào
  └── giao thức: https (có mã hoá)
```

Trong dự án, mọi URL dành cho app đều bắt đầu bằng `/api/`. Danh sách đầy đủ nằm trong file [backend/config/urls.py](../backend/config/urls.py). Hãy coi file này là **"thực đơn"** của nhà hàng: nó liệt kê mọi thứ app được phép gọi.

---

## 1.3. HTTP: cách hỏi và cách trả lời

**HTTP** là "ngôn ngữ" mà client và server dùng để nói chuyện. Mỗi lần hỏi gọi là một **request** (yêu cầu), mỗi lần trả lời gọi là một **response** (phản hồi).

### Request gồm 4 phần

1. **Phương thức (method)**: muốn làm gì.
   | Method | Nghĩa | Ví dụ trong dự án |
   |---|---|---|
   | `GET` | **Lấy** dữ liệu, không thay đổi gì | Xem danh sách bài: `GET /api/posts/` |
   | `POST` | **Tạo mới** hoặc **thực hiện một hành động** | Đăng bài: `POST /api/posts/`; đăng nhập: `POST /api/auth/login/` |
   | `PATCH` | **Sửa** một phần | Sửa bài 12: `PATCH /api/posts/12/` |
   | `DELETE` | **Xoá** | Xoá bài 12: `DELETE /api/posts/12/` |
2. **URL**: hỏi ở đâu (mục 1.2).
3. **Header** (phần đầu thư): thông tin kèm theo. Quan trọng nhất là `Authorization: Token abc123…`, cho server biết **ai** đang hỏi.
4. **Body** (thân thư): dữ liệu gửi kèm, ví dụ email và mật khẩu. `GET` thường không có body.

### Response gồm 3 phần

1. **Mã trạng thái (status code)**: một con số cho biết kết quả. Chỉ cần nhớ chữ số đầu:
   - **2xx = thành công.**
     - `200` OK;
     - `201` đã tạo (đăng bài xong);
     - `202` đã nhận, đang làm nền (bấm quét so khớp);
     - `204` xong, không có gì để trả (đăng xuất).
   - **4xx = lỗi do phía hỏi.**
     - `400` dữ liệu sai (quên nhập tiêu đề);
     - `401` chưa đăng nhập hoặc token hết hiệu lực;
     - `403` không đủ quyền (người thường gọi chức năng kiểm duyệt);
     - `404` không tìm thấy;
     - `409` xung đột (đang có lượt quét khác chạy);
     - `429` gọi quá nhiều lần.
   - **5xx = lỗi do máy chủ.** `500` máy chủ gặp sự cố.
2. **Header**: thông tin kèm theo.
3. **Body**: dữ liệu trả về.

---

## 1.4. JSON: dữ liệu viết dạng chữ

Dữ liệu đi qua mạng phải ở dạng chữ. Dự án dùng **JSON**, một cách viết dữ liệu dễ đọc cho cả người lẫn máy:

```json
{
  "id": 12,
  "title": "Tìm mộ chú Nguyễn Văn An",
  "birth_year": 1950,
  "images": [],
  "author": { "id": 3, "display_name": "Lan", "role": "relative" }
}
```

Quy tắc JSON:
- `{ … }` là một **đối tượng**: nhiều cặp `"tên": giá trị`.
- `[ … ]` là một **danh sách**.
- Giá trị có thể là chữ (`"Lan"`), số (`1950`), đúng/sai (`true`/`false`), rỗng (`null`), một đối tượng khác hoặc một danh sách.

Đổi dữ liệu trong chương trình thành JSON gọi là **serialize** (tuần tự hoá). Đổi JSON ngược lại thành dữ liệu trong chương trình gọi là **deserialize**. Hai từ này gặp lại ở Bài 4.

---

## 1.5. Đăng nhập và token: chiếc vé xem phim

**Vấn đề**: HTTP **không nhớ** gì giữa các lần hỏi. Lần hỏi thứ hai, server không biết bạn là người vừa đăng nhập ở lần thứ nhất. (Tính chất này gọi là *stateless*, không lưu trạng thái.)

**Cách giải**: giống mua vé xem phim.
1. Bạn ra quầy, chứng minh mình là ai (nhập email + mật khẩu).
2. Quầy đưa bạn **một chiếc vé** có mã ngẫu nhiên. Đó là **token**.
3. Từ giờ, mỗi lần vào cửa (mỗi request) bạn chỉ cần **đưa vé**, không phải khai lại mật khẩu.
4. Đăng xuất = **xé vé** (server xoá token). Bị khoá tài khoản = server **thu hồi vé**.

Trong dự án:
- App giữ vé trong một kho nhỏ trên điện thoại: [SessionStore.kt](../android/app/src/main/java/vn/timmolietsi/app/data/local/SessionStore.kt).
- Mỗi request, app gắn vé vào header: `Authorization: Token <mã vé>` (xem [HttpClient.kt](../android/app/src/main/java/vn/timmolietsi/app/data/remote/HttpClient.kt), dòng `session.token?.let { conn.setRequestProperty("Authorization", "Token $it") }`).
- Server tra mã vé trong bảng token để biết người gọi là ai.

---

## 1.6. Đi chậm qua lần bấm "Đăng nhập"

Bà Lan nhập email `lan@gmail.com`, mật khẩu, rồi bấm **Đăng nhập**.

**Bước 1 – App kiểm tra sơ bộ.** File [UseCases.kt](../android/app/src/main/java/vn/timmolietsi/app/domain/usecase/UseCases.kt), lớp `LoginUseCase`:
```kotlin
val e = email.trim().lowercase()                                  // bỏ dấu cách thừa, đổi về chữ thường
if (!EMAIL.matches(e)) throw ValidationException("Email không hợp lệ.")       // email có dạng a@b.c không?
if (password.isBlank()) throw ValidationException("Vui lòng nhập mật khẩu.")  // có nhập mật khẩu chưa?
auth.login(e, password)                                           // ổn thì mới gửi lên máy chủ
```
Sai ở bước này thì app báo lỗi ngay, không cần chờ mạng.

**Bước 2 – App gửi request.** File [RepositoriesImpl.kt](../android/app/src/main/java/vn/timmolietsi/app/data/repository/RepositoriesImpl.kt):
```kotlin
val r = JSONObject(http.post("auth/login/", JSONObject().put("email", email).put("password", password)))
session.token = r.getString("token")
```
Request thực sự đi trên mạng trông như sau:
```
POST /api/auth/login/
Content-Type: application/json

{"email": "lan@gmail.com", "password": "matkhau123"}
```

**Bước 3 – Máy chủ xử lý.** File [backend/community/views.py](../backend/community/views.py), hàm `login`:
```python
@api_view(["POST"])                         # hàm này chỉ nhận method POST
@permission_classes([permissions.AllowAny]) # ai cũng gọi được (chưa đăng nhập vẫn gọi được)
@throttle_classes([LoginThrottle])          # tối đa 10 lần/phút cho mỗi địa chỉ IP, chống dò mật khẩu
def login(request):
    s = LoginSerializer(data=request.data)  # đọc JSON gửi lên
    s.is_valid(raise_exception=True)        # kiểm tra có đủ email, mật khẩu không
    user = authenticate(username=..., password=...)   # so mật khẩu với bản đã lưu
    if user is None:
        return Response({"detail": "Email hoặc mật khẩu không đúng."}, status=400)
    token, _ = Token.objects.get_or_create(user=user)  # lấy vé cũ, chưa có thì tạo vé mới
    return Response({"token": token.key})
```
Ghi chú: các dòng bắt đầu bằng `@` gọi là **decorator**. Hãy hiểu chúng là "nhãn dán" gắn thêm luật cho hàm (Bài 3 giải thích kỹ).

**Bước 4 – Máy chủ trả lời.**
```
200 OK
{"token": "9f2c4a…"}
```

**Bước 5 – App cất vé** vào `SessionStore` rồi chuyển sang màn hình chính. Từ đây, mọi request đều mang theo vé.

**Nếu sai mật khẩu?** Máy chủ trả `400` kèm `{"detail": "Email hoặc mật khẩu không đúng."}`. Hàm `toError` trong `HttpClient.kt` đọc câu này và app hiện nó lên màn hình.

---

## 1.7. HTTPS: phong bì niêm phong

HTTP thường giống **gửi bưu thiếp**: ai cầm được cũng đọc được, kể cả mật khẩu. **HTTPS** giống **phong bì niêm phong**: nội dung được mã hoá, người ở giữa (ví dụ wifi quán cà phê) không đọc được.

Muốn có HTTPS, máy chủ cần một **chứng chỉ số**, giống "con dấu" chứng minh máy chủ là thật. Dự án dùng phần mềm **Caddy** để tự xin chứng chỉ miễn phí (Bài 12).

- Bản app chính thức (release) **chỉ cho phép HTTPS**.
- Bản thử nghiệm (debug) được dùng HTTP thường, để gọi backend đang chạy trên máy tính của bạn hoặc trong mạng LAN mà không cần chứng chỉ.

---

## 1.8. REST API là gì

**API** là "cửa giao tiếp" giữa hai chương trình. **REST** là một **phong cách** thiết kế cửa đó, với các quy ước:
- Mỗi **thứ** (gọi là tài nguyên) có một địa chỉ: `/api/posts/` là các bài đăng, `/api/posts/12/` là bài số 12.
- Muốn làm gì thì chọn **method** tương ứng (`GET` lấy, `POST` tạo, `PATCH` sửa, `DELETE` xoá).
- Mỗi request tự mang đủ thông tin (kể cả vé), server không cần nhớ gì.

Hành động không thuộc 4 loại trên thì thêm một "đuôi" vào địa chỉ:
- `POST /api/posts/12/report/`: báo cáo bài 12.
- `POST /api/mod/posts/12/review/`: kiểm duyệt bài 12.
- `POST /api/matches/7/consent/`: đồng ý kết nối với cặp khớp số 7.

---

## Tự kiểm tra

1. `GET` và `POST` khác nhau thế nào?
2. Mã `401` và `403` khác nhau thế nào?
3. Token là gì? Vì sao cần nó?
4. Kể 5 bước khi bấm Đăng nhập.

<details>
<summary>Đáp án</summary>

1. `GET` chỉ lấy dữ liệu, không thay đổi gì. `POST` tạo mới hoặc thực hiện một hành động.
2. `401`: máy chủ không biết bạn là ai (chưa đăng nhập, vé hỏng). `403`: biết bạn là ai, nhưng bạn không có quyền làm việc đó.
3. Token là "vé" nhận được sau khi đăng nhập. HTTP không nhớ gì giữa các lần hỏi, nên mỗi request phải đưa vé để chứng minh mình là ai.
4. App kiểm tra email/mật khẩu → gửi `POST /api/auth/login/` → máy chủ so mật khẩu, tạo vé → trả `{"token": …}` → app cất vé, vào màn hình chính.
</details>

## Nói khi bảo vệ

> "App và máy chủ giao tiếp qua REST API, dữ liệu dạng JSON, đi trên HTTPS. Khi đăng nhập, máy chủ cấp một token. App lưu token và gửi kèm trong header Authorization ở mọi yêu cầu sau. Khi đăng xuất hoặc bị khoá tài khoản, token bị xoá ở máy chủ nên người dùng bị đăng xuất ngay trên mọi thiết bị."

⬅️ [Bài 0](00_doc_truoc.md) · ➡️ [Bài 2 – Cơ sở dữ liệu](02_co_so_du_lieu.md)
