import hmac
from datetime import datetime, time, timedelta

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from accounts.decorators import role_required

from .forms import LineForm, LineStopForm, ScheduleForm, SearchForm, StationForm, TrainForm
from .models import Line, Schedule, Station, Train
from .services import generate_schedules, get_journey, rebuild_stops


def search(request):
    form = SearchForm(request.GET or None)
    journeys = []
    searched = bool(request.GET)
    if searched and form.is_valid():
        data = form.cleaned_data
        start = timezone.make_aware(datetime.combine(data["date"], time.min))
        end = timezone.make_aware(datetime.combine(data["date"] + timedelta(days=1), time.min))
        schedules = Schedule.objects.select_related("line", "train").filter(
            stops__station=data["origin"], stops__departure__gte=start,
            stops__departure__lt=end, line__is_active=True,
        ).prefetch_related("stops__station")
        for schedule in schedules:
            try:
                journey = get_journey(schedule, data["origin"], data["destination"])
                if journey["departure"] <= timezone.now():
                    continue
                journey["duration_minutes"] = int(journey["duration"].total_seconds() / 60)
                journeys.append(journey)
            except ValidationError:
                continue
        journeys.sort(key=lambda row: row[data.get("sort") or "departure"])
    return render(request, "trains/search.html", {
        "form": form, "journeys": journeys, "searched": searched,
        "station_count": Station.objects.count(), "line_count": Line.objects.filter(is_active=True).count(),
        "today": timezone.localdate(),
    })


def detail(request, pk):
    schedule = get_object_or_404(Schedule.objects.select_related("line", "train"), pk=pk)
    stops = list(schedule.stops.select_related("station"))
    journey = None
    if request.GET.get("origin") and request.GET.get("destination"):
        try:
            journey = get_journey(schedule, request.GET["origin"], request.GET["destination"])
        except ValidationError as error:
            messages.error(request, "; ".join(error.messages))
    return render(request, "trains/detail.html", {"schedule": schedule, "stops": stops, "journey": journey})


@role_required("rep")
def operations(request):
    schedules = Schedule.objects.select_related("line", "train").prefetch_related("stops__station").order_by("departure")
    if request.GET.get("date"):
        try:
            date = datetime.strptime(request.GET["date"], "%Y-%m-%d").date()
            schedules = schedules.filter(departure__date=date)
        except ValueError:
            messages.error(request, "Enter a valid date.")
    else:
        schedules = schedules.filter(departure__gte=timezone.now())
    if request.GET.get("line"):
        try:
            schedules = schedules.filter(line_id=int(request.GET["line"]))
        except ValueError:
            messages.error(request, "Choose a valid line.")
    page = Paginator(schedules, 30).get_page(request.GET.get("page"))
    return render(request, "trains/operations.html", {"page_obj": page, "lines": Line.objects.all(), "trains": Train.objects.all(), "stations": Station.objects.all()})


@role_required("rep")
@require_http_methods(["GET", "POST"])
def schedule_create(request):
    form = ScheduleForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                Line.objects.select_for_update().get(pk=form.cleaned_data["line"].pk)
                schedule = form.save()
                rebuild_stops(schedule)
            messages.success(request, "Schedule added.")
            return redirect("trains:detail", pk=schedule.pk)
        except ValidationError as error:
            form.add_error(None, error)
        except IntegrityError:
            form.add_error(None, "A schedule for this line, departure and direction was just added. Choose another departure.")
    return render(request, "trains/form.html", {"form": form, "title": "Add a schedule", "description": "Set a train, direction and departure. Stop times are calculated from the line.", "button": "Create schedule"})


@role_required("rep")
@require_http_methods(["GET", "POST"])
def schedule_edit(request, pk):
    with transaction.atomic():
        schedule = get_object_or_404(Schedule.objects.select_for_update(), pk=pk)
        if schedule.tickets.exists():
            messages.error(request, "This schedule has reservations and cannot be changed, including after cancellation.")
            return redirect("trains:operations")
        form = ScheduleForm(request.POST or None, instance=schedule)
        if request.method == "POST" and form.is_valid():
            try:
                Line.objects.select_for_update().get(pk=form.cleaned_data["line"].pk)
                schedule = form.save()
                rebuild_stops(schedule)
            except (ValidationError, IntegrityError) as error:
                # Mark rollback: even a failed stop rebuild must not save the edit.
                transaction.set_rollback(True)
                form.add_error(None, error if isinstance(error, ValidationError) else "Another schedule now uses this line, departure and direction. Choose another departure.")
            else:
                messages.success(request, "Schedule updated.")
                return redirect("trains:detail", pk=schedule.pk)
    return render(request, "trains/form.html", {"form": form, "title": "Edit schedule", "description": "Only schedules without reservations can be changed.", "button": "Save changes"})


