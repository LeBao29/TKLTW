"""Hợp đồng sự kiện giữa accounts và các app hồ sơ (students, companies).

``user_registered`` được gửi TRONG giao dịch đăng ký (MD001, MD015), sau khi tạo User
và trước khi cấp OTP. Tham số:

* ``user``    – User vừa tạo (status PENDING)
* ``role``    – ``User.Role.STUDENT`` hoặc ``User.Role.EMPLOYER``
* ``profile`` – dict dữ liệu hồ sơ đã được form chuẩn hóa

Receiver của students/companies tạo StudentProfile/CompanyProfile từ ``profile``. Nếu dữ liệu
không hợp lệ (ví dụ trùng mã số thuế) receiver ném ``django.core.exceptions.ValidationError``;
accounts sẽ hoàn tác cả giao dịch và hiển thị lỗi cho người đăng ký. Receiver KHÔNG được gửi
email/thông báo trực tiếp (giao dịch có thể bị hoàn tác).
"""
from django.dispatch import Signal

user_registered = Signal()
