# InternDN — Roadmap phát triển dự án

> **Đề tài:** Xây dựng hệ thống học việc cho sinh viên Công nghệ thông tin khu vực trung tâm thành phố Đà Nẵng.  
> **Phiên bản:** 2.5 – nghiệm thu SEC06/DB04.2 và triển khai DB04.3 (07/12/2026).  
> **Phạm vi:** Phân tích, thiết kế, phát triển, tích hợp, kiểm thử và bàn giao mã nguồn.  
> **Công nghệ đã xác định:** Python và PostgreSQL.

## 1. Mục đích và cách sử dụng tài liệu

Roadmap là tài liệu định hướng chung cho năm thành viên. Báo cáo giữa kỳ là căn cứ nghiệp vụ; file `PHAN_CONG_NHIEM_VU_INTERNDN.md` là căn cứ phân công chi tiết. Roadmap không thay thế hai tài liệu đó, không tự ý thay đổi mã module và không xác nhận chức năng đã hoàn thành khi chưa có kết quả kiểm thử.

**Quy ước:** Python và PostgreSQL là yêu cầu đã xác định. Các tiêu chuẩn kỹ thuật dưới đây là baseline triển khai, chưa phải kết quả kiểm thử thực tế. Deadline chính thức chưa được cung cấp; lịch tương đối bên dưới là kế hoạch nội bộ.

## 2. Tầm nhìn sản phẩm

InternDN tập trung kết nối sinh viên CNTT với doanh nghiệp tiếp nhận học việc ở khu vực trung tâm thành phố Đà Nẵng. Điểm khác biệt là kết hợp hồ sơ kỹ năng, nguyện vọng và thời khóa biểu để đánh giá mức độ phù hợp của cơ hội học việc. Hệ thống phải có quy trình xác minh doanh nghiệp, kiểm duyệt tin, ứng tuyển, trao đổi, phỏng vấn, học việc và đánh giá.

|Đối tượng|Mục tiêu sử dụng|
|-|-|
|Khách|Xem thông tin công khai, tìm cơ hội theo chính sách truy cập|
|Sinh viên|Quản lý hồ sơ, kỹ năng, bằng cấp, nguyện vọng, lịch học; tìm kiếm, ghép phù hợp, ứng tuyển, theo dõi học việc|
|Doanh nghiệp|Quản lý hồ sơ pháp lý, đăng tin, thiết lập thời gian tiếp nhận, xử lý ứng viên, đánh giá học việc|
|Admin|Quản lý tài khoản, phân quyền, xác minh, kiểm duyệt, xử lý vi phạm, danh mục và thống kê|
|Hệ thống|Xử lý dữ liệu và tự động đối chiếu lịch, tính điểm, đề xuất, thông báo|

Khách là người dùng chưa đăng nhập theo mục 1.2; không phải một vai trò tài khoản mới. Hệ thống là đối tượng xử lý theo mục 3.1, không phải tài khoản người dùng.

## 3. Phạm vi nghiệp vụ chuẩn

Căn cứ mục 2–4 của báo cáo `Nhóm MTP báo cáo giữa kì(1).docx`: 52 yêu cầu FR-01–FR-52, 6 phân hệ, 93 module MD001–MD093.

|Phân hệ|Yêu cầu|Module|Số lượng|
|-|-|-|-:|
|MOD-01 Quản lý người dùng và hồ sơ|FR-01–13|MD001–019|19|
|MOD-02 Quản lý cơ hội học việc|FR-14–18|MD020–031|12|
|MOD-03 Quản lý lịch và thời gian|FR-19–27|MD032–045|14|
|MOD-04 Tìm kiếm và ghép phù hợp|FR-28–33|MD046–057|12|
|MOD-05 Ứng tuyển và theo dõi học việc|FR-34–42|MD058–074|17|
|MOD-06 Quản trị hệ thống|FR-43–52|MD075–093|19|
|**Tổng**|**52**|**93**|**93**|

```mermaid
flowchart TD
    A[Đăng ký và xác thực] --> B[Hồ sơ sinh viên và kỹ năng]
    A --> C[Hồ sơ doanh nghiệp và xác minh]
    B --> D[Thời khóa biểu và nguyện vọng]
    C --> E[Đăng tin và lịch tiếp nhận]
    E --> F[Admin kiểm duyệt tin]
    F --> G[Tìm kiếm cơ hội công khai]
    D --> H[Đối chiếu lịch và tính điểm phù hợp]
    F --> H
    H --> I[Gợi ý và xem chi tiết]
    G --> I
    I --> J[Ứng tuyển]
    J --> K[Xét duyệt và phỏng vấn]
    K --> L[Nhật ký, đánh giá và hoàn thành]
    L --> M[Thống kê quản trị]
```

Luồng trên là sơ đồ tổng hợp triển khai, không thay thế ma trận CRUD và DF trong mục 5. Các nhánh từ chối, hủy, khóa tài khoản, hết hạn, vi phạm vẫn thuộc phạm vi kiểm thử.

## 4. Công nghệ và kiến trúc

|Thành phần|Chuẩn triển khai|Lý do|
|-|-|-|
|Backend|Python 3.13.x (64-bit)|Dòng ổn định có bộ cài Windows và còn được hỗ trợ|
|Framework|Django 5.2 LTS|Xác thực, ORM, forms, templates, migrations tích hợp; hỗ trợ dài hạn|
|Database|PostgreSQL 17.x|CSDL quan hệ, ràng buộc và giao dịch phù hợp nghiệp vụ|
|Driver|psycopg[binary] 3.3.x|Driver PostgreSQL cho Python|
|Frontend|Django Templates, HTML5, CSS3, JavaScript ES6+, Bootstrap 5.3.9|Responsive, không cần SPA riêng|
|Kiến trúc|Modular Monolith + Django MVT|Một ứng dụng triển khai thống nhất, 15 app nghiệp vụ|
|Công cụ|VS Code, pgAdmin 4, venv|Môi trường phát triển riêng từng người|
|Kiểm thử|Django TestCase, unittest|Tận dụng thư viện có sẵn|

**Quyết định kiến trúc:** MVT là biến thể MVC: Model quản lý dữ liệu, Template trình bày, View nhận request và điều phối nghiệp vụ; URL dispatcher định tuyến. Service chứa nghiệp vụ phức tạp; không đưa toàn bộ thuật toán vào view hoặc template. Một project Django, một PostgreSQL schema logic, mỗi người có database local riêng. Không chia thành microservices hay năm website.

### 4.0. Công nghệ Backend, Frontend và Database

| Nhóm | Công nghệ thống nhất | Phạm vi sử dụng |
|---|---|---|
| Backend | Python 3.13 + Django 5.2 LTS | MVT, Django ORM, Authentication, Forms, Service Layer, Django TestCase |
| Frontend | HTML5, CSS3, Vanilla JavaScript, Bootstrap 5.3 | Django Templates, Bootstrap Grid, responsive; không dùng React trong phiên bản đầu |
| Database | PostgreSQL 17 + Psycopg 3 | Django Models, Migration, pgAdmin 4, giao dịch và ràng buộc dữ liệu |
| Biểu đồ | Chart.js 4.x | Dashboard và thống kê |
| Lịch | FullCalendar 6.x (Standard) | Hiển thị lịch tuần, tương tác lịch học và lịch tiếp nhận |
| Nhận diện | Be Vietnam Pro, Lucide Icons | Typography và icon thống nhất theo mục 7 |

Chọn Django thay vì Flask/FastAPI vì có sẵn xác thực, ORM, migration và template; phù hợp nhóm phát triển full-stack trên một hệ thống. Chart.js và FullCalendar là thư viện bổ sung, khóa phiên bản sau khi kiểm tra tương thích; không sử dụng tính năng trả phí làm điều kiện bắt buộc.

### 4.0.1. Chuẩn phiên bản và thư viện

