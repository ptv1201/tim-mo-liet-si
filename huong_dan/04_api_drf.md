# Bài 4 – API với Django REST Framework (DRF)

Mục tiêu: hiểu các khái niệm *serializer*, *viewset*, *permission*, *throttle*, *pagination*, và đọc được [community/views.py](../backend/community/views.py), [community/serializers.py](../backend/community/serializers.py).

**Django REST Framework (DRF)** là thư viện chạy trên Django, chuyên để làm REST API (Bài 1). Nó cung cấp 5 "nhân viên" sau. Hãy hình dung một **phòng tiếp nhận hồ sơ**:

| Nhân viên | Trong DRF | Việc |
|---|---|---|
| Bảo vệ hỏi "anh là ai?" | **Authentication** (xác thực) | Đọc vé (token), biết người gọi là ai |
| Bảo vệ hỏi "anh được vào phòng này không?" | **Permission** (phân quyền) | Quyết định có cho làm việc này không |
| Người đếm lượt | **Throttle** (giới hạn tần suất) | Không cho một người gọi quá nhiều lần |
| Người kiểm tra, dịch hồ sơ | **Serializer** | Kiểm tra dữ liệu gửi lên; đổi dữ liệu ↔ JSON |
| Cán bộ xử lý | **View / ViewSet** | Làm việc chính: lấy, tạo, sửa, xoá |

---

## 4.1. Authentication: anh là ai?

Trong `settings.py`:
```python
"DEFAULT_AUTHENTICATION_CLASSES": [
    "rest_framework.authentication.TokenAuthentication",    # app gửi vé "Token …" trong header
    "rest_framework.authentication.SessionAuthentication",  # trang web /admin/ dùng cookie
],
```
Hai cách xác định người dùng:
- **App Android** gửi token trong header.
- **Trang quản trị web** dùng **cookie phiên** (session). Cookie là mẩu dữ liệu nhỏ mà trình duyệt tự gửi kèm sau khi đăng nhập trên web.

Kết quả của bước này: trong mọi view, `request.user` là người đang gọi. Chưa đăng nhập thì `request.user` là "khách" (`is_authenticated = False`).

---

## 4.2. Permission: anh có được làm việc này không?

Mặc định của cả dự án:
```python
"DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticatedOrReadOnly"],
```
Đọc là: **chưa đăng nhập chỉ được xem; muốn tạo, sửa, xoá phải đăng nhập.**

Dự án tự viết thêm 3 loại quyền:

**`IsOwnerOrReadOnly`** ([views.py](../backend/community/views.py)): chỉ **chủ bài** mới được sửa, xoá bài.
```python
class IsOwnerOrReadOnly(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        return request.method in permissions.SAFE_METHODS or obj.author_id == request.user.pk
```
Từng phần:
- `SAFE_METHODS` là các method "an toàn", chỉ xem: `GET`, `HEAD`, `OPTIONS`.
- Đọc cả dòng: "Cho phép nếu **chỉ xem**, **hoặc** người gọi chính là tác giả (`author_id` bằng id người gọi)".

**`IsModerator`** và **`IsAdmin`** ([roles.py](../backend/community/roles.py)): chỉ kiểm duyệt viên, hoặc chỉ quản trị viên. Bài 5 giải thích cách nhận biết vai trò.

Khi không đủ quyền, DRF tự trả `403` kèm câu thông báo, ví dụ "Chỉ kiểm duyệt viên mới thực hiện được thao tác này."

---

## 4.3. Throttle: không gọi quá nhanh

```python
"DEFAULT_THROTTLE_RATES": {"anon": "60/min", "user": "120/min", "login": "10/min"},
```
- Khách chưa đăng nhập: tối đa 60 lần/phút.
- Người đã đăng nhập: tối đa 120 lần/phút.
- **Đăng nhập: tối đa 10 lần/phút cho mỗi địa chỉ IP.** Kẻ xấu muốn đoán mật khẩu bằng cách thử hàng nghìn lần sẽ bị chặn lại.

Vượt giới hạn thì nhận mã `429`, và app hiện câu "Bạn thao tác quá nhanh…".

---

## 4.4. Serializer: người kiểm tra và phiên dịch hồ sơ

