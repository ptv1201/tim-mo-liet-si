# Bài 7 – So khớp: máy chấm điểm "có phải cùng một người không"

Mục tiêu: đây là **phần quan trọng nhất** của đồ án. Học xong, bạn phải **tự tính tay** được điểm của một cặp và giải thích được từng con số. Hãy dành nhiều thời gian nhất cho bài này.

File chính: [matching/scoring.py](../backend/matching/scoring.py), [matching/pipeline.py](../backend/matching/pipeline.py).

---

## 7.1. Bài toán, nói bằng lời thường

Có hai tờ giấy:
- Tờ A (bài bà Lan): "Nguyễn Văn An, sinh 1950, hy sinh 1972, quê Nam Định".
- Tờ B (bản ghi trong danh sách mộ): "Nguyễn Văn An, sinh 1951, hy sinh 1972, quê Nam Định, an táng NTLS Trường Sơn".

Câu hỏi: **hai tờ có nói về cùng một người không?**

Con người nhìn sẽ nói "rất có thể, chỉ lệch năm sinh 1 năm". Ta cần dạy máy suy nghĩ tương tự, và làm việc đó với **600.000 tờ giấy**.

Trong ngành dữ liệu, bài toán này có tên là **Entity Resolution** (nhận diện thực thể) hay **Record Linkage** (liên kết bản ghi): tìm những bản ghi khác nhau cùng mô tả **một người thật**. Cách làm chuẩn gồm 4 bước, và dự án làm đúng 4 bước đó:

| Bước | Việc | Dự án làm ở đâu |
|---|---|---|
| 1 | **Chuẩn hoá**: đưa về một dạng chung | Bài 6 |
| 2 | **Tìm ứng viên**: chỉ chọn ra những tờ "có khả năng", không so với tất cả | Mục 7.3 |
| 3 | **Chấm điểm** từng cặp | Mục 7.4 – 7.6 |
| 4 | **Phân loại** theo ngưỡng điểm, rồi **người xem xét** | Mục 7.7 |

---

## 7.2. "Phiếu so khớp" (MatchItem)

Bài đăng và bản ghi có cấu trúc khác nhau: bài đăng có ô "tỉnh", "huyện", "xã" riêng; bản ghi chỉ có một ô "quê quán" viết liền. Để so được với nhau, máy lập cho **mỗi bài và mỗi bản ghi** một **phiếu so khớp** có **cùng mẫu**:

| Ô trên phiếu | Ví dụ (bài bà Lan) |
|---|---|
| `norm_name`: họ tên đã chuẩn hoá | `nguyen van an` |
| `given_name`: tên gọi | `an` |
| `aliases`: tên khác | `[]` |
| `birth_year`, `death_year`: năm sinh, năm hy sinh | `1950`, `1972` |
| `province_keys`: tỉnh mới | `\|ninh-binh\|` |
| `old_provinces`: tỉnh cũ | `["nam dinh"]` |
| `district`, `commune`: huyện, xã | `hai hau`, `` |
| `units`: đơn vị | `["e24"]` |
| `parents`: tên cha mẹ | `[]` |
| `cemetery`: nghĩa trang | `` |

Các hàm `upsert_item_for_post` và `upsert_item_for_record` lập phiếu. Với bài đăng, máy **ưu tiên ô form** người dùng điền. Ô nào trống thì lấy từ thông tin đọc được trong phần mô tả hoặc bình luận (Bài 8).

Phiếu còn có thêm:
- `version`: "dấu vân tay" (mã băm, Bài 8) của mọi ô trên phiếu. Nội dung đổi thì version đổi.
- `dirty` ("bẩn"): `True` nghĩa là phiếu vừa đổi, **cần so lại**.
- `active`: phiếu có tham gia so khớp không. Bài **chưa duyệt** thì `active = False`.

---

## 7.3. Tìm ứng viên (blocking): không so với cả 600.000

### Vì sao không so hết?
- So 1 bài với 600.000 mộ: 600.000 lần chấm điểm, **cho mỗi bài**.
- So mọi bản ghi với nhau để tìm trùng: khoảng 600.000 × 600.000 / 2 ≈ **180 tỷ** cặp. Không máy nào làm nổi trong thời gian chấp nhận được.

