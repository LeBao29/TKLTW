import re

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.accounts.models import UserStatus

from .models import CompanyProfile, CompanyStatus, LegalDocument
from apps.students.validators import validate_evidence_file

TAX_CODE_RE = re.compile(r"^\d{10}(-\d{3})?$")


def validate_tax_code_format(tax_code: str) -> str:
    value = (tax_code or "").strip()
    if not TAX_CODE_RE.match(value):
        raise ValidationError("Mã số thuế phải gồm 10 chữ số (hoặc dạng 10 chữ số-3 chữ số).")
    return value


def get_or_create_company_profile(user) -> CompanyProfile:
    profile = CompanyProfile.objects.filter(user=user).first()
    if profile:
        return profile
    # Dự phòng nếu tài khoản doanh nghiệp tạo trực tiếp qua admin/shell chưa qua signal
    fallback_tax = f"99{user.pk:08d}"[:10]
    return CompanyProfile.objects.create(
        user=user,
        name=user.email.split("@")[0],
        tax_code=fallback_tax,
        field="Công nghệ thông tin",
        address="Đà Nẵng",
        contact_name=user.email.split("@")[0],
        contact_email=user.email,
        status=CompanyStatus.PENDING,
    )


@transaction.atomic
def submit_legal_document(
    company: CompanyProfile,
    tax_code: str,
    license_no: str,
    issue_date,
    file_obj,
) -> LegalDocument:
    """Cập nhật MST và nộp hồ sơ pháp lý mới; đưa trạng thái công ty về PENDING để Admin duyệt (MD016)."""
    validate_evidence_file(file_obj)
    company = CompanyProfile.objects.select_for_update().get(pk=company.pk)
    clean_tax = validate_tax_code_format(tax_code)
    if CompanyProfile.objects.filter(tax_code=clean_tax).exclude(pk=company.pk).exists():
        raise ValidationError("Mã số thuế này đã thuộc về doanh nghiệp khác.")

    company.tax_code = clean_tax
    company.status = CompanyStatus.PENDING
    company.save(update_fields=["tax_code", "status", "updated_at"])

    return LegalDocument.objects.create(
        company=company,
        license_no=license_no.strip(),
        issue_date=issue_date,
        file=file_obj,
        status=CompanyStatus.PENDING,
    )


def get_public_companies_queryset():
    return CompanyProfile.objects.select_related("user").filter(
        status=CompanyStatus.VERIFIED,
        user__status=UserStatus.ACTIVE,
        user__is_active=True,
    )
