# Tìm mộ liệt sĩ

Ứng dụng giúp thân nhân tìm mộ liệt sĩ: kết nối người đang tìm với cựu chiến binh, nhân chứng và người quản lý nghĩa trang có thông tin phần mộ. Hệ thống chuẩn hóa dữ liệu (chính tả, tên địa danh đã đổi) và tự gợi ý các cặp có thể khớp. **Người kiểm duyệt** là người chốt trước khi thông tin vào kho tìm kiếm và trước khi bất kỳ ai nhận được thông báo.

- `backend/`: Django + Django REST Framework, PostgreSQL (`pg_trgm`), trang quản trị web dựng trên Django Admin.
- `android/`: app Android viết bằng Kotlin + Jetpack Compose, theo **Clean Architecture + MVVM/MVI**.
- `docker-compose.yml`: chạy toàn bộ trên một VPS (web, Postgres, Caddy HTTPS).

## Ai làm gì (theo file phân tích nghiệp vụ)

| Vai trò | Trong app | Làm được gì |
|---|---|---|
| Thân nhân, cựu chiến binh, nhân chứng, người quản lý nghĩa trang, tình nguyện viên | Chọn khi đăng ký; sửa được trong Tài khoản | Đăng bài tìm mộ hoặc cung cấp thông tin (kèm di vật, lời kể vị trí chôn cất); bình luận, hỏi đáp; tìm kiếm; báo cáo; nhận thông báo khi có kết quả khớp |
| **Kiểm duyệt viên** | Nút **🛡 Duyệt** trên màn hình chính; trang web `/admin/` | Duyệt bài **trước khi** vào kho tìm kiếm, hoặc trả về kèm lý do; xem xét cặp hệ thống gợi ý (tìm mộ ↔ thông tin mộ, **nghi trùng bản ghi**); gửi thông báo; xử lý báo cáo; xác minh bản ghi; thấy liên hệ riêng tư để làm trung gian kết nối |
| **Quản trị viên** | Thêm nút **Người dùng** trong màn hình Kiểm duyệt | Mọi quyền của kiểm duyệt viên, cộng thêm cấp/thu quyền kiểm duyệt, khóa/mở khóa tài khoản đăng thông tin sai hoặc spam (người bị khóa bị đăng xuất ngay) |

Luồng một bài đăng: người dùng gửi bài → **chờ kiểm duyệt** (chỉ tác giả thấy) → kiểm duyệt viên duyệt → bài hiện công khai và vào kho so khớp → quản trị viên bấm **Quét so khớp** để hệ thống tìm cặp khớp → kiểm duyệt viên xem so sánh từng trường → **Duyệt & gửi thông báo** → hai bên bấm "Đồng ý kết nối" → kiểm duyệt viên chuyển liên hệ. Khi tác giả sửa một bài đã duyệt, bài phải được duyệt lại.

Tạo kiểm duyệt viên đầu tiên: dùng tài khoản quản trị (`createsuperuser` hoặc `admin@demo.vn`), vào app → 🛡 Duyệt → **Người dùng** → **Cấp quyền kiểm duyệt**.

## Dữ liệu thật

`crawl_data/lietsi_data.csv` gồm 9.694 bản ghi liệt sĩ do cựu chiến binh khai báo trên chinhsachquandoi.gov.vn. Thư mục này **không được đưa lên git** vì chứa số điện thoại và địa chỉ của người cung cấp.

```bash
cd backend
.venv/Scripts/python manage.py import_lietsi_ccb ../crawl_data/lietsi_data.csv   # chạy lại được, không nhân đôi
.venv/Scripts/python manage.py run_matching --full                              # chuẩn hóa + so khớp, ~4 phút
```

Khi nhập, mỗi bản ghi lưu kèm **nguồn gốc dữ kiện**: nội dung gốc, đường dẫn bản gốc, người cung cấp và vai trò, đơn vị tiếp nhận, thời điểm thu thập, trạng thái xác minh. Tên được làm sạch (bỏ `' Liệt sĩ:`, `Đ/c`, dấu phẩy thừa…), còn bản gốc vẫn xem được trong mục "Xem nội dung gốc". Cột `DonVi` là đơn vị *tiếp nhận* thông tin (Bộ CHQS tỉnh) chứ không phải đơn vị chiến đấu, nên không dùng để so khớp đơn vị. Điện thoại và địa chỉ người cung cấp chỉ kiểm duyệt viên thấy.

