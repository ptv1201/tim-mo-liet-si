# Hướng dẫn triển khai lên máy chủ thật với chi phí thấp nhất

**Phương án:** máy chủ ảo (VPS) đặt tại Việt Nam + tên miền `.id.vn` + bản chạy tiết kiệm dùng file SQLite (chỉ 2 container) + phát app bằng file APK, sau đó mới đưa lên Google Play nếu cần.

Giá trong tài liệu là **mức tham khảo tháng 12/2026**, gom từ các trang so sánh. Xem lại giá trên trang nhà cung cấp trước khi trả tiền.

> Các bước có tiền, tài khoản, mật khẩu, CCCD (đăng ký, thanh toán, eKYC) **bạn tự làm**. Tài liệu chỉ hướng dẫn.

---

## 0. Tóm tắt chi phí

| Khoản | Phương án rẻ nhất | Chi phí |
|---|---|---|
| Tên miền | `.id.vn` cho cá nhân | **0 đ** nếu thuộc diện miễn phí (mục 2). Nếu không, phí khá thấp |
| VPS Việt Nam 2 vCPU / 4 GB RAM / 40–50 GB SSD | Nhà cung cấp nhỏ, trả trước 12 tháng | khoảng **75.000–130.000 đ/tháng** (khoảng 0,9–1,6 triệu đ/năm) |
| | Nhà cung cấp lớn hơn (Vietnix, AZDIGI…), trả theo tháng | khoảng 190.000–350.000 đ/tháng |
| Chứng chỉ HTTPS | Let's Encrypt, Caddy tự lấy | 0 đ |
| Phân phối app | Gửi file APK trực tiếp | 0 đ |
| | Google Play | 25 USD **một lần**, không phí hằng tháng |
| DeepSeek | Để trống khóa, không dùng | 0 đ |
| Sao lưu | Tải bản sao lưu về máy tính của bạn hằng tuần | 0 đ |

**Tổng tối thiểu:** khoảng **1–1,6 triệu đồng cho năm đầu**, chỉ tiền VPS, nếu tên miền được miễn phí và phát app bằng APK.

### Vì sao chọn bản SQLite

Bản đầy đủ (`docker-compose.yml`) chạy thêm PostgreSQL, tốn RAM hơn và phải chuyển dữ liệu sang. Bản tiết kiệm (`docker-compose.sqlite.yml`) dùng nguyên file `db.sqlite3` đang chạy trên máy bạn, chỉ gồm Django và Caddy. Bản này đủ cho bảo vệ đồ án và số người dùng nhỏ. Khi có nhiều người dùng thật thì chuyển sang PostgreSQL (mục 12).

---

## 1. Chuẩn bị

- **CCCD gắn chip** và **điện thoại có camera**, để xác thực eKYC khi đăng ký `.id.vn`.
- Tài khoản ngân hàng có app (chuyển khoản / VietQR) để trả tiền VPS.
- Máy tính Windows đang có dự án. Toàn bộ mã **đã được commit**, cần **đẩy lên GitHub** trước khi làm bước 5.
- Dữ liệu cần chép lên máy chủ:

| Dữ liệu | Dung lượng |
|---|---|
| `backend/db.sqlite3` | 2,2 GB |
| `backend/media` | 1,3 GB |

---

## 2. Bước 1: Đăng ký tên miền `.id.vn`

`.id.vn` là tên miền cấp 2 dành cho **cá nhân** là công dân Việt Nam. Mỗi số CCCD được một tên miền miễn phí.

### Diện được miễn phí

Theo các tin công bố:
- **Thông tư 149/2026/TT-BTC** (hiệu lực 23/11/2026) kéo dài việc miễn lệ phí đăng ký và phí duy trì cho `.id.vn` từ 01/01/2027 đến hết 31/12/2030.
- Báo chí nêu đối tượng là **công dân từ đủ 18 đến đủ 23 tuổi**, được miễn phí trong 3 năm.

