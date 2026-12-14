
from django import forms

from .services import MAX_MESSAGE_LENGTH


class MessageForm(forms.Form):

    body = forms.CharField(
        label="Nội dung tin nhắn",
        max_length=MAX_MESSAGE_LENGTH,
        strip=True,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Nhập nội dung tin nhắn...",
                "maxlength": MAX_MESSAGE_LENGTH,
            }
        ),
    )
