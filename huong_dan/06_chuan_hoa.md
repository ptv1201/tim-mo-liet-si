# Bài 6 – Chuẩn hoá dữ liệu: bỏ dấu, tên tỉnh, đơn vị, tìm kiếm

Mục tiêu: hiểu vì sao "Liệt sĩ: Nguyễn Văn Hoạt" và "nguyen van hoat" được máy coi là một. Đọc được [matching/normalize.py](../backend/matching/normalize.py) và [community/search.py](../backend/community/search.py).

**Chuẩn hoá** là đưa mọi cách viết khác nhau về **một dạng chung** trước khi so sánh. Giống khi chấm bài thi, giáo viên không trừ điểm vì học sinh viết hoa hay viết thường.

---

## 6.1. Vì sao cần chuẩn hoá? Máy tính rất "cứng nhắc"

Với máy tính, ba chuỗi sau là **ba thứ khác nhau hoàn toàn**:
```
"Nguyễn Văn Hoạt"
"nguyen van hoat"
"Liệt sĩ:  Nguyễn  Văn Hoạt"
```
Chỉ khác một chữ hoa, một dấu, một dấu cách là máy đã coi là khác. Muốn máy hiểu ba chuỗi trên là một người, phải đưa cả ba về cùng một dạng: `nguyen van hoat`.

---

## 6.2. Bỏ dấu tiếng Việt: làm thế nào?

### Kiến thức nền: Unicode
Máy tính lưu mỗi chữ cái thành một **con số** theo một bảng chung toàn thế giới tên là **Unicode**. Chữ có dấu như "ễ" lưu được theo **hai cách**:
- **Cách gộp** (gọi là NFC): **một** ký tự "ễ".
- **Cách tách** (gọi là NFD): **ba** ký tự: "e" + "dấu mũ" + "dấu ngã".

Ý tưởng bỏ dấu: **tách chữ ra, rồi vứt các dấu đi**.

### Code từng bước
```python
def strip_accents(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")       # (1)
    text = unicodedata.normalize("NFD", text)              # (2)
    return "".join(ch for ch in text if unicodedata.category(ch) != "Mn")   # (3)
```
Thử với chữ "Đoàn Thị Hoạt":

| Bước | Làm gì | Kết quả |
|---|---|---|
| (1) | Đổi "đ"→"d", "Đ"→"D". **Phải làm riêng**, vì "đ" là một chữ cái riêng chứ không phải "d" thêm dấu, nên bước (2) không tách được | "Doàn Thị Hoạt" |
| (2) | Tách mỗi chữ có dấu thành chữ gốc + các dấu | "Doa`n Thi. Hoa.t" (minh hoạ: dấu nằm riêng) |
| (3) | Giữ lại các ký tự **không phải** dấu. `"Mn"` là loại "dấu đi kèm chữ" trong Unicode | "Doan Thi Hoat" |

### Hàm `norm`: chuẩn hoá đầy đủ
```python
def norm(text: str) -> str:
    text = strip_accents(text or "").lower()    # bỏ dấu, rồi đổi thành chữ thường
    text = _NON_WORD.sub(" ", text)             # ký tự không phải chữ/số → dấu cách
    return _SPACES.sub(" ", text).strip()       # nhiều dấu cách liền nhau → một; bỏ dấu cách hai đầu
```
Ví dụ chạy thật: `norm("Nguyễn Văn Hoạt")` → `"nguyen van hoat"`.

Nhờ hàm này, **người dùng gõ không dấu vẫn tìm được**, và các nguồn viết khác nhau vẫn so được với nhau.

---

## 6.3. Chuẩn hoá tên người

### Bỏ tiền tố: `norm_name`
Dữ liệu thật hay ghi: "Đ/c Nguyễn Huế", "Liệt sĩ: Cao Như Hà", "Ông Lê Văn Tám". Phần "Đ/c", "Liệt sĩ", "Ông" không phải tên. Hàm `norm_name` bỏ chúng đi:
```python
_NAME_PREFIXES = ("liet si ", "liet sy ", "ls ", "d c ", "dc ", "dong chi ", "ong ", "ba ", "chu ", "bac ", "anh ", "co ")
```
Hàm chạy **lặp lại** cho tới khi không còn tiền tố nào, vì có tên dính hai tiền tố liền nhau. Ví dụ chạy thật:
```
norm_name("Đ/c Liệt sĩ: Nguyễn Huế")  →  "nguyen hue"
```
(Sau `norm`, "Đ/c" thành "d c", nên trong danh sách có "d c ".)

