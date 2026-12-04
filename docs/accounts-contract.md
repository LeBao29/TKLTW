# Hợp đồng của `apps/accounts` và `apps/moderation` (Hiếu)

Nhóm 1: MD001, 002, 003, 006, 015, 019. Nhóm 2: MD075, 076, 077, 078, 079, 081, 082. Nhóm 3: MD031, 077, 080, 083, 084, 085, 086, 087. Nhóm 4: MD091, 092, 093 (app `dashboard`).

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

## 6. Nhóm 2: quản trị tài khoản, xác minh, báo cáo
**Cài đặt thêm:** `INSTALLED_APPS += ["apps.moderation"]`; urls: `path("manage/accounts/", include("apps.accounts.admin_urls"))`, `path("moderation/", include("apps.moderation.urls"))`. Sau `migrate` chạy `python manage.py seed_admin_groups` (nhóm mặc định, không ghi đè chỉnh sửa). Admin đầu tiên tạo bằng `createsuperuser` (đủ mọi quyền).
**Layout (Gia Bảo):** `layouts/admin.html` có block `title`, `content`; sidebar admin trỏ tới `accounts_admin:student-list|employer-list|admin-list|group-list`, `moderation:certificate-list|company-list`.

**Quyền chi tiết (Django Permission, đăng ký ở `accounts/rbac.py`):** `accounts.manage_students`, `accounts.manage_companies`, `accounts.create_admin_account`, `accounts.manage_permissions`, `moderation.verify_certificate`, `moderation.verify_company`, `moderation.handle_report`. Module quản trị mới thêm quyền vào `MANAGED_PERMISSIONS`. Dùng `AdminPermissionRequiredMixin(permission_required=...)`.
Luật chống nâng quyền: không tự đổi quyền của mình; chỉ trao quyền mình đang có; không sửa nhóm mình thuộc về; chỉ siêu quản trị sửa siêu quản trị.

**Khóa/mở khóa (MD075/079):** khóa => `status=LOCKED`, `is_active=False`; mở khóa => `ACTIVE` nếu đã có `verified_at`, ngược lại `PENDING`. Cần lý do 10–500 ký tự. Tài khoản ADMIN không khóa qua module này.

**Gia Bảo (students, companies) — model cần đúng data dictionary ROADMAP 6.1:**
* `students.StudentProfile(user, full_name)`, `students.Certificate(student, name, issuer, issue_date, serial, evidence, status, reviewed_by, reviewed_at, review_note)`.
* `companies.CompanyProfile(user, name, tax_code, field, address, contact_name, status)`, `companies.LegalDocument(company, license_no, file, status, reviewed_by, reviewed_at, review_note, created_at)`.
* `status` dùng chuỗi `PENDING | VERIFIED | REJECTED`. Khi sinh viên/doanh nghiệp nộp lại hồ sơ, app của bạn đặt về `PENDING`; moderation chỉ duyệt từ `PENDING`.
* Duyệt doanh nghiệp cập nhật `CompanyProfile.status` và `LegalDocument` mới nhất (theo `created_at`) trong một giao dịch. Chỉ cho `VERIFIED` khi tài khoản `ACTIVE`, MST hợp lệ, có tệp PDF/JPG/PNG tồn tại.
* Tệp giấy tờ/minh chứng là riêng tư: admin tải qua `moderation:certificate-evidence` / `moderation:legal-document-file` (kiểm quyền, ghi AuditLog). Đừng phục vụ trực tiếp bằng `MEDIA_URL`.
* `dev_stubs/apps/*` là bản giả theo data dictionary để chạy test; xóa khi model thật có mặt (và kiểm `tests/helpers.py` nếu trường bắt buộc khác).

**Huy (opportunities):** `moderation.Report.target_opportunity` là FK tới `opportunities.Opportunity`, migration `moderation.0001` phụ thuộc `opportunities.0001_initial`. Link “Báo cáo” trên trang chi tiết tin: `moderation:report-opportunity`; trên trang doanh nghiệp: `moderation:report-user`.

**Thu An (notifications):** moderation gọi `apps.notifications.services.create_notification(recipient, type, title, body, target_url=None)` (đổi bằng `MODERATION_NOTIFY_FUNC`). Loại: `CERTIFICATE_REVIEWED`, `COMPANY_REVIEWED`, `REPORT_RECEIVED`. Chưa có hàm thì bỏ qua và ghi log, không làm hỏng quyết định.

**Báo cáo vi phạm (MD077):** `Report.title` = lý do (loại), `Report.reason` = mô tả chi tiết; `code` = `RPT-<năm>-<id 6 số>`. Tối đa 5 báo cáo/ngày/người, không gửi trùng khi báo cáo cũ còn OPEN/IN_REVIEW, minh chứng PDF/JPG/PNG ≤ 10 MB kiểm cả nội dung tệp. View hiện chỉ cho sinh viên; MD080 mở thêm cho doanh nghiệp (service đã hỗ trợ).

