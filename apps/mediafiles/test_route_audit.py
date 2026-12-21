"""Full URL and rendered navigation audit, using disposable test data only."""
from collections import Counter
from pathlib import Path
import inspect
from datetime import timedelta
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from django.contrib.auth.models import Group
from django.contrib import admin
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import get_resolver, resolve, reverse, URLResolver, Resolver404
from django.utils import timezone

from apps.applications.test_helpers import create_shared_test_data, create_test_opportunity, create_test_application
from apps.accounts.models import User, UserRole, UserStatus
from apps.accounts.specialist_roles import SPECIALIST_GROUPS, seed_specialist_groups
from apps.catalogs.models import Skill, School, Major
from apps.companies.models import CompanyStaffGrant, LegalDocument
from apps.interviews.models import Interview
from apps.moderation.models import Report
from apps.notifications.models import Notification
from apps.messaging.services import send_message
from apps.schedules.models import StudentSchedule, WorkSchedule
from apps.students.models import Certificate, StudentCV, StudentSkill, Preference


def declared_methods(callback):
    """Read Django CBV method contracts and require_http_methods decorators."""
    allowed = None
    while callback:
        cls = getattr(callback, "view_class", None)
        if cls:
            methods = {m.upper() for m in cls.http_method_names if hasattr(cls, m)}
            allowed = methods if allowed is None else allowed & methods
        if inspect.isfunction(callback):
            methods = inspect.getclosurevars(callback).nonlocals.get("request_method_list")
            if methods is not None:
                methods = set(methods)
                allowed = methods if allowed is None else allowed & methods
        callback = getattr(callback, "__wrapped__", None)
    return allowed


def named_routes(patterns, namespaces=()):
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            ns = (*namespaces, pattern.namespace) if pattern.namespace else namespaces
            if "admin" not in ns:
                yield from named_routes(pattern.url_patterns, ns)
        elif pattern.name:
            yield ":".join((*namespaces, pattern.name)), pattern.pattern.converters


class Navigation(HTMLParser):
    """Extract browser navigation and submission destinations from rendered HTML."""
    def __init__(self):
        super().__init__()
        self.targets = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and "href" in attrs:
            self.targets.append(("GET", attrs["href"]))
        elif tag == "form":
            self.targets.append((attrs.get("method", "GET").upper(), attrs.get("action", "")))
        elif tag in ("button", "input") and "formaction" in attrs:
            self.targets.append((attrs.get("formmethod", "POST").upper(), attrs["formaction"]))
        elif tag == "img" and "src" in attrs:
            self.targets.append(("GET", attrs["src"]))


