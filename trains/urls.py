from django.urls import path

from . import views

app_name = "trains"
urlpatterns = [
    path("", views.search, name="search"),
    path("schedules/<int:pk>/", views.detail, name="detail"),
    path("operations/", views.operations, name="operations"),
    path("operations/schedules/add/", views.schedule_create, name="schedule_create"),
    path("operations/schedules/<int:pk>/edit/", views.schedule_edit, name="schedule_edit"),
    path("operations/schedules/<int:pk>/delete/", views.schedule_delete, name="schedule_delete"),
    path("operations/stations/add/", views.station_create, name="station_create"),
    path("operations/trains/add/", views.train_create, name="train_create"),
    path("operations/lines/add/", views.line_create, name="line_create"),
    path("operations/lines/<int:pk>/", views.line_detail, name="line_detail"),
    path("operations/lines/<int:pk>/stops/add/", views.line_stop_add, name="line_stop_add"),
    path("operations/by-station/", views.by_station, name="by_station"),
    path("cron/generate/", views.cron, name="cron"),
]
