from django.core import mail
from django.urls import reverse

from apps.accounts.admin_services import AdminActionError
from apps.accounts.models import UserStatus
from apps.moderation import report_services as svc
from apps.moderation import services
from apps.moderation.models import AppendOnlyError, AuditLog, ModerationRecord, Report, ReportReply

from .helpers import NOTIFICATIONS, ModerationTestCase, pdf

HANDLE, MODERATE, MANAGE_COMPANIES = "moderation.handle_report", "moderation.moderate_content", "accounts.manage_companies"
RESOLUTION = "Đã xác minh báo cáo là đúng và xử lý theo quy định."
DESC = "Doanh nghiệp yêu cầu nộp phí 500.000đ trước khi nhận vào thực tập."


class ReportFlowBase(ModerationTestCase):
    def setUp(self):
        super().setUp()
        self.student, _p = self.make_student()
        self.handler = self.make_admin("xl@example.com", codes=[HANDLE, MODERATE, MANAGE_COMPANIES])
        self.opp = self.make_ready_opportunity(status="PUBLISHED")
        self.company_user = self.opp.company.user

    def report_on_opportunity(self, reporter=None, **kw):
        return services.submit_report(reporter=reporter or self.student, reason_type="scam", description=DESC,
                                      target_opportunity=kw.get("opp", self.opp))

    def report_on_company(self, reporter=None):
        return services.submit_report(reporter=reporter or self.student, reason_type="scam", description=DESC,
                                      target_user=self.company_user)

    def in_review(self, report, actor=None):
        svc.take_report(actor=actor or self.handler, report_id=report.pk)
        NOTIFICATIONS.clear()
        return self.reload(report)


class TakeAndResolveTests(ReportFlowBase):
    def test_take_assigns_and_notifies_reporter_with_link(self):
        report = self.report_on_company()
        NOTIFICATIONS.clear()
        result = svc.take_report(actor=self.handler, report_id=report.pk)
        self.assertEqual((result.status, result.assigned_to), ("IN_REVIEW", self.handler))
        self.assertEqual(NOTIFICATIONS[0]["recipient"], self.student)
        self.assertEqual(NOTIFICATIONS[0]["target_url"], reverse("moderation:my-report-detail", args=[report.pk]))
        self.assertTrue(AuditLog.objects.filter(action="report_taken", actor=self.handler).exists())

    def test_take_only_once_and_needs_permission(self):
        report = self.report_on_company()
        with self.assertRaises(AdminActionError) as ctx:
            svc.take_report(actor=self.make_admin("k@example.com", codes=["moderation.verify_company"]), report_id=report.pk)
        self.assertEqual(ctx.exception.code, "forbidden")
        svc.take_report(actor=self.handler, report_id=report.pk)
        other = self.make_admin("khac@example.com", codes=[HANDLE])
        with self.assertRaises(AdminActionError) as ctx:
            svc.take_report(actor=other, report_id=report.pk)
        self.assertEqual(ctx.exception.code, "conflict")
        self.assertEqual(self.reload(report).assigned_to, self.handler)

    def test_resolve_records_everything_and_replies_in_one_step(self):
        report = self.in_review(self.report_on_company())
        result = svc.resolve_report(actor=self.handler, report_id=report.pk, decision="RESOLVED", resolution=RESOLUTION,
                                    reply="Cảm ơn bạn, chúng tôi đã xử lý doanh nghiệp này.")
        self.assertEqual((result.status, result.resolution), ("RESOLVED", RESOLUTION))
        self.assertIsNotNone(result.resolved_at)
        self.assertEqual(ReportReply.objects.get().body, "Cảm ơn bạn, chúng tôi đã xử lý doanh nghiệp này.")
        self.assertIn("Phản hồi:", NOTIFICATIONS[0]["body"])
        self.assertTrue(AuditLog.objects.filter(action="report_resolved", reason=RESOLUTION).exists())

    def test_reject_report(self):
        report = self.in_review(self.report_on_company())
        result = svc.resolve_report(actor=self.handler, report_id=report.pk, decision="REJECTED",
                                    resolution="Không đủ căn cứ để kết luận vi phạm.")
        self.assertEqual(result.status, "REJECTED")
        self.assertIn("không được chấp nhận", NOTIFICATIONS[0]["body"])
        with self.assertRaises(AdminActionError):  # từ chối thì không kèm hành động
            report2 = self.in_review(self.report_on_opportunity())
            svc.resolve_report(actor=self.handler, report_id=report2.pk, decision="REJECTED",
                               resolution="Không đủ căn cứ để kết luận.", action="REMOVE_OPPORTUNITY")

    def test_state_machine(self):
        report = self.report_on_company()
        with self.assertRaises(AdminActionError) as ctx:  # chưa tiếp nhận thì chưa kết luận được
            svc.resolve_report(actor=self.handler, report_id=report.pk, decision="RESOLVED", resolution=RESOLUTION)
        self.assertEqual(ctx.exception.code, "conflict")
        self.in_review(report)
        svc.resolve_report(actor=self.handler, report_id=report.pk, decision="RESOLVED", resolution=RESOLUTION)
        with self.assertRaises(AdminActionError):
            svc.resolve_report(actor=self.handler, report_id=report.pk, decision="REJECTED", resolution=RESOLUTION)
        self.assertEqual(self.reload(report).status, "RESOLVED")

    def test_only_assignee_or_superuser_can_conclude(self):
        report = self.in_review(self.report_on_company())
        other = self.make_admin("khac@example.com", codes=[HANDLE])
        with self.assertRaises(AdminActionError) as ctx:
            svc.resolve_report(actor=other, report_id=report.pk, decision="RESOLVED", resolution=RESOLUTION)
        self.assertEqual(ctx.exception.code, "forbidden")
        boss = self.make_admin("boss@example.com", superuser=True)
        svc.resolve_report(actor=boss, report_id=report.pk, decision="RESOLVED", resolution=RESOLUTION)

    def test_input_validation(self):
        report = self.in_review(self.report_on_company())
        bad = [dict(decision="RESOLVED", resolution="ngắn"), dict(decision="MAYBE", resolution=RESOLUTION),
               dict(decision="RESOLVED", resolution=RESOLUTION, action="DELETE_ALL"),
               dict(decision="RESOLVED", resolution=RESOLUTION, reply="ngắn")]
        for kwargs in bad:
            with self.assertRaises(AdminActionError, msg=kwargs):
                svc.resolve_report(actor=self.handler, report_id=report.pk, **kwargs)
        self.assertEqual(self.reload(report).status, "IN_REVIEW")
        with self.assertRaises(AdminActionError) as ctx:
            svc.take_report(actor=self.handler, report_id=999999)
        self.assertEqual(ctx.exception.code, "not_found")


