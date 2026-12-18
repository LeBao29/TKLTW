from datetime import date
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from apps.students.models import StudentProfile
from apps.companies.models import CompanyProfile
from apps.catalogs.models import Position
from apps.opportunities.models import Opportunity
from .models import StudentSchedule, Availability, StudentWorkPreference, WorkSchedule


class ScheduleTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(email='schedule@example.com', role='STUDENT')
        self.student = StudentProfile.objects.create(user=user, full_name='Student')
        employer = get_user_model().objects.create_user(email='schedule-company@example.com', role='EMPLOYER')
        company = CompanyProfile.objects.create(user=employer, name='Company', tax_code='1234567890', field='IT', address='Da Nang', contact_name='Contact', contact_email=employer.email)
        self.opp = Opportunity.objects.create(company=company, position=Position.objects.create(name='Dev', field='IT'), title='Intern')
        self.interval = dict(weekday=0, start_time=1380, end_time=1440, valid_from=date(2030,1,1), valid_to=date(2030,2,1))

    def test_midnight_boundary(self):
        obj = StudentSchedule(student=self.student, **self.interval)
        obj.full_clean()
        obj.save()

    def test_invalid_intervals(self):
        for changes in ({'weekday':7}, {'start_time':1440}, {'end_time':1441}, {'end_time':1380}, {'valid_to':date(2029,1,1)}):
            with self.subTest(changes=changes):
                values = self.interval | changes
                with self.assertRaises(ValidationError):
                    StudentSchedule(student=self.student, **values).full_clean()
                with self.assertRaises(IntegrityError), transaction.atomic():
                    StudentSchedule.objects.create(student=self.student, **values)

    def test_duplicate_schedule(self):
        StudentSchedule.objects.create(student=self.student, **self.interval)
        with self.assertRaises(IntegrityError), transaction.atomic():
            StudentSchedule.objects.create(student=self.student, **self.interval)

    def test_availability(self):
        for kind in ('BUSY', 'FREE'):
            Availability.objects.create(student=self.student, kind=kind, **self.interval)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Availability.objects.create(student=self.student, kind='FREE', **self.interval)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Availability.objects.create(student=self.student, kind='BAD', **self.interval)

    def test_work_preference(self):
        values = dict(student=self.student, max_hours_per_week=168, available_from=date(2030,1,1), available_to=date(2030,2,1))
        obj = StudentWorkPreference.objects.create(**values)
        with self.assertRaises(IntegrityError), transaction.atomic():
            StudentWorkPreference.objects.create(**values)
        for changes in ({'max_hours_per_week':0}, {'max_hours_per_week':169}, {'available_to':date(2029,1,1)}):
            with self.assertRaises(IntegrityError), transaction.atomic():
                StudentWorkPreference.objects.filter(pk=obj.pk).update(**changes)

    def test_work_schedule(self):
        obj = WorkSchedule.objects.create(opportunity=self.opp, **self.interval)
        self.assertTrue(obj.mandatory)
        with self.assertRaises(IntegrityError), transaction.atomic():
            WorkSchedule.objects.create(opportunity=self.opp, mandatory=False, **self.interval)
        self.opp.delete()
        self.assertFalse(WorkSchedule.objects.filter(pk=obj.pk).exists())


    def test_weekly_policy(self):
        from .forms import StudyForm,AvailabilityForm,ShiftForm
        from .weekly import normalize_subject
        from apps.matching.services import student_snapshot
        self.assertNotIn("valid_from",StudyForm().fields)
        self.assertNotIn("valid_to",AvailabilityForm().fields)
        self.assertEqual(set(ShiftForm().fields), {"weekday", "start_time", "end_time", "mandatory"})
        self.assertEqual(normalize_subject("21321922 - 24-0104\nTư tưởng Hồ Chí Minh\nPhòng: A5-404C"),"Tư tưởng Hồ Chí Minh")
        self.assertEqual(normalize_subject("Toán 1"),"Toán 1")
        StudentSchedule.objects.create(student=self.student,subject="Toán 1",**self.interval)
        rows=student_snapshot(self.student)[1]
        self.assertEqual(rows[0]["valid_from"],"0001-01-01")
        self.assertEqual(rows[0]["valid_to"],"9999-12-31")

    def test_employer_shift_uses_job_dates_and_rejects_duplicates(self):
        from .forms import ShiftForm
        data = dict(weekday="5", start_time="08:00", end_time="16:00",
                    valid_from="2026-12-18", valid_to="2026-12-18")
        self.assertFalse(ShiftForm(data, job=self.opp).is_valid())
        self.opp.start_date = date(2026, 12, 18)
        self.opp.end_date = date(2026, 12, 18)
        self.assertFalse(ShiftForm(data, job=self.opp).is_valid())
        self.opp.end_date = date(2027, 1, 1)
        self.opp.save()
        form = ShiftForm(data, job=self.opp)
        self.assertTrue(form.is_valid(), form.errors)
        shift = form.save()
        self.assertEqual((shift.valid_from, shift.valid_to), (self.opp.start_date, self.opp.end_date))
        self.assertFalse(ShiftForm(data, job=self.opp).is_valid())
        self.assertTrue(ShiftForm(data, instance=shift, job=self.opp).is_valid())

    def test_weekly_import_four_columns(self):
        from io import BytesIO
        from openpyxl import Workbook
        from django.core.files.uploadedfile import SimpleUploadedFile
        from .weekly_importers import parse_weekly_upload
        wb=Workbook()
        wb.active.append(["subject","weekday","start_time","end_time","room"])
        wb.active.append(["Toán 1",0,"08:00","10:00","A5-404C"])
        buf=BytesIO(); wb.save(buf)
        rows,errors=parse_weekly_upload(SimpleUploadedFile("weekly.xlsx",buf.getvalue()))
        self.assertEqual(errors,[])
        self.assertEqual(rows[0]["subject"],"Toán 1")
        self.assertEqual(rows[0]["valid_to"],"9999-12-31")

    def test_weekly_calendar_crud(self):
        from django.urls import reverse
        user=self.student.user
        user.status="ACTIVE"; user.save(update_fields=["status"])
        self.client.force_login(user)
        url=reverse("schedules:student")
        data=dict(action="study",subject="Toán 1",weekday=0,start_time="08:00",end_time="10:00")
        self.assertRedirects(self.client.post(url,data),url+"?tab=study")
        obj=StudentSchedule.objects.get(student=self.student)
        self.assertEqual(obj.valid_to,date.max)
        self.assertContains(self.client.get(url,{"week":"2035-01-01"}),"Toán 1")
        self.assertNotContains(self.client.get(url),"Hiệu lực")
        self.assertRedirects(self.client.post(reverse("schedules:remove",args=["study",obj.pk])),url+"?tab=study")
        self.assertFalse(StudentSchedule.objects.filter(student=self.student).exists())


    def test_download_sample_round_trip(self):
        from django.urls import reverse
        from django.core.files.uploadedfile import SimpleUploadedFile
        from .weekly_importers import parse_weekly_upload
        url=reverse("schedules:sample")
        self.assertEqual(self.client.get(url).status_code,302)
        user=self.student.user
        user.status="ACTIVE"; user.save(update_fields=["status"])
        self.client.force_login(user)
        response=self.client.get(url)
        self.assertEqual(response.status_code,200)
        self.assertIn("InternDN_ThoiKhoaBieu_Mau.xlsx",response["Content-Disposition"])
        data=b"".join(response.streaming_content)
        response.close()
        rows,errors=parse_weekly_upload(SimpleUploadedFile("sample.xlsx",data))
        self.assertEqual(errors,[])
        self.assertEqual(len(rows),3)
        self.assertEqual(rows[0]["subject"],"Lập trình Web")
        self.assertEqual(rows[0]["start_time"],420)
        self.assertContains(self.client.get(reverse("schedules:student"),{"tab":"import"}),"Tải Excel mẫu")
        self.assertEqual(self.client.post(url).status_code,405)


    def test_only_busy_is_editable_and_legacy_free_is_ignored(self):
        from django.urls import reverse
        from apps.matching.services import student_snapshot
        from .forms import AvailabilityForm
        self.assertNotIn("kind", AvailabilityForm().fields)
        user = self.student.user
        user.status = "ACTIVE"
        user.save(update_fields=["status"])
        self.client.force_login(user)
        url = reverse("schedules:student")
        old = Availability.objects.create(student=self.student, kind="FREE", **self.interval)
        self.assertEqual(student_snapshot(self.student)[1], [])
        self.assertEqual(self.client.get(url, {"tab": "availability", "edit": old.pk}).status_code, 404)
        data = dict(action="availability", weekday=0, start_time="10:00", end_time="11:00")
        self.assertEqual(self.client.post(url, dict(data, kind="FREE")).status_code, 200)
        self.assertEqual(Availability.objects.filter(student=self.student).count(), 1)
        self.assertRedirects(self.client.post(url, data), url + "?tab=availability")
        self.assertEqual(student_snapshot(self.student)[1][0]["kind"], "BUSY")
        response = self.client.get(url)
        self.assertEqual(response.context["days"][0]["free_slots"], ["00:00–10:00", "11:00–24:00"])
        self.assertContains(response, "Cả ngày")
        self.assertTrue(Availability.objects.filter(pk=old.pk, kind="FREE").exists())

    def test_clear_optional_limits_keeps_study_and_busy_slots(self):
        from django.urls import reverse
        from apps.matching.services import student_snapshot
        user = self.student.user
        user.status = "ACTIVE"
        user.save(update_fields=["status"])
        self.client.force_login(user)
        study = StudentSchedule.objects.create(student=self.student, **self.interval)
        busy = Availability.objects.create(student=self.student, kind="BUSY", **self.interval)
        StudentWorkPreference.objects.create(student=self.student, max_hours_per_week=8,
                                             available_from=date(2030, 1, 1), available_to=date(2030, 1, 7))
        url = reverse("schedules:student")
        self.assertContains(self.client.get(url, {"tab": "availability"}), "Bỏ mục tiêu thời gian")
        self.assertRedirects(self.client.post(url, {"action": "clear_preference"}), url+"?tab=availability")
        self.assertIsNone(student_snapshot(self.student)[2])
        self.assertTrue(StudentSchedule.objects.filter(pk=study.pk).exists())
        self.assertTrue(Availability.objects.filter(pk=busy.pk).exists())

    def test_shift_form_saves_mandatory_and_flexible(self):
        from .forms import ShiftForm
        self.opp.start_date = date(2026, 12, 21)
        self.opp.end_date = date(2026, 12, 27)
        self.opp.save()
        data = dict(weekday="5", start_time="08:00", end_time="16:00")
        form = ShiftForm(data, job=self.opp)
        self.assertTrue(form.is_valid(), form.errors)
        shift = form.save()
        self.assertFalse(shift.mandatory)
        form = ShiftForm(dict(data, mandatory="on"), instance=shift, job=self.opp)
        self.assertTrue(form.is_valid(), form.errors)
        shift = form.save()
        self.assertTrue(shift.mandatory)
        self.assertFalse(ShiftForm(data, job=self.opp).is_valid())