### Ý tưởng: chia "khối"
Ví dụ đời thường: tìm bạn cũ tên "An" trong một trường 3.000 học sinh. Bạn **không** hỏi từng người một, mà hỏi "lớp nào có bạn tên An?", rồi chỉ đến những lớp đó. Kỹ thuật này gọi là **blocking**: chỉ so với những bản ghi chung một "khối" (ví dụ cùng tên gọi).

### Dự án dùng **nhiều kênh** tìm ứng viên (`find_candidates`)
Với bài bà Lan, máy tìm ứng viên qua các kênh sau. Mỗi kênh có **giới hạn số lượng** lấy ra:

| Kênh | Điều kiện | Lấy tối đa |
|---|---|---|
| 1 | Trùng **nguyên họ tên** "nguyen van an" | 2.000 |
| 2 | Cùng **tên gọi** "an" **và** cùng tỉnh | 500 |
| 3 | Cùng tên gọi **và** năm hy sinh trong khoảng 1970–1974 (lệch ±2) | 500 |
| 4 | Cùng tên gọi **và** năm sinh trong khoảng 1948–1952 | 500 |
| 5 | Chỉ cùng tên gọi (dự phòng) | 200 |
| 6 | Cùng tỉnh **và** năm sinh lệch ±2 | 500 |
| 7 | (Chỉ trên PostgreSQL) Tên **gần giống** theo trigram | 100 |

Máy lấy **hợp** của tất cả các kênh (gộp lại, bỏ trùng). Kết quả thường còn vài trăm ứng viên, thay vì 600.000.

**Vì sao nhiều kênh, mỗi kênh một giới hạn?** "Nguyễn Văn An" là tên rất phổ biến, có thể có hàng nghìn người. Nếu chỉ có một kênh "cùng tên, lấy 500", máy có thể lấy 500 người ngẫu nhiên và **bỏ sót đúng người cần tìm**. Có thêm kênh "cùng tên + cùng tỉnh" và "cùng tên + năm gần" thì người đúng gần như chắc chắn lọt vào.

Các kênh chạy nhanh vì các cột `norm_name`, `given_name`, `birth_year`, `province_keys` đều có **chỉ mục** (Bài 2).

### Trigram là gì? (kênh 7)
Tách một chuỗi thành các cụm **3 ký tự liền nhau**:
```
"nguyen" → "ngu", "guy", "uye", "yen"
"nguyn"  → "ngu", "guy", "uyn"          (gõ thiếu chữ "e")
```
Hai chuỗi có nhiều cụm chung thì giống nhau. "nguyen" và "nguyn" chung 2 cụm ("ngu", "guy"), nên vẫn được coi là gần giống. Cách này **chịu được lỗi gõ sai**. PostgreSQL có sẵn tiện ích `pg_trgm` để tính rất nhanh.

### Riêng bản ghi với bản ghi
Khi so hai bản ghi nguồn với nhau, mục đích chỉ là **phát hiện trùng** (cùng một liệt sĩ được hai người khai báo). Máy thu hẹp hơn nữa: cùng tên gọi **và** năm hy sinh lệch tối đa 1 năm.

---

## 7.4. Đo độ giống của từng ô

Mỗi ô trên phiếu cho ra một **độ giống** từ 0 (khác hẳn) đến 1 (giống hệt).

### a) Họ tên: luật riêng cho tên Việt (`_one_name_sim`)
**Bước 1 – đo độ giống chữ.** Thư viện **RapidFuzz** đo độ giống bằng **khoảng cách Levenshtein**: số lần **thêm, xoá hoặc sửa một ký tự** ít nhất để biến chuỗi này thành chuỗi kia.
- "an" → "anh": thêm 1 chữ "h" → khoảng cách 1.
- "nguyen van an" → "nguyen an": xoá "van " (4 ký tự) → khoảng cách 4.

Hàm `fuzz.ratio` đổi khoảng cách thành điểm 0–100:
```
ratio = 100 × (1 − khoảng cách / tổng độ dài hai chuỗi)
"nguyen van an" (13 ký tự) và "nguyen an" (9 ký tự): 100 × (1 − 4/22) ≈ 81,8
```