Kết quả trên dữ liệu thật:
- Khoảng **1.470 cặp nghi trùng**: cùng tên, cùng quê, năm hy sinh lệch tối đa 1 năm; khoảng 2/3 là cùng một người khai báo hai lần. Theo yêu cầu nghiệp vụ, kiểm duyệt viên phải xác nhận trước khi gộp.
- **So khớp theo tỉnh cũ trước, tỉnh mới sau.** Dữ liệu liệt sĩ ghi quê theo tên thời đó, nên "Thái Bình" và "Hưng Yên" (từ 2025 đều thuộc Hưng Yên) bị coi là khác nơi, còn "Hà Nam Ninh" thì khớp với "Nam Định".

### Nguồn thứ hai: nguoiduado.vn (7.183 liệt sĩ, 5 đơn vị)

```bash
cd crawler
python crawl_nguoiduado.py                       # Selenium, ~10 phút -> ../crawl_data/nguoiduado_all.csv
cd ../backend
.venv/Scripts/python manage.py import_nguoiduado ../crawl_data/nguoiduado_all.csv
.venv/Scripts/python manage.py run_matching --full
```

Trang là ứng dụng AngularJS nên crawler dùng Selenium. Bảng chỉ hiện 4 cột, nên crawler đọc dữ liệu đầy đủ của từng dòng từ scope AngularJS, không phải mở từng trang chi tiết. Chạy lại thì crawler tiếp tục từ trang đang dở. Nguồn này có **đơn vị chiến đấu thật** (VD `C244 F312`, `c2, d1, e141`) và tên cha/mẹ, giúp so khớp tốt hơn. Một số ngày là số ngày kiểu Excel (`26396` = 07/04/1972) và được tự chuyển đổi. Vì là website tình nguyện tổng hợp, bản ghi được gắn nhãn **nguồn cộng đồng**, không phải chính thống.

### Nguồn lớn: danh sách mộ liệt sĩ ~600.000 dòng (Excel)

```bash
.venv/Scripts/python manage.py import_mo_liet_si "../crawl_data/Danh_sach_liet_si 600.000_ok.xlsx"   # ~6 phút
```

- 583.582 ngôi mộ có tên (bỏ khoảng 2.000 dòng vô danh/không rõ tên và 19 mã trùng): nghĩa trang (100%), vị trí mộ (82%), ngày hy sinh (78%); chỉ 16% có quê quán.
- Nhập theo lô và dựng sẵn khóa so khớp cho từng mộ. Lượt quét sau không phải xử lý lại 600.000 dòng; **bài tìm mộ tự tìm tới các mộ** khi được quét.
- **Nguồn gốc file chưa rõ:** gắn nhãn *nguồn cộng đồng* và ghi chú "chưa xác minh" trên từng mộ (hiện trong app). Nếu sau này xác nhận là dữ liệu của cơ quan nhà nước, chạy lại với `--source-kind official`.
- Vì phần lớn chỉ có tên và năm, luật so khớp đòi hỏi chặt hơn: **tên chính phải trùng hẳn**, họ khác bị trừ điểm, và chỉ trùng "tên + một mốc năm" thì chưa thành gợi ý.

### Nguồn thứ ba: nhóm Facebook (thử nghiệm, 500 bài)

```bash
cd crawler
python crawl_facebook_group.py --limit 500        # lần đầu: tự đăng nhập trong cửa sổ Chrome mở ra
cd ../backend
.venv/Scripts/python manage.py import_facebook ../crawl_data/facebook
```

- Crawler che số điện thoại, email, số tài khoản, địa chỉ ngay khi lưu; không lưu tên hay link trang cá nhân người đăng (chỉ có mã ẩn danh). Phiên đăng nhập nằm ở `crawler/.chrome-profile/`, không đưa lên git.
- Bài được nhập ở trạng thái **chờ kiểm duyệt**, đứng tên một tài khoản hệ thống đại diện cho nhóm, và ghi rõ nguồn cùng link bài gốc. Chỉ khi kiểm duyệt viên duyệt, bài mới hiện công khai và được đưa vào so khớp.
- Lệnh nhập tự đoán loại bài ("tìm thân nhân liệt sĩ" là bài *cung cấp* thông tin) và tự trích họ tên. Họ tên chỉ được nhận khi trông giống tên người thật: bắt đầu bằng họ Việt Nam, không phải địa danh.
- Đây là dữ liệu thử nghiệm. Trước khi công khai, cần sự đồng ý của quản trị viên nhóm hoặc người đăng.

