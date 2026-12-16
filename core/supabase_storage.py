"""Private Supabase object storage using the Storage REST API."""
import io
import json
import mimetypes
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from django.core.files.base import File
from django.core.files.storage import Storage
from django.core.exceptions import ImproperlyConfigured
from django.utils.deconstruct import deconstructible

@deconstructible
class SupabaseStorage(Storage):
    def __init__(self, project_url, key, bucket):
        parsed = urlsplit(project_url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ("", "/"):
            raise ImproperlyConfigured("SUPABASE_URL must be an HTTPS project origin")
        self.base = project_url.rstrip("/") + "/storage/v1"
        self.key = key
        self.bucket = bucket

    def _request(self, method, path, data=None, content_type=None):
        headers = {"Authorization": "Bearer " + self.key, "apikey": self.key}
        if content_type:
            headers["Content-Type"] = content_type
        if method == "POST":
            headers["x-upsert"] = "false"
        try:
            with urlopen(Request(self.base + path, data=data, headers=headers, method=method), timeout=30) as response:
                return response.read(), response.headers
        except HTTPError as exc:
            if exc.code == 404:
                raise FileNotFoundError("Storage object not found") from None
            raise OSError("Supabase Storage HTTP error " + str(exc.code)) from None
        except URLError:
            raise OSError("Supabase Storage connection failed") from None

    def _path(self, name):
        return "/object/" + quote(self.bucket, safe="") + "/" + quote(name, safe="/")

    def _open(self, name, mode="rb"):
        data, _ = self._request("GET", self._path(name))
        return File(io.BytesIO(data), name=name)

    def _save(self, name, content):
        content.seek(0)
        self._request("POST", self._path(name), content.read(),
                      mimetypes.guess_type(name)[0] or "application/octet-stream")
        return name

    def exists(self, name):
        try:
            self._request("HEAD", self._path(name))
            return True
        except FileNotFoundError:
            return False

    def size(self, name):
        _, headers = self._request("HEAD", self._path(name))
        return int(headers["Content-Length"])

    def delete(self, name):
        try:
            self._request("DELETE", "/object/" + quote(self.bucket, safe=""),
                          json.dumps({"prefixes": [name]}).encode(), "application/json")
        except FileNotFoundError:
            pass
