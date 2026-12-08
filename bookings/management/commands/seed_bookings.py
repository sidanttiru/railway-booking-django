"""Create explicitly synthetic, idempotent bookings for the demo customer only."""
import uuid
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from bookings.models import Reservation, Ticket
from bookings.services import discounted_fare
from trains.models import Line, Train
from trains.services import create_schedule, get_journey


class Command(BaseCommand):
    help = "Seed synthetic past/current bookings for a demo customer, including monthly report data."

    def add_arguments(self, parser):
        parser.add_argument("--customer", default="customer", help="Existing demo customer username (default: customer).")

    @transaction.atomic
    def handle(self, *args, **options):
        customer = get_user_model().objects.select_for_update().filter(username=options["customer"], role="customer").first()
        if not customer:
            raise CommandError("Create the selected demo customer before seeding bookings.")
        lines = list(Line.objects.filter(is_active=True).prefetch_related("stops__station").order_by("pk"))
        trains = list(Train.objects.order_by("pk"))
        if not lines or not trains:
            raise CommandError("Run seed_railway before seed_bookings.")
        today = timezone.localdate()
        created = 0
        # These are fixtures, including historical records, rather than live purchases.
        scenarios = [(-65, "adult", False, False), (-34, "senior", True, False),
                     (-31, "child", False, False), (-6, "adult", False, False),
                     (-2, "disabled", False, False), (2, "adult", True, False),
                     (3, "child", False, False), (4, "senior", False, True)]
        for index, (day_offset, category, round_trip, cancelled) in enumerate(scenarios):
            token = uuid.uuid5(uuid.NAMESPACE_URL, f"railwise-demo-booking:{customer.username}:{index}")
            if Reservation.objects.filter(booking_token=token).exists():
                continue
            line = lines[index % len(lines)]
            stops = list(line.stops.all())
            if len(stops) < 2:
                continue
            departure = timezone.make_aware(datetime.combine(today + timedelta(days=day_offset), time(10, index * 3)))
            schedule = create_schedule(line=line, train=trains[index % len(trains)], departure=departure)
            outbound = get_journey(schedule, stops[0].station, stops[-1].station)
            legs = [(schedule, outbound)]
            if round_trip:
                reverse_schedule = create_schedule(line=line, train=trains[index % len(trains)], departure=outbound["arrival"] + timedelta(hours=2), direction="reverse")
                legs.append((reverse_schedule, get_journey(reverse_schedule, stops[-1].station, stops[0].station)))
            fares = [discounted_fare(journey["fare"], category) for _, journey in legs]
            booked_at = min(timezone.now() - timedelta(hours=index + 1), departure - timedelta(days=3))
            reservation = Reservation.objects.create(
                customer=customer, trip_type="round_trip" if round_trip else "one_way",
                passenger_type=category, passenger_name=customer.get_full_name() or "Demo Traveller",
                total_fare=sum(fares, Decimal("0.00")), booking_token=token,
                status="cancelled" if cancelled else "confirmed", created_at=booked_at,
                cancelled_at=timezone.now() - timedelta(hours=1) if cancelled else None,
            )
            for leg_index, ((schedule, journey), fare) in enumerate(zip(legs, fares), 1):
                Ticket.objects.create(
                    reservation=reservation, schedule=schedule, origin=journey["origin"], destination=journey["destination"],
                    departure=journey["departure"], arrival=journey["arrival"], fare=fare, leg=leg_index,
                    origin_sequence=journey["origin_stop"].sequence, destination_sequence=journey["destination_stop"].sequence,
                )
            created += 1
        self.stdout.write(self.style.SUCCESS(f"Created {created} synthetic demo reservations; existing fixtures preserved."))
