# Phase 6 — Lịch phỏng vấn doanh nghiệp

- Tạo lịch theo từng ứng viên: quản lý tin, chi tiết tin (lọc ứng viên của tin),
  danh sách ứng viên, chi tiết đơn và danh sách phỏng vấn.
- Đơn SUBMITTED được phép được mời phỏng vấn nếu doanh nghiệp đã xác minh, sinh viên
  hoạt động và chưa có lịch PENDING/CONFIRMED. Service chuyển SUBMITTED → REVIEWING
  → INTERVIEW trong cùng giao dịch, giữ lịch sử và thông báo.
- Menu Lịch: `/interviews/calendar/`, theo tuần (giờ Việt Nam), lọc theo tin,
  hiển thị tên ứng viên, thời gian, tin, hình thức, trạng thái.
- Tạo thành công chuyển trực tiếp tới tuần và tin tương ứng; lịch sắp tới giúp
  tìm cả các lịch ở tuần khác. Hủy/từ chối/xác nhận phản ánh trực tiếp từ Interview.
- Kiểm tra quyền sở hữu cả đơn, tin và lịch; khách chuyển hướng, sinh viên/admin
  không vào lịch doanh nghiệp. Không tạo lịch trùng đang hoạt động cho cùng đơn.
- Không cần migration, không sao chép lịch sang bảng khác.
- Ngoài phạm vi: gửi tệp chat, cảnh báo trùng thời khóa biểu sinh viên hoặc chặn
  phỏng vấn trùng giờ giữa các ứng viên. Không thay đổi matching/lịch tiếp nhận.

## Xác minh
```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test apps.interviews.test_calendar apps.mediafiles.test_route_audit --noinput
python manage.py test --noinput
```
Hợp đồng URL tăng từ 133 lên 134. Tests chạy trên dữ liệu kiểm thử riêng; Render
và Neon thật cần xác minh sau deploy.

## Bổ sung: lịch chỉ có giờ bắt đầu

- Form và lịch chỉ hiển thị ngày/giờ bắt đầu, không yêu cầu thời gian kết thúc.
- Migration `interviews.0002_optional_interview_end` cho phép `ends_at` NULL;
  dữ liệu ngày/giờ kết thúc từng nhập trước đây được giữ nguyên.
- Doanh nghiệp xác nhận đã phỏng vấn khi buổi gặp thực sự kết thúc, sau giờ
  bắt đầu và khi sinh viên đã xác nhận tham gia. Không phải chờ giờ kết thúc cũ.
- Lịch tuần và danh sách sắp tới truy vấn theo giờ bắt đầu, không phụ thuộc
  thời lượng. Migration được kiểm tra trên SQLite riêng với bản ghi cũ và mới.
