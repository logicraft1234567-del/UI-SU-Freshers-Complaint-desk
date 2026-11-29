from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin

from .models import ExecProfile

User = get_user_model()


class ExecProfileInline(admin.StackedInline):
    model = ExecProfile
    can_delete = False
    filter_horizontal = ("portfolio",)


admin.site.unregister(User)


@admin.register(User)
class ExecUserAdmin(UserAdmin):
    inlines = [ExecProfileInline]
    list_display = ("username", "get_full_name", "is_active", "is_staff", "last_login")