**Bước 2 – áp luật tên Việt** (họ + đệm + tên):
1. **Cùng họ, cùng tên**, chỉ khác hoặc thiếu đệm → ít nhất **0,85**. Ví dụ "nguyen van an" và "nguyen an": 0,818 được nâng lên 0,85.
2. **Tên (chữ cuối) khác nhau** → tối đa **0,5**. Ví dụ "nguyen van an" và "nguyen van anh" chỉ khác 1 chữ cái, nhưng là **hai tên khác nhau**.
3. **Họ khác nhau**, khi cả hai đều ghi đủ họ tên → tối đa **0,65**. Ví dụ "nguyen van an" và "le van an".
4. **Cùng họ, cùng tên nhưng khác tên đệm**, khi cả hai đều ghi tên đệm → tối đa **0,6** (luật M25). Ví dụ "nguyen van an" và "nguyen dinh an". Lý do: họ và tên chính của người Việt trùng rất nhiều (438 người tên "Nguyễn Văn An"), nên **tên đệm là phần phân biệt người**. Nếu một bên **không ghi** tên đệm, hoặc tên đệm lồng nhau ("Văn Hữu" và "Hữu"), thì vẫn theo luật 1 (≥ 0,85).

Kết quả chạy thật:
```
nguyen van an  ~  nguyen an       → 0,85
nguyen van an  ~  nguyen van anh  → 0,5
nguyen van an  ~  le van an       → 0,65
nguyen van an  ~  nguyen dinh an  → 0,6
```

> Luật 4 được thêm sau khi đo hàng chờ thật: 118/208 cặp bài đăng chờ duyệt (57%) là khác tên đệm nhưng vẫn được 87–92 điểm. Sau khi thêm luật, con số này về 0.

Lưu ý: so **sau khi bỏ dấu**, nên "An" và "Ân" được coi là trùng. Đây là chủ đích: chịu được lỗi gõ dấu (người dùng gõ không dấu, nguồn ghi sai dấu). Các ô khác và người duyệt sẽ phân biệt tiếp.

### b) Năm sinh, năm hy sinh (`_year_sim`)
Hai loại năm có **độ tin cậy khác nhau** nên dùng hai bảng khác nhau:

| Lệch | 0 năm | 1 | 2 | 3 | 4 | 5 | hơn 5 |
|---|---|---|---|---|---|---|---|
| **Năm sinh** (luật M06) | 1,0 | 0,9 | 0,8 | 0,6 | 0,4 | 0,2 | 0 (mâu thuẫn) |

| Lệch | 0 năm | 1 | 2 | hơn 2 |
|---|---|---|---|---|
| **Năm hy sinh** (luật M26) | 1,0 | 0,8 | 0,4 | 0 (mâu thuẫn) |

- **Năm sinh** cho lệch tới 5 năm, vì nhiều thanh niên **khai tăng tuổi để được nhập ngũ**: hồ sơ quân đội ghi năm sinh sớm hơn thật 1–3 năm, trong khi người nhà nhớ năm thật. Ngoài ra còn tuổi mụ, nhầm âm lịch – dương lịch.
- **Năm hy sinh** chặt hơn, vì nó có ở 80–100% bản ghi và chỉ lệch khi ghi theo ngày báo tử hoặc nhầm năm.

### c) Tỉnh (`_province_sim`)
- Không có tỉnh mới chung → **0**.
- Có tỉnh mới chung, **nhưng** cả hai đều biết tỉnh cũ và tỉnh cũ khác nhau → **0,3** (trường hợp Thái Bình – Hưng Yên, Bài 6).
- Còn lại → **1,0**.

### d) Đơn vị (luật M13)
Máy đổi đơn vị về **mã** (Bài 6): E/F/D/C, quân khu `qk5`, binh trạm `bt14`, **Đoàn 559** `doan559` (kể cả ô chỉ ghi "559"), huyện đội `hd:vinh linh`, **hòm thư** "HT 810 860 A10 S21 Y27 C41" → `ht810`, `ht860`, `c41` và nguyên chuỗi.

- Có ít nhất một mã chung → **1,0**.
- **Cùng cấp** mà khác số (trung đoàn 9 và trung đoàn 66) → **0**, và tính là mâu thuẫn.
- **Khác cấp** (trung đoàn 24 và sư đoàn 304) → **không so được** (`None`), không cộng không trừ: trung đoàn 24 có thể thuộc sư đoàn 304.
- Khác số hòm thư không tính là mâu thuẫn: hòm thư thay đổi theo thời gian và chiến trường.

