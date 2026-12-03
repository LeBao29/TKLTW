import os
from django.core.exceptions import ValidationError

ALLOWED_EVIDENCE_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}
MAX_EVIDENCE_SIZE = 10 * 1024 * 1024  # 10 MB theo IPO MD077/MD080


def validate_evidence_file(uploaded_file):
    if not uploaded_file:
        return
    if uploaded_file.size > MAX_EVIDENCE_SIZE:
        raise ValidationError("Tệp minh chứng không được vượt quá 10 MB.")
    ext = os.path.splitext(uploaded_file.name)[1].lower()
    if ext not in ALLOWED_EVIDENCE_EXTENSIONS:
        raise ValidationError("Chỉ chấp nhận tệp định dạng PDF, JPG hoặc PNG.")
