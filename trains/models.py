from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class Station(models.Model):
    code = models.CharField(max_length=8, unique=True)
    name = models.CharField(max_length=120)
    city = models.CharField(max_length=100)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class Train(models.Model):
    number = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100)
    capacity = models.PositiveIntegerField(default=120, validators=[MinValueValidator(1)])

    class Meta:
        ordering = ["number"]
        constraints = [models.CheckConstraint(condition=models.Q(capacity__gte=1), name="train_positive_capacity")]

    def __str__(self):
        return f"{self.number} · {self.name}"


class Line(models.Model):
    name = models.CharField(max_length=100, unique=True)
    base_fare = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.CheckConstraint(condition=models.Q(base_fare__gt=0), name="line_positive_fare")]

    def __str__(self):
        return self.name


class LineStop(models.Model):
    line = models.ForeignKey(Line, on_delete=models.CASCADE, related_name="stops")
    station = models.ForeignKey(Station, on_delete=models.PROTECT, related_name="line_stops")
    sequence = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    offset_minutes = models.PositiveIntegerField(help_text="Minutes from the first station (first stop must be 0).")

    class Meta:
        ordering = ["sequence"]
        constraints = [
            models.UniqueConstraint(fields=["line", "sequence"], name="unique_line_stop_sequence"),
            models.UniqueConstraint(fields=["line", "station"], name="unique_line_station"),
            models.CheckConstraint(condition=models.Q(sequence__gte=1), name="line_stop_positive_sequence"),
        ]

    def clean(self):
        super().clean()
        if self.sequence == 1 and self.offset_minutes != 0:
            raise ValidationError({"offset_minutes": "The first stop must have an offset of zero."})
        previous = LineStop.objects.filter(line_id=self.line_id, sequence__lt=self.sequence).exclude(pk=self.pk).order_by("-sequence").first()
        following = LineStop.objects.filter(line_id=self.line_id, sequence__gt=self.sequence).exclude(pk=self.pk).order_by("sequence").first()
        if previous and self.offset_minutes <= previous.offset_minutes:
            raise ValidationError({"offset_minutes": "Stop times must increase along the line."})
        if following and self.offset_minutes >= following.offset_minutes:
            raise ValidationError({"offset_minutes": "Stop times must increase along the line."})

    def __str__(self):
        return f"{self.line}: {self.sequence}. {self.station.name}"


class Schedule(models.Model):
    class Direction(models.TextChoices):
        FORWARD = "forward", "Outbound"
        REVERSE = "reverse", "Inbound"

    line = models.ForeignKey(Line, on_delete=models.PROTECT, related_name="schedules")
    train = models.ForeignKey(Train, on_delete=models.PROTECT, related_name="schedules")
    departure = models.DateTimeField(db_index=True)
    direction = models.CharField(max_length=7, choices=Direction.choices, default=Direction.FORWARD)
    generated = models.BooleanField(default=False)

    class Meta:
        ordering = ["departure", "pk"]
        constraints = [models.UniqueConstraint(fields=["line", "departure", "direction"], name="unique_line_departure_direction")]
        indexes = [models.Index(fields=["line", "departure"], name="schedule_line_departure_idx")]

    @property
    def arrival(self):
        last = self.stops.order_by("-sequence").first()
        return last.arrival if last else self.departure

    def __str__(self):
        return f"{self.line} · {self.train.number} · {self.departure:%b %d %H:%M}"


class ScheduleStop(models.Model):
    schedule = models.ForeignKey(Schedule, on_delete=models.CASCADE, related_name="stops")
    station = models.ForeignKey(Station, on_delete=models.PROTECT, related_name="schedule_stops")
    sequence = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    arrival = models.DateTimeField()
    departure = models.DateTimeField()

    class Meta:
        ordering = ["sequence"]
        constraints = [
            models.UniqueConstraint(fields=["schedule", "sequence"], name="unique_schedule_stop_sequence"),
            models.UniqueConstraint(fields=["schedule", "station"], name="unique_schedule_station"),
            models.CheckConstraint(condition=models.Q(departure__gte=models.F("arrival")), name="stop_departure_after_arrival"),
        ]

    def __str__(self):
        return f"{self.station.name} · {self.departure:%H:%M}"
