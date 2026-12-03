import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("opportunities", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="AuditLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("action", models.CharField(max_length=100, verbose_name="Hành động")),
                ("target_type", models.CharField(blank=True, default="", max_length=100, verbose_name="Loại đối tượng")),
                ("target_id", models.BigIntegerField(blank=True, null=True, verbose_name="ID đối tượng")),
                ("reason", models.TextField(blank=True, default="", verbose_name="Lý do / Ghi chú")),
                ("metadata", models.JSONField(blank=True, default=dict, verbose_name="Dữ liệu bổ sung")),
                (
                    "actor",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="audit_logs",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="Người thực hiện",
                    ),
                ),
            ],
            options={
                "verbose_name": "Nhật ký kiểm duyệt",
                "verbose_name_plural": "Nhật ký kiểm duyệt",
                "ordering": ["-created_at"],
            },
        ),
        migrations.CreateModel(
            name="Report",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("title", models.CharField(max_length=150, verbose_name="Tiêu đề vi phạm")),
                ("reason", models.TextField(verbose_name="Lý do / Mô tả chi tiết")),
                (
                    "evidence",
                    models.FileField(
                        blank=True,
                        null=True,
                        upload_to="moderation/reports/%Y/%m/",
                        verbose_name="Tệp minh chứng",
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("OPEN", "Mới tiếp nhận"),
                            ("IN_REVIEW", "Đang xem xét"),
                            ("RESOLVED", "Đã xử lý"),
                            ("REJECTED", "Từ chối"),
                        ],
                        default="OPEN",
                        max_length=20,
                        verbose_name="Trạng thái xử lý",
                    ),
                ),
                ("resolution", models.TextField(blank=True, default="", verbose_name="Kết quả xử lý / Phản hồi")),
                ("resolved_at", models.DateTimeField(blank=True, null=True, verbose_name="Thời điểm xử lý xong")),
                (
                    "assigned_to",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="assigned_reports",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="Quản trị viên phụ trách",
                    ),
                ),
                (
                    "reporter",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="submitted_reports",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="Người báo cáo",
                    ),
                ),
                (
                    "target_opportunity",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="reports",
                        to="opportunities.opportunity",
                        verbose_name="Tin học việc bị báo cáo",
                    ),
                ),
                (
                    "target_user",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="received_reports",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="Tài khoản bị báo cáo",
                    ),
                ),
            ],
            options={
                "verbose_name": "Báo cáo vi phạm",
                "verbose_name_plural": "Báo cáo vi phạm",
                "ordering": ["-created_at"],
            },
        ),
        migrations.AddIndex(
            model_name="auditlog",
            index=models.Index(fields=["target_type", "target_id"], name="mod_audit_target_idx"),
        ),
        migrations.AddIndex(
            model_name="auditlog",
            index=models.Index(fields=["action", "created_at"], name="mod_audit_action_idx"),
        ),
        migrations.AddIndex(
            model_name="report",
            index=models.Index(fields=["status", "created_at"], name="mod_report_status_idx"),
        ),
        migrations.AddIndex(
            model_name="report",
            index=models.Index(fields=["reporter", "created_at"], name="mod_report_reporter_idx"),
        ),
        migrations.AddConstraint(
            model_name="report",
            constraint=models.CheckConstraint(
                condition=models.Q(("status__in", ["OPEN", "IN_REVIEW", "RESOLVED", "REJECTED"])),
                name="mod_report_status_valid",
            ),
        ),
        migrations.AddConstraint(
            model_name="report",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(("target_opportunity__isnull", True), ("target_user__isnull", False)),
                    models.Q(("target_opportunity__isnull", False), ("target_user__isnull", True)),
                    _connector="OR",
                ),
                name="mod_report_exactly_one_target",
            ),
        ),
    ]