### e) Huyện, xã, cha mẹ, nghĩa trang
Dùng `token_set_ratio`: tách thành từng từ rồi so **tập hợp các từ**, không quan tâm thứ tự, bỏ qua từ thừa.

Riêng **nghĩa trang**: trước khi so, bỏ các từ chung như "nghĩa trang", "liệt sĩ", "NTLS", "quốc gia", "huyện", "xã"… Không bỏ thì "Nghĩa trang liệt sĩ Trường Sơn" và "Nghĩa trang liệt sĩ 211" sẽ trông giống nhau chỉ vì chung mấy chữ "nghĩa trang liệt sĩ".

### Ô bị thiếu
Nếu **một trong hai bên không có** thông tin ở ô đó (ví dụ bà Lan không biết nghĩa trang), ô đó được đánh dấu **"không có"** (`None`): **không cộng, không trừ**. Thiếu thông tin **không có nghĩa** là khác nhau.

---

## 7.5. Gộp thành điểm tổng: công thức 5 bước

### Trọng số: ô nào quan trọng hơn
| Ô | Họ tên | Tỉnh | Năm sinh | Năm hy sinh | Đơn vị | Huyện | Xã | Cha mẹ | Nghĩa trang |
|---|---|---|---|---|---|---|---|---|---|
| Trọng số | **35** | 15 | 10 | **15** | **15** | 5 | 5 | 5 | 5 |

Tổng các trọng số là 110. Tên quan trọng nhất (35). Tiếp theo là quê, năm hy sinh, đơn vị (15). Năm sinh chỉ 10 vì hay sai do khai tăng tuổi.

### Bước 1 – Chỉ giữ các ô cả hai bên đều có
Gọi tổng trọng số của các ô này là **W**.

### Bước 2 – Điểm thô (trung bình có trọng số)
```
điểm thô = Σ (trọng số × độ giống) / W          → ra số từ 0 đến 1
```

### Bước 3 – Hệ số độ phủ
Hồ sơ càng ít thông tin thì càng **kém chắc chắn**. Công thức:
```
độ phủ = 0,6 + 0,4 × min(1, W / 60)
```
- W ≥ 60 (đủ thông tin) → độ phủ = 1,0, không bị trừ.
- W = 35 (chỉ có tên) → 0,6 + 0,4 × 35/60 ≈ 0,833.

### Bước 4 – Điểm = 100 × điểm thô × độ phủ

### Bước 5 – Các "luật phanh" (giới hạn trên)
Đây là phần **chống khớp nhầm**, rất quan trọng:

| Luật | Điều kiện | Điểm tối đa |
|---|---|---|
| Phanh 1 | Độ giống tên < 0,70 | **40** |
| Phanh 2 | **Chỉ có** ô tên (hai bên không cùng có ô nào khác) | **45** |
| Phanh 3 | **Không có bằng chứng mạnh** (tỉnh, huyện, xã, đơn vị, cha mẹ, nghĩa trang giống ≥ 0,85) **và** có ít hơn 2 ô ngoài tên khớp (≥ 0,85) | **55** |
| Phanh 4 (M24) | Số **mâu thuẫn** (năm sinh lệch > 5, năm hy sinh lệch > 2, khác tỉnh, khác huyện, cùng cấp đơn vị khác số, khác cha mẹ; khác tỉnh cũ tính nửa) **không ít hơn** số bằng chứng mạnh | **55** |
| Phạt | Năm sinh lệch hơn 5 năm **hoặc** khác tỉnh hoàn toàn | **nhân 0,75** |

**Vì sao cần phanh 2 và phanh 3?** Trong danh sách 600.000 mộ có **hàng trăm** "Nguyễn Văn An", và khá nhiều người hy sinh năm 1972. Chỉ trùng tên, hoặc trùng tên và một năm, là **chưa đủ** để làm phiền kiểm duyệt viên. Cả hai mức 45 và 55 đều **dưới ngưỡng hàng chờ 60**.

---

## 7.6. Tính tay 4 ví dụ (số liệu chạy thật từ code)

Hãy cầm giấy bút tính lại từng ví dụ. Đây là phần nên trình bày trên bảng khi bảo vệ.

### Ví dụ 1 – Khớp tốt → **98,7 điểm, vào hàng chờ**
A: Nguyễn Văn An, sinh 1950, hy sinh 1972, quê Nam Định.
B: Nguyễn Văn An, sinh 1951, hy sinh 1972, quê Nam Định.

