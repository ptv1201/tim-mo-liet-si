# Bài 2 – Cơ sở dữ liệu: dữ liệu được cất ở đâu

Mục tiêu: hiểu dữ liệu (tài khoản, bài đăng, 600.000 mộ…) được cất thế nào, và đọc được file `models.py`.

---

## 2.1. Cơ sở dữ liệu giống một file Excel có nhiều sheet

**Cơ sở dữ liệu (CSDL, tiếng Anh: database)** là nơi cất dữ liệu lâu dài. Tắt máy rồi bật lại, dữ liệu vẫn còn.

Hãy tưởng tượng CSDL là **một file Excel**:

| Excel | CSDL | Ví dụ |
|---|---|---|
| Một **sheet** | Một **bảng** (table) | bảng `Post` chứa bài đăng |
| Một **cột** | Một **trường** (field/column) | cột `title` (tiêu đề), `birth_year` (năm sinh) |
| Một **dòng** | Một **bản ghi** (record/row) | bài đăng số 12 |

Bảng `Post` trông như sau:

| id | title | martyr_name | birth_year | author_id | review_status |
|---|---|---|---|---|---|
| 12 | Tìm mộ chú An | Nguyễn Văn An | 1950 | 3 | pending |
| 13 | Biết mộ ở Trường Sơn | Lê Văn Bình | | 5 | approved |

Khác Excel ở chỗ: mỗi cột có **kiểu dữ liệu cố định**. `birth_year` chỉ chứa số, không cho gõ chữ vào. Nhờ vậy dữ liệu luôn sạch.

---

## 2.2. Khoá chính (id): số chứng minh thư của mỗi dòng

Mỗi dòng có một cột `id`, là số **không trùng** với dòng nào khác. Nó gọi là **khoá chính** (primary key). Cột này do CSDL tự tăng: 1, 2, 3, … Khi nói "bài số 12" tức là dòng có `id = 12`.

---

## 2.3. Khoá ngoại: "trỏ sang" dòng ở bảng khác

Bài số 12 do ai viết? Thay vì chép cả tên, email người viết vào bảng `Post`, ta chỉ ghi **số id của người viết**: `author_id = 3`. Muốn biết người số 3 là ai thì sang bảng `User` tìm dòng `id = 3`.

Cột `author_id` như vậy gọi là **khoá ngoại** (foreign key): một cột **trỏ** sang một dòng ở bảng khác.

**Vì sao không chép tên luôn?** Bà Lan đổi tên hiển thị thì chỉ cần sửa **một chỗ** trong bảng người dùng. Mọi bài của bà tự hiện tên mới.

### Ba kiểu quan hệ
| Kiểu | Nghĩa | Ví dụ trong dự án |
|---|---|---|
| **1 – 1** | Mỗi A đúng một B | Mỗi `User` có đúng một `Profile` (hồ sơ: tên hiển thị, số điện thoại, vai trò) |
| **1 – nhiều** | Một A có nhiều B | Một `User` viết nhiều `Post`; một `Post` có nhiều `Comment` |
| **nhiều – nhiều** | Nhiều A gắn với nhiều B | Một `User` thuộc nhiều nhóm quyền (`Group`); một nhóm có nhiều người |

---

## 2.4. Các bảng của dự án (nhìn từ trên xuống)

Phần "mạng xã hội", file [backend/community/models.py](../backend/community/models.py):

| Bảng | Chứa gì |
|---|---|
| `User` | Tài khoản: email, mật khẩu đã mã hoá. Bảng này Django có sẵn |
| `Profile` | Tên hiển thị, số điện thoại (riêng tư), vai trò (thân nhân, cựu chiến binh…), thời điểm đồng ý điều khoản |
| `Post` | Bài đăng: loại bài, tiêu đề, thông tin liệt sĩ, trạng thái kiểm duyệt |
| `PostImage` | Ảnh của bài (một bài nhiều ảnh) |
| `Comment` | Bình luận, có thể trả lời một bình luận khác |
| `Report` | Báo cáo vi phạm |
| `Block` | Ai chặn ai |
| `Notification` | Thông báo gửi cho người dùng |

Phần "xử lý dữ liệu", file [backend/matching/models.py](../backend/matching/models.py):

| Bảng | Chứa gì |
|---|---|
| `MartyrRecord` | Bản ghi liệt sĩ lấy từ nguồn ngoài (CSV, Excel): khoảng 600.000 dòng, kèm **nguồn gốc** (lấy từ đâu, ai cung cấp) |
| `MatchItem` | "Phiếu so khớp": bản tóm tắt đã chuẩn hoá của một bài hoặc một bản ghi (Bài 7) |
| `MatchPair` | Một **cặp** có thể là cùng một người, kèm điểm số (Bài 7) |
| `Case` | Hồ sơ một liệt sĩ: gom các bài và bản ghi đã xác nhận là cùng một người |
| `Extraction` | Kết quả đọc thông tin từ văn bản tự do (Bài 8) |
| `AuditLog` | Nhật ký: ai đã làm gì, lúc nào |
| `JobState` | "Sổ ghi chú" của hệ thống: lần quét gần nhất, cấu hình app… |