Điều kiện chính xác xem ở bước đăng ký: hệ thống đọc ngày sinh từ CCCD trong bước eKYC và tự báo bạn có thuộc diện miễn phí không. Nếu không thuộc diện này, phí `.id.vn` vẫn thấp; xem giá ngay trên trang nhà đăng ký.

### Các bước

1. Vào trang một **nhà đăng ký tên miền .vn** có chương trình `.id.vn`, ví dụ Tenten, BKNS, Vinahost, Mắt Bão, PA Việt Nam, iNET. Tạo tài khoản bằng email của bạn.
2. Tìm tên còn trống, ví dụ `timmolietsi.id.vn` hoặc `tenban.id.vn`.
3. Chọn đăng ký **cá nhân**, khai đúng họ tên, ngày sinh, địa chỉ như trên CCCD.
4. **eKYC:** chụp hai mặt CCCD và chụp khuôn mặt bằng điện thoại.
   - Khai sai hồ sơ eKYC thì rất khó sửa, nên kiểm tra kỹ trước khi xác nhận.
   - Một số nơi hướng dẫn kích hoạt tài khoản định danh VNeID mức 2 trước.
5. Xác nhận. Tên miền thường kích hoạt trong vài phút đến vài giờ.
6. Ghi lại **ngày hết hạn**, đặt lịch nhắc **gia hạn trước 30 ngày** kể cả khi đang được miễn phí. Thủ tục gia hạn hỏi nhà đăng ký.

---

## 3. Bước 2: Thuê VPS tại Việt Nam

### Cấu hình tối thiểu

| Thành phần | Yêu cầu | Lý do |
|---|---|---|
| CPU | 2 vCPU | Lượt quét so khớp dùng nhiều CPU |
| RAM | **4 GB** | Có thể thử 2 GB kèm swap, nhưng lượt quét lớn dễ chậm hoặc hết bộ nhớ. Mình chưa thử cấu hình 2 GB |
| Ổ cứng | **≥ 40 GB SSD/NVMe** | CSDL 2,2 GB + ảnh 1,3 GB + Docker khoảng 5 GB + 3 bản sao lưu nén khoảng 3 GB |
| Hệ điều hành | Ubuntu 22.04 hoặc 24.04 LTS, 64-bit, có **quyền root (KVM)** | Không chọn gói "hosting" hay "VPS Windows" |
| Mạng | IPv4 riêng, băng thông không giới hạn hoặc ≥ 1 TB/tháng | |

### Chọn nhà cung cấp và cách trả để rẻ nhất

- **Trả trước 12 tháng** thường rẻ hơn trả tháng 40–60% ở các nhà cung cấp nhỏ. Ví dụ, một gói 2 vCPU/4 GB/50 GB NVMe được niêm yết 189.000 đ/tháng nếu trả theo tháng, nhưng khoảng 75.600 đ/tháng nếu trả từ 12 tháng.
- Đổi lại, nhà cung cấp nhỏ có rủi ro: hỗ trợ chậm, có thể đóng cửa giữa chừng. Vì vậy sao lưu ra ngoài (bước 9) là bắt buộc.
- **Cách an toàn:** thuê **1 tháng** trước, chạy thử xong mới gia hạn 12 tháng.
- Trước khi trả tiền, kiểm tra:
  - có **dùng thử hoặc hoàn tiền** trong vài ngày đầu không;
  - có cho **đổi hoặc nâng cấp gói** không;
  - giá đã gồm VAT chưa;
  - **chính sách khi quá hạn** (mục 11).

### Các bước

1. Tạo tài khoản trên trang nhà cung cấp.
2. Chọn gói VPS Linux theo bảng trên, hệ điều hành **Ubuntu 24.04**, vị trí Hà Nội hoặc TP.HCM, chu kỳ 1 tháng để thử.
3. Thanh toán:
   - Chọn **chuyển khoản / VietQR**, quét mã bằng app ngân hàng.
   - Giữ đúng **nội dung chuyển khoản** (mã đơn hàng) để đơn tự kích hoạt.
   - Lưu ảnh biên lai. Cần hóa đơn VAT thì khai thông tin ngay lúc đặt.
