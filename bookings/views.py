import uuid

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Max
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from trains.models import Schedule
from trains.services import get_journey

from .forms import BookingForm
from .models import Reservation
from .services import cancel_reservation, create_reservation


@role_required("customer")
def booking_list(request):
    reservations = Reservation.objects.filter(customer=request.user).prefetch_related("tickets__origin", "tickets__destination", "tickets__schedule__line").annotate(final_arrival=Max("tickets__arrival"))
    current, past, cancelled = [], [], []
    now = timezone.now()
    for reservation in reservations:
        if reservation.status == Reservation.Status.CANCELLED:
            cancelled.append(reservation)
        elif reservation.final_arrival and reservation.final_arrival >= now:
            current.append(reservation)
        else:
            past.append(reservation)
    return render(request, "bookings/list.html", {"current": current, "past": past, "cancelled": cancelled})


@role_required("customer")
def booking_create(request):
    params = request.POST if request.method == "POST" else request.GET
    try:
        schedule_id = int(params.get("schedule", ""))
        origin_id = int(params.get("origin", ""))
        destination_id = int(params.get("destination", ""))
    except (ValueError, TypeError):
        messages.info(request, "Search for a journey and choose a departure to book.")
        return redirect("trains:search")
    outbound = get_object_or_404(Schedule.objects.select_related("train", "line").prefetch_related("stops__station"), pk=schedule_id)
    try:
        journey = get_journey(outbound, origin_id, destination_id)
    except ValidationError:
        raise Http404("The selected stations are not a valid journey on this train.")
    initial = {"schedule": schedule_id, "origin": origin_id, "destination": destination_id,
               "booking_token": uuid.uuid4(), "trip_type": "one_way", "passenger_type": "adult",
               "passenger_name": request.user.get_full_name() or request.user.username}
    form = BookingForm(request.POST or None, initial=initial, outbound=outbound, journey=journey)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            reservation = create_reservation(
                customer=request.user, schedule_id=data["schedule"], origin_id=data["origin"],
                destination_id=data["destination"], trip_type=data["trip_type"], passenger_type=data["passenger_type"],
                passenger_name=data["passenger_name"], booking_token=data["booking_token"], return_schedule_id=data.get("return_schedule"),
            )
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            if reservation.status == Reservation.Status.CONFIRMED:
                messages.success(request, f"Reservation {reservation.reference} is confirmed.")
            else:
                messages.info(request, f"Reservation {reservation.reference} was already cancelled. Start a new booking to travel again.")
            return redirect("bookings:detail", pk=reservation.pk)
    return render(request, "bookings/create.html", {"form": form, "outbound": outbound, "journey": journey})


@role_required("customer")
def booking_detail(request, pk):
    reservation = get_object_or_404(Reservation.objects.prefetch_related("tickets__origin", "tickets__destination", "tickets__schedule__line", "tickets__schedule__train"), pk=pk, customer=request.user)
    return render(request, "bookings/detail.html", {"reservation": reservation})


@role_required("customer")
@require_POST
def booking_cancel(request, pk):
    get_object_or_404(Reservation, pk=pk, customer=request.user)
    try:
        cancel_reservation(customer=request.user, reservation_id=pk)
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    else:
        messages.success(request, "Your reservation has been cancelled and its seats released.")
    return redirect("bookings:detail", pk=pk)
