# Hướng dẫn đọc hiểu dự án "Tìm mộ liệt sĩ" để bảo vệ đồ án

Tài liệu viết cho người **chưa biết gì** về các công nghệ trong dự án. Mỗi phần đi theo thứ tự:
**lý thuyết nền → dự án áp dụng ra sao → mở file nào để xem → hội đồng có thể hỏi gì**.

Gợi ý cách học: đọc tài liệu này một lượt, sau đó mở từng file được nhắc tới (bấm vào link) và đọc song song. Ở mỗi phần, tự nói lại bằng lời của mình trong 1–2 phút. Nói trôi chảy được là đủ để bảo vệ.

---

## Mục lục

0. [Lộ trình đọc code (thứ tự file)](#0-lộ-trình-đọc-code)
1. [Bức tranh tổng thể](#1-bức-tranh-tổng-thể)
2. [Kiến thức nền: web, HTTP, REST, JSON, CSDL](#2-kiến-thức-nền)
3. [Backend: Python, Django, Django REST Framework](#3-backend-python--django--django-rest-framework)
4. [Mô hình dữ liệu (các bảng)](#4-mô-hình-dữ-liệu)
5. [Nghiệp vụ, vai trò và phân quyền](#5-nghiệp-vụ-vai-trò-và-phân-quyền)
6. [Lõi xử lý dữ liệu: chuẩn hoá, trích xuất, so khớp](#6-lõi-xử-lý-dữ-liệu)
7. [Tìm kiếm](#7-tìm-kiếm)
8. [Dùng LLM (DeepSeek) có kiểm soát](#8-dùng-llm-deepseek)
9. [Nhập dữ liệu tăng dần và chạy quét nền](#9-nhập-dữ-liệu-tăng-dần-và-chạy-quét-nền)
10. [App Android: Kotlin, Jetpack Compose, Clean Architecture, MVVM/MVI](#10-app-android)
11. [Thu thập dữ liệu (crawler, Selenium)](#11-thu-thập-dữ-liệu-crawler)
12. [Bảo mật và dữ liệu cá nhân](#12-bảo-mật-và-dữ-liệu-cá-nhân)
13. [Triển khai: Docker, PostgreSQL, Gunicorn, Caddy](#13-triển-khai)
14. [Kiểm thử](#14-kiểm-thử)
15. [Bộ câu hỏi hội đồng hay hỏi và gợi ý trả lời](#15-câu-hỏi-hội-đồng-hay-hỏi)
16. [Những chỗ đã sửa cho khớp code](#16-những-chỗ-đã-sửa-cho-khớp-code)
17. [Bảng thuật ngữ](#17-bảng-thuật-ngữ)

---

## 0. Lộ trình đọc code

Dự án có khoảng 12.700 dòng, chia ba khối: `backend/` (Python/Django), `android/` (Kotlin), `crawler/` (Python/Selenium). Không cần đọc hết từng dòng. Nên đọc theo thứ tự sau, mỗi bước khoảng 30–60 phút:

| Bước | Đọc | Mục đích |
|---|---|---|
| 1 | [README.md](README.md), [QUY_TRINH_DU_LIEU.md](QUY_TRINH_DU_LIEU.md) | Hiểu bài toán, luồng dữ liệu |
| 2 | [backend/config/settings.py](backend/config/settings.py), [backend/config/urls.py](backend/config/urls.py) | Cấu hình và "bản đồ" mọi đường dẫn API |
| 3 | [backend/community/models.py](backend/community/models.py), [backend/matching/models.py](backend/matching/models.py) | Các bảng dữ liệu |
| 4 | [backend/community/views.py](backend/community/views.py), [backend/community/serializers.py](backend/community/serializers.py), [backend/community/roles.py](backend/community/roles.py) | API người dùng, phân quyền |
| 5 | [backend/community/mod_api.py](backend/community/mod_api.py), [backend/matching/services.py](backend/matching/services.py) | API kiểm duyệt, quy trình duyệt cặp khớp |
| 6 | [backend/matching/normalize.py](backend/matching/normalize.py), [backend/matching/places.py](backend/matching/places.py) | Chuẩn hoá tiếng Việt, địa danh |
| 7 | [backend/matching/extract.py](backend/matching/extract.py), [backend/matching/llm.py](backend/matching/llm.py) | Trích xuất thông tin từ văn bản |
| 8 | [backend/matching/scoring.py](backend/matching/scoring.py), [backend/matching/pipeline.py](backend/matching/pipeline.py) | **Trái tim của đồ án**: so khớp |
| 9 | [backend/matching/importing.py](backend/matching/importing.py), [backend/matching/runner.py](backend/matching/runner.py) | Nhập tăng dần, chạy quét nền |
| 10 | [android/.../di/AppContainer.kt](android/app/src/main/java/vn/timmolietsi/app/di/AppContainer.kt) rồi lần lượt `domain/` → `data/` → `presentation/` | Kiến trúc app |
| 11 | `backend/tests/`, `android/app/src/test/` | Kiểm thử |
| 12 | [docker-compose.yml](docker-compose.yml), [deploy/Caddyfile](deploy/Caddyfile), [backend/Dockerfile](backend/Dockerfile) | Triển khai |

---

## 1. Bức tranh tổng thể

### 1.1. Bài toán
Thân nhân liệt sĩ khó tìm mộ vì: dữ liệu rải rác nhiều nơi; tên viết khác nhau (có dấu/không dấu, "Đ/c", "Liệt sĩ:"); **tên tỉnh đã đổi** (Hà Nam Ninh, Nghệ Tĩnh, sáp nhập tỉnh năm 2025); thông tin nằm trong lời kể tự do. Hệ thống **kết nối người tìm mộ với người có thông tin**, tự gợi ý các cặp "có thể là cùng một liệt sĩ", và để **người kiểm duyệt quyết định** cuối cùng.

### 1.2. Kiến trúc client – server

```
 ┌────────────────────┐   HTTPS + JSON (REST API)   ┌───────────────────────────┐     ┌──────────────┐
 │  App Android       │ ──────────────────────────► │  Backend Django + DRF     │ ──► │ CSDL         │
 │  (Kotlin, Compose) │ ◄────────────────────────── │  - API cho app            │     │ SQLite (máy) │
 │  chỉ lưu token     │                             │  - Trang quản trị /admin/ │     │ PostgreSQL   │
 └────────────────────┘                             │  - Bộ so khớp (matching)  │     │ (máy chủ)    │
                                                    └───────────┬───────────────┘     └──────────────┘
   Crawler (Selenium) ─► file CSV/Excel ─► lệnh import ─────────┘   (tuỳ chọn) ─► DeepSeek API
```

- **Client** (máy khách) là app Android: chỉ hiển thị và gửi yêu cầu. Nó không giữ bản sao dữ liệu, chỉ lưu token đăng nhập và địa chỉ máy chủ.
- **Server** (máy chủ) là backend Django. Mọi luật nghiệp vụ quan trọng, như phân quyền, kiểm duyệt và so khớp, đều chạy ở đây.
- **CSDL** lưu mọi thứ: tài khoản, bài đăng, khoảng 600.000 bản ghi mộ và các cặp khớp.

**Vì sao tách như vậy?** Dữ liệu chỉ có một nguồn duy nhất (máy chủ), nên mọi điện thoại thấy cùng một dữ liệu. Luật bảo mật đặt ở máy chủ nên không ai sửa app để vượt qua được. Sau này có thể làm thêm web hoặc iOS dùng chung API.

### 1.3. Hai app Django trong backend
- `community`: phần "mạng xã hội", gồm tài khoản, bài đăng, bình luận, báo cáo, thông báo, kiểm duyệt.
- `matching`: phần "xử lý dữ liệu", gồm bản ghi liệt sĩ, chuẩn hoá, trích xuất, so khớp, hồ sơ (case) và nhật ký.

---

## 2. Kiến thức nền

### 2.1. HTTP
HTTP là giao thức để client và server nói chuyện. Mỗi lần nói chuyện gồm một **request** (yêu cầu) và một **response** (phản hồi).

- **Phương thức (method)**: `GET` để lấy dữ liệu, `POST` để tạo mới hoặc thực hiện hành động, `PATCH`/`PUT` để sửa, `DELETE` để xoá.
- **Đường dẫn (URL)**: ví dụ `https://timmolietsi.vn/api/posts/12/`.
- **Header**: thông tin kèm theo. Ví dụ `Authorization: Token abc123` cho server biết ai đang gọi.
- **Body**: dữ liệu gửi kèm, ở dự án này là JSON.
- **Mã trạng thái (status code)**: `200` thành công, `201` đã tạo, `202` đã nhận và đang xử lý nền, `204` thành công nhưng không có nội dung, `400` dữ liệu sai, `401` chưa đăng nhập, `403` không đủ quyền, `404` không tìm thấy, `409` xung đột (ví dụ đang có lượt quét khác chạy), `429` gọi quá nhiều, `500` lỗi máy chủ.

Trong app, [HttpClient.kt](android/app/src/main/java/vn/timmolietsi/app/data/remote/HttpClient.kt) đổi từng mã lỗi thành thông báo tiếng Việt (hàm `toError`).

### 2.2. HTTPS
HTTPS là HTTP được mã hoá bằng TLS, nên người ở giữa không đọc trộm được mật khẩu hay token. Muốn chạy HTTPS cần **chứng chỉ số**. Dự án dùng Caddy để tự xin chứng chỉ miễn phí từ Let's Encrypt (xem phần 13). Bản release của app chỉ cho gọi HTTPS. Bản debug được gọi HTTP tới `127.0.0.1` để chạy thử ([network_security_config.xml](android/app/src/debug/res/xml/network_security_config.xml)).

### 2.3. REST API
**API** (Application Programming Interface) là "cửa giao tiếp" để chương trình này gọi chương trình kia. **REST** là phong cách thiết kế API:
- Mỗi **tài nguyên** có một URL: `/api/posts/` là danh sách bài, `/api/posts/5/` là bài số 5.
- Hành động thể hiện bằng phương thức HTTP: `GET /api/posts/` lấy danh sách, `POST /api/posts/` tạo bài, `PATCH /api/posts/5/` sửa bài 5.
- **Không trạng thái (stateless)**: mỗi request tự mang đủ thông tin, gồm cả token, nên server không cần nhớ phiên làm việc.
- Hành động không gói gọn trong CRUD thì dùng "action" con: `POST /api/mod/posts/5/review/` để duyệt bài, `POST /api/matches/7/consent/` để đồng ý kết nối.

Danh sách đầy đủ API nằm ở [urls.py](backend/config/urls.py) và phần docstring đầu file [mod_api.py](backend/community/mod_api.py).

### 2.4. JSON
JSON là định dạng văn bản để trao đổi dữ liệu, ví dụ `{"email": "a@x.vn", "password": "..."}`. Server đổi đối tượng Python sang JSON (gọi là *serialize*). App đổi JSON sang đối tượng Kotlin, phần này nằm trong [Mappers.kt](android/app/src/main/java/vn/timmolietsi/app/data/remote/Mappers.kt).

### 2.5. Cơ sở dữ liệu quan hệ (CSDL), SQL, chỉ mục
- **Bảng (table)** gồm các **dòng (row/record)** và **cột (column/field)**.
- **Khoá chính (primary key, `id`)** định danh duy nhất mỗi dòng.
- **Khoá ngoại (foreign key)** trỏ sang dòng ở bảng khác. Ví dụ `Post.author` trỏ tới `User`.
- Các kiểu quan hệ:
  - **1–1**: `Profile`↔`User`, `MatchItem`↔`Post`.
  - **1–nhiều**: một `User` có nhiều `Post`.
  - **nhiều–nhiều**: `User`↔`Group`, dùng cho vai trò kiểm duyệt.
- **SQL** là ngôn ngữ truy vấn, ví dụ `SELECT * FROM post WHERE review_status='approved'`.
- **Chỉ mục (index)** giống mục lục của cuốn sách: giúp tìm nhanh mà không phải đọc hết bảng. Dự án đặt index trên `full_name`, `norm_name`, `given_name`, `birth_year`, `dirty`… Nhờ đó tìm trong 600.000 dòng chỉ mất khoảng 0,2 giây.
- **Transaction** (giao dịch): một nhóm thao tác hoặc thành công hết, hoặc huỷ hết. Ví dụ `@transaction.atomic` trong [services.py](backend/matching/services.py) đảm bảo việc duyệt cặp và gộp hồ sơ không bị dừng giữa chừng.
- **Ràng buộc (constraint)**: `unique_together = ("source", "source_ref")` không cho nhập trùng một bản ghi nguồn. `CheckConstraint(item_a < item_b)` đảm bảo mỗi cặp chỉ lưu một lần.
- **SQLite** là CSDL nằm gọn trong một file, dùng để chạy thử trên máy. **PostgreSQL** là CSDL máy chủ mạnh, chạy được nhiều người dùng cùng lúc, có tiện ích `pg_trgm` để tìm gần đúng.

### 2.6. ORM
**ORM** (Object-Relational Mapping) cho phép viết Python thay cho SQL. Ví dụ `Post.objects.filter(kind="seeking")` được Django dịch thành câu SQL tương ứng. Ưu điểm: code dễ đọc; đổi SQLite sang PostgreSQL không phải sửa code; chống được tấn công **SQL injection** vì tham số luôn được "escape".

---

## 3. Backend: Python · Django · Django REST Framework

### 3.1. Python tối thiểu cần biết để đọc code
| Cú pháp | Ý nghĩa | Ví dụ trong dự án |
|---|---|---|
| `def f(x): ...` | hàm | `norm(text)` |
| `class A(B):` | lớp A kế thừa B | `class Post(models.Model)` |
| `@decorator` | "bọc" thêm hành vi cho hàm | `@api_view(["POST"])`, `@transaction.atomic` |
| `dict`, `list`, `set` | từ điển, danh sách, tập hợp | `WEIGHTS = {"name": 35, ...}` |
| `a & b`, `a \| b` trên set | giao, hợp | `a.provinces & b.provinces` |
| `x if cond else y` | biểu thức điều kiện | |
| `[f(x) for x in xs]` | list comprehension | |
| `@dataclass` | lớp chứa dữ liệu, tự sinh hàm khởi tạo | `Profile` trong scoring.py |
| `re` | biểu thức chính quy (regex) | nhận dạng năm, đơn vị, số điện thoại |
| `str \| None` | gợi ý kiểu (type hint), "chuỗi hoặc rỗng" | |
| `:=` | gán trong biểu thức | `if m := _BIRTH.search(text):` |

### 3.2. Django là gì
**Django** là framework web của Python, đi kèm sẵn: ORM, hệ thống URL, xác thực người dùng, trang quản trị, migration…

Các khái niệm cần nắm:

| Khái niệm | Giải thích | Ở đâu |
|---|---|---|
| **Project** | Cấu hình chung cho toàn hệ thống | `backend/config/` |
| **App** | Một khối chức năng | `community/`, `matching/` |
| **settings.py** | Toàn bộ cấu hình: CSDL, app cài đặt, bảo mật, ngưỡng so khớp | [settings.py](backend/config/settings.py) |
| **urls.py** | Bảng định tuyến: URL nào gọi hàm nào | [urls.py](backend/config/urls.py) |
| **Model** | Lớp Python ánh xạ thành một bảng CSDL | `models.py` |
| **Migration** | File mô tả thay đổi cấu trúc bảng; `migrate` áp dụng vào CSDL | `migrations/0001_…py` |
| **View** | Hàm/lớp nhận request, trả response | `views.py`, `mod_api.py` |
| **Admin** | Trang quản trị web tự sinh từ model | `admin.py`, `/admin/` |
| **Management command** | Lệnh chạy bằng `python manage.py <tên>` | `management/commands/` (import_*, run_matching, seed_demo) |
| **Signal** | "Sự kiện": khi một việc xảy ra thì tự chạy hàm khác | [signals.py](backend/matching/signals.py): xoá bài thì xoá kết quả trích xuất |
| **Middleware** | Lớp xử lý mọi request trước/sau view (bảo mật, phiên, CSRF) | `MIDDLEWARE` trong settings |
| **Template** | File HTML có chỗ điền dữ liệu | `templates/admin/matching/review.html` |

**Mô hình MTV** (Model – Template – View) là cách Django tổ chức code, tương tự MVC. Trong dự án, phần lớn view trả JSON cho app nên gần như không dùng Template. Template chỉ dùng cho trang duyệt cặp khớp trên web.

**Cấu hình qua biến môi trường**: `settings.py` đọc `os.environ` (như `DJANGO_SECRET_KEY`, `DATABASE_URL`, `DEEPSEEK_API_KEY`), nên mật khẩu không nằm trong code. Không có `DATABASE_URL` thì Django tự dùng SQLite (thư viện `dj_database_url`). Khi `DEBUG=False` mà vẫn dùng khoá mặc định thì chương trình dừng lại ngay, tránh chạy production với khoá yếu.

### 3.3. Model: ví dụ đọc một model
Trong [community/models.py](backend/community/models.py):
```python
class Post(models.Model):
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="posts")
    kind = models.CharField("loại bài", max_length=12, choices=Kind.choices)
    review_status = models.CharField(..., default=ReviewStatus.PENDING, db_index=True)
    birth_year = models.PositiveSmallIntegerField(null=True, blank=True)
```
- `ForeignKey(..., on_delete=CASCADE)`: xoá User thì xoá luôn bài của họ. Đây chính là cách hiện thực "quyền xoá dữ liệu" theo Nghị định 13/2023.
- `choices=`: chỉ nhận các giá trị đã liệt kê (`TextChoices`).
- `null=True`: cột trong CSDL được rỗng. `blank=True`: form được để trống.
- `db_index=True`: tạo chỉ mục.
- `auto_now_add` / `auto_now`: tự ghi thời điểm tạo / lần sửa gần nhất.
- Hàm `save()` được **ghi đè**: trước khi lưu, nó tự tính `search_text` (văn bản không dấu để tìm kiếm) và tự gắn cờ lừa đảo `scam_flag`.

### 3.4. Django REST Framework (DRF)
DRF là thư viện xây REST API trên Django. Các khái niệm chính:

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| **Serializer** | Đổi model ↔ JSON, đồng thời **kiểm tra dữ liệu** (validate) | `PostSerializer.validate()`: phải có tên hoặc mô tả; năm trong 1880–nay |
| **ViewSet** | Gom các thao tác list/retrieve/create/update/destroy của một tài nguyên | `PostViewSet(ModelViewSet)` |
| **Router** | Tự sinh URL cho ViewSet | `router.register("posts", PostViewSet)` |
| **@action** | Thêm URL con cho ViewSet | `@action(detail=True) def report(...)` → `/posts/{id}/report/` |
| **Permission** | Ai được gọi | `IsAuthenticatedOrReadOnly`, `IsOwnerOrReadOnly`, `IsModerator`, `IsAdmin` |
| **Authentication** | Xác định người gọi là ai | `TokenAuthentication` (app), `SessionAuthentication` (web admin) |
| **Throttling** | Giới hạn số lần gọi | khách 60/phút, người dùng 120/phút, đăng nhập 10/phút/IP (chống dò mật khẩu) |
| **Pagination** | Chia trang | 20 mục/trang, [pagination.py](backend/community/pagination.py) |

**Các kiểu serializer đáng chú ý:**
- `AuthorSerializer` chỉ trả `id`, tên hiển thị, vai trò. **Không bao giờ** trả email hay số điện thoại.
- `contact_info` để `write_only`: người dùng gửi lên được, nhưng API công khai không trả về. Chỉ `ModPostSerializer` (dành cho kiểm duyệt viên) mới đọc được.
- `RecordSerializer` loại `provider_phone`, `provider_address`, và lọc bỏ hai khoá này khỏi nội dung gốc (`PRIVATE_RAW_KEYS`).

### 3.5. Đi theo một request từ đầu đến cuối
Ví dụ: app gửi `GET /api/posts/?kind=seeking&q=nguyen van an` kèm header `Authorization: Token xyz`.

1. **Gunicorn** (máy chủ ứng dụng) nhận request và chuyển cho Django.
2. **Middleware** chạy lần lượt: bảo mật, phiên, CSRF, xác thực…
3. **urls.py**: `router` thấy `posts/` thì gọi `PostViewSet.list`.
4. **Authentication**: `TokenAuthentication` tìm token `xyz` trong bảng `authtoken_token` và biết người gọi là ai.
5. **Permission**: `IsAuthenticatedOrReadOnly` cho phép, vì `GET` là thao tác chỉ đọc.
6. **Throttle**: kiểm tra người này chưa vượt 120 lần/phút.
7. **`get_queryset()`**:
   - Nếu không phải kiểm duyệt viên thì chỉ lấy bài đã duyệt, không bị ẩn, cộng thêm bài của chính mình.
   - Loại bài của người mình đã chặn.
   - Lọc theo `kind`.
   - `apply_text_query` tìm từ khoá trên `search_text`.
8. **Pagination** cắt lấy 20 kết quả.
9. **Serializer** đổi sang JSON (bỏ trường riêng tư). Hàm `list` thêm câu cảnh báo lừa đảo `warning`.
10. Response `200` kèm JSON được trả về app.

Hiểu luồng này là trả lời được phần lớn câu hỏi kiểu "API của em hoạt động thế nào?".

---

## 4. Mô hình dữ liệu

### 4.1. Sơ đồ quan hệ (rút gọn)
```
User (Django) ─1:1─ Profile (tên hiển thị, SĐT riêng tư, vai trò, đồng ý điều khoản lúc)
   │ 1:n
   ├── Post (bài tìm mộ / cung cấp) ─1:n─ PostImage
   │      │ 1:n                    └─1:n─ Comment (có parent → trả lời lồng nhau)
   │      └── Report (báo cáo vi phạm, trỏ tới Post hoặc Comment)
   ├── Notification
   └── Block (blocker → blocked)

MartyrRecord (bản ghi nguồn: CSV/Excel, ~600k dòng, kèm nguồn gốc dữ kiện, raw, row_hash)

MatchItem (khoá so khớp đã chuẩn hoá) ─1:1─ Post  HOẶC  ─1:1─ MartyrRecord
   │  n:1 → Case (hồ sơ một liệt sĩ) ─1:n─ CaseMember
   └── MatchPair (item_a, item_b, score, score_breakdown, status, consent_a/b…)

Extraction (kết quả trích xuất của 1 bài/bình luận, khoá bằng content_hash + version)
AuditLog (ai – làm gì – lúc nào)        JobState (khoá–giá trị JSON: mốc quét, cấu hình app, thống kê LLM)
```

### 4.2. Ý nghĩa các bảng quan trọng
- **Post**: hai loại `seeking` (thân nhân tìm mộ) và `providing` (người cung cấp thông tin mộ). Có hai "trạng thái" khác nhau, đừng nhầm:
  - `review_status`: `pending` / `approved` / `rejected`, là **trạng thái kiểm duyệt**.
  - `status`: `active` / `resolved` / `hidden`, là **trạng thái bài**.
  - Bài công khai khi `approved` và không `hidden` (thuộc tính `is_public`).
- **MartyrRecord**: bản ghi lấy từ nguồn bên ngoài. Ngoài thông tin liệt sĩ, bảng lưu **nguồn gốc dữ kiện** (provenance): `source`, `source_ref`, `source_url`, `source_kind` (official/community), người cung cấp, `raw` (nội dung gốc dạng JSON), `row_hash`, `verification` (chưa/đã xác minh/tranh chấp).
- **MatchItem**: bản "rút gọn đã chuẩn hoá" của một bài hoặc một bản ghi, chỉ chứa những gì cần để so khớp. `version` là mã băm các khoá, `dirty` = cần quét lại, `active` = có tham gia so khớp hay không.
- **MatchPair**: một cặp có thể là cùng một người. Trạng thái: `auto_low` (điểm thấp) → `pending` (chờ duyệt) → `approved` → `notified` (đã báo); hoặc `rejected`.
- **Case**: gom nhiều bài/bản ghi được xác nhận là cùng một liệt sĩ.
- **AuditLog**: nhật ký mọi thao tác kiểm duyệt, phục vụ truy vết trách nhiệm.
- **JobState**: bảng khoá–giá trị đa năng: mốc thời gian quét (`extract`, `records`), trạng thái quét thủ công, nhịp tim, cấu hình app (`app_config`), thống kê chi phí LLM (`llm_usage`).

**Vì sao tách MatchItem khỏi Post/MartyrRecord?** Post và MartyrRecord có cấu trúc khác nhau. MatchItem đưa cả hai về **một định dạng chung**, nên bộ chấm điểm chỉ cần viết một lần. Ngoài ra MatchItem có index riêng cho các khoá tìm ứng viên.

---

## 5. Nghiệp vụ, vai trò và phân quyền

### 5.1. Hai loại "vai trò" (dễ nhầm, hội đồng hay hỏi)
1. **Vai trò người cung cấp** (`ProviderRole`): thân nhân, cựu chiến binh, nhân chứng, người quản lý nghĩa trang, tình nguyện viên. Đây chỉ là **thông tin** để người đọc biết nguồn tin đến từ ai, không cấp quyền gì.
2. **Vai trò hệ thống** ([roles.py](backend/community/roles.py)): `user` / `moderator` / `admin`. Đây mới là **quyền**. Hiện thực bằng **Group** của Django: nhóm "Kiểm duyệt viên", nhóm "Quản trị viên", hoặc `is_superuser`.

Đây là mô hình **RBAC** (Role-Based Access Control, phân quyền theo vai trò). Mỗi API khai báo `permission_classes = [IsModerator]` hoặc `[IsAdmin]`.

### 5.2. Luồng một bài đăng
```
Người dùng gửi bài ─► review_status = pending (chỉ tác giả thấy) ─► báo cho kiểm duyệt viên
       │                                                             │
       │                                         duyệt ◄─────────────┤──────► từ chối (BẮT BUỘC ghi lý do)
       ▼                                           │                          → báo tác giả lý do để sửa
  Sửa bài đã duyệt → quay về pending              ▼
                                  bài công khai + vào kho so khớp (MatchItem.active)
                                                   │
                       Admin bấm "Quét so khớp" ─► hệ thống tạo MatchPair (điểm ≥ 60 → pending)
                                                   │
          Kiểm duyệt viên xem so sánh từng trường ─► Duyệt (gộp vào Case) ─► Gửi thông báo cho hai bên
                                                   │
                      Hai bên bấm "Đồng ý kết nối" (consent) ─► báo admin ─► admin chuyển liên hệ
                                                                            (contact_shared_at)
```
Các điểm cần nhấn mạnh khi trình bày:
- **Kiểm duyệt trước** (pre-moderation): bài chưa duyệt không xuất hiện công khai và không được đưa vào so khớp (`item.active` chỉ đúng khi bài `approved`).
- **Máy gợi ý, người quyết định** (human-in-the-loop): không cặp nào tự thông báo cho thân nhân.
- **Liên hệ chỉ chuyển khi cả hai bên đồng ý**, và đi qua người trung gian.
- Thông báo luôn ghi rõ "GỢI Ý, CHƯA XÁC MINH… không chuyển tiền".
- Mỗi cặp **không bao giờ gửi thông báo hai lần**: `send_notification` báo lỗi nếu cặp đã ở trạng thái `notified`.

### 5.3. Máy trạng thái (state machine) của MatchPair
Xem [services.py](backend/matching/services.py):
- `approve` chỉ áp dụng cho cặp `pending` / `auto_low` / `rejected`; sau đó gộp vào Case.
- `send_notification` chỉ chạy khi cặp đang `approved`, rồi chuyển sang `notified`.
- `reject` không áp dụng được cho cặp đã `notified`.
- `give_consent` chỉ chạy khi cặp đã `notified`.
- `mark_contact_shared` chỉ chạy khi đã đủ sự đồng ý của các bên.

Gọi sai trình tự thì hàm ném `ModerationError`, API trả lỗi `400`.

### 5.4. Chống lừa đảo, báo cáo, chặn
- `scam_hits()` dò các từ khoá như "chuyển khoản", "đặt cọc", "phí tìm", "ngoại cảm", "momo"… sau khi đã bỏ dấu. Có từ khoá thì bài/bình luận bị gắn cờ, hiện cảnh báo, và kiểm duyệt viên lọc được những bài này.
- Người dùng **báo cáo** bài hoặc bình luận (`Report`). Kiểm duyệt viên chọn `hide` (ẩn) hoặc `dismiss` (bỏ qua).
- **Chặn** (`Block`): không thấy bài của người bị chặn, họ không bình luận được bài mình, và không nhận thông báo do họ gây ra.
- Admin **khoá tài khoản**: đặt `is_active=False` và **xoá token**, nên người đó bị đăng xuất ngay trên mọi thiết bị.

---

## 6. Lõi xử lý dữ liệu

Đây là phần **có giá trị học thuật nhất**, nên dành nhiều thời gian. Về lý thuyết, bài toán này gọi là **Record Linkage / Entity Resolution** (liên kết bản ghi / nhận diện thực thể): xác định hai bản ghi khác nhau có cùng mô tả **một người thật** hay không, khi dữ liệu có lỗi, thiếu, viết khác nhau.

Quy trình chuẩn của Entity Resolution gồm 4 bước, và dự án làm đúng 4 bước này:

| Bước lý thuyết | Trong dự án |
|---|---|
| 1. **Chuẩn hoá** (data cleaning/standardization) | `normalize.py`, `places.py` |
| 2. **Blocking / tìm ứng viên** (candidate generation) | `pipeline.find_candidates` |
| 3. **So sánh và chấm điểm** (pairwise comparison/scoring) | `scoring.score` |
| 4. **Phân loại + xem xét thủ công** (classification + clerical review) | ngưỡng 60/85, hàng chờ kiểm duyệt |

### 6.1. Chuẩn hoá tiếng Việt ([normalize.py](backend/matching/normalize.py))

**Lý thuyết Unicode.** Chữ "ễ" có thể lưu dưới dạng *một* ký tự (dạng NFC) hoặc *ba* ký tự "e" + dấu mũ + dấu ngã (dạng **NFD**, dạng phân rã). Hàm `strip_accents`:
1. Đổi `đ`→`d` trước, vì "đ" là chữ riêng, không phân rã được.
2. `unicodedata.normalize("NFD", text)` tách chữ cái khỏi dấu.
3. Bỏ mọi ký tự thuộc nhóm `Mn` (Mark, nonspacing), tức là các dấu.

Kết quả: "Nguyễn Văn Hoạt" → "Nguyen Van Hoat".

`norm()` = bỏ dấu + chữ thường + thay ký tự đặc biệt bằng khoảng trắng + gộp khoảng trắng. Vì vậy người dùng **gõ không dấu vẫn tìm được**.

Các hàm khác:
- `norm_name`: bỏ tiền tố "liệt sĩ", "đ/c", "đồng chí", "ông", "bác"…
- `given_name`: lấy **tên** (chữ cuối). Tên người Việt có cấu trúc HỌ + ĐỆM + TÊN, trong đó tên là phần phân biệt mạnh nhất.
- `unit_codes`: "Trung đoàn 24" / "E24" / "e 24" đều thành `e24`; "Sư đoàn 304" / "F304" thành `f304`. Hàm dùng **regex** với `\b` (ranh giới từ) và nhóm bắt `(\d+[a-z]?)`.
- `years_in`: chỉ nhận năm 4 chữ số trong khoảng 1880–2029.
- `redact_pii`: che số điện thoại, email, số tài khoản, địa chỉ trước khi gửi ra ngoài.

**Regex (biểu thức chính quy)**: một ngôn ngữ nhỏ để mô tả mẫu chuỗi. Ví dụ số điện thoại `(?:\+?84|0)(?:[\s.\-]?\d){8,10}` nghĩa là "bắt đầu bằng +84, 84 hoặc 0, sau đó 8–10 chữ số, giữa các chữ số có thể có dấu cách, chấm hoặc gạch".

### 6.2. Chuẩn hoá địa danh ([places.py](backend/matching/places.py))
Đây là điểm đặc thù, nên nói rõ khi bảo vệ:
- Có 34 mã tỉnh **sau sáp nhập 2025** (`PROVINCES`).
- Bảng `_OLD` / `PROVINCE_ALIASES` ánh xạ **63 tỉnh cũ** và **tên lịch sử** (Hà Nam Ninh, Hà Bắc, Nghệ Tĩnh, Bình Trị Thiên…) sang một hoặc nhiều tỉnh mới. Ví dụ "Hà Nam Ninh" → {Hà Nam, Nam Định, Ninh Bình} → các mã tỉnh mới tương ứng.
- `province_keys(text)` ưu tiên **khớp chuỗi dài trước**, để "ha nam ninh" không bị hiểu nhầm là "ha nam".
- `old_province_keys`: tập tỉnh **cũ**. Dùng để phân biệt hai nơi nay đã chung một tỉnh mới. Ví dụ Thái Bình và Hưng Yên từ 2025 đều thuộc Hưng Yên, nhưng trước đó là hai tỉnh khác nhau. Trong `_province_sim`, nếu cùng tỉnh mới mà khác tỉnh cũ thì điểm tỉnh chỉ được 0,3 thay vì 1,0. README gọi nguyên tắc này là "so tỉnh cũ trước, tỉnh mới sau".

### 6.3. Trích xuất thông tin từ văn bản ([extract.py](backend/matching/extract.py))
Bài đăng có **ô form** (đã có cấu trúc) và **mô tả tự do** (chưa có cấu trúc). Trích xuất là đọc mô tả tự do để rút ra tên, năm, quê, đơn vị, nghĩa trang. Bài toán này gọi là **Information Extraction / Named Entity Recognition (NER)**.

Thiết kế **hai tầng**:
1. **Tầng luật** (miễn phí, luôn chạy): regex tìm "Liệt sĩ Nguyễn Văn A", "sinh năm 1950", "hy sinh 1972", "quê …", "nghĩa trang …".
   - `plausible_name` kiểm tra cụm bắt được có giống tên người không: 2–5 chữ, viết hoa đầu, **bắt đầu bằng họ Việt phổ biến**, không chứa "nghĩa trang", "sư đoàn", "tỉnh"…
   - Regex quê quán có "lookahead" `(?=…hy sinh|nhập ngũ…)` để dừng đúng chỗ, không ôm cả câu sau.
2. **Tầng LLM** (tuỳ chọn): chỉ gọi khi tầng luật bắt được ít hơn 3 trong 6 thông tin chính (xem phần 8).

**Nguyên tắc gộp**: ô form luôn được ưu tiên. Thông tin trích từ mô tả chỉ **bổ sung ô còn trống**. Thông tin trích từ **bình luận** cũng được gộp vào hồ sơ bài, ví dụ người khác bình luận "đơn vị E24".

**Bộ nhớ đệm (cache) bằng mã băm**: bảng `Extraction` lưu `content_hash` (SHA-256 của nội dung) và `extractor_version` (hiện là `rules-v4`). Nội dung không đổi và phiên bản không đổi thì **không trích lại** (hàm `_extract_one`). Khi nâng cấp luật, chỉ cần tăng `RULE_VERSION`, lượt quét sau sẽ tự trích lại.

**Hàm băm (hash) SHA-256 là gì?** Hàm biến một nội dung bất kỳ thành một chuỗi 64 ký tự hex. Cùng nội dung luôn cho cùng mã; khác dù một ký tự thì mã khác hẳn. Vì vậy so mã băm là cách rẻ để biết "nội dung có đổi không" mà không cần so toàn văn bản. Dự án dùng mã băm ở ba chỗ: `content_hash` (trích xuất), `MatchItem.version` (khoá so khớp), `row_hash` (dòng dữ liệu nguồn).

### 6.4. Dựng khoá so khớp (MatchItem)
`upsert_item_for_post` và `upsert_item_for_record` ([pipeline.py](backend/matching/pipeline.py)) tạo các khoá: `norm_name`, `given_name`, `aliases`, `birth_year`, `death_year`, `province_keys` (dạng `|ha-noi|ninh-binh|`), `old_provinces`, `district`, `commune`, `units`, `parents`, `cemetery`.

- `parse_hometown` tách "xã A, huyện B, tỉnh C". Nó cũng xử lý trường hợp không ghi cấp, như "Hải Hậu, Nam Định": phần đứng trước tỉnh thường là huyện.
- `version = stable_json_hash(keys)`. Khi version đổi thì `dirty=True`, tức là cần tìm ứng viên lại.
- `province_keys` lưu dạng `|a|b|` để lọc bằng `contains "|a|"`. Cách này chạy được trên cả SQLite lẫn PostgreSQL.

### 6.5. Tìm ứng viên (Blocking) — `find_candidates`
**Vấn đề**: so một bài với cả 600.000 mộ mỗi lần thì quá chậm. So mọi cặp với nhau còn tệ hơn: khoảng 600.000² / 2 ≈ 1,8×10¹¹ cặp.

**Giải pháp lý thuyết — blocking**: chỉ so với những bản ghi "có khả năng", tức là chung một "khối" theo một khoá rẻ. Dự án dùng **nhiều kênh blocking**, mỗi kênh có giới hạn số dòng lấy ra:
1. Trùng nguyên họ tên (≤2.000).
2. Cùng tên gọi + cùng tỉnh (≤500).
3. Cùng tên gọi + năm hy sinh lệch ±2 (≤500); cùng tên gọi + năm sinh lệch ±2 (≤500).
4. Chỉ cùng tên gọi, làm dự phòng (≤200).
5. Cùng tỉnh + năm sinh lệch ±2 (≤500).
6. Trên PostgreSQL có thêm kênh **trigram**: tên gần giống (độ tương đồng > 0,35), lấy tối đa 100.

Lấy **hợp** các kết quả, sau đó mới chấm điểm. Mỗi kênh có giới hạn riêng để với tên phổ biến như "Nguyễn Văn An", hệ thống không chỉ lấy 500 dòng bất kỳ rồi bỏ sót người đúng.

Hai bản ghi nguồn (record–record) chỉ được so để **phát hiện trùng**: cùng tên gọi và năm hy sinh lệch tối đa 1 năm.

### 6.6. Chấm điểm ([scoring.py](backend/matching/scoring.py))

**Lý thuyết độ tương đồng chuỗi:**
- **Khoảng cách Levenshtein**: số thao tác thêm, xoá, sửa một ký tự ít nhất để biến chuỗi này thành chuỗi kia. Ví dụ "an" → "anh" cần 1 thao tác.
- `fuzz.ratio` (thư viện **RapidFuzz**) quy về 0–100 theo công thức `100 × (1 − khoảng cách / tổng độ dài)`. Ví dụ `ratio("nguyen van an", "nguyen an") ≈ 81,8`.
- `fuzz.token_set_ratio`: tách thành các từ rồi so **tập từ**, không phụ thuộc thứ tự và bỏ qua từ thừa. Dùng cho huyện, xã, nghĩa trang.
- `fuzz.token_sort_ratio`: sắp xếp các từ rồi mới so. Dùng cho tên cha mẹ.

**Quy tắc so tên riêng cho tên Việt** (`_one_name_sim`):
- Cùng họ và cùng tên, chỉ khác hoặc thiếu tên đệm ("nguyen van an" ~ "nguyen an") → ít nhất 0,85.
- **Tên (chữ cuối) phải trùng hẳn sau khi bỏ dấu**, nếu không thì tối đa 0,5. Lý do: tên Việt rất ngắn, khác một chữ cái đã là tên khác ("Hồ"/"Thơ").
- Cả hai đều ghi đủ họ mà họ khác nhau → tối đa 0,65.

**Trọng số** (tổng 100):

| Trường | Họ tên | Tỉnh | Năm sinh | Năm hy sinh | Đơn vị | Huyện | Xã | Cha mẹ | Nghĩa trang |
|---|---|---|---|---|---|---|---|---|---|
| Trọng số | 35 | 15 | 10 | 10 | 10 | 5 | 5 | 5 | 5 |

Năm: lệch 0 → 1,0; lệch 1 → 0,7; lệch 2 → 0,4; lệch hơn → 0.

**Công thức** (hàm `score`):
1. Chỉ tính các trường **cả hai bên đều có**. Trường thiếu thì không cộng, không trừ.
2. `raw = Σ(trọng số × độ giống) / Σ(trọng số các trường có mặt)`, nằm trong khoảng 0–1.
3. **Hệ số độ phủ** `coverage = 0,6 + 0,4 × min(1, tổng trọng số có mặt / 60)`. Hồ sơ càng ít thông tin thì điểm càng bị kéo xuống, để cặp "chỉ trùng mỗi tên" không được điểm cao.
4. `total = 100 × raw × coverage`.
5. **Các luật chặn** (giới hạn trên):
   - Độ giống tên < 0,70 → tối đa 40.
   - Chỉ có mỗi trường tên → tối đa 45.
   - Không có bằng chứng mạnh nào (tỉnh/huyện/xã/đơn vị/cha mẹ/nghĩa trang giống ≥ 0,85) **và** có ít hơn 2 trường khác tên khớp → tối đa 55, tức là dưới ngưỡng hàng chờ 60.
   - Năm sinh lệch nhiều (điểm 0) hoặc khác tỉnh (điểm 0) → nhân 0,75.

**Ví dụ tính tay 1** (nên thuộc để trình bày trên bảng): bài tìm mộ "Nguyễn Văn An, sinh 1950, hy sinh 1972, quê Nam Định" so với bản ghi "Nguyễn Văn An, sinh 1951, hy sinh 1972, quê Nam Định".
- Tên 1,0 (×35); năm sinh lệch 1 → 0,7 (×10); năm hy sinh 1,0 (×10); tỉnh 1,0 (×15). Các trường khác thiếu.
- Tổng trọng số có mặt = 70 → raw = (35 + 7 + 10 + 15) / 70 = 0,957.
- coverage = 0,6 + 0,4 × min(1, 70/60) = 1,0 → **điểm ≈ 95,7**.
- Có bằng chứng mạnh (tỉnh), nên không bị chặn. Điểm ≥ 60, cặp vào hàng chờ duyệt.

**Ví dụ tính tay 2**: chỉ có "Nguyễn Văn An, hy sinh 1972" ở cả hai bên.
- Tên 1,0 và năm hy sinh 1,0 → raw = 1,0; trọng số có mặt = 45 → coverage = 0,6 + 0,4 × 45/60 = 0,9 → 90 điểm.
- Nhưng không có bằng chứng mạnh và chỉ 1 trường khác tên khớp → **bị chặn ở 55**, dưới 60, nên trạng thái là `auto_low` và không vào hàng chờ.
- Đây là chủ đích thiết kế: trong danh sách 600.000 mộ có hàng trăm "Nguyễn Văn An hy sinh 1972".

**Ngưỡng** (trong `settings.MATCHING`):
- ≥ **60**: vào hàng chờ duyệt (`pending`).
- Quét kỹ dùng ngưỡng **50**.
- Hai bản ghi nguồn ≥ **85**, đồng thời cùng quê, tên gần như giống hệt (≥ 0,95) và không xung đột huyện → **nghi trùng**.
- Điểm < 30 thì không lưu cặp.

Thuật ngữ đánh giá: **Precision** (độ chính xác: trong số cặp hệ thống gợi ý, bao nhiêu % đúng) và **Recall** (độ phủ: trong số cặp đúng, hệ thống tìm được bao nhiêu %). Ngưỡng cao làm precision tăng nhưng recall giảm. Dự án chọn **ưu tiên precision**, vì gợi ý sai gây hy vọng giả cho thân nhân, đồng thời giữ người duyệt để bù cho recall. README thừa nhận ở mục "chưa làm" rằng chưa đo precision/recall trên dữ liệu đã duyệt, nên đây là hướng phát triển.

**Điểm do code quyết định, có thể giải thích được** (explainable): `score_breakdown` lưu độ giống từng trường. Màn hình duyệt tô màu từng dòng: xanh ≥ 0,85, vàng ≥ 0,5, đỏ thấp hơn ([presenters.py](backend/matching/presenters.py) → `compare_rows`).

### 6.7. Lưu cặp và tái sử dụng kết quả (`upsert_pair`)
- Luôn lưu `item_a.id < item_b.id` để một cặp không bị lưu hai lần.
- Hai bên không đổi version và `scorer_version` (hiện `score-v6`) không đổi thì **không chấm lại**.
- Cặp đã `approved` hoặc `notified` thì **giữ nguyên**: quyết định của người duyệt là cuối cùng.
- Cặp đã `rejected` chỉ **tự mở lại** khi điểm tăng ít nhất 10 và vượt ngưỡng, có ghi chú "[Tự mở lại…]".

### 6.8. Hồ sơ liệt sĩ (Case) — gộp cụm
Khi duyệt một cặp, `merge_into_case` đưa hai bên vào cùng một Case. Nếu hai bên đã thuộc hai Case khác nhau thì **gộp hai Case** (giữ Case lớn hơn). Đây là ý tưởng **phân cụm theo tính bắc cầu**: A = B và B = C thì A, B, C cùng một người, giống cấu trúc Union–Find.

Sau khi gộp, `profile_for` dùng **hồ sơ gộp** của cả Case (`Profile.merged`) để tìm thêm ứng viên. Hồ sơ gộp nhiều thông tin hơn, nên tìm được những bản ghi mà từng bài riêng lẻ không tìm ra.

### 6.9. Quét tăng dần (incremental)
`pipeline.run`:
1. `sync_extractions`: chỉ xử lý bài/bình luận có `updated_at` sau **mốc** (watermark) lần trước, hoặc chưa từng được trích.
2. Dựng lại MatchItem của các bài vừa động tới.
3. `sync_records`: dựng khoá cho các bản ghi mới hoặc vừa đổi.
4. `process_dirty`: chỉ quét các item `dirty=True` (quét nhanh). Quét kỹ thì quét mọi **bài đăng** còn mở, nhưng **không** quét lại 600.000 mộ, vì bài đăng đã tự tìm tới các mộ.
5. `rerank_pending`: gọi LLM nhận xét các cặp sát ngưỡng (nếu có key).

**Watermark** (mốc nước): lưu thời điểm lần quét trước bắt đầu. Lần sau chỉ xử lý những gì thay đổi sau mốc này. Đây là kỹ thuật phổ biến trong xử lý dữ liệu tăng dần (ETL).

---

## 7. Tìm kiếm

Xem [community/search.py](backend/community/search.py) và hàm `search` trong [mod_api.py](backend/community/mod_api.py).

- Mỗi Post/MartyrRecord có cột `search_text`: văn bản **không dấu** gộp tất cả các trường (kể cả di vật và lời kể), **đệm khoảng trắng hai đầu**. Vì vậy gõ "tang da xep" vẫn ra bài có "tăng… đá xếp".
- Tìm theo **đầu từ**: với mỗi từ khoá, lọc `search_text contains " " + từ`. Nhờ khoảng trắng phía trước, "hoat" khớp "Hoạt" nhưng **không** khớp "Thoát".
- **Xếp hạng**: kết quả có cụm từ nằm ở đầu (thường là họ tên) lên trước. Trên PostgreSQL có thêm `TrigramSimilarity`.
- **Trigram** (`pg_trgm`): tách chuỗi thành các cụm 3 ký tự liên tiếp ("nguyen" → "ngu", "guy", "uye", "yen"…). Hai chuỗi càng nhiều cụm chung thì càng giống. Cách này chịu được lỗi chính tả nhỏ.
- **Lọc theo tỉnh**: người dùng chọn tỉnh **mới**, hệ thống tự mở rộng ra mọi tên cũ của tỉnh đó.
- **Tìm kiếm hợp nhất** `/api/search/`: ghép hai danh sách, bài người dùng trước và bản ghi nguồn sau, rồi **phân trang trên hợp** bằng cách tính vị trí bắt đầu/kết thúc trên từng danh sách. Lọc `source=official|community|all`.

Hội đồng có thể hỏi: "Sao không dùng Elasticsearch?". Trả lời: với khoảng 600.000 dòng, chỉ mục của CSDL kèm `pg_trgm` đã đủ nhanh (~0,2 giây) và đỡ phải vận hành thêm một hệ thống. Khi dữ liệu lớn hơn nhiều hoặc cần chấm điểm toàn văn phức tạp thì mới cần.

---

## 8. Dùng LLM (DeepSeek)

### 8.1. Lý thuyết cơ bản về LLM
- **LLM** (Large Language Model) là mô hình ngôn ngữ lớn, được huấn luyện trên lượng văn bản khổng lồ, nhận văn bản vào và sinh văn bản ra. DeepSeek là một LLM có API tương thích chuẩn OpenAI.
- **Token**: đơn vị văn bản mà LLM xử lý, khoảng một phần từ. Chi phí tính theo số token vào và ra.
- **Prompt**: nội dung gửi cho mô hình, gồm **system prompt** (vai trò và luật chơi, cố định) và **user message** (nội dung cần xử lý).
- **temperature = 0**: mô hình chọn kết quả "chắc chắn nhất", nên cùng đầu vào cho kết quả ổn định.
- **JSON mode** (`response_format: json_object`): ép mô hình trả về JSON để code đọc được.
- **Prompt caching**: phần đầu prompt giống hệt nhau giữa các lần gọi thì được tính giá rẻ hơn nhiều ("cache hit"). Vì vậy system prompt được giữ cố định.
- **Hallucination** ("bịa"): LLM có thể sinh thông tin không có thật. Dự án chống bằng ba cách: prompt dặn "không có thì để null, KHÔNG đoán"; kiểm tra kiểu và khoảng giá trị (năm phải là số nguyên 1880–2030); **luật được ưu tiên hơn LLM** khi gộp kết quả.

### 8.2. Dự án dùng LLM khi nào ([llm.py](backend/matching/llm.py), [extract.py](backend/matching/extract.py))
Chỉ ở **hai chỗ**, và chỉ khi máy chủ có `DEEPSEEK_API_KEY`. Hiện chưa cấu hình key, nên hệ thống chạy hoàn toàn bằng luật, chi phí bằng 0.
1. **Trích xuất** bài viết tự do. Phải thoả đồng thời:
   - form **chưa đủ** (`form_is_sufficient` = có họ tên + ít nhất 2 trong 4 nhóm thông tin);
   - văn bản liên quan tới liệt sĩ (`is_relevant`);
   - văn bản dài hơn 60 ký tự;
   - tầng luật bắt được ít hơn 3 trong 6 thông tin;
   - nội dung chưa từng được trích (cache).
2. **Nhận xét cặp sát ngưỡng** (rerank): điểm 50–80, tối đa 50 cặp mỗi lượt. Kết quả chỉ là `llm_verdict` (likely/unsure/unlikely) kèm lý do, để **gợi ý** cho người duyệt. LLM **không thay đổi điểm**.

Các điểm thiết kế an toàn:
- Che PII (`redact_pii`) và cắt tối đa 6.000 ký tự trước khi gửi.
- Lỗi mạng hoặc JSON sai thì bỏ qua, dùng kết quả của luật. "Hệ thống không bao giờ hỏng vì AI": mọi lời gọi đều nằm trong `try/except`.
- Thống kê số lần gọi và số token vào `JobState "llm_usage"` để theo dõi chi phí.

**Câu trả lời mẫu khi bị hỏi "vì sao không dùng AI cho tất cả?"**: dữ liệu có cấu trúc (CSV/Excel) thì đọc cột là đủ, chính xác và miễn phí. LLM tốn tiền, chậm, có thể bịa, và kết quả khó giải thích. Vì vậy em chỉ dùng LLM ở chỗ luật bất lực, tức văn bản tự do, và luôn để người kiểm duyệt quyết định.

---

## 9. Nhập dữ liệu tăng dần và chạy quét nền

### 9.1. Nhập tăng dần ([importing.py](backend/matching/importing.py))
Lớp `RecordSync` dùng chung cho mọi lệnh `import_*`:
- Mỗi dòng có `source_ref` (mã ở nguồn) và `row_hash` (SHA-256 của toàn bộ cột, bỏ các cột STT/Trang/Gốc vì chúng đổi khi file được sắp xếp lại).
- Mã nguồn mới → **thêm**; đã có nhưng mã băm khác → **cập nhật đúng dòng đó** và dựng lại khoá so khớp; mã băm giống → **bỏ qua**; có trong CSDL nhưng không còn trong file → **giữ nguyên**, chỉ báo số lượng.
- **Ghi theo lô** (`bulk_create`, `bulk_update`, 2.000 dòng mỗi lô, trong transaction). Ghi từng dòng một thì 583.000 dòng sẽ rất chậm vì mỗi lần ghi là một chuyến đi tới CSDL.
- **Idempotent** (lũy đẳng): chạy lại cùng lệnh với cùng file thì kết quả không đổi, không sinh dữ liệu trùng. Đây là tính chất quan trọng của mọi quy trình nhập dữ liệu.
- Với nguồn lớn (Excel 583.000 mộ), `match_now=False`: không quét từ phía mộ, mà đánh dấu các bài đăng quét lại để tự tìm tới mộ mới.

Các lệnh nhập cụ thể (`management/commands/import_*.py`) làm phần **làm sạch** riêng của từng nguồn: bỏ "' Liệt sĩ:", "Đ/c"; đổi số ngày kiểu Excel (`26396` → 07/04/1972); tách "Tên cha / Tên mẹ"; bỏ tên "Vô danh"; ghi rõ cột `DonVi` là đơn vị *tiếp nhận* thông tin chứ không phải đơn vị chiến đấu, nên không dùng để so khớp.

### 9.2. Quét theo yêu cầu chạy nền ([runner.py](backend/matching/runner.py))
Quét 600.000 dòng mất vài phút. Một request HTTP không thể chờ lâu như vậy (Gunicorn timeout 60 giây). Cách làm:
- `POST /api/mod/matching/` khởi động một **luồng nền** (`threading.Thread`) rồi trả về `202 Accepted` ngay.
- App định kỳ hỏi `GET /api/mod/matching/` để xem tiến độ (polling).
- **Khoá**: tại một thời điểm chỉ có một lượt quét. Trạng thái `running` lưu trong `JobState`. Có lượt khác đang chạy thì trả `409 Conflict`.
- **Nhịp tim (heartbeat)**: một luồng phụ ghi thời gian mỗi 15 giây. Nếu máy chủ khởi động lại, luồng chết và nhịp tim ngừng. Sau 90 giây không có nhịp tim, lượt quét được coi là gián đoạn và nút quét mở lại. Nhờ vậy hệ thống không bị "kẹt" ở trạng thái running mãi.
- **Huỷ an toàn**: bấm Dừng thì ghi cờ `manual_run_cancel`. Vòng quét kiểm tra cờ trong hàm `progress` và ném `Cancelled`. Phần đã quét vẫn được giữ.
- `close_old_connections()`: luồng mới phải tự mở kết nối CSDL riêng, không dùng chung kết nối của request.

Câu hỏi hay gặp: "Sao không dùng Celery/hàng đợi?". Trả lời: tải thấp, chỉ admin bấm, một VPS duy nhất. Luồng nền kèm khoá và nhịp tim là đủ và đơn giản hơn nhiều. Khi tải lớn thì chuyển sang Celery với Redis. Có thể tự nêu luôn hạn chế: Gunicorn chạy 3 worker là 3 tiến trình, nên `threading.Lock` chỉ có tác dụng trong một tiến trình. Việc chống chạy trùng giữa các worker dựa vào trạng thái lưu trong CSDL.

---

## 10. App Android

### 10.1. Kotlin tối thiểu cần biết
| Cú pháp | Ý nghĩa |
|---|---|
| `val x = 1` / `var y = 2` | hằng (không gán lại được) / biến |
| `String?` | kiểu **có thể null**. Kotlin bắt xử lý null lúc biên dịch (null safety), nên giảm lỗi crash |
| `x?.foo()`, `x ?: y` | gọi nếu khác null; nếu null thì dùng y (toán tử Elvis) |
| `data class Post(...)` | lớp chứa dữ liệu, tự có `equals`, `copy()`… Dùng cho model và State |
| `enum class` | tập giá trị cố định (`ProviderRole`, `PostKind`) |
| `sealed interface` | tập **đóng** các kiểu con, nên `when` kiểm tra được đã xét đủ mọi trường hợp. Dùng cho Action/Effect |
| `fun JSONObject.toPost()` | **extension function**: thêm hàm cho lớp có sẵn (dùng trong Mappers.kt) |
| `{ x -> ... }` | lambda (hàm ẩn danh) |
| `suspend fun` | hàm **tạm dừng** được, dùng với coroutine (xem dưới) |
| `operator fun invoke` | cho phép gọi đối tượng như gọi hàm: `login(email, pass)` |

### 10.2. Coroutine và Flow (xử lý bất đồng bộ)
- Gọi mạng mất thời gian. Nếu chạy trên **luồng giao diện (main thread)** thì app bị đơ, Android còn có thể báo "ứng dụng không phản hồi" (ANR).
- **Coroutine** là "luồng nhẹ", viết code tuần tự nhưng chạy bất đồng bộ. `withContext(Dispatchers.IO)` trong [HttpClient.kt](android/app/src/main/java/vn/timmolietsi/app/data/remote/HttpClient.kt) chuyển việc gọi mạng sang luồng I/O.
- `viewModelScope.launch { ... }`: chạy coroutine gắn với ViewModel. ViewModel bị huỷ thì coroutine tự huỷ theo, tránh rò rỉ bộ nhớ.
- **StateFlow** là "dòng" giá trị luôn có một giá trị hiện tại; UI quan sát nó và tự vẽ lại khi giá trị đổi. **Channel** dùng cho sự kiện **một lần** (Effect), như điều hướng hay Toast.

### 10.3. Android cơ bản
- **Gradle** là công cụ build: tải thư viện và đóng gói APK. File cấu hình là [build.gradle.kts](android/app/build.gradle.kts); phiên bản thư viện nằm tập trung ở [libs.versions.toml](android/gradle/libs.versions.toml) ("version catalog").
- **minSdk 26** (Android 8.0), **targetSdk 36**. `versionCode` là số phiên bản dùng để so sánh khi kiểm tra cập nhật.
- **BuildConfig**: hằng số sinh ra lúc build. `API_BASE_URL` khác nhau giữa bản debug (`http://127.0.0.1:8000/api/`) và release (`https://timmolietsi.vn/api/`).
- **AndroidManifest.xml**: khai báo quyền `INTERNET`, lớp `Application` (`TimMoApp`), `Activity` chính, `allowBackup=false` (không sao lưu token lên đám mây).
- **Application** ([TimMoApp.kt](android/app/src/main/java/vn/timmolietsi/app/TimMoApp.kt)): tạo `AppContainer` **một lần** khi app khởi động.
- **Activity** ([MainActivity.kt](android/app/src/main/java/vn/timmolietsi/app/MainActivity.kt)): một màn hình chứa. App chỉ có **một Activity**, các màn hình con do Compose Navigation điều khiển ("single-activity").
- **SharedPreferences** ([SessionStore.kt](android/app/src/main/java/vn/timmolietsi/app/data/local/SessionStore.kt)): kho khoá–giá trị nhỏ, chỉ app này đọc được, dùng lưu token và địa chỉ máy chủ.
- `adb reverse tcp:8000 tcp:8000`: chuyển cổng 8000 của máy ảo/điện thoại về máy tính để app gọi được backend đang chạy trên máy.

### 10.4. Jetpack Compose (giao diện khai báo)
- Cách cũ (XML + View) mô tả giao diện bằng XML, rồi viết code Java/Kotlin để *thay đổi* giao diện (mệnh lệnh, imperative).
- **Compose** viết giao diện bằng hàm Kotlin có `@Composable`, mô tả **giao diện trông thế nào ứng với dữ liệu hiện tại** (khai báo, declarative). Dữ liệu đổi thì Compose tự **recompose** (vẽ lại) phần liên quan.
- Thành phần hay gặp: `Scaffold` (khung màn hình có thanh trên và nút nổi), `Column`/`Row`/`Box` (bố cục), `LazyColumn` (danh sách dài, chỉ vẽ phần đang hiện trên màn hình), `Card`, `Text`, `OutlinedTextField`, `FilterChip`, `Modifier` (kích thước, khoảng đệm, xử lý bấm).
- `collectAsStateWithLifecycle()`: quan sát StateFlow, và tự ngừng quan sát khi app chạy nền.
- `LaunchedEffect`, `LifecycleEventEffect(ON_RESUME)`: chạy việc phụ khi màn hình hiện lên. Ví dụ [SearchScreen.kt](android/app/src/main/java/vn/timmolietsi/app/presentation/search/SearchScreen.kt) làm mới số thông báo mỗi khi quay lại, và **cuộn vô hạn** (tải trang tiếp khi còn 5 mục nữa là hết danh sách).
- **Material 3**: bộ thành phần thiết kế của Google. App có giao diện sáng/tối (`AppTheme`).
- **Navigation Compose** ([AppNavigation.kt](android/app/src/main/java/vn/timmolietsi/app/presentation/navigation/AppNavigation.kt)): mỗi màn hình có một **route** như `post/{id}`. `NavHost` ánh xạ route sang màn hình. Chưa đăng nhập thì hiện `AuthScreen`.
- `CompositionLocal` (`LocalAppConfig`, `LocalImageLoader`): truyền giá trị dùng chung xuống mọi màn hình mà không phải truyền tay qua từng hàm.

### 10.5. Clean Architecture
Ý tưởng của Robert C. Martin: chia ứng dụng thành **các lớp đồng tâm**. **Phụ thuộc chỉ hướng vào trong**, lõi nghiệp vụ không biết gì về giao diện hay mạng.

```
presentation  ──►  domain  ◄──  data
(UI, ViewModel)    (model, interface repository, use case — Kotlin thuần)    (HttpClient, Mappers, RepositoryImpl)
```
| Tầng | Chứa gì | File |
|---|---|---|
| **domain** | `Models.kt` (Post, MartyrRecord…), `Repositories.kt` (**interface**), `UseCases.kt` (luật nghiệp vụ), `DomainException` | `domain/` |
| **data** | Hiện thực interface: gọi REST, đổi JSON ↔ model | `data/remote/`, `data/repository/`, `data/local/` |
| **presentation** | Màn hình Compose + ViewModel | `presentation/` |
| **di** | Nối data vào domain | `di/AppContainer.kt` |

Lợi ích, và cũng là câu trả lời khi được hỏi "vì sao chọn kiến trúc này":
1. **Dễ kiểm thử**: domain là Kotlin thuần nên test bằng JUnit trên máy tính, không cần máy ảo. Thay repository thật bằng **repository giả** ([Fakes.kt](android/app/src/test/java/vn/timmolietsi/app/fakes/Fakes.kt)).
2. **Dễ thay thế**: muốn đổi HttpURLConnection sang Retrofit, hoặc thêm cache Room, chỉ cần sửa tầng data. UI và use case không phải sửa.
3. **Tách trách nhiệm**: luật như "từ chối phải có lý do" hay "năm hy sinh không trước năm sinh" nằm ở use case, không lẫn vào giao diện.

**Nguyên lý đảo ngược phụ thuộc (Dependency Inversion, chữ D trong SOLID)**: domain định nghĩa interface `PostRepository`; data hiện thực `PostRepositoryImpl`. Tầng trên phụ thuộc vào *trừu tượng*, không phụ thuộc vào *cài đặt cụ thể*.

**Repository pattern**: lớp trung gian che giấu dữ liệu đến từ đâu (API, CSDL cục bộ, bộ nhớ đệm). ViewModel chỉ gọi `postRepository.post(id)`.

**Use case**: mỗi lớp là **một hành động nghiệp vụ**: `LoginUseCase`, `SavePostUseCase`, `ReviewPostUseCase`, `DecideMatchUseCase`, `ManageUserUseCase`, `CheckAppVersionUseCase`… Có `operator fun invoke` nên gọi được như hàm.

**Dependency Injection (DI, tiêm phụ thuộc)**: đối tượng không tự tạo phụ thuộc của nó mà **nhận từ bên ngoài** (qua hàm khởi tạo). [AppContainer.kt](android/app/src/main/java/vn/timmolietsi/app/di/AppContainer.kt) là **DI thủ công**: nơi duy nhất tạo HttpClient, các repository và use case. Hàm `appViewModel { SearchViewModel(it.search, ...) }` ([ViewModelFactory.kt](android/app/src/main/java/vn/timmolietsi/app/presentation/common/ViewModelFactory.kt)) lấy phụ thuộc từ container. Muốn dùng Hilt/Koin sau này chỉ cần thay file này.

**Kiểm tra lại hai lần** (client và server): use case trên app kiểm tra dữ liệu để báo lỗi nhanh cho người dùng; serializer trên server kiểm tra lại để **đảm bảo an toàn**, vì client có thể bị sửa.

### 10.6. MVVM và MVI
- **MVVM** (Model – View – ViewModel): **View** (màn hình Compose) chỉ hiển thị; **ViewModel** giữ trạng thái và xử lý logic hiển thị; **Model** là dữ liệu và nghiệp vụ. ViewModel **sống sót khi xoay màn hình**, nên dữ liệu không bị mất.
- **MVI** (Model – View – Intent): thêm kỷ luật **luồng dữ liệu một chiều** (Unidirectional Data Flow):
```
       ┌──────────── State (bất biến) ───────────┐
       ▼                                          │
   View (Compose) ── Action/Intent ──► ViewModel ─┘── Effect (sự kiện một lần) ──► View
```
Lớp nền [MviViewModel.kt](android/app/src/main/java/vn/timmolietsi/app/presentation/common/MviViewModel.kt) có:
- `state: StateFlow<S>`: toàn bộ trạng thái màn hình trong **một** data class bất biến. Cập nhật bằng `setState { copy(loading = true) }`.
- `onAction(action: A)`: **cửa duy nhất** để UI gửi yêu cầu vào ViewModel.
- `effects`: sự kiện một lần như `SessionExpired`, `LoggedIn`, Toast. Effect đi qua `Channel` để không bị phát lại khi xoay màn hình.
- `launch(onError) { ... }`: chạy coroutine và **bắt lỗi tập trung**. Lỗi `DomainException` được đổi thành thông báo trong state.

Ví dụ cụ thể với [SearchViewModel.kt](android/app/src/main/java/vn/timmolietsi/app/presentation/search/SearchViewModel.kt):
- `SearchState` gồm query, items, loading, error, unread, systemRole…
- `SearchAction` gồm Start, Text, Submit, Source, ProvinceFilter, RoleFilter, LoadMore.
- `SearchEffect` gồm SessionExpired.

Đi theo một thao tác: người dùng gõ chữ → `onAction(Text("nguyen"))` → state đổi → ô nhập vẽ lại. Bấm tìm → `Submit` → `load(reset=true)` → `SearchUseCase` → `SearchRepositoryImpl` → `HttpClient.get("search/?q=…")` → JSON → `toSearchPage()` → `setState { copy(items=…) }` → `LazyColumn` vẽ danh sách. Nếu server trả 401 → `DomainException(UNAUTHORIZED)` → emit `SessionExpired` → điều hướng về màn đăng nhập.

**Ưu điểm của MVI**: trạng thái nằm ở một nơi nên dễ dự đoán, dễ debug, dễ test (gửi Action rồi kiểm tra State).

### 10.7. Tầng mạng tự viết (không dùng Retrofit)
[HttpClient.kt](android/app/src/main/java/vn/timmolietsi/app/data/remote/HttpClient.kt) dùng `HttpURLConnection` và `org.json`, vốn có sẵn trong Android, nên không cần thư viện ngoài:
- Gắn header `Authorization: Token …` vào mọi request.
- Timeout kết nối 15 giây, đọc 30 giây.
- Tải ảnh bằng **multipart/form-data** (định dạng chuẩn để gửi file qua HTTP, các phần ngăn cách bằng `boundary`).
- Gom lỗi kiểu DRF (`{"field": ["..."]}`) thành một thông điệp tiếng Việt.

Nếu được hỏi: dự án chọn cách này để giảm phụ thuộc và hiểu rõ HTTP. Nhược điểm là phải tự viết phần ánh xạ JSON; Retrofit kèm Moshi/kotlinx.serialization sẽ gọn hơn khi app lớn lên.

### 10.8. Cập nhật app sau khi phát hành
[AppGate.kt](android/app/src/main/java/vn/timmolietsi/app/presentation/app/AppGate.kt) gọi `/api/app-config/` mỗi lần mở app. `CheckAppVersionUseCase` so `versionCode` của app với cấu hình máy chủ:
- nhỏ hơn `min_version_code` → **bắt buộc cập nhật** (chặn dùng tiếp, có nút mở Play Store);
- nhỏ hơn `latest_version_code` → nhắc nhẹ;
- ngược lại → không làm gì.

Lời khuyên đăng bài và thông báo chung cũng lấy từ máy chủ, nên **sửa được mà không cần phát hành bản app mới**. Mất mạng thì dùng giá trị mặc định, không chặn người dùng.

---

## 11. Thu thập dữ liệu (crawler)

- **Web crawling / scraping**: chương trình tự động đọc trang web để lấy dữ liệu.
- Trang **nguoiduado.vn** là ứng dụng **AngularJS** (SPA, single-page application): HTML ban đầu gần như rỗng, nội dung do JavaScript vẽ ra. Thư viện `requests` chỉ tải được HTML rỗng, nên phải dùng **Selenium**: thư viện điều khiển một trình duyệt Chrome thật, chạy JavaScript như người dùng.
- Mẹo trong [crawl_nguoiduado.py](crawler/crawl_nguoiduado.py): bảng chỉ hiện 4 cột, nhưng mỗi dòng gắn với một đối tượng có đủ trường trong scope AngularJS. Script đọc trực tiếp bằng `angular.element(tr).scope().n`, nên không phải mở từng trang chi tiết.
- **Crawl có trách nhiệm**: nghỉ 1,5 giây giữa các trang; chạy lại thì tiếp tục từ chỗ dở (bỏ qua ID đã có); ghi rõ nguồn.
- **Facebook** ([crawl_facebook_group.py](crawler/crawl_facebook_group.py)): người dùng tự đăng nhập, script không đọc mật khẩu. Script **che số điện thoại, email, số tài khoản, địa chỉ ngay khi lưu**; không lưu tên hay link trang cá nhân người đăng, chỉ lưu mã ẩn danh. Bài nhập vào ở trạng thái **chờ duyệt**. Đây là dữ liệu thử nghiệm; muốn công khai cần sự đồng ý của quản trị nhóm và người đăng.

Cần chuẩn bị câu trả lời về **pháp lý và đạo đức** khi thu thập: dữ liệu công khai, mục đích nhân đạo, tối thiểu hoá dữ liệu cá nhân, ghi nguồn, gắn nhãn "nguồn cộng đồng / chưa xác minh", và thư mục `crawl_data/` không đưa lên git.

---

## 12. Bảo mật và dữ liệu cá nhân

| Rủi ro | Biện pháp trong dự án |
|---|---|
| Lộ mật khẩu | Django lưu **băm mật khẩu** (PBKDF2 + salt), không lưu bản rõ; mật khẩu tối thiểu 8 ký tự và không nằm trong danh sách mật khẩu phổ biến |
| Dò mật khẩu | Giới hạn đăng nhập 10 lần/phút/IP (`LoginThrottle`) |
| Nghe lén | HTTPS (Caddy + Let's Encrypt); bản release chỉ cho gọi HTTPS; cookie `Secure` khi production |
| Xác thực | Token ngẫu nhiên gửi trong header; đăng xuất hoặc khoá tài khoản thì xoá token |
| Vượt quyền | Permission ở **máy chủ** (`IsModerator`, `IsAdmin`, `IsOwnerOrReadOnly`); queryset lọc theo người dùng; không tự đặt được `review_status` hay `status=hidden` |
| Lộ dữ liệu cá nhân | Serializer công khai **không trả** email, SĐT, liên hệ riêng, địa chỉ người cung cấp; chỉ kiểm duyệt viên thấy; liên hệ chỉ chuyển khi hai bên đồng ý |
| Gửi dữ liệu ra ngoài (LLM) | `redact_pii` trước khi gửi; không gửi tên tác giả |
| Lừa đảo | Tự gắn cờ từ khoá; cảnh báo hiển thị khắp app; báo cáo; chặn; khoá tài khoản |
| SQL injection | Dùng ORM (truy vấn tham số hoá) |
| CSRF / Clickjacking | Middleware mặc định của Django (cho phần web admin) |
| Khoá bí mật | Đọc từ biến môi trường; production thiếu khoá thì không chạy |
| Truy vết | `AuditLog` ghi mọi thao tác kiểm duyệt |

**Nghị định 13/2023/NĐ-CP về bảo vệ dữ liệu cá nhân**: dự án áp dụng ở các điểm:
- **sự đồng ý**: bắt buộc tick đồng ý điều khoản khi đăng ký, lưu `accepted_terms_at`;
- **quyền xoá**: xoá tài khoản kéo theo bài, bình luận, thông báo (`on_delete=CASCADE`);
- **tối thiểu hoá và hạn chế truy cập** dữ liệu nhạy cảm;
- không đưa dữ liệu có SĐT lên GitHub.

Hạn chế có thể tự nêu trước khi bị hỏi: token của DRF **không tự hết hạn**. Có thể thay bằng JWT có thời hạn kèm refresh token.

---

## 13. Triển khai

### 13.1. Docker
- **Image**: "khuôn" đóng gói sẵn hệ điều hành tối giản, Python, thư viện và code. **Container**: một bản đang chạy của image. Lợi ích: "chạy trên máy em được thì trên máy chủ cũng chạy được".
- [Dockerfile](backend/Dockerfile):
  - dựa trên `python:3.12-slim`;
  - cài `requirements.txt` trước rồi mới copy code, để tận dụng **cache layer**: không đổi thư viện thì không cài lại;
  - chạy `collectstatic`;
  - chạy bằng **user thường** `app`, không dùng root, để an toàn hơn.
- **Volume**: nơi lưu dữ liệu **bền vững** bên ngoài container. Container bị xoá hay build lại thì dữ liệu vẫn còn. Có ba volume: `pgdata` (CSDL), `media` (ảnh), `caddy_data` (chứng chỉ).
- **docker-compose** ([docker-compose.yml](docker-compose.yml)): khai báo nhiều container chạy cùng nhau:
  - `db`: PostgreSQL 16, có `healthcheck`;
  - `web`: Django, chỉ khởi động khi `db` đã khoẻ (`depends_on: condition: service_healthy`), tự chạy `migrate` rồi mới chạy gunicorn;
  - `caddy`: mở cổng 80/443.

  Cả hệ thống chạy bằng một lệnh `docker compose up -d --build`.

### 13.2. Gunicorn, WSGI
- `runserver` của Django chỉ để phát triển. Production dùng **Gunicorn**: máy chủ ứng dụng chạy nhiều tiến trình (`--workers 3`) để phục vụ nhiều người cùng lúc.
- **WSGI** là chuẩn giao tiếp giữa máy chủ web và ứng dụng Python ([wsgi.py](backend/config/wsgi.py)).

### 13.3. Caddy: reverse proxy và HTTPS
- **Reverse proxy** (proxy ngược): đứng trước ứng dụng, nhận mọi request từ Internet rồi chuyển vào `web:8000`.
- [Caddyfile](deploy/Caddyfile): nén gzip; phục vụ trực tiếp ảnh ở `/media/*` (nhanh hơn để Django phục vụ); còn lại chuyển cho Django; **tự xin và gia hạn chứng chỉ HTTPS** từ Let's Encrypt.
- Django nhận header `X-Forwarded-Proto` (`SECURE_PROXY_SSL_HEADER`) để biết request gốc là HTTPS.
- **WhiteNoise**: phục vụ file tĩnh (CSS/JS của trang admin) ngay từ Django, có nén và cache.

### 13.4. Sao lưu
[deploy/backup.sh](deploy/backup.sh) chạy theo lịch crontab, dùng `pg_dump` để xuất CSDL và giữ 14 bản gần nhất.

---

## 14. Kiểm thử

### 14.1. Lý thuyết
- **Unit test** (kiểm thử đơn vị): kiểm tra từng hàm hoặc lớp riêng lẻ.
- **Integration test** (kiểm thử tích hợp): kiểm tra nhiều phần ghép lại, ví dụ gọi API thật trên CSDL thử.
- **Test double / fake**: đối tượng giả thay cho phần phụ thuộc như mạng hay CSDL, để test nhanh và ổn định.
- Cấu trúc mỗi test: **Arrange – Act – Assert** (chuẩn bị → thực hiện → kiểm tra kết quả).
- **Regression test**: test giữ cho lỗi cũ không quay lại sau khi sửa code.

### 14.2. Trong dự án
Hiện có **62 test backend** (đã chạy lại, tất cả đạt) và **20 test Android** (13 use case + 7 ViewModel).

- Backend ([backend/tests/](backend/tests/)), chạy `python manage.py test tests`. Django tạo **CSDL test riêng**, chạy xong thì xoá.
  - `test_normalize.py`: bỏ dấu, tiền tố tên, sáp nhập tỉnh 2025, tên tỉnh lịch sử, đơn vị, che PII, từ khoá lừa đảo.
  - `test_scoring.py`: luật chấm điểm (tên khác thì không khớp, chỉ trùng tên thì không vào hàng chờ…).
  - `test_pipeline.py`: quy trình quét, tái sử dụng cặp, phát hiện trùng.
  - `test_api.py`: đăng ký phải đồng ý điều khoản, đăng nhập, quyền riêng tư, chặn, xoá tài khoản.
  - `test_moderation_api.py`: người dùng thường không gọi được API kiểm duyệt; luồng duyệt bài; khoá tài khoản; quét so khớp chỉ admin chạy được; chống chạy trùng; nhịp tim; huỷ.
  - `test_import_nguoiduado.py`: đọc ngày kiểu Excel, nhập lũy đẳng, nhập tăng dần (3 trường hợp).
- Android ([android/app/src/test/](android/app/src/test/)): JUnit thuần với repository giả, **không cần máy ảo**. Test ViewModel dùng `kotlinx-coroutines-test` (`runTest`, `Dispatchers.setMain(UnconfinedTestDispatcher())`) để coroutine chạy ngay lập tức trong test.

**Lưu ý khi demo**: unit test Android không chạy được ở thư mục có dấu tiếng Việt, do giới hạn của trình chạy test trên Windows. Cần clone ra đường dẫn không dấu, ví dụ `C:\code\tim-mo-liet-si`.

---

## 15. Câu hỏi hội đồng hay hỏi

**Về bài toán và nghiệp vụ**
1. *Hệ thống khác gì một trang tìm kiếm thông thường?* → Có chuẩn hoá (không dấu, tỉnh cũ/mới, đơn vị), **tự so khớp** giữa bài tìm mộ và thông tin mộ, phát hiện bản ghi trùng, và quy trình kiểm duyệt kèm kết nối liên hệ có sự đồng ý.
2. *Nếu hệ thống gợi ý sai thì sao?* → Không có gì tự công bố. Người duyệt xem so sánh từng trường, thông báo ghi rõ "gợi ý, chưa xác minh". Xác minh chính thức và ADN nằm ngoài phạm vi, thuộc cơ quan nhà nước.
3. *Vì sao phải kiểm duyệt trước khi đăng?* → Chủ đề nhạy cảm, có nguy cơ lừa đảo (thu phí tìm mộ, "ngoại cảm"), và dữ liệu sai sẽ làm hỏng kho so khớp.

**Về thuật toán**

4. *Trình bày công thức chấm điểm.* → Phần 6.6, kèm ví dụ tính tay.
5. *Trọng số lấy từ đâu?* → Theo hiểu biết miền: tên là phân biệt nhất, sau đó quê, năm, đơn vị. Kết hợp thử trên dữ liệu thật (ví dụ thêm các luật chặn khi thấy tên phổ biến khớp nhầm). Thừa nhận **chưa tối ưu bằng dữ liệu có nhãn**. Hướng phát triển: dùng các cặp người duyệt đã xác nhận/từ chối làm nhãn để đo precision/recall và tinh chỉnh, hoặc học trọng số theo mô hình Fellegi–Sunter hay hồi quy logistic.
6. *Làm sao không phải so với 600.000 mộ mỗi lần?* → Blocking nhiều kênh qua chỉ mục, giới hạn ứng viên; quét tăng dần với cờ `dirty`; tái sử dụng cặp nhờ `version`.
7. *Độ phức tạp?* → Mỗi item chỉ chấm khoảng vài trăm đến vài nghìn ứng viên (có giới hạn), nên tổng chi phí xấp xỉ O(số item thay đổi × số ứng viên), thay vì O(n²).
8. *"Nguyễn Văn An" có hàng trăm người, xử lý thế nào?* → Luật chặn "chỉ trùng tên ≤ 45" và "tên + một mốc năm ≤ 55"; cần thêm bằng chứng mạnh mới vào hàng chờ.
9. *Tỉnh sáp nhập 2025 xử lý ra sao?* → Bảng ánh xạ tên cũ → tỉnh mới; so tỉnh cũ trước để không gộp nhầm Thái Bình với Hưng Yên.

**Về AI**

10. *Có dùng AI không, dùng ở đâu, tốn bao nhiêu?* → Phần 8. Hiện chưa bật, chi phí bằng 0; ước tính 5–10 đồng mỗi lần gọi; LLM chỉ là tầng bổ sung, không quyết định.

**Về kiến trúc và công nghệ**

11. *Vì sao chọn Django?* → Có sẵn ORM, xác thực, **trang quản trị tự sinh** (tiết kiệm công làm web kiểm duyệt), migration, bảo mật mặc định tốt; Python mạnh về xử lý dữ liệu (RapidFuzz, openpyxl).
12. *Clean Architecture/MVI là gì, lợi ích?* → Phần 10.5–10.6.
13. *DI là gì? Sao không dùng Hilt?* → DI thủ công đủ cho quy mô này, dễ hiểu; đổi sang Hilt chỉ cần sửa `AppContainer`.
14. *Vì sao SQLite khi chạy thử nhưng PostgreSQL khi triển khai?* → SQLite không cần cài đặt; PostgreSQL chịu được nhiều người dùng đồng thời và có `pg_trgm`. ORM giúp không phải sửa code khi đổi.
15. *App có hoạt động offline không?* → Không. App luôn lấy dữ liệu từ máy chủ để luôn mới; có thể thêm cache Room làm hướng phát triển.
16. *Xác thực bằng gì?* → Token của DRF trong header `Authorization`. Hạn chế: token không hết hạn, có thể nâng lên JWT.

**Về bảo mật**

17. *Làm sao đảm bảo kiểm duyệt viên khác người thường?* → Group của Django + permission class ở máy chủ, có test `test_user_cannot_use_mod_or_admin_api`.
18. *Số điện thoại người cung cấp có bị lộ không?* → Không: serializer công khai loại trường đó, nội dung gốc lọc `PRIVATE_RAW_KEYS`, có test `test_records_hide_provider_contact…`.

**Về dữ liệu**

19. *Dữ liệu lấy từ đâu, có hợp pháp không?* → Phần 2 trong QUY_TRINH_DU_LIEU.md và phần 11. Nhấn mạnh việc gắn nhãn nguồn, "chưa xác minh", tối thiểu hoá dữ liệu cá nhân, không đưa lên git.
20. *Nạp lại file thì có bị nhân đôi không?* → Không: `unique_together(source, source_ref)` + `row_hash` + `RecordSync`; có test nhập tăng dần.

**Câu hỏi "bẫy" nên chuẩn bị sẵn**
- *Quét chạy trong thread, nếu server khởi động lại giữa chừng?* → Nhịp tim mỗi 15 giây; quá 90 giây không có thì coi là gián đoạn; phần đã quét được giữ; bấm quét lại để làm tiếp.
- *Gunicorn 3 worker, hai admin bấm quét cùng lúc ở hai worker?* → Trạng thái `running` lưu trong CSDL nên lượt sau thấy và bị từ chối (409). Thừa nhận: vẫn còn một khe thời gian rất nhỏ giữa lúc đọc và lúc ghi trạng thái; muốn chặt tuyệt đối thì dùng khoá CSDL (`select_for_update`, advisory lock) hoặc hàng đợi Celery.
- *Bỏ dấu khi so tên có làm "An" và "Ân" thành một không?* → Có, sau khi bỏ dấu hai tên trùng nhau. Đây là lựa chọn có chủ đích để chịu được lỗi gõ dấu (người dùng gõ không dấu, dữ liệu nguồn sai dấu). Các trường khác (năm, quê, đơn vị) và người duyệt sẽ phân biệt. Xem thêm phần 16.

---

## 16. Những chỗ đã sửa cho khớp code

Khi đối chiếu tài liệu với code có 4 chỗ lệch. Cả 4 chỗ **đã được sửa** trong README.md, QUY_TRINH_DU_LIEU.md và BAO_CAO_2.md. Khi trình bày, hãy nói theo con số và cách hiểu dưới đây:

1. **Số test**: chạy `manage.py test tests` cho kết quả **62 test backend, tất cả đạt**. Android có **20 test** (13 use case + 7 ViewModel). BAO_CAO.md (báo cáo lần trước) vẫn giữ con số 39/14 của thời điểm đó.
2. **So tên gọi**: so **sau khi bỏ dấu**, nên "An" và "Ân" được coi là trùng (comment trong `scoring.py` cũng nói "Neo"/"Nẹo" vẫn trùng). Ví dụ đúng của tên khác nhau là "An" ≠ "Anh", "Hồ" ≠ "Thơ".
3. **Ngưỡng 50**: đây là ngưỡng của chế độ **"Quét kỹ"** do admin bấm tay. Worker quét đêm đã bỏ.
4. **Hai luật chặn**: chỉ có trường tên thì tối đa 45; có thêm bằng chứng yếu (ví dụ một mốc năm) thì tối đa 55. Cả hai mức đều dưới ngưỡng hàng chờ 60.

---

## 17. Bảng thuật ngữ

| Thuật ngữ | Nghĩa ngắn gọn |
|---|---|
| API | Cửa giao tiếp giữa các chương trình |
| REST | Phong cách thiết kế API theo tài nguyên + phương thức HTTP |
| JSON | Định dạng văn bản để trao đổi dữ liệu |
| Endpoint | Một URL cụ thể của API |
| ORM | Viết truy vấn CSDL bằng đối tượng thay cho SQL |
| Migration | File mô tả thay đổi cấu trúc bảng |
| Serializer | Bộ chuyển đổi và kiểm tra dữ liệu model ↔ JSON |
| ViewSet / Router | Nhóm thao tác cho một tài nguyên / tự sinh URL |
| Permission / Throttle | Ai được gọi / giới hạn tần suất gọi |
| Token | Chuỗi bí mật chứng minh đã đăng nhập |
| RBAC | Phân quyền theo vai trò |
| Index | Chỉ mục giúp truy vấn nhanh |
| Transaction | Nhóm thao tác "tất cả hoặc không gì cả" |
| Hash (SHA-256) | Dấu vân tay của nội dung |
| Idempotent | Chạy lại nhiều lần cho cùng kết quả |
| Watermark | Mốc thời gian đã xử lý tới đâu |
| Entity Resolution | Nhận diện các bản ghi cùng chỉ một thực thể |
| Blocking | Thu hẹp ứng viên trước khi so chi tiết |
| Levenshtein / fuzzy | Đo độ giống của chuỗi khi có lỗi |
| Trigram | Cụm 3 ký tự, dùng đo độ giống chuỗi |
| Precision / Recall | Tỷ lệ gợi ý đúng / tỷ lệ tìm được cái đúng |
| Human-in-the-loop | Con người quyết định ở bước cuối |
| PII | Dữ liệu định danh cá nhân |
| LLM / token / prompt | Mô hình ngôn ngữ lớn / đơn vị văn bản / câu lệnh đầu vào |
| Heartbeat | Tín hiệu định kỳ báo "vẫn còn sống" |
| Coroutine | Luồng nhẹ cho xử lý bất đồng bộ trong Kotlin |
| StateFlow / Channel | Dòng trạng thái / kênh sự kiện một lần |
| Composable / Recomposition | Hàm vẽ UI / vẽ lại khi dữ liệu đổi |
| Clean Architecture | Chia tầng, phụ thuộc hướng vào lõi nghiệp vụ |
| MVVM / MVI | Tách View–ViewModel / thêm luồng dữ liệu một chiều |
| Use case | Một hành động nghiệp vụ |
| Repository | Lớp che giấu nguồn dữ liệu |
| DI | Đưa phụ thuộc từ ngoài vào |
| Docker image / container / volume | Khuôn / bản chạy / ổ lưu bền vững |
| Reverse proxy | Máy chủ đứng trước chuyển tiếp request |
| WSGI / Gunicorn | Chuẩn giao tiếp web–Python / máy chủ ứng dụng |
| Selenium | Điều khiển trình duyệt thật để thu thập dữ liệu |
| SPA | Trang web vẽ nội dung bằng JavaScript |

---

### Kế hoạch ôn tập gợi ý (5 buổi)
1. **Buổi 1**: phần 1, 2, 4, 5. Vẽ lại được sơ đồ kiến trúc và luồng bài đăng.
2. **Buổi 2**: phần 3 + đọc `views.py`, `serializers.py`, `mod_api.py`. Tự đi theo một request.
3. **Buổi 3**: phần 6, 7. **Tính tay 2 ví dụ chấm điểm**, đọc `scoring.py` và `pipeline.py`.
4. **Buổi 4**: phần 10. Đọc `AppContainer` → `SearchViewModel` → `SearchScreen` → `HttpClient`.
5. **Buổi 5**: phần 8, 9, 12, 13, 14. Luyện trả lời phần 15 thành tiếng, chạy demo theo thứ tự trong BAO_CAO.md.
