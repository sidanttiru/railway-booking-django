import uuid
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from bookings.models import Reservation
from bookings.services import cancel_reservation, create_reservation
from trains.models import Line, LineStop, Station, Train
from trains.services import create_schedule


class ReportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create_user(username="administrator", email="admin@example.test", password="StrongPassword123!", role="admin")
        cls.rep = User.objects.create_user(username="representative", email="rep@example.test", password="StrongPassword123!", role="rep")
        cls.customer = User.objects.create_user(username="customer", email="customer@example.test", password="StrongPassword123!", role="customer")
        cls.origin = Station.objects.create(code="ORIG", name="Origin", city="Origin")
        cls.destination = Station.objects.create(code="DEST", name="Destination", city="Destination")
        cls.line = Line.objects.create(name="Revenue Line", base_fare=Decimal("20.00"))
        LineStop.objects.create(line=cls.line, station=cls.origin, sequence=1, offset_minutes=0)
        LineStop.objects.create(line=cls.line, station=cls.destination, sequence=2, offset_minutes=40)
        train = Train.objects.create(number="R1", name="Revenue train", capacity=10)
        cls.schedule = create_schedule(line=cls.line, train=train, departure=timezone.now() + timedelta(days=1))
        for category in ["adult", "child", "senior"]:
            create_reservation(customer=cls.customer, schedule_id=cls.schedule.pk, origin_id=cls.origin.pk,
                               destination_id=cls.destination.pk, trip_type="one_way", passenger_type=category,
                               passenger_name="Report Traveller", booking_token=uuid.uuid4())
        cancellation = create_reservation(customer=cls.customer, schedule_id=cls.schedule.pk, origin_id=cls.origin.pk,
                                         destination_id=cls.destination.pk, trip_type="one_way", passenger_type="adult",
                                         passenger_name="Cancelled Traveller", booking_token=uuid.uuid4())
        cancel_reservation(customer=cls.customer, reservation_id=cancellation.pk)

    def test_admin_revenue_and_rankings_exclude_cancelled(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("reports:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["totals"]["revenue"], Decimal("48.00"))
        self.assertEqual(response.context["totals"]["reservations"], 3)
        self.assertEqual(response.context["cancelled_count"], 1)
        self.assertEqual(response.context["lines"][0]["revenue"], Decimal("48.00"))
        self.assertEqual(response.context["best_customer"]["customer__username"], "customer")
        self.assertEqual(len(response.context["monthly"]), 1)

    def test_report_roles(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse("reports:dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("reports:roster")).status_code, 403)
        self.client.force_login(self.rep)
        self.assertEqual(self.client.get(reverse("reports:dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("reports:roster")).status_code, 200)

    def test_roster_filters_by_line_and_boarding_date(self):
        self.client.force_login(self.rep)
        day = timezone.localtime(self.schedule.departure).date().isoformat()
        response = self.client.get(reverse("reports:roster"), {"line": self.line.pk, "date": day})
        self.assertEqual(len(response.context["tickets"]), 3)
        self.assertNotContains(response, "Cancelled Traveller")
        response = self.client.get(reverse("reports:roster"), {"date": "2000-01-01"})
        self.assertEqual(len(response.context["tickets"]), 0)

    def test_bad_dates_show_validation_instead_of_crashing(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("reports:dashboard"), {"start": "2026-12-31", "end": "2026-01-01"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertEqual(response.context["totals"]["reservations"], 0)
        self.client.force_login(self.rep)
        response = self.client.get(reverse("reports:roster"), {"date": "not-a-date"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)

    def test_csv_exports(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("reports:dashboard"), {"export": "csv"})
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn(b"48.00", response.content)
        self.client.force_login(self.rep)
        response = self.client.get(reverse("reports:roster"), {"date": timezone.localtime(self.schedule.departure).date().isoformat(), "export": "csv"})
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertNotIn(b"Cancelled Traveller", response.content)

    def test_rankings_use_spending_for_customers_and_activity_for_lines(self):
        high_spender = get_user_model().objects.create_user(username="highspender", email="high@example.test", password="StrongPassword123!", role="customer")
        premium = Line.objects.create(name="Premium Line", base_fare=Decimal("100.00"))
        LineStop.objects.create(line=premium, station=self.origin, sequence=1, offset_minutes=0)
        LineStop.objects.create(line=premium, station=self.destination, sequence=2, offset_minutes=40)
        schedule = create_schedule(line=premium, train=self.schedule.train, departure=timezone.now() + timedelta(days=2))
        create_reservation(customer=high_spender, schedule_id=schedule.pk, origin_id=self.origin.pk,
                           destination_id=self.destination.pk, trip_type="one_way", passenger_type="adult",
                           passenger_name="High Spender", booking_token=uuid.uuid4())
        self.client.force_login(self.admin)
        response = self.client.get(reverse("reports:dashboard"))
        self.assertEqual(response.context["best_customer"]["customer__username"], "highspender")
        self.assertEqual(response.context["top_lines"][0]["schedule__line__name"], "Revenue Line")
