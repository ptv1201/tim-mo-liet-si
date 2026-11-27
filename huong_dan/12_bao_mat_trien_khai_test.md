# Bài 12 – Bảo mật, đưa lên máy chủ, và kiểm thử

Mục tiêu: trả lời được ba câu hỏi:
- "Dữ liệu cá nhân được bảo vệ thế nào?"
- "Hệ thống chạy trên máy chủ ra sao?"
- "Làm sao em biết code chạy đúng?"

---

## Phần A – Bảo mật và dữ liệu cá nhân

Đọc phần này theo dạng **"mối nguy → cách chặn"**.

### A1. Lộ mật khẩu
**Mối nguy:** kẻ xấu lấy được CSDL và đọc mật khẩu của mọi người.
**Cách chặn:** Django **không lưu mật khẩu gốc**. Nó lưu **mã băm** của mật khẩu (Bài 8), kèm "muối" (salt, một chuỗi ngẫu nhiên riêng cho mỗi người) và băm lặp lại rất nhiều lần (thuật toán PBKDF2). Lấy được mã băm cũng không suy ngược ra mật khẩu. Khi đăng nhập, Django băm mật khẩu vừa nhập rồi **so hai mã băm**.

Ngoài ra: mật khẩu phải dài ít nhất 8 ký tự và không nằm trong danh sách mật khẩu phổ biến (như "12345678").

### A2. Dò mật khẩu
**Mối nguy:** một chương trình thử hàng nghìn mật khẩu mỗi phút.
**Cách chặn:** đăng nhập giới hạn **10 lần mỗi phút cho mỗi địa chỉ IP** (`LoginThrottle`, Bài 4).

### A3. Nghe lén trên đường truyền
**Mối nguy:** người dùng wifi chung đọc được token, mật khẩu.
**Cách chặn:** **HTTPS** (Bài 1). Bản app chính thức **chỉ cho phép HTTPS** (`cleartextTrafficPermitted="false"`). Khi chạy thật, cookie được đánh dấu `Secure` (chỉ gửi qua HTTPS).

### A4. Vượt quyền
**Mối nguy:** người thường gọi chức năng kiểm duyệt, hoặc sửa bài người khác.
**Cách chặn:** kiểm tra quyền **ở máy chủ** cho mọi request (`IsModerator`, `IsAdmin`, `IsOwnerOrReadOnly`, Bài 4–5). Danh sách bài được lọc ngay ở máy chủ. Người dùng không tự đặt được trạng thái duyệt hay trạng thái ẩn. Có bài test riêng cho việc này: `test_user_cannot_use_mod_or_admin_api`.

### A5. Lộ thông tin cá nhân qua API
**Mối nguy:** API trả về số điện thoại, email, địa chỉ.
**Cách chặn:**
- Serializer công khai **loại bỏ** các trường riêng tư (Bài 4).
- Chỉ kiểm duyệt viên xem được liên hệ.
- Liên hệ chỉ được chuyển khi **cả hai bên đồng ý**.

Có bài test kiểm tra: `test_records_hide_provider_contact_and_filter_source`.

### A6. Lộ dữ liệu khi dùng AI
**Mối nguy:** gửi số điện thoại của người dân cho công ty AI.
**Cách chặn:** `redact_pii` che trước khi gửi; không gửi tên tác giả (Bài 8).

### A7. Lừa đảo
**Cách chặn:** tự gắn cờ từ khoá; câu cảnh báo khắp app; báo cáo; chặn; khoá tài khoản (Bài 5).

### A8. SQL injection
**Mối nguy:** gõ lệnh phá hoại vào ô tìm kiếm.
**Cách chặn:** dùng ORM, luôn coi dữ liệu người dùng là dữ liệu, không phải lệnh (Bài 2).

### A9. CSRF và clickjacking (cho trang web admin)
- **CSRF**: một trang web độc hại lừa trình duyệt của admin (đang đăng nhập) gửi request thay admin. Django chặn bằng một mã bí mật kèm theo mỗi form.
- **Clickjacking**: nhúng trang admin vào trang lạ để lừa bấm. Django chặn bằng cách cấm trang bị nhúng.

Cả hai có sẵn trong `MIDDLEWARE` của Django.

### A10. Lộ khoá bí mật
**Cách chặn:** khoá đọc từ biến môi trường (Bài 3); chạy thật mà dùng khoá mặc định thì hệ thống **từ chối khởi động**; file `.env` không đưa lên git.

### A11. Truy vết trách nhiệm
`AuditLog` ghi mọi thao tác kiểm duyệt: ai, làm gì, lúc nào (Bài 5).

