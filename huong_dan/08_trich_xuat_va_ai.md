# Bài 8 – Trích xuất thông tin từ văn bản, và dùng AI có kiểm soát

Mục tiêu: hiểu máy "đọc" phần mô tả tự do của bài đăng thế nào; hiểu mã băm (hash); hiểu khi nào hệ thống gọi AI (DeepSeek) và vì sao rất hạn chế.

File chính: [matching/extract.py](../backend/matching/extract.py), [matching/llm.py](../backend/matching/llm.py).

---

## 8.1. Vấn đề: thông tin nằm trong câu văn

Bài đăng có hai phần:
- **Ô form**: Họ tên, Năm sinh, Quê… Máy đọc thẳng được.
- **Mô tả tự do**: người dùng viết như kể chuyện. Ví dụ:
  > "Gia đình tôi tìm mộ liệt sĩ Nguyễn Văn An, sinh năm 1950, quê Hải Hậu, Nam Định, hy sinh năm 1972, đơn vị E24 F304."

Nhiều người **không điền ô form** mà viết hết vào mô tả, nhất là các bài lấy từ Facebook. Máy phải tự "đọc" câu văn và rút ra: tên = Nguyễn Văn An, sinh = 1950, quê = Hải Hậu, Nam Định… Việc này gọi là **trích xuất thông tin** (information extraction).

---

## 8.2. Tầng 1: luật và regex (miễn phí, luôn chạy)

Hàm `rule_extract` dùng **regex** (Bài 6) để tìm các mẫu câu quen thuộc:

| Thông tin | Mẫu tìm | Ví dụ khớp |
|---|---|---|
| Tên | sau chữ "liệt sĩ", "tên là", "họ tên", "bác", "chú", "ông" là 2–5 chữ viết hoa đầu | "liệt sĩ **Nguyễn Văn An**" |
| Năm sinh | sau "sinh", "sn", "năm sinh" là một năm 4 chữ số | "sinh năm **1950**" |
| Năm hy sinh | sau "hy sinh", "hi sinh", "mất", "tử trận" | "hy sinh năm **1972**" |
| Quê | sau chữ "quê" hoặc "quê quán"; **dừng lại** khi gặp "hy sinh", "nhập ngũ", "sinh năm", "đơn vị" hoặc dấu chấm | "quê **Hải Hậu, Nam Định**" |
| Nghĩa trang | cụm bắt đầu bằng "nghĩa trang" | "**nghĩa trang Trường Sơn**" |
| Đơn vị | `unit_codes` (Bài 6) | "**E24 F304**" |
| Tỉnh | `province_keys` (Bài 6) | |

Kết quả chạy thật với câu ví dụ ở trên:
```python
{'name': 'Nguyễn Văn An', 'birth_year': 1950, 'death_year': 1972,
 'hometown': 'Hải Hậu, Nam Định', 'units': ['e24', 'f304'], 'provinces': ['ninh-binh']}
```

### Chặn bắt nhầm tên: `plausible_name`
Mẫu "chữ viết hoa đầu" có thể bắt nhầm "Tỉnh Kon Tum", "Gia Đình", "Nghĩa Trang". Vì vậy cụm bắt được chỉ được nhận là tên khi:
1. có 2–5 chữ, mỗi chữ viết hoa đầu;
2. **chữ đầu là một họ Việt phổ biến** (Nguyễn, Trần, Lê, Phạm…, danh sách `VN_SURNAMES`);
3. không chứa các cụm như "nghĩa trang", "sư đoàn", "tỉnh", "huyện", "gia đình"…

Ngoài ra, mẫu tên **không được vắt qua dòng mới**, để không ghép nhầm tên ở cuối dòng này với chữ ở đầu dòng sau.

### Lọc văn bản không liên quan: `is_relevant`
Bình luận kiểu "Cảm ơn ạ", "Xin chia buồn cùng gia đình", "Up" không chứa thông tin gì. Máy bỏ qua những văn bản:
- quá ngắn (dưới 12 ký tự), hoặc
- khớp mẫu "xã giao" (cảm ơn, chia buồn, thành kính phân ưu…), hoặc
- không có từ khoá liên quan nào (liệt sĩ, hy sinh, nghĩa trang, mộ, quê, đơn vị…), không có năm, không có mã đơn vị.

---

## 8.3. Gộp với ô form: ô form luôn thắng

Khi lập phiếu so khớp (Bài 7), máy lấy thông tin theo thứ tự ưu tiên:
1. **Ô form người dùng điền**: luôn được ưu tiên, vì người dùng chủ động ghi.
2. Thông tin **trích từ mô tả**: chỉ điền vào ô còn trống.
3. Thông tin **trích từ bình luận** của bài: ví dụ có người bình luận "liệt sĩ thuộc đơn vị E24". Chỉ điền ô còn trống; riêng đơn vị thì được **cộng thêm**.

---

## 8.4. Mã băm (hash): dấu vân tay của nội dung

