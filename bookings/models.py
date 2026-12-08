import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


def reservation_reference():
    return "RB-" + uuid.uuid4().hex[:12].upper()


class Reservation(models.Model):
    class Status(models.TextChoices):
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"

    class TripType(models.TextChoices):
        ONE_WAY = "one_way", "One way"
        ROUND_TRIP = "round_trip", "Round trip"

    class PassengerType(models.TextChoices):
        ADULT = "adult", "Adult"
        CHILD = "child", "Child (25% discount)"
        SENIOR = "senior", "Senior (35% discount)"
        DISABLED = "disabled", "Disabled (50% discount)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference = models.CharField(max_length=20, unique=True, default=reservation_reference, editable=False)
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="reservations")
    trip_type = models.CharField(max_length=12, choices=TripType.choices)
    passenger_type = models.CharField(max_length=12, choices=PassengerType.choices)
    passenger_name = models.CharField(max_length=120)
    total_fare = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.CONFIRMED)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    cancelled_at = models.DateTimeField(null=True, blank=True, editable=False)
    booking_token = models.UUIDField(unique=True, editable=False)

    class Meta:
        ordering = ("-created_at",)
        constraints = [models.CheckConstraint(condition=models.Q(total_fare__gte=0), name="reservation_nonnegative_fare")]

    def __str__(self):
        return self.reference

    @property
    def first_departure(self):
        return min((ticket.departure for ticket in self.tickets.all()), default=None)

    @property
    def last_arrival(self):
        return max((ticket.arrival for ticket in self.tickets.all()), default=None)

    @property
    def can_cancel(self):
        departure = self.first_departure
        return self.status == self.Status.CONFIRMED and departure is not None and departure > timezone.now()


class Ticket(models.Model):
    reservation = models.ForeignKey(Reservation, on_delete=models.CASCADE, related_name="tickets")
    schedule = models.ForeignKey("trains.Schedule", on_delete=models.PROTECT, related_name="tickets")
    origin = models.ForeignKey("trains.Station", on_delete=models.PROTECT, related_name="departing_tickets")
    destination = models.ForeignKey("trains.Station", on_delete=models.PROTECT, related_name="arriving_tickets")
    departure = models.DateTimeField()
    arrival = models.DateTimeField()
    fare = models.DecimalField(max_digits=10, decimal_places=2)
    origin_sequence = models.PositiveIntegerField()
    destination_sequence = models.PositiveIntegerField()
    leg = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ("leg", "departure")
        constraints = [
            models.UniqueConstraint(fields=("reservation", "leg"), name="one_ticket_per_booking_leg"),
            models.CheckConstraint(condition=models.Q(arrival__gt=models.F("departure")), name="ticket_arrives_after_departure"),
            models.CheckConstraint(condition=models.Q(destination_sequence__gt=models.F("origin_sequence")), name="ticket_forward_stop_sequence"),
            models.CheckConstraint(condition=models.Q(fare__gte=0), name="ticket_nonnegative_fare"),
        ]

    def __str__(self):
        return f"{self.reservation.reference}: {self.origin} to {self.destination}"
