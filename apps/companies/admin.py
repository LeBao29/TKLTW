from django.contrib import admin

from core.admin import PrivateFileModelAdmin

from .models import CompanyProfile, LegalDocument


@admin.register(CompanyProfile)
class CompanyProfileAdmin(PrivateFileModelAdmin):
    list_display = ("name", "tax_code", "field", "status", "user", "updated_at")
    list_filter = ("status", "field")
    search_fields = ("name", "tax_code", "user__email")


@admin.register(LegalDocument)
class LegalDocumentAdmin(PrivateFileModelAdmin):
    list_display = ("license_no", "company", "status", "issue_date", "created_at")
    list_filter = ("status",)
    search_fields = ("license_no", "company__name")
