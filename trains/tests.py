from datetime import datetime, time, timedelta
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from bookings.models import Reservation, Ticket

from .models import Line, LineStop, Schedule, Station, Train
from .services import create_schedule, generate_schedules, get_journey


class RailwayTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.stations = [Station.objects.create(code=f"S{n}", name=f"Station {n}", city="Test City") for n in range(3)]
        cls.line = Line.objects.create(name="Test Line", base_fare=Decimal("15.00"))
        for index, station in enumerate(cls.stations, 1):
            LineStop.objects.create(line=cls.line, station=station, sequence=index, offset_minutes=(index - 1) * 20)
        cls.train = Train.objects.create(number="T01", name="Test Express", capacity=2)
        cls.day = timezone.localdate() + timedelta(days=1)
        cls.departure = timezone.make_aware(datetime.combine(cls.day, time(9)))
        cls.schedule = create_schedule(line=cls.line, train=cls.train, departure=cls.departure)
        cls.reverse_schedule = create_schedule(line=cls.line, train=cls.train, departure=cls.departure + timedelta(hours=2), direction="reverse")
        users = get_user_model()
        cls.rep = users.objects.create_user("testrep", "rep@example.test", "LongPassword123!", role="rep")
        cls.customer = users.objects.create_user("testcustomer", "customer@example.test", "LongPassword123!", role="customer")

    def test_segment_fare_uses_server_side_stop_count(self):
        segment = get_journey(self.schedule, self.stations[0], self.stations[1])
        self.assertEqual(segment["fare"], Decimal("7.50"))
        self.assertEqual(segment["arrival"], self.departure + timedelta(minutes=20))
        self.assertEqual(segment["stops_traveled"], 1)
        self.assertEqual(get_journey(self.schedule, self.stations[0], self.stations[2])["fare"], Decimal("15.00"))

    def test_invalid_segments_are_rejected(self):
        for start, end in [(self.stations[1], self.stations[0]), (self.stations[0], self.stations[0]), ("bad", self.stations[1]), (self.stations[0], 9999)]:
            with self.subTest(start=start, end=end), self.assertRaises(ValidationError):
                get_journey(self.schedule, start, end)

    def test_reverse_timetable_preserves_journey_times(self):
        journey = get_journey(self.reverse_schedule, self.stations[2], self.stations[0])
        self.assertEqual(journey["departure"], self.reverse_schedule.departure)
        self.assertEqual(journey["duration"], timedelta(minutes=40))
        with self.assertRaises(ValidationError):
            get_journey(self.reverse_schedule, self.stations[0], self.stations[2])

    def test_search_filters_station_order_and_boarding_date(self):
        response = self.client.get(reverse("trains:search"), {"origin": self.stations[0].pk, "destination": self.stations[2].pk, "date": self.day.isoformat(), "sort": "fare"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([journey["schedule"].pk for journey in response.context["journeys"]], [self.schedule.pk])
        wrong_day = self.client.get(reverse("trains:search"), {"origin": self.stations[0].pk, "destination": self.stations[2].pk, "date": (self.day + timedelta(days=1)).isoformat()})
        self.assertEqual(wrong_day.context["journeys"], [])

    def test_search_uses_boarding_time_for_overnight_train(self):
        night = create_schedule(line=self.line, train=self.train,
            departure=timezone.make_aware(datetime.combine(self.day, time(23, 50))))
        response = self.client.get(reverse("trains:search"), {"origin": self.stations[1].pk, "destination": self.stations[2].pk, "date": (self.day + timedelta(days=1)).isoformat()})
        self.assertEqual([journey["schedule"].pk for journey in response.context["journeys"]], [night.pk])

    def test_public_line_detail_is_read_only(self):
        response = self.client.get(reverse("trains:line_detail", args=[self.line.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Line")
        self.assertNotContains(response, "Add the next stop")

    def test_prefetched_journey_avoids_per_train_database_queries(self):
        schedule = Schedule.objects.select_related("line").prefetch_related("stops__station").get(pk=self.schedule.pk)
        with self.assertNumQueries(0):
            self.assertEqual(get_journey(schedule, self.stations[0], self.stations[2])["fare"], Decimal("15.00"))

    def test_customers_cannot_change_schedules(self):
        self.client.force_login(self.customer)
        response = self.client.post(reverse("trains:schedule_delete", args=[self.schedule.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Schedule.objects.filter(pk=self.schedule.pk).exists())

    def test_schedule_edit_and_delete_blocked_even_for_cancelled_ticket(self):
        reservation = Reservation.objects.create(customer=self.customer, trip_type="one_way", passenger_type="adult", passenger_name="Test Person", total_fare=Decimal("7.50"), booking_token=uuid4(), status="cancelled")
        Ticket.objects.create(reservation=reservation, schedule=self.schedule, origin=self.stations[0], destination=self.stations[1], departure=self.departure, arrival=self.departure + timedelta(minutes=20), fare=Decimal("7.50"), origin_sequence=1, destination_sequence=2)
        self.client.force_login(self.rep)
        for name in ["schedule_edit", "schedule_delete"]:
            response = self.client.post(reverse(f"trains:{name}", args=[self.schedule.pk]), {"line": self.line.pk, "train": self.train.pk, "departure": (self.departure + timedelta(hours=5)).strftime("%Y-%m-%dT%H:%M"), "direction": "forward"})
            self.assertRedirects(response, reverse("trains:operations"))
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.departure, self.departure)

    def test_schedule_edit_rolls_back_if_stop_generation_fails(self):
        self.client.force_login(self.rep)
        with patch("trains.views.rebuild_stops", side_effect=ValidationError("Cannot build stops")):
            response = self.client.post(reverse("trains:schedule_edit", args=[self.schedule.pk]), {"line": self.line.pk, "train": self.train.pk, "departure": (self.departure + timedelta(hours=5)).strftime("%Y-%m-%dT%H:%M"), "direction": "forward"})
        self.assertEqual(response.status_code, 200)
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.departure, self.departure)
        self.assertEqual(self.schedule.stops.count(), 3)

    def test_concurrent_schedule_key_conflicts_are_form_errors(self):
        self.client.force_login(self.rep)
        for name in ["schedule_create", "schedule_edit"]:
            url = reverse(f"trains:{name}", args=[self.schedule.pk] if name == "schedule_edit" else [])
            with self.subTest(view=name), patch("trains.forms.ScheduleForm.save", side_effect=IntegrityError("duplicate timetable key")):
                response = self.client.post(url, {"line": self.line.pk, "train": self.train.pk,
                    "departure": (self.departure + timedelta(hours=5)).strftime("%Y-%m-%dT%H:%M"), "direction": "forward"})
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Choose another departure")
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.departure, self.departure)
        self.assertEqual(Schedule.objects.count(), 2)

    def test_schedule_delete_requires_post(self):
        self.client.force_login(self.rep)
        response = self.client.get(reverse("trains:schedule_delete", args=[self.schedule.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Schedule.objects.filter(pk=self.schedule.pk).exists())
        self.client.post(reverse("trains:schedule_delete", args=[self.schedule.pk]))
        self.assertFalse(Schedule.objects.filter(pk=self.schedule.pk).exists())

    def test_route_cannot_be_extended_after_timetable_exists(self):
        self.client.force_login(self.rep)
        response = self.client.post(reverse("trains:line_stop_add", args=[self.line.pk]), {"station": self.stations[0].pk, "sequence": 4, "offset_minutes": 90})
        self.assertRedirects(response, reverse("trains:line_detail", args=[self.line.pk]))
        self.assertEqual(self.line.stops.count(), 3)

    @override_settings(CRON_SECRET="private-test-secret")
    def test_cron_rejects_missing_or_invalid_authorization(self):
        for header in ["", "Bearer wrong-secret"]:
            response = self.client.get(reverse("trains:cron"), HTTP_AUTHORIZATION=header)
            self.assertEqual(response.status_code, 401)
        with patch("trains.views.generate_schedules", return_value=7) as generate:
            response = self.client.get(reverse("trains:cron"), HTTP_AUTHORIZATION="Bearer private-test-secret")
            self.assertEqual(response.json(), {"ok": True, "created": 7, "days_ahead": 14})
            generate.assert_called_once_with(days=15)

    @override_settings(CRON_SECRET="")
    def test_cron_never_accepts_an_unconfigured_secret(self):
        self.assertEqual(self.client.get(reverse("trains:cron"), HTTP_AUTHORIZATION="Bearer ").status_code, 401)

    def test_generated_timetable_is_idempotent_and_reaches_14_days_ahead(self):
        start = self.day + timedelta(days=5)
        count = generate_schedules(start_date=start)
        self.assertEqual(count, 15 * 6 * 2)
        self.assertEqual(generate_schedules(start_date=start), 0)
        self.assertEqual(Schedule.objects.filter(generated=True).count(), count)
        self.assertEqual(Schedule.objects.filter(generated=True).order_by("-departure").first().departure.astimezone(timezone.get_current_timezone()).date(), start + timedelta(days=14))
        self.assertTrue(all(schedule.stops.count() == 3 for schedule in Schedule.objects.filter(generated=True)))
