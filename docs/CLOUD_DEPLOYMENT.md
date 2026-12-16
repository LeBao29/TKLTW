# Cloud preview (develop)
Use Render Singapore and a new Neon PostgreSQL database. No local DB migration or data copy is performed.
Manual Render Web Service: Python, branch develop, build `bash build.sh`, start `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`.
Set DJANGO_SETTINGS_MODULE=config.production_settings, DJANGO_SECRET_KEY (random secret), DATABASE_URL (Neon runtime URL), MIGRATION_DATABASE_URL (direct non-pooled Neon owner URL). Render supplies RENDER_EXTERNAL_HOSTNAME. Both database URLs must target the same intended cloud database. Prefer a separate restricted runtime role, with table/sequence permissions provisioned after migrations; using the owner for both is only acceptable for a disposable private preview, not public production.
Build runs check, collectstatic and real migrations. Do not run tests against the live Neon database. Review migration plan before subsequent releases; build migrations are not rolled back by Render on deploy failure.
Email OTP requires RESEND_API_KEY and DEFAULT_FROM_EMAIL with a verified sender. Without them email fails rather than printing OTP to logs. Media storage is local and ephemeral; do not upload real CVs/documents until private durable object storage is configured. No local records are imported automatically. Application workflow integration and cloud regression remain to be verified before public launch.


### Optional Brevo transactional email

Set `EMAIL_PROVIDER=brevo`, `BREVO_API_KEY` (transactional email access), and `DEFAULT_FROM_EMAIL` (verified Brevo sender) in Render Environment. Save and deploy. Existing installations default to Resend if EMAIL_PROVIDER is unset. Never commit credentials. Verify transactional sending is enabled and test OTP delivery to multiple recipients; API acceptance does not guarantee inbox delivery. A verified sending domain may be required for reliable delivery. No database migration is needed for this change.

### Neon media storage
Production uses DatabaseStorage and the additive mediafiles migration. The runtime role needs SELECT, INSERT, DELETE on interndn_media_file; grant these via the Neon owner if not inherited from default privileges. Existing local media is not copied automatically; re-upload missing files or import a backup with original names. Maximum file size is 5 MiB. Private files are served only through existing authorized Django views. No Supabase configuration is required.


### Opportunity lifecycle (MD024, MD030, MD031, MD083, MD092)

Published or paused listings expire after the application deadline or learning end date (inclusive dates in the configured Vietnam timezone). The search, application form, employer/admin lists and statistics enforce this immediately, even while Render is asleep. Production traffic persists due expiry states automatically, with a throttled check. For scheduled maintenance, run `python manage.py expire_opportunities` under the production settings with the intended runtime database; the command changes statuses only and is idempotent. No dedicated cron service is required for correct display or application eligibility.

Renewal is available to the owner of published, paused or expired listings. Extending the deadline (and end date if needed) submits the existing listing for re-review without deleting applications or prior moderation records. The revision action hides an existing listing and permits editing its schedule and details in draft, followed by re-submission. Previously reviewed listings cannot be hard-deleted through the employer workspace. The reviewer sees the learning period, weekly shifts and any validation issues. Approval checks the job dates, requested hours and distinct configured shift minutes. No schema migration is required.
