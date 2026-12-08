import uuid
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase, TransactionTestCase, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone

from trains.models import Line, LineStop, Station, Train
from trains.services import create_schedule

from .models import Reservation, Ticket
from .services import cancel_reservation, create_reservation, discounted_fare


class BookingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.customer = User.objects.create_user(username="traveller", email="traveller@example.test", password="StrongPassword123!", role="customer")
        cls.other = User.objects.create_user(username="other", email="other@example.test", password="StrongPassword123!", role="customer")
        cls.rep = User.objects.create_user(username="rep", email="rep@example.test", password="StrongPassword123!", role="rep")
        cls.stations = [Station.objects.create(code=code, name=name, city=name) for code, name in [("AAA", "Alpha"), ("BBB", "Beta"), ("CCC", "Gamma"), ("DDD", "Delta")]]
        cls.line = Line.objects.create(name="Test Express", base_fare=Decimal("12.00"))
        for index, station in enumerate(cls.stations, 1):
            LineStop.objects.create(line=cls.line, station=station, sequence=index, offset_minutes=(index - 1) * 20)
        cls.train = Train.objects.create(number="T100", name="Test train", capacity=2)
        cls.departure = timezone.now() + timedelta(days=2)
        cls.outbound = create_schedule(line=cls.line, train=cls.train, departure=cls.departure)
        cls.inbound = create_schedule(line=cls.line, train=cls.train, departure=cls.departure + timedelta(hours=3), direction="reverse")

    def book(self, **overrides):
        values = {"customer": self.customer, "schedule_id": self.outbound.pk, "origin_id": self.stations[0].pk,
                  "destination_id": self.stations[3].pk, "trip_type": "one_way", "passenger_type": "adult",
                  "passenger_name": "Test Traveller", "booking_token": uuid.uuid4()}
        values.update(overrides)
        return create_reservation(**values)

    def test_segment_fare_and_all_discounts(self):
        expected = {"adult": "12.00", "child": "9.00", "senior": "7.80", "disabled": "6.00"}
        for category, price in expected.items():
            self.assertEqual(discounted_fare(Decimal("12.00"), category), Decimal(price))
        booking = self.book(destination_id=self.stations[2].pk, passenger_type="senior")
        self.assertEqual(booking.total_fare, Decimal("5.20"))
        self.assertEqual(booking.tickets.get().fare, Decimal("5.20"))

    def test_round_trip_validates_and_prices_both_legs(self):
        booking = self.book(trip_type="round_trip", return_schedule_id=self.inbound.pk, passenger_type="child")
        self.assertEqual(booking.tickets.count(), 2)
        self.assertEqual(booking.total_fare, Decimal("18.00"))
        first, second = list(booking.tickets.all())
        self.assertEqual(second.origin_id, first.destination_id)
        self.assertEqual(second.destination_id, first.origin_id)
        self.assertGreater(second.departure, first.arrival)

    def test_return_must_be_same_line_opposite_direction_and_after_arrival(self):
        for invalid_return in [self.outbound.pk, None]:
            with self.assertRaises(ValidationError):
                self.book(trip_type="round_trip", return_schedule_id=invalid_return)
        too_early = create_schedule(line=self.line, train=self.train, departure=self.departure + timedelta(minutes=30), direction="reverse")
        with self.assertRaises(ValidationError):
            self.book(trip_type="round_trip", return_schedule_id=too_early.pk)
        other_line = Line.objects.create(name="Other line", base_fare=Decimal("10.00"))
        for index, station in enumerate(self.stations, 1):
            LineStop.objects.create(line=other_line, station=station, sequence=index, offset_minutes=(index - 1) * 20)
        wrong_line = create_schedule(line=other_line, train=self.train, departure=self.departure + timedelta(hours=4), direction="reverse")
        with self.assertRaises(ValidationError):
            self.book(trip_type="round_trip", return_schedule_id=wrong_line.pk)
        self.assertEqual(Reservation.objects.count(), 0)

    def test_invalid_journey_and_departed_journey_are_rejected(self):
        with self.assertRaises(ValidationError):
            self.book(origin_id=self.stations[3].pk, destination_id=self.stations[0].pk)
        with patch("bookings.services.timezone.now", return_value=self.departure + timedelta(minutes=1)):
            with self.assertRaises(ValidationError):
                self.book()
        self.assertFalse(Reservation.objects.exists())

    def test_failed_second_ticket_rolls_back_entire_reservation(self):
        original_create = Ticket.objects.create
        def fail_second(**kwargs):
            if kwargs["leg"] == 2:
                raise RuntimeError("Simulated ticket storage failure")
            return original_create(**kwargs)
        with patch("bookings.services.Ticket.objects.create", side_effect=fail_second):
            with self.assertRaises(RuntimeError):
                self.book(trip_type="round_trip", return_schedule_id=self.inbound.pk)
        self.assertFalse(Reservation.objects.exists())
        self.assertFalse(Ticket.objects.exists())

    def test_idempotent_token_creates_exactly_one_reservation(self):
        token = uuid.uuid4()
        first = self.book(booking_token=token)
        second = self.book(booking_token=token)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(Reservation.objects.count(), 1)
        self.assertEqual(Ticket.objects.count(), 1)
        with self.assertRaises(ValidationError):
            self.book(customer=self.other, booking_token=token)

    def test_capacity_and_cancellation_release(self):
        first = self.book()
        self.book(customer=self.other)
        with self.assertRaises(ValidationError):
            self.book()
        cancel_reservation(customer=self.customer, reservation_id=first.pk)
        self.assertEqual(self.book().status, "confirmed")

    def test_disjoint_segments_reuse_capacity(self):
        self.train.capacity = 1
        self.train.save()
        self.book(destination_id=self.stations[1].pk)
        self.book(origin_id=self.stations[1].pk, destination_id=self.stations[2].pk)
        self.book(origin_id=self.stations[2].pk)
        with self.assertRaises(ValidationError):
            self.book()

    def test_cancellation_requires_owner_and_future_departure(self):
        booking = self.book()
        with self.assertRaises(PermissionDenied):
            cancel_reservation(customer=self.other, reservation_id=booking.pk)
        with patch("bookings.models.timezone.now", return_value=self.departure):
            with self.assertRaises(ValidationError):
                cancel_reservation(customer=self.customer, reservation_id=booking.pk)
        booking.refresh_from_db()
        self.assertEqual(booking.status, "confirmed")

    def test_fare_in_post_is_ignored(self):
        self.client.force_login(self.customer)
        response = self.client.post(reverse("bookings:create"), {"schedule": self.outbound.pk,
            "origin": self.stations[0].pk, "destination": self.stations[3].pk,
            "booking_token": uuid.uuid4(), "trip_type": "one_way", "passenger_type": "adult",
            "passenger_name": "Test Traveller", "fare": "0.01", "total_fare": "0.01"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Reservation.objects.get().total_fare, Decimal("12.00"))

    def test_customer_ticket_access_and_post_only_cancel(self):
        booking = self.book()
        detail = reverse("bookings:detail", args=[booking.pk])
        cancel = reverse("bookings:cancel", args=[booking.pk])
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.post(cancel).status_code, 404)
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(cancel).status_code, 405)
        self.assertEqual(self.client.get(detail).status_code, 200)
        self.client.force_login(self.rep)
        self.assertEqual(self.client.get(reverse("bookings:list")).status_code, 403)

    def test_invalid_categories_are_rejected(self):
        with self.assertRaises(ValidationError):
            self.book(passenger_type="free")
        with self.assertRaises(ValidationError):
            self.book(trip_type="free")

    def test_demo_booking_seed_is_idempotent_and_includes_history(self):
        from io import StringIO
        call_command("seed_bookings", customer=self.customer.username, stdout=StringIO())
        self.assertEqual(Reservation.objects.count(), 8)
        self.assertEqual(Ticket.objects.count(), 10)
        self.assertTrue(Ticket.objects.filter(arrival__lt=timezone.now()).exists())
        self.assertTrue(Ticket.objects.filter(departure__gt=timezone.now()).exists())
        self.assertEqual(Reservation.objects.filter(status="cancelled").count(), 1)
        call_command("seed_bookings", customer=self.customer.username, stdout=StringIO())
        self.assertEqual(Reservation.objects.count(), 8)
        self.assertEqual(Ticket.objects.count(), 10)


