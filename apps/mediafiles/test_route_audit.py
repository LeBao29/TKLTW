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
from django.test import Client, TestCase, override_settings
from django.urls import get_resolver, resolve, reverse, URLResolver, Resolver404
from django.utils import timezone

from apps.applications.test_helpers import create_shared_test_data, create_test_opportunity, create_test_application
from apps.catalogs.models import Skill, School, Major
from apps.companies.models import LegalDocument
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
        cls.draft = create_test_opportunity(cls.co, index=3, status="DRAFT", published_at=None)
        cls.learning_job = create_test_opportunity(cls.co, index=4, start_date=timezone.localdate()-timedelta(days=7), deadline=timezone.localdate()-timedelta(days=10))
        cls.learning = create_test_application(cls.st, cls.learning_job, status="IN_PROGRESS")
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

    def route_args(self, name, converters, role):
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
        if name == "opportunities:edit":
            obj = self.draft
        is_student = action.startswith("student")
        extra = {"pk":obj.pk,"application_id":self.learning.pk if ns == "progress" else self.ap.pk,"opportunity_id":self.op.pk,
                 "user_id":self.st.user_id if role == "employer" else self.co.user_id,"interview_id":self.interview.pk,"message_id":self.chat_message.pk,
                 "kind":"study","action":"lock","file_kind":"cv" if is_student else "legal",
                 "file_id":self.cv.pk if is_student else self.legal.pk,"report":"users","fmt":"csv"}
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
        for role, user in (("guest",None),("student",self.st.user),("employer",self.co.user),("admin",self.admin)):
            cache.clear()
            client = Client(raise_request_exception=False)
            if user:
                client.force_login(user)
            results = {}
            pages = []
            for name, converters in sorted(routes.items()):
                url = reverse(name, kwargs=self.route_args(name,converters,role))
                self.assertEqual(resolve(url).view_name, name)
                if name == "messaging:updates" and user:
                    url += "?user="+str(user.pk)
                response = client.get(url, secure=True)
                status = response.status_code
                counts[role,status] += 1
                results[urlsplit(url).path] = status
                if status != contracts[name][role]:
                    errors.append((role,name,status))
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
                            res = client.get(target.path, secure=True)
                            results[target.path] = res.status_code
                            res.close()
                        if results[target.path] in (403, 404, 405) or results[target.path] >= 500:
                            errors.append((role,url,method,match.view_name,results[target.path]))
                    counts["navigation",method] += 1
        print("ROUTE AUDIT TOTALS", sorted(counts.items(),key=str))
        self.assertFalse(errors, "\n".join(map(str,errors)))

    def test_django_admin_pages(self):
        client = Client(raise_request_exception=False)
        client.force_login(self.admin)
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
