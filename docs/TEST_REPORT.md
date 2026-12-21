# QA Test Report

## Scope and safety

- Branch: `develop`
- Base commit: `98ed03136768ba4d324b18e54537f847d68bc5f7`
- Validation covered the working-tree changes on that base commit.
- Django local settings use `db_full_local.sqlite3`; specialist-group seeding was run with `config.settings` against that local SQLite database. The test suite used its disposable SQLite test database.
- No Neon production database operation was performed.

## Changes reviewed

- Added seeding support for seven specialist groups and the `seed_admin_groups --specialist` option, including permission-preserving behavior unless reset is requested.
- Added specialist group and access-control tests, including denial of account-admin and group-management list access.
- Converted missing private-file storage objects into `Http404` responses.
- Preserved URL-encoded pagination filters while removing the `page` parameter.
- Prefetched group and user permissions in the moderation administrator query.
- Expanded the Django Test Client route audit to cover company roles and specialist roles, GET/POST requests, navigation targets, redirects, multipart uploads, and unexpected server errors.
- Reviewed Phase 2 company/staff RBAC and its existing cross-company, assignment, role, and revoked-grant tests. No Phase 2 code change was made because the reviewed behavior matched the existing access contract.

## Validation results

| Check | Observed result |
| --- | --- |
| `python -m compileall -q apps config core` | Exit code 0 |
| `python manage.py check` | No issues; exit code 0 |
| `python manage.py makemigrations --check --dry-run` | No changes detected; exit code 0 |
| Local specialist seeding | Exit code 0; 13 default/specialist groups reported created on the local SQLite database |
| Focused Phase 3 regression tests | 8 tests passed |
| Full Django test suite | 803 tests; completed in 106.205 seconds; `OK (skipped=4)` |
| Full route audit (included in the full suite) | 15 roles and 140 named URLs; 2,194 actual GET requests and 1,215 actual POST requests; no unexpected HTTP 5xx reported |
| Navigation audit | 3,886 GET targets and 392 POST targets exercised |

The full-suite output included expected test-generated SMTP failure logs and missing-notification-service warnings; the suite still completed successfully. Four tests were skipped; this report does not assign individual reasons to all four skips.

## Browser/UI testing

Browser-driven visual, responsive, and JavaScript-console checks were not run. No `package.json`, browser test files, or Playwright/Selenium/WebDriver dependency was found in the workspace or `requirements.txt` during this pass.

## Result

All executed automated checks passed. Browser/UI checks remain unverified. The route audit accepted expected authorization, not-found, method, and validation responses while checking that no unexpected 5xx responses occurred.

## Phase 4 – Kiểm thử và nghiệm thu (20/12/2026)

### Trạng thái Git và phạm vi kiểm thử

- Nhánh: `develop`
- Base commit đầu phiên: `bafd0d46db902cc3716835cae6179ae67e523451`
- Commit kiểm thử và báo cáo chính: `b0df498e44d4d789f7b53296a2a87b74c8fa54f4` (full suite và browser-focused test đã PASS trước commit này).
- `origin/develop` trước khi commit: `bafd0d46db902cc3716835cae6179ae67e523451`
- Không kết nối, không ghi, migrate, migrate test hoặc chạy test trên Neon production.
- Test Django chạy bằng `.venv` Python 3.13.17 với cấu hình SQLite local/test cô lập.
- Không sử dụng `db_full_local.sqlite3` làm database test.

### Số lượng mã nguồn

| Loại | Số file |
| --- | ---: |
| Python (`.py`) | 339 |
| HTML (`.html`) | 101 |
| CSS (`.css`) | 12 |
| JavaScript (`.js`) | 7 |

Các thư mục `.venv`, `__pycache__`, `node_modules`, `.git`, `staticfiles` và thư mục static đã collect không được tính.

### PostgreSQL và migrations

