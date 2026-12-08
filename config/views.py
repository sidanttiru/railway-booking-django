from django.db import connection
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from trains.models import Line, Station


@require_GET
def home(request):
    return render(request, 'home.html', {
        'stations': Station.objects.all(),
        'lines': Line.objects.filter(is_active=True),
        'today': timezone.localdate().isoformat(),
    })


@require_GET
@never_cache
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
        return JsonResponse({'status': 'ok', 'database': 'connected'})
    except Exception:
        return JsonResponse({'status': 'unavailable'}, status=503)