### Là gì?
**Hàm băm** biến một nội dung bất kỳ (một câu, một bài, cả một file) thành một **chuỗi cố định 64 ký tự**. Dự án dùng hàm **SHA-256**:
```
SHA-256("Tìm mộ chú An")   → "3a7bd3e2…"  (64 ký tự)
SHA-256("Tìm mộ chú Ân")   → "f19c08aa…"  (khác hẳn, dù chỉ khác 1 chữ)
```
Ba tính chất cần nhớ:
1. **Cùng nội dung → luôn cùng mã.**
2. **Khác dù một ký tự → mã khác hẳn.**
3. Từ mã **không suy ngược** ra được nội dung.

Giống **dấu vân tay**: muốn biết hai người có phải một không, chỉ cần so dấu vân tay, không cần so cả người.

### Dùng để làm gì trong dự án?
Để biết **"nội dung có đổi không"** mà **không phải** lưu và so toàn bộ văn bản. Dự án dùng ở 3 chỗ:

| Mã băm | Băm cái gì | Để làm gì |
|---|---|---|
| `content_hash` | Tiêu đề + nội dung bài | Không trích xuất lại bài chưa đổi |
| `MatchItem.version` | Mọi ô trên phiếu so khớp | Không chấm điểm lại cặp chưa đổi (Bài 7) |
| `row_hash` | Mọi cột của một dòng file nguồn | Nạp lại file thì bỏ qua dòng chưa đổi (Bài 9) |

### Bộ nhớ đệm trích xuất (bảng `Extraction`)
```python
def _extract_one(source_type, source_id, text, version, allow_llm=True):
    h = content_hash(text)                                    # dấu vân tay của nội dung
    ex = Extraction.objects.filter(source_type=..., source_id=...).first()
    if ex and ex.content_hash == h and ex.extractor_version == version:
        return ex, False                                      # đã trích rồi, nội dung không đổi → dùng lại
    entities, used_llm, relevant = extract_text(text, allow_llm=allow_llm)   # trích mới
    ... lưu lại cùng mã băm và phiên bản ...
```
- `extractor_version` là **phiên bản bộ luật** (hiện `rules-v6`). Khi lập trình viên cải tiến luật, chỉ cần tăng lên `rules-v7`, lượt quét sau sẽ tự trích lại mọi bài.
- Nhờ bộ nhớ đệm này, **mỗi nội dung chỉ trích một lần**. Đặc biệt quan trọng khi có dùng AI, vì mỗi lần gọi AI tốn tiền.

---

## 8.5. Tầng 2: AI (DeepSeek), tuỳ chọn và rất hạn chế

### Kiến thức nền về AI ngôn ngữ (LLM)
- **LLM** (Large Language Model, mô hình ngôn ngữ lớn) là chương trình AI đã "đọc" một lượng văn bản khổng lồ. Ta đưa văn bản vào, nó viết văn bản trả lời. ChatGPT là một LLM. **DeepSeek** là một LLM khác, giá rẻ.
- Dự án gọi DeepSeek qua **API** (Bài 1): gửi một request qua Internet, nhận câu trả lời.
- **Prompt**: nội dung gửi cho AI. Gồm hai phần:
  - **System prompt** (lời dặn hệ thống): "Bạn là công cụ trích xuất… chỉ trả về JSON… không có thì để null, KHÔNG đoán." Phần này **cố định**.
  - **User message**: văn bản bài đăng cần đọc.
- **Token**: AI không đọc từng chữ mà đọc từng "mẩu", mỗi mẩu khoảng một phần của một từ. **Chi phí tính theo số token** đưa vào và nhận về.
- **temperature = 0**: bảo AI luôn chọn câu trả lời "chắc chắn nhất", để cùng đầu vào cho cùng kết quả.
- **JSON mode**: bắt AI trả về đúng định dạng JSON, để code đọc được.
- **Hallucination** ("ảo giác", AI bịa): AI có thể tự nghĩ ra một năm sinh không có trong văn bản. Đây là rủi ro lớn nhất khi dùng AI.

### Khi nào hệ thống gọi AI để trích xuất?
Phải thoả **tất cả** các điều kiện sau:
1. Máy chủ **có cài khoá** `DEEPSEEK_API_KEY`. **Hiện chưa cài, nên hệ thống chạy 100% bằng luật, chi phí 0 đồng.**
2. Form **chưa đủ**. Hàm `form_is_sufficient` coi là "đủ" khi có **họ tên** và **ít nhất 2 trong 4** nhóm: năm (sinh hoặc hy sinh), quê quán, đơn vị, nơi an táng. Form đủ thì **không bao giờ** gọi AI.
3. Văn bản **có liên quan** (`is_relevant`).
4. Văn bản **dài hơn 60 ký tự**.
5. Tầng luật bắt được **ít hơn 3** trong 6 thông tin chính (tên, quê, đơn vị, năm sinh, năm hy sinh, nghĩa trang).
6. Nội dung này **chưa từng được trích** (bộ nhớ đệm, mục 8.4).

