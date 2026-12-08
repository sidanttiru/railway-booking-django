from django.contrib import admin

from .models import Line, LineStop, Schedule, ScheduleStop, Station, Train


class LineStopInline(admin.TabularInline):
    model = LineStop
    extra = 0


@admin.register(Line)
class LineAdmin(admin.ModelAdmin):
    list_display = ["name", "base_fare", "is_active"]
    inlines = [LineStopInline]


@admin.register(Station)
class StationAdmin(admin.ModelAdmin):
    list_display = ["code", "name", "city"]
    search_fields = ["code", "name", "city"]


@admin.register(Train)
class TrainAdmin(admin.ModelAdmin):
    list_display = ["number", "name", "capacity"]


# Timetable records are intentionally read-only in Django admin. Representatives
# use the operations views, which apply row locks and reservation protection.
@admin.register(Schedule)
class ScheduleAdmin(admin.ModelAdmin):
    list_display = ["line", "train", "departure", "direction"]
    list_filter = ["line", "direction"]
    readonly_fields = ["line", "train", "departure", "direction", "generated"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ScheduleStop)
class ScheduleStopAdmin(admin.ModelAdmin):
    list_display = ["schedule", "station", "sequence", "departure"]
    readonly_fields = ["schedule", "station", "sequence", "arrival", "departure"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