class LinkedActionTests(ReportFlowBase):
    def test_remove_opportunity_in_same_transaction_and_links_report(self):
        report = self.in_review(self.report_on_opportunity())
        svc.resolve_report(actor=self.handler, report_id=report.pk, decision="RESOLVED", resolution=RESOLUTION,
                           action="REMOVE_OPPORTUNITY")
        self.assertEqual(self.reload(self.opp).status, "REMOVED")
        record = ModerationRecord.objects.get()
        self.assertEqual((record.report_id, record.outcome, record.actor_id), (report.pk, "REMOVED", self.handler.pk))
        types = sorted(n["type"] for n in NOTIFICATIONS)
        self.assertEqual(types, ["OPPORTUNITY_REMOVED", "REPORT_RESOLVED"])

    def test_remove_needs_moderate_permission_and_nothing_changes_on_failure(self):
        handler_only = self.make_admin("h@example.com", codes=[HANDLE])
        report = self.in_review(self.report_on_opportunity(), actor=handler_only)
        with self.assertRaises(AdminActionError) as ctx:
            svc.resolve_report(actor=handler_only, report_id=report.pk, decision="RESOLVED", resolution=RESOLUTION,
                               action="REMOVE_OPPORTUNITY", reply="Phản hồi sẽ không được lưu")
        self.assertEqual(ctx.exception.code, "forbidden")
        self.assertEqual((self.reload(report).status, self.reload(self.opp).status), ("IN_REVIEW", "PUBLISHED"))
        self.assertFalse(ReportReply.objects.exists())
        self.assertEqual(NOTIFICATIONS, [])

    def test_remove_fails_atomically_when_opportunity_is_no_longer_removable(self):
        report = self.in_review(self.report_on_opportunity())
        type(self.opp).objects.filter(pk=self.opp.pk).update(status="CLOSED")
        with self.assertRaises(AdminActionError) as ctx:
            svc.resolve_report(actor=self.handler, report_id=report.pk, decision="RESOLVED", resolution=RESOLUTION,
                               action="REMOVE_OPPORTUNITY")
        self.assertEqual(ctx.exception.code, "conflict")
        self.assertEqual(self.reload(report).status, "IN_REVIEW")
        self.assertFalse(ModerationRecord.objects.exists())

    def test_remove_requires_opportunity_target(self):
        report = self.in_review(self.report_on_company())
        with self.assertRaises(AdminActionError):
            svc.resolve_report(actor=self.handler, report_id=report.pk, decision="RESOLVED", resolution=RESOLUTION,
                               action="REMOVE_OPPORTUNITY")

    def test_lock_account_locks_and_emails_after_commit(self):
        report = self.in_review(self.report_on_company())
        svc.resolve_report(actor=self.handler, report_id=report.pk, decision="RESOLVED", resolution=RESOLUTION, action="LOCK_ACCOUNT")
        self.company_user.refresh_from_db()
        self.assertEqual((self.company_user.status, self.company_user.is_active), (UserStatus.LOCKED, False))
        self.assertEqual(mail.outbox[-1].to, [self.company_user.email])
        self.assertTrue(AuditLog.objects.filter(action="account_locked", actor=self.handler).exists())
        self.assertEqual(self.reload(report).status, "RESOLVED")

    def test_lock_needs_account_permission_and_valid_target(self):
        no_lock = self.make_admin("n@example.com", codes=[HANDLE])
        report = self.in_review(self.report_on_company(), actor=no_lock)
        with self.assertRaises(AdminActionError) as ctx:
            svc.resolve_report(actor=no_lock, report_id=report.pk, decision="RESOLVED", resolution=RESOLUTION, action="LOCK_ACCOUNT")
        self.assertEqual(ctx.exception.code, "forbidden")
        self.company_user.refresh_from_db()
        self.assertEqual(self.company_user.status, UserStatus.ACTIVE)
        opp_report = self.in_review(self.report_on_opportunity(), actor=self.handler)
        with self.assertRaises(AdminActionError):
            svc.resolve_report(actor=self.handler, report_id=opp_report.pk, decision="RESOLVED", resolution=RESOLUTION, action="LOCK_ACCOUNT")

    def test_lock_when_already_locked_conflicts_without_resolving(self):
        report = self.in_review(self.report_on_company())
        type(self.company_user).objects.filter(pk=self.company_user.pk).update(status=UserStatus.LOCKED)
        with self.assertRaises(AdminActionError) as ctx:
            svc.resolve_report(actor=self.handler, report_id=report.pk, decision="RESOLVED", resolution=RESOLUTION, action="LOCK_ACCOUNT")
        self.assertEqual(ctx.exception.code, "conflict")
        self.assertEqual(self.reload(report).status, "IN_REVIEW")


