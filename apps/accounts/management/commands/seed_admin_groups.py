from django.core.management.base import BaseCommand

from apps.accounts import rbac


class Command(BaseCommand):
    help = "Tạo nhóm quyền quản trị mặc định (chạy sau migrate; không ghi đè nhóm đã có trừ khi --reset)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Đặt lại quyền của các nhóm mặc định.")

    def handle(self, *args, **options):
        for name, state in rbac.seed_default_groups(reset=options["reset"]).items():
            self.stdout.write(f"{name}: {state}")