### Chống AI bịa và chống lộ dữ liệu
- Dặn AI: "không có thì để null, KHÔNG đoán".
- **Kiểm tra lại** kết quả AI: năm phải là số nguyên trong 1880–2030, chữ cắt tối đa 200 ký tự, tên khác tối đa 5 cái.
- **Luật thắng AI**: ô nào tầng luật đã bắt được thì giữ kết quả của luật, AI chỉ được điền ô trống:
  ```python
  merged = {**got, **{k: v for k, v in ent.items() if v}}   # got = của AI, ent = của luật; luật ghi đè
  ```
- **Che dữ liệu cá nhân trước khi gửi**: `redact_pii` (Bài 6) che số điện thoại, email, số tài khoản, địa chỉ. Văn bản cắt tối đa 6.000 ký tự. Không gửi tên tác giả.
- **AI lỗi không làm hỏng hệ thống**: mọi lời gọi đều nằm trong `try/except`. Mạng lỗi hay AI trả JSON hỏng thì dùng kết quả của luật và chạy tiếp. Nếu AI trả về rỗng, gọi lại tối đa 1 lần.

### Lần dùng thứ hai: nhận xét cặp "sát ngưỡng"
Cặp có điểm **50–80** (không rõ ràng) và chưa có nhận xét thì có thể nhờ AI đọc hai hồ sơ và trả lời: `likely` (có khả năng cùng người), `unsure` (chưa chắc) hoặc `unlikely` (có lẽ khác người), kèm lý do tối đa 2 câu. Tối đa **50 cặp mỗi lượt quét**.

AI **không thay đổi điểm** và **không tự duyệt**. Nhận xét chỉ hiện lên như **một ý kiến tham khảo** cho người duyệt.

### Theo dõi chi phí
Mỗi lần gọi, hệ thống cộng dồn số lần gọi và số token vào `JobState "llm_usage"`, xem được trên trang admin. Ước tính khoảng **5–10 đồng mỗi lần gọi**; 1.000 lần mỗi ngày tốn khoảng 6–12 USD mỗi tháng. Phần cố định của prompt được DeepSeek **lưu đệm** (prompt caching) nên rẻ hơn nhiều.

### Ở phía app: hướng người dùng điền đủ để khỏi cần AI
Màn hình đăng bài có:
- thẻ **lời khuyên** (lấy từ máy chủ): "điền vào đúng ô", "ghi năm đủ 4 chữ số", "chép lại chữ trên giấy báo tử thay vì chỉ chụp ảnh"…;
- thanh **"Đã điền x/5 thông tin chính"**, dùng đúng luật `form_is_sufficient`.

Form đủ thì không cần AI.

---

## Tự kiểm tra

1. Hai tầng trích xuất là gì? Tầng nào luôn chạy?
2. `plausible_name` chặn những trường hợp nào?
3. Mã băm có 3 tính chất gì? Dự án dùng ở 3 chỗ nào?
4. Kể ít nhất 4 điều kiện để hệ thống gọi AI trích xuất.
5. Nếu AI trả năm sinh 1955 mà luật bắt được 1950, máy giữ năm nào?
6. Hiện tại hệ thống tốn bao nhiêu tiền AI?

<details>
<summary>Đáp án</summary>

1. Tầng luật (regex, miễn phí, luôn chạy) và tầng AI (tuỳ chọn, chỉ khi luật bắt được quá ít).
2. Các cụm viết hoa không phải tên người: địa danh, đơn vị, "Gia Đình"… Cụm phải bắt đầu bằng họ Việt phổ biến và không chứa từ chỉ địa danh, đơn vị.
3. Cùng nội dung cùng mã; khác một ký tự mã khác hẳn; không suy ngược được. Dùng cho: trích xuất (content_hash), phiếu so khớp (version), dòng file nguồn (row_hash).
4. Có khoá API; form chưa đủ; văn bản liên quan; dài hơn 60 ký tự; luật bắt được dưới 3/6 thông tin; chưa từng trích nội dung này.
5. 1950. Kết quả của luật luôn được ưu tiên.
6. 0 đồng, vì chưa cài khoá API.
</details>

## Nói khi bảo vệ

> "Phần mô tả tự do được trích xuất qua hai tầng. Tầng luật dùng biểu thức chính quy, miễn phí và luôn chạy, có kiểm tra tên phải bắt đầu bằng họ Việt để không bắt nhầm địa danh. Tầng AI dùng DeepSeek, chỉ gọi khi form chưa đủ và luật bắt được quá ít. Trước khi gửi, số điện thoại và email được che. Kết quả AI chỉ điền vào ô trống, không ghi đè thông tin người dùng nhập, và AI lỗi thì hệ thống vẫn chạy bằng luật. Mỗi nội dung chỉ trích một lần nhờ mã băm SHA-256. Hiện em chưa bật AI nên chi phí bằng 0; nếu bật, ước tính khoảng 5 đến 10 đồng mỗi lần gọi."

⬅️ [Bài 7](07_so_khop.md) · ➡️ [Bài 9 – Nhập dữ liệu và quét nền](09_nhap_du_lieu_va_quet.md)
