from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.applications.models import ApplicationHistory
from apps.applications.test_helpers import create_shared_test_data
from apps.interviews.models import Interview
from apps.interviews.services import update_interview_status
from apps.messaging.models import Message
from apps.notifications.models import Notification
from apps.progress.services import create_progress
from .models import CompanyStaffGrant


class WorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        data = create_shared_test_data()
        cls.app = data["application1"]
        cls.company = data["company1"]
        cls.other = data["company2"]
        cls.home = reverse("companies:staff-home")
        for role in ["INTAKE", "RECRUITER", "INTERVIEWER", "MENTOR"]:
            user = User.objects.create_user(email=f"{role}@example.org", role="EMPLOYER", status="ACTIVE")
            setattr(cls, role, CompanyStaffGrant.objects.create(company=cls.company, user=user, active=True, role=role))

    def act(self, grant, action, status=302, **fields):
        self.client.force_login(grant.user)
        response = self.client.post(self.home, dict(application=self.app.pk, company=self.company.pk,
                                                    role=grant.role, action=action, **fields))
        self.assertEqual(response.status_code, status)
        self.app.refresh_from_db()

    def test_workflow(self):
        self.client.force_login(self.INTAKE.user)
        self.assertContains(self.client.get(self.home), "Duyệt và chuyển")
        self.assertNotContains(self.client.get(self.home), "Quản lý nhân viên")
        self.assertContains(self.client.get("/"), "Công việc của tôi")
        chat = reverse("messaging:conversation", args=[self.app.pk])
        self.assertEqual(self.client.post(chat, {"body": "Chào bạn"}).status_code, 302)
        self.assertTrue(Message.objects.filter(sender=self.INTAKE.user, recipient=self.app.student.user).exists())
        self.act(self.INTAKE, "forward", target=self.RECRUITER.pk)
        self.assertEqual(self.app.status, "REVIEWING")
        self.assertEqual(self.client.get(chat).status_code, 200)
        self.assertTrue(Notification.objects.filter(recipient=self.RECRUITER.user).exists())
        self.client.force_login(self.RECRUITER.user)
        self.assertContains(self.client.get(self.home), "Gửi lịch")
        self.act(self.RECRUITER, "schedule", target=self.INTERVIEWER.pk, mode="OFFLINE",
                 starts_at=(timezone.localtime()+timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
                 location_or_link="Phòng A")
        meeting = Interview.objects.get(application=self.app)
        self.assertEqual(meeting.interviewer, self.INTERVIEWER)
        self.act(self.INTERVIEWER, "hire", status=403, target=self.MENTOR.pk)
        update_interview_status(actor=self.app.student.user, application_id=self.app.pk,
                                interview_id=meeting.pk, new_status="CONFIRMED")
        self.assertGreater(meeting.starts_at, timezone.now())
        self.assertContains(self.client.get(self.home), "Nhận sinh viên")
        self.assertContains(self.client.get(self.home), 'value="hire"')
        self.assertContains(self.client.get(self.home), 'value="reject"')
        self.act(self.INTERVIEWER, "hire")
        self.assertEqual(self.app.status, "INTERVIEW")
        self.act(self.INTERVIEWER, "reject")
        self.assertEqual(self.app.status, "INTERVIEW")
        self.act(self.INTERVIEWER, "hire", target=self.MENTOR.pk)
        self.assertEqual(self.app.status, "ACCEPTED")
        self.assertEqual(self.app.mentor, self.MENTOR)
        self.assertTrue(ApplicationHistory.objects.filter(application=self.app, actor=self.INTERVIEWER.user,
                                                          to_status="ACCEPTED").exists())
        meeting.refresh_from_db()
        self.assertEqual(meeting.status, "CANCELLED")
        self.act(self.MENTOR, "start")
        progress = create_progress(actor=self.app.student.user, application_id=self.app.pk,
                                   content="Đã hoàn thành", progress_percent=100)
        self.assertContains(self.client.get(self.home), "Đã hoàn thành")
        self.act(self.MENTOR, "evaluate", progress=progress.pk, comment="Tốt", score=90)
        self.assertTrue(self.app.evaluation_set.filter(reviewer=self.MENTOR.user).exists())
        self.act(self.MENTOR, "complete", comment="Đạt", confirm="on", score=95)
        self.assertEqual(self.app.status, "COMPLETED")

    def test_cross_company_and_revocation(self):
        foreign = CompanyStaffGrant.objects.create(company=self.other, user=self.RECRUITER.user,
                                                   active=True, role="RECRUITER")
        self.act(self.INTAKE, "forward", target=foreign.pk, status=404)
        self.assertEqual(self.app.status, "SUBMITTED")
        self.assertFalse(ApplicationHistory.objects.filter(application=self.app, to_status="REVIEWING").exists())
        self.INTAKE.active = False
        self.INTAKE.save()
        self.act(self.INTAKE, "reject", status=404)
        self.assertNotContains(self.client.get(self.home), self.app.student.full_name)

    def test_wrong_assignee(self):
        self.act(self.INTAKE, "forward", target=self.RECRUITER.pk)
        second = CompanyStaffGrant.objects.create(company=self.company, user=self.MENTOR.user,
                                                  active=True, role="RECRUITER")
        self.act(second, "reject", status=404)
        self.assertNotContains(self.client.get(self.home+"?role=RECRUITER"), self.app.student.full_name)
        self.act(self.RECRUITER, "reject", reason="Chưa phù hợp")
        self.assertEqual(self.app.status, "REJECTED")

    def test_mentor_isolation(self):
        self.app.status = "ACCEPTED"
        self.app.mentor = self.MENTOR
        self.app.save()
        other = CompanyStaffGrant.objects.create(company=self.company, user=self.RECRUITER.user,
                                                 active=True, role="MENTOR")
        self.act(other, "start", status=404)
        self.assertEqual(self.app.status, "ACCEPTED")
        self.act(self.MENTOR, "start")
        self.assertEqual(self.app.status, "IN_PROGRESS")

    def test_intake_reject(self):
        self.act(self.INTAKE, "reject", reason="Chưa đủ thông tin")
        self.assertEqual(self.app.status, "REJECTED")
        self.assertTrue(Notification.objects.filter(recipient=self.app.student.user,
                                                     body__contains="Chưa đủ thông tin").exists())

    def test_interview_reassignment(self):
        self.act(self.INTAKE, "forward", target=self.RECRUITER.pk)
        self.act(self.RECRUITER, "schedule", target=self.INTERVIEWER.pk, mode="OFFLINE",
                 starts_at=(timezone.localtime()+timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
                 location_or_link="Phòng B")
        meeting = Interview.objects.get(application=self.app)
        second = CompanyStaffGrant.objects.create(company=self.company, user=self.MENTOR.user,
                                                  active=True, role="INTERVIEWER")
        self.act(self.RECRUITER, "assign", meeting=meeting.pk, target=second.pk)
        self.act(self.INTERVIEWER, "hire", status=404)
        self.assertNotContains(self.client.get(self.home), self.app.student.full_name)
        self.act(self.RECRUITER, "cancel", meeting=meeting.pk)
        meeting.refresh_from_db()
        self.assertEqual(meeting.status, "CANCELLED")

    def test_bad_grant(self):
        self.client.force_login(self.company.user)
        self.assertContains(self.client.get(self.home), "Duyệt và chuyển")
        for value in ("abc", "", "9"*30):
            self.assertEqual(self.client.post(reverse("companies:staff-manage"),
                                              {"action": "revoke", "grant": value}).status_code, 404)

    def test_chat_is_exclusive_to_intake(self):
        chat = reverse("messaging:conversation", args=[self.app.pk])
        self.client.force_login(self.app.student.user)
        self.assertEqual(self.client.post(chat, {"body": "Xin chào"}).status_code, 302)
        self.assertTrue(Message.objects.filter(application=self.app, recipient=self.INTAKE.user).exists())
        self.assertFalse(Notification.objects.filter(recipient=self.company.user, type="MESSAGE").exists())
        for user in (self.company.user, self.RECRUITER.user, self.INTERVIEWER.user, self.MENTOR.user):
            self.client.force_login(user)
            self.assertEqual(self.client.get(chat).status_code, 404)
            self.assertEqual(self.client.post(chat, {"body": "Không được"}).status_code, 404)
        self.INTAKE.active = False
        self.INTAKE.save()
        self.client.force_login(self.app.student.user)
        self.assertEqual(self.client.post(chat, {"body": "Không có người nhận"}).status_code, 200)
        self.assertEqual(Message.objects.filter(application=self.app).count(), 1)

    def test_public_registration_links(self):
        response = self.client.get("/")
        self.assertContains(response, reverse("accounts:register-student"))
        self.assertContains(response, reverse("accounts:register-employer"))

    def test_inbox_navigation_and_two_way_messages(self):
        inbox = reverse("messaging:inbox")
        chat = reverse("messaging:conversation", args=[self.app.pk])
        profile = reverse("companies:candidate-profile", args=[self.app.pk])
        self.client.force_login(self.INTAKE.user)
        self.assertContains(self.client.get(self.home), f'href="{inbox}"')
        self.assertContains(self.client.get(profile), f'href="{chat}"')
        self.assertContains(self.client.get(inbox), f'href="{chat}"')
        self.assertRedirects(self.client.post(chat, {"body": "Xin bổ sung CV"}), chat)
        self.client.force_login(self.app.student.user)
        page = self.client.get(inbox)
        self.assertContains(page, self.company.name)
        self.assertEqual(page.context["page"][0].unread_messages, 1)
        self.assertContains(self.client.get(chat), "Xin bổ sung CV")
        self.assertRedirects(self.client.post(chat, {"body": "Em đã bổ sung"}), chat)
        self.client.force_login(self.INTAKE.user)
        page = self.client.get(inbox)
        self.assertEqual(page.context["page"][0].unread_messages, 1)
        self.assertContains(self.client.get(chat), "Em đã bổ sung")
        self.act(self.INTAKE, "forward", target=self.RECRUITER.pk)
        self.assertContains(self.client.get(inbox), f'href="{chat}"')
        self.assertContains(self.client.get(chat), "Em đã bổ sung")

    def test_inbox_isolated_and_reply_to_actual_intake(self):
        from apps.applications.test_helpers import create_test_application, create_test_opportunity
        inbox = reverse("messaging:inbox")
        chat = reverse("messaging:conversation", args=[self.app.pk])
        foreign_app = create_test_application(self.app.student, create_test_opportunity(self.other, index=9))
        foreign_chat = reverse("messaging:conversation", args=[foreign_app.pk])
        second_user = User.objects.create_user(email="second-intake@example.org", role="EMPLOYER", status="ACTIVE")
        second = CompanyStaffGrant.objects.create(company=self.company, user=second_user, role="INTAKE", active=True)
        self.client.force_login(second.user)
        self.assertNotContains(self.client.get(inbox), f'href="{foreign_chat}"')
        self.assertEqual(self.client.get(foreign_chat).status_code, 404)
        self.assertRedirects(self.client.post(chat, {"body": "Tôi đang tiếp nhận"}), chat)
        self.client.force_login(self.app.student.user)
        self.assertRedirects(self.client.post(chat, {"body": "Em trả lời"}), chat)
        self.assertTrue(Message.objects.filter(recipient=second.user, body="Em trả lời").exists())
        self.assertTrue(Notification.objects.filter(recipient=second.user, type="MESSAGE").exists())
        second.active = False
        second.save(update_fields=["active"])
        self.client.post(chat, {"body": "Nhân viên thay thế"})
        self.assertTrue(Message.objects.filter(recipient=self.INTAKE.user, body="Nhân viên thay thế").exists())
        for user in (second.user, self.company.user, self.RECRUITER.user, self.INTERVIEWER.user, self.MENTOR.user):
            self.client.force_login(user)
            self.assertEqual(self.client.get(inbox).status_code, 403)
            self.assertNotContains(self.client.get(self.home), f'href="{inbox}"')
