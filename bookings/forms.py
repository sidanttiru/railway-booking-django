from django import forms
from django.core.exceptions import ValidationError

from trains.models import Schedule
from trains.services import get_journey

from .models import Reservation


class BookingForm(forms.Form):
    schedule = forms.IntegerField(widget=forms.HiddenInput)
    origin = forms.IntegerField(widget=forms.HiddenInput)
    destination = forms.IntegerField(widget=forms.HiddenInput)
    booking_token = forms.UUIDField(widget=forms.HiddenInput)
    trip_type = forms.ChoiceField(choices=Reservation.TripType.choices, label="Journey type")
    passenger_name = forms.CharField(max_length=120, label="Passenger name")
    passenger_type = forms.ChoiceField(choices=Reservation.PassengerType.choices, label="Passenger category")
    return_schedule = forms.ChoiceField(required=False, label="Return departure", help_text="Required for a round trip. Returns travel on the same line, after your arrival.")

    def __init__(self, *args, outbound=None, journey=None, **kwargs):
        super().__init__(*args, **kwargs)
        choices = [("", "Select a return departure")]
        self.return_fares = {}
        if outbound and journey:
            schedules = Schedule.objects.filter(
                line=outbound.line,
                stops__station_id=journey["destination_stop"].station_id,
                stops__departure__gt=journey["arrival"],
            ).exclude(direction=outbound.direction).select_related("train", "line").prefetch_related("stops__station").order_by("departure")
            for schedule in schedules:
                try:
                    reverse = get_journey(schedule, journey["destination_stop"].station_id, journey["origin_stop"].station_id)
                except ValidationError:
                    continue
                if reverse["departure"] > journey["arrival"]:
                    from django.utils import timezone
                    label = f"{timezone.localtime(reverse['departure']):%a, %b %d at %I:%M %p} - Train {schedule.train.number} - ${reverse['fare']:.2f} before discount"
                    choices.append((str(schedule.pk), label))
                    self.return_fares[str(schedule.pk)] = str(reverse["fare"])
        self.fields["return_schedule"].choices = choices

    def clean(self):
        data = super().clean()
        if data.get("trip_type") == Reservation.TripType.ROUND_TRIP and not data.get("return_schedule"):
            self.add_error("return_schedule", "Choose your return departure.")
        return data
