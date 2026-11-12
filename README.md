# Tìm mộ liệt sĩ

Ứng dụng giúp thân nhân tìm mộ liệt sĩ: kết nối người đang tìm với người biết thông tin phần mộ. Hệ thống tự gợi ý các cặp có thể khớp, và **người kiểm duyệt** là người chốt trước khi bất kỳ ai nhận được thông báo.

- `backend/`: Django + Django REST Framework, PostgreSQL (`pg_trgm`), trang kiểm duyệt dựng trên Django Admin.
- `android/`: app Android viết bằng Kotlin + Jetpack Compose.
- `docker-compose.yml`: chạy toàn bộ trên một VPS (web, worker quét, Postgres, Caddy HTTPS).

## Tính năng

| Nhóm | Có trong bản này |
|---|---|
| Tài khoản | Đăng ký bằng email (bắt buộc đồng ý điều khoản dữ liệu cá nhân), đăng nhập, đăng xuất, xóa tài khoản kèm toàn bộ dữ liệu |
| Bài đăng | Hai loại form: *thân nhân tìm mộ* và *cung cấp thông tin mộ*. Chỉ bắt buộc vài trường, còn lại tùy chọn. Ảnh đính kèm, đánh dấu "đã tìm thấy" |
| Tìm kiếm | Gõ không dấu; lọc theo loại bài, tỉnh (tên tỉnh cũ vẫn khớp với tỉnh sau sáp nhập 2025), đơn vị, năm. Trên Postgres xếp hạng bằng trigram |
| Cộng đồng | Bình luận, trả lời, thông báo khi có bình luận hoặc phản hồi, báo cáo vi phạm, chặn người dùng |
| Chống lừa đảo | Tự gắn cờ các từ khóa như "chuyển khoản", "đặt cọc", "phí"…; cảnh báo hiển thị khắp app |
| So khớp | Trích xuất tăng dần → tìm ứng viên qua chỉ mục → chấm điểm bằng code → lưu cặp. Có bộ nhớ đệm theo băm nội dung (xem bên dưới) |
| Kiểm duyệt | Màn hình so sánh hai bên, tô màu từng trường; nút Duyệt / Gửi thông báo / Từ chối; gom các bài thành **hồ sơ liệt sĩ** (case); nhật ký thao tác |
| Kết nối liên hệ | Số điện thoại không bao giờ công khai. Hai bên bấm "Đồng ý kết nối" thì admin mới chuyển liên hệ |
| LLM (tùy chọn) | DeepSeek chỉ dùng để trích xuất văn bản tự do và nhận xét các cặp sát ngưỡng. Văn bản được che số điện thoại, email, địa chỉ, số tài khoản trước khi gửi |

## Thiết kế so khớp

```
Bài/bình luận mới hoặc vừa sửa ──► Extraction (mỗi nội dung một lần, theo content_hash + extractor_version)
                                       │
                                       ▼
                              MatchItem (khóa chuẩn hóa: tên bỏ dấu, tỉnh hiện hành, đơn vị E24/F304, năm…)
                                       │ version thay đổi → dirty
                                       ▼
                 Tìm ứng viên qua chỉ mục (cùng tên / cùng tỉnh ± 2 năm sinh / trigram trên Postgres)
                                       │
                                       ▼
                 Chấm điểm 0-100 (scoring.py) → MatchPair (item_a < item_b, lưu version hai bên)
                                       │ ≥ ngưỡng
                                       ▼
                      Hàng chờ duyệt → Duyệt → gom vào Case → Gửi thông báo
```

Quy tắc dùng lại kết quả:

- Cặp đã chấm và cả hai bên không đổi: bỏ qua, không gọi LLM lại.
- Cặp **đã từ chối**: không đề xuất lại, trừ khi điểm tăng ít nhất 10 và vượt ngưỡng.
- Cặp **đã duyệt hoặc đã gửi thông báo**: giữ nguyên, không bao giờ gửi lần hai.
- Thông tin trong bình luận (ví dụ "bác thuộc E95") được bổ sung vào hồ sơ của bài, nên bài cũ có thể tự khớp khi có thông tin mới.
- Bài thuộc một case được so bằng hồ sơ gộp của cả case.
- Ban đêm có một lượt quét lại các bài còn mở với ngưỡng thấp hơn.

Trọng số điểm: tên 35, tỉnh 15, năm sinh 10, năm hy sinh 10, đơn vị 10, huyện 5, xã 5, cha mẹ 5, nghĩa trang 5. Trường mà một bên không có thì không tính. Điểm bị chặn khi tên khác nhau, khi chỉ trùng mỗi tên, và bị giảm khi khác tỉnh hoặc lệch năm sinh. Chỉnh trong `backend/matching/scoring.py`.

