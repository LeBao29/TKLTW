from django.core.management.base import BaseCommand
from apps.opportunities.lifecycle import expire_due_opportunities


class Command(BaseCommand):
    help = "Mark due published or paused opportunities as expired without deleting records."

    def handle(self, *args, **options):
        count = expire_due_opportunities()
        self.stdout.write(self.style.SUCCESS(f"Expired opportunities: {count}"))