| Ô | Độ giống | Trọng số | Tích |
|---|---|---|---|
| Tên | 1,0 | 35 | 35 |
| Năm sinh (lệch 1) | 0,9 | 10 | 9 |
| Năm hy sinh | 1,0 | 15 | 15 |
| Tỉnh | 1,0 | 15 | 15 |
| **Tổng** | | **W = 75** | **74** |

- Điểm thô = 74 / 75 = 0,987.
- Độ phủ = 0,6 + 0,4 × min(1, 75/60) = 1,0.
- Điểm = 100 × 0,987 × 1,0 = **98,7**.
- Phanh: tên ≥ 0,7 ✓; có nhiều ô ✓; có bằng chứng mạnh (tỉnh = 1,0) ✓; không mâu thuẫn ✓ → không phanh.
- 98,7 ≥ 60 → **vào hàng chờ duyệt**.

### Ví dụ 2 – Chỉ trùng tên → **45 điểm, không vào hàng chờ**
A và B đều chỉ có "Nguyễn Văn An".
- W = 35; điểm thô = 1,0; độ phủ = 0,6 + 0,4 × 35/60 = 0,833 → 83,3.
- **Phanh 2** (chỉ có ô tên) → hạ xuống **45**.
- 45 < 60 → trạng thái `auto_low`, không hiện cho người duyệt.

### Ví dụ 3 – Tên + một năm → **55 điểm, không vào hàng chờ**
A và B đều có "Nguyễn Văn An, hy sinh 1972".
- W = 35 + 15 = 50; điểm thô = (35 + 15) / 50 = 1,0; độ phủ = 0,6 + 0,4 × 50/60 = 0,933 → **93,3**.
- Nhưng: không có bằng chứng mạnh, và chỉ 1 ô ngoài tên khớp (năm hy sinh) → **phanh 3** → **55**.
- Trông "giống 90%", nhưng máy vẫn **không** đưa vào hàng chờ. Đây là chủ đích thiết kế.

### Ví dụ 4 – Thái Bình và Hưng Yên → **55 điểm**
A: Nguyễn Văn An, hy sinh 1972, quê Thái Bình. B: Nguyễn Văn An, hy sinh 1972, quê Hưng Yên.
- Tỉnh mới đều là Hưng Yên, nhưng tỉnh cũ khác → độ giống tỉnh **0,3**.
- W = 35 + 15 + 15 = 65; điểm thô = (35 + 15 + 15 × 0,3) / 65 = 54,5 / 65 = 0,838; độ phủ = 1,0 → 83,8.
- Bằng chứng mạnh? Tỉnh chỉ 0,3 (< 0,85) → không. Số ô ngoài tên khớp: 1 → **phanh 3** → **55**.

### Ví dụ 5 – Khác tên đệm → **40 điểm**
A: Nguyễn **Văn** An, sinh 1950, hy sinh 1972, quê Nam Định. B: Nguyễn **Đình** An, cùng năm sinh, năm hy sinh, quê.
- Cùng họ, cùng tên, cả hai ghi tên đệm mà khác nhau → độ giống tên **0,6** (luật M25).
- W = 75; điểm thô = (35 × 0,6 + 10 + 15 + 15) / 75 = 61 / 75 = 0,813 → 81,3.
- Tên < 0,7 → **phanh 1** → **40**. Trước khi có luật M25, cặp này được khoảng 92 điểm và vào hàng chờ.

### Bảng tổng kết
| Ví dụ | Trước phanh | Sau phanh | Vào hàng chờ? |
|---|---|---|---|
| 1. Đủ thông tin, khớp | 98,7 | 98,7 | ✅ |
| 2. Chỉ tên | 83,3 | 45 | ❌ |
| 3. Tên + năm hy sinh | 93,3 | 55 | ❌ |
| 4. Khác tỉnh cũ | 83,8 | 55 | ❌ |
| 5. Khác tên đệm | 81,3 | 40 | ❌ |

Máy lưu lại **độ giống từng ô** (`score_breakdown`). Nhờ vậy màn hình duyệt tô màu được từng dòng (xanh ≥ 0,85, vàng ≥ 0,5, đỏ thấp hơn), và người duyệt **hiểu vì sao** máy cho điểm đó. Tính chất này gọi là **giải thích được** (explainable), một ưu điểm lớn so với để AI "đoán".

