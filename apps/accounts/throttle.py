"""Giới hạn tần suất dựa trên cache (không cần bảng DB). Production dùng cache dùng chung giữa tiến trình."""
import hashlib

from django.core.cache import cache


def _key(scope: str, ident: str) -> str:
    return f"accounts:{scope}:{hashlib.sha256(ident.encode('utf-8')).hexdigest()[:32]}"


def count(scope: str, ident: str) -> int:
    return int(cache.get(_key(scope, ident), 0))


def is_blocked(scope: str, ident: str, limit: int) -> bool:
    return count(scope, ident) >= limit


def hit(scope: str, ident: str, window_seconds: int) -> int:
    """Ghi nhận một lần; cửa sổ tính từ lần đầu tiên."""
    key = _key(scope, ident)
    cache.add(key, 0, window_seconds)
    try:
        return cache.incr(key)
    except ValueError:  # khóa vừa hết hạn giữa hai thao tác
        cache.set(key, 1, window_seconds)
        return 1


def reset(scope: str, ident: str) -> None:
    cache.delete(_key(scope, ident))


def client_ip(request) -> str:
    """Chỉ tin REMOTE_ADDR; nếu triển khai sau reverse proxy, cấu hình proxy ghi đè REMOTE_ADDR đúng."""
    return (request.META.get("REMOTE_ADDR") if request is not None else "") or "unknown"
