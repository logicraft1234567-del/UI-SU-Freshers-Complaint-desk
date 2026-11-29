from django.conf import settings
from django.db import models

from apps.complaints.models import Category


class ExecProfile(models.Model):
    class Role(models.TextChoices):
        ADMIN = "admin", "Administrator"
        LEAD = "lead", "Lead executive"
        OFFICER = "officer", "Officer"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="exec_profile")
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.OFFICER)
    title = models.CharField(max_length=80, blank=True, help_text="Office held, e.g. the position name shown to colleagues.")
    portfolio = models.ManyToManyField(
        Category, blank=True, related_name="officers",
        help_text="Officers automatically see complaints in these categories. Leads and administrators see everything.",
    )
    must_change_password = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.get_role_display()})"
