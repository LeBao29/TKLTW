"""Kiểm tra tệp tải lên: định dạng, dung lượng theo chính sách lưu trữ và loại tệp thực tế (magic bytes)."""
import os

from django.core.exceptions import ValidationError

from core.file_limits import MAX_PRIVATE_FILE_BYTES, validate_private_file_size

MAX_UPLOAD_BYTES = MAX_PRIVATE_FILE_BYTES
ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}
CONTENT_TYPES = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}


def extension_of(name: str) -> str:
    return os.path.splitext(name or "")[1].lower()


def has_allowed_extension(name: str) -> bool:
    return extension_of(name) in ALLOWED_EXTENSIONS


def _matches_magic(ext: str, head: bytes) -> bool:
    if ext == ".pdf":
        return head.startswith(b"%PDF-")
    if ext == ".png":
        return head.startswith(b"\x89PNG\r\n\x1a\n")
    return head.startswith(b"\xff\xd8\xff")  # jpg/jpeg


def validate_evidence_file(upload) -> None:
    ext = extension_of(upload.name)
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError("Chỉ chấp nhận tệp PDF, JPG hoặc PNG.", code="bad_extension")
    validate_private_file_size(upload)
    head = upload.read(16)
    upload.seek(0)
    if not _matches_magic(ext, head):
        raise ValidationError("Nội dung tệp không khớp với định dạng khai báo.", code="bad_content")
