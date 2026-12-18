from django.db import models


class StatisticsAccess(models.Model):
    """Không có bảng dữ liệu: chỉ là nơi gắn quyền chi tiết cho thống kê (Django Permission)."""

    class Meta:
        managed = False
        default_permissions = ()
        permissions = [
            ("view_statistics", "Xem thống kê hệ thống"),
            ("export_statistics", "Xuất báo cáo thống kê"),
        ]