Muốn bỏ dữ liệu mẫu (bài/bản ghi giả do `seed_demo` tạo) khỏi cơ sở dữ liệu: `manage.py seed_demo --remove`.

## Tính năng

| Nhóm | Có trong bản này |
|---|---|
| Tài khoản | Đăng ký bằng email kèm vai trò (bắt buộc đồng ý điều khoản dữ liệu cá nhân theo Nghị định 13/2023), đăng xuất, xóa tài khoản kèm toàn bộ dữ liệu |
| Bài đăng | Form theo mục đích (tìm mộ / cung cấp thông tin) và vai trò; có cấp bậc, chức vụ, ngày nhập ngũ, lý do hy sinh, **di vật**, **lời kể vị trí chôn cất**, liên hệ riêng tư; ảnh đính kèm |
| Tìm kiếm | Gộp bài người dùng và bản ghi chính thống; lọc **Chính thống / Người dùng cung cấp / Tất cả**, theo tỉnh (34 tỉnh mới, tên cũ vẫn khớp) và vai trò người cung cấp; tìm cả trong di vật và lời kể; gõ không dấu; **xem bản gốc** |
| Cộng đồng | Bình luận, trả lời, hỏi đáp dưới bài; thông báo; báo cáo vi phạm; chặn người dùng |
| Chống lừa đảo | Tự gắn cờ các từ khóa như "chuyển khoản", "đặt cọc", "phí"…; cảnh báo hiển thị khắp app |
| So khớp | Trích xuất tăng dần → tìm ứng viên qua chỉ mục → chấm điểm bằng code → lưu cặp, có bộ nhớ đệm; phát hiện bản ghi trùng |
| Kiểm duyệt | Trong app và trên web: duyệt bài, so sánh hai bên từng trường, gom thành **hồ sơ liệt sĩ** (case), nhật ký mọi thao tác |
| LLM (tùy chọn) | DeepSeek chỉ dùng để trích xuất văn bản tự do và nhận xét cặp sát ngưỡng; dữ liệu cá nhân được che trước khi gửi |

## Kiến trúc app Android (Clean Architecture + MVVM/MVI)

```
app/src/main/java/vn/timmolietsi/app/
├── domain/                 Kotlin thuần, KHÔNG phụ thuộc Android
│   ├── model/              Post, MartyrRecord, MatchReview, ProviderRole, SystemRole…
│   ├── repository/         interface: AuthRepository, PostRepository, SearchRepository, ModerationRepository…
│   └── usecase/            luật nghiệp vụ: SavePostUseCase (kiểm tra form), ReviewPostUseCase (từ chối phải có lý do),
│                           ManageUserUseCase (khóa phải có lý do), LoginUseCase, RegisterUseCase, SearchUseCase…
├── data/                   hiện thực tầng domain
│   ├── remote/             HttpClient (REST), Mappers (JSON ↔ model domain)
│   ├── local/              SessionStore (token, địa chỉ máy chủ)
│   └── repository/         *RepositoryImpl
├── di/AppContainer.kt      nối data → domain (DI thủ công, đổi sang Hilt chỉ cần sửa file này)
└── presentation/           MVVM theo luồng một chiều (MVI)
    ├── common/MviViewModel State (bất biến) + Action (UI gửi vào) + Effect (sự kiện một lần ra UI)
    ├── auth/ search/ record/ post/ notifications/ profile/
    ├── moderation/         màn hình kiểm duyệt, xem xét cặp khớp
    ├── admin/              quản trị người dùng
    └── navigation/
```

Phụ thuộc chỉ đi một chiều: `presentation → domain ← data`. Mỗi màn hình có một ViewModel kế thừa `MviViewModel<State, Action, Effect>`. Màn hình chỉ vẽ theo `state` và gửi `onAction(...)`; điều hướng hay thông báo ngắn đi qua `effects`. Test (`app/src/test`) chạy bằng JUnit thuần với repository giả, không cần máy ảo: 18 test use case và 7 test ViewModel. Đường dẫn thư mục có dấu tiếng Việt làm Gradle lỗi trên Windows; cách tránh: `subst T: "<thư mục dự án>"` rồi chạy `T:\android\gradlew.bat :app:testDebugUnitTest`, xong thì `subst T: /D`.

