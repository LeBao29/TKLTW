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
        for url in ("/import/","/preference/","/shifts/","/comparison/"):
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
        for tab in ("calendar","availability","import","employer","comparison"):
            response=self.client.get("/",{"tab":tab})
            self.assertContains(response,"Thời khóa biểu")
            self.assertNotContains(response,"Mục tiêu học việc")
    def test_preference_redirect(self):
        response=self.client.post("/preference/",{"max_hours_per_week":20,"available_from":"2026-12-10","available_to":"2027-01-10"})
        self.assertRedirects(response,"/?tab=availability")
