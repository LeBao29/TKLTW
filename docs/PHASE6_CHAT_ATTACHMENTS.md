# Chat attachments and keyboard submission

- Students and employers can send a message with text, one attachment or both, subject to existing conversation permissions.
- Enter submits; Shift+Enter inserts a newline; IME composition is not interrupted. A selected attachment can be removed before sending.
- Supported: JPG/JPEG/PNG, PDF, DOCX, XLSX, maximum 5 MiB each. Server checks size and file-type structure; these checks are not malware scanning. Images are previewed inline, documents downloaded as attachments.
- Binary data is saved in the existing `interndn_media_file` table through DatabaseStorage. Files use unique private keys, not public media URLs. The download/preview endpoint checks application ownership and message membership, and rejects expired/missing files.
- Messages and files are inaccessible at age seven days. Existing traffic-triggered retention deletes both rows transactionally; actual deletion can wait until Render receives traffic after sleeping. No changes to CV, certificates, or other uploaded files.
- Migration `messaging.0002_message_attachments` adds metadata and preserves existing text messages. Ordering by created_at and pk is now explicit.
- Render's existing build script applies migrations using MIGRATION_DATABASE_URL. No new environment variable or storage service is needed.
- Local checks: `python manage.py test --noinput`, `python manage.py makemigrations --check --dry-run`, `node tools/test_chat_keyboard.js`. The full route audit covers guest, student, employer and admin, including the new download URL.
