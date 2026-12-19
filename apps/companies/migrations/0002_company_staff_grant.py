from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):
    dependencies = [
        ("companies", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name="CompanyStaffGrant",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(default=django.utils.timezone.now, editable=False)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("role", models.CharField(max_length=20, choices=[("OWNER", "Quản trị doanh nghiệp"),("INTAKE", "Tiếp nhận hồ sơ"),("RECRUITER", "Tuyển dụng"),("INTERVIEWER", "Phỏng vấn"),("MENTOR", "Hướng dẫn học việc")])),
                ("active", models.BooleanField(default=False)),
                ("company", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="staff_grants", to="companies.companyprofile")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="company_staff_grants", to=settings.AUTH_USER_MODEL)),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=("company", "user", "role"), name="company_staff_grant_unique"),
                models.CheckConstraint(condition=models.Q(role__in=["OWNER","INTAKE","RECRUITER","INTERVIEWER","MENTOR"]), name="company_staff_role_valid"),
            ]},
        ),
    ]