## Chạy thử trên máy (Windows)

```bash
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
set PYTHONUTF8=1
.venv/Scripts/python manage.py migrate
.venv/Scripts/python manage.py seed_demo
.venv/Scripts/python manage.py runserver
```

- Trang kiểm duyệt: http://127.0.0.1:8000/admin/. Đăng nhập bằng tài khoản `admin@demo.vn`; mật khẩu được `seed_demo` in ra màn hình ở lần chạy đầu.
- Quên hoặc chưa thấy mật khẩu: `.venv/Scripts/python manage.py seed_demo --reset-admin-password` sẽ đặt mật khẩu mới và in ra. Muốn tạo tài khoản kiểm duyệt của riêng bạn: `.venv/Scripts/python manage.py createsuperuser`.
- API: http://127.0.0.1:8000/api/
- Chạy một lượt quét so khớp: `.venv/Scripts/python manage.py run_matching`
- Chạy test: `.venv/Scripts/python manage.py test tests`

`manage.py` tự chuyển console sang UTF-8 để in được tiếng Việt trên Windows.

### App Android

1. Mở thư mục `android/` bằng Android Studio. **Lưu ý:** Android Gradle Plugin không build được nếu đường dẫn chứa ký tự có dấu (ví dụ "nhất định thành công"). Hãy clone repo vào một thư mục không dấu, chẳng hạn `C:\code\tim-mo-liet-si`.
2. Chạy backend (`manage.py runserver`), rồi nối cổng từ máy ảo/điện thoại về máy tính:

   ```bash
   adb reverse tcp:8000 tcp:8000
   ```

   Bản debug gọi `http://127.0.0.1:8000/api/`. Cách này dùng được cho máy ảo Android Studio, LDPlayer và điện thoại cắm cáp. Lệnh trên cần chạy lại mỗi khi khởi động lại máy ảo hoặc cắm lại cáp.
3. Muốn dùng địa chỉ khác (IP LAN như `http://192.168.1.49:8000/api/`, khi đó chạy `runserver 0.0.0.0:8000`): bấm dòng "Máy chủ: …" ở cuối màn hình đăng nhập (chỉ có trong bản debug).
4. Bản release chỉ gọi HTTPS tới `https://timmolietsi.vn/api/`. Sửa `API_BASE_URL` trong `android/app/build.gradle.kts` thành tên miền thật.

**App chỉ hiện màn hình trắng, logcat trống?** Thường là do máy ảo chứ không phải app. LDPlayer đôi khi bị treo phần tạo process mới: mọi app mở lên đều trắng, và `adb shell "ps -A | grep timmo"` không thấy process nào. Khởi động lại máy ảo là hết.

## Triển khai lên VPS

```bash
cp .env.example .env        # điền DJANGO_SECRET_KEY, POSTGRES_PASSWORD, DOMAIN…
docker compose up -d --build
docker compose exec web python manage.py createsuperuser
```

- Caddy tự xin chứng chỉ HTTPS khi DNS của `DOMAIN` đã trỏ về VPS.
- Worker quét mỗi 15 phút và quét lại lúc 2 giờ sáng.
- Sao lưu: thêm `deploy/backup.sh` vào crontab; nếu đã cấu hình `rclone` thì bản sao lưu được đẩy lên Cloudflare R2/S3.
- Nhập dữ liệu đối chiếu (chỉ dùng dữ liệu bạn có quyền sử dụng): `docker compose exec web python manage.py import_records file.csv --source "Tên nguồn"`

## Chưa làm trong bản này

- **Thông báo đẩy FCM trên Android.** Backend đã gửi được qua FCM khi đặt `FCM_CREDENTIALS_FILE`. App hiện lấy thông báo bằng API (biểu tượng chuông). Để có thông báo đẩy, cần tạo dự án Firebase, thêm `google-services.json` cùng thư viện `firebase-messaging`, rồi gửi `fcm_token` lên `PATCH /api/me/`.
- Đăng nhập bằng Google hoặc OTP số điện thoại.
- Lưu ảnh trên R2/S3: hiện ảnh được lưu trên đĩa VPS (volume `media`).
- Nguồn dữ liệu liệt sĩ chính thức: cần làm rõ nguồn và quyền sử dụng trước khi nhập.
- Đo độ chính xác của so khớp trên dữ liệu thật để tinh chỉnh trọng số và ngưỡng.