class ReplyTests(ReportFlowBase):
    def resolved(self):
        report = self.in_review(self.report_on_company())
        svc.resolve_report(actor=self.handler, report_id=report.pk, decision="RESOLVED", resolution=RESOLUTION)
        NOTIFICATIONS.clear()
        return report

    def test_reply_after_conclusion_notifies_reporter(self):
        report = self.resolved()
        reply = svc.reply_to_report(actor=self.handler, report_id=report.pk, body="Chúng tôi đã khóa tài khoản vi phạm.")
        self.assertEqual((reply.author, reply.report), (self.handler, report))
        self.assertEqual(NOTIFICATIONS[0]["type"], "REPORT_REPLY")
        self.assertEqual(NOTIFICATIONS[0]["target_url"], reverse("moderation:my-report-detail", args=[report.pk]))
        svc.reply_to_report(actor=self.handler, report_id=report.pk, body="Bổ sung: hồ sơ đã được lưu lại.")
        self.assertEqual(ReportReply.objects.count(), 2)

    def test_reply_rules(self):
        open_report = self.report_on_opportunity()
        with self.assertRaises(AdminActionError):
            svc.reply_to_report(actor=self.handler, report_id=open_report.pk, body="Phản hồi quá sớm cho báo cáo")
        report = self.resolved()
        with self.assertRaises(AdminActionError):
            svc.reply_to_report(actor=self.handler, report_id=report.pk, body="ngắn")
        with self.assertRaises(AdminActionError) as ctx:
            svc.reply_to_report(actor=self.make_admin("k@example.com", codes=["moderation.verify_company"]),
                                report_id=report.pk, body="Không đủ quyền để phản hồi")
        self.assertEqual(ctx.exception.code, "forbidden")
        self.assertFalse(ReportReply.objects.exists())

    def test_replies_are_append_only(self):
        report = self.resolved()
        reply = svc.reply_to_report(actor=self.handler, report_id=report.pk, body="Phản hồi chính thức của quản trị.")
        with self.assertRaises(AppendOnlyError):
            reply.body = "sửa"
            reply.save()
        with self.assertRaises(AppendOnlyError):
            reply.delete()
        with self.assertRaises(AppendOnlyError):
            ReportReply.objects.update(body="x")


