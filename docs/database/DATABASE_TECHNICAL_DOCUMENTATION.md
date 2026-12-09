# InternDN — TÀI LIỆU KỸ THUẬT DATABASE

**Tài liệu hợp nhất | DDS v1.3 | 07/12/2026**

## Mục lục

1. [Tổng quan Database](#chuong-1)
2. [Kiến trúc Database](#chuong-2)
3. [Thiết kế cơ sở dữ liệu (DDS v1.3)](#chuong-3)
4. [Sơ đồ ERD và các mối quan hệ](#chuong-4)
5. [Data Dictionary](#chuong-5)
6. [Ràng buộc và toàn vẹn dữ liệu](#chuong-6)
7. [Hướng dẫn cài đặt và cấu hình PostgreSQL](#chuong-7)
8. [Hướng dẫn Migration](#chuong-8)
9. [Phân quyền và bảo mật Database](#chuong-9)
10. [Dữ liệu mẫu](#chuong-10)
11. [Kết quả kiểm thử Database](#chuong-11)
12. [Hướng dẫn Backup & Restore](#chuong-12)
13. [Các giới hạn kỹ thuật và lưu ý khi tích hợp](#chuong-13)
14. [Lịch sử thay đổi Database](#chuong-14)


<a id="chuong-1"></a>

## Chương 1. Tổng quan Database

InternDN — hệ thống học việc cho sinh viên CNTT. Tài liệu kỹ thuật hợp nhất, baseline DDS v1.3, ngày 07/12/2026. Phạm vi: nền tảng dữ liệu Django/PostgreSQL, không phải xác nhận toàn bộ website đã sẵn sàng production.

**Cách đọc:** Chương 3–6 và phần liên quan của chương 8 chứa nội dung kỹ thuật DDS v1.3 được tái bố trí, giữ số mục nguồn trong tiêu đề nhỏ để tra cứu. Các phát biểu “đề xuất”, “chưa migration” trong phần DDS là trạng thái lịch sử tại thời điểm thiết kế, không phải trạng thái hiện nay. Chương 7–14 ghi nhận triển khai và giới hạn dựa trên mã nguồn, log và xác nhận kiểm thử. Không thay đổi thiết kế. Cột Owner/phân công trong hai bảng DDS được bỏ để chỉ giữ kỹ thuật. Liên kết SVG ngoài được thay bằng sơ đồ Mermaid nhúng; ERD vật lý được dựng từ chính từ điển và ma trận DDS. GitHub hoặc trình đọc Markdown hỗ trợ Mermaid có thể hiển thị; trình đọc khác vẫn xem được mã sơ đồ. Không cần file hình rời.

| Đối tượng | Baseline |
|---|---|
| Framework | Django 5.2.20 |
| PostgreSQL triển khai | 18.6 (DDS ban đầu đề xuất 17) |
| Thực thể/bảng nghiệp vụ | 32 |
| FK nghiệp vụ | 49 |
| Cột nghiệp vụ | 284 |
| Migration | 39, gồm framework |
| Bảng public | 41 |
| Database chính | HETHONGHOCVIEC / 5432 |
| Database cách ly | interndn_phase6_runtime / 5433 |

DDS nguồn: `InternDN_Database_Design_Specification_v1.3.md`; SHA-256 `a9034b982d3501cd5e9c919d78e208137876d394c6ccf99e24678aafc095197f`. Gói nguồn đối chiếu: `InternDN_Standardized_Source.zip`. Các kiểm định trực tiếp do người sử dụng thực thi trên Windows; tài liệu không thực thi SQL hoặc thay đổi hệ thống.

---

<a id="chuong-2"></a>

## Chương 2. Kiến trúc Database

Django ORM trong modular monolith; PostgreSQL là tầng lưu trữ quan hệ. 14 app có thực thể nghiệp vụ; dashboard chỉ tổng hợp, `StatisticsAccess` managed=False không tạo bảng nghiệp vụ. Không tạo Location hoặc MatchingScore. FileField lưu đường dẫn; nội dung PDF nằm ngoài PostgreSQL.

```mermaid
flowchart TD
    UI[View / Form] --> S[Service và kiểm tra quyền]
    S --> O[Django ORM và transaction]
    O --> P[(PostgreSQL)]
    S --> F[Private file storage]
    P --> H[Append-only history]
```

| Lớp | Trách nhiệm |
|---|---|
| Model | Kiểu trường, quan hệ, constraint, validation |
| Service | Quyền sở hữu, vòng đời, kiểm tra liên bảng, khóa giao dịch |
| PostgreSQL | PK, FK, unique, check, ACL, trigger |
| Storage | File riêng tư, kiểm soát quyền, backup độc lập |

Schema chính và cách ly không dùng chung instance. SQLite in-memory chỉ dùng kiểm thử model/service; không thay thế PostgreSQL.

#### 1.2. Phân loại thực thể

- Nền tảng: User, School, Major, Position, Skill, StudentProfile, CompanyProfile, Opportunity.
- Liên kết: StudentSkill, OpportunityRequirement, Favorite, RecommendationFeedback, Application, Preference.
- Phụ thuộc: 18 thực thể còn lại, theo quan hệ bắt buộc hoặc lịch sử trong ma trận.

---

<a id="chuong-3"></a>

## Chương 3. Thiết kế cơ sở dữ liệu (DDS v1.3)

#### 1.1. Danh mục thực thể

| Mã | App / Model | Ý nghĩa |
|---|---|---|
| ENT01 | accounts.User | Người dùng |
| ENT02 | accounts.VerificationToken | Mã xác thực |
| ENT03 | catalogs.School | Trường học |
| ENT04 | catalogs.Major | Ngành học |
| ENT05 | catalogs.Position | Vị trí học việc |
| ENT06 | catalogs.Skill | Kỹ năng |
| ENT07 | students.StudentProfile | Hồ sơ sinh viên |
| ENT08 | students.StudentCV | CV |
| ENT09 | students.Certificate | Chứng chỉ |
| ENT10 | students.StudentSkill | Kỹ năng sinh viên |
| ENT11 | students.Preference | Nguyện vọng |
| ENT12 | companies.CompanyProfile | Hồ sơ doanh nghiệp |
| ENT13 | companies.LegalDocument | Hồ sơ pháp lý |
| ENT14 | opportunities.Opportunity | Cơ hội học việc |
| ENT15 | opportunities.OpportunityRequirement | Yêu cầu kỹ năng |
| ENT16 | search.Favorite | Yêu thích |
| ENT17 | schedules.StudentSchedule | Lịch học |
| ENT18 | schedules.Availability | Khung giờ bận/rảnh |
| ENT19 | schedules.StudentWorkPreference | Giới hạn thời gian |
| ENT20 | schedules.WorkSchedule | Ca học việc |
| ENT21 | matching.RecommendationFeedback | Phản hồi đề xuất |
| ENT22 | applications.Application | Đơn ứng tuyển |
| ENT23 | applications.ApplicationHistory | Lịch sử ứng tuyển |
| ENT24 | messaging.Message | Tin nhắn |
| ENT25 | interviews.Interview | Phỏng vấn |
| ENT26 | progress.Progress | Tiến độ |
| ENT27 | progress.Evaluation | Đánh giá |
| ENT28 | notifications.Notification | Thông báo |
| ENT29 | moderation.Report | Báo cáo |
| ENT30 | moderation.AuditLog | Nhật ký quản trị |
| ENT31 | moderation.ModerationRecord | Lịch sử kiểm duyệt |
| ENT32 | moderation.ReportReply | Phản hồi báo cáo |
14 nhóm nghiệp vụ, tương ứng 14 app có thực thể; dashboard chỉ tổng hợp. User, danh mục, hồ sơ và Opportunity là các thực thể nền tảng; StudentSkill, OpportunityRequirement, Favorite, RecommendationFeedback, Application và Preference biểu diễn liên kết nghiệp vụ; các thực thể còn lại phụ thuộc theo ma trận FK.

#### 2.1. Lược đồ quan hệ

- **User** (id [PK], created_at, updated_at, email, phone, password, role, status, is_active, is_staff, verified_at, is_superuser, last_login)
- **VerificationToken** (id [PK], created_at, updated_at, user_id [FK], purpose, token_hash, expires_at, attempts, used_at)
- **School** (id [PK], created_at, updated_at, name, address)
- **Major** (id [PK], created_at, updated_at, school_id [FK], name)
- **Position** (id [PK], created_at, updated_at, name, field)
- **Skill** (id [PK], created_at, updated_at, name, category)
- **StudentProfile** (id [PK], created_at, updated_at, user_id [FK], full_name, major_id [FK], year, avatar, bio)
- **StudentCV** (id [PK], created_at, updated_at, student_id [FK], title, file, is_current)
- **Certificate** (id [PK], created_at, updated_at, student_id [FK], name, issuer, issue_date, serial, evidence, status, reviewed_by_id [FK], reviewed_at, review_note)
- **StudentSkill** (id [PK], created_at, updated_at, student_id [FK], skill_id [FK], level, evidence)
- **Preference** (id [PK], created_at, updated_at, student_id [FK], position_id [FK], mode, location)
- **CompanyProfile** (id [PK], created_at, updated_at, user_id [FK], name, tax_code, description, field, address, logo, contact_name, contact_title, contact_email, contact_phone, status)
- **LegalDocument** (id [PK], created_at, updated_at, company_id [FK], license_no, issue_date, file, status, reviewed_by_id [FK], reviewed_at, review_note)
- **Opportunity** (id [PK], created_at, updated_at, company_id [FK], position_id [FK], title, description, location, mode, slots, start_date, end_date, hours_per_week, deadline, benefits, conditions, allowance, status, published_at)
- **OpportunityRequirement** (id [PK], created_at, updated_at, opportunity_id [FK], skill_id [FK], min_level, required)
- **Favorite** (id [PK], created_at, updated_at, student_id [FK], opportunity_id [FK])
- **StudentSchedule** (id [PK], created_at, updated_at, student_id [FK], subject, weekday, start_time, end_time, valid_from, valid_to)
- **Availability** (id [PK], created_at, updated_at, student_id [FK], kind, weekday, start_time, end_time, valid_from, valid_to)
- **StudentWorkPreference** (id [PK], created_at, updated_at, student_id [FK], max_hours_per_week, available_from, available_to)
- **WorkSchedule** (id [PK], created_at, updated_at, opportunity_id [FK], weekday, start_time, end_time, valid_from, valid_to, mandatory)
- **RecommendationFeedback** (id [PK], created_at, updated_at, student_id [FK], opportunity_id [FK], action)
- **Application** (id [PK], created_at, updated_at, student_id [FK], opportunity_id [FK], cv_file_snapshot, cover_note, status, submitted_at)
- **ApplicationHistory** (id [PK], created_at, updated_at, application_id [FK], from_status, to_status, actor_id [FK], reason)
- **Message** (id [PK], created_at, updated_at, application_id [FK], sender_id [FK], recipient_id [FK], body, read_at)
- **Interview** (id [PK], created_at, updated_at, application_id [FK], starts_at, ends_at, mode, location_or_link, status)
- **Progress** (id [PK], created_at, updated_at, application_id [FK], report_date, content, progress_percent)
- **Evaluation** (id [PK], created_at, updated_at, application_id [FK], progress_id [FK], reviewer_id [FK], comment, score, is_final)
- **Notification** (id [PK], created_at, updated_at, recipient_id [FK], type, title, body, target_url, read_at)
- **Report** (id [PK], created_at, updated_at, reporter_id [FK], target_user_id [FK], target_opportunity_id [FK], title, reason, evidence, status, assigned_to_id [FK], resolution, resolved_at)
- **AuditLog** (id [PK], created_at, updated_at, actor_id [FK], action, target_type, target_id, reason, metadata)
- **ModerationRecord** (id [PK], created_at, updated_at, opportunity_id [FK], kind, outcome, from_status, to_status, reason, actor_id [FK], report_id [FK], flags)
- **ReportReply** (id [PK], created_at, updated_at, report_id [FK], author_id [FK], body)

### 5. Vòng đời và Matching (ROADMAP v2.1)

* Tin: DRAFT → PENDING → PUBLISHED hoặc REJECTED; PUBLISHED ↔ PAUSED; PUBLISHED/PAUSED → CLOSED hoặc EXPIRED; Admin có thể chuyển REMOVED. Tin bị từ chối/chỉnh sửa nội dung quan trọng phải gửi duyệt lại. Chỉ tin PUBLISHED còn hạn của doanh nghiệp VERIFIED và tài khoản ACTIVE mới công khai/nhận đơn.
* Đơn: SUBMITTED → REVIEWING → INTERVIEW hoặc OFFERED hoặc REJECTED; INTERVIEW → OFFERED/REJECTED; OFFERED → ACCEPTED hoặc WITHDRAWN; ACCEPTED → IN_PROGRESS → COMPLETED. Sinh viên được rút trước IN_PROGRESS; sau đó hủy học việc phải có lý do và xác nhận quản trị (CANCELLED). Không nộp trùng, không nộp lại cùng tin ở phiên bản đầu. Chỉ các bên có quyền được chuyển trạng thái; chấp nhận đề nghị do sinh viên thực hiện; doanh nghiệp xác nhận hoàn thành. Mỗi lần đổi trạng thái ghi lịch sử và thông báo trong giao dịch.
* Dùng PROTECT cho dữ liệu nghiệp vụ đã được tham chiếu; tài khoản/tin/đơn có lịch sử không xóa vật lý mà đổi trạng thái. CASCADE chỉ cho dữ liệu phụ khi xóa hợp lệ bản ghi cha chưa có lịch sử; SET_NULL cho người xử lý audit khi chính sách cho phép. Danh mục đã được sử dụng không xóa. Dùng index cho tin(status,deadline), đơn(opportunity,status), lịch(student,weekday), thông báo(recipient,read_at). Tránh N+1 bằng select_related/prefetch_related.
* Chuẩn hóa dữ liệu, kiểm tra quyền sở hữu phía server, khóa giao dịch khi cập nhật số chỗ hoặc trạng thái đồng thời. Password dùng cơ chế băm của Django, không lưu rõ. CV và giấy phép riêng tư; kiểm tra quyền tải xuống.
* Các ràng buộc cần được kiểm chứng khi triển khai vật lý.
Áp dụng MD040, MD043–045, MD052–057. Đây là thuật toán quy tắc có giải thích, không cần AI/ML hoặc dữ liệu huấn luyện. Trọng số là quyết định thiết kế v1, không phải kết quả tối ưu thực nghiệm.


#### 5.1. Chuẩn hóa và kiểm tra điều kiện


* Lịch dùng múi giờ Asia/Ho_Chi_Minh, weekday 0 (thứ Hai) đến 6 (Chủ nhật). Khoảng giờ dạng [start,end), hai ca liền kề không trùng; ca qua nửa đêm tách thành hai khoảng. Lịch lặp theo tuần có ngày hiệu lực; import ICS mở rộng recurrence trong khoảng ngày đã chọn, không mở rộng vô hạn. Excel .xlsx dùng cột subject, weekday, start_time, end_time, valid_from, valid_to; preview hợp lệ/trùng/lỗi trước xác nhận.
* Trong khoảng học việc, mỗi tuần lấy hợp các khung FREE, trừ hợp các khoảng học và BUSY (BUSY ưu tiên); không cộng trùng phút. Lấy giao với hợp các ca doanh nghiệp. Giờ khả dụng tối đa còn bị giới hạn bởi max_hours_per_week. Nếu không khai báo lịch rảnh hoặc thời gian có thể học việc, đánh dấu thiếu dữ liệu, không coi là rảnh toàn thời gian.
* Điều kiện xét gợi ý: tin công khai hợp lệ, khoảng ngày hai bên giao nhau. Nếu khoảng ngày sinh viên không bao phủ toàn bộ thời gian bắt buộc của tin hoặc ca bắt buộc bị xung đột thì ghi lý do, không đưa vào danh sách gợi ý đủ điều kiện. Vẫn cho xem tin công khai và điểm chẩn đoán nếu tính được; không tự động từ chối đơn chỉ vì điểm thấp. Kỹ năng bắt buộc chưa đạt được ghi cảnh báo, không tự loại nếu doanh nghiệp không quy định điều kiện cứng.


#### 5.2. Công thức điểm


Các thành phần nằm trong [0,100].

**Kỹ năng (50%):** với mỗi kỹ năng yêu cầu i, mức sinh viên l_i trong 0–5 (0 = không có khi hồ sơ kỹ năng đã khai báo), mức tối thiểu r_i trong 1–5. Trọng số w_i = 2 nếu bắt buộc, 1 nếu tùy chọn.

`S_skill = 100 × sum(w_i × min(l_i/r_i, 1)) / sum(w_i)`

Tin không yêu cầu kỹ năng: S_skill = 100, giải thích không có yêu cầu. Hồ sơ kỹ năng chưa khai báo: thiếu dữ liệu.

**Lịch (30%):** tính theo từng tuần trong khoảng hiệu lực tin. R_w là số phút yêu cầu của tin trong tuần (giảm theo số ngày hiệu lực ở tuần đầu/cuối, làm tròn phút); A_w là số phút giao lịch rảnh và ca tiếp nhận, giới hạn bởi R_w và số phút tối đa sinh viên khai báo. Nếu lịch theo ca bắt buộc, R_w phải ít nhất bằng tổng thời lượng ca bắt buộc; phát hiện cấu hình không hợp lệ trước công khai nếu tổng ca khả dụng không đáp ứng giờ yêu cầu.

`S_schedule = 100 × sum(min(A_w, R_w)) / sum(R_w)`

Không có số giờ yêu cầu hợp lệ hoặc ca tiếp nhận: chưa đủ dữ liệu. Xung đột ca bắt buộc hoặc không đủ thời gian theo từng tuần được ghi rõ, không đánh dấu đủ điều kiện gợi ý nếu thiếu giờ bắt buộc.

**Nguyện vọng (20%):** so khớp vị trí (50%), hình thức (30%), địa điểm (20%). Mỗi tiêu chí đã khai báo được 1 nếu trùng ID/danh mục chuẩn, 0 nếu không trùng. Bỏ tiêu chí không khai báo khỏi mẫu số. Nếu có nhiều nguyện vọng, chọn điểm cao nhất trong các nguyện vọng hợp lệ và hiển thị nguyện vọng được dùng. Nếu không có tiêu chí nào, đánh dấu thiếu dữ liệu.

`S_preference = 100 × sum(weight_j × match_j) / sum(weight_j)`

**Tổng điểm:** `S = 0.50 × S_skill + 0.30 × S_schedule + 0.20 × S_preference`.

Không tự phân bổ lại trọng số khi thiếu cả một thành phần; trả trạng thái INCOMPLETE, điểm tổng null và lý do. Tính full precision, hiển thị làm tròn một chữ số; phân hạng dựa trên điểm chưa làm tròn: >=80 cao; >=60 và <80 trung bình; <60 thấp. Gợi ý tự động chỉ lấy tin đủ điều kiện có S >=60; xếp giảm dần theo điểm, sau đó ngày công khai mới hơn, rồi ID tăng dần. Phản hồi SKIPPED ẩn khỏi gợi ý, INTERESTED ưu tiên hiển thị trong nhóm lưu quan tâm nhưng không sửa điểm. Tính lại khi dữ liệu nguồn đổi.


#### 5.3. Ví dụ và tiêu chí kiểm thử


|Thành phần|Dữ liệu minh họa|Điểm|
|-|-|-:|
|Kỹ năng|Python bắt buộc 4/4, SQL tùy chọn 2/4|83.3333|
|Lịch|18 giờ phù hợp/20 giờ yêu cầu (ca linh hoạt)|90|
|Nguyện vọng|Trùng vị trí và hình thức, khác địa điểm|80|
|Tổng|0.5 × 83.3333 + 0.3 × 90 + 0.2 × 80|84.7|

Ví dụ có điểm cao nhưng nếu 20 giờ là điều kiện bắt buộc thì không đủ điều kiện gợi ý; điểm và điều kiện hợp lệ là hai kết quả khác nhau. Kiểm thử: trùng lịch một phần/toàn phần, ca liền kề, lịch trùng bản ghi, thiếu dữ liệu, không giao ngày, tuần đầu/cuối, ca qua nửa đêm, kỹ năng vượt mức, không có yêu cầu, nhiều nguyện vọng, bỏ qua đề xuất, tin hết hạn. Test đối chiếu cùng bộ dữ liệu từ phía sinh viên và doanh nghiệp.


#### 5.4. Hợp đồng service


`compare_schedule(student_id, opportunity_id)` → available_minutes, required_minutes, conflicts, weekly_breakdown, eligible, reasons.

`calculate_match(student_id, opportunity_id)` → skill_score, schedule_score, preference_score, total_score (nullable), status, eligible, reasons, algorithm_version='v1'.

`recommend_opportunities(student_id)` → danh sách tin đủ điều kiện, điểm và lý do; phân trang. `save_feedback(student_id, opportunity_id, action)` → bản ghi phản hồi. Các app chỉ gọi service chính, không tự tính lại bằng công thức khác. Dữ liệu trả về doanh nghiệp không tiết lộ tên môn học hoặc lịch cá nhân chi tiết ngoài phạm vi được phép.
**Bổ sung theo quyết định PM:** địa điểm so khớp chuỗi chuẩn hóa, không tạo bảng địa điểm; khác cách viết có thể không khớp. Mode ONSITE/REMOTE/HYBRID. Đánh giá cuối bắt buộc trước COMPLETED. Tin REMOVED ngừng nhận đơn mới, giữ đơn cũ.

### 6. Ma trận truy xuất dữ liệu theo 93 module

Ánh xạ dữ liệu theo nhóm nghiệp vụ; không phải ma trận CRUD chi tiết.
| MD | Tên module | Nguồn dữ liệu chính (theo nhóm) |
|---|---|---|
| MD001 | Đăng ký bằng email/số điện thoại | User, VerificationToken, Profile, AuditLog |
| MD002 | Xác thực email/OTP | User, VerificationToken, Profile, AuditLog |
| MD003 | Đăng nhập / quên mật khẩu | User, VerificationToken, Profile, AuditLog |
| MD004 | Cập nhật thông tin cá nhân | StudentProfile, Certificate, StudentSkill, Preference, Major, Skill, Position |
| MD005 | Cập nhật ảnh đại diện | StudentProfile, Certificate, StudentSkill, Preference, Major, Skill, Position |
| MD006 | Đổi mật khẩu | User, VerificationToken, Profile, AuditLog |
| MD007 | Thêm bằng cấp/chứng chỉ | StudentProfile, Certificate, StudentSkill, Preference, Major, Skill, Position |
| MD008 | Sửa/xóa bằng cấp/chứng chỉ | StudentProfile, Certificate, StudentSkill, Preference, Major, Skill, Position |
| MD009 | Tải lên file minh chứng | StudentProfile, Certificate, StudentSkill, Preference, Major, Skill, Position |
| MD010 | Thêm/sửa/xóa kỹ năng | StudentProfile, Certificate, StudentSkill, Preference, Major, Skill, Position |
| MD011 | Đánh giá mức độ thành thạo kỹ năng | StudentProfile, Certificate, StudentSkill, Preference, Major, Skill, Position |
| MD012 | Chọn vị trí/lĩnh vực mong muốn | StudentProfile, Certificate, StudentSkill, Preference, Major, Skill, Position |
| MD013 | Thiết lập hình thức, địa điểm học việc mong muốn | StudentProfile, Certificate, StudentSkill, Preference, Major, Skill, Position |
| MD014 | Cập nhật/xóa nguyện vọng | StudentProfile, Certificate, StudentSkill, Preference, Major, Skill, Position |
| MD015 | Đăng ký tài khoản doanh nghiệp | User, VerificationToken, Profile, AuditLog |
| MD016 | Khai báo thông tin pháp lý (MST, giấy phép kinh doanh) | CompanyProfile, LegalDocument |
| MD017 | Cập nhật thông tin doanh nghiệp (logo, mô tả, lĩnh vực, địa chỉ) | CompanyProfile, LegalDocument |
| MD018 | Cập nhật thông tin người liên hệ | CompanyProfile, LegalDocument |
| MD019 | Đăng nhập tài khoản quản trị | User, VerificationToken, Profile, AuditLog |
| MD020 | Tạo tin học việc mới | Opportunity, OpportunityRequirement, Position, CompanyProfile, WorkSchedule |
| MD021 | Lưu nháp tin | Opportunity, OpportunityRequirement, Position, CompanyProfile, WorkSchedule |
| MD022 | Gửi tin chờ kiểm duyệt | Opportunity, OpportunityRequirement, Position, CompanyProfile, WorkSchedule |
| MD023 | Chỉnh sửa nội dung tin | Opportunity, OpportunityRequirement, Position, CompanyProfile, WorkSchedule |
| MD024 | Gia hạn tin | Opportunity, OpportunityRequirement, Position, CompanyProfile, WorkSchedule |
| MD025 | Xóa tin | Opportunity, OpportunityRequirement, Position, CompanyProfile, WorkSchedule |
| MD026 | Thiết lập yêu cầu kỹ năng | Opportunity, OpportunityRequirement, Position, CompanyProfile, WorkSchedule |
| MD027 | Thiết lập số lượng, thời gian, thời lượng học việc | Opportunity, OpportunityRequirement, Position, CompanyProfile, WorkSchedule |
| MD028 | Thiết lập điều kiện/quyền lợi | Opportunity, OpportunityRequirement, Position, CompanyProfile, WorkSchedule |
| MD029 | Mở/tạm dừng/đóng tin | Opportunity, OpportunityRequirement, Position, CompanyProfile, WorkSchedule |
| MD030 | Xem danh sách tin theo trạng thái (nháp, chờ duyệt, đang đăng, hết hạn) | Opportunity, OpportunityRequirement, Position, CompanyProfile, WorkSchedule |
| MD031 | Theo dõi trạng thái tin toàn hệ thống | User, Profile, Opportunity, Application, History, AuditLog, ModerationRecord |
| MD032 | Tải lên file lịch học (Excel/ICS) | StudentSchedule, Availability, StudentWorkPreference, WorkSchedule, Opportunity, Application |
| MD033 | Kiểm tra và xác nhận dữ liệu import | StudentSchedule, Availability, StudentWorkPreference, WorkSchedule, Opportunity, Application |
| MD034 | Thêm buổi học | StudentSchedule, Availability, StudentWorkPreference, WorkSchedule, Opportunity, Application |
| MD035 | Sửa/xóa buổi học | StudentSchedule, Availability, StudentWorkPreference, WorkSchedule, Opportunity, Application |
| MD036 | Khai báo khung giờ bận | StudentSchedule, Availability, StudentWorkPreference, WorkSchedule, Opportunity, Application |
| MD037 | Khai báo khung giờ rảnh | StudentSchedule, Availability, StudentWorkPreference, WorkSchedule, Opportunity, Application |
| MD038 | Đăng ký số giờ học việc/tuần | StudentSchedule, Availability, StudentWorkPreference, WorkSchedule, Opportunity, Application |
| MD039 | Chọn ngày bắt đầu/kết thúc có thể học việc | StudentSchedule, Availability, StudentWorkPreference, WorkSchedule, Opportunity, Application |
| MD040 | Xem kết quả đối chiếu lịch | StudentSchedule, Availability, StudentWorkPreference, WorkSchedule, Opportunity, Application |
| MD041 | Thiết lập khung giờ hướng dẫn/tiếp nhận học viên | StudentSchedule, Availability, StudentWorkPreference, WorkSchedule, Opportunity, Application |
| MD042 | Thiết lập thời gian tiếp nhận học việc | StudentSchedule, Availability, StudentWorkPreference, WorkSchedule, Opportunity, Application |
| MD043 | Xem mức độ phù hợp lịch của ứng viên | StudentSchedule, Availability, StudentWorkPreference, WorkSchedule, Opportunity, Application |
| MD044 | Tự động phát hiện xung đột lịch | StudentSchedule, Availability, StudentWorkPreference, WorkSchedule, Opportunity, Application |
| MD045 | Tính số giờ trống phù hợp | StudentSchedule, Availability, StudentWorkPreference, WorkSchedule, Opportunity, Application |
| MD046 | Tìm kiếm theo từ khóa | Opportunity, Favorite, Skill, Position, OpportunityRequirement, WorkSchedule |
| MD047 | Xem danh sách kết quả | Opportunity, Favorite, Skill, Position, OpportunityRequirement, WorkSchedule |
| MD048 | Lưu cơ hội yêu thích | Opportunity, Favorite, Skill, Position, OpportunityRequirement, WorkSchedule |
| MD049 | Lọc theo lĩnh vực/vị trí | Opportunity, Favorite, Skill, Position, OpportunityRequirement, WorkSchedule |
| MD050 | Lọc theo kỹ năng | Opportunity, Favorite, Skill, Position, OpportunityRequirement, WorkSchedule |
| MD051 | Lọc theo thời gian, hình thức, địa điểm | Opportunity, Favorite, Skill, Position, OpportunityRequirement, WorkSchedule |
| MD052 | Xem mức độ phù hợp với từng cơ hội | StudentSkill, Preference, OpportunityRequirement, lịch, RecommendationFeedback |
| MD053 | Xem danh sách đề xuất | StudentSkill, Preference, OpportunityRequirement, lịch, RecommendationFeedback |
| MD054 | Phản hồi đề xuất (quan tâm/bỏ qua) | StudentSkill, Preference, OpportunityRequirement, lịch, RecommendationFeedback |
| MD055 | Xem mức độ phù hợp của ứng viên | StudentSkill, Preference, OpportunityRequirement, lịch, RecommendationFeedback |
| MD056 | Tính điểm phù hợp (kỹ năng, lịch, nguyện vọng) | StudentSkill, Preference, OpportunityRequirement, lịch, RecommendationFeedback |
| MD057 | Gợi ý cơ hội theo hồ sơ và lịch rảnh | StudentSkill, Preference, OpportunityRequirement, lịch, RecommendationFeedback |
| MD058 | Xem chi tiết tin học việc | Opportunity, OpportunityRequirement, Position, CompanyProfile, WorkSchedule |
| MD059 | Xem thông tin doanh nghiệp | CompanyProfile, LegalDocument |
| MD060 | Chọn hồ sơ và gửi yêu cầu học việc | Application, ApplicationHistory, StudentCV, StudentProfile, Opportunity |
| MD061 | Hủy yêu cầu đã gửi | Application, ApplicationHistory, StudentCV, StudentProfile, Opportunity |
| MD062 | Xem trạng thái ứng tuyển | Application, ApplicationHistory, StudentCV, StudentProfile, Opportunity |
| MD063 | Nhận thông báo thay đổi trạng thái | Notification |
| MD064 | Nhắn tin với doanh nghiệp | Message, Application, User |
| MD065 | Xác nhận lịch phỏng vấn/trao đổi | Interview, Application, Notification |
| MD066 | Cập nhật nhật ký/tiến độ học việc | Progress, Evaluation, Application, ApplicationHistory |
| MD067 | Xem nhận xét của doanh nghiệp | Progress, Evaluation, Application, ApplicationHistory |
| MD068 | Tiếp nhận yêu cầu học việc | Application, ApplicationHistory, StudentCV, StudentProfile, Opportunity |
| MD069 | Duyệt/từ chối ứng viên | Application, ApplicationHistory, StudentCV, StudentProfile, Opportunity |
| MD070 | Cập nhật trạng thái ứng viên | Application, ApplicationHistory, StudentCV, StudentProfile, Opportunity |
| MD071 | Phản hồi sinh viên | Message, Application, User |
| MD072 | Gửi lịch phỏng vấn/trao đổi | Interview, Application, Notification |
| MD073 | Đánh giá, nhận xét sinh viên | Progress, Evaluation, Application, ApplicationHistory |
| MD074 | Xác nhận hoàn thành học việc | Progress, Evaluation, Application, ApplicationHistory |
| MD075 | Xem/khóa/mở khóa tài khoản sinh viên | User, VerificationToken, Profile, AuditLog |
| MD076 | Xác minh bằng cấp, chứng chỉ của sinh viên | Certificate, LegalDocument, Report, AuditLog, ModerationRecord, ReportReply, Notification |
| MD077 | Gửi báo cáo vi phạm | Certificate, LegalDocument, Report, AuditLog, ModerationRecord, ReportReply, Notification |
| MD078 | Xác thực tài khoản doanh nghiệp | Certificate, LegalDocument, Report, AuditLog, ModerationRecord, ReportReply, Notification |
| MD079 | Xem/khóa/mở khóa tài khoản doanh nghiệp | User, VerificationToken, Profile, AuditLog |
| MD080 | Gửi báo cáo vi phạm | Certificate, LegalDocument, Report, AuditLog, ModerationRecord, ReportReply, Notification |
| MD081 | Tạo tài khoản quản trị | User, VerificationToken, Profile, AuditLog |
| MD082 | Phân quyền người dùng | User, VerificationToken, Profile, AuditLog |
| MD083 | Duyệt/từ chối tin học việc | Certificate, LegalDocument, Report, AuditLog, ModerationRecord, ReportReply, Notification |
| MD084 | Kiểm duyệt nội dung vi phạm | Certificate, LegalDocument, Report, AuditLog, ModerationRecord, ReportReply, Notification |
| MD085 | Gỡ tin vi phạm | Certificate, LegalDocument, Report, AuditLog, ModerationRecord, ReportReply, Notification |
| MD086 | Tiếp nhận và xử lý báo cáo | Certificate, LegalDocument, Report, AuditLog, ModerationRecord, ReportReply, Notification |
| MD087 | Phản hồi kết quả xử lý | Certificate, LegalDocument, Report, AuditLog, ModerationRecord, ReportReply, Notification |
| MD088 | Quản lý danh mục lĩnh vực/vị trí học việc | Position, Skill, School, Major |
| MD089 | Quản lý danh mục kỹ năng | Position, Skill, School, Major |
| MD090 | Quản lý danh mục trường/ngành | Position, Skill, School, Major |
| MD091 | Thống kê người dùng | User, Profile, Opportunity, Application, History, AuditLog, ModerationRecord |
| MD092 | Thống kê tin học việc và ứng tuyển | User, Profile, Opportunity, Application, History, AuditLog, ModerationRecord |
| MD093 | Xuất báo cáo thống kê | User, Profile, Opportunity, Application, History, AuditLog, ModerationRecord |

### 7. Quy ước chuyển tiếp thiết kế

Thiết kế logic giữ nguyên; phần 8 là thiết kế vật lý đề xuất. School/Major và Matching giữ nguyên baseline.

---

<a id="chuong-4"></a>

## Chương 4. Sơ đồ ERD và các mối quan hệ

Ba mức ERD: khái niệm, logic, vật lý. Mỗi mức có sơ đồ tổng thể và bốn phân vùng; các bảng biên được lặp lại. Ma trận R01–R49 là nguồn chuẩn, không cộng trùng quan hệ qua các sơ đồ.

#### 1.3. ERD khái niệm tổng thể


##### conceptual_all


```mermaid
erDiagram
    User ||--o| StudentProfile : "R01 user_id"
    User ||--o| CompanyProfile : "R02 user_id"
    User ||--o{ VerificationToken : "R03 user_id"
    School ||--o{ Major : "R04 school_id"
    Major o|--o{ StudentProfile : "R05 major_id"
    StudentProfile ||--o{ StudentCV : "R06 student_id"
    StudentProfile ||--o{ Certificate : "R07 student_id"
    User o|--o{ Certificate : "R08 reviewed_by_id"
    StudentProfile ||--o{ StudentSkill : "R09 student_id"
    Skill ||--o{ StudentSkill : "R10 skill_id"
    StudentProfile ||--o{ Preference : "R11 student_id"
    Position o|--o{ Preference : "R12 position_id"
    CompanyProfile ||--o{ LegalDocument : "R13 company_id"
    User o|--o{ LegalDocument : "R14 reviewed_by_id"
    CompanyProfile ||--o{ Opportunity : "R15 company_id"
    Position ||--o{ Opportunity : "R16 position_id"
    Opportunity ||--o{ OpportunityRequirement : "R17 opportunity_id"
    Skill ||--o{ OpportunityRequirement : "R18 skill_id"
    StudentProfile ||--o{ Favorite : "R19 student_id"
    Opportunity ||--o{ Favorite : "R20 opportunity_id"
    StudentProfile ||--o{ StudentSchedule : "R21 student_id"
    StudentProfile ||--o{ Availability : "R22 student_id"
    StudentProfile ||--o| StudentWorkPreference : "R23 student_id"
    Opportunity ||--o{ WorkSchedule : "R24 opportunity_id"
    StudentProfile ||--o{ RecommendationFeedback : "R25 student_id"
    Opportunity ||--o{ RecommendationFeedback : "R26 opportunity_id"
    StudentProfile ||--o{ Application : "R27 student_id"
    Opportunity ||--o{ Application : "R28 opportunity_id"
    Application ||--o{ ApplicationHistory : "R29 application_id"
    User ||--o{ ApplicationHistory : "R30 actor_id"
    Application ||--o{ Message : "R31 application_id"
    User ||--o{ Message : "R32 sender_id"
    User ||--o{ Message : "R33 recipient_id"
    Application ||--o{ Interview : "R34 application_id"
    Application ||--o{ Progress : "R35 application_id"
    Application ||--o{ Evaluation : "R36 application_id"
    Progress o|--o{ Evaluation : "R37 progress_id"
    User ||--o{ Evaluation : "R38 reviewer_id"
    User ||--o{ Notification : "R39 recipient_id"
    User ||--o{ Report : "R40 reporter_id"
    User o|--o{ Report : "R41 target_user_id"
    Opportunity o|--o{ Report : "R42 target_opportunity_id"
    User o|--o{ Report : "R43 assigned_to_id"
    User o|--o{ AuditLog : "R44 actor_id"
    Opportunity ||--o{ ModerationRecord : "R45 opportunity_id"
    User o|--o{ ModerationRecord : "R46 actor_id"
    Report o|--o{ ModerationRecord : "R47 report_id"
    Report ||--o{ ReportReply : "R48 report_id"
    User o|--o{ ReportReply : "R49 author_id"
```

##### conceptual_A


```mermaid
erDiagram
    User ||--o| StudentProfile : "R01 user_id"
    User ||--o| CompanyProfile : "R02 user_id"
    User ||--o{ VerificationToken : "R03 user_id"
    School ||--o{ Major : "R04 school_id"
    Major o|--o{ StudentProfile : "R05 major_id"
    StudentProfile ||--o{ StudentCV : "R06 student_id"
    StudentProfile ||--o{ Certificate : "R07 student_id"
    User o|--o{ Certificate : "R08 reviewed_by_id"
    StudentProfile ||--o{ StudentSkill : "R09 student_id"
    Skill ||--o{ StudentSkill : "R10 skill_id"
    StudentProfile ||--o{ Preference : "R11 student_id"
    Position o|--o{ Preference : "R12 position_id"
    CompanyProfile ||--o{ LegalDocument : "R13 company_id"
    User o|--o{ LegalDocument : "R14 reviewed_by_id"
```

##### conceptual_B


```mermaid
erDiagram
    CompanyProfile ||--o{ Opportunity : "R15 company_id"
    Position ||--o{ Opportunity : "R16 position_id"
    Opportunity ||--o{ OpportunityRequirement : "R17 opportunity_id"
    Skill ||--o{ OpportunityRequirement : "R18 skill_id"
    StudentProfile ||--o{ Favorite : "R19 student_id"
    Opportunity ||--o{ Favorite : "R20 opportunity_id"
    StudentProfile ||--o{ StudentSchedule : "R21 student_id"
    StudentProfile ||--o{ Availability : "R22 student_id"
    StudentProfile ||--o| StudentWorkPreference : "R23 student_id"
    Opportunity ||--o{ WorkSchedule : "R24 opportunity_id"
    StudentProfile ||--o{ RecommendationFeedback : "R25 student_id"
    Opportunity ||--o{ RecommendationFeedback : "R26 opportunity_id"
```

##### conceptual_C


```mermaid
erDiagram
    StudentProfile ||--o{ Application : "R27 student_id"
    Opportunity ||--o{ Application : "R28 opportunity_id"
    Application ||--o{ ApplicationHistory : "R29 application_id"
    User ||--o{ ApplicationHistory : "R30 actor_id"
    Application ||--o{ Message : "R31 application_id"
    User ||--o{ Message : "R32 sender_id"
    User ||--o{ Message : "R33 recipient_id"
    Application ||--o{ Interview : "R34 application_id"
    Application ||--o{ Progress : "R35 application_id"
    Application ||--o{ Evaluation : "R36 application_id"
    Progress o|--o{ Evaluation : "R37 progress_id"
    User ||--o{ Evaluation : "R38 reviewer_id"
    User ||--o{ Notification : "R39 recipient_id"
```

##### conceptual_D


```mermaid
erDiagram
    User ||--o{ Report : "R40 reporter_id"
    User o|--o{ Report : "R41 target_user_id"
    Opportunity o|--o{ Report : "R42 target_opportunity_id"
    User o|--o{ Report : "R43 assigned_to_id"
    User o|--o{ AuditLog : "R44 actor_id"
    Opportunity ||--o{ ModerationRecord : "R45 opportunity_id"
    User o|--o{ ModerationRecord : "R46 actor_id"
    Report o|--o{ ModerationRecord : "R47 report_id"
    Report ||--o{ ReportReply : "R48 report_id"
    User o|--o{ ReportReply : "R49 author_id"
```

#### 1.4. Ma trận quan hệ và lực lượng

| Mã | FK (bảng con) | Tham chiếu | Bắt buộc | Lực lượng cha → con |
|---|---|---|---|---|
| R01 | StudentProfile.user_id | User.id | Có | 1 : 0..1 |
| R02 | CompanyProfile.user_id | User.id | Có | 1 : 0..1 |
| R03 | VerificationToken.user_id | User.id | Có | 1 : 0..N |
| R04 | Major.school_id | School.id | Có | 1 : 0..N |
| R05 | StudentProfile.major_id | Major.id | Không | 0..1 : 0..N |
| R06 | StudentCV.student_id | StudentProfile.id | Có | 1 : 0..N |
| R07 | Certificate.student_id | StudentProfile.id | Có | 1 : 0..N |
| R08 | Certificate.reviewed_by_id | User.id | Không | 0..1 : 0..N |
| R09 | StudentSkill.student_id | StudentProfile.id | Có | 1 : 0..N |
| R10 | StudentSkill.skill_id | Skill.id | Có | 1 : 0..N |
| R11 | Preference.student_id | StudentProfile.id | Có | 1 : 0..N |
| R12 | Preference.position_id | Position.id | Không | 0..1 : 0..N |
| R13 | LegalDocument.company_id | CompanyProfile.id | Có | 1 : 0..N |
| R14 | LegalDocument.reviewed_by_id | User.id | Không | 0..1 : 0..N |
| R15 | Opportunity.company_id | CompanyProfile.id | Có | 1 : 0..N |
| R16 | Opportunity.position_id | Position.id | Có | 1 : 0..N |
| R17 | OpportunityRequirement.opportunity_id | Opportunity.id | Có | 1 : 0..N |
| R18 | OpportunityRequirement.skill_id | Skill.id | Có | 1 : 0..N |
| R19 | Favorite.student_id | StudentProfile.id | Có | 1 : 0..N |
| R20 | Favorite.opportunity_id | Opportunity.id | Có | 1 : 0..N |
| R21 | StudentSchedule.student_id | StudentProfile.id | Có | 1 : 0..N |
| R22 | Availability.student_id | StudentProfile.id | Có | 1 : 0..N |
| R23 | StudentWorkPreference.student_id | StudentProfile.id | Có | 1 : 0..1 |
| R24 | WorkSchedule.opportunity_id | Opportunity.id | Có | 1 : 0..N |
| R25 | RecommendationFeedback.student_id | StudentProfile.id | Có | 1 : 0..N |
| R26 | RecommendationFeedback.opportunity_id | Opportunity.id | Có | 1 : 0..N |
| R27 | Application.student_id | StudentProfile.id | Có | 1 : 0..N |
| R28 | Application.opportunity_id | Opportunity.id | Có | 1 : 0..N |
| R29 | ApplicationHistory.application_id | Application.id | Có | 1 : 0..N |
| R30 | ApplicationHistory.actor_id | User.id | Có | 1 : 0..N |
| R31 | Message.application_id | Application.id | Có | 1 : 0..N |
| R32 | Message.sender_id | User.id | Có | 1 : 0..N |
| R33 | Message.recipient_id | User.id | Có | 1 : 0..N |
| R34 | Interview.application_id | Application.id | Có | 1 : 0..N |
| R35 | Progress.application_id | Application.id | Có | 1 : 0..N |
| R36 | Evaluation.application_id | Application.id | Có | 1 : 0..N |
| R37 | Evaluation.progress_id | Progress.id | Không | 0..1 : 0..N |
| R38 | Evaluation.reviewer_id | User.id | Có | 1 : 0..N |
| R39 | Notification.recipient_id | User.id | Có | 1 : 0..N |
| R40 | Report.reporter_id | User.id | Có | 1 : 0..N |
| R41 | Report.target_user_id | User.id | Không | 0..1 : 0..N |
| R42 | Report.target_opportunity_id | Opportunity.id | Không | 0..1 : 0..N |
| R43 | Report.assigned_to_id | User.id | Không | 0..1 : 0..N |
| R44 | AuditLog.actor_id | User.id | Không | 0..1 : 0..N |
| R45 | ModerationRecord.opportunity_id | Opportunity.id | Có | 1 : 0..N |
| R46 | ModerationRecord.actor_id | User.id | Không | 0..1 : 0..N |
| R47 | ModerationRecord.report_id | Report.id | Không | 0..1 : 0..N |
| R48 | ReportReply.report_id | Report.id | Có | 1 : 0..N |
| R49 | ReportReply.author_id | User.id | Không | 0..1 : 0..N |
Kiểm đếm: 37 FK bắt buộc, 12 FK tùy chọn, 3 FK duy nhất.

#### 2.3. ERD logic có thuộc tính, PK và FK

Ký hiệu [?] là tùy chọn hoặc bắt buộc có điều kiện; khóa ghép và khóa duy nhất có điều kiện xem mục 3.

##### logical_all


```mermaid
erDiagram
    User {
        ID id PK
        DateTime created_at
        DateTime updated_at
        String email UK
        String phone UK "optional/conditional"
        String password
        Enum role
        Enum status
        Boolean is_active
        Boolean is_staff
        DateTime verified_at "optional/conditional"
        Boolean is_superuser
        DateTime last_login "optional/conditional"
    }
    VerificationToken {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID user_id FK
        Enum purpose
        String token_hash
        DateTime expires_at
        Integer attempts
        DateTime used_at "optional/conditional"
    }
    School {
        ID id PK
        DateTime created_at
        DateTime updated_at
        String name UK
        Text address "optional/conditional"
    }
    Major {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID school_id FK
        String name
    }
    Position {
        ID id PK
        DateTime created_at
        DateTime updated_at
        String name
        String field
    }
    Skill {
        ID id PK
        DateTime created_at
        DateTime updated_at
        String name
        String category
    }
    StudentProfile {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID user_id FK, UK
        String full_name
        ID major_id FK "optional/conditional"
        Integer year "optional/conditional"
        FileRef avatar "optional/conditional"
        Text bio "optional/conditional"
    }
    StudentCV {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK
        String title
        FileRef file
        Boolean is_current
    }
    Certificate {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK
        String name
        String issuer
        Date issue_date "optional/conditional"
        String serial "optional/conditional"
        FileRef evidence "optional/conditional"
        Enum status
        ID reviewed_by_id FK "optional/conditional"
        DateTime reviewed_at "optional/conditional"
        Text review_note "optional/conditional"
    }
    StudentSkill {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK
        ID skill_id FK
        Integer level
        FileRef evidence "optional/conditional"
    }
    Preference {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK
        ID position_id FK "optional/conditional"
        Enum mode "optional/conditional"
        Text location "optional/conditional"
    }
    CompanyProfile {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID user_id FK, UK
        String name
        String tax_code UK
        Text description "optional/conditional"
        String field
        Text address
        FileRef logo "optional/conditional"
        String contact_name
        String contact_title "optional/conditional"
        String contact_email
        String contact_phone "optional/conditional"
        Enum status
    }
    LegalDocument {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID company_id FK
        String license_no
        Date issue_date "optional/conditional"
        FileRef file
        Enum status
        ID reviewed_by_id FK "optional/conditional"
        DateTime reviewed_at "optional/conditional"
        Text review_note "optional/conditional"
    }
    Opportunity {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID company_id FK
        ID position_id FK
        String title
        Text description "optional/conditional"
        Text location "optional/conditional"
        Enum mode "optional/conditional"
        Integer slots "optional/conditional"
        Date start_date "optional/conditional"
        Date end_date "optional/conditional"
        Integer hours_per_week "optional/conditional"
        Date deadline "optional/conditional"
        Text benefits "optional/conditional"
        Text conditions "optional/conditional"
        Decimal allowance "optional/conditional"
        Enum status
        DateTime published_at "optional/conditional"
    }
    OpportunityRequirement {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID opportunity_id FK
        ID skill_id FK
        Integer min_level
        Boolean required
    }
    Favorite {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK
        ID opportunity_id FK
    }
    StudentSchedule {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK
        String subject "optional/conditional"
        Integer weekday
        Time start_time
        Time end_time
        Date valid_from
        Date valid_to
    }
    Availability {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK
        Enum kind
        Integer weekday
        Time start_time
        Time end_time
        Date valid_from
        Date valid_to
    }
    StudentWorkPreference {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK, UK
        Integer max_hours_per_week
        Date available_from
        Date available_to
    }
    WorkSchedule {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID opportunity_id FK
        Integer weekday
        Time start_time
        Time end_time
        Date valid_from
        Date valid_to
        Boolean mandatory
    }
    RecommendationFeedback {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK
        ID opportunity_id FK
        Enum action
    }
    Application {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK
        ID opportunity_id FK
        FileRef cv_file_snapshot "optional/conditional"
        Text cover_note "optional/conditional"
        Enum status
        DateTime submitted_at
    }
    ApplicationHistory {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID application_id FK
        Enum from_status "optional/conditional"
        Enum to_status
        ID actor_id FK
        Text reason "optional/conditional"
    }
    Message {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID application_id FK
        ID sender_id FK
        ID recipient_id FK
        Text body
        DateTime read_at "optional/conditional"
    }
    Interview {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID application_id FK
        DateTime starts_at
        DateTime ends_at
        Enum mode
        Text location_or_link
        Enum status
    }
    Progress {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID application_id FK
        Date report_date
        Text content
        Integer progress_percent
    }
    Evaluation {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID application_id FK
        ID progress_id FK "optional/conditional"
        ID reviewer_id FK
        Text comment
        Decimal score "optional/conditional"
        Boolean is_final
    }
    Notification {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID recipient_id FK
        String type
        String title
        Text body
        String target_url "optional/conditional"
        DateTime read_at "optional/conditional"
    }
    Report {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID reporter_id FK
        ID target_user_id FK "optional/conditional"
        ID target_opportunity_id FK "optional/conditional"
        String title
        Text reason
        FileRef evidence "optional/conditional"
        Enum status
        ID assigned_to_id FK "optional/conditional"
        Text resolution "optional/conditional"
        DateTime resolved_at "optional/conditional"
    }
    AuditLog {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID actor_id FK "optional/conditional"
        String action
        String target_type "optional/conditional"
        ID target_id "optional/conditional"
        Text reason "optional/conditional"
        JSON metadata
    }
    ModerationRecord {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID opportunity_id FK
        Enum kind
        Enum outcome
        Enum from_status
        Enum to_status
        Text reason "optional/conditional"
        ID actor_id FK "optional/conditional"
        ID report_id FK "optional/conditional"
        JSON flags
    }
    ReportReply {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID report_id FK
        ID author_id FK "optional/conditional"
        Text body
    }
    User ||--o| StudentProfile : "R01 user_id"
    User ||--o| CompanyProfile : "R02 user_id"
    User ||--o{ VerificationToken : "R03 user_id"
    School ||--o{ Major : "R04 school_id"
    Major o|--o{ StudentProfile : "R05 major_id"
    StudentProfile ||--o{ StudentCV : "R06 student_id"
    StudentProfile ||--o{ Certificate : "R07 student_id"
    User o|--o{ Certificate : "R08 reviewed_by_id"
    StudentProfile ||--o{ StudentSkill : "R09 student_id"
    Skill ||--o{ StudentSkill : "R10 skill_id"
    StudentProfile ||--o{ Preference : "R11 student_id"
    Position o|--o{ Preference : "R12 position_id"
    CompanyProfile ||--o{ LegalDocument : "R13 company_id"
    User o|--o{ LegalDocument : "R14 reviewed_by_id"
    CompanyProfile ||--o{ Opportunity : "R15 company_id"
    Position ||--o{ Opportunity : "R16 position_id"
    Opportunity ||--o{ OpportunityRequirement : "R17 opportunity_id"
    Skill ||--o{ OpportunityRequirement : "R18 skill_id"
    StudentProfile ||--o{ Favorite : "R19 student_id"
    Opportunity ||--o{ Favorite : "R20 opportunity_id"
    StudentProfile ||--o{ StudentSchedule : "R21 student_id"
    StudentProfile ||--o{ Availability : "R22 student_id"
    StudentProfile ||--o| StudentWorkPreference : "R23 student_id"
    Opportunity ||--o{ WorkSchedule : "R24 opportunity_id"
    StudentProfile ||--o{ RecommendationFeedback : "R25 student_id"
    Opportunity ||--o{ RecommendationFeedback : "R26 opportunity_id"
    StudentProfile ||--o{ Application : "R27 student_id"
    Opportunity ||--o{ Application : "R28 opportunity_id"
    Application ||--o{ ApplicationHistory : "R29 application_id"
    User ||--o{ ApplicationHistory : "R30 actor_id"
    Application ||--o{ Message : "R31 application_id"
    User ||--o{ Message : "R32 sender_id"
    User ||--o{ Message : "R33 recipient_id"
    Application ||--o{ Interview : "R34 application_id"
    Application ||--o{ Progress : "R35 application_id"
    Application ||--o{ Evaluation : "R36 application_id"
    Progress o|--o{ Evaluation : "R37 progress_id"
    User ||--o{ Evaluation : "R38 reviewer_id"
    User ||--o{ Notification : "R39 recipient_id"
    User ||--o{ Report : "R40 reporter_id"
    User o|--o{ Report : "R41 target_user_id"
    Opportunity o|--o{ Report : "R42 target_opportunity_id"
    User o|--o{ Report : "R43 assigned_to_id"
    User o|--o{ AuditLog : "R44 actor_id"
    Opportunity ||--o{ ModerationRecord : "R45 opportunity_id"
    User o|--o{ ModerationRecord : "R46 actor_id"
    Report o|--o{ ModerationRecord : "R47 report_id"
    Report ||--o{ ReportReply : "R48 report_id"
    User o|--o{ ReportReply : "R49 author_id"
```

##### logical_A


```mermaid
erDiagram
    User {
        ID id PK
        DateTime created_at
        DateTime updated_at
        String email UK
        String phone UK "optional/conditional"
        String password
        Enum role
        Enum status
        Boolean is_active
        Boolean is_staff
        DateTime verified_at "optional/conditional"
        Boolean is_superuser
        DateTime last_login "optional/conditional"
    }
    VerificationToken {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID user_id FK
        Enum purpose
        String token_hash
        DateTime expires_at
        Integer attempts
        DateTime used_at "optional/conditional"
    }
    School {
        ID id PK
        DateTime created_at
        DateTime updated_at
        String name UK
        Text address "optional/conditional"
    }
    Major {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID school_id FK
        String name
    }
    Position {
        ID id PK
        DateTime created_at
        DateTime updated_at
        String name
        String field
    }
    Skill {
        ID id PK
        DateTime created_at
        DateTime updated_at
        String name
        String category
    }
    StudentProfile {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID user_id FK, UK
        String full_name
        ID major_id FK "optional/conditional"
        Integer year "optional/conditional"
        FileRef avatar "optional/conditional"
        Text bio "optional/conditional"
    }
    StudentCV {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK
        String title
        FileRef file
        Boolean is_current
    }
    Certificate {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK
        String name
        String issuer
        Date issue_date "optional/conditional"
        String serial "optional/conditional"
        FileRef evidence "optional/conditional"
        Enum status
        ID reviewed_by_id FK "optional/conditional"
        DateTime reviewed_at "optional/conditional"
        Text review_note "optional/conditional"
    }
    StudentSkill {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK
        ID skill_id FK
        Integer level
        FileRef evidence "optional/conditional"
    }
    Preference {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK
        ID position_id FK "optional/conditional"
        Enum mode "optional/conditional"
        Text location "optional/conditional"
    }
    CompanyProfile {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID user_id FK, UK
        String name
        String tax_code UK
        Text description "optional/conditional"
        String field
        Text address
        FileRef logo "optional/conditional"
        String contact_name
        String contact_title "optional/conditional"
        String contact_email
        String contact_phone "optional/conditional"
        Enum status
    }
    LegalDocument {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID company_id FK
        String license_no
        Date issue_date "optional/conditional"
        FileRef file
        Enum status
        ID reviewed_by_id FK "optional/conditional"
        DateTime reviewed_at "optional/conditional"
        Text review_note "optional/conditional"
    }
    User ||--o| StudentProfile : "R01 user_id"
    User ||--o| CompanyProfile : "R02 user_id"
    User ||--o{ VerificationToken : "R03 user_id"
    School ||--o{ Major : "R04 school_id"
    Major o|--o{ StudentProfile : "R05 major_id"
    StudentProfile ||--o{ StudentCV : "R06 student_id"
    StudentProfile ||--o{ Certificate : "R07 student_id"
    User o|--o{ Certificate : "R08 reviewed_by_id"
    StudentProfile ||--o{ StudentSkill : "R09 student_id"
    Skill ||--o{ StudentSkill : "R10 skill_id"
    StudentProfile ||--o{ Preference : "R11 student_id"
    Position o|--o{ Preference : "R12 position_id"
    CompanyProfile ||--o{ LegalDocument : "R13 company_id"
    User o|--o{ LegalDocument : "R14 reviewed_by_id"
```

##### logical_B


```mermaid
erDiagram
    Position {
        ID id PK
        DateTime created_at
        DateTime updated_at
        String name
        String field
    }
    Skill {
        ID id PK
        DateTime created_at
        DateTime updated_at
        String name
        String category
    }
    StudentProfile {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID user_id FK, UK
        String full_name
        ID major_id FK "optional/conditional"
        Integer year "optional/conditional"
        FileRef avatar "optional/conditional"
        Text bio "optional/conditional"
    }
    CompanyProfile {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID user_id FK, UK
        String name
        String tax_code UK
        Text description "optional/conditional"
        String field
        Text address
        FileRef logo "optional/conditional"
        String contact_name
        String contact_title "optional/conditional"
        String contact_email
        String contact_phone "optional/conditional"
        Enum status
    }
    Opportunity {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID company_id FK
        ID position_id FK
        String title
        Text description "optional/conditional"
        Text location "optional/conditional"
        Enum mode "optional/conditional"
        Integer slots "optional/conditional"
        Date start_date "optional/conditional"
        Date end_date "optional/conditional"
        Integer hours_per_week "optional/conditional"
        Date deadline "optional/conditional"
        Text benefits "optional/conditional"
        Text conditions "optional/conditional"
        Decimal allowance "optional/conditional"
        Enum status
        DateTime published_at "optional/conditional"
    }
    OpportunityRequirement {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID opportunity_id FK
        ID skill_id FK
        Integer min_level
        Boolean required
    }
    Favorite {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK
        ID opportunity_id FK
    }
    StudentSchedule {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK
        String subject "optional/conditional"
        Integer weekday
        Time start_time
        Time end_time
        Date valid_from
        Date valid_to
    }
    Availability {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK
        Enum kind
        Integer weekday
        Time start_time
        Time end_time
        Date valid_from
        Date valid_to
    }
    StudentWorkPreference {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK, UK
        Integer max_hours_per_week
        Date available_from
        Date available_to
    }
    WorkSchedule {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID opportunity_id FK
        Integer weekday
        Time start_time
        Time end_time
        Date valid_from
        Date valid_to
        Boolean mandatory
    }
    RecommendationFeedback {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK
        ID opportunity_id FK
        Enum action
    }
    CompanyProfile ||--o{ Opportunity : "R15 company_id"
    Position ||--o{ Opportunity : "R16 position_id"
    Opportunity ||--o{ OpportunityRequirement : "R17 opportunity_id"
    Skill ||--o{ OpportunityRequirement : "R18 skill_id"
    StudentProfile ||--o{ Favorite : "R19 student_id"
    Opportunity ||--o{ Favorite : "R20 opportunity_id"
    StudentProfile ||--o{ StudentSchedule : "R21 student_id"
    StudentProfile ||--o{ Availability : "R22 student_id"
    StudentProfile ||--o| StudentWorkPreference : "R23 student_id"
    Opportunity ||--o{ WorkSchedule : "R24 opportunity_id"
    StudentProfile ||--o{ RecommendationFeedback : "R25 student_id"
    Opportunity ||--o{ RecommendationFeedback : "R26 opportunity_id"
```

##### logical_C


```mermaid
erDiagram
    User {
        ID id PK
        DateTime created_at
        DateTime updated_at
        String email UK
        String phone UK "optional/conditional"
        String password
        Enum role
        Enum status
        Boolean is_active
        Boolean is_staff
        DateTime verified_at "optional/conditional"
        Boolean is_superuser
        DateTime last_login "optional/conditional"
    }
    StudentProfile {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID user_id FK, UK
        String full_name
        ID major_id FK "optional/conditional"
        Integer year "optional/conditional"
        FileRef avatar "optional/conditional"
        Text bio "optional/conditional"
    }
    Opportunity {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID company_id FK
        ID position_id FK
        String title
        Text description "optional/conditional"
        Text location "optional/conditional"
        Enum mode "optional/conditional"
        Integer slots "optional/conditional"
        Date start_date "optional/conditional"
        Date end_date "optional/conditional"
        Integer hours_per_week "optional/conditional"
        Date deadline "optional/conditional"
        Text benefits "optional/conditional"
        Text conditions "optional/conditional"
        Decimal allowance "optional/conditional"
        Enum status
        DateTime published_at "optional/conditional"
    }
    Application {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID student_id FK
        ID opportunity_id FK
        FileRef cv_file_snapshot "optional/conditional"
        Text cover_note "optional/conditional"
        Enum status
        DateTime submitted_at
    }
    ApplicationHistory {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID application_id FK
        Enum from_status "optional/conditional"
        Enum to_status
        ID actor_id FK
        Text reason "optional/conditional"
    }
    Message {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID application_id FK
        ID sender_id FK
        ID recipient_id FK
        Text body
        DateTime read_at "optional/conditional"
    }
    Interview {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID application_id FK
        DateTime starts_at
        DateTime ends_at
        Enum mode
        Text location_or_link
        Enum status
    }
    Progress {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID application_id FK
        Date report_date
        Text content
        Integer progress_percent
    }
    Evaluation {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID application_id FK
        ID progress_id FK "optional/conditional"
        ID reviewer_id FK
        Text comment
        Decimal score "optional/conditional"
        Boolean is_final
    }
    Notification {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID recipient_id FK
        String type
        String title
        Text body
        String target_url "optional/conditional"
        DateTime read_at "optional/conditional"
    }
    StudentProfile ||--o{ Application : "R27 student_id"
    Opportunity ||--o{ Application : "R28 opportunity_id"
    Application ||--o{ ApplicationHistory : "R29 application_id"
    User ||--o{ ApplicationHistory : "R30 actor_id"
    Application ||--o{ Message : "R31 application_id"
    User ||--o{ Message : "R32 sender_id"
    User ||--o{ Message : "R33 recipient_id"
    Application ||--o{ Interview : "R34 application_id"
    Application ||--o{ Progress : "R35 application_id"
    Application ||--o{ Evaluation : "R36 application_id"
    Progress o|--o{ Evaluation : "R37 progress_id"
    User ||--o{ Evaluation : "R38 reviewer_id"
    User ||--o{ Notification : "R39 recipient_id"
```

##### logical_D


```mermaid
erDiagram
    User {
        ID id PK
        DateTime created_at
        DateTime updated_at
        String email UK
        String phone UK "optional/conditional"
        String password
        Enum role
        Enum status
        Boolean is_active
        Boolean is_staff
        DateTime verified_at "optional/conditional"
        Boolean is_superuser
        DateTime last_login "optional/conditional"
    }
    Opportunity {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID company_id FK
        ID position_id FK
        String title
        Text description "optional/conditional"
        Text location "optional/conditional"
        Enum mode "optional/conditional"
        Integer slots "optional/conditional"
        Date start_date "optional/conditional"
        Date end_date "optional/conditional"
        Integer hours_per_week "optional/conditional"
        Date deadline "optional/conditional"
        Text benefits "optional/conditional"
        Text conditions "optional/conditional"
        Decimal allowance "optional/conditional"
        Enum status
        DateTime published_at "optional/conditional"
    }
    Report {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID reporter_id FK
        ID target_user_id FK "optional/conditional"
        ID target_opportunity_id FK "optional/conditional"
        String title
        Text reason
        FileRef evidence "optional/conditional"
        Enum status
        ID assigned_to_id FK "optional/conditional"
        Text resolution "optional/conditional"
        DateTime resolved_at "optional/conditional"
    }
    AuditLog {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID actor_id FK "optional/conditional"
        String action
        String target_type "optional/conditional"
        ID target_id "optional/conditional"
        Text reason "optional/conditional"
        JSON metadata
    }
    ModerationRecord {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID opportunity_id FK
        Enum kind
        Enum outcome
        Enum from_status
        Enum to_status
        Text reason "optional/conditional"
        ID actor_id FK "optional/conditional"
        ID report_id FK "optional/conditional"
        JSON flags
    }
    ReportReply {
        ID id PK
        DateTime created_at
        DateTime updated_at
        ID report_id FK
        ID author_id FK "optional/conditional"
        Text body
    }
    User ||--o{ Report : "R40 reporter_id"
    User o|--o{ Report : "R41 target_user_id"
    Opportunity o|--o{ Report : "R42 target_opportunity_id"
    User o|--o{ Report : "R43 assigned_to_id"
    User o|--o{ AuditLog : "R44 actor_id"
    Opportunity ||--o{ ModerationRecord : "R45 opportunity_id"
    User o|--o{ ModerationRecord : "R46 actor_id"
    Report o|--o{ ModerationRecord : "R47 report_id"
    Report ||--o{ ReportReply : "R48 report_id"
    User o|--o{ ReportReply : "R49 author_id"
```

#### ERD vật lý Tổng thể

```mermaid
erDiagram
    User {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        varchar(254) email "NOT NULL"
        varchar(20) phone "NULL"
        varchar(128) password "NOT NULL"
        varchar(20) role "NOT NULL"
        varchar(20) status "NOT NULL"
        boolean is_active "NOT NULL"
        boolean is_staff "NOT NULL"
        timestamptz verified_at "NULL"
        boolean is_superuser "NOT NULL"
        timestamptz last_login "NULL"
    }
    VerificationToken {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint user_id FK "NOT NULL"
        varchar(20) purpose "NOT NULL"
        varchar(64) token_hash "NOT NULL"
        timestamptz expires_at "NOT NULL"
        smallint attempts "NOT NULL"
        timestamptz used_at "NULL"
    }
    School {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        varchar(200) name "NOT NULL"
        text address "NOT NULL"
    }
    Major {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint school_id FK "NOT NULL"
        varchar(200) name "NOT NULL"
    }
    Position {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        varchar(200) name "NOT NULL"
        varchar(120) field "NOT NULL"
    }
    Skill {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        varchar(200) name "NOT NULL"
        varchar(120) category "NOT NULL"
    }
    StudentProfile {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint user_id FK "NOT NULL"
        varchar(150) full_name "NOT NULL"
        bigint major_id FK "NULL"
        smallint year "NULL"
        varchar(255) avatar "NULL"
        text bio "NOT NULL"
    }
    StudentCV {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        varchar(200) title "NOT NULL"
        varchar(255) file "NOT NULL"
        boolean is_current "NOT NULL"
    }
    Certificate {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        varchar(200) name "NOT NULL"
        varchar(200) issuer "NOT NULL"
        date issue_date "NULL"
        varchar(100) serial "NOT NULL"
        varchar(255) evidence "NULL"
        varchar(20) status "NOT NULL"
        bigint reviewed_by_id FK "NULL"
        timestamptz reviewed_at "NULL"
        text review_note "NOT NULL"
    }
    StudentSkill {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        bigint skill_id FK "NOT NULL"
        smallint level "NOT NULL"
        varchar(255) evidence "NULL"
    }
    Preference {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        bigint position_id FK "NULL"
        varchar(20) mode "NULL"
        text location "NOT NULL"
    }
    CompanyProfile {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint user_id FK "NOT NULL"
        varchar(200) name "NOT NULL"
        varchar(20) tax_code "NOT NULL"
        text description "NOT NULL"
        varchar(120) field "NOT NULL"
        text address "NOT NULL"
        varchar(255) logo "NULL"
        varchar(150) contact_name "NOT NULL"
        varchar(120) contact_title "NOT NULL"
        varchar(254) contact_email "NOT NULL"
        varchar(20) contact_phone "NOT NULL"
        varchar(20) status "NOT NULL"
    }
    LegalDocument {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint company_id FK "NOT NULL"
        varchar(100) license_no "NOT NULL"
        date issue_date "NULL"
        varchar(255) file "NOT NULL"
        varchar(20) status "NOT NULL"
        bigint reviewed_by_id FK "NULL"
        timestamptz reviewed_at "NULL"
        text review_note "NOT NULL"
    }
    Opportunity {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint company_id FK "NOT NULL"
        bigint position_id FK "NOT NULL"
        varchar(200) title "NOT NULL"
        text description "NOT NULL"
        text location "NOT NULL"
        varchar(20) mode "NULL"
        integer slots "NULL"
        date start_date "NULL"
        date end_date "NULL"
        smallint hours_per_week "NULL"
        date deadline "NULL"
        text benefits "NOT NULL"
        text conditions "NOT NULL"
        numeric(12_2) allowance "NULL"
        varchar(20) status "NOT NULL"
        timestamptz published_at "NULL"
    }
    OpportunityRequirement {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint opportunity_id FK "NOT NULL"
        bigint skill_id FK "NOT NULL"
        smallint min_level "NOT NULL"
        boolean required "NOT NULL"
    }
    Favorite {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        bigint opportunity_id FK "NOT NULL"
    }
    StudentSchedule {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        varchar(150) subject "NOT NULL"
        smallint weekday "NOT NULL"
        smallint start_time "NOT NULL"
        smallint end_time "NOT NULL"
        date valid_from "NOT NULL"
        date valid_to "NOT NULL"
    }
    Availability {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        varchar(20) kind "NOT NULL"
        smallint weekday "NOT NULL"
        smallint start_time "NOT NULL"
        smallint end_time "NOT NULL"
        date valid_from "NOT NULL"
        date valid_to "NOT NULL"
    }
    StudentWorkPreference {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        smallint max_hours_per_week "NOT NULL"
        date available_from "NOT NULL"
        date available_to "NOT NULL"
    }
    WorkSchedule {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint opportunity_id FK "NOT NULL"
        smallint weekday "NOT NULL"
        smallint start_time "NOT NULL"
        smallint end_time "NOT NULL"
        date valid_from "NOT NULL"
        date valid_to "NOT NULL"
        boolean mandatory "NOT NULL"
    }
    RecommendationFeedback {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        bigint opportunity_id FK "NOT NULL"
        varchar(20) action "NOT NULL"
    }
    Application {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        bigint opportunity_id FK "NOT NULL"
        varchar(255) cv_file_snapshot "NULL"
        text cover_note "NOT NULL"
        varchar(20) status "NOT NULL"
        timestamptz submitted_at "NOT NULL"
    }
    ApplicationHistory {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint application_id FK "NOT NULL"
        varchar(20) from_status "NULL"
        varchar(20) to_status "NOT NULL"
        bigint actor_id FK "NOT NULL"
        text reason "NOT NULL"
    }
    Message {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint application_id FK "NOT NULL"
        bigint sender_id FK "NOT NULL"
        bigint recipient_id FK "NOT NULL"
        text body "NOT NULL"
        timestamptz read_at "NULL"
    }
    Interview {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint application_id FK "NOT NULL"
        timestamptz starts_at "NOT NULL"
        timestamptz ends_at "NOT NULL"
        varchar(20) mode "NOT NULL"
        text location_or_link "NOT NULL"
        varchar(20) status "NOT NULL"
    }
    Progress {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint application_id FK "NOT NULL"
        date report_date "NOT NULL"
        text content "NOT NULL"
        smallint progress_percent "NOT NULL"
    }
    Evaluation {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint application_id FK "NOT NULL"
        bigint progress_id FK "NULL"
        bigint reviewer_id FK "NOT NULL"
        text comment "NOT NULL"
        numeric(5_2) score "NULL"
        boolean is_final "NOT NULL"
    }
    Notification {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint recipient_id FK "NOT NULL"
        varchar(60) type "NOT NULL"
        varchar(200) title "NOT NULL"
        text body "NOT NULL"
        varchar(500) target_url "NOT NULL"
        timestamptz read_at "NULL"
    }
    Report {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint reporter_id FK "NOT NULL"
        bigint target_user_id FK "NULL"
        bigint target_opportunity_id FK "NULL"
        varchar(150) title "NOT NULL"
        text reason "NOT NULL"
        varchar(100) evidence "NULL"
        varchar(20) status "NOT NULL"
        bigint assigned_to_id FK "NULL"
        text resolution "NOT NULL"
        timestamptz resolved_at "NULL"
    }
    AuditLog {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint actor_id FK "NULL"
        varchar(60) action "NOT NULL"
        varchar(60) target_type "NOT NULL"
        bigint target_id "NULL"
        text reason "NOT NULL"
        jsonb metadata "NOT NULL"
    }
    ModerationRecord {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint opportunity_id FK "NOT NULL"
        varchar(20) kind "NOT NULL"
        varchar(20) outcome "NOT NULL"
        varchar(20) from_status "NOT NULL"
        varchar(20) to_status "NOT NULL"
        text reason "NOT NULL"
        bigint actor_id FK "NULL"
        bigint report_id FK "NULL"
        jsonb flags "NOT NULL"
    }
    ReportReply {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint report_id FK "NOT NULL"
        bigint author_id FK "NULL"
        text body "NOT NULL"
    }
    User ||--o| StudentProfile : "R01 user_id"
    User ||--o| CompanyProfile : "R02 user_id"
    User ||--o{ VerificationToken : "R03 user_id"
    School ||--o{ Major : "R04 school_id"
    Major o|--o{ StudentProfile : "R05 major_id"
    StudentProfile ||--o{ StudentCV : "R06 student_id"
    StudentProfile ||--o{ Certificate : "R07 student_id"
    User o|--o{ Certificate : "R08 reviewed_by_id"
    StudentProfile ||--o{ StudentSkill : "R09 student_id"
    Skill ||--o{ StudentSkill : "R10 skill_id"
    StudentProfile ||--o{ Preference : "R11 student_id"
    Position o|--o{ Preference : "R12 position_id"
    CompanyProfile ||--o{ LegalDocument : "R13 company_id"
    User o|--o{ LegalDocument : "R14 reviewed_by_id"
    CompanyProfile ||--o{ Opportunity : "R15 company_id"
    Position ||--o{ Opportunity : "R16 position_id"
    Opportunity ||--o{ OpportunityRequirement : "R17 opportunity_id"
    Skill ||--o{ OpportunityRequirement : "R18 skill_id"
    StudentProfile ||--o{ Favorite : "R19 student_id"
    Opportunity ||--o{ Favorite : "R20 opportunity_id"
    StudentProfile ||--o{ StudentSchedule : "R21 student_id"
    StudentProfile ||--o{ Availability : "R22 student_id"
    StudentProfile ||--o| StudentWorkPreference : "R23 student_id"
    Opportunity ||--o{ WorkSchedule : "R24 opportunity_id"
    StudentProfile ||--o{ RecommendationFeedback : "R25 student_id"
    Opportunity ||--o{ RecommendationFeedback : "R26 opportunity_id"
    StudentProfile ||--o{ Application : "R27 student_id"
    Opportunity ||--o{ Application : "R28 opportunity_id"
    Application ||--o{ ApplicationHistory : "R29 application_id"
    User ||--o{ ApplicationHistory : "R30 actor_id"
    Application ||--o{ Message : "R31 application_id"
    User ||--o{ Message : "R32 sender_id"
    User ||--o{ Message : "R33 recipient_id"
    Application ||--o{ Interview : "R34 application_id"
    Application ||--o{ Progress : "R35 application_id"
    Application ||--o{ Evaluation : "R36 application_id"
    Progress o|--o{ Evaluation : "R37 progress_id"
    User ||--o{ Evaluation : "R38 reviewer_id"
    User ||--o{ Notification : "R39 recipient_id"
    User ||--o{ Report : "R40 reporter_id"
    User o|--o{ Report : "R41 target_user_id"
    Opportunity o|--o{ Report : "R42 target_opportunity_id"
    User o|--o{ Report : "R43 assigned_to_id"
    User o|--o{ AuditLog : "R44 actor_id"
    Opportunity ||--o{ ModerationRecord : "R45 opportunity_id"
    User o|--o{ ModerationRecord : "R46 actor_id"
    Report o|--o{ ModerationRecord : "R47 report_id"
    Report ||--o{ ReportReply : "R48 report_id"
    User o|--o{ ReportReply : "R49 author_id"
```

#### ERD vật lý A

```mermaid
erDiagram
    User {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        varchar(254) email "NOT NULL"
        varchar(20) phone "NULL"
        varchar(128) password "NOT NULL"
        varchar(20) role "NOT NULL"
        varchar(20) status "NOT NULL"
        boolean is_active "NOT NULL"
        boolean is_staff "NOT NULL"
        timestamptz verified_at "NULL"
        boolean is_superuser "NOT NULL"
        timestamptz last_login "NULL"
    }
    VerificationToken {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint user_id FK "NOT NULL"
        varchar(20) purpose "NOT NULL"
        varchar(64) token_hash "NOT NULL"
        timestamptz expires_at "NOT NULL"
        smallint attempts "NOT NULL"
        timestamptz used_at "NULL"
    }
    School {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        varchar(200) name "NOT NULL"
        text address "NOT NULL"
    }
    Major {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint school_id FK "NOT NULL"
        varchar(200) name "NOT NULL"
    }
    Position {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        varchar(200) name "NOT NULL"
        varchar(120) field "NOT NULL"
    }
    Skill {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        varchar(200) name "NOT NULL"
        varchar(120) category "NOT NULL"
    }
    StudentProfile {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint user_id FK "NOT NULL"
        varchar(150) full_name "NOT NULL"
        bigint major_id FK "NULL"
        smallint year "NULL"
        varchar(255) avatar "NULL"
        text bio "NOT NULL"
    }
    StudentCV {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        varchar(200) title "NOT NULL"
        varchar(255) file "NOT NULL"
        boolean is_current "NOT NULL"
    }
    Certificate {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        varchar(200) name "NOT NULL"
        varchar(200) issuer "NOT NULL"
        date issue_date "NULL"
        varchar(100) serial "NOT NULL"
        varchar(255) evidence "NULL"
        varchar(20) status "NOT NULL"
        bigint reviewed_by_id FK "NULL"
        timestamptz reviewed_at "NULL"
        text review_note "NOT NULL"
    }
    StudentSkill {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        bigint skill_id FK "NOT NULL"
        smallint level "NOT NULL"
        varchar(255) evidence "NULL"
    }
    Preference {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        bigint position_id FK "NULL"
        varchar(20) mode "NULL"
        text location "NOT NULL"
    }
    CompanyProfile {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint user_id FK "NOT NULL"
        varchar(200) name "NOT NULL"
        varchar(20) tax_code "NOT NULL"
        text description "NOT NULL"
        varchar(120) field "NOT NULL"
        text address "NOT NULL"
        varchar(255) logo "NULL"
        varchar(150) contact_name "NOT NULL"
        varchar(120) contact_title "NOT NULL"
        varchar(254) contact_email "NOT NULL"
        varchar(20) contact_phone "NOT NULL"
        varchar(20) status "NOT NULL"
    }
    LegalDocument {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint company_id FK "NOT NULL"
        varchar(100) license_no "NOT NULL"
        date issue_date "NULL"
        varchar(255) file "NOT NULL"
        varchar(20) status "NOT NULL"
        bigint reviewed_by_id FK "NULL"
        timestamptz reviewed_at "NULL"
        text review_note "NOT NULL"
    }
    User ||--o| StudentProfile : "R01 user_id"
    User ||--o| CompanyProfile : "R02 user_id"
    User ||--o{ VerificationToken : "R03 user_id"
    School ||--o{ Major : "R04 school_id"
    Major o|--o{ StudentProfile : "R05 major_id"
    StudentProfile ||--o{ StudentCV : "R06 student_id"
    StudentProfile ||--o{ Certificate : "R07 student_id"
    User o|--o{ Certificate : "R08 reviewed_by_id"
    StudentProfile ||--o{ StudentSkill : "R09 student_id"
    Skill ||--o{ StudentSkill : "R10 skill_id"
    StudentProfile ||--o{ Preference : "R11 student_id"
    Position o|--o{ Preference : "R12 position_id"
    CompanyProfile ||--o{ LegalDocument : "R13 company_id"
    User o|--o{ LegalDocument : "R14 reviewed_by_id"
```

#### ERD vật lý B

```mermaid
erDiagram
    Position {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        varchar(200) name "NOT NULL"
        varchar(120) field "NOT NULL"
    }
    Skill {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        varchar(200) name "NOT NULL"
        varchar(120) category "NOT NULL"
    }
    StudentProfile {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint user_id FK "NOT NULL"
        varchar(150) full_name "NOT NULL"
        bigint major_id FK "NULL"
        smallint year "NULL"
        varchar(255) avatar "NULL"
        text bio "NOT NULL"
    }
    CompanyProfile {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint user_id FK "NOT NULL"
        varchar(200) name "NOT NULL"
        varchar(20) tax_code "NOT NULL"
        text description "NOT NULL"
        varchar(120) field "NOT NULL"
        text address "NOT NULL"
        varchar(255) logo "NULL"
        varchar(150) contact_name "NOT NULL"
        varchar(120) contact_title "NOT NULL"
        varchar(254) contact_email "NOT NULL"
        varchar(20) contact_phone "NOT NULL"
        varchar(20) status "NOT NULL"
    }
    Opportunity {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint company_id FK "NOT NULL"
        bigint position_id FK "NOT NULL"
        varchar(200) title "NOT NULL"
        text description "NOT NULL"
        text location "NOT NULL"
        varchar(20) mode "NULL"
        integer slots "NULL"
        date start_date "NULL"
        date end_date "NULL"
        smallint hours_per_week "NULL"
        date deadline "NULL"
        text benefits "NOT NULL"
        text conditions "NOT NULL"
        numeric(12_2) allowance "NULL"
        varchar(20) status "NOT NULL"
        timestamptz published_at "NULL"
    }
    OpportunityRequirement {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint opportunity_id FK "NOT NULL"
        bigint skill_id FK "NOT NULL"
        smallint min_level "NOT NULL"
        boolean required "NOT NULL"
    }
    Favorite {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        bigint opportunity_id FK "NOT NULL"
    }
    StudentSchedule {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        varchar(150) subject "NOT NULL"
        smallint weekday "NOT NULL"
        smallint start_time "NOT NULL"
        smallint end_time "NOT NULL"
        date valid_from "NOT NULL"
        date valid_to "NOT NULL"
    }
    Availability {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        varchar(20) kind "NOT NULL"
        smallint weekday "NOT NULL"
        smallint start_time "NOT NULL"
        smallint end_time "NOT NULL"
        date valid_from "NOT NULL"
        date valid_to "NOT NULL"
    }
    StudentWorkPreference {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        smallint max_hours_per_week "NOT NULL"
        date available_from "NOT NULL"
        date available_to "NOT NULL"
    }
    WorkSchedule {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint opportunity_id FK "NOT NULL"
        smallint weekday "NOT NULL"
        smallint start_time "NOT NULL"
        smallint end_time "NOT NULL"
        date valid_from "NOT NULL"
        date valid_to "NOT NULL"
        boolean mandatory "NOT NULL"
    }
    RecommendationFeedback {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        bigint opportunity_id FK "NOT NULL"
        varchar(20) action "NOT NULL"
    }
    CompanyProfile ||--o{ Opportunity : "R15 company_id"
    Position ||--o{ Opportunity : "R16 position_id"
    Opportunity ||--o{ OpportunityRequirement : "R17 opportunity_id"
    Skill ||--o{ OpportunityRequirement : "R18 skill_id"
    StudentProfile ||--o{ Favorite : "R19 student_id"
    Opportunity ||--o{ Favorite : "R20 opportunity_id"
    StudentProfile ||--o{ StudentSchedule : "R21 student_id"
    StudentProfile ||--o{ Availability : "R22 student_id"
    StudentProfile ||--o| StudentWorkPreference : "R23 student_id"
    Opportunity ||--o{ WorkSchedule : "R24 opportunity_id"
    StudentProfile ||--o{ RecommendationFeedback : "R25 student_id"
    Opportunity ||--o{ RecommendationFeedback : "R26 opportunity_id"
```

#### ERD vật lý C

```mermaid
erDiagram
    User {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        varchar(254) email "NOT NULL"
        varchar(20) phone "NULL"
        varchar(128) password "NOT NULL"
        varchar(20) role "NOT NULL"
        varchar(20) status "NOT NULL"
        boolean is_active "NOT NULL"
        boolean is_staff "NOT NULL"
        timestamptz verified_at "NULL"
        boolean is_superuser "NOT NULL"
        timestamptz last_login "NULL"
    }
    StudentProfile {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint user_id FK "NOT NULL"
        varchar(150) full_name "NOT NULL"
        bigint major_id FK "NULL"
        smallint year "NULL"
        varchar(255) avatar "NULL"
        text bio "NOT NULL"
    }
    Opportunity {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint company_id FK "NOT NULL"
        bigint position_id FK "NOT NULL"
        varchar(200) title "NOT NULL"
        text description "NOT NULL"
        text location "NOT NULL"
        varchar(20) mode "NULL"
        integer slots "NULL"
        date start_date "NULL"
        date end_date "NULL"
        smallint hours_per_week "NULL"
        date deadline "NULL"
        text benefits "NOT NULL"
        text conditions "NOT NULL"
        numeric(12_2) allowance "NULL"
        varchar(20) status "NOT NULL"
        timestamptz published_at "NULL"
    }
    Application {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint student_id FK "NOT NULL"
        bigint opportunity_id FK "NOT NULL"
        varchar(255) cv_file_snapshot "NULL"
        text cover_note "NOT NULL"
        varchar(20) status "NOT NULL"
        timestamptz submitted_at "NOT NULL"
    }
    ApplicationHistory {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint application_id FK "NOT NULL"
        varchar(20) from_status "NULL"
        varchar(20) to_status "NOT NULL"
        bigint actor_id FK "NOT NULL"
        text reason "NOT NULL"
    }
    Message {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint application_id FK "NOT NULL"
        bigint sender_id FK "NOT NULL"
        bigint recipient_id FK "NOT NULL"
        text body "NOT NULL"
        timestamptz read_at "NULL"
    }
    Interview {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint application_id FK "NOT NULL"
        timestamptz starts_at "NOT NULL"
        timestamptz ends_at "NOT NULL"
        varchar(20) mode "NOT NULL"
        text location_or_link "NOT NULL"
        varchar(20) status "NOT NULL"
    }
    Progress {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint application_id FK "NOT NULL"
        date report_date "NOT NULL"
        text content "NOT NULL"
        smallint progress_percent "NOT NULL"
    }
    Evaluation {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint application_id FK "NOT NULL"
        bigint progress_id FK "NULL"
        bigint reviewer_id FK "NOT NULL"
        text comment "NOT NULL"
        numeric(5_2) score "NULL"
        boolean is_final "NOT NULL"
    }
    Notification {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint recipient_id FK "NOT NULL"
        varchar(60) type "NOT NULL"
        varchar(200) title "NOT NULL"
        text body "NOT NULL"
        varchar(500) target_url "NOT NULL"
        timestamptz read_at "NULL"
    }
    StudentProfile ||--o{ Application : "R27 student_id"
    Opportunity ||--o{ Application : "R28 opportunity_id"
    Application ||--o{ ApplicationHistory : "R29 application_id"
    User ||--o{ ApplicationHistory : "R30 actor_id"
    Application ||--o{ Message : "R31 application_id"
    User ||--o{ Message : "R32 sender_id"
    User ||--o{ Message : "R33 recipient_id"
    Application ||--o{ Interview : "R34 application_id"
    Application ||--o{ Progress : "R35 application_id"
    Application ||--o{ Evaluation : "R36 application_id"
    Progress o|--o{ Evaluation : "R37 progress_id"
    User ||--o{ Evaluation : "R38 reviewer_id"
    User ||--o{ Notification : "R39 recipient_id"
```

#### ERD vật lý D

```mermaid
erDiagram
    User {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        varchar(254) email "NOT NULL"
        varchar(20) phone "NULL"
        varchar(128) password "NOT NULL"
        varchar(20) role "NOT NULL"
        varchar(20) status "NOT NULL"
        boolean is_active "NOT NULL"
        boolean is_staff "NOT NULL"
        timestamptz verified_at "NULL"
        boolean is_superuser "NOT NULL"
        timestamptz last_login "NULL"
    }
    Opportunity {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint company_id FK "NOT NULL"
        bigint position_id FK "NOT NULL"
        varchar(200) title "NOT NULL"
        text description "NOT NULL"
        text location "NOT NULL"
        varchar(20) mode "NULL"
        integer slots "NULL"
        date start_date "NULL"
        date end_date "NULL"
        smallint hours_per_week "NULL"
        date deadline "NULL"
        text benefits "NOT NULL"
        text conditions "NOT NULL"
        numeric(12_2) allowance "NULL"
        varchar(20) status "NOT NULL"
        timestamptz published_at "NULL"
    }
    Report {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint reporter_id FK "NOT NULL"
        bigint target_user_id FK "NULL"
        bigint target_opportunity_id FK "NULL"
        varchar(150) title "NOT NULL"
        text reason "NOT NULL"
        varchar(100) evidence "NULL"
        varchar(20) status "NOT NULL"
        bigint assigned_to_id FK "NULL"
        text resolution "NOT NULL"
        timestamptz resolved_at "NULL"
    }
    AuditLog {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint actor_id FK "NULL"
        varchar(60) action "NOT NULL"
        varchar(60) target_type "NOT NULL"
        bigint target_id "NULL"
        text reason "NOT NULL"
        jsonb metadata "NOT NULL"
    }
    ModerationRecord {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint opportunity_id FK "NOT NULL"
        varchar(20) kind "NOT NULL"
        varchar(20) outcome "NOT NULL"
        varchar(20) from_status "NOT NULL"
        varchar(20) to_status "NOT NULL"
        text reason "NOT NULL"
        bigint actor_id FK "NULL"
        bigint report_id FK "NULL"
        jsonb flags "NOT NULL"
    }
    ReportReply {
        bigint id PK "NOT NULL"
        timestamptz created_at "NOT NULL"
        timestamptz updated_at "NOT NULL"
        bigint report_id FK "NOT NULL"
        bigint author_id FK "NULL"
        text body "NOT NULL"
    }
    User ||--o{ Report : "R40 reporter_id"
    User o|--o{ Report : "R41 target_user_id"
    Opportunity o|--o{ Report : "R42 target_opportunity_id"
    User o|--o{ Report : "R43 assigned_to_id"
    User o|--o{ AuditLog : "R44 actor_id"
    Opportunity ||--o{ ModerationRecord : "R45 opportunity_id"
    User o|--o{ ModerationRecord : "R46 actor_id"
    Report o|--o{ ModerationRecord : "R47 report_id"
    Report ||--o{ ReportReply : "R48 report_id"
    User o|--o{ ReportReply : "R49 author_id"
```

#### 8.3 Ma trận FK và chính sách xóa

| Quan hệ | Bảng con.cột | Bảng cha | NULL | on_delete Django |
|---|---|---|---|---|
| R01 | StudentProfile.user_id | User.id | Không | PROTECT |
| R02 | CompanyProfile.user_id | User.id | Không | PROTECT |
| R03 | VerificationToken.user_id | User.id | Không | CASCADE |
| R04 | Major.school_id | School.id | Không | PROTECT |
| R05 | StudentProfile.major_id | Major.id | Có | PROTECT |
| R06 | StudentCV.student_id | StudentProfile.id | Không | CASCADE |
| R07 | Certificate.student_id | StudentProfile.id | Không | PROTECT |
| R08 | Certificate.reviewed_by_id | User.id | Có | PROTECT |
| R09 | StudentSkill.student_id | StudentProfile.id | Không | CASCADE |
| R10 | StudentSkill.skill_id | Skill.id | Không | PROTECT |
| R11 | Preference.student_id | StudentProfile.id | Không | CASCADE |
| R12 | Preference.position_id | Position.id | Có | PROTECT |
| R13 | LegalDocument.company_id | CompanyProfile.id | Không | PROTECT |
| R14 | LegalDocument.reviewed_by_id | User.id | Có | PROTECT |
| R15 | Opportunity.company_id | CompanyProfile.id | Không | PROTECT |
| R16 | Opportunity.position_id | Position.id | Không | PROTECT |
| R17 | OpportunityRequirement.opportunity_id | Opportunity.id | Không | CASCADE |
| R18 | OpportunityRequirement.skill_id | Skill.id | Không | PROTECT |
| R19 | Favorite.student_id | StudentProfile.id | Không | CASCADE |
| R20 | Favorite.opportunity_id | Opportunity.id | Không | CASCADE |
| R21 | StudentSchedule.student_id | StudentProfile.id | Không | CASCADE |
| R22 | Availability.student_id | StudentProfile.id | Không | CASCADE |
| R23 | StudentWorkPreference.student_id | StudentProfile.id | Không | CASCADE |
| R24 | WorkSchedule.opportunity_id | Opportunity.id | Không | CASCADE |
| R25 | RecommendationFeedback.student_id | StudentProfile.id | Không | CASCADE |
| R26 | RecommendationFeedback.opportunity_id | Opportunity.id | Không | CASCADE |
| R27 | Application.student_id | StudentProfile.id | Không | PROTECT |
| R28 | Application.opportunity_id | Opportunity.id | Không | PROTECT |
| R29 | ApplicationHistory.application_id | Application.id | Không | PROTECT |
| R30 | ApplicationHistory.actor_id | User.id | Không | PROTECT |
| R31 | Message.application_id | Application.id | Không | PROTECT |
| R32 | Message.sender_id | User.id | Không | PROTECT |
| R33 | Message.recipient_id | User.id | Không | PROTECT |
| R34 | Interview.application_id | Application.id | Không | PROTECT |
| R35 | Progress.application_id | Application.id | Không | PROTECT |
| R36 | Evaluation.application_id | Application.id | Không | PROTECT |
| R37 | Evaluation.progress_id | Progress.id | Có | PROTECT |
| R38 | Evaluation.reviewer_id | User.id | Không | PROTECT |
| R39 | Notification.recipient_id | User.id | Không | PROTECT |
| R40 | Report.reporter_id | User.id | Không | PROTECT |
| R41 | Report.target_user_id | User.id | Có | PROTECT |
| R42 | Report.target_opportunity_id | Opportunity.id | Có | PROTECT |
| R43 | Report.assigned_to_id | User.id | Có | SET_NULL |
| R44 | AuditLog.actor_id | User.id | Có | SET_NULL |
| R45 | ModerationRecord.opportunity_id | Opportunity.id | Không | PROTECT |
| R46 | ModerationRecord.actor_id | User.id | Có | SET_NULL |
| R47 | ModerationRecord.report_id | Report.id | Có | SET_NULL |
| R48 | ReportReply.report_id | Report.id | Không | PROTECT |
| R49 | ReportReply.author_id | User.id | Có | SET_NULL |

PROTECT bảo vệ lịch sử, hồ sơ pháp lý, danh mục và chủ thể nghiệp vụ. CASCADE chỉ khi xóa cha hợp lệ, không dùng để xóa lịch sử. SET_NULL giữ nguyên sự kiện khi actor/assigned_to/report được phép xóa. Không xóa tài khoản/tin/đơn có lịch sử; ưu tiên trạng thái. Certificate/LegalDocument reviewer và Evaluation progress dùng PROTECT kể cả nullable.

---

<a id="chuong-5"></a>

## Chương 5. Data Dictionary

#### 2.2. Từ điển dữ liệu

Mọi bảng có id (ID, PK, bắt buộc), created_at và updated_at (DateTime, bắt buộc). Dấu ? = tùy chọn; còn lại bắt buộc trừ LD02. FK được biểu diễn bằng tên trường logic có hậu tố _id. Miền dữ liệu: ID, String, Text, Integer, Decimal, Boolean, Date, Time, DateTime, Enum, FileRef, JSON. Kiểu PostgreSQL, độ dài, default và blank chính thức thuộc Phase 3.

#### ENT01 — accounts.User (Người dùng)

Owner: Hiếu. Module liên quan: 001–003,006,015,019,075,079,081–082.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| email | String | Có |  |
| phone | String | Không |  |
| password | String | Có | Hash, không lưu rõ |
| role | Enum | Có |  |
| status | Enum | Có |  |
| is_active | Boolean | Có |  |
| is_staff | Boolean | Có |  |
| verified_at | DateTime | Không |  |
| is_superuser | Boolean | Có |  |
| last_login | DateTime | Không |  |
**Ràng buộc:** email chuẩn hóa UQ; phone UQ khi có; role STUDENT/EMPLOYER/ADMIN; status PENDING/ACTIVE/LOCKED.


#### ENT02 — accounts.VerificationToken (Mã xác thực)

Owner: Hiếu. Module liên quan: 002–003,006.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| user_id | ID | Có | FK → User.id |
| purpose | Enum | Có |  |
| token_hash | String | Có | Hash, không lưu rõ |
| expires_at | DateTime | Có |  |
| attempts | Integer | Có |  |
| used_at | DateTime | Không |  |
**Ràng buộc:** OTP một lần, 5 phút, tối đa 5 lần thử; giới hạn tần suất; purpose REGISTER/PASSWORD_RESET/LOGIN_2FA/CHANGE_PASSWORD; attempts 0–5.


#### ENT03 — catalogs.School (Trường học)

Owner: Gia Bảo. Module liên quan: 090.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| name | String | Có |  |
| address | Text | Không |  |
**Ràng buộc:** UQ name.


#### ENT04 — catalogs.Major (Ngành học)

Owner: Gia Bảo. Module liên quan: 090.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| school_id | ID | Có | FK → School.id |
| name | String | Có |  |
**Ràng buộc:** UQ(school,name).


#### ENT05 — catalogs.Position (Vị trí học việc)

Owner: Gia Bảo. Module liên quan: 088.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| name | String | Có |  |
| field | String | Có |  |
**Ràng buộc:** UQ(field,name).


#### ENT06 — catalogs.Skill (Kỹ năng)

Owner: Gia Bảo. Module liên quan: 089.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| name | String | Có |  |
| category | String | Có |  |
**Ràng buộc:** UQ(category,name).


#### ENT07 — students.StudentProfile (Hồ sơ sinh viên)

Owner: Gia Bảo. Module liên quan: 004–005.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| user_id | ID | Có | FK → User.id |
| full_name | String | Có |  |
| major_id | ID | Không | FK → Major.id |
| year | Integer | Không |  |
| avatar | FileRef | Không |  |
| bio | Text | Không |  |
**Ràng buộc:** UQ user; year > 0 khi có.


#### ENT08 — students.StudentCV (CV)

Owner: Gia Bảo. Module liên quan: 060, hồ sơ mục 1.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| student_id | ID | Có | FK → StudentProfile.id |
| title | String | Có |  |
| file | FileRef | Có |  |
| is_current | Boolean | Có |  |
**Ràng buộc:** tối đa một CV hiện hành/sinh viên; file PDF.


#### ENT09 — students.Certificate (Chứng chỉ)

Owner: Gia Bảo. Module liên quan: 007–009,076.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| student_id | ID | Có | FK → StudentProfile.id |
| name | String | Có |  |
| issuer | String | Có |  |
| issue_date | Date | Không |  |
| serial | String | Không |  |
| evidence | FileRef | Không |  |
| status | Enum | Có |  |
| reviewed_by_id | ID | Không | FK → User.id |
| reviewed_at | DateTime | Không |  |
| review_note | Text | Không |  |
**Ràng buộc:** trạng thái PENDING/VERIFIED/REJECTED.


#### ENT10 — students.StudentSkill (Kỹ năng sinh viên)

Owner: Gia Bảo. Module liên quan: 010–011.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| student_id | ID | Có | FK → StudentProfile.id |
| skill_id | ID | Có | FK → Skill.id |
| level | Integer | Có |  |
| evidence | FileRef | Không |  |
**Ràng buộc:** UQ(student,skill); level 1–5.


#### ENT11 — students.Preference (Nguyện vọng)

Owner: Gia Bảo. Module liên quan: 012–014.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| student_id | ID | Có | FK → StudentProfile.id |
| position_id | ID | Không | FK → Position.id |
| mode | Enum | Không |  |
| location | Text | Không |  |
**Ràng buộc:** ít nhất một tiêu chí có giá trị.


#### ENT12 — companies.CompanyProfile (Hồ sơ doanh nghiệp)

Owner: Gia Bảo. Module liên quan: 015–018,059,078.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| user_id | ID | Có | FK → User.id |
| name | String | Có |  |
| tax_code | String | Có |  |
| description | Text | Không |  |
| field | String | Có |  |
| address | Text | Có |  |
| logo | FileRef | Không |  |
| contact_name | String | Có |  |
| contact_title | String | Không |  |
| contact_email | String | Có |  |
| contact_phone | String | Không |  |
| status | Enum | Có |  |
**Ràng buộc:** UQ user, tax_code; status PENDING/VERIFIED/REJECTED.


#### ENT13 — companies.LegalDocument (Hồ sơ pháp lý)

Owner: Gia Bảo. Module liên quan: 016,078.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| company_id | ID | Có | FK → CompanyProfile.id |
| license_no | String | Có |  |
| issue_date | Date | Không |  |
| file | FileRef | Có |  |
| status | Enum | Có |  |
| reviewed_by_id | ID | Không | FK → User.id |
| reviewed_at | DateTime | Không |  |
| review_note | Text | Không |  |
**Ràng buộc:** lưu hồ sơ kiểm duyệt, không công khai file.


#### ENT14 — opportunities.Opportunity (Cơ hội học việc)

Owner: Huy. Module liên quan: 020–030,058,083–085.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| company_id | ID | Có | FK → CompanyProfile.id |
| position_id | ID | Có | FK → Position.id |
| title | String | Có |  |
| description | Text | Có điều kiện (LD02) |  |
| location | Text | Có điều kiện (LD02) |  |
| mode | Enum | Có điều kiện (LD02) |  |
| slots | Integer | Có điều kiện (LD02) |  |
| start_date | Date | Không |  |
| end_date | Date | Không |  |
| hours_per_week | Integer | Có điều kiện (LD02) |  |
| deadline | Date | Có điều kiện (LD02) |  |
| benefits | Text | Không |  |
| conditions | Text | Không |  |
| allowance | Decimal | Không |  |
| status | Enum | Có |  |
| published_at | DateTime | Không |  |
**Ràng buộc:** slots > 0; hours 1–168; end >= start; allowance >= 0 nếu có; LD02: DRAFT có thể thiếu description, location, mode, slots, hours_per_week, deadline; khi gửi duyệt phải đầy đủ.


#### ENT15 — opportunities.OpportunityRequirement (Yêu cầu kỹ năng)

Owner: Huy. Module liên quan: 026.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| opportunity_id | ID | Có | FK → Opportunity.id |
| skill_id | ID | Có | FK → Skill.id |
| min_level | Integer | Có |  |
| required | Boolean | Có |  |
**Ràng buộc:** UQ(opportunity,skill); level 1–5.


#### ENT16 — search.Favorite (Yêu thích)

Owner: Huy. Module liên quan: 048.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| student_id | ID | Có | FK → StudentProfile.id |
| opportunity_id | ID | Có | FK → Opportunity.id |
**Ràng buộc:** UQ(student,opportunity).


#### ENT17 — schedules.StudentSchedule (Lịch học)

Owner: Văn Bảo. Module liên quan: 032–035.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| student_id | ID | Có | FK → StudentProfile.id |
| subject | String | Không |  |
| weekday | Integer | Có |  |
| start_time | Time | Có |  |
| end_time | Time | Có |  |
| valid_from | Date | Có |  |
| valid_to | Date | Có |  |
**Ràng buộc:** weekday 0–6; start < end; valid_from <= valid_to; không trùng bản ghi.


#### ENT18 — schedules.Availability (Khung giờ bận/rảnh)

Owner: Văn Bảo. Module liên quan: 036–037.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| student_id | ID | Có | FK → StudentProfile.id |
| kind | Enum | Có |  |
| weekday | Integer | Có |  |
| start_time | Time | Có |  |
| end_time | Time | Có |  |
| valid_from | Date | Có |  |
| valid_to | Date | Có |  |
**Ràng buộc:** kiểm tra tương tự lịch học.


#### ENT19 — schedules.StudentWorkPreference (Giới hạn thời gian)

Owner: Văn Bảo. Module liên quan: 038–039.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| student_id | ID | Có | FK → StudentProfile.id |
| max_hours_per_week | Integer | Có |  |
| available_from | Date | Có |  |
| available_to | Date | Có |  |
**Ràng buộc:** UQ student; hours 1–168; khoảng ngày hợp lệ.


#### ENT20 — schedules.WorkSchedule (Ca học việc)

Owner: Văn Bảo. Module liên quan: 041–042.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| opportunity_id | ID | Có | FK → Opportunity.id |
| weekday | Integer | Có |  |
| start_time | Time | Có |  |
| end_time | Time | Có |  |
| valid_from | Date | Có |  |
| valid_to | Date | Có |  |
| mandatory | Boolean | Có |  |
**Ràng buộc:** ca bắt buộc/tùy chọn; kiểm tra giờ và ngày.


#### ENT21 — matching.RecommendationFeedback (Phản hồi đề xuất)

Owner: Văn Bảo. Module liên quan: 054.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| student_id | ID | Có | FK → StudentProfile.id |
| opportunity_id | ID | Có | FK → Opportunity.id |
| action | Enum | Có |  |
**Ràng buộc:** UQ(student,opportunity).


#### ENT22 — applications.Application (Đơn ứng tuyển)

Owner: Thu An. Module liên quan: 060–062,068–070.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| student_id | ID | Có | FK → StudentProfile.id |
| opportunity_id | ID | Có | FK → Opportunity.id |
| cv_file_snapshot | FileRef | Không |  |
| cover_note | Text | Không |  |
| status | Enum | Có |  |
| submitted_at | DateTime | Có |  |
**Ràng buộc:** UQ(student,opportunity); lưu bản CV nộp cố định, không phụ thuộc bản CV hiện hành.


#### ENT23 — applications.ApplicationHistory (Lịch sử ứng tuyển)

Owner: Thu An. Module liên quan: 062,070.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| application_id | ID | Có | FK → Application.id |
| from_status | Enum | Không |  |
| to_status | Enum | Có |  |
| actor_id | ID | Có | FK → User.id |
| reason | Text | Không |  |
**Ràng buộc:** append-only; cập nhật trong cùng giao dịch với đơn.


#### ENT24 — messaging.Message (Tin nhắn)

Owner: Thu An. Module liên quan: 064,071.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| application_id | ID | Có | FK → Application.id |
| sender_id | ID | Có | FK → User.id |
| recipient_id | ID | Có | FK → User.id |
| body | Text | Có |  |
| read_at | DateTime | Không |  |
**Ràng buộc:** sender khác recipient; hai bên phải thuộc đơn.


#### ENT25 — interviews.Interview (Phỏng vấn)

Owner: Thu An. Module liên quan: 065,072.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| application_id | ID | Có | FK → Application.id |
| starts_at | DateTime | Có |  |
| ends_at | DateTime | Có |  |
| mode | Enum | Có |  |
| location_or_link | Text | Có |  |
| status | Enum | Có |  |
**Ràng buộc:** start < end; PENDING/CONFIRMED/DECLINED/CANCELLED/COMPLETED.


#### ENT26 — progress.Progress (Tiến độ)

Owner: Thu An. Module liên quan: 066.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| application_id | ID | Có | FK → Application.id |
| report_date | Date | Có |  |
| content | Text | Có |  |
| progress_percent | Integer | Có |  |
**Ràng buộc:** chỉ đơn đang học việc; 0–100.


#### ENT27 — progress.Evaluation (Đánh giá)

Owner: Thu An. Module liên quan: 067,073–074.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| application_id | ID | Có | FK → Application.id |
| progress_id | ID | Không | FK → Progress.id |
| reviewer_id | ID | Có | FK → User.id |
| comment | Text | Có |  |
| score | Decimal | Không |  |
| is_final | Boolean | Có |  |
**Ràng buộc:** score 0–100 nếu có; tối đa một đánh giá cuối/đơn.


#### ENT28 — notifications.Notification (Thông báo)

Owner: Thu An. Module liên quan: 063.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| recipient_id | ID | Có | FK → User.id |
| type | String | Có |  |
| title | String | Có |  |
| body | Text | Có |  |
| target_url | String | Không |  |
| read_at | DateTime | Không |  |
**Ràng buộc:** chỉ người nhận đọc; index(recipient,read_at).


#### ENT29 — moderation.Report (Báo cáo)

Owner: Hiếu. Module liên quan: 077,080,086–087.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| reporter_id | ID | Có | FK → User.id |
| target_user_id | ID | Không | FK → User.id |
| target_opportunity_id | ID | Không | FK → Opportunity.id |
| title | String | Có |  |
| reason | Text | Có |  |
| evidence | FileRef | Không |  |
| status | Enum | Có |  |
| assigned_to_id | ID | Không | FK → User.id |
| resolution | Text | Không |  |
| resolved_at | DateTime | Không |  |
**Ràng buộc:** đúng một đối tượng bị báo cáo; OPEN/IN_REVIEW/RESOLVED/REJECTED.


#### ENT30 — moderation.AuditLog (Nhật ký quản trị)

Owner: Hiếu. Module liên quan: 075–087.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| actor_id | ID | Không | FK → User.id |
| action | String | Có |  |
| target_type | String | Không |  |
| target_id | ID | Không | Tham chiếu đa hình, không phải FK |
| reason | Text | Không |  |
| metadata | JSON | Có |  |
**Ràng buộc:** append-only; không lưu mật khẩu/OTP/bí mật.


#### ENT31 — moderation.ModerationRecord (Lịch sử kiểm duyệt)

Owner: Hiếu. Module liên quan: 031,083–086,092–093.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| opportunity_id | ID | Có | FK → Opportunity.id |
| kind | Enum | Có |  |
| outcome | Enum | Có |  |
| from_status | Enum | Có |  |
| to_status | Enum | Có |  |
| reason | Text | Không |  |
| actor_id | ID | Không | FK → User.id |
| report_id | ID | Không | FK → Report.id |
| flags | JSON | Có |  |
**Ràng buộc:** append-only; kind REVIEW/CONTENT_CHECK/REMOVAL; outcome APPROVED/REJECTED/CLEAR/WARNED/REMOVED.


#### ENT32 — moderation.ReportReply (Phản hồi báo cáo)

Owner: Hiếu. Module liên quan: 087.
| Thuộc tính | Miền | Bắt buộc | Ghi chú |
|---|---|---|---|
| report_id | ID | Có | FK → Report.id |
| author_id | ID | Không | FK → User.id |
| body | Text | Có |  |
**Ràng buộc:** append-only; phản hồi công khai cho người báo cáo, không lộ resolution nội bộ.

### 8. Thiết kế vật lý PostgreSQL — bản đề xuất chờ nghiệm thu

PostgreSQL 17 / Django 5.2 LTS; database HETHONGHOCVIEC. 32 bảng nghiệp vụ, 49 FK. Tên bảng mặc định app_model viết thường, phải đối chiếu db_table và migration thực tế trước triển khai. Không tạo Location, MatchingScore hoặc bảng dashboard. Các bảng Django auth/group/permission/session/migration và M2M kỹ thuật nằm ngoài baseline.

#### 8.1 Quy ước vật lý

- PK BigAutoField → bigint identity; mọi FK bigint. Timestamp timestamptz, USE_TZ=True, Asia/Ho_Chi_Minh hiển thị; lưu thời điểm tuyệt đối, ngày lịch theo giờ Việt Nam. created_at default timezone.now, updated_at auto_now; không mặc định SQL cho các default ORM.
- Chuỗi tùy chọn dùng rỗng thay NULL, ngoại lệ phone, enum tùy chọn, file tùy chọn, AuditLog.target_id và FK tùy chọn; giữ nguyên Report.resolution/AuditLog.reason/ModerationRecord.reason là text không NULL. FileField lưu đường dẫn, không lưu byte. Độ dài file mới 255; Report.evidence giữ 100 theo mặc định Django hiện hữu, cần kiểm tra migration.
- Các độ dài, default mới, index và chính sách FK chưa có trong code là đề xuất vật lý, không phải trạng thái DB. Blank là kiểm tra form Django, không tương đương NULL. Default ghi dưới đây là ORM; dấu — nghĩa là không khai báo default (chuỗi rỗng có thể do Django cung cấp).
- FK Django on_delete thực thi qua ORM collector; PostgreSQL FK mặc định NO ACTION, không tự sinh SQL ON DELETE CASCADE/SET NULL. Không cho ứng dụng xóa trực tiếp bằng SQL. Index B-tree mặc định PK/UQ/FK; bỏ index FK đơn dư thừa khi có index ghép cùng tiền tố sau đo đạc, không bỏ index hiện có tùy tiện.
- Mốc lịch đề xuất lưu phút từ 0 đến 1440 bằng PositiveSmallIntegerField, giữ tên start_time/end_time nhưng đổi biểu diễn vật lý; 1440 chỉ được làm điểm cuối. Không dùng time 24:00 vì Python datetime.time không hỗ trợ. Đây là PD01 cần duyệt.

#### 8.2 Data Dictionary vật lý đầy đủ

Metadata timestamp: created_at có blank=False, editable=False, default=timezone.now; updated_at có auto_now=True (blank=True, editable=False). Cả hai NOT NULL. Giữ nguyên BaseModel.

Mỗi bảng ghi module áp dụng cho toàn bộ thuộc tính của bảng; không khẳng định mỗi module sử dụng mọi cột. Mục 6 là ánh xạ nghiệp vụ; chưa có ma trận CRUD cấp cột được xác minh. Cột CK/IX tham chiếu danh sách ngay dưới bảng; UQ ghép/điều kiện không có nghĩa từng cột unique.

##### ENT01 — Người dùng (`accounts_user`)
Model `accounts.User` · Module: 001–003,006,015,019,075,079,081–082.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Email — Email của người dùng | email | email | EmailField | varchar(254) | 254 | — | Không | Không | Có | — | UQ, CK, SV nonblank |
| Điện thoại — Điện thoại của người dùng | phone | phone | CharField | varchar(20) | 20 | — | Có | Có | Có | — | UQ, CK |
| Mật khẩu băm — Hash, không lưu rõ | password | password | CharField | varchar(128) | 128 | — | Không | Không | Không | — | — |
| Vai trò — Vai trò của người dùng | role | role | CharField | varchar(20) | 20 | — | Không | Không | Không | STUDENT | IX, CK |
| Trạng thái — Trạng thái của người dùng | status | status | CharField | varchar(20) | 20 | — | Không | Không | Không | PENDING | IX, CK |
| Hoạt động — Hoạt động của người dùng | is_active | is_active | BooleanField | boolean | — | — | Không | Không | Không | True | — |
| Nhân viên quản trị — Nhân viên quản trị của người dùng | is_staff | is_staff | BooleanField | boolean | — | — | Không | Không | Không | False | — |
| Ngày xác minh — Ngày xác minh của người dùng | verified_at | verified_at | DateTimeField | timestamptz | — | — | Có | Có | Không | — | — |
| Siêu quản trị — Siêu quản trị của người dùng | is_superuser | is_superuser | BooleanField | boolean | — | — | Không | Không | Không | False | — |
| Đăng nhập cuối — Đăng nhập cuối của người dùng | last_login | last_login | DateTimeField | timestamptz | — | — | Có | Có | Không | — | — |

**Unique:** email; phone.
**Check:** role ∈ STUDENT,EMPLOYER,ADMIN; status ∈ PENDING,ACTIVE,LOCKED; email = lower(email); phone NULL hoặc khác rỗng.
**Index bổ sung:** role,status.

##### ENT02 — Mã xác thực (`accounts_verificationtoken`)
Model `accounts.VerificationToken` · Module: 002–003,006.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | IX |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Người dùng — FK → User.id | user | user_id | ForeignKey | bigint | — | R03 → User.id / CASCADE | Không | Không | Không | — | FK, IX |
| Mục đích — Mục đích của mã xác thực | purpose | purpose | CharField | varchar(20) | 20 | — | Không | Không | Không | — | IX, CK |
| Mã băm OTP — Hash, không lưu rõ | token_hash | token_hash | CharField | varchar(64) | 64 | — | Không | Không | Không | — | SV nonblank |
| Hết hạn — Hết hạn của mã xác thực | expires_at | expires_at | DateTimeField | timestamptz | — | — | Không | Không | Không | — | — |
| Số lần thử — Số lần thử của mã xác thực | attempts | attempts | PositiveSmallIntegerField | smallint | — | — | Không | Không | Không | 0 | CK |
| Ngày sử dụng — Ngày sử dụng của mã xác thực | used_at | used_at | DateTimeField | timestamptz | — | — | Có | Có | Không | — | — |

**Unique:** Chỉ PK.
**Check:** purpose ∈ REGISTER,PASSWORD_RESET,LOGIN_2FA,CHANGE_PASSWORD; attempts 0..5.
**Index bổ sung:** user_id,purpose,created_at.

##### ENT03 — Trường học (`catalogs_school`)
Model `catalogs.School` · Module: 090.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Tên — Tên của trường học | name | name | CharField | varchar(200) | 200 | — | Không | Không | Có | — | UQ, SV nonblank |
| Địa chỉ — Địa chỉ của trường học | address | address | TextField | text | — | — | Không | Có | Không | — | — |

**Unique:** name.
**Check:** Không có CHECK nghiệp vụ bổ sung ngoài miền kiểu dữ liệu.
**Index bổ sung:** Không; dùng PK/FK/UQ.

##### ENT04 — Ngành học (`catalogs_major`)
Model `catalogs.Major` · Module: 090.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Trường — FK → School.id | school | school_id | ForeignKey | bigint | — | R04 → School.id / PROTECT | Không | Không | Không | — | FK, UQ ghép/đk |
| Tên — Tên của ngành học | name | name | CharField | varchar(200) | 200 | — | Không | Không | Không | — | UQ ghép/đk, SV nonblank |

**Unique:** school_id,name.
**Check:** Không có CHECK nghiệp vụ bổ sung ngoài miền kiểu dữ liệu.
**Index bổ sung:** Không; dùng PK/FK/UQ.

##### ENT05 — Vị trí học việc (`catalogs_position`)
Model `catalogs.Position` · Module: 088.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Tên — Tên của vị trí học việc | name | name | CharField | varchar(200) | 200 | — | Không | Không | Không | — | UQ ghép/đk, SV nonblank |
| Lĩnh vực — Lĩnh vực của vị trí học việc | field | field | CharField | varchar(120) | 120 | — | Không | Không | Không | — | UQ ghép/đk, SV nonblank |

**Unique:** field,name.
**Check:** Không có CHECK nghiệp vụ bổ sung ngoài miền kiểu dữ liệu.
**Index bổ sung:** Không; dùng PK/FK/UQ.

##### ENT06 — Kỹ năng (`catalogs_skill`)
Model `catalogs.Skill` · Module: 089.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Tên — Tên của kỹ năng | name | name | CharField | varchar(200) | 200 | — | Không | Không | Không | — | UQ ghép/đk, SV nonblank |
| Nhóm — Nhóm của kỹ năng | category | category | CharField | varchar(120) | 120 | — | Không | Không | Không | — | UQ ghép/đk, SV nonblank |

**Unique:** category,name.
**Check:** Không có CHECK nghiệp vụ bổ sung ngoài miền kiểu dữ liệu.
**Index bổ sung:** Không; dùng PK/FK/UQ.

##### ENT07 — Hồ sơ sinh viên (`students_studentprofile`)
Model `students.StudentProfile` · Module: 004–005.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Người dùng — FK → User.id | user | user_id | OneToOneField | bigint | — | R01 → User.id / PROTECT | Không | Không | Có | — | FK, UQ |
| Họ tên — Họ tên của hồ sơ sinh viên | full_name | full_name | CharField | varchar(150) | 150 | — | Không | Không | Không | — | SV nonblank |
| Ngành — FK → Major.id | major | major_id | ForeignKey | bigint | — | R05 → Major.id / PROTECT | Có | Có | Không | — | FK |
| Năm học — Năm học của hồ sơ sinh viên | year | year | PositiveSmallIntegerField | smallint | — | — | Có | Có | Không | — | CK |
| Ảnh đại diện — Ảnh đại diện của hồ sơ sinh viên | avatar | avatar | ImageField | varchar(255) | 255 | — | Có | Có | Không | — | — |
| Giới thiệu — Giới thiệu của hồ sơ sinh viên | bio | bio | TextField | text | — | — | Không | Có | Không | — | — |

**Unique:** user_id.
**Check:** year > 0 nếu có.
**Index bổ sung:** Không; dùng PK/FK/UQ.

##### ENT08 — CV (`students_studentcv`)
Model `students.StudentCV` · Module: 060, hồ sơ mục 1.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Sinh viên — FK → StudentProfile.id | student | student_id | ForeignKey | bigint | — | R06 → StudentProfile.id / CASCADE | Không | Không | Không | — | FK, UQ ghép/đk |
| Tiêu đề — Tiêu đề của cv | title | title | CharField | varchar(200) | 200 | — | Không | Không | Không | — | SV nonblank |
| Tệp — Tệp của cv | file | file | FileField | varchar(255) | 255 | — | Không | Không | Không | — | SV nonblank |
| CV hiện hành — CV hiện hành của cv | is_current | is_current | BooleanField | boolean | — | — | Không | Không | Không | False | — |

**Unique:** student_id WHERE is_current = true.
**Check:** Không có CHECK nghiệp vụ bổ sung ngoài miền kiểu dữ liệu.
**Index bổ sung:** Không; dùng PK/FK/UQ.

##### ENT09 — Chứng chỉ (`students_certificate`)
Model `students.Certificate` · Module: 007–009,076.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | IX |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Sinh viên — FK → StudentProfile.id | student | student_id | ForeignKey | bigint | — | R07 → StudentProfile.id / PROTECT | Không | Không | Không | — | FK, IX |
| Tên — Tên của chứng chỉ | name | name | CharField | varchar(200) | 200 | — | Không | Không | Không | — | SV nonblank |
| Đơn vị cấp — Đơn vị cấp của chứng chỉ | issuer | issuer | CharField | varchar(200) | 200 | — | Không | Không | Không | — | SV nonblank |
| Ngày cấp — Ngày cấp của chứng chỉ | issue_date | issue_date | DateField | date | — | — | Có | Có | Không | — | — |
| Số hiệu — Số hiệu của chứng chỉ | serial | serial | CharField | varchar(100) | 100 | — | Không | Có | Không | — | — |
| Minh chứng — Minh chứng của chứng chỉ | evidence | evidence | FileField | varchar(255) | 255 | — | Có | Có | Không | — | — |
| Trạng thái — Trạng thái của chứng chỉ | status | status | CharField | varchar(20) | 20 | — | Không | Không | Không | PENDING | IX, CK |
| Người duyệt — FK → User.id | reviewed_by | reviewed_by_id | ForeignKey | bigint | — | R08 → User.id / PROTECT | Có | Có | Không | — | FK |
| Ngày duyệt — Ngày duyệt của chứng chỉ | reviewed_at | reviewed_at | DateTimeField | timestamptz | — | — | Có | Có | Không | — | — |
| Ghi chú duyệt — Ghi chú duyệt của chứng chỉ | review_note | review_note | TextField | text | — | — | Không | Có | Không | — | — |

**Unique:** Chỉ PK.
**Check:** status ∈ PENDING,VERIFIED,REJECTED.
**Index bổ sung:** status,created_at; student_id,status.

##### ENT10 — Kỹ năng sinh viên (`students_studentskill`)
Model `students.StudentSkill` · Module: 010–011.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Sinh viên — FK → StudentProfile.id | student | student_id | ForeignKey | bigint | — | R09 → StudentProfile.id / CASCADE | Không | Không | Không | — | FK, UQ ghép/đk |
| Kỹ năng — FK → Skill.id | skill | skill_id | ForeignKey | bigint | — | R10 → Skill.id / PROTECT | Không | Không | Không | — | FK, UQ ghép/đk |
| Mức độ — Mức độ của kỹ năng sinh viên | level | level | PositiveSmallIntegerField | smallint | — | — | Không | Không | Không | — | CK |
| Minh chứng — Minh chứng của kỹ năng sinh viên | evidence | evidence | FileField | varchar(255) | 255 | — | Có | Có | Không | — | — |

**Unique:** student_id,skill_id.
**Check:** level 1..5.
**Index bổ sung:** Không; dùng PK/FK/UQ.

##### ENT11 — Nguyện vọng (`students_preference`)
Model `students.Preference` · Module: 012–014.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK, CK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Sinh viên — FK → StudentProfile.id | student | student_id | ForeignKey | bigint | — | R11 → StudentProfile.id / CASCADE | Không | Không | Không | — | FK |
| Vị trí — FK → Position.id | position | position_id | ForeignKey | bigint | — | R12 → Position.id / PROTECT | Có | Có | Không | — | FK, CK |
| Hình thức — Hình thức của nguyện vọng | mode | mode | CharField | varchar(20) | 20 | — | Có | Có | Không | — | CK |
| Địa điểm — Địa điểm của nguyện vọng | location | location | TextField | text | — | — | Không | Có | Không | — | CK |

**Unique:** Chỉ PK.
**Check:** position_id có giá trị hoặc mode có giá trị hoặc location khác rỗng; mode ∈ ONSITE,REMOTE,HYBRID nếu có.
**Index bổ sung:** Không; dùng PK/FK/UQ.

##### ENT12 — Hồ sơ doanh nghiệp (`companies_companyprofile`)
Model `companies.CompanyProfile` · Module: 015–018,059,078.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | IX |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Người dùng — FK → User.id | user | user_id | OneToOneField | bigint | — | R02 → User.id / PROTECT | Không | Không | Có | — | FK, UQ |
| Tên — Tên của hồ sơ doanh nghiệp | name | name | CharField | varchar(200) | 200 | — | Không | Không | Không | — | SV nonblank |
| Mã số thuế — Mã số thuế của hồ sơ doanh nghiệp | tax_code | tax_code | CharField | varchar(20) | 20 | — | Không | Không | Có | — | UQ, SV nonblank |
| Mô tả — Mô tả của hồ sơ doanh nghiệp | description | description | TextField | text | — | — | Không | Có | Không | — | — |
| Lĩnh vực — Lĩnh vực của hồ sơ doanh nghiệp | field | field | CharField | varchar(120) | 120 | — | Không | Không | Không | — | SV nonblank |
| Địa chỉ — Địa chỉ của hồ sơ doanh nghiệp | address | address | TextField | text | — | — | Không | Không | Không | — | SV nonblank |
| Logo — Logo của hồ sơ doanh nghiệp | logo | logo | ImageField | varchar(255) | 255 | — | Có | Có | Không | — | — |
| Người liên hệ — Người liên hệ của hồ sơ doanh nghiệp | contact_name | contact_name | CharField | varchar(150) | 150 | — | Không | Không | Không | — | SV nonblank |
| Chức danh liên hệ — Chức danh liên hệ của hồ sơ doanh nghiệp | contact_title | contact_title | CharField | varchar(120) | 120 | — | Không | Có | Không | — | — |
| Email liên hệ — Email liên hệ của hồ sơ doanh nghiệp | contact_email | contact_email | EmailField | varchar(254) | 254 | — | Không | Không | Không | — | SV nonblank |
| Điện thoại liên hệ — Điện thoại liên hệ của hồ sơ doanh nghiệp | contact_phone | contact_phone | CharField | varchar(20) | 20 | — | Không | Có | Không | — | — |
| Trạng thái — Trạng thái của hồ sơ doanh nghiệp | status | status | CharField | varchar(20) | 20 | — | Không | Không | Không | PENDING | IX, CK |

**Unique:** user_id; tax_code.
**Check:** status ∈ PENDING,VERIFIED,REJECTED.
**Index bổ sung:** status,created_at.

##### ENT13 — Hồ sơ pháp lý (`companies_legaldocument`)
Model `companies.LegalDocument` · Module: 016,078.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | IX |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Doanh nghiệp — FK → CompanyProfile.id | company | company_id | ForeignKey | bigint | — | R13 → CompanyProfile.id / PROTECT | Không | Không | Không | — | FK, IX |
| Số giấy phép — Số giấy phép của hồ sơ pháp lý | license_no | license_no | CharField | varchar(100) | 100 | — | Không | Không | Không | — | SV nonblank |
| Ngày cấp — Ngày cấp của hồ sơ pháp lý | issue_date | issue_date | DateField | date | — | — | Có | Có | Không | — | — |
| Tệp — Tệp của hồ sơ pháp lý | file | file | FileField | varchar(255) | 255 | — | Không | Không | Không | — | SV nonblank |
| Trạng thái — Trạng thái của hồ sơ pháp lý | status | status | CharField | varchar(20) | 20 | — | Không | Không | Không | PENDING | IX, CK |
| Người duyệt — FK → User.id | reviewed_by | reviewed_by_id | ForeignKey | bigint | — | R14 → User.id / PROTECT | Có | Có | Không | — | FK |
| Ngày duyệt — Ngày duyệt của hồ sơ pháp lý | reviewed_at | reviewed_at | DateTimeField | timestamptz | — | — | Có | Có | Không | — | — |
| Ghi chú duyệt — Ghi chú duyệt của hồ sơ pháp lý | review_note | review_note | TextField | text | — | — | Không | Có | Không | — | — |

**Unique:** Chỉ PK.
**Check:** status ∈ PENDING,VERIFIED,REJECTED.
**Index bổ sung:** company_id,created_at; status,created_at.

##### ENT14 — Cơ hội học việc (`opportunities_opportunity`)
Model `opportunities.Opportunity` · Module: 020–030,058,083–085.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Doanh nghiệp — FK → CompanyProfile.id | company | company_id | ForeignKey | bigint | — | R15 → CompanyProfile.id / PROTECT | Không | Không | Không | — | FK, IX |
| Vị trí — FK → Position.id | position | position_id | ForeignKey | bigint | — | R16 → Position.id / PROTECT | Không | Không | Không | — | FK, IX |
| Tiêu đề — Tiêu đề của cơ hội học việc | title | title | CharField | varchar(200) | 200 | — | Không | Không | Không | — | SV nonblank |
| Mô tả — Mô tả của cơ hội học việc | description | description | TextField | text | — | — | Không | Có | Không | — | CK |
| Địa điểm — Địa điểm của cơ hội học việc | location | location | TextField | text | — | — | Không | Có | Không | — | CK |
| Hình thức — Hình thức của cơ hội học việc | mode | mode | CharField | varchar(20) | 20 | — | Có | Có | Không | — | CK |
| Số chỗ — Số chỗ của cơ hội học việc | slots | slots | PositiveIntegerField | integer | — | — | Có | Có | Không | — | CK |
| Ngày bắt đầu — Ngày bắt đầu của cơ hội học việc | start_date | start_date | DateField | date | — | — | Có | Có | Không | — | CK |
| Ngày kết thúc — Ngày kết thúc của cơ hội học việc | end_date | end_date | DateField | date | — | — | Có | Có | Không | — | CK |
| Giờ mỗi tuần — Giờ mỗi tuần của cơ hội học việc | hours_per_week | hours_per_week | PositiveSmallIntegerField | smallint | — | — | Có | Có | Không | — | CK |
| Hạn nộp — Hạn nộp của cơ hội học việc | deadline | deadline | DateField | date | — | — | Có | Có | Không | — | IX, CK |
| Quyền lợi — Quyền lợi của cơ hội học việc | benefits | benefits | TextField | text | — | — | Không | Có | Không | — | — |
| Điều kiện — Điều kiện của cơ hội học việc | conditions | conditions | TextField | text | — | — | Không | Có | Không | — | — |
| Trợ cấp — Trợ cấp của cơ hội học việc | allowance | allowance | DecimalField | numeric(12,2) | 12,2 | — | Có | Có | Không | — | CK |
| Trạng thái — Trạng thái của cơ hội học việc | status | status | CharField | varchar(20) | 20 | — | Không | Không | Không | DRAFT | IX, CK |
| Ngày đăng — Ngày đăng của cơ hội học việc | published_at | published_at | DateTimeField | timestamptz | — | — | Có | Có | Không | — | IX |

**Unique:** Chỉ PK.
**Check:** status ∈ DRAFT,PENDING,PUBLISHED,REJECTED,PAUSED,CLOSED,EXPIRED,REMOVED; slots > 0 nếu có; hours_per_week 1..168 nếu có; allowance >= 0 nếu có; end_date >= start_date nếu cả hai có; mode ∈ ONSITE,REMOTE,HYBRID nếu có; ngoài DRAFT cần description, location khác rỗng và mode, slots, hours_per_week, deadline khác NULL (xem PD03).
**Index bổ sung:** status,deadline; company_id,status; status,published_at; position_id,status.

##### ENT15 — Yêu cầu kỹ năng (`opportunities_opportunityrequirement`)
Model `opportunities.OpportunityRequirement` · Module: 026.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Tin học việc — FK → Opportunity.id | opportunity | opportunity_id | ForeignKey | bigint | — | R17 → Opportunity.id / CASCADE | Không | Không | Không | — | FK, UQ ghép/đk |
| Kỹ năng — FK → Skill.id | skill | skill_id | ForeignKey | bigint | — | R18 → Skill.id / PROTECT | Không | Không | Không | — | FK, UQ ghép/đk |
| Mức tối thiểu — Mức tối thiểu của yêu cầu kỹ năng | min_level | min_level | PositiveSmallIntegerField | smallint | — | — | Không | Không | Không | — | CK |
| Bắt buộc — Bắt buộc của yêu cầu kỹ năng | required | required | BooleanField | boolean | — | — | Không | Không | Không | True | — |

**Unique:** opportunity_id,skill_id.
**Check:** min_level 1..5.
**Index bổ sung:** Không; dùng PK/FK/UQ.

##### ENT16 — Yêu thích (`search_favorite`)
Model `search.Favorite` · Module: 048.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Sinh viên — FK → StudentProfile.id | student | student_id | ForeignKey | bigint | — | R19 → StudentProfile.id / CASCADE | Không | Không | Không | — | FK, UQ ghép/đk |
| Tin học việc — FK → Opportunity.id | opportunity | opportunity_id | ForeignKey | bigint | — | R20 → Opportunity.id / CASCADE | Không | Không | Không | — | FK, UQ ghép/đk |

**Unique:** student_id,opportunity_id.
**Check:** Không có CHECK nghiệp vụ bổ sung ngoài miền kiểu dữ liệu.
**Index bổ sung:** Không; dùng PK/FK/UQ.

##### ENT17 — Lịch học (`schedules_studentschedule`)
Model `schedules.StudentSchedule` · Module: 032–035.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK, CK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Sinh viên — FK → StudentProfile.id | student | student_id | ForeignKey | bigint | — | R21 → StudentProfile.id / CASCADE | Không | Không | Không | — | FK, UQ ghép/đk, IX |
| Môn học — Môn học của lịch học | subject | subject | CharField | varchar(150) | 150 | — | Không | Có | Không | — | — |
| Thứ trong tuần — Thứ trong tuần của lịch học | weekday | weekday | PositiveSmallIntegerField | smallint | — | — | Không | Không | Không | — | UQ ghép/đk, IX, CK |
| Giờ bắt đầu — Giờ bắt đầu của lịch học | start_time | start_time | PositiveSmallIntegerField | smallint | — | — | Không | Không | Không | — | UQ ghép/đk, CK |
| Giờ kết thúc — Giờ kết thúc của lịch học | end_time | end_time | PositiveSmallIntegerField | smallint | — | — | Không | Không | Không | — | UQ ghép/đk, CK |
| Hiệu lực từ — Hiệu lực từ của lịch học | valid_from | valid_from | DateField | date | — | — | Không | Không | Không | — | UQ ghép/đk, CK |
| Hiệu lực đến — Hiệu lực đến của lịch học | valid_to | valid_to | DateField | date | — | — | Không | Không | Không | — | UQ ghép/đk, CK |

**Unique:** student_id,weekday,start_time,end_time,valid_from,valid_to.
**Check:** weekday 0..6; 0 <= start_time < end_time <= 1440; valid_from <= valid_to.
**Index bổ sung:** student_id,weekday.

##### ENT18 — Khung giờ bận/rảnh (`schedules_availability`)
Model `schedules.Availability` · Module: 036–037.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK, CK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Sinh viên — FK → StudentProfile.id | student | student_id | ForeignKey | bigint | — | R22 → StudentProfile.id / CASCADE | Không | Không | Không | — | FK, UQ ghép/đk, IX |
| Loại — Loại của khung giờ bận/rảnh | kind | kind | CharField | varchar(20) | 20 | — | Không | Không | Không | — | UQ ghép/đk, CK |
| Thứ trong tuần — Thứ trong tuần của khung giờ bận/rảnh | weekday | weekday | PositiveSmallIntegerField | smallint | — | — | Không | Không | Không | — | UQ ghép/đk, IX, CK |
| Giờ bắt đầu — Giờ bắt đầu của khung giờ bận/rảnh | start_time | start_time | PositiveSmallIntegerField | smallint | — | — | Không | Không | Không | — | UQ ghép/đk, CK |
| Giờ kết thúc — Giờ kết thúc của khung giờ bận/rảnh | end_time | end_time | PositiveSmallIntegerField | smallint | — | — | Không | Không | Không | — | UQ ghép/đk, CK |
| Hiệu lực từ — Hiệu lực từ của khung giờ bận/rảnh | valid_from | valid_from | DateField | date | — | — | Không | Không | Không | — | UQ ghép/đk, CK |
| Hiệu lực đến — Hiệu lực đến của khung giờ bận/rảnh | valid_to | valid_to | DateField | date | — | — | Không | Không | Không | — | UQ ghép/đk, CK |

**Unique:** student_id,kind,weekday,start_time,end_time,valid_from,valid_to.
**Check:** weekday 0..6; 0 <= start_time < end_time <= 1440; valid_from <= valid_to; kind ∈ BUSY,FREE.
**Index bổ sung:** student_id,weekday.

##### ENT19 — Giới hạn thời gian (`schedules_studentworkpreference`)
Model `schedules.StudentWorkPreference` · Module: 038–039.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Sinh viên — FK → StudentProfile.id | student | student_id | OneToOneField | bigint | — | R23 → StudentProfile.id / CASCADE | Không | Không | Có | — | FK, UQ |
| Giờ tối đa mỗi tuần — Giờ tối đa mỗi tuần của giới hạn thời gian | max_hours_per_week | max_hours_per_week | PositiveSmallIntegerField | smallint | — | — | Không | Không | Không | — | CK |
| Rảnh từ — Rảnh từ của giới hạn thời gian | available_from | available_from | DateField | date | — | — | Không | Không | Không | — | CK |
| Rảnh đến — Rảnh đến của giới hạn thời gian | available_to | available_to | DateField | date | — | — | Không | Không | Không | — | CK |

**Unique:** student_id.
**Check:** max_hours_per_week 1..168; available_from <= available_to.
**Index bổ sung:** Không; dùng PK/FK/UQ.

##### ENT20 — Ca học việc (`schedules_workschedule`)
Model `schedules.WorkSchedule` · Module: 041–042.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK, CK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Tin học việc — FK → Opportunity.id | opportunity | opportunity_id | ForeignKey | bigint | — | R24 → Opportunity.id / CASCADE | Không | Không | Không | — | FK, UQ ghép/đk, IX |
| Thứ trong tuần — Thứ trong tuần của ca học việc | weekday | weekday | PositiveSmallIntegerField | smallint | — | — | Không | Không | Không | — | UQ ghép/đk, IX, CK |
| Giờ bắt đầu — Giờ bắt đầu của ca học việc | start_time | start_time | PositiveSmallIntegerField | smallint | — | — | Không | Không | Không | — | UQ ghép/đk, CK |
| Giờ kết thúc — Giờ kết thúc của ca học việc | end_time | end_time | PositiveSmallIntegerField | smallint | — | — | Không | Không | Không | — | UQ ghép/đk, CK |
| Hiệu lực từ — Hiệu lực từ của ca học việc | valid_from | valid_from | DateField | date | — | — | Không | Không | Không | — | UQ ghép/đk, CK |
| Hiệu lực đến — Hiệu lực đến của ca học việc | valid_to | valid_to | DateField | date | — | — | Không | Không | Không | — | UQ ghép/đk, CK |
| Ca bắt buộc — Ca bắt buộc của ca học việc | mandatory | mandatory | BooleanField | boolean | — | — | Không | Không | Không | True | — |

**Unique:** opportunity_id,weekday,start_time,end_time,valid_from,valid_to.
**Check:** weekday 0..6; 0 <= start_time < end_time <= 1440; valid_from <= valid_to.
**Index bổ sung:** opportunity_id,weekday.

##### ENT21 — Phản hồi đề xuất (`matching_recommendationfeedback`)
Model `matching.RecommendationFeedback` · Module: 054.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Sinh viên — FK → StudentProfile.id | student | student_id | ForeignKey | bigint | — | R25 → StudentProfile.id / CASCADE | Không | Không | Không | — | FK, UQ ghép/đk |
| Tin học việc — FK → Opportunity.id | opportunity | opportunity_id | ForeignKey | bigint | — | R26 → Opportunity.id / CASCADE | Không | Không | Không | — | FK, UQ ghép/đk |
| Hành động — Hành động của phản hồi đề xuất | action | action | CharField | varchar(20) | 20 | — | Không | Không | Không | — | CK |

**Unique:** student_id,opportunity_id.
**Check:** action ∈ INTERESTED,SKIPPED.
**Index bổ sung:** Không; dùng PK/FK/UQ.

##### ENT22 — Đơn ứng tuyển (`applications_application`)
Model `applications.Application` · Module: 060–062,068–070.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Sinh viên — FK → StudentProfile.id | student | student_id | ForeignKey | bigint | — | R27 → StudentProfile.id / PROTECT | Không | Không | Không | — | FK, UQ ghép/đk, IX |
| Tin học việc — FK → Opportunity.id | opportunity | opportunity_id | ForeignKey | bigint | — | R28 → Opportunity.id / PROTECT | Không | Không | Không | — | FK, UQ ghép/đk, IX |
| Bản CV đã nộp — Bản CV đã nộp của đơn ứng tuyển | cv_file_snapshot | cv_file_snapshot | FileField | varchar(255) | 255 | — | Có | Có | Không | — | — |
| Thư giới thiệu — Thư giới thiệu của đơn ứng tuyển | cover_note | cover_note | TextField | text | — | — | Không | Có | Không | — | — |
| Trạng thái — Trạng thái của đơn ứng tuyển | status | status | CharField | varchar(20) | 20 | — | Không | Không | Không | SUBMITTED | IX, CK |
| Ngày nộp — Ngày nộp của đơn ứng tuyển | submitted_at | submitted_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | IX |

**Unique:** student_id,opportunity_id.
**Check:** status ∈ SUBMITTED,REVIEWING,INTERVIEW,OFFERED,REJECTED,ACCEPTED,WITHDRAWN,IN_PROGRESS,COMPLETED,CANCELLED.
**Index bổ sung:** opportunity_id,status; student_id,status; status,submitted_at.

##### ENT23 — Lịch sử ứng tuyển (`applications_applicationhistory`)
Model `applications.ApplicationHistory` · Module: 062,070.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | IX |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Đơn ứng tuyển — FK → Application.id | application | application_id | ForeignKey | bigint | — | R29 → Application.id / PROTECT | Không | Không | Không | — | FK, IX |
| Trạng thái trước — Trạng thái trước của lịch sử ứng tuyển | from_status | from_status | CharField | varchar(20) | 20 | — | Có | Có | Không | — | CK |
| Trạng thái sau — Trạng thái sau của lịch sử ứng tuyển | to_status | to_status | CharField | varchar(20) | 20 | — | Không | Không | Không | — | CK |
| Người thao tác — FK → User.id | actor | actor_id | ForeignKey | bigint | — | R30 → User.id / PROTECT | Không | Không | Không | — | FK |
| Lý do — Lý do của lịch sử ứng tuyển | reason | reason | TextField | text | — | — | Không | Có | Không | — | — |

**Unique:** Chỉ PK.
**Check:** from_status NULL hoặc thuộc miền Application.status; to_status thuộc miền đó.
**Index bổ sung:** application_id,created_at.

##### ENT24 — Tin nhắn (`messaging_message`)
Model `messaging.Message` · Module: 064,071.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK, CK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | IX |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Đơn ứng tuyển — FK → Application.id | application | application_id | ForeignKey | bigint | — | R31 → Application.id / PROTECT | Không | Không | Không | — | FK, IX |
| Người gửi — FK → User.id | sender | sender_id | ForeignKey | bigint | — | R32 → User.id / PROTECT | Không | Không | Không | — | FK, CK |
| Người nhận — FK → User.id | recipient | recipient_id | ForeignKey | bigint | — | R33 → User.id / PROTECT | Không | Không | Không | — | FK, IX, CK |
| Nội dung — Nội dung của tin nhắn | body | body | TextField | text | — | — | Không | Không | Không | — | SV nonblank |
| Ngày đọc — Ngày đọc của tin nhắn | read_at | read_at | DateTimeField | timestamptz | — | — | Có | Có | Không | — | IX |

**Unique:** Chỉ PK.
**Check:** sender_id != recipient_id.
**Index bổ sung:** application_id,created_at; recipient_id,read_at.

##### ENT25 — Phỏng vấn (`interviews_interview`)
Model `interviews.Interview` · Module: 065,072.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Đơn ứng tuyển — FK → Application.id | application | application_id | ForeignKey | bigint | — | R34 → Application.id / PROTECT | Không | Không | Không | — | FK, IX |
| Bắt đầu — Bắt đầu của phỏng vấn | starts_at | starts_at | DateTimeField | timestamptz | — | — | Không | Không | Không | — | IX, CK |
| Kết thúc — Kết thúc của phỏng vấn | ends_at | ends_at | DateTimeField | timestamptz | — | — | Không | Không | Không | — | CK |
| Hình thức — Hình thức của phỏng vấn | mode | mode | CharField | varchar(20) | 20 | — | Không | Không | Không | — | CK |
| Địa điểm hoặc liên kết — Địa điểm hoặc liên kết của phỏng vấn | location_or_link | location_or_link | TextField | text | — | — | Không | Không | Không | — | SV nonblank |
| Trạng thái — Trạng thái của phỏng vấn | status | status | CharField | varchar(20) | 20 | — | Không | Không | Không | PENDING | IX, CK |

**Unique:** Chỉ PK.
**Check:** starts_at < ends_at; mode ∈ ONLINE,OFFLINE (PD02); status ∈ PENDING,CONFIRMED,DECLINED,CANCELLED,COMPLETED.
**Index bổ sung:** application_id,starts_at; status,starts_at.

##### ENT26 — Tiến độ (`progress_progress`)
Model `progress.Progress` · Module: 066.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | — |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Đơn ứng tuyển — FK → Application.id | application | application_id | ForeignKey | bigint | — | R35 → Application.id / PROTECT | Không | Không | Không | — | FK, IX |
| Ngày báo cáo — Ngày báo cáo của tiến độ | report_date | report_date | DateField | date | — | — | Không | Không | Không | — | IX |
| Nội dung tiến độ — Nội dung tiến độ của tiến độ | content | content | TextField | text | — | — | Không | Không | Không | — | SV nonblank |
| Phần trăm tiến độ — Phần trăm tiến độ của tiến độ | progress_percent | progress_percent | PositiveSmallIntegerField | smallint | — | — | Không | Không | Không | — | CK |

**Unique:** Chỉ PK.
**Check:** progress_percent 0..100.
**Index bổ sung:** application_id,report_date.

##### ENT27 — Đánh giá (`progress_evaluation`)
Model `progress.Evaluation` · Module: 067,073–074.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | IX |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Đơn ứng tuyển — FK → Application.id | application | application_id | ForeignKey | bigint | — | R36 → Application.id / PROTECT | Không | Không | Không | — | FK, UQ ghép/đk, IX |
| Bản ghi tiến độ — FK → Progress.id | progress | progress_id | ForeignKey | bigint | — | R37 → Progress.id / PROTECT | Có | Có | Không | — | FK |
| Người đánh giá — FK → User.id | reviewer | reviewer_id | ForeignKey | bigint | — | R38 → User.id / PROTECT | Không | Không | Không | — | FK |
| Nhận xét — Nhận xét của đánh giá | comment | comment | TextField | text | — | — | Không | Không | Không | — | SV nonblank |
| Điểm — Điểm của đánh giá | score | score | DecimalField | numeric(5,2) | 5,2 | — | Có | Có | Không | — | CK |
| Đánh giá cuối — Đánh giá cuối của đánh giá | is_final | is_final | BooleanField | boolean | — | — | Không | Không | Không | False | — |

**Unique:** application_id WHERE is_final = true.
**Check:** score 0..100 nếu có.
**Index bổ sung:** application_id,created_at.

##### ENT28 — Thông báo (`notifications_notification`)
Model `notifications.Notification` · Module: 063.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | IX |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Người nhận — FK → User.id | recipient | recipient_id | ForeignKey | bigint | — | R39 → User.id / PROTECT | Không | Không | Không | — | FK, IX |
| Loại thông báo — Loại thông báo của thông báo | type | type | CharField | varchar(60) | 60 | — | Không | Không | Không | — | SV nonblank |
| Tiêu đề — Tiêu đề của thông báo | title | title | CharField | varchar(200) | 200 | — | Không | Không | Không | — | SV nonblank |
| Nội dung — Nội dung của thông báo | body | body | TextField | text | — | — | Không | Không | Không | — | SV nonblank |
| Liên kết đích — Liên kết đích của thông báo | target_url | target_url | CharField | varchar(500) | 500 | — | Không | Có | Không | — | — |
| Ngày đọc — Ngày đọc của thông báo | read_at | read_at | DateTimeField | timestamptz | — | — | Có | Có | Không | — | IX |

**Unique:** Chỉ PK.
**Check:** Không có CHECK nghiệp vụ bổ sung ngoài miền kiểu dữ liệu.
**Index bổ sung:** recipient_id,read_at; recipient_id,created_at.

##### ENT29 — Báo cáo (`moderation_report`)
Model `moderation.Report` · Module: 077,080,086–087.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK, CK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | IX |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Người báo cáo — FK → User.id | reporter | reporter_id | ForeignKey | bigint | — | R40 → User.id / PROTECT | Không | Không | Không | — | FK, IX |
| Người bị báo cáo — FK → User.id | target_user | target_user_id | ForeignKey | bigint | — | R41 → User.id / PROTECT | Có | Có | Không | — | FK, CK |
| Tin bị báo cáo — FK → Opportunity.id | target_opportunity | target_opportunity_id | ForeignKey | bigint | — | R42 → Opportunity.id / PROTECT | Có | Có | Không | — | FK, CK |
| Tiêu đề — Tiêu đề của báo cáo | title | title | CharField | varchar(150) | 150 | — | Không | Không | Không | — | SV nonblank |
| Lý do — Lý do của báo cáo | reason | reason | TextField | text | — | — | Không | Không | Không | — | SV nonblank |
| Minh chứng — Minh chứng của báo cáo | evidence | evidence | FileField | varchar(100) | 100 | — | Có | Có | Không | — | — |
| Trạng thái — Trạng thái của báo cáo | status | status | CharField | varchar(20) | 20 | — | Không | Không | Không | OPEN | IX, CK |
| Người xử lý — FK → User.id | assigned_to | assigned_to_id | ForeignKey | bigint | — | R43 → User.id / SET_NULL | Có | Có | Không | — | FK |
| Kết luận — Kết luận của báo cáo | resolution | resolution | TextField | text | — | — | Không | Có | Không | — | — |
| Ngày giải quyết — Ngày giải quyết của báo cáo | resolved_at | resolved_at | DateTimeField | timestamptz | — | — | Có | Có | Không | — | — |

**Unique:** Chỉ PK.
**Check:** chính xác một target_user_id hoặc target_opportunity_id khác NULL; status ∈ OPEN,IN_REVIEW,RESOLVED,REJECTED.
**Index bổ sung:** status,created_at; reporter_id,created_at.

##### ENT30 — Nhật ký quản trị (`moderation_auditlog`)
Model `moderation.AuditLog` · Module: 075–087.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | IX |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Người thao tác — FK → User.id | actor | actor_id | ForeignKey | bigint | — | R44 → User.id / SET_NULL | Có | Có | Không | — | FK, IX |
| Hành động — Hành động của nhật ký quản trị | action | action | CharField | varchar(60) | 60 | — | Không | Không | Không | — | SV nonblank |
| Loại đối tượng — Loại đối tượng của nhật ký quản trị | target_type | target_type | CharField | varchar(60) | 60 | — | Không | Có | Không | — | IX |
| Mã đối tượng — Tham chiếu đa hình, không phải FK | target_id | target_id | BigIntegerField | bigint | — | — | Có | Có | Không | — | IX |
| Lý do — Lý do của nhật ký quản trị | reason | reason | TextField | text | — | — | Không | Có | Không | — | — |
| Dữ liệu sự kiện — Dữ liệu sự kiện của nhật ký quản trị | metadata | metadata | JSONField | jsonb | — | — | Không | Có | Không | dict | — |

**Unique:** Chỉ PK.
**Check:** Không có CHECK nghiệp vụ bổ sung ngoài miền kiểu dữ liệu.
**Index bổ sung:** target_type,target_id,created_at; actor_id,created_at.

##### ENT31 — Lịch sử kiểm duyệt (`moderation_moderationrecord`)
Model `moderation.ModerationRecord` · Module: 031,083–086,092–093.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | IX |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Tin học việc — FK → Opportunity.id | opportunity | opportunity_id | ForeignKey | bigint | — | R45 → Opportunity.id / PROTECT | Không | Không | Không | — | FK, IX |
| Loại — Loại của lịch sử kiểm duyệt | kind | kind | CharField | varchar(20) | 20 | — | Không | Không | Không | — | CK |
| Kết quả — Kết quả của lịch sử kiểm duyệt | outcome | outcome | CharField | varchar(20) | 20 | — | Không | Không | Không | — | CK |
| Trạng thái trước — Trạng thái trước của lịch sử kiểm duyệt | from_status | from_status | CharField | varchar(20) | 20 | — | Không | Không | Không | — | CK |
| Trạng thái sau — Trạng thái sau của lịch sử kiểm duyệt | to_status | to_status | CharField | varchar(20) | 20 | — | Không | Không | Không | — | CK |
| Lý do — Lý do của lịch sử kiểm duyệt | reason | reason | TextField | text | — | — | Không | Có | Không | — | — |
| Người thao tác — FK → User.id | actor | actor_id | ForeignKey | bigint | — | R46 → User.id / SET_NULL | Có | Không | Không | — | FK |
| Báo cáo — FK → Report.id | report | report_id | ForeignKey | bigint | — | R47 → Report.id / SET_NULL | Có | Có | Không | — | FK |
| Cờ kiểm duyệt — Cờ kiểm duyệt của lịch sử kiểm duyệt | flags | flags | JSONField | jsonb | — | — | Không | Có | Không | list | — |

**Unique:** Chỉ PK.
**Check:** kind ∈ REVIEW,CONTENT_CHECK,REMOVAL; outcome ∈ APPROVED,REJECTED,CLEAR,WARNED,REMOVED; from_status/to_status thuộc miền Opportunity.status (kiểm tra dữ liệu cũ trước khi thêm).
**Index bổ sung:** opportunity_id,created_at.

##### ENT32 — Phản hồi báo cáo (`moderation_reportreply`)
Model `moderation.ReportReply` · Module: 087.

| Thuộc tính / ý nghĩa | Django field | Cột PostgreSQL | Kiểu Django | Kiểu PostgreSQL | Độ dài | PK/FK | NULL | Blank | UQ đơn | Default ORM | CK/IX |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mã — Định danh kỹ thuật | id | id | BigAutoField | bigint | — | PK | Không | Không | Không | identity | PK |
| Ngày tạo — Thời điểm tạo | created_at | created_at | DateTimeField | timestamptz | — | — | Không | Không | Không | timezone.now | IX |
| Ngày cập nhật — Thời điểm cập nhật | updated_at | updated_at | DateTimeField | timestamptz | — | — | Không | Có | Không | auto_now | — |
| Báo cáo — FK → Report.id | report | report_id | ForeignKey | bigint | — | R48 → Report.id / PROTECT | Không | Không | Không | — | FK, IX |
| Tác giả — FK → User.id | author | author_id | ForeignKey | bigint | — | R49 → User.id / SET_NULL | Có | Không | Không | — | FK |
| Nội dung — Nội dung của phản hồi báo cáo | body | body | TextField | text | — | — | Không | Không | Không | — | SV nonblank |

**Unique:** Chỉ PK.
**Check:** Không có CHECK nghiệp vụ bổ sung ngoài miền kiểu dữ liệu.
**Index bổ sung:** report_id,created_at.

---

<a id="chuong-6"></a>

## Chương 6. Ràng buộc và toàn vẹn dữ liệu

### 3. Ràng buộc duy nhất và phụ thuộc hàm

Mọi id xác định toàn bộ thuộc tính của bản ghi. Các khóa nghiệp vụ bổ sung sau xác định toàn bộ bản ghi trong miền áp dụng; khóa có điều kiện không phải khóa ứng viên toàn bảng.
| Model | Khóa nghiệp vụ / UQ |
|---|---|
| User | email; phone khi có |
| School | name |
| Major | school_id, name |
| Position | field, name |
| Skill | category, name |
| StudentProfile | user_id |
| StudentCV | student_id khi is_current |
| StudentSkill | student_id, skill_id |
| CompanyProfile | user_id; tax_code |
| OpportunityRequirement | opportunity_id, skill_id |
| Favorite | student_id, opportunity_id |
| StudentSchedule | student_id, weekday, start_time, end_time, valid_from, valid_to |
| Availability | student_id, kind, weekday, start_time, end_time, valid_from, valid_to |
| StudentWorkPreference | student_id |
| WorkSchedule | opportunity_id, weekday, start_time, end_time, valid_from, valid_to |
| RecommendationFeedback | student_id, opportunity_id |
| Application | student_id, opportunity_id |
| Evaluation | application_id khi is_final |


### 4. Chuẩn hóa và toàn vẹn

1NF: tách danh sách kỹ năng, lịch, CV và nguyện vọng thành các dòng riêng. JSON metadata/flags là ngoại lệ sự kiện có chủ đích. 2NF: level/evidence phụ thuộc cả student_id và skill_id; không lưu skill_name trong StudentSkill. 3NF: StudentProfile → Major → School, không lưu tên trường lặp. Không tuyên bố 3NF tuyệt đối: Evaluation có application_id suy ra từ progress_id khi có; Message lưu hai bên; trạng thái hiện hành và lịch sử, snapshot CV, trạng thái xác minh và auth flags là dư thừa có kiểm soát. Các bảng không có khóa bổ sung đã xác định chỉ dùng id; không giả định serial, license_no, title hoặc ngày báo cáo duy nhất.
Các quan hệ N:N được giải qua StudentSkill, OpportunityRequirement, Favorite, RecommendationFeedback, Application và Preference. Preference cho phép nhiều dòng cùng vị trí và FK vị trí tùy chọn.

#### Quy tắc nghiệp vụ và thực thi

- User chỉ có profile phù hợp role; admin không có profile sinh viên/doanh nghiệp. Đăng ký và tạo profile cùng giao dịch; school/major dùng danh mục, không lưu trường độc lập khi chưa chọn ngành.
- Kiểm tra miền số, enum, khoảng ngày/giờ, khóa duy nhất, XOR Report ở database; kiểm tra quyền, liên bảng, vòng đời, file và xung đột lịch ở service. Chuỗi bắt buộc không chỉ chứa khoảng trắng.
- OTP một lần, 5 phút, tối đa 5 lần thử; hash và giới hạn tần suất. Email chuẩn hóa; phone duy nhất nếu có.
- Certificate/LegalDocument chỉ duyệt bởi người có quyền; hồ sơ nộp lại về PENDING. CompanyProfile và giấy tờ mới nhất cập nhật cùng giao dịch.
- Tin DRAFT bắt buộc company, position, title; khi gửi duyệt phải đầy đủ mô tả, địa điểm, mode, slots, giờ, deadline, yêu cầu kỹ năng và lịch. Chỉ công khai tin PUBLISHED còn hạn, doanh nghiệp VERIFIED, tài khoản ACTIVE.
- Application không nộp trùng hoặc nộp lại; CV snapshot bất biến; khóa giao dịch nhận chỗ, tính ACCEPTED/IN_PROGRESS/COMPLETED. History và Notification nghiệp vụ cùng giao dịch; gửi ra ngoài sau commit.
- Message chỉ giữa hai bên đơn; sender khác recipient. Evaluation.progress nếu có phải cùng Application; chỉ nhật ký khi IN_PROGRESS; tối đa một đánh giá cuối, bắt buộc trước COMPLETED.
- Report đúng một đối tượng, giới hạn 5/ngày/người theo hợp đồng, không trùng báo cáo đang mở; resolution nội bộ, ReportReply cho người gửi.
- AuditLog, ApplicationHistory, ModerationRecord, ReportReply append-only. Không lưu bí mật trong audit. CV, giấy tờ và minh chứng riêng tư, kiểm tra quyền tải.

#### Chính sách xóa dự kiến

PROTECT dữ liệu lịch sử và danh mục đã dùng; CASCADE dữ liệu phụ chỉ khi cha được xóa hợp lệ; SET_NULL actor audit theo hợp đồng hiện có. User→VerificationToken CASCADE; Report→ReportReply PROTECT; Opportunity→Application/Report/ModerationRecord PROTECT. Không xóa vật lý tài khoản/tin/đơn có lịch sử. Chốt từng FK và xung đột SET_NULL/append-only ở Phase 3.

#### 8.4 Ràng buộc liên bảng, giao dịch và bảo mật

- CHECK chỉ kiểm tra cùng dòng; các quy tắc liên bảng không giả lập bằng CHECK truy vấn bảng khác. Service transaction.atomic và select_for_update: đăng ký khóa User, tạo đúng profile theo role; xác minh giấy tờ khóa CompanyProfile; duyệt tin khóa Opportunity; cập nhật lịch/CV khóa cha; ứng tuyển và chuyển trạng thái khóa Opportunity trước Application, đếm ACCEPTED/IN_PROGRESS/COMPLETED, không vượt slots; mọi đường nhận chỗ dùng cùng thứ tự khóa. Không giảm slots dưới số đã nhận.
- OTP khóa token khi thử, giới hạn 5 lần, không tăng quá 5, kiểm tra hết hạn và used_at; thời hạn 5 phút, không lưu mã rõ. Rate limit theo tài khoản và mục đích.
- ApplicationHistory ghi cùng giao dịch; Notification nghiệp vụ cùng giao dịch nếu service sở hữu; gửi email ngoài DB sau commit. Hợp đồng moderation hiện gửi thông báo sau commit: giữ nguyên cho đến khi owner duyệt thay đổi; cần kiểm thử mất thông báo khi callback lỗi.
- CV snapshot tùy chọn theo baseline; nếu có phải là bản sao hoặc object key bất biến, không ghi đè hoặc xóa khi CV gốc đổi. File storage không rollback cùng DB: staging, cleanup khi thất bại, kiểm tra quyền tải; không phục vụ hồ sơ riêng tư trực tiếp qua MEDIA_URL.
- Message kiểm tra sender/recipient là hai chủ thể của Application; Evaluation.progress phải cùng application; Progress chỉ tạo khi IN_PROGRESS; COMPLETED cần đánh giá cuối. Report giới hạn 5/ngày theo giờ Việt Nam, khóa reporter khi kiểm tra; chống trùng OPEN/IN_REVIEW bằng service khóa reporter (không bổ sung UQ chưa duyệt).
- Append-only ApplicationHistory, AuditLog, ModerationRecord, ReportReply: ORM guard không đủ cho SQL trực tiếp. Đề xuất quyền runtime không UPDATE/DELETE/TRUNCATE trên bảng lịch sử; trigger bảo vệ UPDATE/DELETE, ngoại lệ SET_NULL đúng cột đã duyệt, chỉ cho quy trình bảo trì đặc quyền; không dùng trigger miễn trừ chỉ vì giá trị mới NULL. Django collector cần quy trình đặc quyền nếu xóa actor; ưu tiên không xóa vật lý. Chưa thiết kế SQL trigger hoặc role thực tế; PD04 cần duyệt.
- JSONB metadata object và flags array; default callable dict/list; validate schema ở service, không ghi secret, OTP, password; chưa cần GIN nếu không có truy vấn JSON. Không thêm bảng.
- Chuỗi bắt buộc trim/nonblank ở service và form; CHECK bổ sung nonblank có thể được triển khai sau kiểm tra dữ liệu cũ. Email lowercase, phone VN chuẩn hóa; danh mục và mã thuế chuẩn hóa đầu vào, UQ hiện phân biệt hoa thường trừ email.

#### 8.7 Chiến lược kiểm chứng vật lý

Kiểm tra trên DB thử nghiệm riêng ở Phase được phép: migrate từ rỗng và từ snapshot có migration hiện hữu; kiểm tra 32 bảng nghiệp vụ, 49 FK, 20 UQ nghiệp vụ, NULL/default, CHECK, xóa qua ORM và SQL, race nhận chỗ, CV hiện hành, đánh giá cuối, OTP, report; kiểm tra lịch 23:00–24:00 và 00:00–01:00, Chủ nhật sang thứ Hai, ngày hiệu lực dịch một ngày ở đoạn sau; không tạo đoạn rỗng khi kết thúc đúng 00:00. Kiểm tra truy vấn search/dashboard bằng EXPLAIN ANALYZE trên dữ liệu thử; chỉ thêm pg_trgm/GIN nếu có nhu cầu và được duyệt. Backup/restore và quyền DB trước triển khai. Không có kết quả chạy thực tế ở mức thiết kế.

#### 8.8 Các lựa chọn vật lý cần xác nhận

| Mã | Đề xuất kỹ thuật |
|---|---|
| PD01 | Lưu start_time/end_time bằng phút 0–1440, chuyển đổi tại service/form; tách ca qua nửa đêm và dịch ngày hiệu lực đoạn sau. |
| PD02 | Interview.mode ONLINE/OFFLINE; không dùng enum ONSITE/REMOTE/HYBRID của tin. |
| PD03 | CHECK hoàn thiện tin ngoài DRAFT; tin nháp thiếu dữ liệu không được gửi duyệt; rà soát trường hợp REJECTED/REMOVED cũ trước khi thêm CHECK. |
| PD04 | Bảo vệ append-only bằng quyền và trigger, quy trình bảo trì đặc quyền cho SET_NULL; không xóa vật lý thông thường. |
| PD05 | Chấp nhận kiểu, độ dài, default ORM, NULL/blank và 49 on_delete đề xuất; giữ cấu trúc hiện hữu nếu audit migration phát hiện khác biệt, trình PM trước sửa. |
| PD06 | Chấp nhận index B-tree đề xuất, chưa bật extension tìm kiếm; tối ưu sau đo đạc. |
| PD07 | Chấp nhận DAG và thứ tự triển khai; kiểm tra migration thiếu ở Phase 4, không tự sửa migration đã áp dụng. |

Các quyết định trên chưa được phê duyệt; phần 1–6 vẫn là baseline logic đã nghiệm thu.

---

<a id="chuong-7"></a>

## Chương 7. Hướng dẫn cài đặt và cấu hình PostgreSQL

### 7.1. Môi trường và dependencies

Windows / PowerShell, Python 3.13.17 theo phiên kiểm tra gần nhất, PostgreSQL 18.6. Tại thư mục chứa `manage.py`:

```powershell
py -3.13 -m venv .venv # chỉ khi chưa có môi trường
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Requirements nguồn: asgiref==3.13.0, Django==5.2.20, sqlparse==0.6.1, tzdata==2026.6, psycopg[binary]>=3.2,<4, python-dotenv>=1.0,<2. Không ghi mật khẩu hoặc SECRET_KEY vào tài liệu. Cấu hình `.env` cục bộ theo profile, sử dụng `.env.example` làm mẫu. `postgres_schema_base_settings` nạp cấu hình chung và DJANGO_SECRET_KEY, không yêu cầu mật khẩu Database; backend dummy không phải profile kết nối. Main và Isolated không yêu cầu PHASE6_DB_USER, PHASE6_DB_PASSWORD hoặc DB_PASSWORD. Sandbox/Regression/Bootstrap cũ vẫn yêu cầu hai biến PHASE6; không yêu cầu DB_PASSWORD. Không dùng thông tin xác thực chính để thay thế mật khẩu cách ly.

### 7.2. Profile cấu hình

| Settings (tiền tố config.) | Đích / mục đích |
|---|---|
| settings | SQLite mặc định; hiện thiếu app phụ thuộc, E300/E307 |
| test_settings | SQLite integration file; accounts + opportunities/search |
| schema_test_settings | SQLite :memory:, tắt migration app nghiệp vụ, kiểm thử model |
| postgres_settings | Profile tích hợp cũ; DB_NAME mặc định HETHONGHOCVIEC, không đủ toàn bộ app |
| postgres_schema_base_settings | Cấu hình chung; backend dummy, không dùng để kết nối |
| postgres_migration_settings | Sandbox interndn_phase6_sandbox; DB_HOST/DB_PORT; tài khoản PHASE6 |
| migration_bootstrap_settings | Profile sandbox cũ để tạo migration; không dùng để áp dụng migration |
| postgres_regression_settings | Test DB interndn_phase6_test; runner có tạo/hủy DB |
| postgres_isolated_runtime_settings | 127.0.0.1:5433/interndn_phase6_runtime; mode migration/runtime |
| postgres_isolated_storage_settings | Profile cách ly + MEDIA_ROOT riêng |
| postgres_main_migration_settings | 127.0.0.1:5432/HETHONGHOCVIEC; interndn_owner |
| postgres_main_runtime_settings | Cùng DB chính, interndn_runtime |

Các profile đầy đủ dùng `config.schema_test_urls`, không khẳng định là URL website tích hợp hoàn chỉnh. Không chạy server công khai với profile kiểm thử.

### 7.3. Kết nối môi trường cách ly đã tồn tại

```powershell
$pgBin = 'C:\Program Files\PostgreSQL\18\bin'
$pgData = Join-Path $env:LOCALAPPDATA 'InternDN\pg18-fr06'
& "$pgBin\pg_ctl.exe" status -D $pgData
# Chỉ nếu instance đã cấu hình nhưng đang dừng, có quyền vận hành:
# & "$pgBin\pg_ctl.exe" -D $pgData -l "$pgData\server.log" -o '-p 5433 -h 127.0.0.1' -w start
& "$pgBin\psql.exe" -X -h 127.0.0.1 -p 5433 -U interndn_migrator -d interndn_phase6_runtime -c 'SELECT current_database(), current_user, inet_server_port();'
```

Kỳ vọng đúng DB, role, port. Dừng nếu sai. Đối với máy thành viên chưa có instance riêng, cần thiết kế cấp phát role/database riêng và phê duyệt trước khi initdb hoặc CREATE DATABASE; không sao chép nguyên data directory đang chạy, không chạy lại script grants trên DB hiện hữu. Tài liệu này không cấp quyền tạo DB mới. `tools/database/isolated/grants.sql` là script bootstrap có DDL và ACL, không phải lệnh kiểm tra. `docs/postgresql-setup.md` là tài liệu profile tích hợp cũ, không dùng nguyên xi để migrate DB hiện tại.

### 7.4. Biến môi trường và kiểm tra

Mọi profile PostgreSQL cụ thể cần `DJANGO_SECRET_KEY` không rỗng. Các biến còn lại theo profile:

| Profile | Biến cần thiết / tùy chọn |
|---|---|
| postgres_settings | DB_PASSWORD bắt buộc; DB_NAME, DB_USER, DB_HOST, DB_PORT có mặc định |
| Main Migration | INTERNDN_MAIN_OWNER_PASSWORD |
| Main Runtime | INTERNDN_MAIN_RUNTIME_PASSWORD |
| Isolated Migration | INTERNDN_RUNTIME_MODE=migration; INTERNDN_ISOLATED_MIGRATION_PASSWORD |
| Isolated Runtime / Storage | INTERNDN_RUNTIME_MODE=runtime (mặc định); INTERNDN_ISOLATED_RUNTIME_PASSWORD; Storage cần LOCALAPPDATA của Windows |
| Legacy Sandbox / Regression / Bootstrap | PHASE6_DB_USER, PHASE6_DB_PASSWORD; DB_HOST/DB_PORT có mặc định |

Các giá trị mật khẩu để trống trong `.env.example` là chỗ điền, không phải thông tin đăng nhập hợp lệ. Không cần điền biến của profile không sử dụng. Biến shell có ưu tiên hơn `.env` (override=False); không ghi mật khẩu thật vào file mẫu. Không xóa biến PHASE6 nếu còn dùng profile cũ. Không chạy test runner PostgreSQL khi chưa được phép tạo/hủy database kiểm thử. Tên DB cố định không thay thế ACL.

```powershell
$env:INTERNDN_RUNTIME_MODE = 'runtime'
$env:INTERNDN_ISOLATED_RUNTIME_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Runtime password 5433' -AsSecureString)).Password
python -B manage.py check --settings=config.postgres_isolated_runtime_settings
```

Nếu kiểm tra cần đọc django_migrations, dùng mode migration và INTERNDN_ISOLATED_MIGRATION_PASSWORD; runtime bị REVOKE trên bảng đó là chủ đích. Main dùng INTERNDN_MAIN_OWNER_PASSWORD hoặc INTERNDN_MAIN_RUNTIME_PASSWORD theo profile; không sử dụng trong các kiểm tra cách ly. Không in biến mật khẩu, không commit .env, xóa biến nhạy cảm khỏi phiên shell sau khi dùng.

---

<a id="chuong-8"></a>

## Chương 8. Hướng dẫn Migration

Migration là lịch sử thay đổi schema, không phải đồng bộ dữ liệu mẫu. Baseline 39 migration đã áp dụng trên main và cách ly, không chỉnh sửa migration đã áp dụng, không fake, không chạy migrate lại để xử lý lỗi fingerprint.

### 8.1. Kiểm tra trước thay đổi (chỉ đọc)

```powershell
$env:INTERNDN_RUNTIME_MODE = 'migration'
$env:INTERNDN_ISOLATED_MIGRATION_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Migrator password 5433' -AsSecureString)).Password
python -B manage.py check --settings=config.postgres_isolated_runtime_settings
python -B manage.py showmigrations --settings=config.postgres_isolated_runtime_settings
python -B manage.py migrate --plan --settings=config.postgres_isolated_runtime_settings
python -B manage.py makemigrations --check --dry-run --settings=config.postgres_isolated_runtime_settings
```

Xác minh identity qua psql trước khi thực thi, kiểm tra exit code và warning. `No changes detected` đi cùng lỗi đọc lịch sử không phải PASS đầy đủ. Kiểm tra MigrationLoader ở transaction REPEATABLE READ READ ONLY đã xác nhận 39 applied, 39 disk, không pending/unknown. Không dùng SQLite schema test để xác minh migration graph thực tế.

### 8.2. Quy trình thay đổi tương lai (chưa được phép thực hiện)

1. Xác định Model và hợp đồng dữ liệu bị ảnh hưởng, tạo migration mới, review SQL bằng sqlmigrate.
2. Kiểm tra graph, constraint và dữ liệu cũ; sao lưu DB và storage cùng mốc nhất quán, xác minh backup.
3. Chỉ trên môi trường kiểm thử được cấp phép, thử migrate từ rỗng và từ snapshot; kiểm thử rollback, concurrency và ACL.
4. Phê duyệt riêng cho môi trường đích; dùng role migration, kiểm tra danh tính, thực hiện migration, xác minh schema và dữ liệu; cập nhật ACL cho đối tượng mới theo review, không grant tràn lan.
5. Nếu thất bại, dừng, giữ log; xem xét reversibility hoặc restore được phê duyệt. Không tự sửa django_migrations.

Các lệnh tạo DB, migrate thật và rollback thật không thuộc đợt bàn giao này.

### 8.3. Công cụ và tham chiếu

`tools/database/validation/expected_columns.json`, `verify_sandbox.py`, `tools/database/audits/foundation_audit.sql`, `tools/database/main/01_roles.sql`, `02_grants.sql` (hai script cuối chỉ dùng bootstrap main đã phê duyệt; chứa guard đường dẫn Windows cụ thể, không chạy lại).

#### 8.6 Phụ thuộc migration và thứ tự triển khai

Đây là DAG thiết kế, không phải migration đã tạo. Accounts hiện hữu phải được giữ; moderation.0001 đang tham chiếu opportunities.0001_initial chưa có theo audit trước. Không sửa migration đã áp dụng; Phase 4 kiểm tra graph và django_migrations trước quyết định.

```mermaid
flowchart TD
    accounts --> students
    accounts --> companies
    catalogs --> students
    catalogs --> opportunities
    companies --> opportunities
    students --> search
    opportunities --> search
    students --> schedules
    opportunities --> schedules
    students --> matching
    opportunities --> matching
    students --> applications
    opportunities --> applications
    accounts --> applications
    applications --> messaging
    accounts --> messaging
    applications --> interviews
    applications --> progress
    accounts --> progress
    accounts --> notifications
    accounts --> moderation
    opportunities --> moderation
    accounts --> dashboard
```

| Bước | Model / app | Phụ thuộc |
|---|---|---|
| 1 | accounts: User → VerificationToken | Django auth |
| 2 | catalogs: School → Major; Position; Skill | — |
| 3 | students: StudentProfile → StudentCV, Certificate, StudentSkill, Preference | accounts, catalogs |
| 4 | companies: CompanyProfile → LegalDocument | accounts |
| 5 | opportunities: Opportunity → OpportunityRequirement | companies, catalogs |
| 6 | search: Favorite | students, opportunities |
| 7 | schedules: StudentSchedule, Availability, StudentWorkPreference, WorkSchedule | students, opportunities |
| 8 | matching: RecommendationFeedback | students, opportunities |
| 9 | applications: Application → ApplicationHistory | students, opportunities, accounts |
| 10 | messaging: Message | applications, accounts |
| 11 | interviews: Interview | applications |
| 12 | progress: Progress → Evaluation | applications, accounts |
| 13 | notifications: Notification | accounts |
| 14 | moderation: Report → ModerationRecord, ReportReply; AuditLog | accounts, opportunities |
| 15 | dashboard: StatisticsAccess (managed=False), truy vấn | accounts; truy vấn các app khi có |

---

<a id="chuong-9"></a>

## Chương 9. Phân quyền và bảo mật Database

### 9.1. Vai trò và ACL

| Môi trường | Role | Phạm vi |
|---|---|---|
| Main 5432 | postgres | Quản trị PostgreSQL, bootstrap riêng |
| Main 5432 | interndn_owner | Sở hữu bảng, migration |
| Main 5432 | interndn_runtime | Kết nối ứng dụng, không sở hữu bảng |
| Cách ly 5433 | interndn_migrator | Role khởi tạo instance/migration, kiểm định chỉ đọc |
| Cách ly 5433 | interndn_runtime | Runtime LOGIN, NOSUPERUSER/NOCREATEDB/NOCREATEROLE/NOREPLICATION/NOBYPASSRLS/NOINHERIT |

Quyền theo script: CONNECT database, USAGE schema, SELECT/INSERT/UPDATE/DELETE bảng thông thường, USAGE/SELECT sequence; REVOKE ALL trên django_migrations cho runtime; REVOKE UPDATE/DELETE/TRUNCATE cho runtime và PUBLIC trên bốn bảng lịch sử. Không coi quyền Django ADMIN là PostgreSQL superuser. Không khẳng định tất cả ACL hiệu lực đã được kiểm toán.

### 9.2. Append-only

| Bảng | UPDATE ngoại lệ bảo trì |
|---|---|
| applications_applicationhistory | Không |
| moderation_auditlog | actor_id → NULL |
| moderation_moderationrecord | actor_id/report_id → NULL |
| moderation_reportreply | author_id → NULL |

Mỗi bảng có BEFORE UPDATE OR DELETE theo dòng và BEFORE TRUNCATE theo statement (8 trigger). Không DELETE/TRUNCATE; UPDATE chỉ khi đúng chủ sở hữu bảng, `interndn.history_maintenance=on`, đúng cột cho phép, chỉ chuyển giá trị thành NULL và các trường còn lại không đổi. Runtime không có UPDATE dù đặt được biến maintenance. SQLSTATE 55000 ở bảo vệ trigger; 42501 ở từ chối quyền. Chủ sở hữu/superuser có khả năng quản trị DDL nên không được coi là đối tượng bất khả xâm phạm. Reverse migration không tự khôi phục ACL đã revoke.

### 9.3. Kiểm tra bảo mật chỉ đọc

Trong psql kết nối đúng môi trường cách ly bằng migrator:

```sql
BEGIN READ ONLY;
SELECT current_database(), current_user, inet_server_port(), current_setting('transaction_read_only');
SELECT t, p, has_table_privilege('interndn_runtime', t, p)
FROM unnest(ARRAY['public.applications_applicationhistory','public.moderation_auditlog','public.moderation_moderationrecord','public.moderation_reportreply']) AS t
CROSS JOIN unnest(ARRAY['SELECT','INSERT','UPDATE','DELETE','TRUNCATE']) AS p;
ROLLBACK;
```

Kỳ vọng SELECT/INSERT true, ba quyền còn lại false; đây là metadata, không phải thử DML. Không thử UPDATE/DELETE/TRUNCATE trên main. Bảo vệ file riêng tư qua kiểm tra quyền truy cập, không phục vụ trực tiếp qua public MEDIA_URL; không lưu OTP/mật khẩu/secret vào log. Tài khoản giả lập và dữ liệu demo không phải hồ sơ thật.

---

<a id="chuong-10"></a>

## Chương 10. Dữ liệu mẫu

Chỉ trên instance cách ly port 5433. Dữ liệu giả lập, không phải hồ sơ xác thực hoặc danh mục học thuật chính thức. Không chạy seed ở bước bàn giao.

| Bước dữ liệu | Bản ghi mới | Tổng sau bước |
|---|---:|---:|
| Framework migrations, content types, permissions | 237 | 237 |
| Foundation catalogs | 72 | 309 |
| User & profile | 480 | 789 |
| Opportunity & schedule | 550 | 1339 |
| CV, legal document, admin và permissions | 68 | 1407 |

50 sinh viên, 15 doanh nghiệp, 1 admin giả lập; 50 tin DRAFT, 15 doanh nghiệp PENDING, 50 CV và 15 hồ sơ pháp lý. Không có application/history/notification thực tế. Mã thuế DEMO chưa hợp lệ theo validation; không chuyển VERIFIED/PUBLISHED. PDF giả lập có dấu hiệu demo, không dùng xác minh thật. Storage: 65 PDF, mỗi file 632 byte, tổng 41080 byte; MEDIA_ROOT `%LOCALAPPDATA%/InternDN/phase7-isolated-media-5433`.

Các command hiện có: `seed_catalogs`, `seed_demo`, `seed_opportunity_schedule`, `seed_workflow_prerequisites`, `preview_workflow_transitions`. Chỉ sử dụng theo help và review mã nguồn; Apply cần phê duyệt riêng. Không tạo seed mới hoặc đổi baseline.

### 10.1. Fingerprint gốc 41 bảng

Nguồn: `evidence/employer_submission/database_final_audit.txt`. SHA-256 tính trên biểu diễn JSONB được sắp xếp và tổng hợp bằng đúng SQL audit gốc, không phải hash file vật lý PostgreSQL.

| Bảng | Số dòng | SHA-256 |
|---|---:|---|
| accounts_user | 66 | 3832e6f6e12ed2e9efaec77755c6e2da825a23f5629dbf10b3c980c60d63eaf6 |
| accounts_user_groups | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| accounts_user_user_permissions | 2 | a21ad16260a7bd6b1c83aa2523c174a4a3e888596397a274bfe80665350ca470 |
| accounts_verificationtoken | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| applications_application | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| applications_applicationhistory | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| auth_group | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| auth_group_permissions | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| auth_permission | 160 | 7e87ceeba75bc7739c28e4d24be9f88dbed122a256799b25816a5f974fecf3e4 |
| catalogs_major | 15 | 3968031fd02d13df8afd719572b941833f35ca4572eb4c4c54cb715077385ebe |
| catalogs_position | 12 | 33e14af95e4914e072ef8a8c6315d8a612fdd5aa8cf8c3534a695a137c1434fe |
| catalogs_school | 5 | e65cc16afd0d9701022f1f0cc0a398bfb039ff35baa71f3105d0a0226044b97c |
| catalogs_skill | 40 | fedfd2fc98b617b3af22eef19dd13fcfb7b3d794dbc83b5550d156594e9aa3f0 |
| companies_companyprofile | 15 | 42d5cf52746dbb9ba67a0026b3cdcbbe4969551a5593053002097f4861410acb |
| companies_legaldocument | 15 | 7b725e5f3fd832ffc98c6d4f8a019e145cec61a0410a21bd75b5570dacfe0664 |
| django_admin_log | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| django_content_type | 38 | 9fb563d200ced10e105de01d81beb84e69a7887fe04da057d099c5ae9dce1aca |
| django_migrations | 39 | 157aca0b0b2b28885f9bbd0e7cf987c6cbfd30130b4af9885f49b95861fe655c |
| django_session | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| interviews_interview | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| matching_recommendationfeedback | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| messaging_message | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| moderation_auditlog | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| moderation_moderationrecord | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| moderation_report | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| moderation_reportreply | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| notifications_notification | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| opportunities_opportunity | 50 | 3026e21bb03fcbb83d17d88bab1c8ace133e0687f66d3630a4887f29d6f3f3ad |
| opportunities_opportunityrequirement | 150 | 80f3799fce036326a75d69fc1a8895df991fa3be5dbcb0b9f2fdb877dfbb1694 |
| progress_evaluation | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| progress_progress | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| schedules_availability | 100 | f72a0b4e80de843a7a2be31a6d859a5743eac57348f495c9f4d4e822a2c83b3f |
| schedules_studentschedule | 150 | 8e5ef17fc2ea8e952fd56b33fc5f2255255e98bec1e254d977e301a5352cc598 |
| schedules_studentworkpreference | 50 | c668dc692bcc87450c12d06a8732ab1b9fcdd8e62b5a0c7aa15e1739afad8e51 |
| schedules_workschedule | 100 | 55928f1481f96dd703cf8a3707ea58cd88a4d5fdb4e1ac5c98949839d57c09df |
| search_favorite | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| students_certificate | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| students_preference | 50 | f61a6fecded1f563802094ae960b4897cb7995b9cc9f2bfd8fe58af9e5518683 |
| students_studentcv | 50 | fa6788fcf4ce9076210819403fa5283374299b0b73ef67acf492f43bfca4a92d |
| students_studentprofile | 50 | b957039f3f6c8ea1bfeea766a9ccdf50c2dd0817abfdb4864b2d4be9836889fb |
| students_studentskill | 250 | ac1aaa411a009b7ef8e493a94b1751a93c7b0137110f7803164fb4c703649494 |

---

<a id="chuong-11"></a>

## Chương 11. Kết quả kiểm thử Database

### 11.1. Kiểm thử tự động

| Mốc | Môi trường | Tổng | PASS | Skip | Kết quả |
|---|---|---:|---:|---:|---|
| Model baseline | SQLite | 340 | 340 | 0 | PASS lịch sử |
| Append-only regression | PostgreSQL disposable | 344 | 344 | 0 | PASS 16.507s |
| Append-only regression | SQLite | 344 | 340 | 4 | PASS 6.562s |
| Role security | PostgreSQL disposable | 4 | 4 | 0 | PASS 0.269s |
| Submission service regression V2 | SQLite | 350 | 346 | 4 | PASS 7.398s |
| Workspace regression | SQLite in-memory | 350 | 346 | 4 | PASS 8.297s |

Bốn skip là PostgreSQL-specific. SMTP down giả lập không phải failure. PostgreSQL runner lịch sử đã tạo/hủy DB test; không chạy lại dưới hạn chế hiện tại. Sáu test submission gồm thành công/lặp, sai actor, owner inactive, tin thiếu dữ liệu, rollback ngoài và lỗi sau save. Probe PostgreSQL V3: LOCK_TIMEOUT_PASS 55P03, TRANSITION_AND_REPEAT_PASS, ROLLBACK_SNAPSHOT_PASS 40 bảng/1368 dòng; audit độc lập sau đó 41 bảng/1407 dòng và 65 PDF không đổi. Không chứng minh chính xác lock chỉ ở row opportunity hay hai transaction commit đồng thời.

### 11.2. Kiểm định main trước đây và cách ly hiện tại

| Chỉ tiêu | Main (kiểm định lịch sử) | Cách ly (DB03) |
|---|---|---|
| Bảng nghiệp vụ / tổng | 32 / 41 | 32 / 41 |
| Cột nghiệp vụ | 284 | 284 |
| FK nghiệp vụ | 49 | 49 |
| PK nghiệp vụ | 32 | 32 |
| Migration | 39 | 39, pending/unknown 0 |
| Trigger | 8 metadata | 8 metadata |
| ACL | 20/20 quyền trên 4 bảng lịch sử | Fingerprint và 4 bảng lịch sử PASS |
| Data | Không tái kiểm toán | 1407 dòng / 41 bảng, SQL gốc khớp theo xác nhận người chạy |
| Storage | Không thuộc phạm vi | 65/65 đường dẫn, size, SHA-256 khớp |
| Source integrity | — | 53/53 file protected |
| Backup source | — | 92/92 hash khớp, manifest APPLIED |

Main: 317 cột tổng, 58 FK, 41 PK, 161 index (134 nghiệp vụ), 463 constraint catalog (407 nghiệp vụ), validated; 284/284 metadata tên/kiểu/null, 49/49 FK khớp DDS. Không suy diễn ORM on_delete từ SQL FK; không xác minh toàn bộ ngữ nghĩa CHECK/index hoặc thân trigger main. Không kiểm thử hành vi DML trên main.

### 11.3. Kiểm tra tái lập an toàn

```powershell
python -B manage.py test --settings=config.schema_test_settings
```

Đây là SQLite in-memory; kiểm tra settings trước khi chạy. Không chạy test PostgreSQL nếu chưa được phép tạo DB. Kiểm tra snapshot bằng công cụ gốc:

```powershell
$pgBin = 'C:\Program Files\PostgreSQL\18\bin'
& "$pgBin\psql.exe" -X -h 127.0.0.1 -p 5433 -U interndn_migrator -d interndn_phase6_runtime -v ON_ERROR_STOP=1 -f '.\tools\database\audits\foundation_audit.sql'
```

Công cụ gốc guard DB/role/port/read-only, 41 bảng và 39 migration. Đối chiếu từng tên bảng/count/hash và ACL với baseline chương 10, yêu cầu AUDIT_PASS và exit 0. Không dùng `compare_audit.py` cho đối chiếu toàn bộ bất biến: script đó thiết kế riêng cho foundation catalogs 72 dòng. Không thay thế thuật toán bằng Python escape khác. DB03 diagnostic từng lệch 21 bảng tại 3 timezone; SQL gốc chạy lại khớp theo xác nhận người chạy. Nguyên nhân ký tự phân cách là giả thuyết, chưa chứng minh độc lập. ACL fingerprint: `0210ff94759640eead9f9c5d752a62b02e76406d2fc33cefc62a59aade5b13c0` (chỉ table/sequence ACL).

### 11.4. Hồ sơ bằng chứng

Tên log lịch sử dưới đây là tên file gốc, không phải yêu cầu đổi tên file đang chạy. Các log trước bàn giao có thể được lưu ngoài repo. Không coi log cũ là lần kiểm thử mới.
- `phase6_batch05_postgres_final.txt` — SHA-256 `0f583f1bc6e66ce491e25cd70aab69804ea12435f3bc497b976fd747198a904e`
- `phase6_batch05_sqlite_final.txt` — SHA-256 `6e070db636eaae27a81797c79be31a0658939e04a0105fec6e9617d99271f35c`
- `phase6_batch05_role_report.txt` — SHA-256 `ab62103530dbf1a73d207cfa3c2a53636d401702782c0738a451eb39d660f9ae`
- `phase6_batch05_trigger_report.txt` — SHA-256 `4dce376891c2ceecf117bbbf92b1e674d71d041ca6574805636ba462e11b2335`
- `phase6_batch06_physical_validation_v2.txt` — SHA-256 `681d9e892e6d428280df7fb0716a52751c9db9c6ea69c7f065b1e5f52a6c1e84`
- `phase7_batch05_2_2_regression_v2.txt` — SHA-256 `e29c971931c6696b370c2825eeaa7db62b7683fe52527d6ccbcb1e9eb963b44f`
- `phase7_batch05_2_2_pg_execution_v3.txt` — SHA-256 `7e492d014eef0b159391c09e4da9b523da2a0b76cdd58641c2c8626d4e73928b`
- `workspace_regression_results.txt` — SHA-256 `aa3b01332aa15d7d0b87ae2a110c26f63b73304b58e5d65ea778096dd3622095`
- `database_final_audit.txt` — SHA-256 `3059750952a6d6f40ffed08dee2eed51fa675a17a866ff1b9ea843298381d2c0`
- `storage_final_audit.txt` — SHA-256 `0509fd26ed9df69117e2caf142d6fc76a28dfd262b5defa3cc1bd6814d87e913`

Các kết quả migration history, backup 92 file, recheck SQL gốc và storage 65 file mới nhất được ghi nhận từ output/xác nhận Terminal trong phiên trao đổi, không có log độc lập mới đính kèm cho mọi mục.

---

<a id="chuong-12"></a>

## Chương 12. Hướng dẫn Backup & Restore

### 12.1. Phân biệt ba loại backup

- Database dump: dữ liệu, schema, migration, ACL đối tượng tùy tùy chọn; role cấp cluster và cấu hình server cần lưu riêng.
- Storage backup: file CV/giấy tờ; không nằm trong pg_dump.
- Workspace backup: mã nguồn trước đồng bộ, không chứa database dump.

Khi sao lưu thực tế cần chọn đúng đích, bảo đảm ứng dụng không ghi đồng thời với snapshot storage hoặc sử dụng cơ chế snapshot nhất quán; mã hóa và giới hạn quyền truy cập backup. Không đưa backup có dữ liệu/credentials lên repo.

### 12.2. Mẫu lệnh backup (chỉ hướng dẫn, chưa thực thi)

Chỉ khi được phép tạo file backup ngoài repo, dùng thư mục mới, không ghi đè backup cũ. Ví dụ PostgreSQL cách ly:

```powershell
$pgBin = 'C:\Program Files\PostgreSQL\18\bin'
$backupDir = Join-Path $env:LOCALAPPDATA ('InternDN\backup-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $backupDir -ErrorAction Stop | Out-Null
& "$pgBin\pg_dump.exe" -h 127.0.0.1 -p 5433 -U interndn_migrator -d interndn_phase6_runtime -Fc -f "$backupDir\database.dump"
if ($LASTEXITCODE -ne 0) { throw 'BACKUP_FAILED' }
& "$pgBin\pg_restore.exe" --list "$backupDir\database.dump"
if ($LASTEXITCODE -ne 0) { throw 'DUMP_LIST_FAILED' }
Get-FileHash -Algorithm SHA256 -LiteralPath "$backupDir\database.dump"
```

`--list` kiểm tra mục lục, không chứng minh phục hồi thành công. Lưu ACL/role cần thiết và storage cùng thời điểm; các thông tin role/password hash phải bảo mật. Kiểm tra dung lượng, hash, nhật ký và khả năng đọc. Không sao chép data directory PostgreSQL đang chạy bằng copy thông thường.

### 12.3. Restore (chỉ quy trình, không được chạy hiện tại)

Khôi phục thử vào DB riêng được phê duyệt, không overwrite DB chính/cách ly hiện tại. Kiểm tra role/owner, extension, phiên bản, dung lượng, dump hash; chạy pg_restore với exit-on-error trên đích đã xác minh, xem log, kiểm tra schema, FK, migration, ACL, fingerprint và storage. Phục hồi ACL/role cần quy trình riêng; không dùng `--clean`, `DROP DATABASE` hoặc ghi đè khi chưa phê duyệt. Không tuyên bố backup PostgreSQL hiện tại đã được thử restore đầy đủ; bằng chứng lịch sử chỉ thử DB rỗng trước migration, chưa thử rollback toàn bộ ACL.

### 12.4. Workspace Rollback

`../TKLTW_workspace_artifacts/`: ZIP, manifest và workspace_sync.ps1. `../TKLTW_workspace_sync_backup/`: files (92 file trước Apply), manifest.json, status APPLIED. Đã kiểm tra hash 92/92, không thực hiện Rollback mới. ZIP SHA-256 `b6b149f903c0a0e857e995c930ef56ea02d6260f7d7f5ff5e5ffc242c0b8ca75`; manifest SHA-256 `c21ea33878182b83a4e2a7b3c77b2c5aca4dbfb5a968fa5a69af88adaeebee51`.

Nếu cần rollback trong tương lai: sao lưu thay đổi mới; hoàn nguyên hai tên file lịch sử `legacy_migration_readiness_gate.py` → `InternDN_Batch06_FinalGate.py`, `legacy_submission_lock_probe.py` → `phase7_pg_submission_probe.py` trong archive/superseded_scripts; kiểm tra manifest và các thay đổi sau Apply (gồm log đã di chuyển); chỉ sau phê duyệt mới chạy tool với ProjectRoot chính xác và PackageDir ngoài repo. Tool có kiểm tra hash, có thể từ chối nếu file thay đổi. Không tự ép rollback hoặc sửa manifest. Đây là rollback mã nguồn, không khôi phục dữ liệu PostgreSQL.

---

<a id="chuong-13"></a>

## Chương 13. Các giới hạn kỹ thuật và lưu ý khi tích hợp

- `config.settings` còn E300/E307 do thiếu apps phụ thuộc; bổ sung toàn bộ app vào base có thể gây duplicate labels vì settings kế thừa cộng thêm app. Hợp nhất và kiểm thử lại ở tích hợp; không mặc định runserver đã sẵn sàng.
- PostgreSQL behavior regression mới nhất toàn bộ chưa chạy; 4 test skip trên SQLite; hành vi trigger đã thử trong môi trường disposable lịch sử, main mới xác minh metadata và ACL. Chưa kiểm toán mọi quyền runtime, schema/database ACL, role memberships, sequence values hoặc physical page state.
- CV snapshot bất biến, khóa nhận chỗ, lịch qua nửa đêm, matching, vòng đời application, Progress/Evaluation, Message và registration signals cần kiểm thử service tích hợp theo DDS (FR07–FR10); không khẳng định tất cả đã triển khai. on_delete ORM không đồng nhất với SQL FK.
- WR08: mã thuế demo chưa hợp lệ; WR10: gửi thông báo moderation sau inner atomic có rủi ro với outer transaction; kiểm thử lỗi callback/outbox và tính nhất quán trước triển khai. Chưa áp dụng workflow VERIFIED/PUBLISHED. Không có dữ liệu ứng tuyển hoàn chỉnh.
- Probe V3 không chứng minh lock cụ thể hoặc successful concurrent commit; chưa bao phủ các writer của requirements/schedules. Rollback có thể làm sequence tăng; file storage không atomic cùng DB, cần xử lý crash/orphan, permission denial và kiểm tra PDF render.
- Không kiểm thử trực tiếp DML main; không dùng role owner/migrator cho web runtime. Dữ liệu demo không phải dữ liệu thật. Không xuất bản profile local/console OTP lên production.
- Chưa thử phục hồi đầy đủ ACL; chưa xác minh phục hồi backup hiện tại trên DB mới. Fingerprint logic không chứng minh mọi trạng thái vật lý. Hash cấu hình local trước migration main còn thiếu.
- Không thay đổi schema, index hoặc extension chỉ vì giả định hiệu năng. Cần đo query plan trên dữ liệu đại diện và review trước tối ưu.

Các điều kiện này là giới hạn kỹ thuật thực tế, không phải lỗi đã được sửa hoặc tính năng đã được nghiệm thu. Chỉ mở rộng phạm vi khi có yêu cầu và môi trường phù hợp.

---

<a id="chuong-14"></a>

## Chương 14. Lịch sử thay đổi Database

| Mốc kỹ thuật | Nội dung |
|---|---|
| DDS v1.3 | Chốt 32 thực thể, 49 FK, metadata BaseModel; giữ nguyên thiết kế |
| Model development | 32 model, kiểm thử SQLite 340/340 |
| Migration foundation | 39 migration; PostgreSQL schema 32 bảng nghiệp vụ/41 tổng |
| Security foundation | Append-only trigger, role runtime, quyền riêng bốn bảng lịch sử |
| Main migration | HETHONGHOCVIEC:5432, 39 migration; đối chiếu vật lý lịch sử đạt |
| Seed data cách ly | 237 → 309 → 789 → 1339 → 1407; 65 PDF |
| Submission service | Thêm service và test, lock timeout + rollback probe V3; chưa tích hợp UI |
| Workspace normalization | 88 di chuyển, 4 cập nhật cùng đường dẫn; 92 backup file; chuẩn hóa tên công cụ, không đổi Model/Migration |
| Final technical review | 53 file protected, schema/ACL metadata, migration history, data SQL gốc, storage, backup hash đã kiểm định trong phạm vi ghi trên |

### 14.1. Nguồn đối chiếu

DDS v1.3; `InternDN_Standardized_Source.zip`; `InternDN_PHASE6_FINAL_ACCEPTANCE.md`; `InternDN_MIGRATION_DEVELOPMENT_Batch05_SecurityReview.md`; `InternDN_PHASE7_BATCH02_FINAL_REVIEW.md`; `InternDN_PHASE7_BATCH04_FINAL_REVIEW.md`; `InternDN_PHASE7_BATCH05_1_FINAL_REVIEW.md`; `database_rollback_verification.md`; các log tại chương 11; output Terminal mới nhất do người vận hành cung cấp. Không nhập nội dung phân công, lịch trình hoặc quản trị dự án. Tài liệu chỉ thay đổi cách trình bày, không thực hiện migration, restore, thay đổi ACL, dữ liệu hoặc repository.

---
