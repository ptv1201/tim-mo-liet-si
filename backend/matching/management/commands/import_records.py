"""Nhập bản ghi liệt sĩ từ CSV (UTF-8, có dòng tiêu đề).

Cột: full_name, aliases, birth_year, hometown, unit, death_year, cemetery, grave_location, source_ref
    python manage.py import_records du_lieu.csv --source "Nghĩa trang LS Trường Sơn"
Chỉ nhập dữ liệu bạn có quyền sử dụng.
"""
import csv

from django.core.management.base import BaseCommand, CommandError

from matching.models import MartyrRecord


def _int(v):
    try:
        return int(str(v).strip()) or None
    except (TypeError, ValueError):
        return None


class Command(BaseCommand):
    help = "Nhập bản ghi liệt sĩ từ file CSV"

    def add_arguments(self, parser):
        parser.add_argument("csv_path")
        parser.add_argument("--source", required=True)

    def handle(self, csv_path, source, **_):
        created = updated = 0
        try:
            f = open(csv_path, encoding="utf-8-sig", newline="")
        except OSError as e:
            raise CommandError(e)
        with f:
            for i, row in enumerate(csv.DictReader(f), start=1):
                name = (row.get("full_name") or "").strip()
                if not name:
                    continue
                ref = (row.get("source_ref") or "").strip() or f"row-{i}"
                _, is_new = MartyrRecord.objects.update_or_create(
                    source=source, source_ref=ref,
                    defaults={
                        "full_name": name, "aliases": row.get("aliases", "").strip(),
                        "birth_year": _int(row.get("birth_year")), "death_year": _int(row.get("death_year")),
                        "hometown": row.get("hometown", "").strip(), "unit": row.get("unit", "").strip(),
                        "cemetery": row.get("cemetery", "").strip(), "grave_location": row.get("grave_location", "").strip(),
                    },
                )
                created += is_new
                updated += not is_new
        self.stdout.write(self.style.SUCCESS(f"Đã nhập {created} bản ghi mới, cập nhật {updated}."))
