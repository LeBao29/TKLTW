from datetime import timedelta
from decimal import Decimal
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from config.test_settings import TEMPLATES
from apps.moderation.tests.helpers import ModerationTestCase
from .models import Opportunity
from .composer import duration
from apps.moderation.opportunity_services import public_queryset


@override_settings(ROOT_URLCONF="config.schema_test_urls", TEMPLATES=TEMPLATES)
class ComposerTests(ModerationTestCase):
    def setUp(self):
        super().setUp()
        self.job = self.make_ready_opportunity(status="DRAFT")
        self.client.force_login(self.job.company.user)
        self.first = timezone.localdate() + timedelta(days=7)
        self.last = self.first + timedelta(days=13)

    def payload(self, **extra):
        data = {"title":"Tin tích hợp","position":self.job.position_id,"description":"Mô tả","location":"Đà Nẵng","mode":"HYBRID","slots":2,
                "start_date":self.first,"end_date":self.last,"deadline":self.first,
                "hours_per_week":"168","skills-TOTAL_FORMS":1,"skills-INITIAL_FORMS":0,
                "skills-0-skill":self.job.opportunityrequirement_set.first().skill_id,"skills-0-min_level":2,"skills-0-required":"on",
                "shifts-TOTAL_FORMS":2,"shifts-INITIAL_FORMS":0,
                "shifts-0-weekday":self.first.weekday(),"shifts-0-start_time":"08:00","shifts-0-end_time":"10:15","shifts-0-mandatory":"on",
                "shifts-1-weekday":self.first.weekday(),"shifts-1-start_time":"10:00","shifts-1-end_time":"11:30","action":"publish"}
        data.update(extra)
        return data

    def test_one_form_direct_publication_and_exact_total(self):
        response = self.client.post(reverse("opportunities:create"),self.payload())
        self.assertEqual(response.status_code,302)
        job=Opportunity.objects.get(title="Tin tích hợp")
        self.assertEqual(job.status,"PUBLISHED")
        self.assertEqual(job.hours_per_week,Decimal("3.50"))
        self.assertEqual(job.opportunityrequirement_set.count(),1)
        self.assertEqual(job.workschedule_set.count(),2)
        self.assertEqual(duration(list(job.workschedule_set.values("weekday","start_time","end_time")),job.start_date,job.end_date),(210,420))
        self.assertTrue(public_queryset().filter(pk=job.pk).exists())

    def test_fractional_hour_and_tampered_hours(self):
        response=self.client.post(reverse("opportunities:create"),self.payload(**{"shifts-0-end_time":"08:31","shifts-1-DELETE":"on"}))
        self.assertEqual(response.status_code,302)
        job=Opportunity.objects.get(title="Tin tích hợp")
        self.assertEqual(job.hours_per_week,Decimal("0.52"))

    def test_invalid_row_is_atomic(self):
        response=self.client.post(reverse("opportunities:create"),self.payload(**{"shifts-1-end_time":"09:00"}))
        self.assertEqual(response.status_code,200)
        self.assertFalse(Opportunity.objects.filter(title="Tin tích hợp").exists())

    def test_unverified_does_not_publish_or_save_partial_rows(self):
        self.job.company.status="PENDING"
        self.job.company.save(update_fields=["status"])
        response=self.client.post(reverse("opportunities:create"),self.payload())
        self.assertEqual(response.status_code,200)
        self.assertFalse(Opportunity.objects.filter(title="Tin tích hợp").exists())

    def test_existing_pending_can_be_published_by_owner(self):
        self.job.status="PENDING"
        self.job.save(update_fields=["status"])
        self.client.post(reverse("opportunities:action",args=[self.job.pk]),{"action":"submit"})
        self.job.refresh_from_db()
        self.assertEqual(self.job.status,"PUBLISHED")


    def test_schedule_is_integrated_without_standalone_navigation(self):
        schedule_url = reverse("schedules:employer")
        for destination in (
            reverse("opportunities:list"),
            reverse("opportunities:create"),
            reverse("opportunities:edit", args=[self.job.pk]),
            reverse("opportunities:detail", args=[self.job.pk]),
        ):
            with self.subTest(destination=destination):
                response = self.client.get(destination)
                self.assertNotContains(response, f'href="{schedule_url}')
                self.assertContains(response, reverse("interviews:employer-calendar"))
        for destination in (reverse("opportunities:create"), reverse("opportunities:edit", args=[self.job.pk])):
            response = self.client.get(destination)
            self.assertContains(response, 'data-formset="shifts"')
            self.assertContains(response, 'name="shifts-TOTAL_FORMS"')
            self.assertContains(response, 'id="weekly-hours"')
        # Existing bookmarks remain compatible; no data is deleted.
        self.assertEqual(self.client.get(schedule_url, {"job": self.job.pk}).status_code, 200)

    def test_single_digit_hour_and_deleted_invalid_row_publish_to_student(self):
        page = self.client.get(reverse("opportunities:create"))
        self.assertContains(page, 'id="opportunity-composer" novalidate')
        self.assertNotContains(page, 'id="composer-errors"')
        response = self.client.post(reverse("opportunities:create"), self.payload(**{
            "shifts-0-start_time": "8:00",
            "shifts-1-start_time": "invalid",
            "shifts-1-end_time": "invalid",
            "shifts-1-DELETE": "on",
        }))
        job = Opportunity.objects.get(title="Tin tích hợp")
        self.assertRedirects(response, reverse("opportunities:detail", args=[job.pk]))
        self.assertEqual(job.status, "PUBLISHED")
        self.assertEqual(job.hours_per_week, Decimal("2.25"))
        self.assertEqual(job.workschedule_set.count(), 1)
        user, _ = self.make_student("composer-visible-student@example.com")
        self.client.force_login(user)
        self.assertContains(self.client.get(reverse("search:opportunity_search"), {"q": job.title}), job.title)

    def test_invalid_submission_returns_visible_error_summary(self):
        for extra, expected in [
            ({"title": ""}, "Tiêu đề"),
            ({"shifts-0-start_time": "25:00"}, "Giờ không hợp lệ"),
            ({"skills-0-min_level": 9}, "Kỹ năng – dòng 1"),
            ({"description": ""}, "Thiếu mô tả"),
        ]:
            with self.subTest(extra=extra):
                response = self.client.post(reverse("opportunities:create"), self.payload(**extra))
                self.assertContains(response, 'id="composer-errors"')
                self.assertContains(response, "Tin chưa được đăng.")
                self.assertContains(response, expected)
                self.assertFalse(Opportunity.objects.filter(title="Tin tích hợp").exists())

    def test_blank_extra_rows_do_not_block_publication(self):
        response = self.client.post(reverse("opportunities:create"), self.payload(**{
            "skills-TOTAL_FORMS": 2, "skills-1-skill": "", "skills-1-min_level": 1, "skills-1-required": "on",
            "shifts-TOTAL_FORMS": 3, "shifts-2-weekday": "", "shifts-2-start_time": "",
            "shifts-2-end_time": "", "shifts-2-mandatory": "on",
        }))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(public_queryset().filter(title="Tin tích hợp").exists())

    def picker_payload(self, **changes):
        data = self.payload()
        for k in list(data):
            if k.endswith(("-start_time", "-end_time")):
                hour, minute = data.pop(k).split(":")
                data[k+"_0"], data[k+"_1"] = hour, minute
        data.update(changes)
        return data

    def test_clock_picker_renders_and_publishes(self):
        page = self.client.get(reverse("opportunities:create"))
        self.assertContains(page, 'name="shifts-0-start_time_0"')
        self.assertContains(page, 'name="shifts-0-start_time_1"')
        self.assertContains(page, 'name="shifts-0-end_time_0"')
        self.assertContains(page, 'class="fw-bold">:</span>')
        response = self.client.post(reverse("opportunities:create"), self.picker_payload())
        job = Opportunity.objects.get(title="Tin tích hợp")
        self.assertRedirects(response, reverse("opportunities:detail", args=[job.pk]))
        self.assertEqual(job.hours_per_week, Decimal("3.50"))

    def test_picker_partial_invalid_and_midnight(self):
        for fields in (
            {"shifts-0-start_time_1": ""},
            {"shifts-0-start_time_0": "24", "shifts-0-start_time_1": "00"},
            {"shifts-0-end_time_0": "24", "shifts-0-end_time_1": "01"},
        ):
            response = self.client.post(reverse("opportunities:create"), self.picker_payload(**fields))
            self.assertContains(response, "Tin chưa được đăng.")
            self.assertFalse(Opportunity.objects.filter(title="Tin tích hợp").exists())
        response = self.client.post(reverse("opportunities:create"), self.picker_payload(**{
            "shifts-0-start_time_0": "23", "shifts-0-start_time_1": "30",
            "shifts-0-end_time_0": "24", "shifts-0-end_time_1": "00",
            "shifts-1-DELETE": "on",
            "shifts-TOTAL_FORMS": 3, "shifts-2-weekday": "",
            "shifts-2-start_time_0": "", "shifts-2-start_time_1": "", "shifts-2-end_time_0": "",
            "shifts-2-end_time_1": "", "shifts-2-mandatory": "on",
        }))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Opportunity.objects.get(title="Tin tích hợp").hours_per_week, Decimal("0.50"))
