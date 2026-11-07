#!/bin/sh
# Sao lưu CSDL hằng ngày. Thêm vào crontab của VPS:
#   0 3 * * * cd /duong/dan/du-an && ./deploy/backup.sh >> backup.log 2>&1
# Đẩy ra Cloudflare R2/S3 bằng rclone (cấu hình remote tên "r2" trước bằng `rclone config`).
set -eu
STAMP=$(date +%Y%m%d-%H%M)
mkdir -p backups
docker compose exec -T db pg_dump -U timmo -Fc timmo > "backups/timmo-$STAMP.dump"
if command -v rclone >/dev/null 2>&1; then
  rclone copy "backups/timmo-$STAMP.dump" r2:timmo-backups/
fi
# Giữ 14 bản gần nhất trên máy
ls -1t backups/timmo-*.dump | tail -n +15 | xargs -r rm --
echo "Đã sao lưu backups/timmo-$STAMP.dump"
