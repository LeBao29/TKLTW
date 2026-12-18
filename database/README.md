# Cơ sở dữ liệu InternDN — bản nộp đồ án

- `apps/*/models.py` và `apps/*/migrations/`: thiết kế vật lý, khóa chính/ngoại, ràng buộc, lịch sử migration; là nguồn chuẩn cho PostgreSQL và SQLite.
- `01_cau_truc_csdl_sqlite.sql`: cấu trúc SQLite xuất từ CSDL mới sau khi chạy đủ migrations.
- `02_du_lieu_danh_muc_va_phan_quyen.sql`: chỉ danh mục hệ thống, nhóm quyền mặc định và metadata Django. Không chứa tài khoản, mật khẩu tài khoản, hồ sơ, CV, ảnh, tin nhắn, nội dung ứng tuyển hay dữ liệu người dùng thực tế.
- `03_khoi_tao_postgresql_local.sql`: tạo CSDL rỗng trên PostgreSQL local; sau đó chạy Django migrations để tạo toàn bộ bảng.
- `docs/database/DATABASE_TECHNICAL_DOCUMENTATION.md`: tài liệu thiết kế CSDL trong quá trình phát triển (migrations hiện tại là nguồn chuẩn).

Khuyến nghị chạy `python manage.py migrate`, `python manage.py seed_profile_catalogs` và `python manage.py seed_admin_groups` thay vì nhập SQL thủ công. Các lệnh tương tự dùng được với `--settings=config.postgres_settings` sau khi tạo CSDL local và điền cấu hình trong .env. Không nhập file SQLite vào PostgreSQL.

Hai file SQL SQLite có thể nhập theo thứ tự 01 → 02 vào **CSDL SQLite rỗng**. Đã kiểm tra phục hồi, kiểm tra toàn vẹn và khóa ngoại trên SQLite. Sau đó chạy `python manage.py createsuperuser` để tự tạo Admin local.
