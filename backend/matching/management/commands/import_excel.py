"""Nhập danh sách liệt sĩ từ file Excel/CSV bất kỳ (tự nhận dòng tiêu đề và tên cột).

    python manage.py import_excel "<file>.xlsx" --source "Danh sách LS xã Hải Anh"            # xem trước
    python manage.py import_excel "<file>.xlsx" --source "Danh sách LS xã Hải Anh" --apply    # nhập thật
    python manage.py import_excel "<file>.csv"  --source "..." --sheet "Sheet2"

Chạy lại được: dòng giống hệt bỏ qua, dòng đổi thì cập nhật (xem matching/excel_import.py).
"""
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from matching.excel_import import ExcelImportError, import_file


class Command(BaseCommand):
    help = "Nhập file Excel/CSV danh sách liệt sĩ có cấu trúc cột bất kỳ"

    def add_arguments(self, parser):
        parser.add_argument("path")
        parser.add_argument("--source", required=True, help="Tên nguồn dữ liệu (ghi vào từng bản ghi)")
        parser.add_argument("--sheet")
        parser.add_argument("--apply", action="store_true", help="Nhập thật (mặc định chỉ xem trước)")
        parser.add_argument("--official", action="store_true", help="Đánh dấu nguồn chính thống (cơ quan nhà nước)")

    def handle(self, path, source, sheet, apply, official, **opts):
        p = Path(path)
        if not p.exists():
            raise CommandError(f"Không thấy {p}")
        try:
            res = import_file(p.read_bytes(), p.name, source, dry_run=not apply, sheet=sheet,
                              source_kind="official" if official else "community", log=self.stdout.write)
        except ExcelImportError as e:
            raise CommandError(str(e)) from e
        d = res.as_dict()
        self.stdout.write(f"Sheet '{d['sheet']}', tiêu đề ở dòng {d['header_row']}")
        self.stdout.write("Cột nhận ra: " + ", ".join(f"{k}←'{v}'" for k, v in d["mapping"].items()))
        if d["unmapped"]:
            self.stdout.write(f"Cột không dùng: {d['unmapped']}")
        self.stdout.write(f"{d['rows_ok']}/{d['rows_total']} dòng hợp lệ ({d['nameless']} mộ chưa rõ tên: nhập nhưng không so khớp); "
                          f"bỏ qua: {d['skipped']}")
        for w in d["warnings"][:20]:
            self.stdout.write(self.style.WARNING("  " + w))
        self.stdout.write(json.dumps(d["preview"][:5], ensure_ascii=False, indent=1))
        if apply:
            self.stdout.write(self.style.SUCCESS(f"Đã nhập: {d['sync']}"))
        else:
            self.stdout.write(self.style.WARNING("Chỉ xem trước. Thêm --apply để nhập."))