Serializer làm **hai việc**:
1. **Chiều vào** (app gửi lên): **kiểm tra dữ liệu** có hợp lệ không, rồi đổi JSON thành dữ liệu để lưu.
2. **Chiều ra** (gửi về app): đổi dữ liệu trong CSDL thành JSON, và **chọn trường nào được lộ ra**.

### Việc 1 – Kiểm tra dữ liệu (validation)
`PostSerializer.validate` trong [serializers.py](../backend/community/serializers.py):
```python
def validate(self, data):
    ...
    if not (name or body):
        raise serializers.ValidationError("Cần ít nhất họ tên liệt sĩ hoặc nội dung mô tả.")
    if kind == Post.Kind.PROVIDING:
        if not (data.get("cemetery") or ... or body):
            raise serializers.ValidationError({"cemetery": "Bài cung cấp thông tin cần tên nghĩa trang hoặc mô tả vị trí."})
    if data.get("status") == Post.Status.HIDDEN:
        raise serializers.ValidationError({"status": "Không thể tự đặt trạng thái này."})
    for f in ("birth_year", "death_year", "enlist_year"):
        y = data.get(f)
        if y and not 1880 <= y <= timezone.now().year:
            raise serializers.ValidationError({f: "Năm không hợp lệ."})
    return data
```
Bốn luật:
1. Phải có **ít nhất** họ tên **hoặc** mô tả.
2. Bài **cung cấp thông tin** phải có tên nghĩa trang hoặc mô tả vị trí.
3. Người dùng **không được tự ẩn** bài (`hidden`). Chỉ kiểm duyệt viên mới làm được.
4. Năm phải nằm trong khoảng 1880 đến năm hiện tại.

Sai luật nào thì `raise ValidationError(...)` ("ném" lỗi), DRF trả `400` kèm câu báo lỗi.

**Câu hỏi hay gặp: app đã kiểm tra rồi (Bài 11), sao máy chủ còn kiểm tra lại?** Vì app chạy trên máy người dùng, có thể bị sửa, hoặc ai đó gọi thẳng API mà không qua app. **Máy chủ không bao giờ tin tuyệt đối dữ liệu từ phía người dùng.** Kiểm tra ở app chỉ để báo lỗi nhanh, đỡ chờ mạng. Kiểm tra ở máy chủ mới là để **an toàn**.

### Việc 2 – Chọn trường được lộ ra (bảo vệ dữ liệu cá nhân)
Đây là chỗ dự án bảo vệ thông tin riêng tư. Ba ví dụ:

**(a) Thông tin tác giả**: chỉ lộ id, tên hiển thị, vai trò.
```python
class AuthorSerializer(serializers.Serializer):
    """Chỉ lộ id, tên hiển thị và vai trò; không bao giờ lộ email/số điện thoại."""
    id = serializers.IntegerField()
    display_name = ...
    role = ...
```

**(b) Liên hệ riêng tư của bài**: người dùng gửi lên được, nhưng API công khai không bao giờ trả ra.
```python
class PostSerializer(serializers.ModelSerializer):
    class Meta:
        model = Post
        exclude = ["search_text", "scam_keywords", "reviewed_by"]    # bỏ hẳn các cột nội bộ
        read_only_fields = ["author", "scam_flag", "review_status", ...]  # người dùng không tự sửa được
        extra_kwargs = {"contact_info": {"write_only": True}}          # CHỈ GHI, không bao giờ đọc ra
```
- `exclude`: các cột **không đưa vào** JSON.
- `read_only_fields`: các cột **chỉ xem**. Ví dụ người dùng gửi `"review_status": "approved"` để tự duyệt bài mình thì bị bỏ qua.
- `write_only`: cột **chỉ nhận vào**, không bao giờ trả ra.

Chỉ serializer dành cho kiểm duyệt viên (`ModPostSerializer` trong [mod_api.py](../backend/community/mod_api.py)) mới đọc được `contact_info`, email và số điện thoại tác giả. Kiểm duyệt viên cần các thông tin này để làm trung gian kết nối.

