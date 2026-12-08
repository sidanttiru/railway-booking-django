from django.core.management.base import BaseCommand

from trains.services import generate_schedules


class Command(BaseCommand):
    help = "Generate the next 15 calendar days of schedules without duplicating existing services."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=15)

    def handle(self, *args, **options):
        count = generate_schedules(days=options["days"])
        self.stdout.write(self.style.SUCCESS(f"Created {count} schedules."))
