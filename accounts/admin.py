from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class RailwayUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("Railway role", {"fields": ("role",)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("Railway account", {"fields": ("email", "role")}),)
    list_display = ("username", "email", "role", "is_active")
    list_filter = UserAdmin.list_filter + ("role",)
