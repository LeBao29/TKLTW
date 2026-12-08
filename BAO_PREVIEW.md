# Standalone preview — Bảo
Run on Windows from repository root:
```powershell
python -m pip install -r requirements-bao.txt
python -m django check --settings=bao_demo.settings
python -m django test bao_demo --settings=bao_demo.settings
python -m django runserver 127.0.0.1:8000 --settings=bao_demo.settings
```
Open http://127.0.0.1:8000/. No migration needed. Signed cookie sessions are for local demo only; do not enter private data. No PostgreSQL access. The preview has a 12-interval limit, supports add/delete and weekly statistics, and is not production CRUD. Pure interval and scoring functions are initial integration building blocks. Import, editing, work preferences, employer schedule, weekly matching adapter, feedback, authorization and ORM persistence remain pending. Do not merge this preview harness into production unchanged.