- PostgreSQL Windows service `postgresql-x64-18` đang chạy và `pg_isready -h 127.0.0.1 -p 5432` trả về `accepting connections`.
- Không tìm thấy executable trên `PATH`, nhưng đã xác định được `psql`, `pg_isready`, `createdb` trong `C:\Program Files\PostgreSQL\18\bin`.
- Không có biến môi trường `DATABASE_URL`, `DB_PASSWORD`, `DB_USER`, `DB_HOST`, `DB_PORT` hoặc biến isolated PostgreSQL trong shell.
- Không thể xác thực bằng mật khẩu với local PostgreSQL và không dùng Neon production.
- Không có Docker để tạo container test.
- Kết quả PostgreSQL: **SKIP/UNVERIFIED**. Không ghi là PASS.
- 4 test SKIP trong suite Django:
  - `apps.moderation.tests.test_append_only.AppendOnlyPostgresTests.test_null_without_maintenance_blocked` — nguyên nhân `PostgreSQL trigger tests`.
  - `apps.moderation.tests.test_append_only.AppendOnlyPostgresTests.test_owner_maintenance_only_null` — nguyên nhân `PostgreSQL trigger tests`.
  - `apps.moderation.tests.test_append_only.AppendOnlyPostgresTests.test_runtime_role_privileges` — nguyên nhân `PostgreSQL trigger tests`.
  - `apps.moderation.tests.test_append_only.AppendOnlyPostgresTests.test_update_delete_truncate_blocked` — nguyên nhân `PostgreSQL trigger tests`.
- Đã tạo và xóa database SQLite tạm để kiểm tra migration plan/apply: `migrate --plan` tạo được plan, `migrate` apply thành công, 43 bảng được tạo, có `interndn_media_file`, `messaging_message`, `interviews_interview`; không còn lỗi migration trong phạm vi SQLite cô lập.
- `makemigrations --check --dry-run`: **PASS**, `No changes detected`.
- Không thể xác minh constraints/bên PostgreSQL, quyền PostgreSQL role, triggers hoặc bảng `interndn_media_file` trên PostgreSQL bản địa do thiếu credentials local biệt lập.

### Kiểm tra cú pháp và asset

| Kiểm tra | Kết quả |
| --- | --- |
| `python -m compileall -q apps config core` | PASS, exit 0 |
| `python manage.py check --settings=config.settings` | PASS, 0 issues |
| `python manage.py makemigrations --check --dry-run --settings=config.settings` | PASS, no changes |
| Django template compilation | PASS, 99 template trong roots chính và 101 HTML được biên dịch/kiểm tra tổng thể, 0 template error |
| `node --check` toàn bộ JS | PASS, 7 file, 0 syntax failures |
| `node tools/test_chat_keyboard.js` | PASS |
| `node tools/test_chat_mutations.js` | PASS |
| CSS bằng `tinycss2` | PASS, 12 file parsed, 0 top-level parse errors |
| `collectstatic` vào thư mục tạm | PASS, 145 file collected; thư mục tạm đã xóa |
| `manage.py check --deploy --settings=config.production_settings` | Kết thúc exit 0; 3 warning bảo mật: HSTS subdomains, HSTS preload, độ mạnh secret của giá trị giả do test. Không kết nối database. |

### Django test suite và route audit

- Full suite cuối: `804 tests`, `OK (skipped=4)`, hoàn tất trong `191.084s`.
- Tính số hiện tại: 800 test PASS và 4 test SKIP theo output. Không ghi FAIL.
- Route audit riêng: **PASS**; 15 vai trò; 140 named URL.
- Route audit actual requests: `GET=2194`, `POST=1215`.
- Navigation audit: `3886` GET targets và `392` POST targets.
- Route audit kiểm tra 403/404/405 hợp lệ, redirect, upload/download và không ghi nhận HTTP 500 bất thường.

### Trình duyệt Playwright

- Playwright đã cài tạm trong `.venv`; Chromium đã cài.
- Browser regression focused: `1 test`, **PASS**, `57.857s`.
- Browser test đã chạy desktop `1366x768` và mobile `390x844` cho 15 vai trò: Khách, Sinh viên, OWNER, INTAKE, RECRUITER, INTERVIEWER, MENTOR, SuperAdmin và 7 ban chuyên trách.
- Kiểm tra navbar, trang chủ, tìm kiếm, chuông thông báo, chặn rò rỉ chuông cho vai trò khác, console/page/HTTP 404/405/500.
- Không phát hiện lỗi JS hoặc lỗi HTTP 404/405/500 trong viewport được chạy.

### Các hạng mục nghiệp vụ đã xác minh bằng suite

- Đăng ký/OTP, đăng nhập email/SĐT, logout POST/CSRF và throttle: PASS theo suite.
- Phân quyền nhân viên doanh nghiệp, revoke/restore, workflow ứng tuyển, lịch phỏng vấn, mentor, progress/evaluation/completion: PASS theo suite hiện có.
- 7 ban quản trị chuyên trách, quyền chi tiết, chặn tự nâng quyền, chặn `accounts_admin:admin-list`/`group-list`: PASS theo suite và route audit.
- Thông báo nội bộ, matching, thời khóa biểu, chat, private file/DatabaseStorage: PASS theo suite.
- Rò rỉ CV/tệp, truy cập chéo doanh nghiệp/bản ghi và route audit: PASS theo suite.
- Matching 40/40/20 và các regression MD001–MD093 có trong suite: PASS theo output cuối.
- `expire_opportunities`/lifecycle opportunity: PASS trong opportunity/lifecycle tests; không chạy riêng management command ở production.

