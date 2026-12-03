# Hợp đồng của `apps/accounts` (MD001, 002, 003, 006, 015, 019)

Người phụ trách: Minh Hiếu. Tài liệu này liệt kê những gì app khác phải biết; thay đổi cần ghi yêu cầu và báo người sở hữu.

## 1. Cấu hình bắt buộc trong `config/settings.py` (Văn Bảo)
```python
INSTALLED_APPS += ["apps.accounts"]          # cần apps/__init__.py
AUTH_USER_MODEL = "accounts.User"            # chốt TRƯỚC migration đầu tiên của mọi app
AUTHENTICATION_BACKENDS = ["apps.accounts.backends.EmailOrPhoneBackend"]
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "accounts:home"
LOGOUT_REDIRECT_URL = "accounts:login"
# middleware: Session, Authentication, Messages, CSRF (mặc định Django)
# urls gốc: path("accounts/", include("apps.accounts.urls"))
# Tùy chọn (có mặc định trong accounts/conf.py):
# ACCOUNTS_ADMIN_LOGIN_OTP_REQUIRED = False      # MD019 "OTP nếu bật"
# ACCOUNTS_CHANGE_PASSWORD_OTP_REQUIRED = False  # MD006 "OTP nếu bật"
# ACCOUNTS_ROLE_HOME_URL_NAMES = {"STUDENT": "...", "EMPLOYER": "...", "ADMIN": "..."}
```
Production: dùng cache dùng chung (Redis/Memcached/DB cache) cho giới hạn đăng nhập; LocMem chỉ đúng với một tiến trình.

## 2. Phụ thuộc vào `core` (Văn Bảo)
`core.models.BaseModel` (abstract, có `created_at`, `updated_at`). Nếu tên trường khác, báo Hiếu để sửa migration.

## 3. Sự kiện đăng ký → hồ sơ (Gia Bảo: students, companies)
`apps.accounts.signals.user_registered` gửi trong giao dịch đăng ký với `user`, `role`, `profile` (dict).
* STUDENT: `full_name, school, major, study_year`
* EMPLOYER: `company_name, tax_code, contact_name, contact_title, field, address, contact_email, contact_phone`

Receiver tạo `StudentProfile`/`CompanyProfile`; dữ liệu sai (trùng MST, trường không có trong danh mục) → ném `ValidationError({"tax_code": [...]})`, accounts hoàn tác và hiện lỗi ở form. Receiver không gửi email.

## 4. Dùng chung cho mọi app
* `User.Role`, `User.Status`; `apps.accounts.permissions.RoleRequiredMixin(allowed_roles=...)` và `@role_required(...)`.
* Tên URL: `accounts:login|logout|register-student|register-employer|verify-email|resend-otp|forgot-password|reset-password|change-password|admin-login|home`.
* Template cần từ `layouts/public.html` (Gia Bảo): block `title`, `content`.
* Nhật ký bảo mật: logger `accounts.security`; nếu `moderation.AuditLog` tồn tại thì ghi thêm (actor, action, target_type, target_id, reason, metadata).

## 5. Quyết định cần chốt với nhóm
| Nội dung | Với ai |
|---|---|
| Kênh gửi OTP: hiện chỉ email; đổi ở `services.send_otp_email` nếu dùng SMS | Cả nhóm (ROADMAP mục 11) |
| Trường/ngành khi đăng ký đang là văn bản; chuyển `ModelChoiceField` khi có `catalogs.School/Major` | Gia Bảo |
| Tên URL trang chủ theo vai trò (mặc định `students:dashboard`, `companies:dashboard`, `dashboard:overview`) | Gia Bảo, Hiếu |
| Số điện thoại lưu dạng `0xxxxxxxxx` (di động VN); đăng ký bắt buộc email, SĐT tùy chọn | Cả nhóm |
| Mật khẩu: tối thiểu 8 ký tự, có chữ và số, cộng `AUTH_PASSWORD_VALIDATORS` | Văn Bảo |
| `VerificationToken.purpose` (REGISTER, PASSWORD_RESET, LOGIN_2FA, CHANGE_PASSWORD) là đề xuất mới, ROADMAP chưa liệt kê giá trị | Văn Bảo |