## Chạy thử trên máy (Windows)

```bash
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python manage.py migrate
.venv/Scripts/python manage.py seed_demo
.venv/Scripts/python manage.py runserver
```

- Trang quản trị web: http://127.0.0.1:8000/admin/. Tài khoản `admin@demo.vn`, mật khẩu do `seed_demo` in ra ở lần đầu; lấy mật khẩu mới bằng `seed_demo --reset-admin-password`, hoặc tạo tài khoản riêng bằng `createsuperuser`.
- Quét so khớp: **quản trị viên bấm nút** trong app (🛡 Duyệt → thẻ *Quét so khớp*) hoặc trên `/admin/` (danh sách Cặp khớp). *Quét nhanh* chỉ xử lý nội dung mới/vừa sửa; *Quét kỹ* quét lại mọi mục còn mở với ngưỡng thấp hơn. Vẫn chạy được bằng lệnh `manage.py run_matching`.
- Test backend: `manage.py test tests` (90 test).

### App Android

1. Mở `android/` bằng Android Studio. Đường dẫn có dấu đã được cho phép (`android.overridePathCheck=true`). **Riêng unit test** chỉ chạy được khi project nằm ở thư mục không dấu, do trình chạy test trên Windows không đọc được đường dẫn có dấu; ví dụ clone vào `C:\code\tim-mo-liet-si`.
2. Chạy backend, rồi nối cổng từ máy ảo/điện thoại về máy tính (chạy lại mỗi khi khởi động lại máy ảo):

   ```bash
   adb reverse tcp:8000 tcp:8000
   ```

3. Bản debug gọi `http://127.0.0.1:8000/api/`. Muốn đổi sang IP LAN (`runserver 0.0.0.0:8000`) thì bấm dòng "Máy chủ: …" ở cuối màn hình đăng nhập. Bản release chỉ gọi HTTPS; sửa `API_BASE_URL` trong `android/app/build.gradle.kts`.

**Màn hình trắng, logcat trống?** Trường hợp này do máy ảo chứ không phải app: LDPlayer đôi khi bị treo phần tạo process, và `adb shell "ps -A | grep timmo"` không thấy process nào. Khởi động lại máy ảo là hết. Lần mở đầu tiên sau khi cài bản debug có thể mất 10–15 giây.

## Triển khai lên VPS

```bash
cp .env.example .env        # điền DJANGO_SECRET_KEY, POSTGRES_PASSWORD, DOMAIN…
docker compose up -d --build
docker compose exec web python manage.py createsuperuser
```

Caddy tự xin chứng chỉ HTTPS. Không còn worker quét định kỳ: quản trị viên bấm nút quét khi cần. Sao lưu bằng `deploy/backup.sh` qua crontab. Dữ liệu thật phải được chép lên VPS bằng tay (không có trong git), sau đó chạy `import_lietsi_ccb`.

## Cập nhật sau khi phát hành

Chi tiết trong [QUY_TRINH_DU_LIEU.md](QUY_TRINH_DU_LIEU.md) (quy trình dữ liệu, khi nào gọi DeepSeek và chi phí).

- **Nhập tăng dần**: mỗi dòng nguồn có mã băm (`row_hash`). Nạp lại cùng file chỉ thêm vài dòng thì chỉ vài dòng đó được ghi. Dòng đổi nội dung được cập nhật. Dòng không còn trong file được giữ lại.
- **App tự cập nhật**: dữ liệu luôn lấy từ máy chủ, màn hình tìm kiếm tự tải lại khi quay lại app. Lời khuyên đăng bài, thông báo chung và phiên bản tối thiểu được điều khiển qua `/api/app-config/` (Django admin → Job states → `app_config`). Bản app mới phát hành qua Google Play, nơi tự cập nhật.

## Chưa làm trong bản này

- Thông báo đẩy FCM trên Android (backend đã sẵn sàng; app đang lấy thông báo qua API). Cần tạo dự án Firebase và thêm `google-services.json`.
- Đăng nhập bằng Google hoặc OTP số điện thoại.
- Quy trình xác minh với cơ quan nhà nước, ADN: nằm ngoài phạm vi hệ thống, đúng như file phân tích.
- Đo độ chính xác so khớp trên dữ liệu đã được kiểm duyệt viên duyệt, để tinh chỉnh trọng số và ngưỡng.