### Lấy tên gọi: `given_name`
Tên người Việt có cấu trúc **HỌ – ĐỆM – TÊN**: "Nguyễn | Văn | An". Phần **tên** (chữ cuối) phân biệt người rõ nhất. Họ "Nguyễn" thì quá nhiều người trùng.
```python
def given_name(normalized_name: str) -> str:
    parts = normalized_name.split()      # tách theo dấu cách: ["nguyen", "van", "an"]
    return parts[-1] if parts else ""    # [-1] = phần tử cuối → "an"
```
Tên gọi được lưu riêng **có chỉ mục**, để tìm nhanh "mọi người tên An" (Bài 7).

### Tên gọi khác: `split_aliases`
"Nguyễn Văn An (tên gọi khác: Tư An, Út)" → danh sách `["tu an", "ut"]`. Hàm tách theo các dấu `,` `;` `/` `|` và các chữ "hoặc", "hay".

---

## 6.4. Biểu thức chính quy (regex): mẫu để tìm chữ

Phần lớn phần chuẩn hoá còn lại dùng **regex** (regular expression). Regex là một cách viết **mẫu** để máy tìm chữ khớp mẫu đó. Hãy coi nó như "tìm kiếm nâng cao".

Các ký hiệu cơ bản:

| Ký hiệu | Nghĩa | Ví dụ |
|---|---|---|
| `\d` | một chữ số | `\d\d` khớp "24" |
| `+` | một hoặc nhiều lần cái đứng trước | `\d+` khớp "24", "304" |
| `?` | có hoặc không | `\d+[a-z]?` khớp "24" và "24b" |
| `{8,10}` | từ 8 đến 10 lần | `\d{8,10}` |
| `\s` | dấu cách | |
| `\b` | **ranh giới từ** (đầu hoặc cuối một từ) | `\be24\b` không khớp với "be24x" |
| `(…)` | **nhóm bắt**: phần muốn lấy ra | `e(\d+)` lấy được "24" từ "e24" |
| `(?:…)` | nhóm nhưng không lấy ra | |
| `a\|b` | a hoặc b | `trung doan\|e` |
| `^` | đầu chuỗi | |

### Ví dụ 1 – Mã đơn vị: `unit_codes`
Người dùng ghi đơn vị đủ kiểu: "Trung đoàn 24", "E24", "e 24". Cần đưa tất cả về **một mã** `e24`.
```python
_UNIT_PATTERNS = [
    (re.compile(r"\b(?:trung doan|e)\s*(\d+[a-z]?)\b"), "e"),   # trung đoàn → e
    (re.compile(r"\b(?:su doan|f)\s*(\d+[a-z]?)\b"), "f"),      # sư đoàn → f
    (re.compile(r"\b(?:tieu doan|d)\s*(\d+[a-z]?)\b"), "d"),    # tiểu đoàn → d
    (re.compile(r"\b(?:quan doan|qd)\s*(\d+[a-z]?)\b"), "qd"),  # quân đoàn → qd
    (re.compile(r"\b(?:c|dai doi)\s*(\d+[a-z]?)\b"), "c"),      # đại đội → c
    ...
]
```
Đọc mẫu đầu tiên: "đầu một từ, chữ `trung doan` **hoặc** chữ `e`, có thể có dấu cách, rồi **lấy ra** một dãy số (có thể kèm một chữ cái), đến hết từ". Phần lấy ra ghép với tiền tố "e" thành mã.

Ví dụ chạy thật:
```
unit_codes("Trung đoàn 24, Sư đoàn 304, c2 d1")  →  {"e24", "f304", "c2", "d1"}
```
(Ký hiệu quân đội: E = trung đoàn, F = sư đoàn, d = tiểu đoàn, c = đại đội.)

### Ví dụ 2 – Năm hợp lệ
```python
_YEAR = re.compile(r"\b(18[89]\d|19\d\d|20[0-2]\d)\b")
```
Đọc: "một từ là **18** + (8 hoặc 9) + một số, **hoặc** **19** + hai số, **hoặc** **20** + (0, 1 hoặc 2) + một số". Tức là chỉ nhận năm **1880–2029**. Số "12345" hay "3000" bị bỏ qua.

### Ví dụ 3 – Che thông tin cá nhân: `redact_pii`
Trước khi gửi văn bản ra ngoài (cho AI, Bài 8), hệ thống **che** số điện thoại, email, số tài khoản, địa chỉ:
```python
_PHONE = re.compile(r"(?:\+?84|0)(?:[\s.\-]?\d){8,10}")
```
Đọc: "bắt đầu bằng `+84`, `84` hoặc `0`, sau đó là 8–10 chữ số, giữa các số có thể có dấu cách, chấm hoặc gạch ngang". Ví dụ chạy thật:
```
redact_pii("gọi 0912 345 678 hoặc a@b.vn")  →  "gọi [số điện thoại] hoặc [email]"
```

