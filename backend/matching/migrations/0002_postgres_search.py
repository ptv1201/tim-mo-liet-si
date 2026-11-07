"""Bật pg_trgm và tạo chỉ mục trigram trên PostgreSQL. Trên SQLite thì bỏ qua."""
from django.db import migrations


def forwards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    schema_editor.execute(
        "CREATE INDEX IF NOT EXISTS matchitem_name_trgm ON matching_matchitem USING gin (norm_name gin_trgm_ops)"
    )
    schema_editor.execute(
        "CREATE INDEX IF NOT EXISTS post_search_trgm ON community_post USING gin (search_text gin_trgm_ops)"
    )


def backwards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute("DROP INDEX IF EXISTS matchitem_name_trgm")
    schema_editor.execute("DROP INDEX IF EXISTS post_search_trgm")


class Migration(migrations.Migration):
    dependencies = [("matching", "0001_initial"), ("community", "0001_initial")]
    operations = [migrations.RunPython(forwards, backwards)]