4. Sau 5–30 phút, email gửi về có **IP**, tài khoản `root` và mật khẩu. Đổi mật khẩu ngay lần đăng nhập đầu.

---

## 4. Bước 3: Trỏ tên miền về VPS

Trong trang quản lý tên miền của nhà đăng ký, mục **DNS**, tạo bản ghi:

| Loại | Tên (Host) | Giá trị | TTL |
|---|---|---|---|
| A | `@` | IP của VPS | 300 |

Đợi 5–30 phút rồi kiểm tra trên máy Windows. Kết quả phải ra đúng IP của VPS.

```powershell
nslookup timmolietsi.id.vn
```

---

## 5. Bước 4: Cài máy chủ (làm một lần)

### Đăng nhập lần đầu từ PowerShell

```powershell
ssh root@IP_CUA_VPS
```

### Lệnh chạy trên máy chủ

Chép từng khối và dán vào cửa sổ SSH.

```bash
# 1) Cập nhật hệ điều hành
apt update && apt -y upgrade

# 2) Tạo người dùng riêng (đặt mật khẩu mạnh khi được hỏi)
adduser timmo
usermod -aG sudo timmo

# 3) Tường lửa: chỉ mở SSH, HTTP, HTTPS
ufw allow OpenSSH && ufw allow 80 && ufw allow 443 && ufw --force enable

# 4) Bộ nhớ ảo 2 GB, đỡ hết RAM khi chạy lượt quét
fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab

# 5) Cài Docker và Git
apt -y install docker.io docker-compose-v2 git
usermod -aG docker timmo
```

Nếu `docker-compose-v2` không có trong kho phần mềm, cài theo hướng dẫn chính thức: https://docs.docker.com/engine/install/ubuntu/

Gõ `exit`, rồi đăng nhập lại bằng người dùng mới:

```powershell
ssh timmo@IP_CUA_VPS
```

Kiểm tra: `docker compose version` phải in ra số phiên bản.

**Tăng bảo mật (không bắt buộc):** tạo khóa SSH trên Windows bằng `ssh-keygen -t ed25519`, chép khóa lên bằng `type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh timmo@IP_CUA_VPS "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys"`, rồi tắt đăng nhập bằng mật khẩu.

---

## 6. Bước 5: Lấy mã nguồn

Mã nằm ở GitHub `ptv1201/tim-mo-liet-si`.

> **Lưu ý:** công việc hiện nằm trên nhánh `docs/huong-dan-bao-ve` và **chưa đẩy lên GitHub**. Cần làm một trong hai việc:
> - đẩy nhánh lên rồi clone đúng nhánh, như lệnh dưới đây;
> - gộp nhánh vào `main` rồi clone bình thường.

```bash
cd ~
git clone -b docs/huong-dan-bao-ve https://github.com/ptv1201/tim-mo-liet-si.git timmo
cd timmo
```

Nếu repo để riêng tư, GitHub sẽ hỏi mật khẩu. Nhập **Personal access token** (GitHub → Settings → Developer settings → Fine-grained token, quyền *Contents: Read-only* cho đúng repo này), không nhập mật khẩu GitHub.

---

## 7. Bước 6: Tạo file cấu hình `.env`

```bash
cp .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(50))"   # chép chuỗi in ra làm DJANGO_SECRET_KEY
nano .env
```

Sửa các dòng sau. Lưu bằng Ctrl+O, Enter; thoát bằng Ctrl+X.

```
DJANGO_SECRET_KEY=<chuỗi vừa tạo>
DJANGO_ALLOWED_HOSTS=timmolietsi.id.vn
DJANGO_CSRF_TRUSTED_ORIGINS=https://timmolietsi.id.vn
DOMAIN=timmolietsi.id.vn
DEEPSEEK_API_KEY=
MATCH_IMAGES_PER_RUN=0
```

- `POSTGRES_PASSWORD` không dùng trong bản SQLite, để nguyên cũng được.
- `DEEPSEEK_API_KEY` để trống thì không tốn phí; hệ thống chỉ dùng luật so khớp.
- File `.env` không bao giờ được đưa lên GitHub.

