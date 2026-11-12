"""Chỉ mục trigram cho tìm kiếm bản ghi liệt sĩ trên PostgreSQL (SQLite bỏ qua)."""
from django.db import migrations


def forwards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(
        "CREATE INDEX IF NOT EXISTS record_search_trgm ON matching_martyrrecord USING gin (search_text gin_trgm_ops)"
    )


def backwards(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute("DROP INDEX IF EXISTS record_search_trgm")


class Migration(migrations.Migration):
    dependencies = [("matching", "0003_alter_martyrrecord_options_martyrrecord_burial_story_and_more")]
    operations = [migrations.RunPython(forwards, backwards)]