### Nghị định 13/2023/NĐ-CP về bảo vệ dữ liệu cá nhân
| Yêu cầu | Dự án làm |
|---|---|
| Có **sự đồng ý** của người dùng | Đăng ký bắt buộc tick đồng ý điều khoản; lưu thời điểm `accepted_terms_at` |
| **Quyền xoá** dữ liệu | Người dùng tự xoá tài khoản; bài, bình luận, thông báo xoá theo (`CASCADE`) |
| **Hạn chế truy cập** dữ liệu nhạy cảm | Chỉ kiểm duyệt viên thấy liên hệ |
| **Tối thiểu hoá** dữ liệu | Crawler không lưu tên, link cá nhân; che số điện thoại ngay khi lưu |
| Không phát tán | Thư mục `crawl_data/` không đưa lên GitHub |

**Hạn chế, nên tự nêu:** token của DRF **không tự hết hạn**. Hướng cải tiến: dùng JWT có thời hạn kèm refresh token.

---

## Phần B – Đưa hệ thống lên máy chủ (triển khai)

### B1. Docker: "hộp đóng gói sẵn"
**Vấn đề:** code chạy tốt trên máy em, sang máy chủ lại lỗi vì khác phiên bản Python, thiếu thư viện…

**Docker** giải quyết bằng cách **đóng gói** code cùng mọi thứ nó cần (hệ điều hành tối giản, Python, thư viện) vào một "hộp". Hộp này chạy giống hệt nhau ở mọi nơi.

Ba khái niệm:
| Khái niệm | Ví dụ đời thường | Là gì |
|---|---|---|
| **Image** | Khuôn bánh | Bản đóng gói, dựng từ "công thức" Dockerfile |
| **Container** | Cái bánh làm từ khuôn | Một bản **đang chạy** của image |
| **Volume** | Tủ lạnh cất đồ | Nơi lưu dữ liệu **bền vững**, bỏ container đi dữ liệu vẫn còn |

### B2. Dockerfile: công thức làm image ([backend/Dockerfile](../backend/Dockerfile))
```dockerfile
FROM python:3.12-slim                                   # bắt đầu từ image có sẵn Python 3.12 bản gọn nhẹ
WORKDIR /app                                            # làm việc trong thư mục /app
COPY requirements.txt .                                 # chép danh sách thư viện TRƯỚC
RUN pip install --no-cache-dir -r requirements.txt      # cài thư viện
COPY . .                                                # rồi mới chép code
RUN DJANGO_SECRET_KEY=build python manage.py collectstatic --noinput   # gom file tĩnh (CSS/JS của trang admin)
RUN useradd --create-home app && mkdir -p /app/media && chown -R app /app
USER app                                                # chạy bằng người dùng thường, KHÔNG dùng quyền root
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "60"]
```
Hai điểm hay:
- **Chép danh sách thư viện trước, code sau.** Docker nhớ kết quả từng bước. Chỉ sửa code, không đổi thư viện thì Docker dùng lại bước cài thư viện, build nhanh hơn nhiều.
- **Không chạy bằng root** (quyền cao nhất). Lỡ bị tấn công, kẻ xấu cũng ít quyền hơn.

### B3. docker-compose: chạy nhiều hộp cùng lúc ([docker-compose.yml](../docker-compose.yml))
Hệ thống cần **3 hộp** làm việc cùng nhau:

| Hộp | Image | Việc |
|---|---|---|
| `db` | `postgres:16-alpine` | CSDL PostgreSQL. Dữ liệu ở volume `pgdata`. Có `healthcheck` (cứ 10 giây hỏi "CSDL sẵn sàng chưa?") |
| `web` | dựng từ Dockerfile | Django. **Chỉ khởi động khi `db` đã sẵn sàng**. Khởi động thì chạy `migrate` trước rồi mới chạy Gunicorn |
| `caddy` | `caddy:2-alpine` | Cổng vào từ Internet (cổng 80, 443), lo HTTPS. Volume `caddy_data` lưu chứng chỉ |

Toàn bộ hệ thống chạy bằng **một lệnh**:
```bash
docker compose up -d --build
```
Mật khẩu CSDL và khoá bí mật nằm trong file `.env` (chép từ `.env.example` rồi điền giá trị thật).

### B4. Gunicorn: người phục vụ chuyên nghiệp
- `python manage.py runserver` chỉ dùng **khi phát triển**: phục vụ được ít người, không an toàn.
- **Gunicorn** là máy chủ ứng dụng cho môi trường thật. Nó chạy **3 tiến trình** (`--workers 3`), giống 3 người phục vụ song song. Một request quá 60 giây thì bị cắt (`--timeout 60`).
- **WSGI** là "chuẩn giao tiếp" giữa Gunicorn và Django ([config/wsgi.py](../backend/config/wsgi.py)). Nhờ chuẩn này, Gunicorn chạy được bất kỳ ứng dụng web Python nào.