### Lỗi phát hiện và cách xử lý trong phiên này

- Browser test ban đầu import `StaticLiveServerTestCase` sai API; đã sửa import sang `django.contrib.staticfiles.testing.StaticLiveServerTestCase`.
- Browser test ban đầu thiếu class do file bị thay thế nhầm; đã khôi phục đầy đủ class/test.
- Test browser ban đầu dùng session DB trong setup có thể race; đã chuyển sang signed-cookie session và fixture force-login trong browser context.
- Kết quả cuối: browser test PASS, không còn lỗi phát hiện trong browser/test được chạy.
- Không sửa/xóa test để ép PASS; không tìm thấy lỗi source ngoài dự kiến cần patch sau lần chạy cuối.

### Trạng thái Render/GitHub

- Không có `RENDER_EXTERNAL_HOSTNAME`, `RENDER_SERVICE_ID`, `RENDER` hoặc URL Render trong biến môi trường/workspace.
- Không gọi request GET/POST tới Render preview vì không có URL được xác nhận.
- Không thể xác minh dashboard Render hoặc commit đang chạy trên Render.
- GitHub: `origin/develop` đang trỏ đúng `bafd0d46db902cc3716835cae6179ae67e523451` trước commit mới.
- Cập nhật chưa được commit/push trong report này cho tới bước rà soát cuối.

### Hạng mục chưa xác minh

- PostgreSQL local isolation: không xác minh migrations, trigger, row-level privileges và 4 test PostgreSQL trigger do thiếu credentials local/DB riêng và không có Docker.
- Không chạy Neon production.
- Không có Render preview URL nên không thực hiện GET public preview hoặc đối chiếu commit Render.

## Hotfix phân quyền và hồ sơ ứng viên – 20/12/2026

- Base develop: `9d604d5e1e0d805d4f0a2e3be6c50001d8f76c2a`.
- Sau kiểm tra độc lập phát hiện 3 vấn đề: menu Admin lộ mục không có quyền (backend trả 403), không đổi được vai trò nhân viên cũ, INTAKE chưa xem được đầy đủ hồ sơ ứng viên.
- Đã sửa điều hướng chuyên trách theo permission thực tế; SuperAdmin giữ quyền cũ. Thêm chỉnh sửa nhiều vai trò trên tài khoản nhân viên đã liên kết cùng công ty, giữ bản ghi grant và thu hồi quyền bằng active=False, chặn OWNER hoặc nhân viên công ty khác.
- Thêm trang hồ sơ ứng viên chỉ đọc, ảnh đại diện, thông tin cá nhân, kỹ năng/chứng chỉ và tệp minh chứng. CV lấy từ bản đính kèm đơn ứng tuyển, không mở lịch sử CV riêng tư. Kiểm tra phạm vi công ty và phân công ở cả URL trang và từng URL tệp; từ chối khi quyền bị thu hồi, sai ứng viên hoặc không còn trong hàng đợi. Tệp bị mất trả 404, không cache.
- Không thêm model/migration. Không sửa main hoặc kết nối Neon production.

| Kiểm tra độc lập sau hotfix | Kết quả |
| --- | --- |
| 6 test hồi quy mới | PASS (2.445 giây) |
| Full Django test suite | 810 test, 805 PASS, 5 SKIP, 0 FAIL (102.139 giây) |
| URL audit | 15 vai trò, 142 named URL, 2.230 GET, 1.215 POST; không có 5xx bất thường |
| Navigation audit | 3.569 GET targets, 397 POST targets |
| Django admin pages | 65 PASS |
| Python compileall, Django check | PASS |
| makemigrations --check --dry-run | PASS, No changes detected |
| HTML template compilation | 102 HTML, PASS |
| JavaScript | 7 file syntax PASS; chat keyboard, chat mutations và trends chart PASS |

5 SKIP gồm 4 test trigger PostgreSQL (SQLite cô lập) và 1 test Playwright (dependency/browser chưa có trong môi trường test hiện tại). CSS không thay đổi, chưa chạy lại parser CSS. Chưa nghiệm thu trình duyệt với hotfix này, chưa xác minh PostgreSQL và commit đang chạy trên Render. Cần triển khai thật và xác minh nhóm chuyên trách đã được seed bằng quy trình quản trị an toàn; không tự chạy thao tác production trong phiên này.

