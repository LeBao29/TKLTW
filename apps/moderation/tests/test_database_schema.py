from django.apps import apps
from django.test import SimpleTestCase, TestCase
from django.db import IntegrityError, transaction
from apps.moderation.models import AuditLog, AppendOnlyError, Report
from django.contrib.auth import get_user_model

EXPECTED = ['accounts.User', 'accounts.VerificationToken', 'catalogs.School', 'catalogs.Major', 'catalogs.Position', 'catalogs.Skill', 'students.StudentProfile', 'students.StudentCV', 'students.Certificate', 'students.StudentSkill', 'students.Preference', 'companies.CompanyProfile', 'companies.LegalDocument', 'opportunities.Opportunity', 'opportunities.OpportunityRequirement', 'search.Favorite', 'schedules.StudentSchedule', 'schedules.Availability', 'schedules.StudentWorkPreference', 'schedules.WorkSchedule', 'matching.RecommendationFeedback', 'applications.Application', 'applications.ApplicationHistory', 'messaging.Message', 'interviews.Interview', 'progress.Progress', 'progress.Evaluation', 'notifications.Notification', 'moderation.Report', 'moderation.AuditLog', 'moderation.ModerationRecord', 'moderation.ReportReply']
RELATIONS = [('R01', 'StudentProfile', 'user', 'User', 'Không', 'PROTECT'), ('R02', 'CompanyProfile', 'user', 'User', 'Không', 'PROTECT'), ('R03', 'VerificationToken', 'user', 'User', 'Không', 'CASCADE'), ('R04', 'Major', 'school', 'School', 'Không', 'PROTECT'), ('R05', 'StudentProfile', 'major', 'Major', 'Có', 'PROTECT'), ('R06', 'StudentCV', 'student', 'StudentProfile', 'Không', 'CASCADE'), ('R07', 'Certificate', 'student', 'StudentProfile', 'Không', 'PROTECT'), ('R08', 'Certificate', 'reviewed_by', 'User', 'Có', 'PROTECT'), ('R09', 'StudentSkill', 'student', 'StudentProfile', 'Không', 'CASCADE'), ('R10', 'StudentSkill', 'skill', 'Skill', 'Không', 'PROTECT'), ('R11', 'Preference', 'student', 'StudentProfile', 'Không', 'CASCADE'), ('R12', 'Preference', 'position', 'Position', 'Có', 'PROTECT'), ('R13', 'LegalDocument', 'company', 'CompanyProfile', 'Không', 'PROTECT'), ('R14', 'LegalDocument', 'reviewed_by', 'User', 'Có', 'PROTECT'), ('R15', 'Opportunity', 'company', 'CompanyProfile', 'Không', 'PROTECT'), ('R16', 'Opportunity', 'position', 'Position', 'Không', 'PROTECT'), ('R17', 'OpportunityRequirement', 'opportunity', 'Opportunity', 'Không', 'CASCADE'), ('R18', 'OpportunityRequirement', 'skill', 'Skill', 'Không', 'PROTECT'), ('R19', 'Favorite', 'student', 'StudentProfile', 'Không', 'CASCADE'), ('R20', 'Favorite', 'opportunity', 'Opportunity', 'Không', 'CASCADE'), ('R21', 'StudentSchedule', 'student', 'StudentProfile', 'Không', 'CASCADE'), ('R22', 'Availability', 'student', 'StudentProfile', 'Không', 'CASCADE'), ('R23', 'StudentWorkPreference', 'student', 'StudentProfile', 'Không', 'CASCADE'), ('R24', 'WorkSchedule', 'opportunity', 'Opportunity', 'Không', 'CASCADE'), ('R25', 'RecommendationFeedback', 'student', 'StudentProfile', 'Không', 'CASCADE'), ('R26', 'RecommendationFeedback', 'opportunity', 'Opportunity', 'Không', 'CASCADE'), ('R27', 'Application', 'student', 'StudentProfile', 'Không', 'PROTECT'), ('R28', 'Application', 'opportunity', 'Opportunity', 'Không', 'PROTECT'), ('R29', 'ApplicationHistory', 'application', 'Application', 'Không', 'PROTECT'), ('R30', 'ApplicationHistory', 'actor', 'User', 'Không', 'PROTECT'), ('R31', 'Message', 'application', 'Application', 'Không', 'PROTECT'), ('R32', 'Message', 'sender', 'User', 'Không', 'PROTECT'), ('R33', 'Message', 'recipient', 'User', 'Không', 'PROTECT'), ('R34', 'Interview', 'application', 'Application', 'Không', 'PROTECT'), ('R35', 'Progress', 'application', 'Application', 'Không', 'PROTECT'), ('R36', 'Evaluation', 'application', 'Application', 'Không', 'PROTECT'), ('R37', 'Evaluation', 'progress', 'Progress', 'Có', 'PROTECT'), ('R38', 'Evaluation', 'reviewer', 'User', 'Không', 'PROTECT'), ('R39', 'Notification', 'recipient', 'User', 'Không', 'PROTECT'), ('R40', 'Report', 'reporter', 'User', 'Không', 'PROTECT'), ('R41', 'Report', 'target_user', 'User', 'Có', 'PROTECT'), ('R42', 'Report', 'target_opportunity', 'Opportunity', 'Có', 'PROTECT'), ('R43', 'Report', 'assigned_to', 'User', 'Có', 'SET_NULL'), ('R44', 'AuditLog', 'actor', 'User', 'Có', 'SET_NULL'), ('R45', 'ModerationRecord', 'opportunity', 'Opportunity', 'Không', 'PROTECT'), ('R46', 'ModerationRecord', 'actor', 'User', 'Có', 'SET_NULL'), ('R47', 'ModerationRecord', 'report', 'Report', 'Có', 'SET_NULL'), ('R48', 'ReportReply', 'report', 'Report', 'Không', 'PROTECT'), ('R49', 'ReportReply', 'author', 'User', 'Có', 'SET_NULL')]

