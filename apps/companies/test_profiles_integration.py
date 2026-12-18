import io
from PIL import Image
import tempfile

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import UserRole, UserStatus
from apps.accounts.signals import user_registered
from apps.companies.models import CompanyProfile, ReviewStatus, LegalDocument

User = get_user_model()
VALID_PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"
_png = io.BytesIO()
Image.new("RGB", (1, 1)).save(_png, format="PNG")
VALID_PNG = _png.getvalue()


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class CompaniesAppTest(TestCase):
    def setUp(self):
        self.emp1 = User.objects.create_user(
            email="emp1@interndn.local",
            password="Password123",
            role=UserRole.EMPLOYER,
            status=UserStatus.ACTIVE,
        )
        self.emp2 = User.objects.create_user(
            email="emp2@interndn.local",
            password="Password123",
            role=UserRole.EMPLOYER,
            status=UserStatus.ACTIVE,
        )
        self.student = User.objects.create_user(
            email="sv@interndn.local",
            password="Password123",
            role=UserRole.STUDENT,
            status=UserStatus.ACTIVE,
        )

    def test_signal_creates_company_and_rejects_duplicate_tax_code(self):
        user_registered.send(
            sender=self.__class__,
            user=self.emp1,
            role=UserRole.EMPLOYER,
            profile={
                "company_name": "DataLab Đà Nẵng",
                "tax_code": "0401234567",
                "contact_name": "Trần Lan",
                "field": "Dữ liệu & AI",
                "address": "Hải Châu, Đà Nẵng",
                "contact_email": "hr@datalab.vn",
            },
        )
        company = CompanyProfile.objects.get(user=self.emp1)
        self.assertEqual(company.name, "DataLab Đà Nẵng")
        self.assertEqual(company.status, ReviewStatus.PENDING)

        with self.assertRaises(ValidationError):
            user_registered.send(
                sender=self.__class__,
                user=self.emp2,
                role=UserRole.EMPLOYER,
                profile={
                    "company_name": "Trùng MST",
                    "tax_code": "0401234567",
                    "contact_name": "Nguyễn B",
                    "field": "Web",
                    "address": "Đà Nẵng",
                    "contact_email": "hr@dup.vn",
                },
            )

    def test_student_cannot_access_employer_pages(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse("companies:dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("companies:legal-document")).status_code, 403)

    def test_legal_submission_resets_status_and_protects_file_from_other_employers(self):
        company1 = CompanyProfile.objects.create(
            user=self.emp1,
            name="Studio North",
            tax_code="0401112223",
            field="Web",
            address="Hải Châu, Đà Nẵng",
            contact_name="Lê An",
            contact_email="hr@studionorth.vn",
            status=ReviewStatus.VERIFIED,
        )
        self.client.force_login(self.emp1)
        pdf = SimpleUploadedFile("license.pdf", VALID_PDF, content_type="application/pdf")
        resp = self.client.post(
            reverse("companies:legal-document"),
            {"tax_code": "0401112223", "license_no": "GP-2026-01", "file": pdf},
        )
        self.assertRedirects(resp, reverse("companies:legal-document"))
        company1.refresh_from_db()
        self.assertEqual(company1.status, ReviewStatus.PENDING)
        doc = LegalDocument.objects.get(company=company1)

        # Employer 1 can download own legal document
        resp_own = self.client.get(reverse("companies:legal-download", args=[doc.pk]))
        self.assertEqual(resp_own.status_code, 200)
        self.assertEqual(b"".join(resp_own.streaming_content), VALID_PDF)
        if getattr(resp_own, "file_to_stream", None):
            resp_own.file_to_stream.close()

        # Employer 2 cannot download Employer 1's legal document
        self.client.force_login(self.emp2)
        self.assertEqual(
            self.client.get(reverse("companies:legal-download", args=[doc.pk])).status_code,
            403,
        )

    def test_profile_and_contact_updates_md017_md018(self):
        CompanyProfile.objects.create(user=self.emp1, name='DevSpace', tax_code='0401112223', field='Web', address='Đà Nẵng', contact_name='HR', contact_email=self.emp1.email)
        self.client.force_login(self.emp1)
        logo = SimpleUploadedFile("logo.png", VALID_PNG, content_type="image/png")
        resp_profile = self.client.post(
            reverse("companies:profile-edit"),
            {
                "name": "DevSpace Đà Nẵng",
                "field": "Thiết kế sản phẩm",
                "address": "Sơn Trà, Đà Nẵng",
                "logo": logo,
                "description": "Môi trường thực tập trẻ trung.",
            },
        )
        self.assertRedirects(resp_profile, reverse("companies:dashboard"))

        resp_contact = self.client.post(
            reverse("companies:contact-edit"),
            {
                "contact_name": "Phạm Minh",
                "contact_title": "HR Manager",
                "contact_email": "minh@devspace.vn",
                "contact_phone": "0905123456",
            },
        )
        self.assertRedirects(resp_contact, reverse("companies:dashboard"))
        company = CompanyProfile.objects.get(user=self.emp1)
        self.assertEqual(company.name, "DevSpace Đà Nẵng")
        self.assertEqual(company.contact_phone, "0905123456")

    def test_missing_profile_does_not_invent_tax_code(self):
        self.client.force_login(self.emp1)
        self.assertEqual(self.client.get(reverse('companies:dashboard')).status_code, 403)
        self.assertFalse(CompanyProfile.objects.filter(user=self.emp1).exists())

    def test_public_company_visibility_md059(self):
        pending_co = CompanyProfile.objects.create(
            user=self.emp1,
            name="Chưa Xác Minh Co",
            tax_code="0409998881",
            field="Web",
            address="Đà Nẵng",
            contact_name="A",
            contact_email="a@pending.vn",
            status=ReviewStatus.PENDING,
        )
        verified_co = CompanyProfile.objects.create(
            user=self.emp2,
            name="Đã Xác Minh Co",
            tax_code="0409998882",
            field="AI",
            address="Hải Châu, Đà Nẵng",
            contact_name="B",
            contact_email="b@verified.vn",
            status=ReviewStatus.VERIFIED,
        )

        # Guest only sees verified company, not pending company
        resp_list = self.client.get(reverse("companies:public-list"))
        self.assertContains(resp_list, "Đã Xác Minh Co")
        self.assertNotContains(resp_list, "Chưa Xác Minh Co")

        self.assertEqual(
            self.client.get(reverse("companies:public-detail", args=[pending_co.pk])).status_code,
            404,
        )
        resp_detail = self.client.get(reverse("companies:public-detail", args=[verified_co.pk]))
        self.assertEqual(resp_detail.status_code, 200)
        self.assertNotContains(resp_detail, "0409998882")

    def test_public_directory_cards_preserve_links_search_and_logo(self):
        company = CompanyProfile.objects.create(
            user=self.emp1, name="Studio North", tax_code="0401112223",
            field="Thiết kế web", address="Hải Châu, Đà Nẵng",
            contact_name="HR", contact_email=self.emp1.email,
            status=ReviewStatus.VERIFIED,
            logo=SimpleUploadedFile("logo.png", VALID_PNG, content_type="image/png"),
            description="Phát triển sản phẩm số.",
        )
        other = CompanyProfile.objects.create(
            user=self.emp2, name="DataLab", tax_code="0401112224",
            field="AI", address="Sơn Trà, Đà Nẵng",
            contact_name="HR", contact_email=self.emp2.email,
            status=ReviewStatus.VERIFIED,
        )
        url = reverse("companies:public-list")
        response = self.client.get(url)
        self.assertContains(response, 'class="directory-company-card h-100"', count=2)
        self.assertContains(response, "css/company-directory.css")
        self.assertContains(response, reverse("companies:public-detail", args=[company.pk]))
        self.assertContains(response, reverse("companies:public-detail", args=[other.pk]))
        self.assertContains(response, reverse("company-logo", args=[company.pk]))
        self.assertContains(response, "directory-company-initial")
        self.assertContains(response, company.description)
        self.assertContains(response, "Doanh nghiệp chưa cập nhật giới thiệu.")
        self.assertNotContains(response, company.tax_code)
        self.assertEqual(self.client.get(reverse("companies:public-detail", args=[company.pk])).status_code, 200)
        logo_response = self.client.get(reverse("company-logo", args=[company.pk]))
        self.assertEqual(logo_response.status_code, 200)
        logo_response.close()
        filtered = self.client.get(url, {"q": "Thiết kế web"})
        self.assertContains(filtered, company.name)
        self.assertNotContains(filtered, other.name)
        self.assertContains(self.client.get(url, {"q": "No match"}), "Chưa có doanh nghiệp phù hợp")

    def test_roadmap_public_jobs_and_dashboard_are_company_scoped(self):
        from apps.catalogs.models import Position
        from apps.opportunities.models import Opportunity
        from django.utils import timezone
        def company(user, name, code):
            return CompanyProfile.objects.create(user=user, name=name, tax_code=code, field="Web", address="Đà Nẵng", contact_name="HR", contact_email=user.email, status=ReviewStatus.VERIFIED)
        first = company(self.emp1, "First company", "0401112223")
        second = company(self.emp2, "Second company", "0401112224")
        position = Position.objects.create(name="Developer", field="Web")
        def job(owner, title, status):
            return Opportunity.objects.create(company=owner, position=position, title=title, status=status, description="Development", location="Đà Nẵng", mode="HYBRID", slots=1, hours_per_week=20, deadline=timezone.localdate())
        job(first, "Visible first job", "PUBLISHED")
        job(first, "Private first draft", "DRAFT")
        job(second, "Visible second job", "PUBLISHED")
        response = self.client.get(reverse("companies:public-detail", args=[first.pk]))
        self.assertContains(response, "Visible first job")
        self.assertNotContains(response, "Private first draft")
        self.assertNotContains(response, "Visible second job")
        self.client.force_login(self.emp1)
        response = self.client.get(reverse("companies:dashboard"))
        self.assertEqual(response.context["published_count"], 1)
        self.assertEqual(response.context["applications_count"], 0)
