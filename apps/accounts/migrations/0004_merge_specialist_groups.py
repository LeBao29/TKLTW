"""Reorganize named built-in groups; preserve users, custom groups and historical records."""
from django.db import migrations

STUDENT = "Ban quản lý hồ sơ sinh viên"
COMPANY = "Ban quản lý hồ sơ doanh nghiệp"
EVIDENCE = "Ban kiểm duyệt minh chứng"
REPORT = "Ban xử lý báo cáo vi phạm"
CATALOG = "Ban quản lý danh mục"
STATS = "Ban thống kê và báo cáo"

GROUPS = {
    STUDENT: ("accounts.manage_students",),
    COMPANY: ("accounts.manage_companies",),
    EVIDENCE: ("moderation.verify_certificate", "moderation.verify_company"),
    REPORT: ("moderation.handle_report", "moderation.monitor_opportunities", "moderation.moderate_content", "moderation.lock_reported_account"),
    CATALOG: tuple(f"catalogs.{action}_{model}" for model in ("school","major","position","skill") for action in ("view","add","change","delete")),
    STATS: ("dashboard.view_statistics","dashboard.export_statistics"),
}
ALIASES = {
    "Ban kiểm duyệt tin đăng": (REPORT,),
    "Kiểm duyệt tin tuyển dụng": (REPORT,),
    "Xử lý báo cáo": (REPORT,),
    "Kiểm duyệt hồ sơ": (EVIDENCE,),
    "Quản lý tài khoản": (STUDENT, COMPANY),
    "Thống kê": (STATS,),
}


def migrate_groups(apps, schema_editor):
    db = schema_editor.connection.alias
    Group = apps.get_model("auth","Group")
    Permission = apps.get_model("auth","Permission")
    ContentType = apps.get_model("contenttypes","ContentType")
    User = apps.get_model("accounts","User")
    groups = {}
    # Derive known permissions from historical model metadata, including fresh installs
    # where Django's post_migrate permission creation has not yet run.
    for name, codes in GROUPS.items():
        group, _ = Group.objects.using(db).get_or_create(name=name)
        perms = []
        for code in codes:
            app, codename = code.split(".")
            model_name = {"accounts":"user","moderation":"report","dashboard":"statisticsaccess"}.get(app) or codename.split("_",1)[1]
            model = apps.get_model(app,model_name)
            label = dict(model._meta.permissions).get(codename)
            if label is None:
                label = "Can " + codename.split("_",1)[0] + " " + str(model._meta.verbose_name)
            ct, _ = ContentType.objects.using(db).get_or_create(app_label=app,model=model_name)
            perm, _ = Permission.objects.using(db).get_or_create(content_type=ct,codename=codename,defaults={"name":label})
            perms.append(perm)
        group.permissions.set(perms)
        groups[name] = group
    # Transfer members of merged groups; company-only reviewers retain company
    # management, while legal review is moved to the evidence role.
    for old_name, targets in ALIASES.items():
        old = Group.objects.using(db).filter(name=old_name).first()
        if old is None:
            continue
        for user in User.objects.using(db).filter(groups=old).iterator():
            user.groups.add(*(groups[name] for name in targets))
        old.delete()
    # Do not promote or delete existing elevated administrators. The former
    # "Quản trị hệ thống" group (if present) remains an explicitly assigned legacy group.
    legacy = Group.objects.using(db).filter(name="Quản trị hệ thống").first()
    if legacy:
        legacy.permissions.remove(*Permission.objects.using(db).filter(content_type__app_label="moderation",codename="review_opportunity"))
    # The retired approval permission is no longer offered or used by web routes.


class Migration(migrations.Migration):
    dependencies = [
        ("accounts","0003_verificationtoken_accounts_vtoken_attempts_ck"),
        ("moderation","0005_alter_report_options"),
        ("dashboard","0001_initial"),
        ("catalogs","0001_initial"),
    ]
    operations = [migrations.RunPython(migrate_groups, migrations.RunPython.noop)]