## Phase 1–2: INTAKE, INTERVIEWER và MENTOR – 20/12/2026

Base develop: `e0a4426f359db4a2e873e68aaf0585ca9bb529ca`.

- Khôi phục đăng ký sinh viên/doanh nghiệp ở thanh điều hướng khách; chuyển chat sang INTAKE hoạt động. Nếu có nhiều INTAKE, tin mới của sinh viên gửi đến grant hoạt động đầu tiên theo ID; các INTAKE cùng công ty có thể mở trao đổi. Không fallback gửi OWNER. Tin cũ còn trong thời hạn lưu vẫn giữ nguyên; quyền truy cập theo vai trò mới.
- INTERVIEWER đã được phân công, lịch xác nhận và đã đến giờ mới được quyết định. Hiển thị vị trí từ tin đăng; nhận sinh viên phải chọn MENTOR, từ chối phải ghi lý do. Lịch phỏng vấn hết hiệu lực được xử lý bằng nghiệp vụ hiện có, lịch sử giữ lại.
- MENTOR: danh sách sinh viên được giao, kế hoạch, nhiệm vụ và gia hạn/hủy, nộp lại và nhận xét có lịch sử, đánh giá tuần theo trọng số 25/30/20/15/10, lịch hướng dẫn và hủy lịch, nhật ký, thống kê và tổng kết. Bài nộp tệp tối đa 5 MiB dùng DatabaseStorage với prefix riêng (không bị retention chat). Chủ doanh nghiệp có quyền xem workspace, không được sửa qua workspace MENTOR. Các hành vi cũ của chủ doanh nghiệp ở tiến độ vẫn được giữ để tương thích. Báo cáo có chức năng in/lưu PDF bằng trình duyệt, không có bộ sinh PDF server.
- Migration mới `progress.0002_guidancesession_learningplan_learningtask_and_more`: 5 bảng và 7 quan hệ mới; bảng bài nộp giữ lịch sử và tệp riêng tư. Không xóa bảng/dữ liệu tồn tại.

| Kiểm tra | Kết quả |
| --- | --- |
| Phase 1: focused + URL audit | 88 PASS; 142 named URL, 15 vai trò, 2.230 GET và 1.215 POST |
| Phase 2: luồng mentor–sinh viên và phân quyền | 2 PASS |
| Kiểm thử lại các contract thay đổi | 21 PASS |
| Full suite cuối | 814 test: 809 PASS, 5 SKIP, 0 FAIL (88,663 giây) |
| URL audit cuối | 144 named URL, 15 vai trò, 2.260 GET, 1.230 POST |
| Django admin | 65 trang PASS |
| Python | AST 345 file, compileall PASS |
| Django check, makemigrations --check --dry-run | PASS; không migration thiếu |
| Migration trên SQLite tạm | migrate từ rỗng, rollback progress 0002, apply lại và migrate --check PASS |
| Template | compile 101 template PASS (apps/templates) |
| JavaScript | 7 file syntax PASS, 3 script chat keyboard/mutations/trends PASS |

Lần chạy full đầu phát hiện 6 assertion theo yêu cầu cũ: 1 test báo cáo qua chat OWNER, 4 assertion navbar ẩn đăng ký, 1 test inventory chưa khai báo 5 model mới. Đã chỉnh contract kiểm thử theo yêu cầu mới, bổ sung kiểm tra quyền INTAKE/OWNER và 7 quan hệ; không bỏ test. Full suite chạy lại đạt như bảng trên.

5 SKIP: 4 bài PostgreSQL trigger và 1 bài Playwright. Máy hiện có wrapper Chromium nhưng thiếu binary thực thi (/usr/lib/chromium/chromium), nên chưa nghiệm thu responsive, print/PDF và JS bằng browser thực. Không kết nối Neon production. Nếu Render dùng runtime role khác migration owner và không có default privileges, cần cấp CRUD giới hạn trên 5 bảng progress mới cùng USAGE/SELECT sequence tương ứng trước khi nghiệm thu runtime. Không tự thay đổi quyền Neon. Chưa xác minh commit Render đang chạy. Phase 3–4 (gộp form đăng tin/lịch tự tính, tổ chức Admin) nằm ngoài phạm vi lần này.

## Phase 3–4 — 20/12/2026