**AuditLog (`moderation.AuditLog`):** append-only (sửa/xóa ném `AppendOnlyError`). `accounts.audit.log_event` tự ghi vào đây; khóa metadata chứa password/otp/token/secret/hash hoặc đúng `code` bị loại.

## 7. Nhóm 3: kiểm duyệt tin tuyển dụng và xử lý vi phạm
**Ranh giới module:** MD077 (sinh viên gửi báo cáo) đã có từ Nhóm 2; Nhóm 3 chỉ mở rộng cho MD080 (doanh nghiệp báo cáo sinh viên) bằng cùng một service `submit_report`. MD076/078 (bằng cấp, doanh nghiệp) giữ nguyên ở Nhóm 2. Nhóm 3 thêm `opportunity_services.py` (MD031, 083, 084, 085), `report_services.py` (MD086, 087), `content_rules.py`.

**Quyền mới (đã vào `rbac.MANAGED_PERMISSIONS`):** `moderation.monitor_opportunities` (MD031), `moderation.review_opportunity` (MD083), `moderation.moderate_content` (MD084, MD085), `moderation.handle_report` (MD086, MD087). Danh sách và chi tiết tin cần MỘT trong ba quyền tin; mỗi thao tác cần quyền riêng. Nhóm mặc định mới "Kiểm duyệt tin tuyển dụng"; nhóm đã tồn tại không tự cập nhật (chạy `seed_admin_groups --reset` hoặc sửa ở trang nhóm quyền).

**Huy (opportunities) — vòng đời tin (ROADMAP 6.2) mà moderation dựa vào**
* Trạng thái chuỗi: `DRAFT, PENDING, PUBLISHED, REJECTED, PAUSED, CLOSED, EXPIRED, REMOVED`.
* Moderation chỉ đổi: `PENDING → PUBLISHED | REJECTED` (MD083, đặt `published_at = now`) và `PUBLISHED | PAUSED → REMOVED` (MD085). App của Huy lo `DRAFT → PENDING`, `REJECTED → PENDING` (gửi lại), tạm dừng, đóng, hết hạn. Sửa nội dung quan trọng của tin đang đăng phải đưa về `PENDING`.
* Trường moderation đọc: `title, description, location, mode, benefits, conditions, deadline, status, company, position` (nếu có `position_id` null thì báo thiếu vị trí). Còn kiểm tra `opportunities.OpportunityRequirement` và `schedules.WorkSchedule` có ít nhất một dòng cho tin (model chưa cài thì bỏ qua phần đó).
* Duyệt tin chỉ cho phép khi: doanh nghiệp `VERIFIED`, tài khoản `ACTIVE`, có tiêu đề/mô tả/địa điểm/hình thức, hạn đăng còn hiệu lực, có yêu cầu và lịch.
* Công khai = `PUBLISHED` + còn hạn + doanh nghiệp `VERIFIED` + tài khoản `ACTIVE` (`opportunity_services.is_publicly_visible`). Nên dùng chung hàm này cho tìm kiếm công khai.
* Lý do từ chối/gỡ và lịch sử: đọc từ `opportunity.moderation_records` (model `ModerationRecord`, append-only: `kind, outcome, from_status, to_status, reason, actor, created_at`). Hiển thị lý do từ chối cho doanh nghiệp ở trang quản lý tin.
* Gỡ tin KHÔNG xóa dữ liệu và KHÔNG đụng tới đơn ứng tuyển; Thu An quyết định cách hiển thị/đóng các đơn của tin `REMOVED`. Không có thao tác khôi phục tin đã gỡ.
* Tin chưa công khai (`DRAFT, PENDING, REJECTED`) không thể bị báo cáo và trả 404 ở form báo cáo.

**Thu An (notifications)** — thêm loại thông báo: `OPPORTUNITY_APPROVED`, `OPPORTUNITY_REJECTED`, `OPPORTUNITY_WARNING`, `OPPORTUNITY_REMOVED`, `REPORT_IN_REVIEW`, `REPORT_RESOLVED`, `REPORT_REPLY`. Thông báo cho người báo cáo có `target_url = moderation:my-report-detail`. Thông báo chỉ được gửi SAU khi giao dịch commit.

**Gia Bảo (UI)** — thêm vào sidebar admin: `moderation:opportunity-list` (kèm `?status=PENDING` cho hàng chờ), `moderation:report-list`. Trang chi tiết đơn/hồ sơ ứng viên (doanh nghiệp) cần link tới `moderation:report-user` (MD080); menu sinh viên/doanh nghiệp cần link `moderation:my-reports`. Dashboard admin (MD091) lấy số việc chờ từ `opportunity_services.queue_counts()` và `status_counts()`.

