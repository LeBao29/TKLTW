"""HTTPS email transport; never logs OTP or silently reports delivery."""
import json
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