**(c) Bản ghi liệt sĩ**: bỏ số điện thoại, địa chỉ người cung cấp.
```python
class RecordSerializer(serializers.ModelSerializer):
    class Meta:
        exclude = ["search_text", "provider_phone", "provider_address", "raw", "verified_by"]
    def get_original(self, obj):     # "nội dung gốc" cũng lọc bỏ hai khoá riêng tư
        return {k: v for k, v in (obj.raw or {}).items() if k not in PRIVATE_RAW_KEYS}
```

---

## 4.5. ViewSet: cán bộ xử lý

**ViewSet** gom mọi thao tác trên một loại dữ liệu vào một lớp. `PostViewSet(viewsets.ModelViewSet)` có sẵn 5 thao tác: list (danh sách), retrieve (xem 1), create (tạo), update (sửa), destroy (xoá). Mình chỉ viết thêm những chỗ cần khác đi.

### `get_queryset`: chọn bài nào được thấy
Đây là đoạn quan trọng nhất của file [views.py](../backend/community/views.py). Đọc chậm từng dòng:
```python
def get_queryset(self):
    user = self.request.user
    qs = Post.objects.select_related("author__profile").prefetch_related("images").annotate(
        comment_count=Count("comments", filter=Q(comments__is_hidden=False))
    )
```
- `qs` là "tập kết quả", hiện đang là mọi bài.
- `select_related`, `prefetch_related`: lấy luôn thông tin tác giả và ảnh **trong cùng lần hỏi CSDL**, thay vì hỏi lại cho từng bài. Không làm vậy thì 20 bài sẽ thành 40 lần hỏi CSDL. Lỗi này có tên là "N+1 truy vấn".
- `annotate(comment_count=…)`: đếm sẵn số bình luận không bị ẩn của mỗi bài.

```python
    if not is_moderator(user):
        visible = Q(review_status=ReviewStatus.APPROVED) & ~Q(status=Post.Status.HIDDEN)
        if user.is_authenticated:
            visible |= Q(author=user)
        qs = qs.filter(visible)
```
- `Q(...)` là một **điều kiện lọc**. Ghép điều kiện bằng `&` (và), `|` (hoặc), `~` (không).
- Đọc thành lời: "Nếu người gọi **không phải** kiểm duyệt viên thì chỉ thấy bài **đã duyệt và không bị ẩn**, **hoặc** bài **do chính mình viết**."
- Nhờ vậy bài đang chờ duyệt **chỉ tác giả thấy**. Kiểm duyệt viên thấy tất cả.

```python
    qs = qs.exclude(author_id__in=_blocked_ids(user))
```
- Bỏ bài của những người mình đã **chặn**.

```python
    p = self.request.query_params
    if p.get("kind"):
        qs = qs.filter(kind=p["kind"])
    ...
    return apply_text_query(qs, p.get("q", ""), "-created_at")
```
- `query_params` là các tham số trên URL (`?kind=seeking&q=...`).
- Có tham số nào thì lọc thêm theo tham số đó. Cuối cùng tìm theo chữ (`q`) và sắp xếp bài mới nhất trước (`-created_at`, dấu `-` là giảm dần). Hàm tìm kiếm được giải thích ở Bài 6.

### `perform_create`: khi tạo bài mới
```python
def perform_create(self, serializer):
    auto = is_moderator(self.request.user) or not settings.POST_PREMODERATION
    post = serializer.save(
        author=self.request.user,
        review_status=ReviewStatus.APPROVED if auto else ReviewStatus.PENDING,
    )
    if not auto:
        notify_moderators_new_post(post)
```
- Tác giả **luôn là người đang đăng nhập**, không lấy từ dữ liệu gửi lên. Vì vậy không ai giả danh người khác được.
- Người thường đăng bài → trạng thái `pending` (chờ duyệt) và **báo cho các kiểm duyệt viên**.
- Kiểm duyệt viên tự đăng → duyệt luôn.

### `perform_update`: khi sửa bài
```python
if settings.POST_PREMODERATION and not is_moderator(self.request.user):
    serializer.save(review_status=ReviewStatus.PENDING)
```
- Người dùng **sửa** bài đã duyệt → bài **quay về chờ duyệt**. Nếu không có luật này, ai đó có thể đăng bài tử tế cho được duyệt, rồi sửa thành nội dung lừa đảo.

