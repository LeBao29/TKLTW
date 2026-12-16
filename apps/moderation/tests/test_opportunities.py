from datetime import timedelta

from django.apps import apps
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from apps.accounts.admin_services import AdminActionError
from apps.accounts.models import UserStatus
from apps.moderation import opportunity_services as svc
from apps.moderation.models import AppendOnlyError, AuditLog, ModerationRecord

from .helpers import NOTIFICATIONS, ModerationTestCase

MONITOR, REVIEW, MODERATE = "moderation.monitor_opportunities", "moderation.review_opportunity", "moderation.moderate_content"
LONG = "Nội dung có dấu hiệu vi phạm quy định đăng tin."


class OpportunityServiceTests(ModerationTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.make_admin(codes=[REVIEW, MODERATE, MONITOR])

    def review(self, opp, decision="PUBLISHED", reason="", actor=None):
        return svc.review_opportunity(actor=actor or self.admin, opportunity_id=opp.pk, decision=decision, reason=reason)

    # ---- MD083
    def test_approve_publishes_and_records_everything(self):
        opp = self.make_ready_opportunity()
        self.review(opp)
        opp = self.reload(opp)
        self.assertEqual(opp.status, "PUBLISHED")
        self.assertIsNotNone(opp.published_at)
        record = ModerationRecord.objects.get()
        self.assertEqual((record.kind, record.outcome, record.from_status, record.to_status, record.actor_id),
                         ("REVIEW", "APPROVED", "PENDING", "PUBLISHED", self.admin.pk))
        self.assertTrue(AuditLog.objects.filter(action="opportunity_approved", target_id=opp.pk, actor=self.admin).exists())
        self.assertEqual((NOTIFICATIONS[0]["recipient"], NOTIFICATIONS[0]["type"]), (opp.company.user, "OPPORTUNITY_APPROVED"))

    def test_approve_is_blocked_until_listing_is_complete(self):
        cases = {
            "doanh nghiệp chưa xác thực": dict(company_status="PENDING"),
            "tài khoản bị khóa": dict(account_status=UserStatus.LOCKED),
            "hạn đăng đã qua": dict(deadline=timezone.localdate() - timedelta(days=1)),
            "thiếu yêu cầu": dict(requirement=False),
            "thiếu lịch": dict(schedule=False),
            "thiếu ngày": dict(start_date=None),
            "lịch không đủ giờ": dict(hours_per_week=48),
            "thiếu mô tả": dict(description="  "),
        }
        for label, kwargs in cases.items():
            opp = self.make_ready_opportunity(title=label, **kwargs)
            with self.assertRaises(AdminActionError, msg=label) as ctx:
                self.review(opp)
            self.assertEqual(ctx.exception.code, "invalid", label)
            self.assertEqual(self.reload(opp).status, "PENDING", label)
        self.assertFalse(ModerationRecord.objects.exists())
        self.assertEqual(NOTIFICATIONS, [])  # lỗi thì không phát thông báo

    def test_incomplete_listing_can_still_be_rejected(self):
        # PD03: thiếu trường bắt buộc không thể tồn tại ở PENDING;
        # thiếu lịch vẫn có thể bị từ chối bởi moderator.
        opp = self.make_ready_opportunity(schedule=False)
        self.review(opp, "REJECTED", "Thiếu lịch học việc, vui lòng bổ sung")
        self.assertEqual(self.reload(opp).status, "REJECTED")

    def test_nondraft_missing_fields_rejected_by_database(self):
        for fields in (dict(deadline=None), dict(location=""), dict(mode=None),
                       dict(description=""), dict(slots=None), dict(hours_per_week=None)):
            with self.subTest(fields=fields), self.assertRaises(IntegrityError), transaction.atomic():
                self.make_ready_opportunity(**fields)
        self.assertFalse(ModerationRecord.objects.exists())
        self.assertEqual(NOTIFICATIONS, [])

    def test_reject_needs_reason_and_tells_company(self):
        opp = self.make_ready_opportunity()
        with self.assertRaises(AdminActionError):
            self.review(opp, "REJECTED", "ngắn")
        self.assertEqual(self.reload(opp).status, "PENDING")
        self.review(opp, "REJECTED", "Mô tả quá sơ sài, chưa nêu rõ công việc")
        self.assertIn("Mô tả quá sơ sài", NOTIFICATIONS[0]["body"])
        self.assertEqual(ModerationRecord.objects.get().reason, "Mô tả quá sơ sài, chưa nêu rõ công việc")

    def test_only_pending_can_be_reviewed_once(self):
        opp = self.make_ready_opportunity()
        self.review(opp)
        for decision, reason in (("PUBLISHED", ""), ("REJECTED", "Từ chối sau khi đã duyệt")):
            with self.assertRaises(AdminActionError) as ctx:
                self.review(opp, decision, reason)
            self.assertEqual(ctx.exception.code, "conflict")
        draft = self.make_ready_opportunity(status="DRAFT")
        with self.assertRaises(AdminActionError):
            self.review(draft)
        self.assertEqual(ModerationRecord.objects.count(), 1)

    def test_permissions_and_invalid_input(self):
        opp = self.make_ready_opportunity()
        for codes in ([MONITOR], [MODERATE]):
            with self.assertRaises(AdminActionError) as ctx:
                self.review(opp, actor=self.make_admin(f"x{len(codes)}{codes[0][-4:]}@example.com", codes=codes))
            self.assertEqual(ctx.exception.code, "forbidden")
        with self.assertRaises(AdminActionError):
            self.review(opp, "MAYBE")
        with self.assertRaises(AdminActionError) as ctx:
            svc.review_opportunity(actor=self.admin, opportunity_id=999999, decision="PUBLISHED")
        self.assertEqual(ctx.exception.code, "not_found")

    def test_notification_failure_does_not_undo_decision(self):
        opp = self.make_ready_opportunity()
        with self.settings(MODERATION_NOTIFY_FUNC="apps.moderation.tests.helpers.nope"):
            self.review(opp)
        self.assertEqual(self.reload(opp).status, "PUBLISHED")

    # ---- MD085
    def test_remove_published_and_paused_keeps_the_row(self):
        for status in ("PUBLISHED", "PAUSED"):
            opp = self.make_ready_opportunity(status=status)
            svc.remove_opportunity(actor=self.admin, opportunity_id=opp.pk, reason=LONG)
            self.assertEqual(self.reload(opp).status, "REMOVED")  # xóa mềm: bản ghi vẫn còn
        record = ModerationRecord.objects.filter(outcome="REMOVED").first()
        self.assertEqual((record.kind, record.to_status, record.reason), ("REMOVAL", "REMOVED", LONG))
        self.assertTrue(AuditLog.objects.filter(action="opportunity_removed", reason=LONG).exists())
        self.assertEqual(NOTIFICATIONS[0]["type"], "OPPORTUNITY_REMOVED")
        self.assertIn(LONG, NOTIFICATIONS[0]["body"])

    def test_remove_rejects_other_states_missing_reason_and_missing_permission(self):
        for status in ("DRAFT", "PENDING", "REJECTED", "CLOSED", "EXPIRED", "REMOVED"):
            opp = self.make_ready_opportunity(status=status)
            with self.assertRaises(AdminActionError, msg=status) as ctx:
                svc.remove_opportunity(actor=self.admin, opportunity_id=opp.pk, reason=LONG)
            self.assertEqual(ctx.exception.code, "conflict", status)
            self.assertEqual(self.reload(opp).status, status)
        opp = self.make_ready_opportunity(status="PUBLISHED")
        with self.assertRaises(AdminActionError):
            svc.remove_opportunity(actor=self.admin, opportunity_id=opp.pk, reason="ngắn")
        with self.assertRaises(AdminActionError) as ctx:
            svc.remove_opportunity(actor=self.make_admin("r@example.com", codes=[REVIEW]), opportunity_id=opp.pk, reason=LONG)
        self.assertEqual(ctx.exception.code, "forbidden")
        self.assertEqual(self.reload(opp).status, "PUBLISHED")

    def test_removal_never_touches_related_records(self):
        opp = self.make_ready_opportunity(status="PUBLISHED")
        svc.remove_opportunity(actor=self.admin, opportunity_id=opp.pk, reason=LONG)
        self.assertEqual(apps.get_model("opportunities", "OpportunityRequirement").objects.filter(opportunity=opp).count(), 1)
        self.assertEqual(apps.get_model("opportunities", "Opportunity").objects.filter(pk=opp.pk).count(), 1)

    # ---- MD084
    def test_content_check_clear_and_warn_do_not_change_status(self):
        opp = self.make_ready_opportunity(status="PUBLISHED", benefits="Cần đóng phí hồ sơ 300k")
        svc.check_content(actor=self.admin, opportunity_id=opp.pk, outcome="CLEAR")
        svc.check_content(actor=self.admin, opportunity_id=opp.pk, outcome="WARN", reason="Không được thu phí của người học")
        self.assertEqual(self.reload(opp).status, "PUBLISHED")
        clear, warn = ModerationRecord.objects.order_by("id")
        self.assertEqual((clear.outcome, warn.outcome, warn.kind), ("CLEAR", "WARNED", "CONTENT_CHECK"))
        self.assertIn("fee", [f["code"] for f in warn.flags])  # chụp lại dấu hiệu tại thời điểm kiểm duyệt
        self.assertEqual([n["type"] for n in NOTIFICATIONS], ["OPPORTUNITY_WARNING"])

    def test_content_check_warn_requires_reason(self):
        opp = self.make_ready_opportunity(status="PUBLISHED")
        with self.assertRaises(AdminActionError):
            svc.check_content(actor=self.admin, opportunity_id=opp.pk, outcome="WARN", reason="")
        self.assertFalse(ModerationRecord.objects.exists())

    def test_content_check_remove_follows_removal_rules(self):
        published = self.make_ready_opportunity(status="PUBLISHED")
        svc.check_content(actor=self.admin, opportunity_id=published.pk, outcome="REMOVE", reason=LONG)
        self.assertEqual(self.reload(published).status, "REMOVED")
        self.assertEqual(ModerationRecord.objects.get().kind, "CONTENT_CHECK")
        pending = self.make_ready_opportunity(status="PENDING")
        with self.assertRaises(AdminActionError) as ctx:
            svc.check_content(actor=self.admin, opportunity_id=pending.pk, outcome="REMOVE", reason=LONG)
        self.assertIn("từ chối", ctx.exception.message)

    def test_content_check_state_and_permission_rules(self):
        closed = self.make_ready_opportunity(status="CLOSED")
        with self.assertRaises(AdminActionError) as ctx:
            svc.check_content(actor=self.admin, opportunity_id=closed.pk, outcome="CLEAR")
        self.assertEqual(ctx.exception.code, "conflict")
        with self.assertRaises(AdminActionError):
            svc.check_content(actor=self.admin, opportunity_id=closed.pk, outcome="EXPLODE")
        pub = self.make_ready_opportunity(status="PUBLISHED")
        with self.assertRaises(AdminActionError) as ctx:
            svc.check_content(actor=self.make_admin("m@example.com", codes=[MONITOR]), opportunity_id=pub.pk, outcome="CLEAR")
        self.assertEqual(ctx.exception.code, "forbidden")

    def test_history_is_append_only(self):
        self.review(self.make_ready_opportunity())
        record = ModerationRecord.objects.get()
        with self.assertRaises(AppendOnlyError):
            record.reason = "sửa"
            record.save()
        with self.assertRaises(AppendOnlyError):
            record.delete()
        with self.assertRaises(AppendOnlyError):
            ModerationRecord.objects.all().update(reason="x")

    # ---- MD031
    def test_public_visibility_rules(self):
        self.assertTrue(svc.is_publicly_visible(self.make_ready_opportunity(status="PUBLISHED")))
        no = {
            "chưa công khai": dict(status="PENDING"), "tạm dừng": dict(status="PAUSED"),
            "hết hạn đăng": dict(status="PUBLISHED", deadline=timezone.localdate() - timedelta(days=1)),
            "doanh nghiệp chưa xác thực": dict(status="PUBLISHED", company_status="PENDING"),
            "tài khoản bị khóa": dict(status="PUBLISHED", account_status=UserStatus.LOCKED),
        }
        for label, kwargs in no.items():
            self.assertFalse(svc.is_publicly_visible(self.make_ready_opportunity(**kwargs)), label)

    def test_public_queryset_matches_per_object_rule(self):
        cases = [dict(status=st, company_status=cs, account_status=ac, deadline=dl)
                 for st in ("PUBLISHED", "PAUSED", "PENDING")
                 for cs in ("VERIFIED", "PENDING")
                 for ac in (UserStatus.ACTIVE, UserStatus.LOCKED)
                 for dl in (timezone.localdate() + timedelta(days=3), timezone.localdate(), timezone.localdate() - timedelta(days=1))]
        made = [self.make_ready_opportunity(**c) for c in cases]
        expected = {o.pk for o in made if svc.is_publicly_visible(self.reload(o))}
        self.assertEqual(set(svc.public_queryset().values_list("pk", flat=True)), expected)
        self.assertTrue(expected and len(expected) < len(made))

    def test_counts(self):
        self.make_ready_opportunity(status="PENDING")
        self.make_ready_opportunity(status="PENDING")
        self.make_ready_opportunity(status="PUBLISHED")
        counts = svc.status_counts()
        self.assertEqual((counts["PENDING"], counts["PUBLISHED"], counts["REMOVED"]), (2, 1, 0))
        self.assertEqual(set(counts), set(svc.ALL_STATUSES))
        self.assertEqual(svc.queue_counts(), {"opportunities_pending": 2, "companies_pending": 0, "certificates_pending": 0, "reports_open": 0})


class OpportunityViewTests(ModerationTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.login_as(self.make_admin(codes=[REVIEW, MODERATE, MONITOR]))
        self.pending = self.make_ready_opportunity(title="Tin chờ duyệt")
        self.live = self.make_ready_opportunity(status="PUBLISHED", title="Tin đang đăng")

    def test_access_control(self):
        url = reverse("moderation:opportunity-list")
        self.client.logout()
        self.assertIn(reverse("accounts:admin-login"), self.client.get(url).url)
        student, _p = self.make_student()
        self.login_as(student)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.login_as(self.make_admin("khong@example.com", codes=["moderation.verify_company"]))
        self.assertEqual(self.client.get(url).status_code, 403)
        for codes in ([MONITOR], [REVIEW], [MODERATE]):  # chỉ cần MỘT trong ba quyền để xem
            self.login_as(self.make_admin(f"a{codes[0][-5:]}@example.com", codes=codes))
            self.assertEqual(self.client.get(url).status_code, 200, codes)

    def test_list_filters_search_and_public_flag(self):
        url = reverse("moderation:opportunity-list")
        resp = self.client.get(url)
        self.assertContains(resp, "Tin chờ duyệt")
        self.assertContains(resp, "Tin đang đăng")
        only = self.client.get(url, {"status": "PENDING"})
        self.assertContains(only, "Tin chờ duyệt")
        self.assertNotContains(only, "Tin đang đăng")
        self.assertContains(self.client.get(url, {"q": "đang đăng"}), "Tin đang đăng")
        self.assertContains(self.client.get(url, {"q": "khongco"}), "Không có tin nào")
        items = {o.title: o.is_public for o in resp.context["items"]}
        self.assertEqual(items, {"Tin chờ duyệt": False, "Tin đang đăng": True})

    def test_expired_filter_and_detail_label(self):
        expired = self.make_ready_opportunity(status="PUBLISHED", title="Tin hết hạn thực tế",
                                              deadline=timezone.localdate()-timedelta(days=1))
        response = self.client.get(reverse("moderation:opportunity-list"), {"status": "EXPIRED"})
        self.assertContains(response, expired.title)
        self.assertNotContains(response, self.live.title)
        detail = self.client.get(reverse("moderation:opportunity-detail", args=[expired.pk]))
        self.assertEqual(detail.context["opp"].status_label, "Hết hạn")
        self.assertFalse(detail.context["is_public"])

    def test_date_range_filter(self):
        old = self.make_ready_opportunity(title="Tin cũ")
        type(old).objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=40))
        url = reverse("moderation:opportunity-list")
        today = timezone.localdate()
        recent = self.client.get(url, {"created_from": (today - timedelta(days=7)).isoformat()})
        self.assertNotContains(recent, "Tin cũ")
        self.assertContains(recent, "Tin chờ duyệt")
        ranged = self.client.get(url, {"created_from": (today - timedelta(days=60)).isoformat(), "created_to": (today - timedelta(days=30)).isoformat()})
        self.assertContains(ranged, "Tin cũ")
        self.assertNotContains(ranged, "Tin chờ duyệt")
        bad = self.client.get(url, {"created_from": today.isoformat(), "created_to": (today - timedelta(days=3)).isoformat()})
        self.assertContains(bad, "Khoảng thời gian không hợp lệ")

    def test_page_size_cap(self):
        for i in range(55):
            self.make_ready_opportunity(title=f"Tin {i}")
        url = reverse("moderation:opportunity-list")
        self.assertEqual(len(self.client.get(url).context["items"]), 20)
        self.assertEqual(len(self.client.get(url, {"per_page": "50"}).context["items"]), 50)
        self.assertEqual(len(self.client.get(url, {"per_page": "5000"}).context["items"]), 20)

    def test_detail_shows_problems_flags_history_and_forms_by_permission(self):
        bad = self.make_ready_opportunity(title="Tin lỗi", schedule=False, benefits="Cần đặt cọc trước")
        resp = self.client.get(reverse("moderation:opportunity-detail", args=[bad.pk]))
        self.assertContains(resp, "Thiếu lịch học việc")
        self.assertContains(resp, "Yêu cầu người học nộp phí hoặc đặt cọc")
        self.assertContains(resp, "Duyệt tin")
        self.login_as(self.make_admin("chi-xem@example.com", codes=[MONITOR]))
        resp = self.client.get(reverse("moderation:opportunity-detail", args=[bad.pk]))
        self.assertNotContains(resp, "Duyệt tin")
        self.assertNotContains(resp, "Gỡ tin vi phạm")

    def test_review_endpoint_flow(self):
        url = reverse("moderation:opportunity-review", args=[self.pending.pk])
        detail = reverse("moderation:opportunity-detail", args=[self.pending.pk])
        resp = self.client.post(url, {"decision": "REJECTED", "reason": "x"}, follow=True)
        self.assertContains(resp, "ít nhất 10 ký tự")
        self.assertEqual(self.reload(self.pending).status, "PENDING")
        self.assertRedirects(self.client.post(url, {"decision": "PUBLISHED"}), detail)
        self.assertEqual(self.reload(self.pending).status, "PUBLISHED")
        resp = self.client.post(url, {"decision": "REJECTED", "reason": "Từ chối sau khi đã duyệt"}, follow=True)
        self.assertContains(resp, "Hãy tải lại trang")  # trạng thái đã đổi
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post(reverse("moderation:opportunity-review", args=[999999]), {"decision": "PUBLISHED"}).status_code, 404)

    def test_content_check_and_remove_endpoints(self):
        check = reverse("moderation:opportunity-content-check", args=[self.live.pk])
        self.client.post(check, {"outcome": "WARN", "reason": "Nội dung chưa phù hợp quy định"})
        self.assertEqual(self.reload(self.live).status, "PUBLISHED")
        self.client.post(reverse("moderation:opportunity-remove", args=[self.live.pk]), {"reason": LONG})
        self.assertEqual(self.reload(self.live).status, "REMOVED")
        resp = self.client.get(reverse("moderation:opportunity-detail", args=[self.live.pk]))
        self.assertContains(resp, "Đã gỡ")
        self.assertContains(resp, LONG)

    def test_action_endpoints_need_their_own_permission(self):
        self.login_as(self.make_admin("chi-xem@example.com", codes=[MONITOR]))
        for name, data in (("opportunity-review", {"decision": "PUBLISHED"}),
                           ("opportunity-content-check", {"outcome": "CLEAR"}),
                           ("opportunity-remove", {"reason": LONG})):
            self.assertEqual(self.client.post(reverse(f"moderation:{name}", args=[self.pending.pk]), data).status_code, 403, name)
        self.assertEqual(self.reload(self.pending).status, "PENDING")
