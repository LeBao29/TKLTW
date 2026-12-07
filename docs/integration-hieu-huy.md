# Kiểm thử tích hợp Hiếu – Huy

Chỉ sử dụng local, không triển khai production. Giữ nguyên settings và URLs gốc.

## Chạy thử

```powershell
python -m pip install -r requirements.txt
python manage.py check --settings=config.test_settings
python manage.py migrate --settings=config.test_settings
python manage.py runserver --settings=config.test_settings
```

Dừng nếu check hoặc migrate lỗi. Database riêng: db_integration_test.sqlite3. OTP hiển thị trong Terminal; chỉ dùng tài khoản thử. Layout tạm thời cần Internet để tải Bootstrap CDN.

- /opportunities/ — tìm kiếm dữ liệu mẫu của Huy.
- /accounts/login/ — đăng nhập.
- /accounts/register/student/ — đăng ký sinh viên.
- /accounts/register/employer/ — đăng ký doanh nghiệp.
- /accounts/admin-login/ — đăng nhập quản trị.
- /manage/accounts/students/ — quản lý tài khoản sinh viên (cần quyền).

Tạo quản trị viên thử bằng `python manage.py createsuperuser --settings=config.test_settings`.

Kiểm thử tự động: `python manage.py test apps.accounts --settings=config.test_settings` (một số test tích hợp có thể cần app khác).

## Giới hạn

Moderation và dashboard chưa bật vì thiếu Opportunity và các model phụ thuộc. PostgreSQL, hồ sơ, matching và layout chính thức chưa tích hợp. Không thay đổi migration gốc hoặc tạo model nghiệp vụ giả. Chưa xác nhận kết quả chạy thực tế.
