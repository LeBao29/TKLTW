"""HTTPS email transport; never logs OTP or silently reports delivery."""
import json
from email.utils import parseaddr
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend
from django.core.exceptions import ImproperlyConfigured

class ResendEmailBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        if not email_messages:
            return 0
        if not settings.RESEND_API_KEY:
            if self.fail_silently:
                return 0
            raise ImproperlyConfigured("RESEND_API_KEY is required for cloud email")
        sent = 0
        for message in email_messages:
            if not message.to:
                continue
            payload = {"from": message.from_email, "to": message.to,
                       "subject": message.subject, "text": message.body}
            request = Request("https://api.resend.com/emails",
                              data=json.dumps(payload).encode("utf-8"),
                              headers={"Authorization": "Bearer " + settings.RESEND_API_KEY,
                                       "Content-Type": "application/json",
                                       "User-Agent": "InternDN/1.0"}, method="POST")
            try:
                with urlopen(request, timeout=10) as response:
                    if not 200 <= response.status < 300:
                        raise RuntimeError("Email provider rejected message")
                sent += 1
            except Exception:
                if not self.fail_silently:
                    raise
        return sent


class BrevoEmailBackend(BaseEmailBackend):
    """Send transactional plain-text email over HTTPS."""
    def send_messages(self, email_messages):
        if not email_messages:
            return 0
        api_key = getattr(settings, "BREVO_API_KEY", "")
        if not api_key:
            if self.fail_silently:
                return 0
            raise ImproperlyConfigured("BREVO_API_KEY is required for cloud email")
        sent = 0
        for message in email_messages:
            if not message.to:
                continue
            try:
                name, address = parseaddr(message.from_email)
                if not address or "@" not in address:
                    raise ValueError("Invalid DEFAULT_FROM_EMAIL")
                sender = {"email": address}
                if name:
                    sender["name"] = name
                payload = {"sender": sender,
                           "to": [{"email": parseaddr(recipient)[1]} for recipient in message.to],
                           "subject": message.subject, "textContent": message.body}
                request = Request("https://api.brevo.com/v3/smtp/email",
                                  data=json.dumps(payload).encode("utf-8"),
                                  headers={"api-key": api_key, "Content-Type": "application/json",
                                           "Accept": "application/json", "User-Agent": "InternDN/1.0"},
                                  method="POST")
                try:
                    with urlopen(request, timeout=10) as response:
                        if not 200 <= response.status < 300:
                            raise RuntimeError("Brevo rejected message")
                except HTTPError as exc:
                    raise RuntimeError(f"Brevo rejected message (HTTP {exc.code})") from None
                except (URLError, TimeoutError):
                    raise RuntimeError("Brevo connection failed") from None
                sent += 1
            except Exception:
                if not self.fail_silently:
                    raise
        return sent
