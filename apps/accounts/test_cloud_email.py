import json
from unittest.mock import patch
from urllib.error import HTTPError

from django.core.exceptions import ImproperlyConfigured
from django.core.mail import EmailMessage
from django.test import SimpleTestCase, override_settings

from config.cloud_email import BrevoEmailBackend


@override_settings(BREVO_API_KEY="test-key")
class BrevoEmailBackendTests(SimpleTestCase):
    def message(self):
        return EmailMessage("OTP", "test body", "InternDN <sender@example.com>",
                            ["recipient@example.net"])

    @patch("config.cloud_email.urlopen")
    def test_sends_transactional_email(self, open_url):
        open_url.return_value.__enter__.return_value.status = 201
        self.assertEqual(BrevoEmailBackend().send_messages([self.message()]), 1)
        request = open_url.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.brevo.com/v3/smtp/email")
        self.assertEqual(request.get_header("Api-key"), "test-key")
        self.assertEqual(json.loads(request.data), {
            "sender": {"name": "InternDN", "email": "sender@example.com"},
            "to": [{"email": "recipient@example.net"}],
            "subject": "OTP", "textContent": "test body",
        })

    @patch("config.cloud_email.urlopen")
    def test_rejection_is_not_reported_as_success(self, open_url):
        open_url.side_effect = HTTPError("https://api.brevo.com/v3/smtp/email",
                                         403, "Forbidden", {}, None)
        with self.assertRaisesRegex(RuntimeError, "HTTP 403"):
            BrevoEmailBackend().send_messages([self.message()])
        self.assertEqual(BrevoEmailBackend(fail_silently=True).send_messages([self.message()]), 0)

    @override_settings(BREVO_API_KEY="")
    def test_missing_key(self):
        with self.assertRaises(ImproperlyConfigured):
            BrevoEmailBackend().send_messages([self.message()])
        self.assertEqual(BrevoEmailBackend(fail_silently=True).send_messages([self.message()]), 0)
