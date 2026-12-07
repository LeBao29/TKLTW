"""Quy tắc kiểm duyệt nội dung tin (MD084). Chỉ GỢI Ý dấu hiệu cho quản trị viên; không tự động từ chối/gỡ tin.

Mở rộng bằng ``settings.MODERATION_EXTRA_RULES = [("ma_quy_tac", "Mô tả", r"regex"), ...]``.
"""
import re
import unicodedata
from dataclasses import asdict, dataclass

DEFAULT_RULES = (
    ("fee", "Yêu cầu người học nộp phí hoặc đặt cọc",
     r"(đóng|nộp|thu)\s+(phí|tiền)|đặt\s+cọc|phí\s+(đào\s+tạo|hồ\s+sơ|giữ\s+chỗ)"),
    ("mlm", "Dấu hiệu đa cấp",
     r"đa\s+cấp|\bMLM\b|phát\s+triển\s+(hệ\s+thống|mạng\s+lưới)\s+thành\s+viên"),
    ("gambling", "Nội dung cờ bạc, cá độ", r"cờ\s+bạc|cá\s+độ|casino|lô\s+đề"),
    ("off_platform", "Dẫn liên hệ ngoài nền tảng",
     r"(zalo|telegram|whatsapp)\s*[:\-]?\s*\+?\d[\d\s.]{7,}"),
    ("unrealistic", "Cam kết thu nhập phi thực tế",
     r"việc\s+nhẹ\s+lương\s+cao|thu\s+nhập\s+\d+\s*(triệu|tr)\s*/\s*(ngày|tuần)"),
)
SCANNED_FIELDS = ("title", "description", "benefits", "conditions", "location")


@dataclass(frozen=True)
class Flag:
    code: str
    label: str
    excerpt: str

    def as_dict(self):
        return asdict(self)


def _rules():
    from django.conf import settings

    return list(DEFAULT_RULES) + list(getattr(settings, "MODERATION_EXTRA_RULES", []))


def scan_text(text: str) -> list:
    text = unicodedata.normalize("NFC", text or "")
    flags = []
    for code, label, pattern in _rules():
        match = re.search(pattern, text, re.IGNORECASE | re.UNICODE)
        if match:
            start = max(0, match.start() - 20)
            excerpt = text[start: match.end() + 20].replace("\n", " ").strip()
            flags.append(Flag(code, label, excerpt[:80]))
    return flags


def scan_opportunity(opportunity) -> list:
    text = "\n".join(str(getattr(opportunity, f, "") or "") for f in SCANNED_FIELDS)
    return scan_text(text)
