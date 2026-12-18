
from django import forms

from .services import MAX_MESSAGE_LENGTH
from .attachments import ACCEPT
from core.file_limits import validate_private_file_size


class MessageForm(forms.Form):

    body = forms.CharField(
        label="Nội dung tin nhắn",
        max_length=MAX_MESSAGE_LENGTH,
        strip=True,
        required=False,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Nhập nội dung tin nhắn...",
                "maxlength": MAX_MESSAGE_LENGTH,
            }
        ),
    )

    attachment = forms.FileField(
        label="Đính kèm tệp",
        required=False,
        max_length=255,
        validators=[validate_private_file_size],
        widget=forms.ClearableFileInput(attrs={
            "class": "form-control form-control-sm",
            "accept": ACCEPT,
        }),
    )

    def clean(self):
        data = super().clean()
        if hasattr(self.files, "getlist") and len(self.files.getlist("attachment")) > 1:
            self.add_error("attachment", "Mỗi tin nhắn chỉ được gửi một tệp.")
        if not self.errors and not data.get("body") and not data.get("attachment"):
            self.add_error("body", "Vui lòng nhập tin nhắn hoặc chọn tệp.")
        return data