---

## 8. Bước 7: Chép dữ liệu từ máy Windows lên VPS

**1) Trên Windows, tắt `runserver` và mọi lệnh đang chạy, rồi gom file WAL vào file chính:**

```powershell
cd "C:\Users\Admin\Desktop\nhất định thành công\backend"; .\.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('db.sqlite3'); c.execute('PRAGMA wal_checkpoint(TRUNCATE)'); c.close()"
```

**2) Tạo thư mục dữ liệu trên VPS:**

```powershell
ssh timmo@IP_CUA_VPS "mkdir -p ~/timmo/data"
```

**3) Chép cơ sở dữ liệu**, mất 10–40 phút tùy mạng:

```powershell
scp "C:\Users\Admin\Desktop\nhất định thành công\backend\db.sqlite3" timmo@IP_CUA_VPS:~/timmo/data/
```

**4) Chép ảnh:**

```powershell
scp -r "C:\Users\Admin\Desktop\nhất định thành công\backend\media" timmo@IP_CUA_VPS:~/timmo/data/
```

Nếu `scp` bị ngắt giữa chừng, chạy lại lệnh đó.

**5) Trên VPS, cấp quyền cho người dùng trong container** (uid 1000):

```bash
cd ~/timmo && sudo chown -R 1000:1000 data && ls -la data
```

---

## 9. Bước 8: Chạy hệ thống

```bash
cd ~/timmo
docker compose -f docker-compose.sqlite.yml up -d --build
docker compose -f docker-compose.sqlite.yml ps
docker compose -f docker-compose.sqlite.yml logs -f web
```

- Lần đầu build mất 3–10 phút.
- `ps` phải cho thấy `web` và `caddy` ở trạng thái *running*.
- Xem log `web` cho tới khi thấy dòng Gunicorn `Listening at: http://0.0.0.0:8000`, rồi nhấn Ctrl+C để thoát.

Để khỏi gõ `-f` mỗi lần, chạy:

```bash
echo 'export COMPOSE_FILE=docker-compose.sqlite.yml' >> ~/.bashrc && source ~/.bashrc
```

Từ đó chỉ cần `docker compose ps`, `docker compose logs web`…

### Kiểm tra

| Mở | Kết quả đúng |
|---|---|
| `https://timmolietsi.id.vn/api/health/` | `{"ok": true}`, có ổ khóa HTTPS |
| `https://timmolietsi.id.vn/admin/` | Trang đăng nhập quản trị |

### Nếu có lỗi

| Hiện tượng | Cách xử lý |
|---|---|
| Không vào được trang | `nslookup` đã ra đúng IP chưa; `sudo ufw status` có mở 80/443 không |
| Lỗi chứng chỉ | `docker compose logs caddy`: thường do DNS chưa trỏ đúng; sửa xong chạy `docker compose restart caddy` |
| `web` khởi động lại liên tục | `docker compose logs web`: lỗi quyền ghi thì chạy lại lệnh `chown` ở bước 7; lỗi `DisallowedHost` thì sửa `DJANGO_ALLOWED_HOSTS` trong `.env` rồi chạy `docker compose up -d` |

> `docker-compose.sqlite.yml` và `deploy/backup_sqlite.sh` được viết theo cấu hình có sẵn của dự án nhưng **chưa chạy thử trên VPS thật**. Máy làm đồ án không có Docker. Gặp lỗi thì gửi mình log của `docker compose logs web`.

---

## 10. Bước 9: Bảo mật và sao lưu (bắt buộc trước khi cho người ngoài dùng)

### Bảo mật

1. **Đổi mật khẩu ba tài khoản demo** (`admin@demo.vn`, `kiemduyet@demo.vn`, `nguoidung@demo.vn`) trên trang `/admin/`. Mật khẩu cũ đã ghi trong báo cáo nên coi như công khai.
2. Tạo tài khoản quản trị riêng nếu muốn:

   ```bash
   docker compose exec web python manage.py createsuperuser
   ```

