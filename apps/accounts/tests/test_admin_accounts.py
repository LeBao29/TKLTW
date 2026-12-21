from django.apps import apps
from django.contrib.auth.models import Group
from django.core import mail
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from unittest import skipUnless

from apps.accounts import admin_services, rbac
from apps.accounts.admin_services import AdminActionError
from apps.accounts.models import User, UserRole, UserStatus

from .base import PASSWORD, AccountsTestCase
from .test_register import BrokenBackend

HAS_AUDIT = apps.is_installed("apps.moderation")
STUDENTS, COMPANIES = "accounts.manage_students", "accounts.manage_companies"
CREATE_ADMIN, MANAGE_PERMS = "accounts.create_admin_account", "accounts.manage_permissions"
REASON = "Có nhiều báo cáo vi phạm đã được xác nhận."


def audit_rows(**filters):
    return apps.get_model("moderation", "AuditLog").objects.filter(**filters)


class AdminAccessTests(AccountsTestCase):
    def test_anonymous_goes_to_admin_login(self):
        resp = self.client.get(reverse("accounts_admin:student-list"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("accounts:admin-login"), resp.url)

    def test_non_admin_roles_get_403(self):
        for role in (UserRole.STUDENT, UserRole.EMPLOYER):
            self.login_as(self.make_user(f"{role.lower()}@example.com", role=role))
            self.assertEqual(self.client.get(reverse("accounts_admin:student-list")).status_code, 403)

    def test_admin_without_permission_gets_403_and_permissions_are_separate(self):
        self.login_as(self.make_admin(codes=[COMPANIES]))
        self.assertEqual(self.client.get(reverse("accounts_admin:student-list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("accounts_admin:employer-list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("accounts_admin:admin-create")).status_code, 403)
        self.assertEqual(self.client.get(reverse("accounts_admin:group-list")).status_code, 403)

    def test_locked_admin_loses_access(self):
        admin = self.login_as(self.make_admin(codes=[STUDENTS]))
        admin.status = UserStatus.LOCKED
        admin.save(update_fields=["status"])
        resp = self.client.get(reverse("accounts_admin:student-list"))
        self.assertEqual(resp.status_code, 302)  # phiên bị vô hiệu -> về đăng nhập quản trị

    def test_superuser_has_everything(self):
        self.login_as(self.make_admin(superuser=True))
        for name in ("student-list", "employer-list", "admin-list", "group-list", "admin-create"):
            self.assertEqual(self.client.get(reverse(f"accounts_admin:{name}")).status_code, 200, name)


class AccountListTests(AccountsTestCase):
    def setUp(self):
        super().setUp()
        self.login_as(self.make_admin(codes=[STUDENTS]))

    def test_lists_only_students_and_filters(self):
        self.make_user("an@example.com", phone="0912345678")
        self.make_user("binh@example.com", status=UserStatus.LOCKED)
        self.make_user("dn@example.com", role=UserRole.EMPLOYER)
        url = reverse("accounts_admin:student-list")
        resp = self.client.get(url)
        self.assertContains(resp, "an@example.com")
        self.assertNotContains(resp, "dn@example.com")
        self.assertContains(self.client.get(url, {"q": "0912"}), "an@example.com")
        self.assertNotContains(self.client.get(url, {"q": "0912"}), "binh@example.com")
        self.assertNotContains(self.client.get(url, {"status": "LOCKED"}), "an@example.com")

    def test_empty_state(self):
        self.assertContains(self.client.get(reverse("accounts_admin:student-list"), {"q": "khongco"}), "Không có tài khoản nào")

    def test_page_size_is_capped(self):
        for i in range(60):
            self.make_user(f"u{i:02d}@example.com")
        url = reverse("accounts_admin:student-list")
        self.assertEqual(len(self.client.get(url).context["accounts"]), 20)
        self.assertEqual(len(self.client.get(url, {"per_page": "50"}).context["accounts"]), 50)
        self.assertEqual(len(self.client.get(url, {"per_page": "100000"}).context["accounts"]), 20)  # giá trị lạ bị bỏ qua


class LockUnlockTests(AccountsTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.login_as(self.make_admin(codes=[STUDENTS, COMPANIES]))
        self.student = self.make_user("sv@example.com", verified_at=timezone.now())

    def post(self, user, action, reason=REASON, kind="student"):
        return self.client.post(reverse(f"accounts_admin:{kind}-status", args=[user.pk, action]), {"reason": reason})

    def test_lock_sets_state_blocks_login_logs_and_emails(self):
        resp = self.post(self.student, "lock")
        self.assertRedirects(resp, reverse("accounts_admin:student-detail", args=[self.student.pk]))
        self.student.refresh_from_db()
        self.assertEqual((self.student.status, self.student.is_active), (UserStatus.LOCKED, False))
        self.assertEqual(mail.outbox[-1].to, ["sv@example.com"])
        self.assertIn(REASON, mail.outbox[-1].body)
        self.client.logout()
        login = self.client.post(reverse("accounts:login"), {"identifier": "sv@example.com", "password": PASSWORD, "role": "STUDENT"})
        self.assertContains(login, "Tài khoản đã bị khóa")

    @skipUnless(HAS_AUDIT, "cần app moderation")
    def test_lock_writes_audit_with_actor_target_reason(self):
        self.post(self.student, "lock")
        row = audit_rows(action="account_locked").get()
        self.assertEqual((row.actor_id, row.target_type, row.target_id, row.reason), (self.admin.pk, "accounts.User", self.student.pk, REASON))
        self.assertEqual(row.metadata["previous_status"], "ACTIVE")

    def test_lock_kills_existing_student_session(self):
        student_client = self.client_class()
        student_client.force_login(self.student, backend=self.BACKEND)
        self.assertEqual(student_client.get(reverse("accounts:change-password")).status_code, 200)
        self.post(self.student, "lock")
        self.assertEqual(student_client.get(reverse("accounts:change-password")).status_code, 302)

    def test_reason_is_required_and_state_unchanged(self):
        resp = self.post(self.student, "lock", reason="ngắn")
        self.assertEqual(resp.status_code, 302)
        self.student.refresh_from_db()
        self.assertEqual(self.student.status, UserStatus.ACTIVE)
        self.assertEqual(mail.outbox, [])

    def test_double_lock_conflicts_without_second_email(self):
        self.post(self.student, "lock")
        mail.outbox.clear()
        self.post(self.student, "lock")
        self.assertEqual(mail.outbox, [])
        with self.assertRaises(AdminActionError) as ctx:
            admin_services.change_account_status(actor=self.admin, target_id=self.student.pk, role="STUDENT", action="lock", reason=REASON)
        self.assertEqual(ctx.exception.code, "conflict")

    def test_unlock_restores_previous_state(self):
        pending = self.make_user("cho@example.com", status=UserStatus.PENDING)
        for user, expected in ((self.student, UserStatus.ACTIVE), (pending, UserStatus.PENDING)):
            self.post(user, "lock")
            self.post(user, "unlock")
            user.refresh_from_db()
            self.assertEqual((user.status, user.is_active), (expected, True), user.email)

    def test_unlock_requires_locked_state(self):
        with self.assertRaises(AdminActionError) as ctx:
            admin_services.change_account_status(actor=self.admin, target_id=self.student.pk, role="STUDENT", action="unlock", reason=REASON)
        self.assertEqual(ctx.exception.code, "conflict")

    def test_company_accounts_use_company_endpoints_and_permission(self):
        company = self.make_user("dn@example.com", role=UserRole.EMPLOYER)
        self.post(company, "lock", kind="employer")
        company.refresh_from_db()
        self.assertEqual(company.status, UserStatus.LOCKED)
        # sai loại tài khoản trên URL -> 404, không đổi gì
        self.assertEqual(self.post(self.make_user("sv2@example.com"), "lock", kind="employer").status_code, 404)

    def test_permission_per_role_is_enforced_in_service(self):
        only_students = self.make_admin("a2@example.com", codes=[STUDENTS])
        company = self.make_user("dn@example.com", role=UserRole.EMPLOYER)
        with self.assertRaises(AdminActionError) as ctx:
            admin_services.change_account_status(actor=only_students, target_id=company.pk, role="EMPLOYER", action="lock", reason=REASON)
        self.assertEqual(ctx.exception.code, "forbidden")

    def test_admin_accounts_cannot_be_locked_through_this_module(self):
        other = self.make_admin("a3@example.com")
        self.assertEqual(self.post(other, "lock").status_code, 404)
        self.assertEqual(self.fresh(other).status, UserStatus.ACTIVE)

    def test_invalid_action_and_get_not_allowed(self):
        self.assertEqual(self.post(self.student, "delete").status_code, 404)
        url = reverse("accounts_admin:student-status", args=[self.student.pk, "lock"])
        self.assertEqual(self.client.get(url).status_code, 405)

    def test_mail_failure_does_not_undo_lock(self):
        with self.settings(EMAIL_BACKEND="apps.accounts.tests.test_register.BrokenBackend"):
            self.post(self.student, "lock")
        self.assertEqual(self.fresh(self.student).status, UserStatus.LOCKED)

    @skipUnless(HAS_AUDIT, "cần app moderation")
    def test_detail_shows_history(self):
        self.post(self.student, "lock")
        resp = self.client.get(reverse("accounts_admin:student-detail", args=[self.student.pk]))
        self.assertContains(resp, "account_locked")
        self.assertContains(resp, REASON)


class CreateAdminTests(AccountsTestCase):
    def setUp(self):
        super().setUp()
        seed = rbac.seed_default_groups()
        self.groups = {name: Group.objects.get(name=name) for name in seed}
        self.creator = self.login_as(self.make_admin(codes=[CREATE_ADMIN, STUDENTS, COMPANIES]))

    def post(self, **extra):
        data = {"email": "moi@example.com", "phone": "", "groups": [self.groups["Ban quản lý người dùng"].pk], **extra}
        return self.client.post(reverse("accounts_admin:admin-create"), data)

    def test_requires_permission(self):
        self.login_as(self.make_admin("khac@example.com", codes=[STUDENTS]))
        self.assertEqual(self.client.get(reverse("accounts_admin:admin-create")).status_code, 403)

    def test_form_only_offers_groups_creator_can_grant(self):
        names = {g.name for g in self.client.get(reverse("accounts_admin:admin-create")).context["form"].fields["groups"].queryset}
        self.assertEqual(names, {"Ban quản lý người dùng"})

    def test_success(self):
        resp = self.post(phone="0912345678")
        self.assertRedirects(resp, reverse("accounts_admin:admin-create"))
        user = User.objects.get(email="moi@example.com")
        self.assertEqual((user.role, user.status, user.is_staff, user.is_superuser), (UserRole.ADMIN, UserStatus.ACTIVE, True, False))
        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.phone, "0912345678")
        self.assertEqual(list(user.groups.all()), [self.groups["Ban quản lý người dùng"]])
        self.assertTrue(user.has_perm(STUDENTS))
        self.assertTrue(user.has_perm(COMPANIES))
        self.assertFalse(user.has_perm(CREATE_ADMIN))
        self.assertEqual(mail.outbox[-1].to, ["moi@example.com"])
        self.assertIn(reverse("accounts:forgot-password"), mail.outbox[-1].body)

    @skipUnless(HAS_AUDIT, "cần app moderation")
    def test_audit_log(self):
        self.post()
        row = audit_rows(action="admin_created").get()
        self.assertEqual((row.actor_id, row.metadata["groups"]), (self.creator.pk, ["Ban quản lý người dùng"]))

    def test_new_admin_sets_password_via_otp_then_logs_in(self):
        self.post()
        self.client.logout()
        self.assertEqual(self.client.post(reverse("accounts:admin-login"), {"identifier": "moi@example.com", "password": PASSWORD}).status_code, 200)
        self.client.post(reverse("accounts:forgot-password"), {"identifier": "moi@example.com"})
        self.client.post(reverse("accounts:reset-password"), {
            "identifier": "moi@example.com", "code": self.last_code(), "new_password1": "MatKhauMoi456", "new_password2": "MatKhauMoi456"})
        resp = self.client.post(reverse("accounts:admin-login"), {"identifier": "moi@example.com", "password": "MatKhauMoi456"})
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(self.is_logged_in())

    def test_duplicate_email_and_phone(self):
        self.make_user("moi@example.com")
        self.assertContains(self.post(), "Email này đã được sử dụng.")
        self.make_user("x@example.com", phone="0912345678")
        self.assertContains(self.post(email="khac@example.com", phone="0912345678"), "Số điện thoại này đã được sử dụng.")

    def test_group_required(self):
        resp = self.client.post(reverse("accounts_admin:admin-create"), {"email": "moi@example.com", "phone": ""})
        self.assertContains(resp, "Trường này là bắt buộc")
        self.assertFalse(User.objects.filter(email="moi@example.com").exists())

    def test_cannot_grant_group_with_permissions_creator_lacks(self):
        with self.assertRaises(AdminActionError) as ctx:
            admin_services.create_admin_account(actor=self.creator, email="x@example.com", phone="", group_ids=[self.groups["Ban kiểm duyệt minh chứng"].pk])
        self.assertEqual(ctx.exception.code, "forbidden")
        self.assertFalse(User.objects.filter(email="x@example.com").exists())

    def test_mail_failure_keeps_account(self):
        with self.settings(EMAIL_BACKEND="apps.accounts.tests.test_register.BrokenBackend"):
            resp = self.post(email="loi@example.com")
        self.assertTrue(User.objects.filter(email="loi@example.com").exists())
        self.assertEqual(resp.status_code, 302)

    def test_public_register_cannot_make_admin(self):
        self.client.logout()
        resp = self.client.post(reverse("accounts:register-student"), {"email": "x@example.com", "role": "ADMIN"})
        self.assertFalse(User.objects.filter(email="x@example.com", role=UserRole.ADMIN).exists())
        self.assertEqual(resp.status_code, 200)


class PermissionManagementTests(AccountsTestCase):
    def setUp(self):
        super().setUp()
        rbac.seed_default_groups()
        self.g_accounts = Group.objects.get(name="Ban quản lý người dùng")
        self.g_system = Group.objects.get(name="Ban kiểm duyệt minh chứng")
        self.manager = self.make_admin("qlq@example.com", codes=[MANAGE_PERMS, STUDENTS])
        self.target = self.make_admin("muctieu@example.com")

    def access(self, actor, target, groups=(), codes=()):
        return admin_services.set_user_access(actor=actor, target_id=target.pk, group_ids=[g.pk for g in groups], codes=list(codes))

    def test_assign_group_and_direct_permission(self):
        self.login_as(self.manager)
        resp = self.client.post(reverse("accounts_admin:admin-access", args=[self.target.pk]),
                                {"permissions": [STUDENTS]})
        self.assertRedirects(resp, reverse("accounts_admin:admin-list"))
        target = self.fresh(self.target)
        self.assertTrue(target.has_perm(STUDENTS))
        self.assertFalse(target.has_perm(COMPANIES))

    def test_cannot_grant_permission_you_do_not_have(self):
        with self.assertRaises(AdminActionError) as ctx:
            self.access(self.manager, self.target, codes=[COMPANIES])
        self.assertEqual(ctx.exception.code, "forbidden")
        self.assertFalse(self.fresh(self.target).has_perm(COMPANIES))

    def test_cannot_grant_group_with_more_permissions_than_you_have(self):
        with self.assertRaises(AdminActionError):
            self.access(self.manager, self.target, groups=[self.g_accounts])
        with self.assertRaises(AdminActionError):
            self.access(self.manager, self.target, groups=[self.g_system])
        self.assertFalse(self.fresh(self.target).has_perm(CREATE_ADMIN))

    def test_cannot_change_own_access(self):
        with self.assertRaises(AdminActionError) as ctx:
            self.access(self.manager, self.manager, codes=[MANAGE_PERMS, STUDENTS])
        self.assertIn("chính mình", ctx.exception.message)

    def test_only_superuser_can_modify_superuser(self):
        boss = self.make_admin("boss@example.com", superuser=True)
        with self.assertRaises(AdminActionError):
            self.access(self.manager, boss, codes=[])
        self.access(self.make_admin("boss2@example.com", superuser=True), boss, codes=[STUDENTS])

    def test_target_must_be_admin_role(self):
        student = self.make_user("sv@example.com")
        with self.assertRaises(AdminActionError) as ctx:
            self.access(self.manager, student, codes=[STUDENTS])
        self.assertEqual(ctx.exception.code, "not_found")

    def test_unknown_permission_rejected(self):
        with self.assertRaises(AdminActionError):
            self.access(self.manager, self.target, codes=["auth.delete_user"])
        with self.assertRaises(AdminActionError):
            self.access(self.manager, self.target, codes=["accounts.not_exists"])

    def test_removal_is_allowed_and_audited(self):
        self.access(self.make_admin("s@example.com", superuser=True), self.target, groups=[self.g_accounts], codes=[STUDENTS])
        result = self.access(self.manager, self.target, groups=[], codes=[])
        self.assertEqual(result["removed"], [STUDENTS])
        target = self.fresh(self.target)
        self.assertFalse(target.has_perm(STUDENTS))
        self.assertFalse(target.groups.exists())

    @skipUnless(HAS_AUDIT, "cần app moderation")
    def test_access_change_is_audited(self):
        self.access(self.make_admin("s@example.com", superuser=True), self.target, codes=[STUDENTS])
        row = audit_rows(action="user_access_changed").get()
        self.assertEqual((row.target_id, row.metadata["added"]), (self.target.pk, [STUDENTS]))

    def test_group_permissions_edit(self):
        group = Group.objects.create(name="Mới")
        self.login_as(self.manager)
        resp = self.client.post(reverse("accounts_admin:group-edit", args=[group.pk]), {"permissions": [STUDENTS]})
        self.assertRedirects(resp, reverse("accounts_admin:group-list"))
        self.assertEqual(rbac.group_codes(group), {STUDENTS})
        with self.assertRaises(AdminActionError):  # không trao quyền mình chưa có
            admin_services.set_group_permissions(actor=self.manager, group=group, codes=[STUDENTS, COMPANIES])

    def test_cannot_edit_group_you_belong_to(self):
        self.manager.groups.add(self.g_accounts)
        manager = self.fresh(self.manager)
        with self.assertRaises(AdminActionError) as ctx:
            admin_services.set_group_permissions(actor=manager, group=self.g_accounts, codes=[STUDENTS])
        self.assertIn("đang thuộc về", ctx.exception.message)

    def test_unmanaged_group_is_flagged_and_locked_for_non_superuser(self):
        from django.contrib.auth.models import Permission
        odd = Group.objects.create(name="Lạ")
        odd.permissions.add(Permission.objects.get(codename="delete_user"))
        self.assertFalse(rbac.group_is_managed(odd))
        with self.assertRaises(AdminActionError):
            admin_services.set_group_permissions(actor=self.manager, group=odd, codes=[STUDENTS])
        with self.assertRaises(AdminActionError):
            self.access(self.manager, self.target, groups=[odd])

    def test_pages_render(self):
        self.login_as(self.manager)
        self.assertContains(self.client.get(reverse("accounts_admin:admin-list")), "muctieu@example.com")
        self.assertEqual(self.client.get(reverse("accounts_admin:admin-access", args=[self.target.pk])).status_code, 200)
        self.assertContains(self.client.get(reverse("accounts_admin:group-list")), "Ban quản lý người dùng")
        self.assertEqual(self.client.get(reverse("accounts_admin:group-edit", args=[self.g_accounts.pk])).status_code, 200)

    def test_default_groups_include_moderation_permissions(self):
        self.assertEqual(len(rbac.seed_default_groups()), 4)
        self.assertEqual(
            rbac.group_codes(Group.objects.get(name="Ban xử lý báo cáo vi phạm")),
            {"moderation.monitor_opportunities", "moderation.handle_report", "moderation.moderate_content", "moderation.lock_reported_account"},
        )
        self.assertEqual(rbac.group_codes(Group.objects.get(name="Ban kiểm duyệt minh chứng")), {"moderation.verify_certificate", "moderation.verify_company"})

    def test_seed_command_is_idempotent_and_respects_edits(self):
        call_command("seed_admin_groups")
        group = Group.objects.get(name="Ban xử lý báo cáo vi phạm")
        group.permissions.clear()
        call_command("seed_admin_groups")  # không ghi đè chỉnh sửa
        self.assertEqual(group.permissions.count(), 0)
        call_command("seed_admin_groups", "--reset")
        self.assertEqual(rbac.group_codes(group), set(rbac.DEFAULT_GROUPS[group.name]))


class RemoveAdminTests(AccountsTestCase):
    def setUp(self):
        super().setUp()
        self.boss = self.login_as(self.make_admin("boss-removal@example.com", superuser=True))
        group = Group.objects.get(name="Ban quản lý người dùng")
        self.target = self.make_admin("departing-admin@example.com", groups=[group], codes=[STUDENTS])
        self.url = reverse("accounts_admin:admin-delete", args=[self.target.pk])
        self.list_url = reverse("accounts_admin:admin-list")

    def test_remove_revokes_sessions_credentials_and_permissions_but_retains_identity(self):
        from apps.accounts.services import issue_otp
        from apps.accounts.models import OtpPurpose
        victim_client = self.client_class()
        victim_client.force_login(self.target, backend=self.BACKEND)
        token, _ = issue_otp(self.target, OtpPurpose.PASSWORD_RESET)
        self.assertContains(self.client.get(self.list_url), "Thêm quản trị viên")
        self.assertContains(self.client.get(self.list_url), self.url)
        self.assertContains(self.client.get(self.url), "Xác nhận xóa quản trị viên")
        self.assertIsNone(self.fresh(self.target).admin_removed_at)
        self.assertContains(self.client.post(self.url, {"reason": ""}), "Xác nhận xóa quản trị viên")
        self.assertIsNone(self.fresh(self.target).admin_removed_at)
        self.assertRedirects(self.client.post(self.url, {"reason": REASON}), self.list_url)
        target = self.fresh(self.target)
        self.assertIsNotNone(target.admin_removed_at)
        self.assertEqual(target.status, UserStatus.LOCKED)
        self.assertFalse(target.can_login)
        self.assertFalse(target.is_staff)
        self.assertFalse(target.has_usable_password())
        self.assertFalse(target.groups.exists())
        self.assertFalse(target.user_permissions.exists())
        token.refresh_from_db()
        self.assertIsNotNone(token.used_at)
        self.assertNotContains(self.client.get(self.list_url), target.email)
        archived = self.client.get(self.list_url, {"removed": "1"})
        self.assertContains(archived, target.email)
        self.assertNotContains(archived, self.url)
        self.assertEqual(victim_client.get(reverse("accounts_admin:student-list")).status_code, 302)
        self.assertEqual(self.client.get(reverse("accounts_admin:admin-access", args=[target.pk])).status_code, 404)
        self.assertEqual(self.client.post(self.url, {"reason": REASON}).status_code, 404)
        if HAS_AUDIT:
            self.assertTrue(audit_rows(action="admin_removed", target_id=target.pk, actor=self.boss).exists())

    def test_only_superadmin_and_never_superadmins_as_targets(self):
        for target in (self.boss, self.make_admin("another-boss@example.com", superuser=True)):
            url = reverse("accounts_admin:admin-delete", args=[target.pk])
            self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(self.client.post(url, {"reason": REASON}).status_code, 403)
            self.assertTrue(self.fresh(target).can_login)
        for actor in (self.make_admin("delegated@example.com", codes=[MANAGE_PERMS, CREATE_ADMIN]),
                      self.make_user("student-delete-admin@example.com")):
            self.login_as(actor)
            self.assertEqual(self.client.get(self.url).status_code, 403)
            self.assertEqual(self.client.post(self.url, {"reason": REASON}).status_code, 403)
        self.assertIsNone(self.fresh(self.target).admin_removed_at)
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)

    @skipUnless(HAS_AUDIT, "cần moderation")
    def test_removal_reopens_active_report_and_preserves_resolved_and_history(self):
        from apps.moderation.models import Report
        reporter = self.make_user("reporter-remove@example.com")
        user = self.make_user("reported-remove@example.com")
        active = Report.objects.create(reporter=reporter, target_user=user, title="Đang xử lý",
                                       reason=REASON, assigned_to=self.target, status="IN_REVIEW")
        finished = Report.objects.create(reporter=reporter, target_user=user, title="Đã xử lý",
                                         reason=REASON, assigned_to=self.target, status="RESOLVED")
        self.assertRedirects(self.client.post(self.url, {"reason": REASON}), self.list_url)
        active.refresh_from_db()
        finished.refresh_from_db()
        self.assertEqual((active.status, active.assigned_to_id), ("OPEN", None))
        self.assertEqual((finished.status, finished.assigned_to_id), ("RESOLVED", self.target.pk))
        self.assertEqual(audit_rows(action="admin_removed", target_id=self.target.pk).get().metadata["reopened_reports"], 1)
