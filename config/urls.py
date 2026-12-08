from django.contrib import admin
from django.urls import include, path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('health/', views.health, name='health'),
    path('accounts/', include('accounts.urls')),
    path('trains/', include('trains.urls')),
    path('bookings/', include('bookings.urls')),
    path('support/', include('support.urls')),
    path('reports/', include('reports.urls')),
    path('system-admin/', admin.site.urls),
]
