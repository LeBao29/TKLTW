"""Retire the statistics specialist role; retain users and unrelated assignments."""
from django.db import migrations


def retire_statistics_group(apps, schema_editor):
    db = schema_editor.connection.alias
    Group = apps.get_model("auth", "Group")
    Group.objects.using(db).filter(name="Ban thống kê và báo cáo").delete()


class Migration(migrations.Migration):
    dependencies = [("accounts", "0005_merge_user_management_groups")]
    # Former membership cannot be inferred after removal; no automatic reverse.
    operations = [migrations.RunPython(retire_statistics_group)]
