#!/bin/sh
# Sao lưu CSDL SQLite hằng ngày (bản triển khai docker-compose.sqlite.yml). Thêm vào crontab của VPS:
#   30 3 * * * cd ~/timmo && ./deploy/backup_sqlite.sh >> backup.log 2>&1
# Dùng API backup của SQLite nên chép an toàn cả khi web đang chạy. Giữ 3 bản trên máy (mỗi bản ~1 GB sau nén);
# nếu đã cấu hình rclone remote tên "r2" thì đẩy thêm lên Cloudflare R2.
set -eu
STAMP=$(date +%Y%m%d-%H%M)
mkdir -p data/backups
docker compose -f docker-compose.sqlite.yml exec -T web python -c "
import sqlite3
src = sqlite3.connect('/app/data/db.sqlite3')
dst = sqlite3.connect('/app/data/backups/db-$STAMP.sqlite3')
src.backup(dst)
dst.close(); src.close()
"
gzip "data/backups/db-$STAMP.sqlite3"
if command -v rclone >/dev/null 2>&1; then
  rclone copy "data/backups/db-$STAMP.sqlite3.gz" r2:timmo-backups/
fi
ls -1t data/backups/db-*.sqlite3.gz | tail -n +4 | xargs -r rm --
echo "Đã sao lưu data/backups/db-$STAMP.sqlite3.gz"