|Thư viện|Dải phiên bản baseline|Mục đích|
|-|-|-|
|Django|>=5.2,<5.3|Framework|
|psycopg[binary]|>=3.3,<3.4|Kết nối PostgreSQL|
|openpyxl|==3.1.5|Đọc Excel .xlsx|
|icalendar|>=6,<8|Đọc ICS|
|Pillow|>=12,<13|Kiểm tra ảnh tải lên|
|python-dotenv|>=1,<2|Đọc biến môi trường local|
|tzdata|>=2025.2|Dữ liệu múi giờ trên Windows|

Các dải trên là lựa chọn tương thích mục tiêu, không phải danh sách phiên bản mới nhất hoặc đã được cài thử. Khi khởi tạo, cài bản vá ổn định còn hỗ trợ trong dải, chạy `python -m pip check`, migration và test, rồi cố định phiên bản chính xác của toàn bộ phụ thuộc trong `requirements.txt` (bao gồm phụ thuộc gián tiếp). Mọi thành viên dùng cùng bản khóa. Không tự nâng major version. Bootstrap dùng một phiên bản CSS/JS thống nhất. Python và PostgreSQL dùng bản vá mới nhất khả dụng trong dòng đã chọn; ghi số phiên bản thực tế vào README.

Nguồn kiểm tra nền tảng: [Django 5.2](https://docs.djangoproject.com/en/5.2/releases/5.2/), [Python lifecycle](https://devguide.python.org/versions/), [PostgreSQL versioning](https://www.postgresql.org/support/versioning/), [Bootstrap 5.3.9](https://blog.getbootstrap.com/2026/11/11/bootstrap-5-3-9/), [openpyxl](https://pypi.org/project/openpyxl/).

```mermaid
flowchart TD
    U[Trình duyệt] --> T[Django Templates và Static]
    T --> V[URLs / Views / Forms / Permissions]
    V --> S[Services và nghiệp vụ theo app]
    S --> O[Models / Django ORM]
    O --> P[(PostgreSQL)]
    C[Core dùng chung] --> V
    C --> S
```

### 4.1 Cấu trúc thư mục đề xuất

```text
TKLTW/
├── config/                 # settings, URL gốc, WSGI, ASGI
├── core/                   # BaseModel, mixins, validators, constants
├── apps/
│   ├── accounts/           # xác thực, tài khoản, quyền
│   ├── students/           # hồ sơ sinh viên
│   ├── companies/          # hồ sơ doanh nghiệp
│   ├── catalogs/           # danh mục
│   ├── opportunities/      # tin học việc
│   ├── search/             # tìm kiếm, lọc, yêu thích
│   ├── schedules/          # lịch và thời gian
│   ├── matching/           # ghép phù hợp
│   ├── applications/       # ứng tuyển
│   ├── messaging/          # trao đổi
│   ├── interviews/         # phỏng vấn
│   ├── progress/           # nhật ký, đánh giá
│   ├── notifications/      # thông báo
│   ├── moderation/         # xác minh, kiểm duyệt, vi phạm
│   └── dashboard/          # thống kê quản trị
├── templates/
│   ├── layouts/            # base, public, student, employer, admin
│   └── components/         # navbar, sidebar, card, modal, pagination
├── static/                 # tokens.css, base.css, components.css, responsive.css
├── docs/                   # hợp đồng dữ liệu, ADR, UI, test plan
├── manage.py
├── requirements.txt
├── .env.example
├── README.md
├── ROADMAP.md
└── PHAN_CONG_NHIEM_VU_INTERNDN.md
```

Mỗi app có `models.py`, `views.py`, `urls.py`, `forms.py`, `services.py`, `migrations/`, `tests/`, template theo namespace khi cần. Đây là cấu trúc mục tiêu, không phải khẳng định thư mục đã tồn tại.

### 4.2 Nền tảng dùng chung và kế thừa

|Thành phần|Người điều phối|Quy tắc|
|-|-|-|
|config, core, BaseModel|Văn Bảo|Cấu hình chung, timestamp, constants; không sao chép lớp cơ sở vào từng app|
|CustomUser, xác thực và permission|Minh Hiếu + Văn Bảo|Chốt `AUTH_USER_MODEL` trước migration đầu tiên; FK dùng `settings.AUTH_USER_MODEL`|
|Layout, CSS tokens, components|Gia Bảo|Một bộ template chung; app kế thừa bằng `{% extends %}` và `{% include %}`|
|Dữ liệu danh mục, schema nghiệp vụ|Gia Bảo + chủ sở hữu model|Dùng danh mục chung, không tạo trùng bảng|
|Service thông báo|Thu An|Các app khác gọi hợp đồng service khi cần thông báo|
|Đối chiếu lịch và matching|Văn Bảo|Search và applications gọi service, không sao chép thuật toán|

Đề xuất dùng `BaseModel` dạng abstract khi cần, mixin quyền theo vai trò/quyền sở hữu, validator file, phân trang và thông báo lỗi thống nhất. Mọi quyền truy cập phải kiểm tra ở server, không chỉ ẩn nút trên giao diện.

## 5. Phân công và hợp đồng phối hợp

Giữ nguyên file phân công chi tiết. Kiểm tra phần bảng tổng hợp của file hiện có: 93 mã duy nhất, phủ đủ MD001–MD093, không trùng.

|Thành viên|Phạm vi module|App sở hữu|Số MD|
|-|-|-|-|
|Lê Văn Bảo|MD032–045, MD052–057|schedules, matching; config/core|20|
|Quách Hoàng Thu An|MD060–074|applications, messaging, interviews, progress, notifications|15|
|Nguyễn Văn Minh Huy|MD020–030, MD046–051, MD058|opportunities, search|18|
|Nguyễn Hồng Gia Bảo|MD004–005, MD007–014, MD016–018, MD059, MD088–090|students, companies, catalogs; UI dùng chung|17|
|Nguyễn Đình Minh Hiếu|MD001–003, MD006, MD015, MD019, MD031, MD075–087, MD091–093|accounts, moderation, dashboard|23|

### 5.0. Roles & Responsibilities

| Thành viên | Vai trò | Trách nhiệm chính |
|---|---|---|
| Lê Văn Bảo | Project Manager & Technical Lead | Điều phối Sprint, kiến trúc, core/config, lịch và Matching, tích hợp tổng thể |
| Quách Hoàng Thu An | Full-stack Developer | Ứng tuyển, tin nhắn, phỏng vấn, nhật ký, thông báo |
| Nguyễn Văn Minh Huy | Full-stack Developer & Database Architect | Tin học việc, tìm kiếm, bộ lọc; điều phối thiết kế CSDL với chủ model |
| Nguyễn Hồng Gia Bảo | Full-stack Developer & UI/UX Lead | Hồ sơ, danh mục, Design System, template và component chung |
| Nguyễn Đình Minh Hiếu | Full-stack Developer & QA Lead | Tài khoản, xác thực, phân quyền, kiểm duyệt, dashboard quản trị; điều phối kiểm thử |

Mỗi thành viên chịu trách nhiệm frontend, backend, migration (nếu có) và test của module được giao. Vai trò điều phối không thay đổi quyền sở hữu MD trong bảng trên. PostgreSQL local riêng từng người, cùng schema và migration; thiết kế hướng tới 3NF, ngoại lệ phải có lý do nghiệp vụ.

### 5.1. Ranh giới dữ liệu đề xuất

|Chủ sở hữu|Model/khái niệm cần chốt (tên kỹ thuật đề xuất)|Bên sử dụng|
|-|-|-|
|Minh Hiếu|User, vai trò, trạng thái tài khoản, quyết định kiểm duyệt|Tất cả app|
|Gia Bảo|StudentProfile, CompanyProfile, Skill, StudentSkill, Preference, danh mục|Huy, Văn Bảo, Thu An, Hiếu|
|Minh Huy|Opportunity, OpportunityRequirement, Favorite|Văn Bảo, Thu An, Hiếu|
|Văn Bảo|StudentSchedule, Availability, WorkSchedule, kết quả matching|Huy, Thu An, Gia Bảo|
|Thu An|Application, ApplicationHistory, Interview, Message, Progress, Notification|Hiếu, Văn Bảo|

Bảng này xác định ranh giới sở hữu; schema baseline ở mục 6 là căn cứ triển khai, cần kiểm chứng migration và nghiệm thu trước khi phát triển song song. Đặc biệt MD027 và MD042 cần thống nhất nơi lưu thời gian tiếp nhận; MD022 và MD083 dùng chung trạng thái tin; MD016 và MD078 dùng chung hồ sơ xác minh; MD052/055 và MD056 dùng chung kết quả điểm; MD063 và MD070 dùng chung sự kiện đổi trạng thái.

### 5.2. Cách phát triển độc lập

* Thống nhất model/interface tối thiểu trước; dùng fixture và mock service đúng hợp đồng để chạy app khi chức năng khác chưa xong.
* Mỗi app có URL namespace riêng, template riêng, test riêng; không tự sửa model hoặc migration của app khác.
* Thay đổi hợp đồng phải ghi yêu cầu thay đổi, thông báo người sở hữu, cập nhật tài liệu và kiểm thử liên quan trước tích hợp.
* Thay đổi config, dependency, template chung hoặc dữ liệu danh mục cần phối hợp người phụ trách; không ghi đè file chung.
* Từng module phải có chủ sở hữu rõ ràng; người review có thể khác người lập trình. Không lấy số module làm thước đo duy nhất về khối lượng.

## 6. Thiết kế cơ sở dữ liệu PostgreSQL — baseline triển khai

Mục 6 báo cáo có 17 bảng. Đây là thiết kế nền tảng, chưa đủ để mặc định triển khai tất cả 93 module. Thiết kế mở rộng dưới đây là quyết định kỹ thuật mới, giữ nguyên nghiệp vụ và mã MD trong báo cáo; không phải ERD gốc của báo cáo.

|Vấn đề đã nhận diện từ mục 2, 4, 6|Hành động cần thực hiện|
|-|-|
|NGUOI_DUNG.MatKhau là INT; Email chưa ghi UNIQUE; thiếu SĐT|Dùng hệ xác thực Django lưu hash, thống nhất email/SĐT duy nhất và trạng thái|
|DOANH_NGHIEP.MaSoThue là INT, thiếu trường hồ sơ pháp lý|Xem xét VARCHAR, minh chứng, thông tin liên hệ, trạng thái xác minh|
|KY_NANG gắn MaSV, thiếu mức thành thạo và danh mục dùng chung|Thiết kế danh mục + liên kết kỹ năng sinh viên và yêu cầu tin|
|LICH_HOC và CA_LAM_VIEC mới có thứ/giờ|Bổ sung hoặc quy định phạm vi ngày, lịch bận/rảnh, ngoại lệ và thời lượng|
|TIN_TUYEN_DUNG thiếu một số trường FR-14–17|Chốt mô tả, thời gian, địa điểm, hình thức, quyền lợi, số lượng, trạng thái|
|DON_UNG_TUYEN, LICH_PHONG_VAN, NHAT_KY_HOC_VIEC chưa đủ nghiệp vụ|Chốt CV/hồ sơ nộp, lịch sử, trạng thái, nhận xét, kết quả học việc|
|Chưa đủ cấu trúc OTP, thông báo, phản hồi đề xuất và kiểm duyệt|Chốt cách lưu hoặc tính động; không nhất thiết mỗi nghiệp vụ có một bảng|
|Mục 3.1 và 5.1 dùng ENT khác nghĩa|Chuẩn hóa hệ mã hoặc lập bảng ánh xạ, không âm thầm đổi mã báo cáo|
|IPO nhiều trường còn tổng quát|Bổ sung schema input/output, ngoại lệ, điều kiện và test theo module|

### 6.1. Quy ước và data dictionary

Tên model tiếng Anh, cột snake_case; mỗi model có PK `id BIGINT` tự sinh, trừ bảng liên kết nếu có khóa riêng theo Django. FK ghi `→Model`, `!` là bắt buộc, `?` là nullable, UQ là unique, CK là check. Mặc định FK bắt buộc trừ khi có `?`. Chuỗi ngắn VARCHAR(150), email VARCHAR(254), số điện thoại VARCHAR(20), mã số thuế VARCHAR(20), nội dung TEXT, tiền NUMERIC(15,2), thời lượng phút INTEGER, ngày DATE, giờ TIME, thời điểm TIMESTAMPTZ (Django DateTimeField, USE_TZ=True, Asia/Ho_Chi_Minh). Enum dùng TextChoices và CheckConstraint. File lưu đường dẫn tương đối, không nhúng binary vào bảng. Model nghiệp vụ có created_at/updated_at; default thời điểm hiện tại. Bảng Django auth/permission/session do framework quản lý.

|App / Model|Trường nghiệp vụ chính (ngoài PK, timestamps)|Ràng buộc và quan hệ|MD|
|-|-|-|-|
|accounts.User|email!, phone?, password(hash), role, status, is_active, is_staff, verified_at?|email chuẩn hóa UQ; phone UQ khi có; role STUDENT/EMPLOYER/ADMIN; status PENDING/ACTIVE/LOCKED|001–003,006,015,019,075,079,081–082|
|accounts.VerificationToken|user→User, purpose, token_hash, expires_at, attempts, used_at?|OTP một lần, 5 phút, tối đa 5 lần thử; giới hạn tần suất|002–003,006|
|catalogs.School|name, address?|UQ name|090|
|catalogs.Major|school→School, name|UQ(school,name)|090|
|catalogs.Position|name, field|UQ(field,name)|088|
|catalogs.Skill|name, category|UQ(category,name)|089|
|students.StudentProfile|user→User, full_name, major→Major?, year?, avatar?, bio?|UQ user; year > 0 khi có|004–005|
|students.StudentCV|student→StudentProfile, title, file, is_current|tối đa một CV hiện hành/sinh viên; file PDF|060, hồ sơ mục 1|
|students.Certificate|student→StudentProfile, name, issuer, issue_date?, serial?, evidence?, status, reviewed_by→User?, reviewed_at?, review_note?|trạng thái PENDING/VERIFIED/REJECTED|007–009,076|
|students.StudentSkill|student→StudentProfile, skill→Skill, level, evidence?|UQ(student,skill); level 1–5|010–011|
|students.Preference|student→StudentProfile, position→Position?, mode?, location?|ít nhất một tiêu chí có giá trị|012–014|
|companies.CompanyProfile|user→User, name, tax_code, description?, field, address, logo?, contact_name, contact_title?, contact_email, contact_phone?, status|UQ user, tax_code; status PENDING/VERIFIED/REJECTED|015–018,059,078|
|companies.LegalDocument|company→CompanyProfile, license_no, issue_date?, file, status, reviewed_by→User?, reviewed_at?, review_note?|lưu hồ sơ kiểm duyệt, không công khai file|016,078|
|opportunities.Opportunity|company→CompanyProfile, position→Position, title, description, location, mode, slots, start_date?, end_date?, hours_per_week, deadline?, benefits?, conditions?, allowance?, status, published_at?|slots > 0; hours 1–168; end >= start; allowance >= 0 nếu có|020–030,058,083–085|
|opportunities.OpportunityRequirement|opportunity→Opportunity, skill→Skill, min_level, required|UQ(opportunity,skill); level 1–5|026|
|search.Favorite|student→StudentProfile, opportunity→Opportunity|UQ(student,opportunity)|048|
|schedules.StudentSchedule|student→StudentProfile, subject?, weekday, start_time, end_time, valid_from, valid_to|weekday 0–6; start < end; valid_from <= valid_to; không trùng bản ghi|032–035|
|schedules.Availability|student→StudentProfile, kind BUSY/FREE, weekday, start_time, end_time, valid_from, valid_to|kiểm tra tương tự lịch học|036–037|
|schedules.StudentWorkPreference|student→StudentProfile, max_hours_per_week, available_from, available_to|UQ student; hours 1–168; khoảng ngày hợp lệ|038–039|
|schedules.WorkSchedule|opportunity→Opportunity, weekday, start_time, end_time, valid_from, valid_to, mandatory|ca bắt buộc/tùy chọn; kiểm tra giờ và ngày|041–042|
|matching.RecommendationFeedback|student→StudentProfile, opportunity→Opportunity, action INTERESTED/SKIPPED|UQ(student,opportunity)|054|
|applications.Application|student→StudentProfile, opportunity→Opportunity, cv_file_snapshot?, cover_note?, status, submitted_at|UQ(student,opportunity); lưu bản CV nộp cố định, không phụ thuộc bản CV hiện hành|060–062,068–070|
|applications.ApplicationHistory|application→Application, from_status?, to_status, actor→User, reason?|append-only; cập nhật trong cùng giao dịch với đơn|062,070|
|messaging.Message|application→Application, sender→User, recipient→User, body, read_at?|sender khác recipient; hai bên phải thuộc đơn|064,071|
|interviews.Interview|application→Application, starts_at, ends_at, mode, location_or_link, status|start < end; PENDING/CONFIRMED/DECLINED/CANCELLED/COMPLETED|065,072|
|progress.Progress|application→Application, report_date, content, progress_percent|chỉ đơn đang học việc; 0–100|066|
|progress.Evaluation|application→Application, progress→Progress?, reviewer→User, comment, score?, is_final|score 0–100 nếu có; tối đa một đánh giá cuối/đơn|067,073–074|
|notifications.Notification|recipient→User, type, title, body, target_url?, read_at?|chỉ người nhận đọc; index(recipient,read_at)|063|
|moderation.Report|reporter→User, target_user→User?, target_opportunity→Opportunity?, title, reason, evidence?, status, assigned_to→User?, resolution?, resolved_at?|đúng một đối tượng bị báo cáo; OPEN/IN_REVIEW/RESOLVED/REJECTED|077,080,086–087|
|moderation.AuditLog|actor→User?, action, target_type, target_id, reason?, metadata JSONB|append-only; không lưu mật khẩu/OTP/bí mật|075–087|

Tổng **30 model nghiệp vụ** theo baseline trên (không tính bảng framework). Matching score và kết quả đối chiếu được tính động, không tạo bảng điểm dư thừa; dashboard thống kê truy vấn các bảng nguồn. Các mã trong cột MD là liên hệ nghiệp vụ, không thay đổi chủ sở hữu nhiệm vụ. Quyền quản trị chi tiết tận dụng Django Group/Permission.

### 6.2. ERD logic

```mermaid
erDiagram
    USER ||--o| STUDENT_PROFILE : owns
    USER ||--o| COMPANY_PROFILE : owns
    USER ||--o{ VERIFICATION_TOKEN : verifies
    SCHOOL ||--o{ MAJOR : has
    MAJOR o|--o{ STUDENT_PROFILE : studies
    STUDENT_PROFILE ||--o{ STUDENT_CV : uploads
    STUDENT_PROFILE ||--o{ CERTIFICATE : holds
    STUDENT_PROFILE ||--o{ STUDENT_SKILL : has
    SKILL ||--o{ STUDENT_SKILL : classifies
    STUDENT_PROFILE ||--o{ PREFERENCE : declares
    COMPANY_PROFILE ||--o{ LEGAL_DOCUMENT : submits
    COMPANY_PROFILE ||--o{ OPPORTUNITY : posts
    POSITION ||--o{ OPPORTUNITY : classifies
    OPPORTUNITY ||--o{ OPPORTUNITY_REQUIREMENT : needs
    SKILL ||--o{ OPPORTUNITY_REQUIREMENT : references
    STUDENT_PROFILE ||--o{ STUDENT_SCHEDULE : studies
    STUDENT_PROFILE ||--o{ AVAILABILITY : declares
    STUDENT_PROFILE ||--o| STUDENT_WORK_PREFERENCE : limits
    OPPORTUNITY ||--o{ WORK_SCHEDULE : schedules
    STUDENT_PROFILE ||--o{ FAVORITE : saves
    OPPORTUNITY ||--o{ FAVORITE : saved
    STUDENT_PROFILE ||--o{ RECOMMENDATION_FEEDBACK : responds
    OPPORTUNITY ||--o{ RECOMMENDATION_FEEDBACK : receives
    STUDENT_PROFILE ||--o{ APPLICATION : submits
    OPPORTUNITY ||--o{ APPLICATION : receives
    APPLICATION ||--o{ APPLICATION_HISTORY : tracks
    APPLICATION ||--o{ MESSAGE : exchanges
    APPLICATION ||--o{ INTERVIEW : schedules
    APPLICATION ||--o{ PROGRESS : records
    APPLICATION ||--o{ EVALUATION : evaluates
    USER ||--o{ NOTIFICATION : receives
    USER ||--o{ REPORT : reports
    USER o|--o{ AUDIT_LOG : acts
```

ERD rút gọn chỉ thể hiện quan hệ chủ đạo; các FK phụ và nullable theo data dictionary. Ánh xạ 17 bảng gốc: NGUOI_DUNG→User; SINH_VIEN→StudentProfile; DOANH_NGHIEP→CompanyProfile; TRUONG_HOC→School; CHUC_DANH→Position; TIN_TUYEN_DUNG→Opportunity; CA_LAM_VIEC→WorkSchedule; LICH_HOC→StudentSchedule; DON_UNG_TUYEN→Application; KHIEU_NAI→Report; KY_NANG→Skill+StudentSkill; BANG_CAP→Certificate; NGUYEN_VONG→Preference; YEU_THICH→Favorite; TIN_NHAN→Message; LICH_PHONG_VAN→Interview; NHAT_KY_HOC_VIEC→Progress. Các model khác bổ sung để đáp ứng FR/MD. Không đổi mã nghiệp vụ trong báo cáo.

### 6.3. Quy tắc trạng thái, toàn vẹn và bảo mật

* Tin: DRAFT → PENDING → PUBLISHED hoặc REJECTED; PUBLISHED ↔ PAUSED; PUBLISHED/PAUSED → CLOSED hoặc EXPIRED; Admin có thể chuyển REMOVED. Tin bị từ chối/chỉnh sửa nội dung quan trọng phải gửi duyệt lại. Chỉ tin PUBLISHED còn hạn của doanh nghiệp VERIFIED và tài khoản ACTIVE mới công khai/nhận đơn.
* Đơn: SUBMITTED → REVIEWING → INTERVIEW hoặc OFFERED hoặc REJECTED; INTERVIEW → OFFERED/REJECTED; OFFERED → ACCEPTED hoặc WITHDRAWN; ACCEPTED → IN_PROGRESS → COMPLETED. Sinh viên được rút trước IN_PROGRESS; sau đó hủy học việc phải có lý do và xác nhận quản trị (CANCELLED). Không nộp trùng, không nộp lại cùng tin ở phiên bản đầu. Chỉ các bên có quyền được chuyển trạng thái; chấp nhận đề nghị do sinh viên thực hiện; doanh nghiệp xác nhận hoàn thành. Mỗi lần đổi trạng thái ghi lịch sử và thông báo trong giao dịch.
* Dùng PROTECT cho dữ liệu nghiệp vụ đã được tham chiếu; tài khoản/tin/đơn có lịch sử không xóa vật lý mà đổi trạng thái. CASCADE chỉ cho dữ liệu phụ khi xóa hợp lệ bản ghi cha chưa có lịch sử; SET_NULL cho người xử lý audit khi chính sách cho phép. Danh mục đã được sử dụng không xóa. Dùng index cho tin(status,deadline), đơn(opportunity,status), lịch(student,weekday), thông báo(recipient,read_at). Tránh N+1 bằng select_related/prefetch_related.
* Chuẩn hóa dữ liệu, kiểm tra quyền sở hữu phía server, khóa giao dịch khi cập nhật số chỗ hoặc trạng thái đồng thời. Password dùng cơ chế băm của Django, không lưu rõ. CV và giấy phép riêng tư; kiểm tra quyền tải xuống.
* Data dictionary là baseline thiết kế, chưa phải migration đã chạy. Nghiệm thu: migrate từ database trống, kiểm tra unique/check/FK, test xóa và rollback; xác nhận thiết kế trước khi các app phụ thuộc bắt đầu. Mã đối tượng ENT ở mục 3 và 5 của báo cáo có nghĩa khác nhau; ghi rõ phạm vi khi truy vết, không tự đổi mã.

## 7. Thiết kế UI/UX thống nhất

### 7.1. Nguồn tham khảo và định hướng

|Website|Đặc điểm từ file phân tích|Áp dụng vào InternDN|
|-|-|-|
|ITviec|Tìm kiếm nổi bật, lọc theo chuyên môn, danh sách/chi tiết hai cột|Tìm kiếm và chi tiết tin|
|TopCV|Hồ sơ/CV, bộ lọc, quản lý tuyển dụng|Hồ sơ sinh viên và dashboard doanh nghiệp|
|Welcome to the Jungle|Header nổi, typography lớn, modular grid, hình ảnh môi trường làm việc|Trang chủ, hồ sơ doanh nghiệp|
|Wellfound|Khoảng trắng, ít màu, phân luồng theo vai trò, thẻ gợi ý|Phong cách tổng thể, đăng ký, matching|
|Handshake|Hero mạnh, CTA tương phản, hành trình sinh viên|Landing page, điều hướng sinh viên|

Nguồn là năm file Word của nhóm, không phải kết quả kiểm định trực tiếp website hiện tại. Riêng tài liệu TopCV mô tả màu cam trong văn bản nhưng ảnh minh họa thiên xanh lá; kế hoạch không lấy mô tả màu đó làm chuẩn thương hiệu.

**Phong cách thống nhất:** Modern Minimalism × Premium Editorial. Slogan: *Khởi đầu đúng hướng. Vươn xa sự nghiệp.* Giao diện sáng, ít màu, typography rõ, không lạm dụng gradient, shadow hoặc banner. Dashboard ưu tiên hiệu quả thao tác.

### 7.2. Design System — chuẩn triển khai

|Token|Màu/giá trị|Công dụng|
|-|-|-|
|`--color-ink`|`#111827`|Navy gần đen, chữ, sidebar|
|`--color-primary`|`#047857`|Emerald, CTA và điểm nhấn|
|`--color-surface`|`#FFFFFF`|Nền card và trang|
|`--color-bg`|`#F7F8F5`|Trắng ngà, nền phụ|
|`--color-muted`|`#64748B`|Chữ phụ|
|`--color-border`|`#E2E8F0`|Đường viền|
|`--color-success`|`#15803D`|Thành công|
|`--color-warning`|`#B45309`|Chờ xử lý|
|`--color-danger`|`#B91C1C`|Lỗi/từ chối|

Báo cáo mục 1.3.2 đề xuất xanh dương `#2563EB`; baseline v2 chọn emerald thay cho xanh dương để nhất quán với mockup. Font Be Vietnam Pro (fallback sans-serif), hero 56–64px, section 32–40px, card 18–20px, body 15–16px, caption 12–14px. Desktop 1440px, nội dung tối đa 1280px, mobile 390px; grid 12 cột, khoảng cách section 80–120px, card 24px, radius 12–16px, CTA cao tối thiểu 48px theo thiết kế mục tiêu. Dùng Lucide Icons, hiệu ứng ngắn 150–250ms; hỗ trợ focus, keyboard, label form, thông báo trạng thái bằng cả chữ lẫn màu.

### 7.3. Mockup màn hình trọng tâm

Hình dưới đây là mockup tĩnh được dựng riêng từ định hướng đã trao đổi, không phải ảnh chụp sản phẩm chạy thật. Các tên, tỷ lệ, lịch và số liệu đều minh họa. Font trong hình dùng font hệ thống thay thế; khi code sử dụng font đã chốt. Hình không phải bộ Figma hay thiết kế đầy đủ tất cả trạng thái của 93 module.

#### 01 — Trang chủ công khai

![Trang chủ InternDN](ui/01-home.png)

Header, hero, CTA tìm cơ hội, lối vào doanh nghiệp, thanh tìm kiếm, thẻ cơ hội. Bản triển khai có thể bổ sung khối doanh nghiệp xác minh, hướng dẫn sử dụng và footer. Gia Bảo phụ trách layout chung, Huy cung cấp dữ liệu cơ hội. Không hiển thị điểm cá nhân hóa khi chưa có đủ hồ sơ.

#### 02 — Tìm kiếm và chi tiết cơ hội

![Tìm kiếm và chi tiết cơ hội](ui/02-search.png)

Bộ lọc theo kỹ năng, lĩnh vực, thời gian, hình thức, địa điểm; danh sách trái, chi tiết phải; CTA ứng tuyển, lưu yêu thích; điểm phù hợp và phân rã khi đủ dữ liệu. Huy MD046–051, MD058; Văn Bảo MD052–057; Gia Bảo MD059; Thu An MD060. Mobile chuyển danh sách/chi tiết thành hai màn hình, bộ lọc dạng drawer.

#### 03 — Đăng nhập, đăng ký và xác thực

![Đăng nhập InternDN](ui/03-login.png)

Tách luồng sinh viên/doanh nghiệp ở cấp giao diện, dùng xác thực chung. Có form đăng ký, OTP, quên/đổi mật khẩu và trạng thái lỗi. Admin đăng nhập riêng, không tự đăng ký công khai. Minh Hiếu MD001–003, MD006, MD015, MD019.

#### 04 — Không gian sinh viên

![Dashboard sinh viên](ui/04-student.png)

Tổng quan hồ sơ, gợi ý, ứng tuyển và lịch sắp tới. Các số liệu tổng hợp phải lấy từ service của app sở hữu. Dashboard sinh viên là đề xuất bố cục tổng hợp, không tạo thêm mã MD mới; Gia Bảo điều phối layout, phối hợp Bảo và An.

#### 05 — Thời khóa biểu và đối chiếu lịch

![Thời khóa biểu](ui/05-schedule.png)

Lịch tuần, import Excel/ICS, xem trước trước khi lưu, thêm/sửa/xóa, giờ bận/rảnh, số giờ học việc và cảnh báo trùng lịch. Văn Bảo MD032–045. Các số giờ và kết quả hình chỉ minh họa; không dùng làm dữ liệu kiểm thử chuẩn.

#### 06 — Hồ sơ sinh viên

![Hồ sơ sinh viên](ui/06-profile.png)

Thông tin cá nhân, kỹ năng, CV, nguyện vọng, bằng cấp/chứng chỉ và minh chứng. Gia Bảo MD004–005, MD007–014; Hiếu MD076 xác minh. Quản lý CV được nhắc trong mục 1 và FR-35; Gia Bảo quản lý CV trong hồ sơ, Thu An sử dụng bản snapshot khi nộp đơn MD060, không tạo mã MD mới.

#### 07 — Theo dõi ứng tuyển

![Theo dõi ứng tuyển](ui/07-applications.png)

Danh sách đơn, bộ lọc trạng thái, tiến trình, xác nhận lịch phỏng vấn, thông báo, hủy đơn theo điều kiện. Thu An MD060–074; mở rộng sang hội thoại và nhật ký trong cùng layout. Trạng thái minh họa không thay cho quy tắc trạng thái ở mục 6.

#### 08 — Dashboard doanh nghiệp

![Dashboard doanh nghiệp](ui/08-employer.png)

Tin đang đăng, ứng viên, lịch tiếp nhận, phỏng vấn và học việc; bảng ứng viên có điểm phù hợp, CTA xem hồ sơ. Huy cung cấp dữ liệu tin, An ứng tuyển/phỏng vấn/tiến độ, Văn Bảo điểm phù hợp và lịch; Gia Bảo điều phối layout doanh nghiệp. Dashboard tổng hợp là đề xuất UI, chưa có mã riêng trong báo cáo.

#### 09 — Dashboard Admin

![Dashboard Admin](ui/09-admin.png)

Quản lý người dùng, doanh nghiệp, kiểm duyệt, vi phạm, danh mục, phân quyền, thống kê. Dùng danh sách ưu tiên và bảng dữ liệu; không công khai giấy tờ pháp lý hay thông tin nhạy cảm. Hiếu MD031, MD075–087, MD091–093; Gia Bảo MD088–090.

#### 10 — Hồ sơ doanh nghiệp công khai

![Hồ sơ doanh nghiệp](ui/10-company.png)

Hiển thị thông tin được phép công khai, trạng thái xác minh, lĩnh vực, địa điểm, cơ hội đang tuyển. Gia Bảo MD016–018, MD059; Huy cung cấp tin. Ảnh văn phòng thật là hướng mở rộng từ Welcome to the Jungle, không mặc định bổ sung album/video ngoài phạm vi hiện tại.

#### 11 — Tạo tin học việc

![Tạo tin học việc](ui/11-create-job.png)

Wizard gồm thông tin, yêu cầu, lịch, xem trước; lưu nháp và gửi kiểm duyệt. Huy MD020–030; Bảo MD041–042; Hiếu MD083–085. Chỉ công khai tin đáp ứng điều kiện kiểm duyệt và trạng thái.

### 7.4. Responsive và trạng thái giao diện

* Desktop: danh sách/chi tiết hai cột, dashboard sidebar; tablet giảm cột; mobile một cột, menu thu gọn, bộ lọc dạng drawer, CTA không che nội dung.
* Các màn hình phải thiết kế loading, empty, lỗi, thành công, mất quyền, dữ liệu thiếu, xác nhận xóa/hủy và trạng thái đang xử lý.
* Không tạo điểm phù hợp giả khi thiếu dữ liệu; hiển thị lý do và CTA hoàn thiện hồ sơ. Không dùng số liệu demo như số liệu thật.
* Component chung: header, footer, sidebar, job/company card, matching score, form field, status badge, pagination, modal, empty state, alert. Mỗi app tái sử dụng component thay vì tự làm lại.

## 8. Roadmap theo giai đoạn và cổng nghiệm thu

**Kế hoạch nội bộ: 8 tuần kể từ ngày T0 (ngày nhóm chính thức bắt đầu lập trình).** Deadline mục tiêu là cuối tuần 8, tức T0 + 55 ngày nếu T0 là ngày 1. Không phải hạn nộp của giảng viên. Khi có ngày nộp chính thức, trưởng nhóm đối chiếu năng lực 5 thành viên, điều chỉnh T0 hoặc tiến độ; không mặc định rằng lịch này khả thi nếu chưa ước lượng công sức. Tuần 8 dành cho dự phòng và bàn giao.

|Giai đoạn|Thời gian|Chủ trì|Đầu ra bắt buộc|
|-|-|-|-|
|0 — Alignment|Tuần 1, ngày 1–2|Văn Bảo, cả nhóm|Baseline scope, ERD, hợp đồng dữ liệu, UI tokens, backlog|
|1 — Foundation|Tuần 1, ngày 3–7|Bảo + Hiếu + Gia Bảo|Django project, CustomUser, migration sạch, layout, fixture và môi trường local|
|2 — Core|Tuần 2–3|Chủ app|Tài khoản, hồ sơ, danh mục, tin, kiểm duyệt, lịch; model/form/view/service/test|
|3 — Business|Tuần 4–5|Huy + Bảo + An, phối hợp Hiếu/Gia Bảo|Search, import/đối chiếu lịch, matching, ứng tuyển, tin nhắn, phỏng vấn|
|4 — Completion|Tuần 6|An + Hiếu + các chủ app|Nhật ký, đánh giá, vi phạm, thống kê, thông báo; đủ phạm vi 93 MD|
|5 — Integration & QA|Tuần 7|Bảo điều phối, tất cả kiểm thử|Test toàn luồng, ma trận FR/MD–test, sửa lỗi chặn nghiệm thu|
|6 — Release & bàn giao|Tuần 8|Cả nhóm|Dự phòng sửa lỗi, hướng dẫn cài đặt, dữ liệu giả lập, demo và bàn giao|

Mỗi tuần họp đầu tuần để xác định mục tiêu, cuối tuần demo sản phẩm chạy được. Nếu cổng nền tảng chưa đạt, không bắt đầu phần phụ thuộc; các thành viên có thể làm UI và unit test bằng fixture. Ưu tiên FR/MD cao trước nhưng không bỏ module ưu tiên thấp khỏi phạm vi cuối cùng.

### 8.1. Milestones & Sprints — checklist thực hiện

Các checklist dưới đây là kế hoạch, chưa đánh dấu hoàn thành. Mỗi Sprint áp dụng thêm DoD chung tại mục 10; phạm vi MD theo mục 5.

#### Sprint 1 — Foundation (Tuần 1, gồm Alignment và Foundation)

- [ ] Thống nhất phạm vi FR/MD, ERD, Data Dictionary và hợp đồng service.
- [ ] Khởi tạo Django, venv, cấu hình PostgreSQL và khóa phụ thuộc.
- [ ] Chốt CustomUser và AUTH_USER_MODEL trước migration đầu tiên; xây BaseModel và phân quyền.
- [ ] Khởi tạo 15 app, URL namespace và cấu trúc test.
- [ ] Xây Design System, base template, header, footer, sidebar và component chung.
- [ ] Tạo fixture dữ liệu mẫu và hướng dẫn khởi chạy local.

**Definition of Done:** Cả 5 thành viên chạy được dự án; migrate từ database trống thành công; test nền tảng đạt; hợp đồng dữ liệu và layout chung được thống nhất.

#### Sprint 2 — Core Modules (Tuần 2–3)

- [ ] Đăng ký, đăng nhập, OTP, khôi phục mật khẩu và phân quyền.
- [ ] Quản lý hồ sơ sinh viên, CV, kỹ năng, chứng chỉ, nguyện vọng.
- [ ] Quản lý hồ sơ doanh nghiệp, giấy phép và xác minh.
- [ ] Quản lý danh mục, tạo tin, lưu nháp, gửi duyệt và kiểm duyệt.
- [ ] Quản lý lịch học, lịch bận/rảnh, lịch tiếp nhận và import Excel/ICS có preview.

**Definition of Done:** CRUD và validation hoạt động; dữ liệu lưu PostgreSQL; quyền sở hữu được kiểm tra; tin chỉ công khai đúng điều kiện; import xử lý tệp lỗi và trùng dữ liệu.

#### Sprint 3 — Business Logic (Tuần 4–5)

- [ ] Tìm kiếm, lọc, phân trang, xem chi tiết và lưu yêu thích.
- [ ] Đối chiếu lịch, phát hiện xung đột, tính Matching v1 và giải thích điểm.
- [ ] Gợi ý cơ hội phù hợp và lưu phản hồi đề xuất.
- [ ] Nộp hồ sơ, xét duyệt ứng viên và cập nhật trạng thái.
- [ ] Tin nhắn, tạo và xác nhận lịch phỏng vấn.

**Definition of Done:** Luồng tìm kiếm đến phỏng vấn chạy xuyên suốt; Matching đúng mục 9, xử lý thiếu dữ liệu và xung đột; không nộp trùng hoặc truy cập trái quyền.

#### Sprint 4 — Feature Completion (Tuần 6)

- [ ] Hoàn thiện nhật ký học việc, nhận xét, đánh giá và kết thúc học việc.
- [ ] Hoàn thiện thông báo và lịch sử trạng thái.
- [ ] Hoàn thiện dashboard sinh viên, doanh nghiệp, quản trị và thống kê.
- [ ] Xử lý báo cáo vi phạm, quản lý danh mục và các chức năng quản trị còn lại.
- [ ] Đối chiếu toàn bộ MD001–MD093 với FR và test.

**Definition of Done:** Đủ phạm vi 93 MD theo báo cáo; dashboard lấy dữ liệu thật từ CSDL; các luồng nghiệp vụ liên kết; không còn chức năng bắt buộc chỉ chạy dữ liệu giả lập.

#### Sprint 5 — Integration & Testing (Tuần 7)

- [ ] Chạy unit test, integration test và kịch bản nghiệm thu mục 10.1.
- [ ] Kiểm thử quyền truy cập, bảo mật upload, toàn vẹn CSDL và giao dịch.
- [ ] Kiểm thử responsive, keyboard, trạng thái lỗi và nhất quán UI.
- [ ] Kiểm tra truy vấn, đo hiệu năng theo NFR đã thống nhất.
- [ ] Tổng hợp lỗi, sửa và chạy lại test hồi quy.

**Definition of Done:** Các kịch bản bắt buộc đạt; không còn lỗi nghiêm trọng hoặc truy cập trái quyền; migration sạch; giao diện hoạt động trên desktop và mobile.

#### Sprint 6 — Final Release (Tuần 8)

- [ ] Sửa lỗi tồn đọng và tối ưu mã nguồn, giao diện.
- [ ] Rà soát ma trận FR/MD–test và nghiệm thu.
- [ ] Hoàn thiện tài liệu kỹ thuật, cài đặt và sử dụng.
- [ ] Chuẩn bị dữ liệu giả lập và kịch bản trình diễn.
- [ ] Chạy thử từ môi trường mới và bàn giao sản phẩm.

**Definition of Done:** Cài đặt và chạy được theo hướng dẫn; đầy đủ phạm vi đã thống nhất; test bắt buộc đạt; sẵn sàng trình diễn và bàn giao.

### 8.2. Theo dõi nhiệm vụ và rủi ro

Backlog → Ready → In progress → Review → Testing → Done. Mỗi nhiệm vụ ghi mã MD, FR, người phụ trách, input/output, phụ thuộc, tiêu chí nghiệm thu, thời hạn tuần và kết quả test. Chỉ Done khi đạt Definition of Done. Trưởng nhóm theo dõi các rủi ro: schema thay đổi, chậm nền tảng, phụ thuộc giữa app, lỗi tích hợp, dữ liệu thiếu và lệch giao diện; mỗi rủi ro có người xử lý và phương án giảm thiểu. Không tính % hoàn thành chỉ bằng số file hoặc số module chưa kiểm thử.

### 8.3. Lộ trình bàn giao Database Foundation (PM phê duyệt 07/12/2026)

Lộ trình này thay thế yêu cầu hoàn thành tuần tự các Phase Database trước khi bàn giao; không thay thế kế hoạch Sprint và không giảm phạm vi 93 module. Phase 0–6 giữ nguyên kết quả và điều kiện nghiệm thu. Phase 7 tạm dừng mở rộng tại 4/6 batch đã nghiệm thu.

| Cổng | Công việc | Điều kiện đạt | Trạng thái |
|---|---|---|---|
| DB01 | Final Rollback Verification | Kiểm kê sau Probe V3: 41 bảng, 1407 dòng, ACL và 65 PDF khớp baseline | CLOSED |
| DB02 | Workspace Standardization | Tên theo chức năng, kiểm tra phụ thuộc, lưu lịch sử, không mất file | CLOSED WITH CONDITIONS |
| DB03 | Database Foundation Final Review | 32 Model, 49 quan hệ, migration nhất quán; kiểm thử thiết yếu PostgreSQL; hướng dẫn cài đặt, migration, backup và DDS | CLOSED WITH CONDITIONS |
| DB04 | Commit Preparation | Rà soát diff, secrets, ignore, chọn file cần commit, kiểm tra staged diff và commit local sau phê duyệt | IN PROGRESS |
| DB05 | Handover | PM tự push feature/database-foundation, PR và nhóm xác nhận tích hợp | Chờ |

**Backlog chuyển giao:** Phase 7 còn lại (WR08, WR10, workflow apply, dữ liệu ứng tuyển/lịch sử/thông báo, storage và concurrency); Phase 8 kiểm thử nghiệp vụ chưa triển khai; Phase 9 Database Optimization theo truy vấn thực tế; Phase 10 Documentation & Handover hoàn thiện tài liệu mở rộng. Tài liệu và kiểm thử thiết yếu không được hoãn khỏi DB03. Tích hợp cùng nhóm theo Sprint 5 và các Sprint nghiệp vụ tương ứng.

Không đổi tên migration đã áp dụng; không thay đổi logic nghiệp vụ, ACL hoặc dữ liệu. Không tạo database mới hoặc ghi DB chính trong phạm vi hiện tại. Không tự push hoặc thay đổi GitHub. Các kiểm thử cần môi trường mới phải xin phê duyệt riêng. Không đưa secrets, database local, PDF, backup và log tạm vào commit. Probe V3 PASS trong phạm vi rollback-only, chưa chứng minh commit đồng thời; kiểm kê độc lập sau V3 đã đạt tại DB01; không suy rộng sang commit đồng thời hoặc trạng thái vật lý.

**Nghiệm thu DB02 (PM phê duyệt 07/12/2026, Decision Log v3.6):** 357 file nguồn được đối chiếu trong đồng bộ; 92 mục thay đổi; 5 thư mục rỗng đã dọn, 2 script lịch sử đổi tên giữ SHA-256. SQLite 346 PASS/350, 4 skipped PostgreSQL; Migration History 39/39 nhất quán trên instance cách ly 5433. Default Settings E300/E307 chuyển giao tích hợp; không được coi là PASS. Bộ sync và backup giữ ngoài repo; kiểm tra hash đầy đủ tại DB03.

**Nghiệm thu DB03 (PM phê duyệt 07/12/2026, Decision Log v3.7):** CLOSED WITH CONDITIONS. 53 file bảo vệ, 32 bảng nghiệp vụ, 284 cột, 49 FK, 32 PK, 39 migration; audit SQL gốc trên instance cách ly 5433 khớp baseline 41 bảng/1407 dòng theo xác nhận PM. ACL và 8 trigger metadata PASS; không đồng nghĩa kiểm thử hành vi mới. Storage 65 PDF/41080 bytes khớp đường dẫn và SHA-256; backup 92/92 file khớp manifest. SQLite 346 PASS/350, 4 skipped. Tài liệu hợp nhất 14 chương `docs/database/DATABASE_TECHNICAL_DOCUMENTATION.md` đã được PM xác nhận vị trí và ERD. DDS v1.3 không đổi. Sai khác fingerprint của công cụ Python không dùng để thay baseline; nguyên nhân chính xác chưa xác minh độc lập.

**Điều kiện chuyển giao:** TC01 Default Settings E300/E307; TC02 full PostgreSQL regression trên mã nguồn tích hợp; TC03 quyền runtime ngoài 4 bảng lịch sử và hành vi trigger trên DB chính chưa kiểm chứng trực tiếp; TC04 các service/constraint nghiệp vụ, concurrency và snapshot CV; TC05 seed/workflow còn lại, WR08/WR10, storage failure/readability; TC06 tối ưu hiệu năng. Giữ các điều kiện trước đây; không đánh dấu PASS cho công việc chưa kiểm thử.

**DB04 — Commit Preparation (IN PROGRESS):**

| Batch | Công việc | Trạng thái |
|---|---|---|
| DB04.1 | Git Status & Diff Audit: branch, HEAD, upstream local, tracked/untracked, staged/unstaged | PASS |
| DB04.2 | Security & Configuration Review: secrets, Gitignore, SEC06 Refactor và kiểm thử | CLOSED WITH CONDITIONS |
| DB04.3 | Documentation Synchronization: Decision Log v3.8, ROADMAP v2.5, tài liệu Database đã nghiệm thu | IN PROGRESS |
| DB04.4 | Commit Preparation: danh sách stage tường minh, kiểm tra staged diff; không git add . | PENDING |
| DB04.5 | Local Commit Verification: chỉ commit sau phê duyệt riêng, xác minh commit và working tree | PENDING |

**Nghiệm thu DB04.2 / SEC06 (PM phê duyệt 07/12/2026, Decision Log v3.8):** CLOSED WITH CONDITIONS. Thêm schema base settings, tách isolated khỏi legacy sandbox; main không đổi. Giữ 13 biến `.env.example`, bao gồm hai biến PHASE6 cho legacy sandbox/regression/bootstrap. Không yêu cầu PHASE6 hoặc DB_PASSWORD đối với main/isolated; generic vẫn cần DB_PASSWORD. Chương 7 tài liệu Database đã đồng bộ, các chương khác và DDS v1.3 giữ nguyên. Backup/hash, 13 kiểm tra profile, 265 file bảo vệ PASS; SQLite 346 PASS/350, 4 skipped, 0 lỗi; PostgreSQL read-only 4/4 theo kết quả PM báo. Git ignore và không tracked đối với `.env`, `.venv`, evidence, archive; không staged tại thời điểm audit. 13 ứng viên hardcoded đã phân loại, không phát hiện bí mật thật trong phạm vi rà soát; SECRET_KEY phát triển được chấp nhận có điều kiện, phải xử lý trước triển khai thật. Chưa quét toàn bộ lịch sử Git/file nhị phân; FT06 không thay thế full PostgreSQL regression. TC01–TC06 và điều kiện Phase 0–7 giữ nguyên.

**DB04.3:** chuẩn bị Decision Log v3.8 và ROADMAP v2.5, đối chiếu tài liệu kỹ thuật đã nghiệm thu; chờ lưu và xác minh trên workspace. Không stage, commit, fetch, push, merge hoặc sửa remote trong bước này. DB04.4 lập danh sách file tường minh, phân loại tools/docs và kiểm tra staged diff sau phê duyệt; DB04.5 commit local sau phê duyệt riêng. Không thay đổi Model, Migration, ACL, PostgreSQL hay GitHub. DB05 thực hiện sau nghiệm thu DB04; PM tự push và bàn giao cho nhóm. Tiến độ theo số cổng đã nghiệm thu: 3/5 (60%), không phải tiến độ toàn dự án.

## 9. Thuật toán đối chiếu lịch và Matching v1

Áp dụng MD040, MD043–045, MD052–057. Đây là thuật toán quy tắc có giải thích, không cần AI/ML hoặc dữ liệu huấn luyện. Trọng số là quyết định thiết kế v1, không phải kết quả tối ưu thực nghiệm.

### 9.1. Chuẩn hóa và kiểm tra điều kiện

* Lịch dùng múi giờ Asia/Ho_Chi_Minh, weekday 0 (thứ Hai) đến 6 (Chủ nhật). Khoảng giờ dạng [start,end), hai ca liền kề không trùng; ca qua nửa đêm tách thành hai khoảng. Lịch lặp theo tuần có ngày hiệu lực; import ICS mở rộng recurrence trong khoảng ngày đã chọn, không mở rộng vô hạn. Excel .xlsx dùng cột subject, weekday, start_time, end_time, valid_from, valid_to; preview hợp lệ/trùng/lỗi trước xác nhận.
* Trong khoảng học việc, mỗi tuần lấy hợp các khung FREE, trừ hợp các khoảng học và BUSY (BUSY ưu tiên); không cộng trùng phút. Lấy giao với hợp các ca doanh nghiệp. Giờ khả dụng tối đa còn bị giới hạn bởi max_hours_per_week. Nếu không khai báo lịch rảnh hoặc thời gian có thể học việc, đánh dấu thiếu dữ liệu, không coi là rảnh toàn thời gian.
* Điều kiện xét gợi ý: tin công khai hợp lệ, khoảng ngày hai bên giao nhau. Nếu khoảng ngày sinh viên không bao phủ toàn bộ thời gian bắt buộc của tin hoặc ca bắt buộc bị xung đột thì ghi lý do, không đưa vào danh sách gợi ý đủ điều kiện. Vẫn cho xem tin công khai và điểm chẩn đoán nếu tính được; không tự động từ chối đơn chỉ vì điểm thấp. Kỹ năng bắt buộc chưa đạt được ghi cảnh báo, không tự loại nếu doanh nghiệp không quy định điều kiện cứng.

### 9.2. Công thức điểm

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

### 9.3. Ví dụ và tiêu chí kiểm thử

|Thành phần|Dữ liệu minh họa|Điểm|
|-|-|-:|
|Kỹ năng|Python bắt buộc 4/4, SQL tùy chọn 2/4|83.3333|
|Lịch|18 giờ phù hợp/20 giờ yêu cầu (ca linh hoạt)|90|
|Nguyện vọng|Trùng vị trí và hình thức, khác địa điểm|80|
|Tổng|0.5 × 83.3333 + 0.3 × 90 + 0.2 × 80|84.7|

Ví dụ có điểm cao nhưng nếu 20 giờ là điều kiện bắt buộc thì không đủ điều kiện gợi ý; điểm và điều kiện hợp lệ là hai kết quả khác nhau. Kiểm thử: trùng lịch một phần/toàn phần, ca liền kề, lịch trùng bản ghi, thiếu dữ liệu, không giao ngày, tuần đầu/cuối, ca qua nửa đêm, kỹ năng vượt mức, không có yêu cầu, nhiều nguyện vọng, bỏ qua đề xuất, tin hết hạn. Test đối chiếu cùng bộ dữ liệu từ phía sinh viên và doanh nghiệp.

### 9.4. Hợp đồng service

`compare_schedule(student_id, opportunity_id)` → available_minutes, required_minutes, conflicts, weekly_breakdown, eligible, reasons.

`calculate_match(student_id, opportunity_id)` → skill_score, schedule_score, preference_score, total_score (nullable), status, eligible, reasons, algorithm_version='v1'.

`recommend_opportunities(student_id)` → danh sách tin đủ điều kiện, điểm và lý do; phân trang. `save_feedback(student_id, opportunity_id, action)` → bản ghi phản hồi. Các app chỉ gọi service chính, không tự tính lại bằng công thức khác. Dữ liệu trả về doanh nghiệp không tiết lộ tên môn học hoặc lịch cá nhân chi tiết ngoài phạm vi được phép.

## 10. Chất lượng, bảo mật và Definition of Done

Mỗi module được nghiệm thu khi tất cả tiêu chí phù hợp đã đạt:

* [ ] Đúng mã MD, FR và nghiệp vụ theo IPO đã làm rõ.
* [ ] Input, validation, output, thông báo lỗi và quyền được kiểm tra phía server.
* [ ] Model/migration hợp lệ; database trống có thể migrate; không phá vỡ dữ liệu/contract của app khác.
* [ ] Unit test và test luồng thành công/thất bại đạt; kiểm tra truy cập chéo tài khoản và dữ liệu.
* [ ] Template dùng Design System, hỗ trợ desktop/mobile, loading/empty/error và thao tác bàn phím phù hợp.
* [ ] Không chứa bí mật cấu hình, mật khẩu, secret key, token, CV hoặc giấy phép thật; file upload kiểm tra loại/kích thước/quyền.
* [ ] Có người kiểm tra độc lập, đã xử lý góp ý và tích hợp vào sản phẩm chung.
* [ ] Tài liệu, fixture và README cập nhật nếu thay đổi cách chạy.

### 10.1. Kịch bản nghiệm thu xuyên suốt

|Luồng|Tiêu chí tối thiểu|
|-|-|
|Tài khoản|Đăng ký, OTP, đăng nhập, đổi/khôi phục mật khẩu; khóa tài khoản; phân quyền 3 vai trò|
|Hồ sơ|Thêm kỹ năng/chứng chỉ/nguyện vọng, xác minh, kiểm tra quyền và file lỗi|
|Doanh nghiệp/tin|Khai báo pháp lý, admin xác minh, tạo/lưu nháp/gửi duyệt, từ chối hoặc công khai đúng điều kiện|
|Lịch|Import Excel/ICS có preview; xử lý tệp sai, trùng lịch, thời gian biên, giờ bận/rảnh|
|Matching|Tính và giải thích điểm, dữ liệu thiếu, lịch xung đột, phản hồi đề xuất|
|Search|Lọc kết hợp, phân trang, không lộ tin chưa duyệt hoặc hết điều kiện công khai|
|Ứng tuyển|Không nộp trùng, hủy theo điều kiện, doanh nghiệp đúng chủ sở hữu, lưu lịch sử và thông báo|
|Phỏng vấn/học việc|Trao đổi đúng người, xác nhận lịch, cập nhật nhật ký, nhận xét và hoàn thành|
|Quản trị|Xử lý vi phạm, danh mục, kiểm duyệt, thống kê đúng, xuất báo cáo|
|Tích hợp|Cài đặt mới, migrate, seed dữ liệu giả lập, chạy test, demo luồng từ đầu tới cuối|

Định lượng hiệu năng, thời gian phản hồi, giới hạn upload, tiêu chuẩn trình duyệt và quy tắc log cần chốt thành NFR; không tuyên bố đạt khi chưa đo.
