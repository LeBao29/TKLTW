# PostgreSQL local — InternDN

Cấu hình phát triển local cho nhánh integration/hieu-huy, không phải production. Mỗi thành viên dùng database riêng. Không sửa settings SQLite gốc.

## Khởi tạo bằng pgAdmin 4

Kết nối server PostgreSQL bằng tài khoản quản trị postgres. Mở Query Tool của database postgres. Chạy từng lệnh riêng, bật auto-commit:

```sql
CREATE ROLE interndn_app WITH LOGIN PASSWORD 'THAY_BANG_MAT_KHAU_RIENG';
```

```sql
CREATE DATABASE interndn OWNER interndn_app ENCODING 'UTF8';
```

Không chạy lại CREATE nếu role/database đã tồn tại; kiểm tra owner và cấu hình hiện có. Role ứng dụng không cần SUPERUSER. Nếu chạy Django test trên PostgreSQL, cần quyền tạo database test (chỉ cấp CREATEDB trong môi trường local khi cần).

## Cấu hình VS Code / PowerShell

Tại thư mục chứa manage.py, kích hoạt .venv:

```powershell
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Không ghi đè .env nếu đã có. Điền DJANGO_SECRET_KEY (chuỗi vừa tạo) và DB_PASSWORD (mật khẩu role interndn_app) trong .env. Giữ các giá trị mặc định nếu server chạy local port 5432. Dùng dấu nháy phù hợp cho giá trị có ký tự đặc biệt. Không gửi hoặc commit .env.

```powershell
git check-ignore .env
python manage.py check --settings=config.postgres_settings --database default
python manage.py shell --settings=config.postgres_settings -c "from django.db import connection; connection.ensure_connection(); print(connection.vendor, connection.settings_dict['NAME'])"
python manage.py migrate --plan --settings=config.postgres_settings
python manage.py migrate --settings=config.postgres_settings
python manage.py showmigrations --settings=config.postgres_settings
python manage.py runserver --settings=config.postgres_settings
```

Kết quả kết nối dự kiến: postgresql interndn. Dừng khi gặp lỗi. Tạo admin thử nếu cần bằng createsuperuser với cùng --settings.

## Giới hạn

CustomUser được bật trước migration. SQLite cũ không bị xóa và dữ liệu không tự chuyển sang PostgreSQL; đăng ký tài khoản thử mới. Huy vẫn tìm kiếm dữ liệu mẫu. Moderation/dashboard chưa bật vì thiếu model phụ thuộc. OTP vẫn hiển thị Terminal. Chưa kiểm thử trên máy thành viên. Không dùng cấu hình này cho production.
