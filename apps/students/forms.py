from django import forms
from core.file_limits import MAX_PRIVATE_FILE_MIB
from django.core.files.uploadedfile import UploadedFile
from .validators import validate_image_file, validate_pdf_file, validate_evidence_file
from .widgets import PrivateProfileImageInput
from django.core.exceptions import ValidationError

from .models import Certificate, Preference, StudentCV, StudentProfile, StudentSkill


class StudentProfileForm(forms.ModelForm):
    class Meta:
        model = StudentProfile
        fields = ["full_name", "major", "year", "avatar", "bio"]
        widgets = {
            "avatar": PrivateProfileImageInput(attrs={"accept": ".jpg,.jpeg,.png,.webp"}),
            "bio": forms.Textarea(attrs={"rows": 4, "placeholder": "Giới thiệu ngắn gọn về định hướng và dự án của bạn..."}),
        }

    def clean_avatar(self):
        value = self.cleaned_data.get("avatar")
        if isinstance(value, UploadedFile):
            validate_image_file(value)
        return value

    def clean_year(self):
        year = self.cleaned_data.get("year")
        if year is not None and (year < 1 or year > 8):
            raise ValidationError("Năm học phải nằm trong khoảng từ 1 đến 8.")
        return year


class StudentCVForm(forms.ModelForm):
    def clean_file(self):
        value = self.cleaned_data['file']
        validate_pdf_file(value)
        return value

    class Meta:
        model = StudentCV
        fields = ["title", "file"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Ví dụ: CV Backend Python 2026"}),
        }


class PrivateEvidenceInput(forms.ClearableFileInput):
    template_name = 'students/widgets/private_evidence.html'

    def is_initial(self, value):
        # Private files are downloaded through authorized views, not storage.url().
        return bool(value and getattr(value, 'name', None))


class CertificateForm(forms.ModelForm):
    def clean_evidence(self):
        value = self.cleaned_data.get('evidence')
        if isinstance(value, UploadedFile):
            validate_evidence_file(value)
        return value

    class Meta:
        model = Certificate
        fields = ["name", "issuer", "issue_date", "serial", "evidence"]
        help_texts = {"evidence": f"Không bắt buộc. PDF, JPG, PNG; tối đa {MAX_PRIVATE_FILE_MIB} MB."}
        widgets = {
            "issue_date": forms.DateInput(attrs={"type": "date"}),
            "evidence": PrivateEvidenceInput(attrs={"accept": ".pdf,.jpg,.jpeg,.png"}),
        }


class StudentSkillForm(forms.ModelForm):
    class Meta:
        model = StudentSkill
        fields = ["skill", "level", "evidence"]
        labels = {"skill": "Kỹ năng chuyên môn", "level": "Mức độ thành thạo", "evidence": "Tệp minh chứng"}
        help_texts = {"level": "Tự đánh giá từ 1 đến 5.", "evidence": f"Không bắt buộc. PDF, JPG, PNG; tối đa {MAX_PRIVATE_FILE_MIB} MB."}
        widgets = {"evidence": PrivateEvidenceInput(attrs={"accept": ".pdf,.jpg,.jpeg,.png"})}
    def clean_evidence(self):
        value = self.cleaned_data.get("evidence")
        if isinstance(value, UploadedFile):
            validate_evidence_file(value)
        return value

    def __init__(self, *args, student=None, **kwargs):
        self.student = student
        super().__init__(*args, **kwargs)

    def clean_skill(self):
        skill = self.cleaned_data.get("skill")
        if self.student and skill:
            qs = StudentSkill.objects.filter(student=self.student, skill=skill)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise ValidationError("Bạn đã khai báo kỹ năng này trong hồ sơ rồi.")
        return skill


class PreferenceForm(forms.ModelForm):
    class Meta:
        model = Preference
        fields = ["position", "mode", "location"]
        widgets = {
            "location": forms.TextInput(attrs={"placeholder": "Ví dụ: Hải Châu, Sơn Trà, Đà Nẵng"}),
        }

    def clean(self):
        cleaned = super().clean()
        position = cleaned.get("position")
        mode = (cleaned.get("mode") or "").strip()
        location = (cleaned.get("location") or "").strip()
        cleaned["location"] = location
        cleaned["mode"] = mode or None
        if not position and not mode and not location:
            raise ValidationError("Vui lòng chọn ít nhất một tiêu chí (vị trí, hình thức hoặc địa điểm).")
        return cleaned
