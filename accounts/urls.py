from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "accounts"
urlpatterns = [
    path("login/", auth_views.LoginView.as_view(template_name="accounts/login.html", redirect_authenticated_user=True), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("register/", views.register, name="register"),
    path("representatives/", views.representatives, name="reps"),
    path("representatives/new/", views.representative_form, name="rep_create"),
    path("representatives/<int:pk>/edit/", views.representative_form, name="rep_edit"),
    path("representatives/<int:pk>/delete/", views.representative_delete, name="rep_delete"),
]
