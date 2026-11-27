# Bài 3 – Python và Django: viết máy chủ

Mục tiêu: đọc được code Python trong `backend/`, và hiểu Django tổ chức một máy chủ như thế nào.

---

## Phần A – Python vừa đủ để đọc code

Bạn không cần viết Python giỏi. Chỉ cần **đọc hiểu**. Mỗi mục dưới đây có một ví dụ nhỏ, kèm chỗ dùng trong dự án.

### A1. Biến và kiểu dữ liệu
```python
ten = "Nguyễn Văn An"     # chữ (str)
nam_sinh = 1950           # số nguyên (int)
diem = 95.7               # số thực (float)
da_duyet = True           # đúng/sai (bool)
khong_co = None           # "không có gì" (giống null trong JSON)
```

### A2. Danh sách, từ điển, tập hợp
```python
nam = [1950, 1972]                        # list: danh sách có thứ tự, phần tử được trùng
trong_so = {"name": 35, "province": 15}   # dict: từ điển, tra theo "khoá"
trong_so["name"]                          # → 35
tinh = {"ha-noi", "ninh-binh"}            # set: tập hợp, không có phần tử trùng
```
Dự án dùng **set** nhiều nhất khi so tỉnh và đơn vị:
```python
{"ha-noi", "ninh-binh"} & {"ninh-binh"}   # & là GIAO: phần chung → {"ninh-binh"}
{"e24"} | {"f304"}                        # | là HỢP: gộp lại → {"e24", "f304"}
```
Ví dụ: `a.provinces & b.provinces` trong [scoring.py](../backend/matching/scoring.py) hỏi "hai bên có tỉnh nào chung không?".

### A3. Hàm
```python
def cong(a, b):           # def = định nghĩa hàm tên "cong", nhận a và b
    return a + b          # trả kết quả ra

cong(2, 3)                # → 5
```
Hàm có thể ghi chú kiểu dữ liệu, để người đọc dễ hiểu (gọi là *type hint*, không bắt buộc):
```python
def norm(text: str) -> str:      # nhận chữ, trả chữ
def _year_sim(a: int | None, b: int | None) -> float | None:   # "int | None" = số hoặc không có
```

### A4. Câu lệnh điều kiện và vòng lặp
```python
if nam_sinh < 1880:
    print("Năm không hợp lệ")
elif nam_sinh > 2030:
    print("Năm trong tương lai?")
else:
    print("OK")

for t in ["ha-noi", "hue"]:   # lặp qua từng phần tử
    print(t)
```
Python dùng **thụt đầu dòng** (4 dấu cách) để biết dòng nào nằm trong `if`/`for`/`def`. Không dùng dấu `{ }` như nhiều ngôn ngữ khác.

### A5. Viết gọn danh sách (list comprehension)
```python
[y for y in [1950, None, 1972] if y]   # → [1950, 1972]: lấy y với mỗi y trong danh sách, nếu y có giá trị
```

### A6. Lớp (class) và kế thừa
**Lớp** là một "khuôn" mô tả một loại đồ vật: nó có thông tin gì (thuộc tính), làm được gì (phương thức).
```python
class Post(models.Model):    # lớp Post KẾ THỪA lớp Model của Django
    title = ...
    def save(self): ...
```
**Kế thừa** nghĩa là Post nhận sẵn mọi khả năng của `models.Model` (lưu, xoá, tìm…), rồi thêm phần riêng của mình. Giống "con thừa hưởng từ cha mẹ".

`self` nghĩa là "chính đối tượng này". Trong `def save(self)`, `self.title` là tiêu đề của chính bài đang lưu.

### A7. Decorator: nhãn dán gắn thêm luật
Dòng bắt đầu bằng `@` đặt ngay trên một hàm là **decorator**. Nó "bọc" hàm bằng một lớp luật:
```python
@api_view(["POST"])                         # chỉ nhận POST
@permission_classes([permissions.AllowAny]) # ai cũng gọi được
def login(request): ...
```
Hãy đọc như sau: "Hàm `login`, **với điều kiện** chỉ nhận POST **và** ai cũng gọi được". Các decorator khác trong dự án: `@transaction.atomic` (gói thành giao dịch), `@dataclass` (lớp chỉ để chứa dữ liệu), `@action` (thêm đường dẫn phụ, Bài 4).

### A8. Xử lý lỗi: try / except
```python
try:
    got = llm_extract(text)       # thử gọi AI
except Exception:                 # nếu có BẤT KỲ lỗi nào
    got = None                    # thì coi như không có kết quả, chạy tiếp
```
Dự án dùng cách này để **AI có lỗi cũng không làm hỏng hệ thống** (Bài 8).

### A9. Gán ngay trong điều kiện: `:=`
```python
if m := _BIRTH.search(text):      # tìm "sinh năm ...", gán kết quả vào m; có thì chạy khối if
    ent["birth_year"] = int(m.group(1))
```