---

## 2.5. Chỉ mục (index): mục lục của cuốn sách

Tìm chữ "Nguyễn Văn An" trong một cuốn sách 600.000 trang **không có mục lục** thì phải lật từng trang. Có **mục lục xếp theo vần** thì mở thẳng tới đúng trang.

**Chỉ mục** (index) chính là mục lục đó. Đánh dấu một cột là có chỉ mục thì CSDL xây sẵn "mục lục" cho cột ấy, và tìm theo cột đó rất nhanh.

Dự án đặt chỉ mục trên các cột hay dùng để tìm: họ tên (`full_name`), tên đã chuẩn hoá (`norm_name`), tên gọi (`given_name`), năm sinh… Nhờ vậy tìm trong 600.000 dòng chỉ mất khoảng 0,2 giây.

Cái giá: mỗi lần thêm hay sửa dữ liệu, CSDL phải cập nhật cả mục lục, nên ghi chậm hơn một chút. Vì vậy chỉ đặt chỉ mục ở cột thật sự hay tìm.

---

## 2.6. Giao dịch (transaction): "tất cả hoặc không gì cả"

Ví dụ chuyển tiền: trừ tiền tài khoản A, rồi cộng tiền tài khoản B. Nếu mất điện **giữa hai bước**, tiền biến mất. Giải pháp: gói hai bước thành một **giao dịch**. Hoặc cả hai bước thành công, hoặc cả hai bị huỷ như chưa từng làm.

Trong dự án, khi kiểm duyệt viên **duyệt một cặp khớp**, hệ thống phải làm nhiều việc liền nhau: đổi trạng thái cặp, tạo hồ sơ (`Case`), gắn hai bên vào hồ sơ, ghi nhật ký. Các việc này được gói trong giao dịch (`@transaction.atomic` trong [services.py](../backend/matching/services.py)), nên không bao giờ bị dở dang nửa chừng.

---

## 2.7. Ràng buộc (constraint): luật mà CSDL tự canh

CSDL có thể tự từ chối dữ liệu sai luật. Hai ví dụ trong dự án:
- `unique_together = ("source", "source_ref")` trong `MartyrRecord`: trong cùng một nguồn, **mã bản ghi không được trùng**. Nhập lại cùng file thì không bị nhân đôi.
- `CheckConstraint(item_a < item_b)` trong `MatchPair`: cặp (A, B) và cặp (B, A) là một. Luật này bắt luôn lưu số nhỏ trước, nên mỗi cặp chỉ có **một** dòng.

---

## 2.8. SQLite và PostgreSQL

Có nhiều phần mềm CSDL. Dự án dùng hai loại:

| | SQLite | PostgreSQL |
|---|---|---|
| Là gì | CSDL nằm gọn trong **một file** (`backend/db.sqlite3`, khoảng 600 MB) | Phần mềm CSDL **chạy riêng**, mạnh |
| Dùng khi | Chạy thử trên máy cá nhân, không cần cài gì | Chạy thật trên máy chủ |
| Ưu điểm | Đơn giản | Nhiều người dùng cùng lúc tốt; có tiện ích `pg_trgm` để tìm tên gần giống (Bài 7) |

Code **không phải sửa gì** khi đổi giữa hai loại này, nhờ ORM (mục tiếp theo).

---

## 2.9. ORM: nói chuyện với CSDL bằng Python thay vì SQL

CSDL hiểu một ngôn ngữ tên là **SQL**. Ví dụ "lấy các bài đã duyệt":
```sql
SELECT * FROM community_post WHERE review_status = 'approved';
```
Viết SQL bằng tay vừa dài vừa dễ sai. **ORM** (Object-Relational Mapping) cho phép viết bằng Python:
```python
Post.objects.filter(review_status="approved")
```
Django tự dịch dòng Python này sang SQL.

Lợi ích của ORM:
1. Code ngắn, dễ đọc.
2. Đổi SQLite sang PostgreSQL không phải sửa code.
3. **Chống tấn công SQL injection**. Kẻ xấu có thể gõ vào ô tìm kiếm một đoạn kiểu `'; DROP TABLE …` để chèn lệnh phá hoại vào câu SQL. ORM luôn coi dữ liệu người dùng gõ là **dữ liệu**, không bao giờ coi là **lệnh**.

---

## 2.10. Đọc một model từng dòng

Trong Django, mỗi bảng được viết thành một **lớp Python** gọi là **model**. Đây là một phần của bảng `Post` ([community/models.py](../backend/community/models.py)):

```python
class Post(models.Model):                       # khai báo bảng Post
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="posts")
    kind = models.CharField("loại bài", max_length=12, choices=Kind.choices)
    title = models.CharField("tiêu đề", max_length=200)
    body = models.TextField("nội dung", blank=True)
    birth_year = models.PositiveSmallIntegerField("năm sinh", null=True, blank=True)
    review_status = models.CharField(..., default=ReviewStatus.PENDING, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)
```

