# PHÂN CÔNG NHIỆM VỤ — INTERN DN

**Đề tài:** Xây dựng hệ thống học việc cho sinh viên công nghệ thông tin khu vực trung tâm thành phố Đà Nẵng.

**Công nghệ:** Python, Django (MVT/MVC), PostgreSQL, HTML/CSS/JavaScript.

**Căn cứ:** Mục 4 của `Nhóm MTP báo cáo giữa kì.docx`. Phân công triển khai đề xuất, chưa phải báo cáo hoàn thành.

## 1. Bảng tổng hợp phân công nhiệm vụ

| STT | Thành viên | Mô đun phụ trách |
|---|---|---|
| 1 | **Lê Văn Bảo** | Lịch học và thời gian học việc: `MD032`, `MD033`, `MD034`, `MD035`, `MD036`, `MD037`, `MD038`, `MD039`, `MD040`, `MD041`, `MD042`, `MD043`, `MD044`, `MD045`<br>Ghép nối và đề xuất: `MD052`, `MD053`, `MD054`, `MD055`, `MD056`, `MD057` |
| 2 | **Quách Hoàng Thu An** | Ứng tuyển: `MD060`, `MD061`, `MD062`, `MD068`, `MD069`, `MD070`<br>Thông báo: `MD063`<br>Trao đổi: `MD064`, `MD071`<br>Phỏng vấn: `MD065`, `MD072`<br>Tiến độ: `MD066`, `MD067`, `MD073`, `MD074` |
| 3 | **Nguyễn Văn Minh Huy** | Tin học việc: `MD020`, `MD021`, `MD022`, `MD023`, `MD024`, `MD025`, `MD026`, `MD027`, `MD028`, `MD029`, `MD030`, `MD058`<br>Tìm kiếm: `MD046`, `MD047`, `MD048`, `MD049`, `MD050`, `MD051` |
| 4 | **Nguyễn Hồng Gia Bảo** | Hồ sơ sinh viên: `MD004`, `MD005`, `MD007`, `MD008`, `MD009`, `MD010`, `MD011`, `MD012`, `MD013`, `MD014`<br>Hồ sơ doanh nghiệp: `MD016`, `MD017`, `MD018`, `MD059`<br>Danh mục: `MD088`, `MD089`, `MD090` |
| 5 | **Nguyễn Đình Minh Hiếu** | Tài khoản: `MD001`, `MD002`, `MD003`, `MD006`, `MD015`, `MD019`, `MD075`, `MD079`, `MD081`, `MD082`<br>Kiểm duyệt: `MD076`, `MD077`, `MD078`, `MD080`, `MD083`, `MD084`, `MD085`, `MD086`, `MD087`<br>Thống kê quản trị: `MD031`, `MD091`, `MD092`, `MD093` |

**Đối chiếu:** 93/93 mã mô đun MD001–MD093, mỗi mã có đúng một người phụ trách.

## 2. Mô tả chi tiết nhiệm vụ từng thành viên

### 2.1. Lê Văn Bảo

**Vai trò:** Trưởng nhóm — Kiến trúc, lịch và ghép nối.

**Nhánh tính năng:** `feature/bao-matching`.

#### Lịch học và thời gian học việc — `apps/schedules/`

| Mã | Tên mô đun theo báo cáo |
|---|---|
| MD032 | Tải lên file lịch học (Excel/ICS) |
| MD033 | Kiểm tra và xác nhận dữ liệu import |
| MD034 | Thêm buổi học |
| MD035 | Sửa/xóa buổi học |
| MD036 | Khai báo khung giờ bận |
| MD037 | Khai báo khung giờ rảnh |
| MD038 | Đăng ký số giờ học việc/tuần |
| MD039 | Chọn ngày bắt đầu/kết thúc có thể học việc |
| MD040 | Xem kết quả đối chiếu lịch |
| MD041 | Thiết lập khung giờ hướng dẫn/tiếp nhận học viên |
| MD042 | Thiết lập thời gian tiếp nhận học việc |
| MD043 | Xem mức độ phù hợp lịch của ứng viên |
| MD044 | Tự động phát hiện xung đột lịch |
| MD045 | Tính số giờ trống phù hợp |

Xây dựng giao diện nhập Excel/ICS, kiểm tra dữ liệu trước khi lưu, quản lý buổi học và khung giờ bận/rảnh của sinh viên, khung giờ tiếp nhận của doanh nghiệp. Xử lý giao nhau giữa các khoảng thời gian và tính số giờ trống phù hợp.

#### Ghép nối và đề xuất — `apps/matching/`

