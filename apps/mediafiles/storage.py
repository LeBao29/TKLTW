"""Database-backed private file storage; use authorized views for downloads."""
import io
from django.core.exceptions import SuspiciousFileOperation
from django.core.files.base import File
from django.core.files.storage import Storage
from django.db import IntegrityError, transaction
from .models import StoredFile

from core.file_limits import MAX_PRIVATE_FILE_BYTES as MAX_BYTES

class DatabaseStorage(Storage):
    def _open(self, name, mode="rb"):
        if mode not in ("r", "rb"):
            raise ValueError("Read-only file handle")
        try:
            content = StoredFile.objects.values_list("content", flat=True).get(pk=name)
        except StoredFile.DoesNotExist:
            raise FileNotFoundError(name) from None
        return File(io.BytesIO(bytes(content)), name=name)

    def _save(self, name, content):
        data = bytearray()
        for chunk in content.chunks():
            if len(data) + len(chunk) > MAX_BYTES:
                raise SuspiciousFileOperation("Tệp vượt quá giới hạn 5 MiB.")
            data.extend(chunk)
        for _ in range(10):
            try:
                with transaction.atomic():
                    StoredFile.objects.create(name=name, content=bytes(data), size=len(data))
                return name
            except IntegrityError:
                if not self.exists(name):
                    raise
                name = self.get_available_name(name, max_length=255)
        raise OSError("Không thể tạo tên tệp duy nhất.")

    def exists(self, name):
        return StoredFile.objects.filter(pk=name).exists()

    def size(self, name):
        try:
            return StoredFile.objects.values_list("size", flat=True).get(pk=name)
        except StoredFile.DoesNotExist:
            raise FileNotFoundError(name) from None

    def delete(self, name):
        StoredFile.objects.filter(pk=name).delete()
