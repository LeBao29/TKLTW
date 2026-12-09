# Standalone preview — Bảo
Run on Windows from repository root:
```powershell
python -m pip install -r requirements-bao.txt
python -m django check --settings=bao_demo.settings
python -m django test bao_demo --settings=bao_demo.settings
python -m django runserver 127.0.0.1:8000 --settings=bao_demo.settings
```
Open http://127.0.0.1:8000/. No migration needed. Signed cookie sessions are for local demo only; do not enter private data. No PostgreSQL access. The preview has a 12-interval limit, supports add/delete and weekly statistics, and is not production CRUD. Pure interval and scoring functions are initial integration building blocks. Import, editing, work preferences, employer schedule, weekly matching adapter, feedback, authorization and ORM persistence remain pending. Do not merge this preview harness into production unchanged.

## Preview update
Added edit, preference, upload/confirm, employer shifts and comparison screens. This is still a session-only local prototype: 12 student intervals, 6 shifts, one simulated student/employer, no authorization or ORM. ICS recurrence/overrides are explicitly rejected. Import does not fully implement conflict checks. Matching candidate list and recommendation still pending. Do not merge into develop unchanged. Tests are provided but not executed here.


## Unified schedule navigation
Open `/` and use its five tabs. Existing endpoints remain available for form submissions. The employer tab simulates the employer role; there is no real authentication yet. This is still a preview, not a production merge candidate.


## Import dates automatically
Select an XLSX or ICS file. Dates come from the file; no manual date range is required. Preview and confirm (MD033), then the calendar opens the imported week. Existing exact duplicates are skipped. Local preview limits and ICS recurrence restrictions still apply.


## Application schedule flow (simulation)
Student calendar now has three tabs. Open /employer/ to define a single demo opportunity's shifts, /opportunities/ to view automatic fit and apply. Employer can send a snapshot of the shifts, and student can confirm only if the current schedule still satisfies mandatory shifts or request a change. No manual comparison dates. Application submission in this preview is simulated and allowed even if data is incomplete; real eligibility and application policies must be enforced by the integration owner. No real notification, multi-user access, ORM or application state integration. Do not merge the demo harness unchanged. Tests added; execution not verified.


## Matching preview (MD052–MD057)
Open /matching/ and edit the test profile. The five fixture jobs use the week of first visit. Their scores are calculated from the actual session calendar, not constants. /matching/candidates/ uses the same service for a single simulated student. Recommendations require eligibility and >=60; skipped items remain visible in all opportunities, interested items are saved separately. Shared CSS copied from develop c5bf830 into a namespaced preview directory; no develop merge. No real ORM, cross-account authorization, actual candidate/application list, or production integration. Existing single-opportunity application simulation is separate from these five fixtures. Tests added but not executed in this environment.


## Two-column search
/search/ is the main preview search UI. CSS extracted from develop's apps/search/templates/search/search_results.html and adapted to concept layout. Filters, selection, computed matching, save and per-job simulated application are wired. /opportunities/ remains the separate legacy proposal simulation; search applications are not yet linked to proposal sending or real applications. No real login or database. Tests added, execution pending.
