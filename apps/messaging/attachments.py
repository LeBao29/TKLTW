"""Validate and store private, bounded chat uploads in the existing DB store."""
from io import BytesIO
from zlib import error as ZlibError
from pathlib import PurePath
from uuid import uuid4
from zipfile import BadZipFile, ZipFile

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from PIL import Image

from core.file_limits import MAX_PRIVATE_FILE_BYTES, validate_private_file_size

PREFIX = "private/messages/"
MIME_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}
IMAGE_FORMATS = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG"}
ACCEPT = ",".join(MIME_TYPES)


def attachment_mime(name):
    return MIME_TYPES.get(PurePath(name).suffix.lower(), "application/octet-stream")


def validate_attachment(upload):
    """Return safe name, extension and bytes; do not trust browser MIME."""
    validate_private_file_size(upload)
    name = PurePath(str(upload.name).replace("\\", "/")).name
    name = "".join(ch for ch in name if ch.isprintable())
    suffix = PurePath(name).suffix.lower()
    if suffix not in MIME_TYPES:
        raise ValidationError("Chỉ hỗ trợ PDF, DOCX, XLSX, JPG, JPEG và PNG.")
    if len(name) > 255:
        raise ValidationError("Tên tệp quá dài.")
    upload.seek(0)
    data = upload.read(MAX_PRIVATE_FILE_BYTES + 1)
    upload.seek(0)
    if not data:
        raise ValidationError("Tệp đính kèm không được để trống.")
    if len(data) > MAX_PRIVATE_FILE_BYTES:
        raise ValidationError("Tệp vượt quá dung lượng tối đa 5 MB.")
    try:
        if suffix in IMAGE_FORMATS:
            with Image.open(BytesIO(data)) as img:
                if img.format != IMAGE_FORMATS[suffix] or img.width * img.height > 20_000_000:
                    raise ValueError("Unexpected image type or dimensions")
                img.verify()
            with Image.open(BytesIO(data)) as img:
                img.load()
        elif suffix == ".pdf":
            if not data.startswith(b"%PDF-"):
                raise ValueError("Invalid PDF header")
        else:
            with ZipFile(BytesIO(data)) as archive:
                entries = archive.infolist()
                if (len(entries) > 1000 or sum(e.file_size for e in entries) > 50 * 1024 * 1024
                        or any(e.flag_bits & 1 or "vbaproject" in e.filename.lower() for e in entries)):
                    raise ValueError("Unsupported package")
                names = set(archive.namelist())
                required = "word/document.xml" if suffix == ".docx" else "xl/workbook.xml"
                if not {"[Content_Types].xml", required}.issubset(names):
                    raise ValueError("Invalid Office package")
                if archive.testzip() is not None:
                    raise ValueError("Corrupt Office package")
    except (OSError, ValueError, SyntaxError, BadZipFile, RuntimeError, EOFError, ZlibError, Image.DecompressionBombError, NotImplementedError):
        raise ValidationError("Nội dung tệp không đúng định dạng, bị hỏng hoặc không được hỗ trợ.") from None
    return name, suffix, data


def store_attachment(upload):
    # Explicit DB storage in every full runtime so message/file writes roll back together.
    from apps.mediafiles.storage import DatabaseStorage
    name, suffix, data = validate_attachment(upload)
    key = DatabaseStorage().save(f"{PREFIX}{uuid4().hex}{suffix}", ContentFile(data))
    return key, name, len(data)