- Phase 3: form đăng/sửa tin tích hợp kỹ năng, lịch theo thứ và ca bắt buộc; server tính tổng giờ/tuần theo hợp các khoảng giờ, không đếm trùng; tổng giờ kỳ học việc theo ngày thực tế. Giờ/tuần lưu đến hai chữ số thập phân, matching quy đổi về phút. Tin hợp lệ từ doanh nghiệp đã xác minh được đăng trực tiếp, không cần Admin duyệt. Tin PENDING cũ không tự công khai: doanh nghiệp phải chủ động đăng lại. Các URL cũ còn cần cho tương thích được giữ, trang lịch tiếp nhận chỉ xem và dẫn về form sửa tin.
- Phase 4: SuperAdmin và sáu ban (quản lý sinh viên, quản lý doanh nghiệp, kiểm duyệt minh chứng gồm chứng chỉ và pháp lý, xử lý báo cáo vi phạm gồm tin đăng và tài khoản, danh mục, thống kê). Ban xử lý báo cáo có thể xử lý/gỡ tin vi phạm và khóa tài khoản là đối tượng của báo cáo được giao, không có quyền quản lý tài khoản toàn hệ thống. Bỏ hàng đợi và nút phê duyệt tin trước khi xuất bản; URL POST phê duyệt cũ trả 410 khi có quyền truy cập tương ứng. Helper Python cũ còn để tương thích nội bộ, không mở qua web.
- Migration: moderation 0005 (quyền khóa từ báo cáo), accounts 0004 (gộp ban, chuyển thành viên và cập nhật quyền), opportunities 0002 (giờ yêu cầu dạng thập phân). Giữ nhóm tùy chỉnh và quyền riêng cấp trực tiếp; migration gộp thành viên nhóm cũ không tự khôi phục khi rollback. Cần sao lưu trước khi nâng cấp production.

| Kiểm tra sau khi hoàn thành Phase 3–4 | Kết quả |
| --- | --- |
| Full Django suite | 820 test: 815 PASS, 5 SKIP, 0 FAIL (89,446 giây) |
| URL audit | 144 named URL, 14 nhóm vai trò, 2.113 GET, 1.148 POST |
| Django admin | 65 trang PASS |
| Python | AST 350 file ứng dụng/cấu hình/công cụ, compileall PASS |
| Django check / makemigrations --check --dry-run | PASS, không migration thiếu |
| Migration SQLite | Migrate từ rỗng và nâng từ Phase 2; giữ tin/đơn, chuyển đúng thành viên, giữ nhóm tùy chỉnh; migrate --check PASS |
| Template Django | 102 template compile PASS |
| JavaScript | 9 file syntax PASS, 4 bài kiểm tra Node PASS (chat keyboard, chat mutations, trends, opportunity composer) |

Lần full suite đầu có 1 assertion còn đòi quyền review tin đã bỏ; cập nhật contract để xác nhận quyền cũ bị từ chối, chạy lại toàn bộ đạt kết quả trên. HTTP 302/403/404/405/410 được chấp nhận khi đúng hợp đồng điều hướng, phân quyền và phương thức, không phải mọi URL đều phải 200.

Giới hạn nghiệm thu: 4 bài trigger PostgreSQL và 1 bài Playwright SKIP vì thiếu PostgreSQL độc lập và binary Chromium. Chưa kiểm tra trực tiếp Neon production, browser responsive thực, hoặc commit đang chạy trên Render. Kiểm thử không dùng dữ liệu thật; không cập nhật nhánh main.

## Gộp điều hướng lịch tiếp nhận — 20/12/2026

Bỏ mục Lịch tiếp nhận ở sidebar doanh nghiệp và liên kết mở trang lịch riêng ở chi tiết tin. Form đăng/sửa tin vẫn có lịch, ca bắt buộc, tổng giờ; lịch phỏng vấn không đổi. URL cũ được giữ cho các bookmark (không thay đổi quyền hoặc dữ liệu). Không cần migration mới.

Kiểm thử bổ sung xác nhận sidebar không có link lịch tiếp nhận riêng trên danh sách, đăng, sửa, và chi tiết tin; form giữ trường ca và tổng giờ; lịch phỏng vấn và URL cũ vẫn hoạt động. Focused: 6 PASS. Full suite trên SQLite (`config.schema_test_settings`): 821 test, 816 PASS, 5 SKIP, 0 FAIL (125,127 giây). URL audit: 144 URL, 14 nhóm vai trò, 2.113 GET, 1.148 POST; 65 trang Django admin. Compileall, Django check, makemigrations --check --dry-run, migrate --check trên DB local: PASS. 4 test PostgreSQL và 1 Playwright chưa chạy; chưa xác minh Render.