3. Không mở thêm cổng nào ngoài 22, 80, 443.

### Sao lưu tự động hằng ngày (miễn phí)

```bash
chmod +x deploy/backup_sqlite.sh
./deploy/backup_sqlite.sh                     # chạy thử một lần
crontab -e                                    # thêm dòng dưới đây vào cuối file
30 3 * * * cd ~/timmo && ./deploy/backup_sqlite.sh >> backup.log 2>&1
```

Script giữ 3 bản nén gần nhất trong `data/backups/`.

### Kéo bản sao lưu về máy Windows mỗi tuần

Đây là bản sao duy nhất nằm ngoài VPS nếu nhà cung cấp gặp sự cố:

```powershell
scp "timmo@IP_CUA_VPS:~/timmo/data/backups/*.gz" "$env:USERPROFILE\Documents\saoluu_timmo\"
```

Muốn tự động đẩy lên mây thì có thể dùng Cloudflare R2 (10 GB miễn phí, nhưng phải khai báo phương thức thanh toán) bằng `rclone config`, đặt tên remote là `r2`.

---

## 11. Nếu không đóng phí đúng hạn thì sao

### VPS (khoản phải trả định kỳ duy nhất)

Thông thường:
1. Nhà cung cấp gửi email nhắc trước hạn vài ngày.
2. Quá hạn thì VPS bị **tạm ngưng**: tắt máy, trang web và app không kết nối được, dữ liệu vẫn còn.
3. Nếu vẫn không gia hạn trong một số ngày theo điều khoản, VPS bị **xóa vĩnh viễn kèm dữ liệu**. Thường là vài ngày đến vài tuần, mỗi nơi một khác, nên đọc mục thanh toán/chấm dứt trong điều khoản trước khi thuê.

Hậu quả:
- App vẫn cài trên điện thoại người dùng, nhưng báo lỗi không tải được dữ liệu.
- Nếu app đã lên Google Play, trang app vẫn còn nhưng không dùng được, và có thể bị người dùng báo cáo.

Cách giảm rủi ro:
- Trả trước 12 tháng, giá vừa rẻ hơn vừa ít lo quên hạn.
- Luôn có bản sao lưu mới trên máy Windows (bước 9).
- Có bản sao lưu thì khi thuê lại VPS ở bất kỳ đâu, chỉ cần làm lại bước 4–8 với file sao lưu (giải nén thành `db.sqlite3`) và trỏ lại DNS. Tên miền giữ nguyên.
- Muốn dừng hẳn sau khi bảo vệ: sao lưu, tải về, rồi hủy gói. Không mất thêm tiền.

### Tên miền `.id.vn`

- Hết hạn mà không gia hạn thì tên miền **ngừng hoạt động**: app và web không gọi được máy chủ dù VPS vẫn chạy.
- Sau thời gian chờ, tên miền bị thu hồi và người khác có thể đăng ký.
- Kể cả khi được miễn phí vẫn phải theo dõi hạn và gia hạn.

### Google Play

- Không có phí duy trì. 25 USD chỉ trả một lần.
- Tài khoản không hoạt động lâu, hoặc app không cập nhật theo yêu cầu API mới của Google, thì app có thể bị ẩn khỏi cửa hàng.

---

## 12. Bước 10: Đưa ứng dụng Android tới người dùng

### a) Sửa địa chỉ máy chủ và tạo bản phát hành

1. Trong `android/app/build.gradle.kts`, khối `release`, đổi `https://timmolietsi.vn/api/` thành `https://timmolietsi.id.vn/api/` (tên miền thật của bạn).
2. Tăng `versionCode` mỗi lần phát hành bản mới. Ở trang quản trị, khóa `app_config` có `min_version_code` / `latest_version_code` để nhắc hoặc buộc người dùng cập nhật.
3. Android Studio → **Build → Generate Signed App Bundle / APK** → tạo **keystore** mới.
   - **Cất giữ file keystore và mật khẩu ở 2 nơi.** Mất là không phát hành bản cập nhật được nữa.
   - File keystore không được đưa lên GitHub; `.gitignore` đã chặn `*.jks` và `*.keystore`.

