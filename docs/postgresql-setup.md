# Chạy InternDN với PostgreSQL local

1. Cài PostgreSQL/pgAdmin, tạo CSDL rỗng tên `HETHONGHOCVIEC` trên máy cá nhân (xem `database/03_khoi_tao_postgresql_local.sql`). Có thể dùng database khác nếu chỉnh DB_NAME.
2. Tạo hoặc dùng một role PostgreSQL local có quyền sở hữu CSDL; mật khẩu do bạn tự đặt. Không commit mật khẩu.
3. Sao chép `.env.example` sang `.env`. Điền DB_NAME, DB_USER, DB_PASSWORD, DB_HOST (127.0.0.1), DB_PORT (5432) và DJANGO_SECRET_KEY. Sinh khóa bằng lệnh `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`.
4. Chạy các lệnh tại thư mục dự án:

```powershell
python -m pip install -r requirements.txt
python manage.py check --settings=config.postgres_settings --database default
python manage.py migrate --settings=config.postgres_settings
python manage.py seed_profile_catalogs --settings=config.postgres_settings
python manage.py seed_admin_groups --settings=config.postgres_settings
python manage.py createsuperuser --settings=config.postgres_settings
python manage.py runserver --settings=config.postgres_settings
```

Migrate tạo đầy đủ bảng và ràng buộc từ migrations. Dữ liệu tệp được lưu trong PostgreSQL local; OTP hiện tại terminal. Không sử dụng cấu hình online. Không nhập SQL SQLite vào PostgreSQL. Không cần chuyển dữ liệu người dùng từ hệ thống đang hoạt động.

PostgreSQL local yêu cầu máy có server chạy; không dùng cấu hình owner/runtime lịch sử nếu chỉ cần demo.
