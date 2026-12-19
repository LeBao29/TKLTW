from django.core.management.base import BaseCommand

from apps.accounts import rbac
from apps.accounts.specialist_roles import seed_specialist_groups


class Command(BaseCommand):
    help = "Tạo nhóm quyền quản trị mặc định (chạy sau migrate; không ghi đè nhóm đã có trừ khi --reset)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Đặt lại quyền của các nhóm mặc định.")
        parser.add_argument("--specialist", action="store_true", help="Tạo thêm bảy nhóm quản trị chuyên trách.")

    def handle(self, *args, **options):
        for name, state in rbac.seed_default_groups(reset=options["reset"]).items():
            self.stdout.write(f"{name}: {state}")
        if options["specialist"]:
            for name, state in seed_specialist_groups(reset=options["reset"]).items():
                self.stdout.write(f"{name}: {state}")
