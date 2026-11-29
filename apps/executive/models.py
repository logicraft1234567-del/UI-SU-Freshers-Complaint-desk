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


class AccessRequest(models.Model):
    """Someone asking for an executive account. Nothing is granted until an administrator approves it."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Declined"

    username = models.CharField(max_length=60)
    first_name = models.CharField(max_length=60)
    last_name = models.CharField(max_length=60)
    email = models.EmailField(blank=True)
    title = models.CharField(max_length=80, blank=True, help_text="Office they hold or say they hold.")
    message = models.CharField(max_length=300, blank=True)
    password_hash = models.CharField(max_length=256, editable=False)  # hashed on submit; never stored in plain text
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-requested_at"]

    def __str__(self):
        return f"{self.username} ({self.get_status_display()})"
