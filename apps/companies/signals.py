"""Receiver tạo CompanyProfile tự động khi doanh nghiệp đăng ký (hợp đồng accounts)."""
from django.core.exceptions import ValidationError
from django.dispatch import receiver

from apps.accounts.models import UserRole
from apps.accounts.signals import user_registered

from .models import CompanyProfile, ReviewStatus
from .services import validate_tax_code_format


@receiver(user_registered)
def create_company_profile_on_register(sender, user, role, profile, **kwargs):
    if role != UserRole.EMPLOYER:
        return

    tax_code = validate_tax_code_format(profile.get("tax_code"))
    if not tax_code:
        raise ValidationError({"tax_code": ["Vui lòng nhập mã số thuế doanh nghiệp."]})
    if CompanyProfile.objects.filter(tax_code=tax_code).exclude(user=user).exists():
        raise ValidationError({"tax_code": ["Mã số thuế này đã được đăng ký trong hệ thống."]})

    company = CompanyProfile(
        user=user,
        **{
            "name": (profile.get("company_name") or "").strip() or user.email.split("@")[0],
            "tax_code": tax_code,
            "field": (profile.get("field") or "").strip() or "Công nghệ thông tin",
            "address": (profile.get("address") or "").strip() or "Đà Nẵng",
            "contact_name": (profile.get("contact_name") or "").strip() or user.email.split("@")[0],
            "contact_title": (profile.get("contact_title") or "").strip(),
            "contact_email": (profile.get("contact_email") or user.email).strip().lower(),
            "contact_phone": (profile.get("contact_phone") or "").strip(),
            "status": ReviewStatus.PENDING,
        },
    )
    company.full_clean()
    company.save(force_insert=True)
