# Hợp đồng tích hợp `apps/moderation` & `apps/dashboard` (MD031, MD075–MD087, MD091–MD093)

Người phụ trách: Nguyễn Đình Minh Hiếu.

## 1. Cấu hình trong `config/settings.py` & `config/urls.py`
```python
INSTALLED_APPS += [
    "apps.accounts",
    "apps.moderation",
    "apps.dashboard",
]

# config/urls.py
urlpatterns += [
    path("accounts/", include("apps.accounts.urls")),
    path("moderation/", include("apps.moderation.urls")),
    path("admin-dashboard/", include("apps.dashboard.urls")),
]
```

## 2. Thứ tự chạy Migration (quan trọng)
`apps/moderation/migrations/0001_initial.py` có khóa ngoại tới `opportunities.Opportunity`.
- Nếu `apps/opportunities` (Minh Huy) đã có `0001_initial.py`: chạy `python manage.py migrate` bình thường.
- Nếu `apps/opportunities` chưa có migration: tạo migration khởi tạo cho `opportunities` trước khi chạy `migrate moderation`.

## 3. Liên kết nhanh nút "Báo cáo vi phạm" từ các app khác (MD077 / MD080)
- Báo cáo một tài khoản (SV hoặc DN): `{% url 'moderation:report-create' %}?user_id={{ target_user.id }}`
- Báo cáo một tin học việc: `{% url 'moderation:report-create' %}?opportunity_id={{ opportunity.id }}`

## 4. Quy ước trạng thái chờ đồng bộ với các app khác
- `students.Certificate.status`: `PENDING` | `VERIFIED` | `REJECTED` (có các trường `reviewed_by`, `reviewed_at`, `review_note`).
- `companies.CompanyProfile.status`: `PENDING` | `VERIFIED` | `REJECTED`.
- `opportunities.Opportunity.status`: `DRAFT` | `PENDING` | `PUBLISHED` | `REJECTED` | `PAUSED` | `CLOSED` | `EXPIRED` | `REMOVED`.
- `notifications.Notification`: `moderation.services.notify_user` tự động gọi `apps.get_model("notifications", "Notification")` nếu app `notifications` đã được khai báo trong `INSTALLED_APPS`.
