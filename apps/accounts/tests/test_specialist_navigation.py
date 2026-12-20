from html.parser import HTMLParser

from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.accounts.specialist_roles import SPECIALIST_GROUPS, seed_specialist_groups


class Sidebar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and "idn-sidebar-link" in attrs.get("class", "").split():
            self.links.add(attrs["href"])


class SpecialistNavigationTests(TestCase):
    def test_seven_specialist_menus_only_show_authorized_routes(self):
        seed_specialist_groups()
        routes = [
            ["accounts_admin:student-list"],
            ["accounts_admin:employer-list", "moderation:company-list"],
            ["moderation:certificate-list"],
            ["moderation:opportunity-list"],
            ["moderation:report-list"],
            ["catalogs:index"],
            ["dashboard:trends"],
        ]
        overview = reverse("dashboard:overview")
        for index, group_name in enumerate(SPECIALIST_GROUPS):
            with self.subTest(group=group_name):
                user = User.objects.create_user(email=f"navigation-{index}@example.com",
                    role="ADMIN", status="ACTIVE", is_staff=True)
                user.groups.add(Group.objects.get(name=group_name))
                self.client.force_login(user)
                response = self.client.get(overview)
                self.assertEqual(response.status_code, 200)
                parser = Sidebar()
                parser.feed(response.content.decode())
                expected = {overview, *(reverse(route) + ("?status=PENDING" if route == "moderation:opportunity-list" else "")
                    for route in routes[index])}
                self.assertEqual(parser.links, expected)
                for link in parser.links:
                    self.assertEqual(self.client.get(link).status_code, 200)
