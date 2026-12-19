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
