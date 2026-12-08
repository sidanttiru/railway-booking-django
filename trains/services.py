from datetime import datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Line, Schedule, ScheduleStop, Train


def get_journey(schedule, origin, destination):
    """Authoritative stop times and segment fare shared by search and booking.

    Origin and destination may be Station instances or primary keys. A schedule
    snapshots its own stops, so later line changes cannot alter booked segments.
    """
    origin_id = getattr(origin, "pk", origin)
    destination_id = getattr(destination, "pk", destination)
    try:
        origin_id, destination_id = int(origin_id), int(destination_id)
    except (TypeError, ValueError):
        raise ValidationError("Choose valid origin and destination stations.")
    prefetched = getattr(schedule, "_prefetched_objects_cache", {}).get("stops")
    stops = list(prefetched) if prefetched is not None else list(schedule.stops.select_related("station"))
    stops.sort(key=lambda stop: stop.sequence)
    start = next((stop for stop in stops if stop.station_id == origin_id), None)
    end = next((stop for stop in stops if stop.station_id == destination_id), None)
    if not start or not end or start.sequence >= end.sequence or len(stops) < 2:
        raise ValidationError("This train does not serve those stations in that order.")
    count = sum(start.sequence < stop.sequence <= end.sequence for stop in stops)
    fare = (schedule.line.base_fare / Decimal(len(stops) - 1) * Decimal(count)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "schedule": schedule, "origin": start.station, "destination": end.station,
        "origin_stop": start, "destination_stop": end,
        "departure": start.departure, "arrival": end.arrival,
        "fare": fare, "base_fare": fare, "duration": end.arrival - start.departure,
        "stops_traveled": count, "stop_count": len(stops),
    }


def validate_line(line):
    stops = list(line.stops.select_related("station").order_by("sequence"))
    if len(stops) < 2:
        raise ValidationError("Add at least two ordered stops to this line before scheduling it.")
    if stops[0].offset_minutes != 0:
        raise ValidationError("The first line stop must start at minute zero.")
    if any(a.offset_minutes >= b.offset_minutes for a, b in zip(stops, stops[1:])):
        raise ValidationError("Line stop times must increase.")
    return stops


def rebuild_stops(schedule):
    """Called inside the schedule transaction after its row has been locked."""
    line_stops = validate_line(schedule.line)
    if schedule.direction == Schedule.Direction.REVERSE:
        last_offset = line_stops[-1].offset_minutes
        ordered = [(stop, last_offset - stop.offset_minutes) for stop in reversed(line_stops)]
    else:
        ordered = [(stop, stop.offset_minutes) for stop in line_stops]
    schedule.stops.all().delete()
    ScheduleStop.objects.bulk_create([
        ScheduleStop(schedule=schedule, station=stop.station, sequence=index,
                     arrival=schedule.departure + timedelta(minutes=offset),
                     departure=schedule.departure + timedelta(minutes=offset))
        for index, (stop, offset) in enumerate(ordered, 1)
    ])


@transaction.atomic
def create_schedule(*, line, train, departure, direction=Schedule.Direction.FORWARD, generated=False):
    line = Line.objects.select_for_update().get(pk=line.pk)
    validate_line(line)
    schedule = Schedule(line=line, train=train, departure=departure, direction=direction, generated=generated)
    schedule.full_clean()
    schedule.save()
    rebuild_stops(schedule)
    return schedule


def generate_schedules(days=15, start_date=None):
    """Generate a rolling fortnight idempotently. No startup/database hooks.

    Every active line receives outbound and inbound services at 06, 09, 12,
    15, 18 and 21 local time. Unique line/time/direction keys prevent duplicates.
    Schedules and stops are inserted in batches under one transaction per line.
    """
    days = max(15, min(int(days), 60))
    start_date = start_date or timezone.localdate()
    trains = list(Train.objects.order_by("pk"))
    if not trains:
        return 0
    created_count = 0
    for line_index, line in enumerate(Line.objects.filter(is_active=True).order_by("pk")):
        # Batch each line instead of opening hundreds of network transactions.
        # All schedule creators lock this row, making concurrent cron calls safe.
        with transaction.atomic():
            line = Line.objects.select_for_update().get(pk=line.pk)
            try:
                line_stops = validate_line(line)
            except ValidationError:
                continue
            start = timezone.make_aware(datetime.combine(start_date, time.min))
            end = timezone.make_aware(datetime.combine(start_date + timedelta(days=days), time.min))
            existing = set(line.schedules.filter(departure__gte=start, departure__lt=end).values_list("departure", "direction"))
            pending = []
            for day_offset in range(days):
                date = start_date + timedelta(days=day_offset)
                for hour in (6, 9, 12, 15, 18, 21):
                    for direction_index, direction in enumerate(Schedule.Direction.values):
                        departure = timezone.make_aware(datetime.combine(date, time(hour, 15 * direction_index)))
                        if (departure, direction) not in existing:
                            pending.append(Schedule(line=line, departure=departure, direction=direction,
                                train=trains[(line_index + direction_index) % len(trains)], generated=True))
            Schedule.objects.bulk_create(pending, batch_size=500)
            generated_stops = []
            for schedule in pending:
                ordered = list(reversed(line_stops)) if schedule.direction == Schedule.Direction.REVERSE else line_stops
                for index, stop in enumerate(ordered, 1):
                    offset = line_stops[-1].offset_minutes - stop.offset_minutes if schedule.direction == Schedule.Direction.REVERSE else stop.offset_minutes
                    stop_time = schedule.departure + timedelta(minutes=offset)
                    generated_stops.append(ScheduleStop(schedule=schedule, station=stop.station,
                        sequence=index, arrival=stop_time, departure=stop_time))
            ScheduleStop.objects.bulk_create(generated_stops, batch_size=1000)
            created_count += len(pending)
    return created_count
