import csv
from decimal import Decimal

from django import forms
from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from accounts.decorators import role_required
from bookings.models import Reservation, Ticket
from trains.models import Line


class ReportPeriodForm(forms.Form):
    start = forms.DateField(required=False, label="Booked from", widget=forms.DateInput(attrs={"type": "date"}))
    end = forms.DateField(required=False, label="Booked through", widget=forms.DateInput(attrs={"type": "date"}))

    def clean(self):
        data = super().clean()
        if data.get("start") and data.get("end") and data["end"] < data["start"]:
            self.add_error("end", "End date must be on or after the start date.")
        return data


@role_required("admin")
def dashboard(request):
    form = ReportPeriodForm(request.GET or None)
    reservations = Reservation.objects.all()
    valid = not form.is_bound or form.is_valid()
    if form.is_bound and valid:
        if form.cleaned_data.get("start"):
            reservations = reservations.filter(created_at__date__gte=form.cleaned_data["start"])
        if form.cleaned_data.get("end"):
            reservations = reservations.filter(created_at__date__lte=form.cleaned_data["end"])
    if not valid:
        reservations = reservations.none()
    confirmed = reservations.filter(status=Reservation.Status.CONFIRMED)
    cancelled = reservations.filter(status=Reservation.Status.CANCELLED)
    tickets = Ticket.objects.filter(reservation__in=confirmed)
    monthly = list(confirmed.annotate(month=TruncMonth("created_at")).values("month").annotate(reservations=Count("pk"), revenue=Sum("total_fare")).order_by("-month"))
    lines = list(tickets.values("schedule__line_id", "schedule__line__name").annotate(reservations=Count("reservation", distinct=True), tickets=Count("pk"), revenue=Sum("fare")).order_by("-reservations", "-revenue", "schedule__line__name"))
    customers = list(confirmed.values("customer_id", "customer__username", "customer__first_name", "customer__last_name", "customer__email").annotate(reservations=Count("pk"), revenue=Sum("total_fare")).order_by("-revenue", "-reservations", "customer__username"))
    totals = confirmed.aggregate(revenue=Sum("total_fare"), reservations=Count("pk"))
    totals["revenue"] = totals["revenue"] or Decimal("0.00")
    context = {"form": form, "monthly": monthly, "lines": lines, "customers": customers,
               "best_customer": customers[0] if customers else None, "top_lines": lines[:5],
               "totals": totals, "cancelled_count": cancelled.count(), "ticket_count": tickets.count()}
    if request.GET.get("export") == "csv" and valid:
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="railway-sales-report.csv"'
        writer = csv.writer(response)
        writer.writerow(("Report", "Name", "Reservations", "Revenue USD"))
        for row in monthly:
            writer.writerow(("Month", row["month"].strftime("%Y-%m"), row["reservations"], f"{row['revenue']:.2f}"))
        for row in lines:
            writer.writerow(("Line", csv_safe(row["schedule__line__name"]), row["reservations"], f"{row['revenue']:.2f}"))
        for row in customers:
            writer.writerow(("Customer", csv_safe(row["customer__username"]), row["reservations"], f"{row['revenue']:.2f}"))
        return response
    return render(request, "reports/dashboard.html", context)


class RosterForm(forms.Form):
    line = forms.ModelChoiceField(queryset=Line.objects.all(), required=False, empty_label="All transit lines", label="Transit line")
    date = forms.DateField(label="Travel date", widget=forms.DateInput(attrs={"type": "date"}))


def csv_safe(value):
    value = str(value)
    return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


@role_required("rep")
def roster(request):
    data = request.GET.copy() if request.GET else {"date": timezone.localdate().isoformat()}
    form = RosterForm(data)
    tickets = Ticket.objects.none()
    if form.is_valid():
        tickets = Ticket.objects.filter(reservation__status=Reservation.Status.CONFIRMED,
                                        departure__date=form.cleaned_data["date"]).select_related("reservation__customer", "schedule__line", "schedule__train", "origin", "destination").order_by("departure", "schedule__line__name", "reservation__passenger_name")
        if form.cleaned_data["line"]:
            tickets = tickets.filter(schedule__line=form.cleaned_data["line"])
        if request.GET.get("export") == "csv":
            response = HttpResponse(content_type="text/csv")
            response["Content-Disposition"] = 'attachment; filename="railway-passenger-roster.csv"'
            writer = csv.writer(response)
            writer.writerow(("Reference", "Passenger", "Customer", "Line", "Train", "Origin", "Destination", "Departure", "Fare USD"))
            for ticket in tickets:
                writer.writerow((ticket.reservation.reference, csv_safe(ticket.reservation.passenger_name), csv_safe(ticket.reservation.customer.username), csv_safe(ticket.schedule.line.name), csv_safe(ticket.schedule.train.number), csv_safe(ticket.origin.name), csv_safe(ticket.destination.name), timezone.localtime(ticket.departure).isoformat(), ticket.fare))
            return response
    return render(request, "reports/roster.html", {"form": form, "tickets": tickets})