class AdminReportViewTests(ReportFlowBase):
    def setUp(self):
        super().setUp()
        self.login_as(self.handler)
        self.report = self.report_on_opportunity()

    def test_access_control(self):
        urls = [reverse("moderation:report-list"), reverse("moderation:report-detail", args=[self.report.pk])]
        self.client.logout()
        for url in urls:
            self.assertIn(reverse("accounts:admin-login"), self.client.get(url).url)
        self.login_as(self.student)
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 403)
        self.login_as(self.make_admin("k@example.com", codes=[MODERATE]))
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 403)

    def test_list_filters_and_code_search(self):
        company_report = self.report_on_company()
        url = reverse("moderation:report-list")
        self.assertContains(self.client.get(url), self.report.code)
        self.assertContains(self.client.get(url, {"q": company_report.code}), company_report.code)
        self.assertNotContains(self.client.get(url, {"q": company_report.code}), self.report.code)
        self.assertNotContains(self.client.get(url, {"kind": "user"}), self.report.code)
        self.assertContains(self.client.get(url, {"kind": "opportunity"}), self.report.code)
        self.assertContains(self.client.get(url, {"status": "RESOLVED"}), "Không có báo cáo nào")

    def test_queue_separates_both_terminal_decisions_and_redirects(self):
        url = reverse("moderation:report-list")
        rejected = self.report_on_company()
        active = self.report_on_opportunity(reporter=self.make_student(email="sv-khac@example.com")[0])
        self.in_review(active)
        for report, decision in ((self.report, "RESOLVED"), (rejected, "REJECTED")):
            detail = reverse("moderation:report-detail", args=[report.pk])
            self.assertContains(self.client.get(url), report.code)
            self.client.post(reverse("moderation:report-take", args=[report.pk]))
            response = self.client.post(reverse("moderation:report-resolve", args=[report.pk]),
                                        {"decision": decision, "resolution": RESOLUTION, "action": "NONE"})
            self.assertRedirects(response, url + "?tab=processed")
            self.assertEqual(self.reload(report).status, decision)
            self.assertIsNotNone(self.reload(report).resolved_at)
            self.assertNotContains(self.client.get(url), report.code)
            page = self.client.get(url, {"tab": "processed"})
            self.assertContains(page, report.code)
            self.assertContains(page, "Xem chi tiết")
            self.assertNotContains(page, "Xử lý →")
            self.assertContains(self.client.get(detail), url + "?tab=processed")
            self.assertContains(self.client.get(url, {"status": decision}), report.code)
        self.assertContains(self.client.get(url), active.code)
        self.assertNotContains(self.client.get(url, {"tab": "processed"}), active.code)
        self.assertNotContains(self.client.get(url, {"tab": "processed", "status": "REJECTED"}), self.report.code)
        self.assertNotContains(self.client.get(url, {"tab": "processed", "status": "RESOLVED"}), rejected.code)
        self.assertNotContains(self.client.get(url, {"tab": "pending", "status": "REJECTED"}), rejected.code)
        self.assertContains(self.client.get(url, {"tab": "processed", "status": "OPEN"}), rejected.code)

    def test_processed_search_and_target_filters(self):
        rejected = self.in_review(self.report_on_company())
        svc.resolve_report(actor=self.handler, report_id=rejected.pk, decision="REJECTED", resolution=RESOLUTION)
        self.in_review(self.report)
        svc.resolve_report(actor=self.handler, report_id=self.report.pk, decision="RESOLVED", resolution=RESOLUTION)
        url = reverse("moderation:report-list")
        page = self.client.get(url, {"tab": "processed", "q": rejected.code, "kind": "user"})
        self.assertContains(page, rejected.code)
        self.assertNotContains(page, self.report.code)
        self.assertContains(page, 'name="tab" value="processed"')
        self.assertContains(page, "Thời điểm xử lý")

    def test_pagination_preserves_processed_tab_and_encoded_filters(self):
        from django.utils import timezone
        from urllib.parse import parse_qs
        Report.objects.bulk_create([
            Report(reporter=self.student, target_user=self.company_user, title="A & B", reason=DESC,
                   status="REJECTED", assigned_to=self.handler, resolved_at=timezone.now())
            for _ in range(21)
        ])
        url = reverse("moderation:report-list")
        first = self.client.get(url, {"tab": "processed", "q": "A & B", "kind": "user"})
        self.assertEqual(first.context["paginator"].count, 21)
        query = first.context["querystring"]
        self.assertEqual(parse_qs(query)["q"], ["A & B"])
        self.assertEqual(parse_qs(query)["tab"], ["processed"])
        second = self.client.get(url + "?" + query + "&page=2")
        self.assertEqual(second.context["page_obj"].number, 2)
        self.assertEqual(len(second.context["items"]), 1)
        self.assertEqual(second.context["items"][0].status, "REJECTED")

    def test_full_flow_through_the_ui(self):
        detail = reverse("moderation:report-detail", args=[self.report.pk])
        self.assertContains(self.client.get(detail), "Tiếp nhận xử lý")
        self.assertRedirects(self.client.post(reverse("moderation:report-take", args=[self.report.pk])), detail)
        page = self.client.get(detail)
        self.assertContains(page, "Kết luận")
        self.assertNotContains(page, "Tiếp nhận xử lý")
        resp = self.client.post(reverse("moderation:report-resolve", args=[self.report.pk]),
                                {"decision": "RESOLVED", "resolution": "ngắn"}, follow=True)
        self.assertContains(resp, "ít nhất 10 ký tự")
        self.client.post(reverse("moderation:report-resolve", args=[self.report.pk]),
                         {"decision": "RESOLVED", "resolution": RESOLUTION, "action": "REMOVE_OPPORTUNITY",
                          "reply": "Tin đã bị gỡ, cảm ơn bạn đã báo cáo."})
        self.assertEqual((self.reload(self.report).status, self.reload(self.opp).status), ("RESOLVED", "REMOVED"))
        page = self.client.get(detail)
        self.assertContains(page, "Tin đã bị gỡ, cảm ơn bạn")
        self.client.post(reverse("moderation:report-reply", args=[self.report.pk]), {"body": "Phản hồi bổ sung từ quản trị."})
        self.assertEqual(ReportReply.objects.count(), 2)

    def test_other_handler_cannot_see_resolve_form(self):
        self.client.post(reverse("moderation:report-take", args=[self.report.pk]))
        self.login_as(self.make_admin("khac@example.com", codes=[HANDLE]))
        page = self.client.get(reverse("moderation:report-detail", args=[self.report.pk]))
        self.assertContains(page, "đang do xl@example.com xử lý")
        resp = self.client.post(reverse("moderation:report-resolve", args=[self.report.pk]),
                                {"decision": "RESOLVED", "resolution": RESOLUTION}, follow=True)
        self.assertContains(resp, "Chỉ người đang xử lý")
        self.assertEqual(self.reload(self.report).status, "IN_REVIEW")

    def test_get_not_allowed_and_missing_report(self):
        for name in ("report-take", "report-resolve", "report-reply"):
            self.assertEqual(self.client.get(reverse(f"moderation:{name}", args=[self.report.pk])).status_code, 405)
        self.assertEqual(self.client.post(reverse("moderation:report-take", args=[999999])).status_code, 404)

    def test_evidence_download(self):
        with_file = services.submit_report(reporter=self.student, reason_type="scam", description=DESC,
                                           target_user=self.company_user, evidence=pdf())
        resp = self.client.get(reverse("moderation:report-evidence", args=[with_file.pk]))
        self.assertEqual((resp.status_code, resp["Content-Type"], resp["X-Content-Type-Options"]), (200, "application/pdf", "nosniff"))
        b"".join(resp.streaming_content)
        self.assertTrue(AuditLog.objects.filter(action="report_evidence_viewed", actor=self.handler).exists())
        self.assertEqual(self.client.get(reverse("moderation:report-evidence", args=[self.report.pk])).status_code, 404)
        self.login_as(self.student)
        self.assertEqual(self.client.get(reverse("moderation:report-evidence", args=[with_file.pk])).status_code, 403)


