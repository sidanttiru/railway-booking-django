"""The sole write path for bookings; never accepts a price from a browser."""
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from trains.models import Schedule
from trains.services import get_journey

from .models import Reservation, Ticket


DISCOUNTS = {"adult": Decimal("0"), "child": Decimal("0.25"), "senior": Decimal("0.35"), "disabled": Decimal("0.50")}


def discounted_fare(fare, passenger_type):
    if passenger_type not in DISCOUNTS:
        raise ValidationError("Choose a valid passenger category.")
    return (Decimal(fare) * (1 - DISCOUNTS[passenger_type])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _check_capacity(schedule, journey):
    """Capacity applies to each occupied segment, so disjoint seats can be reused."""
    start = journey["origin_stop"].sequence
    end = journey["destination_stop"].sequence
    occupied = list(Ticket.objects.filter(
        schedule=schedule,
        reservation__status=Reservation.Status.CONFIRMED,
        origin_sequence__lt=end,
        destination_sequence__gt=start,
    ).values_list("origin_sequence", "destination_sequence"))
    for segment in range(start, end):
        if sum(1 for first, last in occupied if first <= segment < last) >= schedule.train.capacity:
            raise ValidationError("This train is full for part of your journey. Please choose another departure.")


@transaction.atomic
def create_reservation(*, customer, schedule_id, origin_id, destination_id, trip_type,
                       passenger_type, passenger_name, booking_token, return_schedule_id=None):
    if not customer.is_authenticated or customer.role != "customer":
        raise PermissionDenied("Only customers can book tickets.")
    # Serialize retry requests for one customer, then lock schedules in stable order.
    get_user_model().objects.select_for_update().get(pk=customer.pk)
    try:
        token = UUID(str(booking_token))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError("Your booking session is invalid. Open the booking form again.")
    existing = Reservation.objects.filter(booking_token=token).first()
    if existing:
        if existing.customer_id != customer.pk:
            raise ValidationError("Your booking session is invalid. Open the booking form again.")
        return existing
    if trip_type not in Reservation.TripType.values:
        raise ValidationError("Choose a valid journey type.")
    if passenger_type not in DISCOUNTS:
        raise ValidationError("Choose a valid passenger category.")
    passenger_name = str(passenger_name).strip()
    if not passenger_name or len(passenger_name) > 120:
        raise ValidationError("Enter the passenger's name (up to 120 characters).")
    try:
        schedule_id = int(schedule_id)
        return_schedule_id = int(return_schedule_id) if return_schedule_id else None
        origin_id, destination_id = int(origin_id), int(destination_id)
    except (ValueError, TypeError):
        raise ValidationError("Choose a valid train and stations.")
    ids = {schedule_id}
    if trip_type == Reservation.TripType.ROUND_TRIP:
        if not return_schedule_id:
            raise ValidationError("Choose a return departure for a round trip.")
        ids.add(return_schedule_id)
    schedules = {s.pk: s for s in Schedule.objects.select_for_update(of=("self",)).select_related("line", "train").filter(pk__in=ids).order_by("pk")}
    if len(schedules) != len(ids):
        raise ValidationError("A selected departure is no longer available.")
    outbound = schedules[schedule_id]
    if not outbound.line.is_active:
        raise ValidationError("This transit line is not accepting bookings.")
    journey = get_journey(outbound, origin_id, destination_id)
    if journey["departure"] <= timezone.now():
        raise ValidationError("This departure has already left. Choose a future train.")
    legs = [(outbound, journey)]
    if trip_type == Reservation.TripType.ROUND_TRIP:
        inbound = schedules[return_schedule_id]
        if inbound.line_id != outbound.line_id or inbound.direction == outbound.direction:
            raise ValidationError("The return must travel in the opposite direction on the same transit line.")
        reverse = get_journey(inbound, destination_id, origin_id)
        if reverse["departure"] <= journey["arrival"]:
            raise ValidationError("The return must depart after the outbound train arrives.")
        legs.append((inbound, reverse))
    for schedule, leg in legs:
        _check_capacity(schedule, leg)
    fares = [discounted_fare(leg["fare"], passenger_type) for _, leg in legs]
    try:
        with transaction.atomic():
            reservation = Reservation.objects.create(
                customer=customer, trip_type=trip_type, passenger_type=passenger_type,
                passenger_name=passenger_name, total_fare=sum(fares, Decimal("0.00")), booking_token=token,
            )
    except IntegrityError:
        # A deliberately shared token from different customers can race; expose a
        # form error without leaking the other customer's booking or a DB error.
        raise ValidationError("Your booking session is invalid. Open the booking form again.")
    for index, ((schedule, leg), fare) in enumerate(zip(legs, fares), start=1):
        Ticket.objects.create(
            reservation=reservation, schedule=schedule,
            origin=leg["origin_stop"].station, destination=leg["destination_stop"].station,
            departure=leg["departure"], arrival=leg["arrival"], fare=fare,
            origin_sequence=leg["origin_stop"].sequence,
            destination_sequence=leg["destination_stop"].sequence, leg=index,
        )
    return reservation


@transaction.atomic
def cancel_reservation(*, customer, reservation_id):
    reservation = Reservation.objects.select_for_update().get(pk=reservation_id)
    if reservation.customer_id != customer.pk:
        raise PermissionDenied("You can only cancel your own reservation.")
    if not reservation.can_cancel:
        raise ValidationError("Only confirmed trips that have not departed can be cancelled.")
    reservation.status = Reservation.Status.CANCELLED
    reservation.cancelled_at = timezone.now()
    reservation.save(update_fields=("status", "cancelled_at"))
    return reservation