@role_required("rep")
@require_http_methods(["GET", "POST"])
def schedule_delete(request, pk):
    with transaction.atomic():
        schedule = get_object_or_404(Schedule.objects.select_for_update(of=("self",)).select_related("line", "train"), pk=pk)
        if schedule.tickets.exists():
            messages.error(request, "This schedule has reservations and cannot be deleted, including after cancellation.")
            return redirect("trains:operations")
        if request.method == "POST":
            schedule.delete()
            messages.success(request, "Schedule deleted.")
            return redirect("trains:operations")
    return render(request, "trains/delete.html", {"schedule": schedule})


def _create_asset(request, form_class, title, description):
    form = form_class(request.POST or None)
    if request.method == "POST" and form.is_valid():
        item = form.save()
        messages.success(request, f"{title.removeprefix('Add ')} added.")
        if isinstance(item, Line):
            return redirect("trains:line_detail", pk=item.pk)
        return redirect("trains:operations")
    return render(request, "trains/form.html", {"form": form, "title": title, "description": description, "button": "Save"})


@role_required("rep")
@require_http_methods(["GET", "POST"])
def station_create(request):
    return _create_asset(request, StationForm, "Add station", "Add a station to the network, then include it in a line.")


@role_required("rep")
@require_http_methods(["GET", "POST"])
def train_create(request):
    return _create_asset(request, TrainForm, "Add train", "Set the train's seat capacity for reservation availability.")


@role_required("rep")
@require_http_methods(["GET", "POST"])
def line_create(request):
    return _create_asset(request, LineForm, "Add line", "Create a line, then add at least two stops in travel order.")


@require_GET
def line_detail(request, pk):
    line = get_object_or_404(Line, pk=pk)
    can_manage = request.user.is_authenticated and request.user.effective_role == "rep"
    return render(request, "trains/line.html", {
        "line": line, "stops": line.stops.select_related("station"),
        "form": LineStopForm(line=line) if can_manage else None,
        "locked": line.schedules.exists() if can_manage else True,
        "can_manage": can_manage,
    })


@role_required("rep")
@require_http_methods(["POST"])
def line_stop_add(request, pk):
    with transaction.atomic():
        line = get_object_or_404(Line.objects.select_for_update(), pk=pk)
        if line.schedules.exists():
            messages.error(request, "This line already has schedules. Create a new line for a different route.")
            return redirect("trains:line_detail", pk=pk)
        form = LineStopForm(request.POST, line=line)
        if form.is_valid():
            form.save()
            messages.success(request, "Stop added.")
            return redirect("trains:line_detail", pk=pk)
    return render(request, "trains/line.html", {"line": line, "stops": line.stops.select_related("station"), "form": form, "locked": False, "can_manage": True})


@role_required("rep")
def by_station(request):
    station = None
    stops = []
    date_text = request.GET.get("date", str(timezone.localdate()))
    if request.GET.get("station"):
        try:
            station = Station.objects.get(pk=int(request.GET["station"]))
            date = datetime.strptime(date_text, "%Y-%m-%d").date()
            stops = station.schedule_stops.select_related("schedule__line", "schedule__train").filter(departure__date=date).order_by("departure")
        except (ValueError, Station.DoesNotExist):
            messages.error(request, "Choose a valid station and date.")
    return render(request, "trains/by_station.html", {"stations": Station.objects.all(), "station": station, "stops": stops, "date": date_text})


@require_GET
def cron(request):
    secret = getattr(settings, "CRON_SECRET", "")
    expected = f"Bearer {secret}"
    provided = request.headers.get("Authorization", "")
    if not secret or not hmac.compare_digest(provided.encode(), expected.encode()):
        return JsonResponse({"error": "Unauthorized"}, status=401)
    count = generate_schedules(days=15)
    return JsonResponse({"ok": True, "created": count, "days_ahead": 14})
