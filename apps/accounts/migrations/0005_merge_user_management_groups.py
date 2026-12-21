"""Merge the two built-in account-management groups without changing user records."""
from django.db import migrations


LEGACY_NAMES = ("Ban quản lý hồ sơ sinh viên", "Ban quản lý hồ sơ doanh nghiệp")
MERGED_NAME = "Ban quản lý người dùng"


def merge_user_management_groups(apps, schema_editor):
    db = schema_editor.connection.alias
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    User = apps.get_model("accounts", "User")

    # 0004 creates these permissions even before post_migrate on fresh installs.
    permissions = list(Permission.objects.using(db).filter(
        content_type__app_label="accounts", content_type__model="user",
        codename__in=("manage_students", "manage_companies"),
    ))
    if len(permissions) != 2:
        raise RuntimeError("Missing account-management permissions from migration 0004")
    merged, _ = Group.objects.using(db).get_or_create(name=MERGED_NAME)
    # A merged built-in group has exactly its intended permissions, not the
    # union of arbitrary custom permissions of the old groups.
    merged.permissions.set(permissions)
    old_groups = Group.objects.using(db).filter(name__in=LEGACY_NAMES)
    for member in User.objects.using(db).filter(groups__in=old_groups).distinct().iterator():
        member.groups.add(merged)
    old_groups.delete()


class Migration(migrations.Migration):
    dependencies = [("accounts", "0004_merge_specialist_groups")]
    # Irreversible: after merging, original membership cannot be inferred.
    operations = [migrations.RunPython(merge_user_management_groups)]