@override_settings(STORAGES={
    "default": {"BACKEND": "apps.mediafiles.storage.DatabaseStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class RouteAuditTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        d = create_shared_test_data()
        cls.st, cls.co, cls.op, cls.ap = (d[k] for k in ("student1", "company1", "opportunity1", "application1"))
        cls.admin = d["admin"]
        cls.audit_roles = [("guest", None), ("student", cls.st.user), ("owner", cls.co.user)]
        staff_users = {}
        for role in ("INTAKE", "RECRUITER", "INTERVIEWER", "MENTOR"):
            user = User.objects.create_user(
                email=f"route-audit-{role.lower()}@example.com", role=UserRole.EMPLOYER,
                status=UserStatus.ACTIVE, verified_at=timezone.now(),
            )
            grant = CompanyStaffGrant.objects.create(company=cls.co, user=user, role=role, active=True)
            staff_users[role.lower()] = (user, grant)
            cls.audit_roles.append((role.lower(), user))
        cls.audit_roles.append(("superadmin", cls.admin))
        seed_specialist_groups()
        for index, (name, _codes) in enumerate(SPECIALIST_GROUPS.items()):
            specialist = User.objects.create_user(
                email=f"route-audit-specialist-{index}@example.com", role=UserRole.ADMIN,
                status=UserStatus.ACTIVE, is_staff=True,
            )
            specialist.groups.add(Group.objects.get(name=name))
            cls.audit_roles.append((f"specialist-{index}", specialist))
            if name == "Ban xử lý báo cáo vi phạm":
                cls.report_admin = specialist
        cls.draft = create_test_opportunity(cls.co, index=3, status="DRAFT", published_at=None)
        cls.learning_job = create_test_opportunity(cls.co, index=4, start_date=timezone.localdate()-timedelta(days=7), deadline=timezone.localdate()-timedelta(days=10))
        cls.learning = create_test_application(cls.st, cls.learning_job, status="IN_PROGRESS")
        cls.learning.mentor = staff_users["mentor"][1]
        cls.learning.save(update_fields=["mentor"])
        cls.post_message_job = create_test_opportunity(cls.co, index=5)
        cls.post_message_application = create_test_application(cls.st, cls.post_message_job)
        cls.skill = Skill.objects.create(name="Audit Python", category="IT")
        cls.school = School.objects.create(name="Audit School")
        cls.major = Major.objects.create(name="IT", school=cls.school)
        cls.group = Group.objects.create(name="Audit")
        def pdf():
            return ContentFile(b"%PDF-1.4\n%%EOF", name="audit.pdf")
        cls.cv = StudentCV.objects.create(student=cls.st, title="Audit CV", file=pdf(), is_current=True)
        cls.cert = Certificate.objects.create(student=cls.st, name="Audit cert", issuer="Issuer", evidence=pdf())
        cls.ss = StudentSkill.objects.create(student=cls.st, skill=cls.skill, level=3, evidence=pdf())
        cls.pref = Preference.objects.create(student=cls.st, position=cls.op.position, mode="ONSITE")
        cls.post_cert = Certificate.objects.create(student=cls.st, name="POST audit cert", issuer="Issuer", evidence=pdf())
        cls.post_skill = StudentSkill.objects.create(student=cls.st, skill=Skill.objects.create(name="POST audit skill", category="IT"), level=2)
        cls.post_pref = Preference.objects.create(student=cls.st, position=cls.op.position, mode="REMOTE")
        cls.post_cv = StudentCV.objects.create(student=cls.st, title="POST audit CV", file=pdf())
        cls.post_school = School.objects.create(name="POST audit School")
        cls.post_major = Major.objects.create(name="POST audit Major", school=cls.post_school)
        cls.post_position = type(cls.op.position).objects.create(name="POST audit Position", field="POST audit")
        cls.post_catalog_skill = Skill.objects.create(name="POST catalog audit", category="IT")
        cls.legal = LegalDocument.objects.create(company=cls.co, license_no="AUDIT", file=pdf())
        cls.ap.cv_file_snapshot.save("audit.pdf", pdf())
        cls.report = Report.objects.create(reporter=cls.st.user, target_user=cls.co.user, title="Audit", reason="Audit", evidence=pdf())
        cls.chat_message = send_message(actor=cls.st.user, application_id=cls.ap.pk, attachment=pdf())
        cls.note = Notification.objects.create(recipient=cls.st.user, type="SYSTEM", title="Audit", body="Audit", target_url=reverse("applications:detail", args=[cls.ap.pk]))
        now = timezone.now()
        cls.interview = Interview.objects.create(application=cls.ap, starts_at=now+timedelta(days=2), ends_at=now+timedelta(days=2,hours=1), mode="ONLINE", location_or_link="https://example.invalid")
        cls.slot = StudentSchedule.objects.create(student=cls.st, weekday=0,start_time=480,end_time=600,valid_from=cls.op.start_date, valid_to=cls.op.end_date)
        WorkSchedule.objects.create(opportunity=cls.op,weekday=5,start_time=480,end_time=960,valid_from=cls.op.start_date,valid_to=cls.op.end_date)
        from PIL import Image
        from io import BytesIO
        out = BytesIO()
        Image.new("RGB", (2,2)).save(out, format="PNG")
        cls.st.avatar.save("audit.png", ContentFile(out.getvalue()))
        cls.co.logo.save("audit.png", ContentFile(out.getvalue()))

    def route_args(self, name, converters, role, *, post=False):
        ns, _, action = name.partition(":")
        if not action:
            action = ns
        prefix = action.split("-")[0]
        objects = {
            "students": {"cv":self.cv,"certificate":self.cert,"skill":self.ss,"preference":self.pref},
            "companies": {"legal":self.legal,"public":self.co},
            "catalogs": {"position":self.op.position,"skill":self.skill,"school":self.school,"major":self.major},
            "accounts_admin": {"student":self.st.user,"employer":self.co.user,"admin":self.admin,"group":self.group},
            "moderation":{"certificate":self.cert,"company":self.co,"legal":self.legal,"opportunity":self.op,"report":self.report,"my":self.report},
        }
        default = {"notifications":self.note,"applications":self.ap,"schedules":self.slot,
                   "student-avatar":self.st,"company-logo":self.co}.get(ns,self.op)
        obj = objects.get(ns, {}).get(prefix, default)
        if post:
            obj = {
                "students:certificate-delete": self.post_cert,
                "students:cv-delete": self.post_cv,
                "students:preference-delete": self.post_pref,
                "students:skill-delete": self.post_skill,
                "catalogs:major-delete": self.post_major,
                "catalogs:position-delete": self.post_position,
                "catalogs:school-delete": self.post_school,
                "catalogs:skill-delete": self.post_catalog_skill,
            }.get(name, obj)
        if name == "opportunities:edit":
            obj = self.draft
        is_student = role == "student"
        if name == "accounts_admin:student-profile-file":
            obj, file_kind, file_id = self.st.user, "certificate", self.cert.pk
        elif name == "companies:candidate-file":
            file_kind, file_id = "certificate", self.cert.pk
        elif name == "accounts_admin:employer-profile-file":
            obj, file_kind, file_id = self.co.user, "legal", self.legal.pk
        else:
            file_kind = "cv" if is_student else "legal"
            file_id = self.cv.pk if is_student else self.legal.pk
        extra = {"pk":obj.pk,"application_id":self.learning.pk if ns == "progress" else self.ap.pk,"opportunity_id":self.op.pk,
                 "user_id":self.co.user_id if is_student else self.st.user_id,"interview_id":self.interview.pk,"message_id":self.chat_message.pk,
                 "kind":"study","action":"lock","file_kind":file_kind,
                 "file_id":file_id,"report":"users","fmt":"csv"}
        return {k:extra[k] for k in converters}

    def test_all_routes_and_rendered_navigation(self):
        routes = dict(named_routes(get_resolver().url_patterns))
        contract_path = Path(__file__).with_name("route_audit_contracts.csv")
        contracts = {}
        for line in contract_path.read_text().splitlines():
            if line and not line.startswith("#"):
                name, *statuses = line.split(",")
                contracts[name] = dict(zip(("guest", "student", "employer", "admin"), map(int, statuses)))
        self.assertEqual(set(routes), set(contracts), "Update reviewed URL contracts when adding routes.")
        errors = []
        counts = Counter()
        actual_get_requests = 0
        actual_post_requests = 0
        baseline = {"guest": "guest", "student": "student", "owner": "employer", "superadmin": "admin"}
        for role, user in self.audit_roles:
            cache.clear()
            client = Client(raise_request_exception=False)
            results = {}
            pages = []
            for name, converters in sorted(routes.items()):
                url = reverse(name, kwargs=self.route_args(name,converters,role))
                self.assertEqual(resolve(url).view_name, name)
                if name == "messaging:updates" and user:
                    url += "?user="+str(user.pk)
                if user:
                    client.force_login(user, backend="apps.accounts.backends.EmailOrPhoneBackend")
                actual_get_requests += 1
                response = client.get(url, secure=True)
                status = response.status_code
                counts[role,status] += 1
                results[urlsplit(url).path] = status
                expected_role = baseline.get(role)
                if expected_role and status != contracts[name][expected_role]:
                    errors.append((role,name,status))
                if status >= 500:
                    errors.append((role, name, "unexpected server error", status))
                if role.startswith("specialist-") and name in ("accounts_admin:admin-list", "accounts_admin:group-list") and status != 403:
                    errors.append((role, name, "specialist must not manage admin access", status))
                if status == 200 and "text/html" in response.get("Content-Type","") and not response.streaming:
                    pages.append((url, response.content.decode(response.charset)))
                if status in (301,302,303):
                    target = urlsplit(urljoin(url,response["Location"]))
                    if not target.netloc:
                        try:
                            resolve(target.path)
                        except Resolver404:
                            errors.append((role,name,"broken redirect",target.path))
                response.close()
                allowed = declared_methods(resolve(urlsplit(url).path).func)
                if allowed is not None and "POST" in allowed:
                    if user:
                        client.force_login(user, backend="apps.accounts.backends.EmailOrPhoneBackend")
                    post_url = url
                    post_data = {}
                    upload = SimpleUploadedFile("route-audit.pdf", b"%PDF-1.4\n%%EOF", content_type="application/pdf")
                    upload_fields = {
                        "students:cv-upload": {"title": "Route audit CV", "file": upload},
                        "students:certificate-create": {"name": "Route audit certificate", "issuer": "QA", "evidence": upload},
                        "companies:legal-document": {"license_no": "ROUTE-AUDIT", "file": upload},
                        "messaging:conversation": {"body": "", "attachment": upload},
                        "moderation:report-user": {"reason_type": "OTHER", "description": "Audit upload", "evidence": upload},
                    }
                    post_data.update(upload_fields.get(name, {}))
                    if name in {"students:certificate-delete", "students:cv-delete", "students:preference-delete",
                                "students:skill-delete", "catalogs:major-delete", "catalogs:position-delete",
                                "catalogs:school-delete", "catalogs:skill-delete"}:
                        post_url = reverse(name, kwargs=self.route_args(name, converters, role, post=True))
                    elif name in {"messaging:edit", "messaging:recall"}:
                        isolated_message = send_message(actor=self.st.user, application_id=self.post_message_application.pk, body="Isolated POST audit")
                        post_url = reverse(name, kwargs={
                            "application_id": self.post_message_application.pk, "message_id": isolated_message.pk,
                        })
                    actual_post_requests += 1
                    post_response = client.post(post_url, data=post_data, secure=True)
                    post_status = post_response.status_code
                    counts[role, "POST", post_status] += 1
                    if post_status >= 500:
                        errors.append((role, name, "unexpected POST server error", post_status))
                    post_response.close()
                counts[role, "GET", status] += 1
            # Validate destinations and detect GET navigation to POST-only endpoints.
            for url, html in pages:
                parser = Navigation()
                parser.feed(html)
                for method, raw in parser.targets:
                    if raw.startswith(("#","javascript:","mailto:","tel:","data:")):
                        continue
                    target = urlsplit(urljoin(url,raw))
                    if target.netloc or target.scheme or target.path.startswith(("/static/","/media/")):
                        continue
                    try:
                        match = resolve(target.path)
                    except Resolver404:
                        errors.append((role,url,method,"unresolved",target.path))
                        continue
                    allowed = declared_methods(match.func)
                    if allowed is not None and method not in allowed:
                        errors.append((role,url,method,match.view_name,"method not supported"))
                    if method == "GET":
                        if target.path not in results:
                            if user:
                                client.force_login(user, backend="apps.accounts.backends.EmailOrPhoneBackend")
                            actual_get_requests += 1
                            res = client.get(target.path, secure=True)
                            results[target.path] = res.status_code
                            res.close()
                        if results[target.path] >= 500:
                            errors.append((role,url,method,match.view_name,results[target.path]))
                    counts["navigation",method] += 1
        print("ROUTE AUDIT ROLES", len(self.audit_roles), flush=True)
        print("ROUTE AUDIT URLS", len(routes), flush=True)
        print("ROUTE AUDIT ACTUAL REQUESTS", {"GET": actual_get_requests, "POST": actual_post_requests}, flush=True)
        print("ROUTE AUDIT TOTALS", sorted(counts.items(),key=str), flush=True)
        self.assertFalse(errors, "\n".join(map(str,errors)))

    def test_django_admin_pages(self):
        client = Client(raise_request_exception=False)
        client.force_login(self.admin, backend="apps.accounts.backends.EmailOrPhoneBackend")
        urls = [reverse("admin:index"), reverse("admin:password_change")]
        request = client.get(reverse("admin:index")).wsgi_request
        for model, model_admin in admin.site._registry.items():
            prefix = "admin:" + model._meta.app_label + "_" + model._meta.model_name
            urls.append(reverse(prefix + "_changelist"))
            if model_admin.has_add_permission(request):
                urls.append(reverse(prefix + "_add"))
            obj = model._default_manager.first()
            if obj is not None:
                urls.extend(reverse(prefix + suffix, args=[obj.pk]) for suffix in ("_change", "_history"))
        for url in urls:
            with self.subTest(url=url):
                response = client.get(url, secure=True)
                self.assertIn(response.status_code, (200, 302), url)
                response.close()
        print("DJANGO ADMIN PAGES", len(urls), flush=True)

    def test_moderation_pagination_keeps_encoded_filters_without_page(self):
        user = self.report_admin
        self.client.force_login(user, backend="apps.accounts.backends.EmailOrPhoneBackend")
        response = self.client.get(reverse("moderation:opportunity-list"), {
            "q": "C++ & AI", "page": "1", "status": "PENDING",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["querystring"], "q=C%2B%2B+%26+AI&status=PENDING")