| Mã | Tên mô đun theo báo cáo |
|---|---|
| MD052 | Xem mức độ phù hợp với từng cơ hội |
| MD053 | Xem danh sách đề xuất |
| MD054 | Phản hồi đề xuất (quan tâm/bỏ qua) |
| MD055 | Xem mức độ phù hợp của ứng viên |
| MD056 | Tính điểm phù hợp (kỹ năng, lịch, nguyện vọng) |
| MD057 | Gợi ý cơ hội theo hồ sơ và lịch rảnh |

Xây dựng thuật toán tính điểm theo kỹ năng, lịch và nguyện vọng; hiển thị điểm cho sinh viên và doanh nghiệp, danh sách đề xuất và lưu phản hồi. Thống nhất công thức điểm trước khi triển khai.

**Nhiệm vụ bổ sung:** Khởi tạo Django/PostgreSQL, cấu hình môi trường, BaseModel, quy chuẩn service và URL; phối hợp với Hiếu chốt Custom User trước migration đầu tiên. Quản lý nhánh develop, review PR và tích hợp.

**Sản phẩm bàn giao:** Model, migration, form, view, URL, service, template và kiểm thử phù hợp cho các app được giao; mã nguồn qua Pull Request.

**Tiêu chí nghiệm thu:** Kiểm thử import lỗi, lịch trùng, biên thời gian và điểm phù hợp; kết quả đề xuất dẫn được tới chi tiết tin.

### 2.2. Quách Hoàng Thu An

**Vai trò:** Ứng tuyển và theo dõi học việc.

**Nhánh tính năng:** `feature/an-applications`.

#### Ứng tuyển — `apps/applications/`

| Mã | Tên mô đun theo báo cáo |
|---|---|
| MD060 | Chọn hồ sơ và gửi yêu cầu học việc |
| MD061 | Hủy yêu cầu đã gửi |
| MD062 | Xem trạng thái ứng tuyển |
| MD068 | Tiếp nhận yêu cầu học việc |
| MD069 | Duyệt/từ chối ứng viên |
| MD070 | Cập nhật trạng thái ứng viên |

Xây dựng quy trình gửi, hủy, tiếp nhận, duyệt/từ chối và cập nhật trạng thái đơn. Chặn đơn trùng và kiểm tra quyền sở hữu tin.

#### Thông báo — `apps/notifications/`

| Mã | Tên mô đun theo báo cáo |
|---|---|
| MD063 | Nhận thông báo thay đổi trạng thái |

Tạo thông báo khi trạng thái ứng tuyển thay đổi; chỉ người nhận được xem.

#### Trao đổi — `apps/messaging/`

| Mã | Tên mô đun theo báo cáo |
|---|---|
| MD064 | Nhắn tin với doanh nghiệp |
| MD071 | Phản hồi sinh viên |

Xây dựng hội thoại giữa sinh viên và doanh nghiệp, kiểm tra quyền truy cập.

#### Phỏng vấn — `apps/interviews/`

| Mã | Tên mô đun theo báo cáo |
|---|---|
| MD065 | Xác nhận lịch phỏng vấn/trao đổi |
| MD072 | Gửi lịch phỏng vấn/trao đổi |

Gửi và xác nhận lịch phỏng vấn/trao đổi; kiểm tra lịch và trạng thái hợp lệ.

#### Tiến độ — `apps/progress/`

| Mã | Tên mô đun theo báo cáo |
|---|---|
| MD066 | Cập nhật nhật ký/tiến độ học việc |
| MD067 | Xem nhận xét của doanh nghiệp |
| MD073 | Đánh giá, nhận xét sinh viên |
| MD074 | Xác nhận hoàn thành học việc |

Quản lý nhật ký, nhận xét, đánh giá và xác nhận hoàn thành học việc.

**Nhiệm vụ bổ sung:** Thống nhất vòng đời đơn ứng tuyển, xử lý cập nhật trạng thái và thông báo trong giao dịch phù hợp.

**Sản phẩm bàn giao:** Model, migration, form, view, URL, service, template và kiểm thử phù hợp cho các app được giao; mã nguồn qua Pull Request.

**Tiêu chí nghiệm thu:** Chạy được luồng từ gửi đơn tới xác nhận hoàn thành, không cho người ngoài truy cập đơn hoặc hội thoại.

### 2.3. Nguyễn Văn Minh Huy

**Vai trò:** Tin học việc và tìm kiếm.

**Nhánh tính năng:** `feature/huy-opportunities`.

#### Tin học việc — `apps/opportunities/`

| Mã | Tên mô đun theo báo cáo |
|---|---|
| MD020 | Tạo tin học việc mới |
| MD021 | Lưu nháp tin |
| MD022 | Gửi tin chờ kiểm duyệt |
| MD023 | Chỉnh sửa nội dung tin |
| MD024 | Gia hạn tin |
| MD025 | Xóa tin |
| MD026 | Thiết lập yêu cầu kỹ năng |
| MD027 | Thiết lập số lượng, thời gian, thời lượng học việc |
| MD028 | Thiết lập điều kiện/quyền lợi |
| MD029 | Mở/tạm dừng/đóng tin |
| MD030 | Xem danh sách tin theo trạng thái (nháp, chờ duyệt, đang đăng, hết hạn) |
| MD058 | Xem chi tiết tin học việc |

