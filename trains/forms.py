from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Count
from django.utils import timezone

from .models import Line, LineStop, Schedule, Station, Train


class SearchForm(forms.Form):
    origin = forms.ModelChoiceField(queryset=Station.objects.all(), empty_label="Choose origin")
    destination = forms.ModelChoiceField(queryset=Station.objects.all(), empty_label="Choose destination")
    date = forms.DateField(initial=timezone.localdate, widget=forms.DateInput(attrs={"type": "date"}))
    sort = forms.ChoiceField(required=False, choices=[("departure", "Departure time"), ("arrival", "Arrival time"), ("fare", "Lowest fare"), ("duration", "Shortest journey")])

    def clean(self):
        data = super().clean()
        if data.get("origin") and data.get("origin") == data.get("destination"):
            raise ValidationError("Choose different origin and destination stations.")
        return data


class ScheduleForm(forms.ModelForm):
    departure = forms.DateTimeField(
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"],
        widget=forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}),
        help_text="Eastern time (America/New_York).",
    )

    class Meta:
        model = Schedule
        fields = ["line", "train", "departure", "direction"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["line"].queryset = Line.objects.filter(is_active=True).annotate(stop_total=Count("stops")).filter(stop_total__gte=2)

    def clean_departure(self):
        value = self.cleaned_data["departure"]
        if value <= timezone.now():
            raise ValidationError("Schedule a departure in the future.")
        return value


class StationForm(forms.ModelForm):
    class Meta:
        model = Station
        fields = ["code", "name", "city"]

    def clean_code(self):
        return self.cleaned_data["code"].strip().upper()


class TrainForm(forms.ModelForm):
    class Meta:
        model = Train
        fields = ["number", "name", "capacity"]


class LineForm(forms.ModelForm):
    class Meta:
        model = Line
        fields = ["name", "base_fare", "is_active"]
        help_texts = {"base_fare": "Full-line adult fare in USD; segment fares are calculated automatically."}


class LineStopForm(forms.ModelForm):
    class Meta:
        model = LineStop
        fields = ["station", "sequence", "offset_minutes"]

    def __init__(self, *args, line, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.line = line
        self.fields["station"].queryset = Station.objects.exclude(line_stops__line=line)
        last = line.stops.order_by("-sequence").first()
        self.fields["sequence"].initial = last.sequence + 1 if last else 1
        self.fields["offset_minutes"].initial = last.offset_minutes + 15 if last else 0

    def clean_sequence(self):
        value = self.cleaned_data["sequence"]
        count = self.instance.line.stops.count()
        if value != count + 1:
            raise ValidationError(f"The next stop must have sequence {count + 1}.")
        return value