---

## 6.5. Tên tỉnh: cũ, mới và lịch sử

Đây là **điểm đặc thù** của đề tài, nên nói kỹ khi bảo vệ.

### Vấn đề
Quê liệt sĩ thường được ghi theo **tên thời đó**, nhưng tên tỉnh đã đổi nhiều lần:
- **1976–1997**: nhiều tỉnh gộp lại, ví dụ **Hà Nam Ninh** (= Hà Nam + Nam Định + Ninh Bình), **Nghệ Tĩnh** (= Nghệ An + Hà Tĩnh), **Hà Bắc** (= Bắc Ninh + Bắc Giang).
- **1997–2025**: 63 tỉnh.
- **Từ 2025**: sáp nhập còn **34** tỉnh. Ví dụ Nam Định và Hà Nam vào **Ninh Bình**; Thái Bình vào **Hưng Yên**.

Bà Lan ghi quê chú là "Hà Nam Ninh", còn bản ghi nhà nước ghi "Nam Định". Hai cách ghi này phải được hiểu là **có thể cùng một nơi**.

### Cách giải: bảng tra ([matching/places.py](../backend/matching/places.py))
- `PROVINCES`: 34 tỉnh mới, mỗi tỉnh một mã (ví dụ `"ninh-binh"`).
- `PROVINCE_ALIASES`: bảng tra **tên bất kỳ → (các) mã tỉnh mới**:
  ```python
  "nam dinh": "ninh-binh",   "ha nam": "ninh-binh",   "thai binh": "hung-yen",
  "ha nam ninh": {"ninh-binh"},   "nghe tinh": {"nghe-an", "ha-tinh"},   ...
  ```
- `OLD_PROVINCE_OF`: bảng tra **tên bất kỳ → (các) tỉnh cũ trước 2025**:
  ```python
  "ha nam ninh": {"ha nam", "nam dinh", "ninh binh"},   "nghe tinh": {"nghe an", "ha tinh"}
  ```

Kết quả chạy thật:
```
province_keys("Hà Nam Ninh")      →  {"ninh-binh"}                         (tỉnh mới)
old_province_keys("Hà Nam Ninh")  →  {"ha nam", "nam dinh", "ninh binh"}   (tỉnh cũ)
province_keys("Thái Bình")        →  {"hung-yen"}
old_province_keys("Thái Bình")    →  {"thai binh"}
```

### Chi tiết quan trọng: khớp tên **dài trước**
```python
for alias in sorted(PROVINCE_ALIASES, key=len, reverse=True):   # xếp tên dài lên trước
```
"Hà Nam Ninh" chứa chữ "Hà Nam" bên trong. Nếu khớp "Hà Nam" trước, máy sẽ hiểu sai là chỉ có tỉnh Hà Nam. Khớp tên dài trước thì "Hà Nam Ninh" được nhận đúng, và đoạn đó bị "gạch đi" để không khớp lại lần nữa.

### Vì sao cần cả tỉnh cũ? "So tỉnh cũ trước, tỉnh mới sau"
Thái Bình và Hưng Yên **từ 2025 đều là tỉnh Hưng Yên**. Nếu chỉ so tỉnh mới, một liệt sĩ quê Thái Bình sẽ bị coi là "cùng quê" với một liệt sĩ quê Hưng Yên. Nhưng **thời đó** đây là hai tỉnh khác nhau, nhiều khả năng là hai người khác nhau.

Vì vậy khi chấm điểm (Bài 7): **cùng tỉnh mới nhưng khác tỉnh cũ → chỉ được 0,3 điểm tỉnh** thay vì 1,0. Ngược lại, "Hà Nam Ninh" và "Nam Định" có tỉnh cũ chung ("nam dinh"), nên được tính là khớp.

### Tách quê quán: `parse_hometown` ([pipeline.py](../backend/matching/pipeline.py))
Tách "xã A, huyện B, tỉnh C" thành ba phần. Ví dụ chạy thật:
```
parse_hometown("xã Hải Bắc, huyện Hải Hậu, tỉnh Nam Định")  →  ("hai bac", "hai hau", "tinh nam dinh")
parse_hometown("Hải Hậu, Nam Định")                          →  ("",        "hai hau", "nam dinh")
```
Trường hợp thứ hai không ghi "huyện", nhưng hàm vẫn đoán đúng: **phần đứng ngay trước tên tỉnh thường là huyện**.

