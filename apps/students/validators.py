"""Kiểm tra tệp tải lên theo phần mở rộng, dung lượng và chữ ký byte (magic bytes)."""
import os

from django.core.exceptions import ValidationError
from core.file_limits import MAX_PRIVATE_FILE_MIB

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
EVIDENCE_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}


def _read_header(file_obj, length: int = 12) -> bytes:
    pos = file_obj.tell() if hasattr(file_obj, "tell") else None
    try:
        if hasattr(file_obj, "seek"):
            file_obj.seek(0)
        return file_obj.read(length)
    finally:
        if pos is not None and hasattr(file_obj, "seek"):
            file_obj.seek(pos)


def _is_valid_image_header(header: bytes) -> bool:
    return (
        header.startswith(b"\xff\xd8\xff")  # JPEG
        or header.startswith(b"\x89PNG\r\n\x1a\n")  # PNG
        or (header[:4] == b"RIFF" and header[8:12] == b"WEBP")  # WEBP
    )


def _is_valid_pdf_header(header: bytes) -> bool:
    return header.startswith(b"%PDF-")


def validate_image_file(file_obj, max_mb: int = MAX_PRIVATE_FILE_MIB) -> None:
    if not file_obj:
        return
    ext = os.path.splitext(file_obj.name)[1].lower()
    if ext not in IMAGE_EXTENSIONS:
        raise ValidationError("Ảnh chỉ chấp nhận định dạng JPG, PNG hoặc WEBP.")
    max_mb = min(max_mb, MAX_PRIVATE_FILE_MIB)
    if file_obj.size > max_mb * 1024 * 1024:
        raise ValidationError(f"Kích thước ảnh không được vượt quá {max_mb} MB.")
    if not _is_valid_image_header(_read_header(file_obj)):
        raise ValidationError("Nội dung tệp ảnh không hợp lệ.")


def validate_pdf_file(file_obj, max_mb: int = MAX_PRIVATE_FILE_MIB) -> None:
    if not file_obj:
        return
    ext = os.path.splitext(file_obj.name)[1].lower()
    if ext != ".pdf":
        raise ValidationError("CV chỉ chấp nhận tệp định dạng PDF.")
    max_mb = min(max_mb, MAX_PRIVATE_FILE_MIB)
    if file_obj.size > max_mb * 1024 * 1024:
        raise ValidationError(f"Kích thước tệp PDF không được vượt quá {max_mb} MB.")
    if not _is_valid_pdf_header(_read_header(file_obj)):
        raise ValidationError("Nội dung tệp PDF không hợp lệ.")


def validate_evidence_file(file_obj, max_mb: int = MAX_PRIVATE_FILE_MIB) -> None:
    if not file_obj:
        return
    ext = os.path.splitext(file_obj.name)[1].lower()
    if ext not in EVIDENCE_EXTENSIONS:
        raise ValidationError("Minh chứng chỉ chấp nhận tệp PDF, JPG hoặc PNG.")
    max_mb = min(max_mb, MAX_PRIVATE_FILE_MIB)
    if file_obj.size > max_mb * 1024 * 1024:
        raise ValidationError(f"Kích thước tệp minh chứng không được vượt quá {max_mb} MB.")
    header = _read_header(file_obj)
    if ext == ".pdf" and not _is_valid_pdf_header(header):
        raise ValidationError("Nội dung tệp PDF không hợp lệ.")
    if ext in {".jpg", ".jpeg", ".png"} and not _is_valid_image_header(header):
        raise ValidationError("Nội dung tệp ảnh minh chứng không hợp lệ.")
