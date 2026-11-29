import secrets

from django.conf import settings
from django.db import models

from apps.complaints.models import Category


# No 0/O/1/I so an ID read out over the phone or copied by hand isn't ambiguous.
ADMIN_ID_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def new_admin_id():
    while True:
        candidate = "ADM-" + "".join(secrets.choice(ADMIN_ID_ALPHABET) for _ in range(6))
        if not ExecProfile.objects.filter(admin_id=candidate).exists():
            return candidate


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
    admin_id = models.CharField(max_length=16, unique=True, null=True, blank=True, editable=False,
                                help_text="Generated automatically for administrators. Can be used to sign in.")

    def save(self, *args, **kwargs):
        if self.role == self.Role.ADMIN and not self.admin_id:
            self.admin_id = new_admin_id()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.get_role_display()})"
