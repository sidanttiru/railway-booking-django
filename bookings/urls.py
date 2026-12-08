from django.urls import path

from . import views

app_name = "bookings"
urlpatterns = [
    path("", views.booking_list, name="list"),
    path("new/", views.booking_create, name="create"),
    path("<uuid:pk>/", views.booking_detail, name="detail"),
    path("<uuid:pk>/cancel/", views.booking_cancel, name="cancel"),
]