## Phản hồi form đăng tin — 20/12/2026

Log production do người dùng cung cấp chỉ ghi GET notifications/unread-count (200), không có POST đăng tin; chưa xác nhận nguyên nhân thực tế. Sửa một nguyên nhân có thể tái hiện từ thuộc tính pattern cũ: chấp nhận H:MM hoặc HH:MM ở server và preview JS; novalidate để chuyển lỗi về Django (không bỏ kiểm tra nghiệp vụ); hiển thị tổng hợp lỗi có liên kết tới trường, trạng thái đang gửi và focus thông báo lỗi. Dòng loại bỏ không chặn submit. Test đăng tin với 8:00, ca sai đã xóa, xác minh tin xuất hiện khi sinh viên tìm kiếm; lỗi dữ liệu trả về thông báo và không tạo tin; dòng trống mặc định không chặn đăng. Focused 9 PASS, Node PASS. Full suite dùng config.settings (SQLite với migration thực): 824 test, 819 PASS, 5 SKIP, 0 FAIL (86,308 giây); 144 URL / 14 vai trò, 2.113 GET, 1.148 POST, 65 trang Django admin. Django check, compileall, JS syntax và migration dry-run PASS; không cần migration mới. Chưa kiểm tra trình duyệt thực hoặc Render/Neon production.

## Hộp thư tiếp nhận hồ sơ và chọn giờ — 20/12/2026

Bổ sung hộp thư `/messaging/` cho sinh viên và nhân viên INTAKE, gồm cả hồ sơ mới chưa có tin, số tin chưa đọc và phân trang; menu và nút ở trang hồ sơ/công việc. Tái sử dụng trò chuyện theo application, tệp, sửa/thu hồi, retention 7 ngày. Quyền theo công ty đã xác minh và grant INTAKE còn hoạt động; sinh viên chỉ xem đơn của mình. Khi có nhiều INTAKE, sinh viên trả lời người gửi gần nhất còn quyền (trong 7 ngày), nếu không có thì dùng grant hoạt động đầu tiên; các INTAKE cùng công ty vẫn có quyền mở luồng trao đổi như trước. Các vai trò khác không có quyền chat trừ khi được cấp thêm INTAKE. Không cần migration.

Form đăng/sửa tin dùng hai danh sách giờ/phút với dấu hai chấm ở giữa. Hỗ trợ 00:00–23:59 và 24:00 chỉ cho kết thúc; không chấp nhận thiếu một phần hoặc 24:01; giữ POST định dạng HH:MM cũ để tương thích. Giữ phép tính theo phút, ca bắt buộc và tổng kỳ.

Kiểm thử tập trung: 59 PASS (workflow/chat/composer ban đầu), 22 PASS (bổ sung hộp thư, phân quyền, chuyển tiếp, người nhận phản hồi, dropdown và biên giờ); Node PASS. Full suite với migration SQLite thực: 828 test, 823 PASS, 5 SKIP, 0 FAIL (83,178 giây); 145 URL/14 nhóm vai trò, 2.129 GET, 1.148 POST, 65 trang Django admin. Django check, migration dry-run, compileall, Node syntax PASS. Chưa thử trên browser thực, PostgreSQL hoặc Render production; CSS không có parser độc lập trong môi trường này. Không thay đổi dữ liệu production.

## Lịch phỏng vấn cho INTERVIEWER — 20/12/2026

Nhân viên phỏng vấn có mục Lịch, cùng giao diện tuần và lọc theo tin như chủ doanh nghiệp nhưng chỉ xem các lịch được giao cho grant còn hiệu lực. Nút Nhận sinh viên/Không nhận xuất hiện tại lịch và công việc, chỉ thực thi khi sinh viên đã xác nhận và đến giờ phỏng vấn theo quy tắc hiện có. Nhận yêu cầu chọn Mentor và giữ vị trí từ tin; từ chối yêu cầu lý do. Quyết định từ lịch sử dụng workflow hiện có, kiểm tra chính xác appointment/assignment dưới khóa transaction, trở về tuần và bộ lọc cũ. Hủy/từ chối lịch không hiện trên lịch tuần hoặc danh sách sắp tới, quyết định tuyển nhận/từ chối cũng ẩn lịch; dữ liệu lịch sử vẫn giữ. Lịch tự làm mới theo thông báo hoặc mỗi khoảng 30 giây, hoãn thay fragment nếu người dùng mở form quyết định; server vẫn kiểm tra trạng thái khi submit.