---

## 7.7. Ngưỡng: điểm bao nhiêu thì làm gì

Cài đặt trong [settings.py](../backend/config/settings.py):

| Điểm | Kết quả |
|---|---|
| < 30 | Không lưu cặp (quá thấp) |
| 30 – 59 | Lưu với trạng thái `auto_low`, không hiện |
| ≥ **60** | `pending`: vào **hàng chờ duyệt** |
| ≥ 50 | Khi chạy **Quét kỹ**, ngưỡng hạ xuống 50 để không bỏ sót |
| ≥ **85** (giữa hai bản ghi nguồn) | **Nghi trùng bản ghi** |

Để bị coi là nghi trùng, hai bản ghi nguồn còn phải thoả thêm: **cùng quê** (tỉnh = 1,0 hoặc huyện ≥ 0,85), **tên gần như giống hệt** (≥ 0,95), và **không xung đột huyện** (cả hai ghi huyện mà khác nhau thì không phải một người). Trên dữ liệu thật, máy tìm được khoảng **1.470 cặp nghi trùng**, khoảng 2/3 là cùng một người khai báo hai lần.

### Precision và Recall: hai thước đo
- **Precision** (độ chính xác): trong 100 cặp máy gợi ý, bao nhiêu cặp đúng?
- **Recall** (độ phủ): trong mọi cặp đúng thật sự, máy tìm ra được bao nhiêu?

Hai thước đo này **kéo co** nhau:
- Ngưỡng **cao** → máy chỉ gợi ý cặp rất chắc → precision cao, nhưng bỏ sót nhiều → recall thấp.
- Ngưỡng **thấp** → tìm được nhiều → recall cao, nhưng nhiều cặp sai → precision thấp.

Dự án **ưu tiên precision**: báo nhầm cho một gia đình liệt sĩ ("có thể đã tìm thấy mộ") gây tổn thương lớn. Để bù cho recall, có chế độ "Quét kỹ" với ngưỡng thấp hơn, và người duyệt xem lại.

Đo chất lượng bằng lệnh `evaluate_matching`: trên bộ 34 cặp có nhãn đạt F1 = 1,0 ở ngưỡng 60; trên 300 bài giả lập từ mộ thật tìm lại đúng mộ gốc 94,7% (xem bao_cao/BAO_CAO_TUAN.md). Hạn chế, nên tự nêu: **bộ cặp có nhãn do em tự viết** nên chủ yếu dùng làm test hồi quy; cần thêm quyết định của người duyệt thật để đo precision khách quan.

---

## 7.8. Không làm lại việc đã làm (`upsert_pair`)

Mỗi lần quét, máy **không chấm lại** những gì không đổi:
- Mỗi cặp lưu `version_a`, `version_b` (dấu vân tay hai phiếu) và `scorer_version` (phiên bản công thức, hiện là `score-v8`: thêm luật M24 mâu thuẫn, M25 tên đệm, M26 năm hy sinh; xem bao_cao/BAO_CAO_TUAN.md). Cả ba không đổi thì **giữ nguyên kết quả cũ**.
- Cặp đã `approved` hoặc `notified` thì **không bao giờ bị máy sửa**. Quyết định của người duyệt là cuối cùng.
- Cặp đã bị **từ chối** chỉ tự mở lại khi điểm mới **vượt ngưỡng và tăng ít nhất 10 điểm** (ví dụ ai đó bổ sung thông tin mới), kèm ghi chú "[Tự mở lại: điểm 50 → 70]".
- Mỗi cặp luôn lưu id nhỏ ở `item_a`, id lớn ở `item_b`, để cặp (A, B) và (B, A) không bị lưu hai lần.

Khi sửa công thức chấm điểm, chỉ cần đổi `SCORER_VERSION`, lượt quét sau sẽ tự chấm lại.

---

## 7.9. Toàn bộ một lượt quét (`pipeline.run`)

