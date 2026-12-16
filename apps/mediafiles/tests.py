from django.core.files.base import ContentFile
from django.core.exceptions import SuspiciousFileOperation
from django.test import TestCase
from .storage import DatabaseStorage, MAX_BYTES

class DatabaseStorageTests(TestCase):
    def test_round_trip(self):
        storage = DatabaseStorage()
        name = storage.save("private/certificates/sample.pdf", ContentFile(b"sample"))
        self.assertTrue(storage.exists(name))
        self.assertEqual(storage.size(name), 6)
        with storage.open(name) as handle:
            self.assertEqual(handle.read(), b"sample")
        storage.delete(name)
        self.assertFalse(storage.exists(name))
        with self.assertRaises(FileNotFoundError):
            storage.open(name)

    def test_collision_preserves_original(self):
        storage = DatabaseStorage()
        a = storage.save("students/avatars/a.png", ContentFile(b"a"))
        b = storage.save(a, ContentFile(b"b"))
        self.assertNotEqual(a, b)
        with storage.open(a) as handle:
            self.assertEqual(handle.read(), b"a")

    def test_limit(self):
        storage = DatabaseStorage()
        with self.assertRaises(SuspiciousFileOperation):
            storage.save("large.pdf", ContentFile(b"x" * (MAX_BYTES + 1)))
        self.assertFalse(storage.exists("large.pdf"))