Focused 28 PASS (lịch, quyền, chuyển tiếp mentor, từ chối, hủy, stale appointment). Full Django suite SQLite migration thực: 831 test, 826 PASS, 5 SKIP, 0 FAIL (96,654 giây). 145 URL / 14 vai trò, 2.129 GET, 1.148 POST và 65 trang Django admin. Django check, compileall và migration dry-run PASS; không cần migration mới. Node syntax và test mô phỏng poll/không thay form mở PASS. Chưa thử browser thực, 4 PostgreSQL và 1 Playwright vẫn SKIP; chưa xác minh Render và không thao tác Neon.

## Quyết định tuyển trước giờ phỏng vấn — 21/12/2026

INTERVIEWER được nhận hoặc từ chối sinh viên ngay khi lịch được xác nhận, không phải đợi đến giờ bắt đầu. Áp dụng tại lịch tuần, lịch sắp tới và trang Công việc. Lịch chưa xác nhận vẫn không cho quyết định; kiểm tra grant, lịch đúng phân công đang hiệu lực, lý do từ chối, người hướng dẫn và điều kiện tuyển vẫn giữ nguyên. Khi nhận trước giờ hẹn, lịch tương lai chuyển CANCELLED (không đánh dấu đã phỏng vấn); khi từ chối, lịch cũng chuyển CANCELLED. Cả hai trường hợp ẩn lịch khỏi calendar nhưng giữ lịch sử; luồng thông báo và giao Mentor giữ nguyên.

Focused: 29 PASS. Full suite SQLite chạy migration thực: 832 test, 827 PASS, 5 SKIP, 0 FAIL (116,569 giây). URL audit: 145 URL / 14 vai trò, 2.129 GET, 1.148 POST, 65 trang Django admin. Django check, makemigrations --check --dry-run, migrate --check (DB local), compileall, 107 template compile, JS syntax và 5 test Node PASS. Không cần migration mới. 4 test PostgreSQL và 1 Playwright chưa chạy; chưa xác minh deploy Render, không sửa Neon production hoặc main.

## Điều hướng Tiến độ học việc cho sinh viên — 21/12/2026

Thêm mục Tiến độ học việc trong sidebar, URL GET /progress/ dành riêng cho sinh viên đang hoạt động. Danh sách lấy đơn của chính sinh viên ở trạng thái ACCEPTED, IN_PROGRESS, COMPLETED, CANCELLED, ưu tiên đang học việc; không phụ thuộc thông báo. Hiển thị số nhiệm vụ đã hoàn thành trên tổng nhiệm vụ không bị hủy và phần trăm nhật ký gần nhất (không đồng nhất hai chỉ số); nếu chưa có nhật ký thì báo rõ. Từ danh sách hoặc đơn ứng tuyển có thể đi thẳng đến workspace kế hoạch/nhiệm vụ/đánh giá, nhật ký có URL riêng khi đã bắt đầu. Trạng thái kết thúc giữ lịch sử và quyền chỉ xem theo quy tắc hiện hành.

Focused 103 PASS; full suite SQLite chạy migration thực: 835 test, 830 PASS, 5 SKIP, 0 FAIL (110,724 giây). URL audit 146 URL / 14 vai trò, 2.143 GET, 1.148 POST, 65 trang Django admin. Django check, migration dry-run (không migration mới), compileall, 108 template compile, JS syntax và 5 Node test PASS. DB local cũ còn 4 migration từ các phase trước; thử nâng cấp trên bản sao SQLite biệt lập và migrate --check PASS, giữ nguyên DB gốc. 4 PostgreSQL và 1 Playwright SKIP; chưa xác minh Render, không thay đổi Neon production hoặc main.

## Gộp ban quản lý người dùng — 21/12/2026

SuperAdmin và năm ban chuyên trách. Ban quản lý người dùng thay cho hai ban quản lý hồ sơ sinh viên/doanh nghiệp; có cả hai quyền accounts.manage_students và accounts.manage_companies, không được cấp quyền xác minh, xử lý báo cáo hoặc phân quyền quản trị. Menu theo permission có cả hai mục Sinh viên và Doanh nghiệp; không đổi URL, quy tắc khóa/mở khóa hay luồng thông báo các ban khác. Quyền riêng và nhóm tùy chỉnh khác vẫn được giữ. Migration accounts 0005 chuyển toàn bộ thành viên hai ban cũ vào nhóm mới (kể cả thành viên thuộc cả hai), xóa hai nhóm cũ; đặt đúng hai quyền mặc định, không sao chép quyền bổ sung đã tùy chỉnh riêng trên hai nhóm bị bỏ để tránh cấp lan quyền. Không đổi tài khoản, lịch sử nghiệp vụ hay cờ SuperAdmin. Migration không đảo ngược tự động được vì mất phân biệt thành viên ban cũ: cần backup trước nâng cấp production.