EXPECTED.append('companies.CompanyStaffGrant')
RELATIONS.extend([
    ('R50','CompanyStaffGrant','company','CompanyProfile','Không','PROTECT'),
    ('R51','CompanyStaffGrant','user','User','Không','PROTECT'),
    ('R52','Application','recruiter','CompanyStaffGrant','Có','PROTECT'),
    ('R53','Application','mentor','CompanyStaffGrant','Có','PROTECT'),
    ('R54','Interview','interviewer','CompanyStaffGrant','Có','PROTECT'),
])

EXPECTED.extend(["progress.LearningPlan", "progress.LearningTask", "progress.TaskSubmission",
                 "progress.WeeklyEvaluation", "progress.GuidanceSession"])
RELATIONS.extend([
    ("R55", "LearningPlan", "application", "Application", "Không", "PROTECT"),
    ("R56", "LearningTask", "application", "Application", "Không", "PROTECT"),
    ("R57", "TaskSubmission", "task", "LearningTask", "Không", "PROTECT"),
    ("R58", "TaskSubmission", "reviewer", "User", "Có", "PROTECT"),
    ("R59", "WeeklyEvaluation", "application", "Application", "Không", "PROTECT"),
    ("R60", "WeeklyEvaluation", "reviewer", "User", "Không", "PROTECT"),
    ("R61", "GuidanceSession", "application", "Application", "Không", "PROTECT"),
])

class SchemaTests(SimpleTestCase):
    def test_inventory(self):
        actual = {m._meta.label for m in apps.get_models() if m._meta.app_label in {n.split('.')[0] for n in EXPECTED} and m._meta.managed}
        self.assertEqual(actual, set(EXPECTED))
        self.assertFalse(apps.get_model('dashboard', 'StatisticsAccess')._meta.managed)

    def test_relationships(self):
        lookup = {n.split('.')[1]: apps.get_model(n) for n in EXPECTED}
        actual = {(m.__name__, f.name) for m in lookup.values() for f in m._meta.local_fields if f.many_to_one or f.one_to_one}
        self.assertEqual(actual, {(m,f) for _,m,f,_,_,_ in RELATIONS})
        for rid,m,f,target,nullable,policy in RELATIONS:
            with self.subTest(relation=rid):
                field = lookup[m]._meta.get_field(f)
                self.assertIs(field.related_model, lookup[target])
                self.assertEqual(field.null, nullable == 'Có')
                self.assertEqual(field.remote_field.on_delete.__name__, policy)
                self.assertEqual(field.one_to_one, rid in ('R01','R02','R23','R55'))

class ModerationSchemaTests(TestCase):
    def test_audit_append_only(self):
        row = AuditLog.objects.create(action='schema-test')
        with self.assertRaises(AppendOnlyError):
            row.delete()
        with self.assertRaises(AppendOnlyError):
            AuditLog.objects.filter(pk=row.pk).update(reason='changed')

    def test_report_target_xor(self):
        user = get_user_model().objects.create(email='schema@example.com')
        with self.assertRaises(IntegrityError), transaction.atomic():
            Report.objects.create(reporter=user,title='Test',reason='Test')


from .helpers import ModerationTestCase
from apps.moderation.models import ModerationRecord, ReportReply
from django.db import connection


class FinalComplianceTests(ModerationTestCase):
    def test_moderation_status_domains(self):
        opp = self.make_ready_opportunity()
        fields = dict(opportunity=opp, kind="REVIEW", outcome="APPROVED",
                      from_status="PENDING", to_status="PUBLISHED")
        ModerationRecord.objects.create(**fields)
        for field in ("from_status", "to_status"):
            for invalid in ("", "UNKNOWN"):
                with self.subTest(field=field, invalid=invalid), self.assertRaises(IntegrityError), transaction.atomic():
                    ModerationRecord.objects.create(**{**fields, field: invalid})
        self.assertEqual(ModerationRecord.objects.filter(opportunity=opp).count(), 1)

    def test_report_reply_composite_index(self):
        with connection.cursor() as cursor:
            indexes = connection.introspection.get_constraints(cursor, ReportReply._meta.db_table)
        index = indexes["moderation_reply_report_idx"]
        self.assertTrue(index["index"])
        self.assertEqual(index["columns"], ["report_id", "created_at"])
