from django.test import SimpleTestCase
from apps.schedules.intervals import union, subtract, intersect, minutes
from apps.matching.scoring import skill_score,schedule_score,preference_score,combine

class Algorithms(SimpleTestCase):
    def test_intervals(self):
        self.assertEqual(union([(60,120),(120,180)]),[(60,180)])
        self.assertEqual(subtract([(0,180)],[(60,120)]),[(0,60),(120,180)])
        self.assertEqual(minutes(intersect([(60,180)],[(120,240)])),60)
    def test_matching_example(self):
        s=skill_score({"python":4,"sql":2},[("python",4,True),("sql",4,False)])
        self.assertAlmostEqual(combine(s,schedule_score([(1080,1200)]),80,True)["total_score"],84.6666666667)
    def test_incomplete(self):
        self.assertIsNone(combine(None,100,100,True)["total_score"])
    def test_preference(self):
        self.assertEqual(preference_score([{"position":1,"mode":"REMOTE"}],{"position":1,"mode":"REMOTE"}),100)
    def test_page(self):
        self.assertContains(self.client.get("/"),"Thời khóa biểu")

    def test_extra_pages(self):
        for url in ("/import/","/preference/","/opportunities/","/employer/"):
            self.assertEqual(self.client.get(url).status_code,200)
    def test_compare_blocked(self):
        from apps.schedules.comparison import compare
        from datetime import date
        d=dict(weekday=0,start_time=480,end_time=600,valid_from="2026-12-07",valid_to="2026-12-07")
        pref=dict(max_hours_per_week=10,available_from="2026-12-07",available_to="2026-12-07")
        result=compare([dict(d,kind="FREE"),dict(d,kind="BUSY",end_time=540)],[dict(d,mandatory=True)],pref,date(2026,12,7),date(2026,12,7))
        self.assertEqual(result["score"],50)
        self.assertFalse(result["eligible"])

    def test_unified_tabs(self):
        for tab in ("calendar","availability","import"):
            response=self.client.get("/",{"tab":tab})
            self.assertContains(response,"Thời khóa biểu")
            self.assertNotContains(response,"Mục tiêu học việc")
    def test_preference_redirect(self):
        response=self.client.post("/preference/",{"max_hours_per_week":20,"available_from":"2026-12-10","available_to":"2027-01-10"})
        self.assertRedirects(response,"/?tab=availability")

    def test_import_dates_from_excel(self):
        from io import BytesIO
        from openpyxl import Workbook
        from django.core.files.uploadedfile import SimpleUploadedFile
        from apps.schedules.importers import FIELDS
        wb=Workbook()
        wb.active.append(FIELDS)
        wb.active.append(["Lập trình",0,"08:00","09:00","2026-12-07","2026-12-13"])
        buf=BytesIO()
        wb.save(buf)
        response=self.client.post("/import/",{"file":SimpleUploadedFile("schedule.xlsx",buf.getvalue())})
        self.assertContains(response,"Xác nhận và cập nhật thời khóa biểu")
        self.assertFalse(self.client.session.get("bao_intervals"))
        response=self.client.post("/import/confirm/")
        self.assertRedirects(response,"/?week=2026-12-07")
        self.assertContains(self.client.get("/?week=2026-12-07"),"Lập trình")

    def test_import_ics_without_date_inputs(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        data=b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//InternDN//Test//EN\r\nBEGIN:VEVENT\r\nUID:test-1\r\nDTSTAMP:20261207T000000Z\r\nDTSTART:20261207T010000Z\r\nDTEND:20261207T020000Z\r\nSUMMARY:Web\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
        response=self.client.post("/import/",{"file":SimpleUploadedFile("schedule.ics",data)})
        self.assertContains(response,"Xác nhận và cập nhật thời khóa biểu")
        self.assertRedirects(self.client.post("/import/confirm/"),"/?week=2026-12-07")
        self.assertContains(self.client.get("/?week=2026-12-07"),"Web")

    def test_application_proposal_flow(self):
        shift={"subject":"Web","kind":"WORK","weekday":0,"start_time":"08:00","end_time":"10:00","valid_from":"2026-12-07","valid_to":"2026-12-07","mandatory":"on"}
        self.assertRedirects(self.client.post("/employer/",shift),"/employer/")
        self.client.post("/preference/",{"max_hours_per_week":20,"available_from":"2026-12-07","available_to":"2026-12-13"})
        self.client.post("/save/",dict(shift,kind="FREE",subject="Rảnh"))
        from django.utils import translation
        with translation.override("vi"):
            response=self.client.get("/opportunities/")
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.context["result"]["score"],100.0)
            self.assertTrue(response.context["result"]["eligible"])
            self.assertContains(response,"100,0%")
        self.assertRedirects(self.client.post("/opportunities/apply/"),"/opportunities/")
        self.assertRedirects(self.client.post("/employer/proposal/send/"),"/employer/")
        proposal=self.client.session["bao_proposal"]
        self.assertEqual(proposal["status"],"PENDING")
        self.client.post("/opportunities/proposal/decide/",{"action":"confirm","proposal_id":proposal["id"]})
        self.assertEqual(self.client.session["bao_proposal"]["status"],"CONFIRMED")

    def test_proposal_requires_current_fit(self):
        self.client.post("/employer/",{"subject":"Web","kind":"WORK","weekday":0,"start_time":"08:00","end_time":"10:00","valid_from":"2026-12-07","valid_to":"2026-12-07","mandatory":"on"})
        self.client.post("/opportunities/apply/")
        self.client.post("/employer/proposal/send/")
        proposal=self.client.session["bao_proposal"]
        self.client.post("/opportunities/proposal/decide/",{"action":"confirm","proposal_id":proposal["id"]})
        self.assertEqual(self.client.session["bao_proposal"]["status"],"PENDING")
        self.client.post("/opportunities/proposal/decide/",{"action":"change","proposal_id":proposal["id"]})
        self.assertEqual(self.client.session["bao_proposal"]["status"],"CHANGE_REQUESTED")

    def test_matching_preview(self):
        self.assertContains(self.client.get("/matching/"),"Gợi ý dành riêng cho bạn")
        self.assertContains(self.client.get("/matching/candidates/"),"Mức độ phù hợp ứng viên")
        self.assertRedirects(self.client.post("/matching/feedback/1/",{"action":"SKIPPED"}),"/matching/")
        self.assertEqual(self.client.session["bao_match_feedback"]["1"],"SKIPPED")
    def test_dynamic_matching(self):
        from apps.matching.engine import calculate_match,recommend_opportunities
        from datetime import date
        today=date(2026,12,7)
        d=dict(weekday=0,start_time=480,end_time=600,valid_from="2026-12-07",valid_to="2026-12-13")
        job=dict(id=1,position="backend",mode="REMOTE",location="Hải Châu",requirements=[("Python",4,True)],hours_per_week=2,start_date="2026-12-07",end_date="2026-12-13",deadline="2026-12-13",published_at="2026-12-07",status="PUBLISHED",shifts=[dict(d,mandatory=True)])
        profile=dict(levels={"Python":4},preferences=[{"position":"backend"}])
        pref=dict(max_hours_per_week=2,available_from="2026-12-07",available_to="2026-12-13")
        rows=[dict(d,kind="FREE")]
        self.assertEqual(calculate_match(profile,rows,pref,job,today)["total_score"],100)
        self.assertEqual(len(recommend_opportunities(profile,rows,pref,[job],{},today)),1)
        self.assertEqual(recommend_opportunities(profile,rows,pref,[job],{"1":"SKIPPED"},today),[])
        blocked=rows+[dict(d,kind="BUSY")]
        result=calculate_match(profile,blocked,pref,job,today)
        self.assertEqual(result["total_score"],70)
        self.assertFalse(result["eligible"])
        self.assertEqual(recommend_opportunities(profile,blocked,pref,[job],{},today),[])

    def test_two_column_search(self):
        response=self.client.get("/search/",{"q":"Python"})
        self.assertContains(response,"Tìm cơ hội của bạn.")
        self.assertContains(response,"Python Backend Intern")
        self.assertNotContains(response,"Mobile Intern")
        self.assertEqual(response.context["selected"]["job"]["id"],1)
        response=self.client.get("/search/",{"selected":3})
        self.assertEqual(response.context["selected"]["job"]["id"],3)
        self.assertRedirects(self.client.post("/search/3/save/"),"/search/?selected=3")
        self.assertEqual(self.client.session["bao_match_feedback"]["3"],"INTERESTED")
        self.assertRedirects(self.client.post("/search/3/apply/"),"/search/?selected=3")
        self.assertIn("3",self.client.session["bao_search_applications"])
        self.assertNotIn("1",self.client.session["bao_search_applications"])
        self.assertEqual(self.client.post("/search/999/apply/").status_code,404)