---

## 6.6. Tìm kiếm dùng kết quả chuẩn hoá thế nào

### Cột `search_text`
Mỗi bài đăng và mỗi bản ghi có thêm một cột ẩn `search_text`: **toàn bộ chữ** của nó (tên, quê, đơn vị, nơi hy sinh, nghĩa trang, **di vật**, **lời kể**…), đã bỏ dấu, có **thêm dấu cách ở hai đầu**. Cột này tự tạo lại mỗi lần lưu (Bài 2, hàm `save`). Ví dụ:
```
" tim mo chu an nguyen van an hai hau nam dinh e24 bi dong khac ten 1950 1972 "
```

### Tìm theo đầu từ ([search.py](../backend/community/search.py))
```python
for token in q.split()[:8]:                                  # tối đa 8 từ khoá
    qs = qs.filter(search_text__contains=" " + token)        # phải chứa " " + từ khoá
```
Vì sao phải thêm dấu cách trước từ khoá? Để chỉ khớp **từ bắt đầu bằng** từ khoá:
- Tìm "hoat" → khớp " **hoat**" trong "nguyen van hoat" ✓
- Nhưng **không** khớp "t**hoat**" (Thoát), vì trước "hoat" trong "thoat" là chữ "t", không phải dấu cách ✓

Mỗi từ khoá phải xuất hiện (điều kiện "và"), nên gõ nhiều từ thì kết quả càng hẹp.

### Xếp hạng
- Kết quả mà cụm từ tìm **nằm ngay đầu** (thường là họ tên) được xếp lên trước.
- Trên PostgreSQL có thêm **độ giống trigram** (Bài 7) để xếp các kết quả gần giống.

### Lọc theo tỉnh
Người dùng chọn một tỉnh **mới**, ví dụ Ninh Bình. Hệ thống tự tìm **mọi tên cũ** thuộc tỉnh đó (Ninh Bình, Nam Định, Hà Nam, Hà Nam Ninh…) và lấy bản ghi chứa bất kỳ tên nào trong số đó.

---

## Tự kiểm tra

1. Vì sao phải đổi "đ" thành "d" riêng, trước khi tách dấu?
2. `norm_name("Liệt sĩ: Lê Văn Tám")` cho ra gì?
3. `given_name` lấy phần nào của tên? Vì sao?
4. Vì sao phải khớp "Hà Nam Ninh" trước "Hà Nam"?
5. Thái Bình và Hưng Yên: cùng hay khác tỉnh mới? Cùng hay khác tỉnh cũ? Máy cho bao nhiêu điểm tỉnh?
6. Vì sao tìm "hoat" không ra "Thoát"?

<details>
<summary>Đáp án</summary>

1. "đ" là một chữ cái riêng, không phải "d" thêm dấu, nên phép tách dấu không biến nó thành "d" được.
2. `"le van tam"`.
3. Chữ cuối (tên gọi). Tên phân biệt người rõ nhất; họ thì rất nhiều người trùng.
4. "Hà Nam Ninh" chứa "Hà Nam". Khớp "Hà Nam" trước sẽ hiểu sai là chỉ có tỉnh Hà Nam.
5. Cùng tỉnh mới (Hưng Yên), khác tỉnh cũ. Máy cho 0,3 thay vì 1,0.
6. Vì tìm theo " " + từ khoá, tức là phải ở đầu một từ. Trong "thoat", trước "hoat" là chữ "t".
</details>

## Nói khi bảo vệ

> "Trước khi so sánh, mọi dữ liệu được chuẩn hoá: bỏ dấu tiếng Việt bằng cách tách Unicode dạng NFD rồi loại bỏ các dấu, đổi chữ thường, bỏ tiền tố như 'Đ/c', 'Liệt sĩ'. Đơn vị quân đội được đưa về mã chuẩn như E24, F304 bằng biểu thức chính quy. Điểm đặc thù là địa danh: em xây bảng ánh xạ 63 tỉnh cũ và các tỉnh lịch sử như Hà Nam Ninh, Nghệ Tĩnh sang 34 tỉnh sau sáp nhập 2025. Em giữ cả tỉnh cũ để không gộp nhầm, ví dụ Thái Bình và Hưng Yên nay chung một tỉnh nhưng thời đó là hai nơi khác nhau."

⬅️ [Bài 5](05_nghiep_vu.md) · ➡️ [Bài 7 – So khớp](07_so_khop.md)