Tạo, lưu nháp, sửa, gia hạn, xóa và gửi kiểm duyệt tin; thiết lập kỹ năng, số lượng, thời gian, quyền lợi; quản lý trạng thái và trang chi tiết tin. Phối hợp thống nhất quy tắc công khai với app kiểm duyệt.

#### Tìm kiếm — `apps/search/`

| Mã | Tên mô đun theo báo cáo |
|---|---|
| MD046 | Tìm kiếm theo từ khóa |
| MD047 | Xem danh sách kết quả |
| MD048 | Lưu cơ hội yêu thích |
| MD049 | Lọc theo lĩnh vực/vị trí |
| MD050 | Lọc theo kỹ năng |
| MD051 | Lọc theo thời gian, hình thức, địa điểm |

Tìm kiếm từ khóa, hiển thị danh sách, lưu yêu thích, lọc kết hợp lĩnh vực, kỹ năng, thời gian, hình thức và địa điểm; phân trang kết quả công khai.

**Nhiệm vụ bổ sung:** Chuẩn hóa truy vấn tin công khai và liên kết trang chi tiết với hồ sơ doanh nghiệp, điểm phù hợp và nút ứng tuyển.

**Sản phẩm bàn giao:** Model, migration, form, view, URL, service, template và kiểm thử phù hợp cho các app được giao; mã nguồn qua Pull Request.

**Tiêu chí nghiệm thu:** Tin chưa duyệt không xuất hiện công khai; bộ lọc kết hợp hoạt động và trang chi tiết dẫn tới ứng tuyển.

### 2.4. Nguyễn Hồng Gia Bảo

**Vai trò:** Hồ sơ và giao diện dùng chung.

**Nhánh tính năng:** `feature/giabao-profiles`.

#### Hồ sơ sinh viên — `apps/students/`

| Mã | Tên mô đun theo báo cáo |
|---|---|
| MD004 | Cập nhật thông tin cá nhân |
| MD005 | Cập nhật ảnh đại diện |
| MD007 | Thêm bằng cấp/chứng chỉ |
| MD008 | Sửa/xóa bằng cấp/chứng chỉ |
| MD009 | Tải lên file minh chứng |
| MD010 | Thêm/sửa/xóa kỹ năng |
| MD011 | Đánh giá mức độ thành thạo kỹ năng |
| MD012 | Chọn vị trí/lĩnh vực mong muốn |
| MD013 | Thiết lập hình thức, địa điểm học việc mong muốn |
| MD014 | Cập nhật/xóa nguyện vọng |

Xây dựng trang hồ sơ cá nhân, ảnh đại diện, bằng cấp/chứng chỉ, file minh chứng, kỹ năng, mức thành thạo và nguyện vọng; kiểm tra quyền sở hữu và tệp tải lên.

#### Hồ sơ doanh nghiệp — `apps/companies/`

| Mã | Tên mô đun theo báo cáo |
|---|---|
| MD016 | Khai báo thông tin pháp lý (MST, giấy phép kinh doanh) |
| MD017 | Cập nhật thông tin doanh nghiệp (logo, mô tả, lĩnh vực, địa chỉ) |
| MD018 | Cập nhật thông tin người liên hệ |
| MD059 | Xem thông tin doanh nghiệp |

Quản lý thông tin pháp lý, logo, mô tả, lĩnh vực, địa chỉ, người liên hệ và trang xem thông tin doanh nghiệp.

#### Danh mục — `apps/catalogs/`

| Mã | Tên mô đun theo báo cáo |
|---|---|
| MD088 | Quản lý danh mục lĩnh vực/vị trí học việc |
| MD089 | Quản lý danh mục kỹ năng |
| MD090 | Quản lý danh mục trường/ngành |

Quản lý danh mục lĩnh vực/vị trí, kỹ năng, trường/ngành; giới hạn quyền quản trị và bảo toàn liên kết dữ liệu.

**Nhiệm vụ bổ sung:** Xây dựng layout, header, sidebar, footer, form và CSS responsive dùng chung; các app tự sở hữu template nghiệp vụ.

**Sản phẩm bàn giao:** Model, migration, form, view, URL, service, template và kiểm thử phù hợp cho các app được giao; mã nguồn qua Pull Request.

**Tiêu chí nghiệm thu:** Hồ sơ và danh mục lưu đúng dữ liệu; giao diện thống nhất, hồ sơ riêng tư không bị truy cập trái phép.

