# InternDN — Hệ thống học việc cho sinh viên CNTT Đà Nẵng

Bản mã nguồn nộp đồ án, chạy local độc lập. Không chứa thông tin kết nối dịch vụ triển khai trực tuyến, API key email hoặc dữ liệu người dùng thực tế.

## 1. Cấu trúc mã nguồn theo chức năng

| Thư mục | Chức năng |
| --- | --- |
| apps/accounts | Đăng ký, đăng nhập, OTP, tài khoản và phân quyền |
| apps/students | Hồ sơ sinh viên, CV, chứng chỉ, nguyện vọng |
| apps/companies | Hồ sơ doanh nghiệp, hồ sơ pháp lý |
| apps/catalogs | Danh mục trường, ngành, kỹ năng, vị trí |
| apps/opportunities | Tin học việc |
| apps/search | Trang chủ và tìm kiếm |
| apps/schedules | Thời khóa biểu, lịch tiếp nhận |
| apps/matching | Đối chiếu lịch và tính mức độ phù hợp |
| apps/applications | Ứng tuyển và quản lý ứng viên |
| apps/interviews | Phỏng vấn và lịch phỏng vấn |
| apps/messaging | Tin nhắn, tệp đính kèm, sửa/thu hồi, dọn tin cũ |
| apps/notifications | Thông báo và chuông thông báo |
| apps/progress | Theo dõi tiến độ, đánh giá |
| apps/moderation | Xác minh, kiểm duyệt, báo cáo vi phạm |
| apps/dashboard | Thống kê quản trị |
| apps/mediafiles | Lưu tệp trong CSDL, không cần dịch vụ lưu trữ ngoài |
| templates, static | Giao diện và tài nguyên |
| config/application_urls.py | URL toàn bộ chức năng |
| config/local_runtime_settings.py | Cấu hình chạy local |
| config/postgres_settings.py | Cấu hình PostgreSQL local tùy chọn |
| database | Cấu trúc SQL và dữ liệu danh mục/phân quyền mẫu |

Các tên file chuẩn Django (`models.py`, `views.py`, `urls.py`, `forms.py`, `migrations`) được giữ để framework, import và migration hoạt động đúng. Các app được đặt tên theo nhóm chức năng. Tài liệu chức năng được đặt tên rõ ràng trong `docs/`.

## 2. Chạy local bằng SQLite (không cần dịch vụ ngoài)

Python 3.12 (khuyến nghị), PowerShell tại thư mục dự án:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_profile_catalogs
python manage.py seed_admin_groups
python manage.py createsuperuser
python manage.py runserver
```

Truy cập http://127.0.0.1:8000/. OTP được in tại terminal để kiểm thử local, không gửi email thật. File upload lưu trong CSDL local. Tác vụ dọn tin nhắn sau 7 ngày và cập nhật trạng thái tin hết hạn chạy theo lưu lượng truy cập.

CSDL SQLite tạo mới là `db_full_local.sqlite3`; không commit file dữ liệu này. Nếu không đặt DJANGO_SECRET_KEY local, khóa tạm được sinh mỗi tiến trình (phiên đăng nhập có thể mất khi khởi động lại).

## 3. PostgreSQL local

Tạo CSDL trên PostgreSQL local, sao chép `.env.example` sang `.env` và điền thông tin kết nối local cùng khóa riêng. Không commit .env.

```powershell
Copy-Item .env.example .env
python manage.py migrate --settings=config.postgres_settings
python manage.py seed_profile_catalogs --settings=config.postgres_settings
python manage.py seed_admin_groups --settings=config.postgres_settings
python manage.py createsuperuser --settings=config.postgres_settings
python manage.py runserver --settings=config.postgres_settings
```

Xem [cơ sở dữ liệu](database/README.md) và [hướng dẫn PostgreSQL](docs/postgresql-setup.md).

## 4. Kiểm thử

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test --settings=config.settings --noinput
```

Cấu hình kiểm thử riêng dùng SQLite và real migrations, không cần kết nối dịch vụ bên ngoài.
