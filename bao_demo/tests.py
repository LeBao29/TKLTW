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