### b) Cách 1: gửi file APK (miễn phí, không phải chờ duyệt)

- Chọn **APK**, bản *release*.
- Gửi file cho người dùng qua Zalo, Google Drive, hoặc đặt link tải trên trang web.
- Người dùng bật "Cho phép cài ứng dụng từ nguồn này" khi điện thoại hỏi.
- Đủ cho bảo vệ đồ án và thử nghiệm với người quen.

### c) Cách 2: Google Play (25 USD một lần, phải chờ)

1. **Tạo tài khoản nhà phát triển** tại play.google.com/console:
   - trả 25 USD bằng thẻ Visa/Mastercard có bật thanh toán quốc tế;
   - xác minh danh tính bằng giấy tờ, việc này có thể mất vài ngày;
   - xác minh có thiết bị Android.
2. **Chuẩn bị hồ sơ app:**
   - tên, mô tả, ảnh chụp màn hình, biểu tượng 512×512;
   - **đường link chính sách quyền riêng tư**, có thể đặt trên chính tên miền của bạn;
   - mẫu **An toàn dữ liệu** (khai báo app thu thập họ tên, liên hệ…);
   - bảng câu hỏi phân loại nội dung;
   - tài khoản thử cho người duyệt của Google.
3. **Thử nghiệm kín bắt buộc với tài khoản cá nhân mới** (tạo sau 13/11/2023): tải bản **App Bundle (.aab)** lên kênh *Closed testing*, mời **ít nhất 12 người thử**. Họ phải **tham gia liên tục 14 ngày**; số người giảm xuống dưới 12 thì có thể phải đếm lại từ đầu.
4. Đủ 14 ngày thì bấm **Apply for production**. Google xét duyệt, thường **vài ngày, có khi đến 1–3 tuần** với lần đầu.
5. **Mỗi bản cập nhật sau đó cũng phải duyệt**, thường từ vài giờ đến vài ngày.

**Tổng thời gian lên Google Play lần đầu: khoảng 3–5 tuần.** Nếu sắp bảo vệ, dùng cách 1 trước và bắt đầu thử nghiệm kín song song.

---

## 13. Vận hành hằng ngày

| Việc | Lệnh hoặc cách làm |
|---|---|
| Cập nhật phiên bản mới | `cd ~/timmo && git pull && docker compose up -d --build` (migration tự chạy) |
| Quét so khớp | Bấm nút trong app (🛡 Duyệt), hoặc `docker compose exec web python manage.py run_matching --no-images` |
| Xem log | `docker compose logs --tail 200 web` |
| Khởi động lại | `docker compose restart web` |
| Dung lượng ổ | `df -h`; xóa image cũ bằng `docker image prune -f` |
| Theo dõi máy chủ còn sống | UptimeRobot (miễn phí) gọi `https://timmolietsi.id.vn/api/health/` mỗi 5 phút, báo về email |
| Cập nhật dữ liệu nguồn | Crawler cần Chrome/Selenium mà image Docker không có. Chạy crawler trên máy Windows, rồi nhập file CSV/Excel qua chức năng nhập trong app hoặc chép CSDL mới lên. Mình chưa thử nút "Cập nhật nguồn" trong app trên VPS |
| Đọc ảnh bằng DeepSeek | Vẫn **tạm dừng** (`MATCH_IMAGES_PER_RUN=0`). Chỉ bật khi quyết định chi tiền |

### Khi đông người dùng: chuyển sang PostgreSQL

Dùng `docker-compose.yml` (có sẵn PostgreSQL và sao lưu `deploy/backup.sh`), chép dữ liệu bằng `pgloader` ở chế độ chỉ dữ liệu. Đường này **chưa được thử với toàn bộ dữ liệu**. Cần thì mình viết lệnh cụ thể.

---

## 14. Pháp lý (đối chiếu văn bản gốc trước khi mở rộng)