**Báo cáo vi phạm — quy tắc:** OPEN → IN_REVIEW (tiếp nhận, gán người xử lý) → RESOLVED | REJECTED. Chỉ người đang xử lý (hoặc siêu quản trị) được kết luận. `Report.resolution` là ghi chú NỘI BỘ; người gửi chỉ thấy `ReportReply`. Khi kết luận RESOLVED có thể kèm hành động trong cùng giao dịch: gỡ tin (cần `moderate_content`) hoặc khóa tài khoản (cần `manage_students`/`manage_companies`); lỗi ở hành động kèm theo thì toàn bộ bị hoàn tác. Chỉ sinh viên báo cáo tin; sinh viên báo cáo doanh nghiệp; doanh nghiệp báo cáo sinh viên.

**Quy tắc nội dung (MD084):** `content_rules.DEFAULT_RULES` (thu phí/đặt cọc, đa cấp, cờ bạc, liên hệ ngoài nền tảng, thu nhập phi thực tế) chỉ GỢI Ý dấu hiệu trên màn hình duyệt; không tự động từ chối hay gỡ. Mở rộng bằng `settings.MODERATION_EXTRA_RULES`. Dấu hiệu được chụp lại trong `ModerationRecord.flags`.

**Cài đặt/migration:** `moderation.0002_opportunity_moderation` (ModerationRecord, ReportReply, quyền mới) phụ thuộc `opportunities.0001_initial`. Stub dev: `dev_stubs/apps/{students,companies,opportunities,schedules}`.

## 8. Nhóm 4: tổng quan và thống kê quản trị (`apps/dashboard`)
**Cài đặt (Văn Bảo):** `INSTALLED_APPS += ["apps.dashboard"]`; `path("manage/dashboard/", include("apps.dashboard.urls"))`; `requirements`: `openpyxl==3.1.5` (xuất .xlsx); `TIME_ZONE = "Asia/Ho_Chi_Minh"`, `USE_TZ = True` (bắt buộc). `dashboard:overview` là trang chủ mặc định của ADMIN (`ACCOUNTS_ROLE_HOME_URL_NAMES`) và là nơi chuyển tới sau khi đăng nhập quản trị.
**Quyền mới:** `dashboard.view_statistics` (xem MD091–092), `dashboard.export_statistics` (xuất MD093; cần kèm quyền xem). Đã vào `rbac.MANAGED_PERMISSIONS` và nhóm mặc định "Thống kê". Trang tổng quan mở cho mọi ADMIN đang hoạt động nhưng từng khối chỉ hiện khi có quyền tương ứng; không có quyền nào thì chỉ thấy thông báo.
**URL:** `dashboard:overview`, `dashboard:users`, `dashboard:opportunities`, `dashboard:applications`, `dashboard:export` (`/statistics/export/<users|opportunities|applications>/<csv|xlsx>/?date_from&date_to&granularity`). Sidebar admin (Gia Bảo) trỏ "Tổng quan" và "Thống kê" tới các URL này.
**Thời gian:** ngày lọc hiểu theo giờ VN, khoảng [từ 00:00, đến + 1 ngày 00:00), tối đa 731 ngày, không chọn tương lai, nhóm theo ngày tối đa 366 ngày; tuần bắt đầu thứ Hai. Mặc định 30 ngày gần nhất.
**Nguyên tắc số liệu:** chỉ tổng hợp (không email/SĐT/tên), chỉ đọc; trang web và tệp xuất dùng chung một bộ dựng (`reports.py`); đếm "không trùng" cho sinh viên, tin, doanh nghiệp; số liệu "hiện tại" ghi rõ và không phụ thuộc khoảng thời gian. Xuất: CSV UTF-8 có BOM và XLSX; chống công thức độc (`=`, `+`, `-`, `@`); tối đa 20 lần xuất/giờ/admin; mỗi lần xuất ghi `AuditLog` (`statistics_exported`, `statistics_export_failed`).
**Dữ liệu đọc từ app khác (chỉ đọc, thiếu thì bỏ qua phần đó):**
* `students.StudentProfile.year`, `companies.CompanyProfile.status`.
* `opportunities.Opportunity`: `status, mode, company, created_at, published_at, deadline`. "Đang công khai" dùng `moderation.opportunity_services.public_queryset` (cùng định nghĩa với `is_publicly_visible`; `deadline` là kiểu ngày).
* **Thu An:** `applications.Application(student, opportunity, status, submitted_at)` và `applications.ApplicationHistory(application, to_status)`. Tỷ lệ "từng được mời phỏng vấn/nhận đề nghị" tính theo lịch sử chuyển trạng thái; nếu chưa có `ApplicationHistory` thì dùng trạng thái hiện tại và ghi chú rõ. Trạng thái đơn theo ROADMAP 6.3 (SUBMITTED…CANCELLED).
* `moderation.ModerationRecord` (kết quả kiểm duyệt trong kỳ), `moderation.AuditLog` (số tài khoản bị khóa trong kỳ).
**Chưa làm (cần chốt):** thống kê theo trường/ngành (chờ `catalogs.School/Major` và `StudentProfile.major`), theo lĩnh vực vị trí (`catalogs.Position`), lịch xuất tự động/gửi email báo cáo.