---

## Phần B – Django là gì

**Framework** là một "bộ khung" làm sẵn những việc ai cũng cần, để mình chỉ viết phần riêng của mình. Ví dụ: muốn xây nhà, framework là khung nhà có sẵn móng, cột, dây điện; mình chỉ việc chia phòng và trang trí.

**Django** là framework web của Python. Nó làm sẵn:
- kết nối CSDL và ORM (Bài 2);
- hệ thống đường dẫn (URL nào thì gọi hàm nào);
- tài khoản, mật khẩu, phân quyền;
- **trang quản trị** tự sinh (`/admin/`): có giao diện web để xem, sửa dữ liệu mà không phải tự làm. Dự án dùng trang này làm nơi kiểm duyệt trên web;
- bảo mật mặc định (chống CSRF, clickjacking, Bài 12).

### B1. Project và App
- **Project** là cả hệ thống. Thư mục [backend/config/](../backend/config/) chứa cấu hình chung.
- **App** là một khối chức năng trong project. Dự án có 2 app:
  - `community`: "mạng xã hội" (tài khoản, bài, bình luận, báo cáo, kiểm duyệt);
  - `matching`: "xử lý dữ liệu" (bản ghi liệt sĩ, chuẩn hoá, so khớp).

Tách làm hai cho gọn: ai sửa phần so khớp thì chỉ cần đọc thư mục `matching/`.

### B2. Các file thường gặp trong một app
| File | Vai trò |
|---|---|
| `models.py` | Các bảng (Bài 2) |
| `views.py` | Các hàm nhận request, trả response |
| `serializers.py` | Đổi dữ liệu ↔ JSON, kiểm tra dữ liệu (Bài 4) |
| `admin.py` | Cấu hình trang quản trị web |
| `migrations/` | Các "bản vẽ sửa nhà" cho CSDL |
| `management/commands/` | Các lệnh tự viết, chạy bằng `python manage.py <tên lệnh>` |
| `signals.py` | Việc tự động chạy khi một sự kiện xảy ra |

### B3. manage.py: bảng điều khiển
`backend/manage.py` là file để ra lệnh cho Django. Các lệnh dùng trong dự án:

| Lệnh | Làm gì |
|---|---|
| `python manage.py migrate` | Tạo/sửa bảng trong CSDL theo migration |
| `python manage.py runserver` | Chạy máy chủ thử trên máy |
| `python manage.py createsuperuser` | Tạo tài khoản quản trị cao nhất |
| `python manage.py test tests` | Chạy 62 bài kiểm tra tự động |
| `python manage.py seed_demo` | Tạo dữ liệu mẫu |
| `python manage.py import_lietsi_ccb <file>` | Nhập dữ liệu liệt sĩ từ file CSV (Bài 9) |
| `python manage.py run_matching` | Chạy quét so khớp bằng lệnh |

Bốn lệnh cuối do dự án tự viết, nằm trong `management/commands/`.

---

## Phần C – settings.py: bảng cài đặt

File [backend/config/settings.py](../backend/config/settings.py) chứa mọi cài đặt. Các đoạn quan trọng:

**1. Đọc bí mật từ biến môi trường**
```python
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me")
DEBUG = env_bool("DJANGO_DEBUG", True)
```
- **Biến môi trường** là các giá trị cài trên máy chủ, **nằm ngoài code**. Mật khẩu và khoá bí mật để ở đó, nên đưa code lên GitHub không bị lộ.
- `os.environ.get("TÊN", mặc_định)` nghĩa là: đọc biến TÊN; không có thì dùng giá trị mặc định.
- `SECRET_KEY` là khoá bí mật Django dùng để ký dữ liệu. Ở cuối file có dòng: nếu chạy thật (`DEBUG=False`) mà vẫn dùng khoá mặc định thì **dừng chương trình ngay**. Đây là lưới an toàn chống quên đổi khoá.

**2. Chọn CSDL**
```python
DATABASES = {"default": dj_database_url.config(default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}")}
```
Có biến `DATABASE_URL` (trên máy chủ, trỏ tới PostgreSQL) thì dùng nó. Không có thì dùng file SQLite trên máy.

**3. Danh sách app được bật**: `INSTALLED_APPS` gồm app có sẵn của Django, thư viện `rest_framework` và hai app `community`, `matching`.

**4. Cài đặt cho API** (`REST_FRAMEWORK`): xác thực bằng token, mặc định "ai cũng xem được, phải đăng nhập mới sửa được", 20 mục mỗi trang, giới hạn tần suất gọi. Bài 4 giải thích chi tiết.

**5. Cài đặt so khớp** (`MATCHING`): các ngưỡng điểm 60 / 50 / 85 (Bài 7). Đổi được qua biến môi trường mà không cần sửa code.