### `@action`: thêm đường dẫn phụ
```python
@action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
def report(self, request, pk=None):
    post = self.get_object()
    reason = (request.data.get("reason") or "").strip()
    if not reason:
        return Response({"reason": "Cần nêu lý do."}, status=400)
    Report.objects.create(reporter=request.user, post=post, reason=reason[:500])
```
- `detail=True` nghĩa là đường dẫn có id: `POST /api/posts/12/report/`.
- Báo cáo phải có lý do. Lý do bị cắt còn tối đa 500 ký tự.

---

## 4.6. Pagination: chia trang

Không ai gửi 600.000 kết quả một lần. **Phân trang** chia ra mỗi lần 20 kết quả ([pagination.py](../backend/community/pagination.py)). App xin trang 1, cuộn gần hết thì xin trang 2, và cứ thế. Cách này gọi là **cuộn vô hạn**.

Kết quả trả về có dạng:
```json
{"count": 153, "next": "…?page=2", "previous": null, "results": [ …20 bài… ]}
```

---

## 4.7. Tìm kiếm hợp nhất: ghép hai danh sách thành một

Màn hình tìm kiếm hiện **cả** bài người dùng **lẫn** bản ghi liệt sĩ. Hàm `search` trong [mod_api.py](../backend/community/mod_api.py) ghép như sau: **bài người dùng xếp trước, bản ghi xếp sau**, rồi chia trang trên danh sách ghép.

Ví dụ: có 25 bài và 1.000 bản ghi, mỗi trang 20 mục.
- Trang 1 (vị trí 0–19): 20 bài đầu.
- Trang 2 (vị trí 20–39): 5 bài còn lại (vị trí 20–24) và bản ghi số 0 đến 14.
- Trang 3 (vị trí 40–59): bản ghi số 15 đến 34.

Code tính vị trí trong danh sách bản ghi bằng cách trừ đi số bài: `r_start = max(0, start - n_posts)`.

Tham số `source` cho phép lọc: `all` (tất cả), `official` (chỉ nguồn nhà nước), `community` (chỉ nguồn cộng đồng).

---

## Tự kiểm tra

1. Authentication và Permission khác nhau thế nào?
2. Serializer làm hai việc gì?
3. `write_only` dùng để làm gì? Ví dụ trong dự án?
4. Đọc thành lời điều kiện `visible` trong `get_queryset`.
5. Vì sao sửa bài đã duyệt thì phải duyệt lại?
6. Máy chủ đã kiểm tra dữ liệu, sao app còn kiểm tra? Ngược lại thì sao?

<details>
<summary>Đáp án</summary>

1. Authentication trả lời "anh là ai". Permission trả lời "anh có được làm việc này không".
2. Kiểm tra dữ liệu gửi lên; đổi dữ liệu ↔ JSON và chọn trường nào được lộ ra.
3. Trường chỉ nhận vào, không bao giờ trả ra. Ví dụ `contact_info` (liên hệ riêng tư của người đăng).
4. Người không phải kiểm duyệt viên chỉ thấy bài đã duyệt và không bị ẩn, hoặc bài của chính mình.
5. Để không ai lợi dụng: đăng bài tử tế cho được duyệt rồi sửa thành nội dung xấu.
6. App kiểm tra để báo lỗi nhanh cho người dùng. Máy chủ kiểm tra để an toàn, vì app có thể bị sửa hoặc bị bỏ qua. Phải có cả hai.
</details>

## Nói khi bảo vệ

> "API được xây bằng Django REST Framework. Mỗi request đi qua xác thực bằng token, kiểm tra quyền, giới hạn tần suất; riêng đăng nhập giới hạn 10 lần mỗi phút để chống dò mật khẩu. Serializer vừa kiểm tra dữ liệu, vừa quyết định trường nào được trả ra: email, số điện thoại, liên hệ riêng tư không bao giờ có trong API công khai, chỉ kiểm duyệt viên mới xem được. Danh sách bài được lọc ngay ở máy chủ: bài chưa duyệt chỉ tác giả thấy, và sửa bài đã duyệt thì phải duyệt lại."

⬅️ [Bài 3](03_python_django.md) · ➡️ [Bài 5 – Nghiệp vụ](05_nghiep_vu.md)
