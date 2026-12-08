from django.urls import path

from . import views

app_name = "support"
urlpatterns = [
    path("", views.question_list, name="list"),
    path("new/", views.question_create, name="create"),
    path("<int:pk>/", views.question_detail, name="detail"),
    path("<int:pk>/reply/", views.reply, name="reply"),
]