- **Nội dung do người dùng đăng:** theo Nghị định 147/2024/NĐ-CP, mô hình này có thể thuộc diện đăng ký hoặc cấp phép khi hoạt động thật ở quy mô lớn. Bản chạy thử cho đồ án nên hỏi giảng viên trước.
- **Dữ liệu cá nhân:** áp dụng Luật Bảo vệ dữ liệu cá nhân (hiệu lực 01/01/2026). Cần:
  - trang chính sách quyền riêng tư;
  - xin đồng ý khi thu thập;
  - cho người dùng yêu cầu xóa dữ liệu.

  Hệ thống đã ẩn liên hệ cho tới khi hai bên đồng ý (luật D11).
- **Nguồn dữ liệu:**
  - xin phép quản trị nhóm Facebook trước khi công khai bài lấy từ nhóm;
  - dữ liệu cộng đồng luôn ghi "chưa xác minh";
  - không thu ảnh bia mộ.

---

## 15. Danh sách kiểm tra

- [ ] Đẩy mã lên GitHub (nhánh `docs/huong-dan-bao-ve` hoặc gộp vào `main`)
- [ ] Đăng ký `timmolietsi.id.vn` (hoặc tên khác) qua eKYC; ghi ngày hết hạn
- [ ] Thuê VPS Việt Nam 2 vCPU / 4 GB / ≥ 40 GB, Ubuntu 24.04, thử 1 tháng
- [ ] Bản ghi A trỏ về IP, `nslookup` đúng
- [ ] Cài Docker, tường lửa, swap
- [ ] Clone mã, điền `.env`
- [ ] Gom WAL, chép `db.sqlite3` và `media/` vào `~/timmo/data`, `chown 1000:1000`
- [ ] `docker compose -f docker-compose.sqlite.yml up -d --build`; `/api/health/` trả `{"ok": true}` qua HTTPS
- [ ] Đổi mật khẩu ba tài khoản demo
- [ ] Bật sao lưu hằng ngày, kéo bản sao lưu về máy hằng tuần
- [ ] Sửa `API_BASE_URL`, build APK release, cài thử trên điện thoại thật
- [ ] (Tùy chọn) Google Play: tài khoản 25 USD, thử nghiệm kín 12 người × 14 ngày, nộp duyệt
- [ ] Gia hạn VPS 12 tháng khi đã chạy ổn

### Nguồn tham khảo (xem lại trước khi mua)

- [Bảng giá VPS giá rẻ VPSMMO (giá theo tháng và theo năm)](https://vpsmmo.vn/vps-gia-re-viet-nam/)
- [Top VPS Việt Nam giá rẻ 2026 – TND](https://www.tnd.vn/top-vps-viet-nam-gia-re-2026-so-sanh-7-nha-cung-cap-12925/)
- [VPS 2 core 4 GB RAM: chạy được gì và bảng giá – InterData](https://interdata.vn/blog/vps-2-core-4gb-ram/)
- [AZDIGI – so sánh VPS AZDIGI và Vietnix](https://azdigi.com/blog/kien-thuc-vps/azdigi-vs-vietnix-detailed-vps-comparison-from-actual-users)
- [Tên miền .id.vn, .biz.vn miễn phí 3 năm – Báo Pháp luật](https://doanhnhan.baophapluat.vn/ten-mien-vn-mien-phi-3-nam-mo-rong-co-hoi-hien-dien-so-cho-doanh-nghiep.html)
- [Việt Nam kéo dài miễn phí .id.vn, .biz.vn – Vietnam News](https://vietnamnews.vn/economy/1802210/viet-nam-extends-free-id-vn-biz-vn-domain-fees-to-three-years.html)
- [Lưu ý eKYC khi đăng ký .id.vn](https://quasa.io/vi/media/ten-mien-idvn-mien-phi-2-nam-chon-sai-ho-so-ekyc-rat-kho-sua)
- [Google Play – yêu cầu thử nghiệm cho tài khoản cá nhân mới](https://support.google.com/googleplay/android-developer/answer/14151465)
