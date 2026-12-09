from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import UserRole, UserStatus
from apps.catalogs.models import Major, Position, School, Skill
from apps.catalogs.services import delete_catalog_item, seed_default_catalogs

User = get_user_model()


class CatalogModelsAndServicesTest(TestCase):
    def test_unique_constraints(self):
        school = School.objects.create(name="ĐH Bách khoa Đà Nẵng")
        Major.objects.create(school=school, name="CNTT")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Major.objects.create(school=school, name="CNTT")

        Position.objects.create(field="Web", name="Backend Intern")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Position.objects.create(field="Web", name="Backend Intern")

        Skill.objects.create(category="Language", name="Python")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Skill.objects.create(category="Language", name="Python")

    def test_protect_prevents_deleting_referenced_school(self):
        school = School.objects.create(name="VKU")
        Major.objects.create(school=school, name="Kỹ thuật phần mềm")
        with self.assertRaises(ValidationError):
            delete_catalog_item(school)
        self.assertTrue(School.objects.filter(pk=school.pk).exists())

    def test_seed_default_catalogs_is_idempotent(self):
        first = seed_default_catalogs()
        self.assertGreater(first["schools"], 0)
        self.assertGreater(first["majors"], 0)
        self.assertGreater(first["positions"], 0)
        self.assertGreater(first["skills"], 0)

        second = seed_default_catalogs()
        self.assertEqual(second, {"schools": 0, "majors": 0, "positions": 0, "skills": 0})


class CatalogViewsTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            email="admin@interndn.local",
            password="Password123",
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
            is_staff=True,
        )
        self.student = User.objects.create_user(
            email="student@interndn.local",
            password="Password123",
            role=UserRole.STUDENT,
            status=UserStatus.ACTIVE,
        )

    def test_anonymous_redirected_and_student_forbidden(self):
        url = reverse("catalogs:index")
        resp_anon = self.client.get(url)
        self.assertEqual(resp_anon.status_code, 302)

        self.client.force_login(self.student)
        resp_student = self.client.get(url)
        self.assertEqual(resp_student.status_code, 403)

    def test_admin_without_catalog_permission_is_forbidden(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("catalogs:index")).status_code, 403)
        self.assertEqual(self.client.post(reverse("catalogs:position-create"), {"field": "Web", "name": "X"}).status_code, 403)

    def test_admin_can_crud_position_skill_school_major(self):
        from apps.accounts.rbac import permissions_for, MANAGED_PERMISSIONS
        self.admin.user_permissions.set(permissions_for([code for code, _ in MANAGED_PERMISSIONS if code.startswith("catalogs.")]))
        self.client.force_login(self.admin)

        # Create position (MD088)
        resp = self.client.post(
            reverse("catalogs:position-create"),
            {"field": "Web", "name": "Python Backend Intern"},
        )
        self.assertRedirects(resp, reverse("catalogs:position-list"))
        pos = Position.objects.get(name="Python Backend Intern")

        # Duplicate blocked by form
        resp_dup = self.client.post(
            reverse("catalogs:position-create"),
            {"field": "web", "name": "python backend intern"},
        )
        self.assertEqual(resp_dup.status_code, 200)
        self.assertEqual(Position.objects.count(), 1)

        # Delete unreferenced position works
        resp_del = self.client.post(reverse("catalogs:position-delete", args=[pos.pk]))
        self.assertRedirects(resp_del, reverse("catalogs:position-list"))
        self.assertEqual(Position.objects.count(), 0)

        # Create skill (MD089)
        resp_skill = self.client.post(
            reverse("catalogs:skill-create"),
            {"category": "Framework", "name": "Django"},
        )
        self.assertRedirects(resp_skill, reverse("catalogs:skill-list"))
        self.assertTrue(Skill.objects.filter(name="Django").exists())

        # Create school & major (MD090) and verify protected delete shows error
        school = School.objects.create(name="ĐH Duy Tân")
        Major.objects.create(school=school, name="Công nghệ phần mềm")
        resp_prot = self.client.post(reverse("catalogs:school-delete", args=[school.pk]))
        self.assertRedirects(resp_prot, reverse("catalogs:school-list"))
        self.assertTrue(School.objects.filter(pk=school.pk).exists())
