"""Shared upload size policy for all private database-backed files."""
from django.core.exceptions import ValidationError

MAX_PRIVATE_FILE_MIB = 5
MAX_PRIVATE_FILE_BYTES = MAX_PRIVATE_FILE_MIB * 1024 * 1024


def validate_private_file_size(upload):
    """Reject oversized uploads before DatabaseStorage has to reject them."""
    if upload and upload.size > MAX_PRIVATE_FILE_BYTES:
        raise ValidationError(
            f"Tệp vượt quá dung lượng tối đa {MAX_PRIVATE_FILE_MIB} MB.",
            code="too_large",
        )