Focused: 56 PASS; một assertion ban đầu dùng tài khoản chưa verified (mở khóa đúng nghiệp vụ về PENDING) đã sửa fixture verified và chạy lại đạt. Full suite SQLite migration thực: 836 test, 831 PASS, 5 SKIP, 0 FAIL (86,445 giây). URL audit 146 URL / 13 vai trò, 1.994 GET, 1.066 POST, 65 trang Django admin. Django check, migration dry-run (không thiếu migration), nâng cấp SQLite biệt lập từ 0004 có thành viên mô phỏng, migrate --check, compileall, 108 template compile, JS syntax và 5 bài Node PASS. Test thông báo xác nhận user manager không nhận nhầm thông báo minh chứng/pháp lý/báo cáo. 4 PostgreSQL và 1 Playwright SKIP; chưa xác minh Render, không thao tác trực tiếp Neon hoặc cập nhật main.

## Chuyển thống kê về SuperAdmin — 21/12/2026

Bỏ Ban thống kê và báo cáo; còn SuperAdmin và bốn ban chuyên trách. Migration accounts 0006 chỉ xóa nhóm thống kê cũ, không xóa tài khoản, không chuyển thành SuperAdmin, giữ nhóm khác/quyền riêng. Thành viên chỉ thuộc nhóm cũ cần được phân công nhóm khác nếu tiếp tục quản trị. Các quyền dashboard cũ vẫn tồn tại trong dữ liệu Django để tương thích lịch sử nhưng không còn được cấp qua giao diện và không cho phép truy cập thống kê, kể cả qua URL hoặc quyền riêng: server kiểm tra SuperAdmin cho toàn bộ trang thống kê và xuất báo cáo. Menu tương ứng chỉ hiện cho SuperAdmin; các số đếm/tác vụ nghiệp vụ riêng theo quyền mỗi ban ở tổng quan vẫn giữ. Không đổi công thức tổng hợp, biểu đồ hoặc định dạng xuất. Migration không tự đảo ngược thành viên cũ.

Focused 116 PASS. Full Django suite SQLite migration thực: 837 test, 832 PASS, 5 SKIP, 0 FAIL (117,872 giây). URL audit: 146 URL / 12 vai trò, 1.838 GET, 984 POST, 65 trang Django admin. Django check, migration dry-run, nâng cấp từ accounts 0005 trên SQLite biệt lập có thành viên mô phỏng và migrate --check, compileall, 108 template compile, JS syntax, 5 test Node PASS. 4 PostgreSQL và 1 Playwright SKIP; chưa xác minh deploy Render, không thao tác trực tiếp Neon hoặc main.

## Thêm và xóa quản trị viên — 21/12/2026

Hiện liên kết Thêm quản trị viên ở sidebar khi có quyền create_admin_account, kể cả SuperAdmin đã có quyền manage_permissions; nút CTA rõ ràng ở danh sách và lối về danh sách từ form tạo. Bổ sung luồng GET xác nhận/POST xóa quản trị viên (chỉ SuperAdmin, không tự xóa hoặc xóa SuperAdmin khác, lý do bắt buộc, CSRF). Xóa logic: accounts 0007 thêm admin_removed_at; khóa, vô hiệu hóa staff/password/OTP, thu hồi group/direct permissions và phiên đăng nhập, từ chối phân quyền lại; chuyển sang tab Đã xóa, giữ email và bản ghi lịch sử, không tái sử dụng email hay khôi phục qua UI. Báo cáo IN_REVIEW của người bị xóa trở về OPEN chưa phân công, báo cáo đã xử lý giữ nguyên; audit ghi actor, target, lý do và số báo cáo trả về hàng đợi. Không xóa dữ liệu nghiệp vụ vật lý.

Focused 77 PASS. Full Django suite SQLite migration thực: 840 test, 835 PASS, 5 SKIP, 0 FAIL (126,108 giây). URL audit 147 URL / 12 vai trò, 1.854 GET, 996 POST, 65 trang Django admin. Django check, migration dry-run, nâng cấp bản sao SQLite từ 0006 (giữ số tài khoản và marker NULL), migrate --check, compileall, 109 template compile, JS syntax và 5 bài Node PASS. 4 test PostgreSQL và 1 Playwright SKIP; chưa xác minh Render, không thao tác trực tiếp Neon hoặc main.
