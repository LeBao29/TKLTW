# BIÊN BẢN BÀN GIAO MÃ NGUỒN – QUÁCH HOÀNG THU AN

## 1. Thông tin chung

- Đề tài: Hệ thống học việc cho sinh viên công nghệ thông tin ở thành phố Đà Nẵng.
- Thành viên: Quách Hoàng Thu An.
- Repository: https://github.com/LeBao29/TKLTW
- Branch: feature/an-applications.
- Phạm vi: MD060–MD074.

## 2. Các thành phần đã triển khai

| App | Module | Số lượng test |
|---|---|---:|
| applications | MD060, MD061, MD062, MD068, MD069, MD070 | 86 |
| notifications | MD063 | 34 |
| messaging | MD064, MD071 | 52 |
| interviews | MD065, MD072 | 58 |
| progress | MD066, MD067, MD073, MD074 | 91 |
| Tổng cộng | 15 module | 321 |

## 3. Kiến trúc triển khai

Các app được tổ chức theo kiến trúc Django MVT, bao gồm Models, Services, Forms, Views, URLs, Templates, Migrations và Tests.

Các nghiệp vụ chính được xử lý tại tầng Services. Hệ thống thực hiện kiểm tra quyền truy cập, quyền sở hữu dữ liệu, trạng thái nghiệp vụ và tính hợp lệ của dữ liệu đầu vào.

## 4. Kết quả kiểm thử

- Kiểm thử hồi quy: 321/321 PASS trên SQLite.
- Thời gian chạy: 18,360 giây.
- Django System Check: không phát hiện lỗi trên SQLite và PostgreSQL local.
- Kiểm tra migration: No changes detected.
- Đã thực hiện demo nghiệp vụ trên PostgreSQL local.

Lệnh chạy kiểm thử:

`python manage.py test apps.applications apps.notifications apps.messaging apps.interviews apps.progress --settings=config.test_settings --noinput -v 1`

## 5. Kết quả demo

Đơn ứng tuyển số 2 đã thực hiện thành công luồng:

SUBMITTED → REVIEWING → OFFERED → ACCEPTED → IN_PROGRESS → COMPLETED.

Kết quả:

- Nhật ký học việc: 50% và 100%.
- Nhận xét doanh nghiệp: 90/100.
- Đánh giá cuối kỳ: 95/100.
- Trạng thái cuối cùng: COMPLETED.
- Lịch sử chuyển trạng thái được lưu đầy đủ.

Chức năng nhắn tin và xác nhận lịch phỏng vấn được demo riêng.

## 6. Các commit chính

- 20dd557: Models và kiểm thử dữ liệu.
- b203164: Applications và Notifications.
- d61d41a: Tích hợp Applications và Notifications.
- a49e2c7: Messaging và Interviews.
- d828d5c: Tích hợp Messaging và Interviews.
- de8c51b: Progress và Evaluation.
- 1eb58ba: Tích hợp Progress và điều hướng.
- 95c91b3: Chỉnh sửa định dạng template.

## 7. Lưu ý khi tích hợp

- Các URL phục vụ kiểm thử và demo local được tích hợp trong config/test_urls.py.
- Cần phối hợp tích hợp URL vào config/urls.py chính thức.
- Cần rà soát migration và cấu hình database chung với trưởng nhóm.
- Chức năng nhắn tin hiện tại chưa hỗ trợ cập nhật thời gian thực.
- Kiểm thử SQLite chưa thay thế kiểm thử xử lý đồng thời trên PostgreSQL.
- Không đưa thông tin bí mật, file .env, môi trường ảo hoặc hồ sơ CV cá nhân lên GitHub.
- Cần kiểm tra lại toàn bộ hệ thống sau khi tích hợp các nhánh thành viên và trước khi triển khai cloud.

## 8. Trạng thái bàn giao

Đã hoàn thành triển khai và kiểm thử local 15 module được phân công.

Chờ tích hợp toàn nhóm, kiểm thử hệ thống chung và triển khai chính thức.