### B5. Caddy: người gác cổng + HTTPS tự động ([deploy/Caddyfile](../deploy/Caddyfile))
```
{$DOMAIN} {
    encode gzip                      # nén dữ liệu gửi đi cho nhẹ
    handle_path /media/* {           # ảnh người dùng tải lên: Caddy tự phục vụ (nhanh hơn để Django làm)
        root * /srv/media
        file_server
    }
    reverse_proxy web:8000           # mọi request còn lại → chuyển vào Django
}
```
- **Reverse proxy** (proxy ngược): Caddy đứng **trước** Django, nhận mọi request từ Internet rồi chuyển vào trong. Giống lễ tân toà nhà: khách không đi thẳng vào phòng làm việc.
- Caddy **tự xin và tự gia hạn chứng chỉ HTTPS** miễn phí từ **Let's Encrypt** (tổ chức cấp chứng chỉ miễn phí). Không phải cấu hình gì thêm.
- Django biết request gốc là HTTPS nhờ header `X-Forwarded-Proto` do Caddy gắn vào (cài đặt `SECURE_PROXY_SSL_HEADER`).
- **WhiteNoise**: thư viện để Django tự phục vụ file tĩnh của trang admin, có nén và lưu đệm.

### B6. Sao lưu ([deploy/backup.sh](../deploy/backup.sh))
```sh
docker compose exec -T db pg_dump -U timmo -Fc timmo > "backups/timmo-$STAMP.dump"   # xuất toàn bộ CSDL ra file
ls -1t backups/timmo-*.dump | tail -n +15 | xargs -r rm --                            # chỉ giữ 14 bản mới nhất
```
- Chạy tự động mỗi ngày lúc 3 giờ sáng bằng **crontab** (bộ hẹn giờ của Linux).
- Nếu có cài công cụ `rclone`, file sao lưu được đẩy thêm lên kho lưu trữ đám mây (Cloudflare R2/S3), phòng khi máy chủ hỏng hẳn.

### Toàn cảnh khi chạy thật
```
Điện thoại ──HTTPS──► Caddy (cổng 443, HTTPS) ──► Gunicorn (3 tiến trình) ──► Django ──► PostgreSQL
                         │                                                      │
                         └── /media/* (ảnh) ◄──── volume "media" ◄──────────────┘
```

---

## Phần C – Kiểm thử: làm sao biết code chạy đúng?

### C1. Kiểm thử tự động là gì?
Thay vì mỗi lần sửa code lại **tự tay bấm thử** mọi chức năng, ta viết **chương trình kiểm tra chương trình**. Mỗi bài test đặt một tình huống và **khẳng định** kết quả phải ra sao. Chạy một lệnh là biết ngay có gì hỏng.

Mỗi bài test có 3 phần (**Arrange – Act – Assert**: chuẩn bị – làm – kiểm tra):
```kotlin
@Test
fun `bai cung cap thong tin can noi an tang hoac loi ke`() {
    // Chuẩn bị: một bài "cung cấp thông tin" chỉ có tên, không có nghĩa trang
    val d = PostDraft(kind = PostKind.PROVIDING, title = "Mộ", martyr = MartyrInfo(name = "Lê Văn Tâm"))
    // Làm + Kiểm tra: phải bị từ chối
    assertThrows(ValidationException::class.java) { savePost.validate(d) }
    // Thêm nghĩa trang thì phải hợp lệ
    savePost.validate(d.copy(grave = GraveInfo(cemetery = "Nghĩa trang Trường Sơn")))
}
```
(Lấy từ [UseCaseTest.kt](../android/app/src/test/java/vn/timmolietsi/app/domain/UseCaseTest.kt).)

Các loại test:
- **Unit test** (kiểm thử đơn vị): kiểm tra **một hàm hoặc một lớp** riêng lẻ. Ví dụ: hàm bỏ dấu, công thức chấm điểm.
- **Integration test** (kiểm thử tích hợp): kiểm tra **nhiều phần ghép lại**. Ví dụ: gọi API thật trên một CSDL thử, xem quyền và dữ liệu trả về.
- **Test giả (fake)**: thay phần phụ thuộc (mạng, CSDL) bằng đồ giả để test nhanh và ổn định.

### C2. Test backend: 62 bài, tất cả đạt
Chạy bằng `python manage.py test tests`. Django **tự tạo một CSDL riêng** để test, chạy xong thì xoá, nên không đụng dữ liệu thật.