class ReporterViewsAndEmployerReportTests(ReportFlowBase):
    """MD077/MD080: người gửi chỉ thấy báo cáo của mình; MD087: thấy phản hồi nhưng không thấy ghi chú nội bộ."""

    def test_reporter_sees_only_own_reports_replies_but_not_internal_notes(self):
        mine = self.report_on_company()
        other, _p = self.make_student("sv2@example.com", "B")
        theirs = self.report_on_company(reporter=other)
        mine = self.in_review(mine)
        svc.resolve_report(actor=self.handler, report_id=mine.pk, decision="RESOLVED", resolution="GHI CHÚ NỘI BỘ KHÔNG ĐƯỢC LỘ RA",
                           reply="Chúng tôi đã xử lý báo cáo của bạn.")
        self.login_as(self.student)
        listing = self.client.get(reverse("moderation:my-reports"))
        self.assertContains(listing, mine.code)
        self.assertNotContains(listing, theirs.code)
        detail = self.client.get(reverse("moderation:my-report-detail", args=[mine.pk]))
        self.assertContains(detail, "Chúng tôi đã xử lý báo cáo của bạn.")
        self.assertContains(detail, "Đã xử lý")
        self.assertNotContains(detail, "GHI CHÚ NỘI BỘ")
        self.assertEqual(self.client.get(reverse("moderation:my-report-detail", args=[theirs.pk])).status_code, 404)

    def test_roles_and_anonymous(self):
        report = self.report_on_company()
        self.client.logout()
        self.assertIn(reverse("accounts:login"), self.client.get(reverse("moderation:my-reports")).url)
        self.login_as(self.handler)
        self.assertEqual(self.client.get(reverse("moderation:my-reports")).status_code, 403)
        self.assertEqual(self.client.get(reverse("moderation:my-report-detail", args=[report.pk])).status_code, 403)

    def test_employer_reports_a_student_md080(self):
        self.login_as(self.company_user)
        url = reverse("moderation:report-user", args=[self.student.pk])
        self.assertContains(self.client.get(url), "Nguyễn Minh")
        resp = self.client.post(url, {"reason_type": "harassment", "description": "Sinh viên có thái độ không phù hợp khi phỏng vấn."})
        report = Report.objects.get()
        self.assertEqual((report.reporter, report.target_user), (self.company_user, self.student))
        self.assertRedirects(resp, reverse("moderation:report-done", args=[report.pk]))
        self.assertContains(self.client.get(reverse("moderation:my-reports")), report.code)

    def test_employer_cannot_report_employers_or_opportunities(self):
        self.login_as(self.company_user)
        other_company = self.make_ready_opportunity().company.user
        self.assertEqual(self.client.get(reverse("moderation:report-user", args=[other_company.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("moderation:report-opportunity", args=[self.opp.pk])).status_code, 403)
        with self.assertRaises(AdminActionError) as ctx:
            services.submit_report(reporter=self.company_user, reason_type="scam", description=DESC, target_opportunity=self.opp)
        self.assertEqual(ctx.exception.code, "forbidden")

    def test_unpublished_opportunities_cannot_be_reported(self):
        draft = self.make_ready_opportunity(status="PENDING")
        self.login_as(self.student)
        self.assertEqual(self.client.get(reverse("moderation:report-opportunity", args=[draft.pk])).status_code, 404)
        with self.assertRaises(AdminActionError):
            services.submit_report(reporter=self.student, reason_type="scam", description=DESC, target_opportunity=draft)

    def test_queue_counts_track_open_reports(self):
        from apps.moderation import opportunity_services
        self.report_on_company()
        self.assertEqual(opportunity_services.queue_counts()["reports_open"], 1)
