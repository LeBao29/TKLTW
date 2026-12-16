import re

from django import forms
from core.file_limits import MAX_PRIVATE_FILE_MIB
from django.core.files.uploadedfile import UploadedFile
from apps.students.validators import validate_image_file, validate_evidence_file
from apps.students.widgets import PrivateProfileImageInput
from django.core.exceptions import ValidationError

from .models import CompanyProfile, LegalDocument
from .services import validate_tax_code_format

VN_PHONE_RE = re.compile(r"^0\d{9}$")


class CompanyProfileForm(forms.ModelForm):
    """MD017: Cập nhật thông tin doanh nghiệp (logo, mô tả, lĩnh vực, địa chỉ)."""

    class Meta:
        model = CompanyProfile
        fields = ["name", "field", "address", "logo", "description"]
        widgets = {
            "logo": PrivateProfileImageInput(attrs={"accept": ".jpg,.jpeg,.png,.webp"}),
            "description": forms.Textarea(
                attrs={"rows": 5, "placeholder": "Giới thiệu môi trường làm việc, sản phẩm và định hướng đào tạo sinh viên..."}
            ),
        }


    def clean_logo(self):
        value = self.cleaned_data.get('logo')
        if isinstance(value, UploadedFile):
            validate_image_file(value)
        return value


class CompanyContactForm(forms.ModelForm):
    """MD018: Cập nhật thông tin người liên hệ."""

    class Meta:
        model = CompanyProfile
        fields = ["contact_name", "contact_title", "contact_email", "contact_phone"]

    def clean_contact_phone(self):
        phone = (self.cleaned_data.get("contact_phone") or "").strip()
        if phone and not VN_PHONE_RE.match(phone):
            raise ValidationError("Số điện thoại liên hệ phải gồm 10 chữ số bắt đầu bằng 0.")
        return phone


class LegalDocumentSubmitForm(forms.Form):
    """MD016: Khai báo MST và tải lên giấy phép kinh doanh."""

    tax_code = forms.CharField(label="Mã số thuế", max_length=20)
    license_no = forms.CharField(label="Số giấy phép kinh doanh", max_length=100)
    issue_date = forms.DateField(
        label="Ngày cấp",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    file = forms.FileField(
        label=f"Tệp giấy phép kinh doanh (PDF/JPG/PNG, tối đa {MAX_PRIVATE_FILE_MIB} MB)",
        validators=[*LegalDocument._meta.get_field("file").validators, validate_evidence_file],
    )

    def __init__(self, *args, company: CompanyProfile | None = None, **kwargs):
        self.company = company
        super().__init__(*args, **kwargs)
        if company and not self.is_bound:
            self.fields["tax_code"].initial = company.tax_code

    def clean_tax_code(self):
        tax_code = validate_tax_code_format(self.cleaned_data.get("tax_code", ""))
        qs = CompanyProfile.objects.filter(tax_code=tax_code)
        if self.company:
            qs = qs.exclude(pk=self.company.pk)
        if qs.exists():
            raise ValidationError("Mã số thuế này đã được đăng ký bởi doanh nghiệp khác.")
        return tax_code