Giải thích từng dòng:
- `author = models.ForeignKey(User, ...)`: cột **khoá ngoại** trỏ tới người viết.
  - `on_delete=models.CASCADE`: **xoá người dùng thì xoá luôn bài của họ** (như domino đổ). Đây chính là cách dự án thực hiện "quyền được xoá dữ liệu" theo Nghị định 13/2023.
  - `related_name="posts"`: từ một người dùng, viết `user.posts` để lấy mọi bài của họ.
- `kind = models.CharField(..., choices=Kind.choices)`: cột chữ, chỉ nhận các giá trị trong danh sách (`seeking` = tìm mộ, `providing` = cung cấp thông tin).
- `title = models.CharField(max_length=200)`: chữ ngắn, tối đa 200 ký tự.
- `body = models.TextField(blank=True)`: chữ dài, được để trống.
- `birth_year = ...PositiveSmallIntegerField(null=True, blank=True)`: số nguyên dương nhỏ. `null=True` cho phép CSDL để trống, `blank=True` cho phép form bỏ trống. Cần cả hai vì người dùng thường không nhớ năm sinh.
- `review_status = ...(default=ReviewStatus.PENDING, db_index=True)`: trạng thái kiểm duyệt, mặc định là "chờ duyệt", có chỉ mục vì kiểm duyệt viên hay lọc theo cột này.
- `created_at = DateTimeField(auto_now_add=True)`: tự ghi thời điểm **tạo**.
- `updated_at = DateTimeField(auto_now=True)`: tự ghi thời điểm **sửa gần nhất**. Cột này rất quan trọng cho việc "chỉ xử lý cái mới" (Bài 9).

### Model còn biết tự làm việc trước khi lưu
Cũng trong `Post`:
```python
def save(self, *args, **kwargs):
    text = self.full_text()                              # gộp mọi ô chữ của bài
    self.search_text = " " + norm(text + " " + years) + " "  # bản không dấu để tìm kiếm (Bài 6)
    hits = scam_hits(self.title + " " + self.body)       # dò từ khoá lừa đảo
    self.scam_flag = self.scam_flag or bool(hits)        # có thì gắn cờ
    super().save(*args, **kwargs)                        # rồi mới lưu thật vào CSDL
```
Nghĩa là: **mỗi lần lưu bài**, hệ thống tự làm hai việc: tạo bản không dấu để tìm kiếm, và dò từ khoá lừa đảo. Không ai phải nhớ gọi riêng hai việc này.

---

## 2.11. Migration: bản vẽ sửa nhà

Khi thêm một cột mới vào model (ví dụ cột `row_hash`), CSDL cũ chưa có cột đó. **Migration** là file mô tả "cần sửa cấu trúc bảng thế nào", giống bản vẽ sửa nhà. Các file nằm ở `backend/community/migrations/` và `backend/matching/migrations/`, đánh số `0001`, `0002`, …

Lệnh `python manage.py migrate` đọc các bản vẽ chưa làm và sửa CSDL theo đúng thứ tự.

---

## Tự kiểm tra

1. Bảng, cột, dòng tương ứng với gì trong Excel?
2. Khoá ngoại là gì? Cho một ví dụ trong dự án.
3. Chỉ mục giúp gì? Cái giá của nó là gì?
4. `on_delete=CASCADE` liên quan gì tới Nghị định 13/2023?
5. Vì sao dùng ORM thay vì viết SQL?

<details>
<summary>Đáp án</summary>

1. Bảng = sheet, cột = cột, dòng = dòng.
2. Cột trỏ sang một dòng ở bảng khác. Ví dụ `Post.author` trỏ tới người viết trong bảng `User`.
3. Giúp tìm nhanh như mục lục sách. Cái giá: ghi dữ liệu chậm hơn một chút và tốn thêm chỗ lưu.
4. Xoá tài khoản thì bài, bình luận, thông báo của người đó tự xoá theo. Đó là quyền xoá dữ liệu cá nhân.
5. Code ngắn gọn, đổi loại CSDL không phải sửa code, và chống được SQL injection.
</details>

## Nói khi bảo vệ

> "Dữ liệu được lưu trong CSDL quan hệ. Khi chạy thử, em dùng SQLite; khi triển khai thì dùng PostgreSQL. Em dùng ORM của Django nên không phải viết SQL tay, và đổi giữa hai loại CSDL không phải sửa code. Các cột hay tìm như họ tên, năm sinh đều có chỉ mục nên tìm trong 600.000 bản ghi chỉ mất khoảng 0,2 giây. Các thao tác nhiều bước như duyệt cặp khớp được gói trong transaction để không bị dở dang."

⬅️ [Bài 1](01_web_hoat_dong.md) · ➡️ [Bài 3 – Python và Django](03_python_django.md)
