# Phase 5 — kiểm tra URL và hồi quy
Ngày kiểm tra: 17/12/2026. Cơ sở: develop 9faac2d2cee26a9c01f3bcca1110359b7d33df3d.

## Phạm vi
- Toàn bộ 133 URL nghiệp vụ có tên trong URLconf thực tế (bao gồm ảnh hồ sơ);
  4 vai trò khách, sinh viên, doanh nghiệp, quản trị: 532 yêu cầu GET.
- Bộ fixture có CV, chứng chỉ, minh chứng, tệp pháp lý, tin nháp/đã đăng,
  đơn ứng tuyển/đang học việc, lịch, báo cáo, thông báo, phỏng vấn.
- Kiểm tra 1.537 liên kết/đích GET và 169 form/đích POST nội bộ từ HTML đã render
  (tính cả các menu lặp lại); resolve URL, kiểm tra phương thức theo contract
  khi khai báo được, truy cập GET và phát hiện 403/404/405/500 bất ngờ.
- Kiểm tra thêm 63 trang Django admin (index, đổi mật khẩu, danh sách, thêm theo quyền,
  sửa/lịch sử đối tượng có fixture).
- Hợp đồng mã HTTP chi tiết: `apps/mediafiles/route_audit_contracts.csv`.
  302 chuyển hướng theo luồng xác thực; 403/404 bảo vệ quyền hoặc dữ liệu;
  405 chỉ được chấp nhận cho GET trực tiếp vào endpoint hành động POST.

## Đối chiếu phạm vi MD001–MD093 theo nhóm
| Mã | Các namespace hoặc lớp chức năng đã kiểm tra |
|---|---|
| MD001–003, MD006, MD015, MD019 | accounts (đăng ký email, OTP email, đăng nhập bằng email/số điện thoại, mật khẩu, admin) |
| MD004–005, MD007–014 | students, student-avatar, lưu trữ tệp riêng tư |
| MD016–018, MD059 | companies, company-logo |
| MD020–030 | opportunities, schedules (tin nháp, yêu cầu, hành động) |
| MD031 | moderation (quản trị tin) |
| MD032–045 | schedules, matching, applications (lịch học, giờ bận, lịch trống tự suy ra, ca tiếp nhận và đối chiếu) |
| MD046–051, MD058 | search (tìm kiếm, bộ lọc, yêu thích, chi tiết) |
| MD052–057 | matching, search, applications (điểm, đề xuất và phản hồi) |
| MD060–062, MD068–070 | applications |
| MD063 | notifications |
| MD064, MD071 | messaging |
| MD065, MD072 | interviews |
| MD066–067, MD073–074 | progress |
| MD075, MD079, MD081–082 | accounts_admin |
| MD076–078, MD080, MD083–087 | moderation |
| MD088–090 | catalogs |
| MD091–093 | dashboard |

Đây là đối chiếu phạm vi URL theo nhóm, không khẳng định từng biến thể nghiệp vụ
hoặc từng mã MD đã được nghiệm thu độc lập. MD001 giữ OTP email theo quyết định
đã thống nhất; MD037 tự tính giờ rảnh, MD041–042 sử dụng ca lặp theo tuần.

## Kết quả
- Sửa logout GET: nếu còn phiên đăng nhập hiện xác nhận, nếu không chuyển về login.
  POST có CSRF mới kết thúc phiên và chuyển về login. Không thay đổi GET thành
  thao tác đăng xuất; test kiểm tra cả CSRF và phiên.
- Sắp xếp ổn định theo tên và PK trước phân trang danh mục/doanh nghiệp công khai.
- Không phát hiện HTTP 500 hoặc lỗi đường dẫn/phương thức từ HTML fixture.
- Full suite: 736 test, 732 pass, 4 skip (PostgreSQL riêng).
- Django check, migration drift, compileall, cú pháp JS, compile 90 template,
  production check và collectstatic (138 tệp) thành công.
- Không thực hiện các POST thay đổi dữ liệu trên Render/Neon. Kiểm thử dùng
  cơ sở dữ liệu test SQLite, lưu file mô phỏng qua DatabaseStorage; xác nhận
  deploy và thử dữ liệu thật sau khi Render nhận commit vẫn cần thực hiện.
- Không bao quát mọi biến thể query string, mọi trạng thái dữ liệu và URL động
  ngoài fixture, trình duyệt JS thực hoặc kết nối mạng bên ngoài.

## Chạy lại
```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test apps.mediafiles.test_route_audit --noinput
python manage.py test --noinput
```
