# Cloud preview (develop)
Use Render Singapore and a new Neon PostgreSQL database. No local DB migration or data copy is performed.
Manual Render Web Service: Python, branch develop, build `bash build.sh`, start `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`.
Set DJANGO_SETTINGS_MODULE=config.production_settings, DJANGO_SECRET_KEY (random secret), DATABASE_URL (Neon runtime URL), MIGRATION_DATABASE_URL (direct non-pooled Neon owner URL). Render supplies RENDER_EXTERNAL_HOSTNAME. Both database URLs must target the same intended cloud database. Prefer a separate restricted runtime role, with table/sequence permissions provisioned after migrations; using the owner for both is only acceptable for a disposable private preview, not public production.
Build runs check, collectstatic and real migrations. Do not run tests against the live Neon database. Review migration plan before subsequent releases; build migrations are not rolled back by Render on deploy failure.
Email OTP requires RESEND_API_KEY and DEFAULT_FROM_EMAIL with a verified sender. Without them email fails rather than printing OTP to logs. Media storage is local and ephemeral; do not upload real CVs/documents until private durable object storage is configured. No local records are imported automatically. Application workflow integration and cloud regression remain to be verified before public launch.


### Optional Brevo transactional email

Set `EMAIL_PROVIDER=brevo`, `BREVO_API_KEY` (transactional email access), and `DEFAULT_FROM_EMAIL` (verified Brevo sender) in Render Environment. Save and deploy. Existing installations default to Resend if EMAIL_PROVIDER is unset. Never commit credentials. Verify transactional sending is enabled and test OTP delivery to multiple recipients; API acceptance does not guarantee inbox delivery. A verified sending domain may be required for reliable delivery. No database migration is needed for this change.


### Private Supabase Storage
Create a private bucket interndn-media in Supabase Storage. Set SUPABASE_URL (HTTPS project URL), SUPABASE_SERVICE_ROLE_KEY (server-only service role key), SUPABASE_STORAGE_BUCKET=interndn-media in Render Environment. Never expose the key in browser code. All three variables are required when enabling this backend. Neon URLs remain unchanged. Existing local files are not copied automatically; back them up and upload with the same object names before switching. Existing Django authorized media views stream private objects. Verify uploads and downloads with disposable files after deployment.
