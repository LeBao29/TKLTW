from django.core.management.base import BaseCommand

from apps.catalogs.services import seed_default_catalogs


class Command(BaseCommand):
    help = "Khởi tạo dữ liệu danh mục CNTT Đà Nẵng mặc định (trường, ngành, vị trí, kỹ năng)."

    def handle(self, *args, **options):
        created = seed_default_catalogs()
        self.stdout.write(
            self.style.SUCCESS(
                f"Hoàn tất seed danh mục: +{created['schools']} trường, "
                f"+{created['majors']} ngành, +{created['positions']} vị trí, "
                f"+{created['skills']} kỹ năng."
            )
        )
