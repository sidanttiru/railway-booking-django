from django.contrib import admin

from .models import Reservation, Ticket


class TicketInline(admin.TabularInline):
    model = Ticket
    extra = 0
    can_delete = False
    readonly_fields = ("schedule", "origin", "destination", "departure", "arrival", "fare", "leg", "origin_sequence", "destination_sequence")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ("reference", "customer", "passenger_name", "status", "total_fare", "created_at")
    list_filter = ("status", "trip_type", "passenger_type")
    search_fields = ("reference", "customer__username", "passenger_name")
    readonly_fields = tuple(field.name for field in Reservation._meta.fields)
    inlines = (TicketInline,)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