**6. Cài đặt DeepSeek**: khoá API của AI. Để trống thì không dùng AI (Bài 8).

**7. `POST_PREMODERATION = True`**: bật "kiểm duyệt trước". Bài mới phải được duyệt mới hiện công khai.

---

## Phần D – urls.py: từ địa chỉ tới hàm

File [backend/config/urls.py](../backend/config/urls.py) là "thực đơn": mỗi dòng nói **địa chỉ nào → hàm nào xử lý**.

```python
urlpatterns = [
    path("admin/", admin.site.urls),               # trang quản trị web
    path("api/auth/register/", views.register),    # đăng ký → hàm register trong views.py
    path("api/auth/login/", views.login),          # đăng nhập → hàm login
    path("api/search/", mod_api.search),           # tìm kiếm → hàm search trong mod_api.py
    path("api/mod/matching/", mod_api.matching_run),  # quản trị viên bấm quét so khớp
    path("api/", include(router.urls)),            # các địa chỉ do "router" tự sinh (xem dưới)
]
```

Phía trên còn có:
```python
router = DefaultRouter()
router.register("posts", views.PostViewSet, basename="post")
```
**Router** là công cụ **tự sinh nhiều địa chỉ một lúc**. Chỉ một dòng `register("posts", PostViewSet)` đã tạo ra:
- `GET /api/posts/` (danh sách), `POST /api/posts/` (tạo mới);
- `GET /api/posts/12/` (xem bài 12), `PATCH /api/posts/12/` (sửa), `DELETE /api/posts/12/` (xoá);
- và các đường dẫn phụ như `/api/posts/12/comments/`, `/api/posts/12/report/`.

---

## Phần E – Một request đi qua Django thế nào

App gửi `GET /api/posts/?kind=seeking` kèm vé (token). Bên trong máy chủ:

```
Internet
   │
   ▼
① Gunicorn: chương trình "gác cổng", nhận request từ mạng, đưa cho Django (Bài 12)
   │
   ▼
② Middleware: các "trạm kiểm soát" mà mọi request đều đi qua:
   bảo mật → phiên làm việc → chống giả mạo (CSRF) → xác định người dùng …
   │
   ▼
③ urls.py: tra "thực đơn": /api/posts/ thuộc PostViewSet, thao tác "list"
   │
   ▼
④ Xác thực: đọc vé trong header, tra ra đây là bà Lan
⑤ Phân quyền: GET là xem, ai cũng được xem → cho qua
⑥ Giới hạn tần suất: bà Lan chưa gọi quá 120 lần/phút → cho qua
   │
   ▼
⑦ View (PostViewSet): lấy dữ liệu từ CSDL, lọc bài loại "seeking"
   │
   ▼
⑧ Serializer: đổi dữ liệu thành JSON, BỎ các trường riêng tư
   │
   ▼
⑨ Response 200 + JSON → trả về app
```
Bước ④ đến ⑧ do thư viện Django REST Framework đảm nhận, học kỹ ở Bài 4.

---

## Tự kiểm tra

1. `{"a", "b"} & {"b", "c"}` cho ra gì?
2. Decorator là gì? Cho một ví dụ trong dự án.
3. Vì sao khoá bí mật để trong biến môi trường, không viết thẳng vào code?
4. Router giúp gì?
5. Kể các trạm mà một request đi qua trong Django.

<details>
<summary>Đáp án</summary>

1. `{"b"}`: phần chung của hai tập.
2. Dòng `@…` đặt trên một hàm, gắn thêm luật cho hàm đó. Ví dụ `@api_view(["POST"])` chỉ cho gọi bằng POST; `@transaction.atomic` gói thành giao dịch.
3. Để đưa code lên GitHub không lộ bí mật, và mỗi máy (thử nghiệm, máy chủ thật) có giá trị riêng.
4. Tự sinh nhiều đường dẫn (danh sách, xem, tạo, sửa, xoá) từ một dòng đăng ký.
5. Gunicorn → middleware → urls.py → xác thực → phân quyền → giới hạn tần suất → view → serializer → response.
</details>

## Nói khi bảo vệ

> "Backend viết bằng Django, chia làm hai app: community cho phần cộng đồng và kiểm duyệt, matching cho phần xử lý và so khớp dữ liệu. Cấu hình nhạy cảm như khoá bí mật, mật khẩu CSDL, khoá API đều đọc từ biến môi trường. Nếu chạy production mà quên đặt khoá bí mật thì hệ thống từ chối khởi động. Em chọn Django vì có sẵn ORM, xác thực và trang quản trị, nên tiết kiệm được công làm giao diện kiểm duyệt trên web."

⬅️ [Bài 2](02_co_so_du_lieu.md) · ➡️ [Bài 4 – API với Django REST Framework](04_api_drf.md)
