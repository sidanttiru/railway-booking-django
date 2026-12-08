from django.contrib import messages
from django.contrib.auth import login
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .decorators import role_required
from .forms import RegistrationForm, RepresentativeForm
from .models import User


@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("trains:search")
    form = RegistrationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                user = form.save()
        except IntegrityError:
            form.add_error(None, "That username or email is already in use.")
        else:
            login(request, user)
            messages.success(request, "Your account is ready. Find your next journey.")
            return redirect("trains:search")
    return render(request, "accounts/register.html", {"form": form})


@role_required(User.Role.ADMIN)
def representatives(request):
    return render(request, "accounts/representatives.html", {
        "representatives": User.objects.filter(role=User.Role.REP, is_superuser=False).order_by("username"),
    })


@role_required(User.Role.ADMIN)
@require_http_methods(["GET", "POST"])
def representative_form(request, pk=None):
    representative = get_object_or_404(User, pk=pk, role=User.Role.REP, is_superuser=False) if pk else None
    form = RepresentativeForm(request.POST if request.method == "POST" else None, instance=representative)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError:
            form.add_error(None, "That username or email is already in use.")
        else:
            messages.success(request, "Representative updated." if pk else "Representative created.")
            return redirect("accounts:reps")
    return render(request, "accounts/representative_form.html", {
        "form": form, "representative": representative,
    })


@role_required(User.Role.ADMIN)
@require_http_methods(["GET", "POST"])
def representative_delete(request, pk):
    representative = get_object_or_404(User, pk=pk, role=User.Role.REP, is_superuser=False)
    if request.method == "POST":
        # Keep authorship of support replies and any other protected records intact.
        try:
            with transaction.atomic():
                representative.delete()
        except ProtectedError:
            representative.is_active = False
            representative.save(update_fields=["is_active"])
            messages.success(request, "Representative deactivated. Their historical records are preserved.")
        else:
            messages.success(request, "Representative deleted.")
        return redirect("accounts:reps")
    return render(request, "accounts/representative_delete.html", {"representative": representative})