```
Admin bấm "Quét so khớp"
   │
   ▼
① sync_extractions: đọc thông tin từ các bài, bình luận MỚI hoặc VỪA SỬA (Bài 8)
   ▼
② lập lại phiếu so khớp cho các bài vừa động tới
   ▼
③ sync_records: lập phiếu cho các bản ghi mới (đa phần đã lập sẵn lúc nhập, Bài 9)
   ▼
④ process_dirty: với mỗi phiếu "bẩn" (dirty):
      tìm ứng viên → chấm điểm từng ứng viên → lưu cặp → đánh dấu phiếu "sạch"
   ▼
⑤ rerank_pending: nhờ AI nhận xét các cặp sát ngưỡng (nếu có bật AI, Bài 8)
   ▼
Kết quả: các cặp mới trong hàng chờ duyệt
```
Có hai chế độ:
- **Quét nhanh**: chỉ phiếu "bẩn" (mới hoặc vừa đổi).
- **Quét kỹ**: mọi **bài đăng** còn mở, ngưỡng 50. Không quét lại 600.000 mộ, vì bài đăng đã "tự tìm tới" các mộ qua kênh ứng viên.

Ngoài ra, nếu một phiếu đã thuộc **hồ sơ** (Case, Bài 5), máy dùng **hồ sơ gộp** của cả Case để so, nên có nhiều thông tin hơn.

---

## Tự kiểm tra

1. Kể 4 bước của Entity Resolution và chỗ dự án làm từng bước.
2. Vì sao phải tìm ứng viên trước, không so với cả 600.000?
3. "nguyen van an" và "nguyen van anh" được bao nhiêu điểm tên? Vì sao?
4. Ô bị thiếu ở một bên thì tính thế nào?
5. Tự tính: A và B đều là "Nguyễn Văn An, sinh 1950, hy sinh 1972, đơn vị E24". Điểm bao nhiêu? Có vào hàng chờ không?
6. Precision và recall là gì? Dự án ưu tiên cái nào, vì sao?

<details>
<summary>Đáp án</summary>

1. Chuẩn hoá (normalize.py, places.py) → tìm ứng viên (find_candidates) → chấm điểm (scoring.score) → phân loại theo ngưỡng và người duyệt (hàng chờ).
2. So hết thì quá nhiều phép tính (600.000 lần mỗi bài, 180 tỷ cặp nếu so bản ghi với nhau). Tìm ứng viên qua chỉ mục chỉ còn vài trăm.
3. Tối đa 0,5, vì tên (chữ cuối) khác nhau, An và Anh là hai tên khác.
4. Không cộng không trừ. Ô đó bị loại khỏi phép tính, nên W nhỏ lại.
5. Tên 1,0 × 35; năm sinh 1,0 × 10; năm hy sinh 1,0 × 10; đơn vị 1,0 × 10. W = 65, điểm thô = 1,0, độ phủ = 1,0 → 100. Có bằng chứng mạnh (đơn vị) → không phanh. **100 điểm, vào hàng chờ.**
6. Precision: trong số gợi ý, bao nhiêu % đúng. Recall: trong số cặp đúng, tìm được bao nhiêu %. Ưu tiên precision, vì gợi ý sai gây hy vọng giả cho thân nhân. Bù recall bằng quét kỹ và người duyệt.
</details>

## Nói khi bảo vệ

> "Bài toán so khớp là bài toán Entity Resolution, em làm theo 4 bước. Đầu tiên chuẩn hoá. Sau đó tìm ứng viên qua nhiều kênh có chỉ mục, như cùng họ tên, cùng tên gọi kèm năm hoặc tỉnh, để không phải so với cả 600.000 bản ghi. Tiếp theo chấm điểm từ 0 đến 100 theo trọng số: họ tên 35; tỉnh, năm hy sinh, đơn vị mỗi loại 15; năm sinh 10 vì hay sai do khai tăng tuổi. Cùng họ, cùng tên mà khác tên đệm thì coi là người khác. Ô bị thiếu thì không tính, và có hệ số độ phủ để hồ sơ ít thông tin không lên điểm cao. Em thêm các luật chặn: chỉ trùng tên tối đa 45 điểm, tên kèm một mốc năm tối đa 55 điểm, đều dưới ngưỡng 60 của hàng chờ, vì tên như Nguyễn Văn An có hàng trăm người. Điểm do code tính nên giải thích được từng trường, và người kiểm duyệt luôn là người quyết định."

⬅️ [Bài 6](06_chuan_hoa.md) · ➡️ [Bài 8 – Trích xuất và AI](08_trich_xuat_va_ai.md)
