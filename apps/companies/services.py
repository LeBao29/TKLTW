import re

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.accounts.models import UserStatus
from apps.moderation.notify import notify_review_admins

from .models import CompanyProfile, ReviewStatus, LegalDocument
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
    raise PermissionDenied('Tài khoản chưa có hồ sơ doanh nghiệp hợp lệ. Vui lòng liên hệ quản trị viên để bổ sung hồ sơ.')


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
    company.status = ReviewStatus.PENDING
    company.save(update_fields=["tax_code", "status", "updated_at"])

    document = LegalDocument.objects.create(
        company=company,
        license_no=license_no.strip(),
        issue_date=issue_date,
        file=file_obj,
        status=ReviewStatus.PENDING,
    )
    notify_review_admins(
        "moderation.verify_company",
        "Có hồ sơ pháp lý doanh nghiệp cần xác minh",
        f"Doanh nghiệp {company.name} đã gửi hồ sơ pháp lý để xác minh.",
        "moderation:company-detail", company.pk,
    )
    return document


def get_public_companies_queryset():
    return CompanyProfile.objects.select_related("user").filter(
        status=ReviewStatus.VERIFIED,
        user__status=UserStatus.ACTIVE,
        user__is_active=True,
    )