### 2.5. Nguyễn Đình Minh Hiếu

**Vai trò:** Tài khoản, quản trị và kiểm thử.

**Nhánh tính năng:** `feature/hieu-accounts-admin`.

#### Tài khoản — `apps/accounts/`

| Mã | Tên mô đun theo báo cáo |
|---|---|
| MD001 | Đăng ký bằng email/số điện thoại |
| MD002 | Xác thực email/OTP |
| MD003 | Đăng nhập / quên mật khẩu |
| MD006 | Đổi mật khẩu |
| MD015 | Đăng ký tài khoản doanh nghiệp |
| MD019 | Đăng nhập tài khoản quản trị |
| MD075 | Xem/khóa/mở khóa tài khoản sinh viên |
| MD079 | Xem/khóa/mở khóa tài khoản doanh nghiệp |
| MD081 | Tạo tài khoản quản trị |
| MD082 | Phân quyền người dùng |

Triển khai đăng ký, OTP, đăng nhập, quên/đổi mật khẩu, khóa/mở khóa và phân quyền ba vai trò. Phối hợp trưởng nhóm tạo Custom User và migration nền tảng trước khi các app khác triển khai.

#### Kiểm duyệt — `apps/moderation/`

| Mã | Tên mô đun theo báo cáo |
|---|---|
| MD076 | Xác minh bằng cấp, chứng chỉ của sinh viên |
| MD077 | Gửi báo cáo vi phạm |
| MD078 | Xác thực tài khoản doanh nghiệp |
| MD080 | Gửi báo cáo vi phạm |
| MD083 | Duyệt/từ chối tin học việc |
| MD084 | Kiểm duyệt nội dung vi phạm |
| MD085 | Gỡ tin vi phạm |
| MD086 | Tiếp nhận và xử lý báo cáo |
| MD087 | Phản hồi kết quả xử lý |

Xác minh chứng chỉ và doanh nghiệp; tiếp nhận báo cáo vi phạm, duyệt/từ chối tin, gỡ nội dung và phản hồi kết quả. Ghi nhận quyết định quản trị và kiểm tra quyền.

#### Thống kê quản trị — `apps/dashboard/`

| Mã | Tên mô đun theo báo cáo |
|---|---|
| MD031 | Theo dõi trạng thái tin toàn hệ thống |
| MD091 | Thống kê người dùng |
| MD092 | Thống kê tin học việc và ứng tuyển |
| MD093 | Xuất báo cáo thống kê |

Theo dõi trạng thái tin toàn hệ thống, thống kê người dùng, tin và ứng tuyển; xuất báo cáo theo đặc tả.

**Nhiệm vụ bổ sung:** Điều phối kiểm thử tích hợp, kiểm tra phân quyền và ghi nhận lỗi; mỗi thành viên vẫn tự kiểm thử app của mình.

**Sản phẩm bàn giao:** Model, migration, form, view, URL, service, template và kiểm thử phù hợp cho các app được giao; mã nguồn qua Pull Request.

**Tiêu chí nghiệm thu:** Ba vai trò hoạt động đúng quyền; tin được kiểm duyệt đúng trạng thái; thống kê khớp dữ liệu và có kịch bản kiểm thử tích hợp.

## 3. Quy định phối hợp và tích hợp

Toàn nhóm phát triển trên một repository Django, mỗi người dùng PostgreSQL local riêng. Không tạo năm dự án Django độc lập. Trước khi lập trình song song, thống nhất ERD, tên Model, khóa ngoại, trạng thái nghiệp vụ, URL namespace và hợp đồng service; merge khung dự án và Custom User trước. Dùng fixture hoặc mock theo hợp đồng để kiểm thử khi app liên quan chưa hoàn thiện.

Luồng nghiệm thu chung: đăng ký → hoàn thiện hồ sơ → đăng tin → kiểm duyệt → tìm kiếm/ghép nối → ứng tuyển → phỏng vấn → theo dõi và đánh giá học việc → thống kê.

- Mỗi người chỉ sửa app sở hữu; thay đổi file cấu hình hoặc giao diện chung phải phối hợp với người phụ trách.
- Dùng `settings.AUTH_USER_MODEL` cho quan hệ tới tài khoản; không tạo bảng trùng với app khác. Migration có quan hệ chéo phải được kiểm tra thứ tự trước khi merge.
- Tạo nhánh tính năng từ `develop`, commit theo chức năng, push nhánh riêng và mở PR vào `develop`; trưởng nhóm review, chạy kiểm thử rồi merge. Không push trực tiếp vào `main`.
- Không commit `.env`, mật khẩu, dữ liệu cá nhân hoặc file tải lên thực tế.
- Chỉ nghiệm thu khi chạy được migration, kiểm thử app và luồng liên quan; cập nhật README khi có thay đổi cách chạy.