class ConcurrentBookingTests(TransactionTestCase):
    @skipUnlessDBFeature("has_select_for_update")
    def test_two_customers_cannot_book_the_same_last_seat(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.db import connections

        users = [get_user_model().objects.create_user(username=f"concurrent{index}", email=f"concurrent{index}@example.test", password="StrongPassword123!", role="customer") for index in range(2)]
        origin = Station.objects.create(code="CONA", name="Concurrency A", city="A")
        destination = Station.objects.create(code="CONB", name="Concurrency B", city="B")
        line = Line.objects.create(name="One seat line", base_fare=Decimal("10.00"))
        LineStop.objects.create(line=line, station=origin, sequence=1, offset_minutes=0)
        LineStop.objects.create(line=line, station=destination, sequence=2, offset_minutes=30)
        train = Train.objects.create(number="ONE", name="One seat", capacity=1)
        schedule = create_schedule(line=line, train=train, departure=timezone.now() + timedelta(days=1))
        barrier = Barrier(2)

        def reserve(user_id):
            try:
                customer = get_user_model().objects.get(pk=user_id)
                barrier.wait(timeout=10)
                try:
                    create_reservation(customer=customer, schedule_id=schedule.pk, origin_id=origin.pk,
                                       destination_id=destination.pk, trip_type="one_way", passenger_type="adult",
                                       passenger_name=customer.username, booking_token=uuid.uuid4())
                    return "confirmed"
                except ValidationError:
                    return "full"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(reserve, [user.pk for user in users]))
        self.assertCountEqual(results, ["confirmed", "full"])
        self.assertEqual(Ticket.objects.count(), 1)
