"""Tạo nhóm Kiểm duyệt viên / Quản trị viên kèm quyền trên trang quản trị,
và đánh dấu các bài đăng có từ trước là đã duyệt (để không biến mất khỏi danh sách)."""
from django.contrib.auth.management import create_permissions
from django.db import migrations

MODERATOR_PERMS = {
    "community": {"post": "change view", "comment": "change view", "report": "change view",
                  "postimage": "view delete", "profile": "view"},
    "matching": {"matchpair": "change view", "case": "change view", "casemember": "view",
                 "martyrrecord": "change view", "matchitem": "view", "extraction": "view", "auditlog": "view"},
}
ADMIN_EXTRA = {"auth": {"user": "change view"}, "community": {"profile": "change view"},
               "matching": {"martyrrecord": "add change view delete"}}


def forwards(apps, schema_editor):
    for app_config in apps.get_app_configs():
        app_config.models_module = True
        create_permissions(app_config, apps=apps, verbosity=0)
        app_config.models_module = None
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")

    def perms(spec):
        out = []
        for app, models in spec.items():
            for model, actions in models.items():
                for act in actions.split():
                    p = Permission.objects.filter(content_type__app_label=app, codename=f"{act}_{model}").first()
                    if p:
                        out.append(p)
        return out

    mod, _ = Group.objects.get_or_create(name="Kiểm duyệt viên")
    mod.permissions.add(*perms(MODERATOR_PERMS))
    adm, _ = Group.objects.get_or_create(name="Quản trị viên")
    adm.permissions.add(*perms(MODERATOR_PERMS), *perms(ADMIN_EXTRA))

    Post = apps.get_model("community", "Post")
    Post.objects.filter(review_status="pending").update(review_status="approved")


class Migration(migrations.Migration):
    dependencies = [
        ("community", "0002_post_burial_story_post_contact_info_and_more"),
        ("matching", "0003_alter_martyrrecord_options_martyrrecord_burial_story_and_more"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
