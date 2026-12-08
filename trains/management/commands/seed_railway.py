from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from trains.models import Line, LineStop, Station, Train
from trains.services import generate_schedules


class Command(BaseCommand):
    help = "Load fictional regional railway sample data and an idempotent rolling timetable."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=15, help="Calendar days including today (minimum 15).")
        parser.add_argument("--no-schedules", action="store_true", help="Load only stations, trains and routes.")

    def handle(self, *args, **options):
        station_data = [
            ("NYP", "New York Penn", "New York"),
            ("SEC", "Secaucus Junction", "Secaucus"),
            ("NWK", "Newark Penn", "Newark"),
            ("MET", "Metropark", "Iselin"),
            ("NBK", "New Brunswick", "New Brunswick"),
            ("PJC", "Princeton Junction", "West Windsor"),
            ("TRE", "Trenton Transit Center", "Trenton"),
            ("ELZ", "Elizabeth", "Elizabeth"),
            ("RAH", "Rahway", "Rahway"),
            ("WDB", "Woodbridge", "Woodbridge"),
            ("SAM", "South Amboy", "South Amboy"),
            ("LBR", "Long Branch", "Long Branch"),
            ("HOB", "Hoboken Terminal", "Hoboken"),
            ("NWB", "Newark Broad Street", "Newark"),
            ("SUM", "Summit", "Summit"),
            ("MOR", "Morristown", "Morristown"),
            ("DOV", "Dover", "Dover"),
        ]
        routes = [
            ("Northeast Corridor", "24.00", [("NYP", 0), ("SEC", 12), ("NWK", 24), ("MET", 43), ("NBK", 58), ("PJC", 78), ("TRE", 98)]),
            ("North Jersey Coast", "22.50", [("NWK", 0), ("ELZ", 12), ("RAH", 25), ("WDB", 40), ("SAM", 58), ("LBR", 92)]),
            ("Morris & Essex", "18.00", [("HOB", 0), ("NWB", 18), ("SUM", 40), ("MOR", 63), ("DOV", 87)]),
        ]
        with transaction.atomic():
            stations = {}
            for code, name, city in station_data:
                stations[code], _ = Station.objects.get_or_create(code=code, defaults={"name": name, "city": city})
            for number, name in [("101", "Garden State"), ("202", "Hudson"), ("303", "Shoreliner"), ("404", "Highlands")]:
                Train.objects.get_or_create(number=number, defaults={"name": name, "capacity": 120})
            for name, fare, stops in routes:
                line, created = Line.objects.get_or_create(name=name, defaults={"base_fare": Decimal(fare)})
                # Never alter an existing route or its reservations on a repeat run.
                if created:
                    LineStop.objects.bulk_create([
                        LineStop(line=line, station=stations[code], sequence=index, offset_minutes=offset)
                        for index, (code, offset) in enumerate(stops, 1)
                    ])
        count = 0 if options["no_schedules"] else generate_schedules(days=options["days"])
        self.stdout.write(self.style.SUCCESS(f"Railway ready: {Station.objects.count()} stations, {Line.objects.count()} lines, {Train.objects.count()} trains; {count} new schedules."))