| File | Số test | Kiểm tra gì |
|---|---|---|
| [test_normalize.py](../backend/tests/test_normalize.py) | 10 | Bỏ dấu, bỏ tiền tố tên, sáp nhập tỉnh 2025, tên tỉnh lịch sử, mã đơn vị, che dữ liệu cá nhân, từ khoá lừa đảo |
| [test_scoring.py](../backend/tests/test_scoring.py) | 10 | Luật chấm điểm: tên khác thì không khớp, chỉ trùng tên không vào hàng chờ… |
| [test_pipeline.py](../backend/tests/test_pipeline.py) | 13 | Cả lượt quét: dùng lại cặp cũ, phát hiện trùng, bài chưa duyệt không được so… |
| [test_api.py](../backend/tests/test_api.py) | 5 | Đăng ký phải đồng ý điều khoản, đăng nhập, không lộ liên hệ, chặn, xoá tài khoản |
| [test_moderation_api.py](../backend/tests/test_moderation_api.py) | 13 | Người thường không gọi được API kiểm duyệt; luồng duyệt bài; khoá tài khoản; chỉ admin bấm quét; chống chạy trùng; nhịp tim; nút dừng |
| [test_import_nguoiduado.py](../backend/tests/test_import_nguoiduado.py) | 11 | Đọc ngày kiểu Excel; nhập lại không nhân đôi; nhập tăng dần đủ 3 trường hợp |

### C3. Test Android: 20 bài (13 use case + 7 ViewModel)
- Chạy bằng **JUnit**, công cụ test chuẩn của Java/Kotlin, trên **máy tính**, không cần máy ảo hay điện thoại. Làm được như vậy là nhờ Clean Architecture (Bài 11): domain là Kotlin thuần.
- Dùng **repository giả** ([Fakes.kt](../android/app/src/test/java/vn/timmolietsi/app/fakes/Fakes.kt)), ví dụ `FakeAuthRepository(failLogin = true)` giả vờ đăng nhập sai.
- Test ViewModel ([ViewModelTest.kt](../android/app/src/test/java/vn/timmolietsi/app/presentation/ViewModelTest.kt)): gửi Action rồi kiểm tra State và Effect. Ví dụ:
  ```kotlin
  vm.onAction(AuthAction.Email("a@x.vn"))
  vm.onAction(AuthAction.Password("matkhau-dai"))
  vm.onAction(AuthAction.Submit)
  assertEquals(AuthEffect.LoggedIn, vm.effects.first())   // phải phát sự kiện "đã đăng nhập"
  ```
  Thư viện `kotlinx-coroutines-test` (`runTest`, `UnconfinedTestDispatcher`) làm cho coroutine chạy **ngay lập tức** trong test, không phải chờ.

**Lưu ý khi demo:** test Android **không chạy được ở thư mục có dấu tiếng Việt**, do giới hạn của công cụ chạy test trên Windows. Cần chép dự án ra một thư mục không dấu, ví dụ `C:\code\tim-mo-liet-si`.

---

## Tự kiểm tra

1. Django lưu mật khẩu thế nào? Vì sao lấy được CSDL cũng không biết mật khẩu?
2. Image, container, volume khác nhau thế nào?
3. Vì sao Dockerfile chép `requirements.txt` trước khi chép code?
4. Reverse proxy là gì? Caddy làm thêm những gì?
5. Arrange – Act – Assert là gì?
6. Vì sao test Android chạy được mà không cần máy ảo?

<details>
<summary>Đáp án</summary>

1. Lưu mã băm có muối, băm lặp nhiều lần (PBKDF2). Mã băm không suy ngược được ra mật khẩu.
2. Image là khuôn đóng gói; container là bản đang chạy; volume là nơi lưu dữ liệu bền vững bên ngoài container.
3. Để Docker dùng lại bước cài thư viện khi chỉ sửa code, build nhanh hơn.
4. Máy chủ đứng trước nhận mọi request rồi chuyển vào trong. Caddy còn tự lo chứng chỉ HTTPS, nén dữ liệu, và tự phục vụ ảnh.
5. Chuẩn bị tình huống – thực hiện – kiểm tra kết quả.
6. Vì domain là Kotlin thuần và dùng repository giả thay cho mạng thật (nhờ Clean Architecture).
</details>

## Nói khi bảo vệ

> "Về bảo mật: mật khẩu được băm, đăng nhập giới hạn tần suất, mọi kết nối dùng HTTPS, quyền được kiểm tra ở máy chủ, và dữ liệu cá nhân không bao giờ có trong API công khai. Em áp dụng Nghị định 13: có sự đồng ý khi đăng ký, có quyền xoá tài khoản kèm dữ liệu. Về triển khai: hệ thống đóng gói bằng Docker gồm ba container PostgreSQL, Django chạy bằng Gunicorn và Caddy làm reverse proxy tự cấp HTTPS; khởi động bằng một lệnh, sao lưu hằng ngày. Về kiểm thử: backend có 90 test, Android có 25 unit test chạy JUnit thuần với repository giả."

⬅️ [Bài 11](11_kien_truc_app.md) · ➡️ [Bài 13 – Câu hỏi bảo vệ](13_cau_hoi_bao_ve.md)
