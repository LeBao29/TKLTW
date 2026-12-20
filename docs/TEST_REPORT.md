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
