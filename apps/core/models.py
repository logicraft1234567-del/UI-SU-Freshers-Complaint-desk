from django.conf import settings
from django.db import models
from django.utils import timezone


class SiteSetting(models.Model):
    """Single row. Everything UI'SU must supply officially lives here or in the content models below."""

    desk_email = models.EmailField(blank=True, help_text="Official Freshers Desk email address.")
    desk_phone = models.CharField(max_length=40, blank=True)
    office_location = models.CharField(max_length=200, blank=True, help_text="Where students can walk in.")
    office_hours = models.CharField(max_length=200, blank=True)
    monitoring_notice = models.TextField(
        default="This portal is not monitored around the clock. Complaints are read by volunteer student "
                "executives and replies can take time.",
        help_text="Shown wherever students are told how quickly to expect a reply.",
    )
    response_target = models.CharField(
        max_length=120, blank=True,
        help_text="Optional, only if UI'SU commits to it. E.g. 'within 3 working days'. Leave blank to show nothing.",
    )
    organisation_name = models.CharField(max_length=120, default="University of Ibadan Students' Union")
    retention_note = models.TextField(
        blank=True,
        help_text="How long complaints are kept and who can ask for deletion. Shown on the privacy notice.",
    )
    assistant_enabled = models.BooleanField(default=True)

    class Meta:
        verbose_name = "site settings"
        verbose_name_plural = "site settings"

    def __str__(self):
        return "Site settings"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class EmergencyContact(models.Model):
    name = models.CharField(max_length=100)
    phone = models.CharField(max_length=40)
    description = models.CharField(max_length=200, blank=True)
    available = models.CharField(max_length=100, blank=True, help_text="e.g. 24 hours")
    order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True, help_text="Only tick this once UI'SU has verified the number.")

    class Meta:
        ordering = ["order", "name"]

    def __str__(self):
        return f"{self.name} — {self.phone}"


class Announcement(models.Model):
    title = models.CharField(max_length=140)
    summary = models.CharField(max_length=240, blank=True)
    body = models.TextField()
    is_pinned = models.BooleanField(default=False)
    is_published = models.BooleanField(default=True)
    published_at = models.DateTimeField(default=timezone.now)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-is_pinned", "-published_at"]

    def __str__(self):
        return self.title

    @property
    def excerpt(self):
        return self.summary or (self.body[:160] + ("…" if len(self.body) > 160 else ""))


class GuideSection(models.Model):
    title = models.CharField(max_length=120)
    summary = models.CharField(max_length=200, blank=True)
    body = models.TextField(help_text="Plain text. Blank lines separate paragraphs; lines starting with '- ' become bullets.")
    order = models.PositiveSmallIntegerField(default=0)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "title"]

    def __str__(self):
        return self.title


class FAQ(models.Model):
    question = models.CharField(max_length=200)
    answer = models.TextField()
    order = models.PositiveSmallIntegerField(default=0)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "FAQ"

    def __str__(self):
        return self.question


class CampusLocation(models.Model):
    name = models.CharField(max_length=120)
    kind = models.CharField(max_length=60, blank=True, help_text="e.g. Hall of residence, Faculty, Clinic")
    description = models.CharField(max_length=240, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    order = models.PositiveSmallIntegerField(default=0)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "name"]

    def __str__(self):
        return self.name

    @property
    def has_coordinates(self):
        return self.latitude is not None and self.longitude is not None


class DirectoryEntry(models.Model):
    name = models.CharField(max_length=120, help_text="Office or person")
    group = models.CharField(max_length=60, blank=True, help_text="e.g. Students' Union, Health, Security")
    role = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=40, blank=True)
    email = models.EmailField(blank=True)
    note = models.CharField(max_length=200, blank=True)
    order = models.PositiveSmallIntegerField(default=0)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["group", "order", "name"]
        verbose_name_plural = "directory entries"

    def __str__(self):
        return self.name


class Feedback(models.Model):
    class Kind(models.TextChoices):
        PORTAL = "portal", "The portal"
        COMPLAINT = "complaint", "How my complaint was handled"
        IDEA = "idea", "An idea"
        OTHER = "other", "Something else"

    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.PORTAL)
    rating = models.PositiveSmallIntegerField(null=True, blank=True)
    message = models.TextField(max_length=2000)
    contact = models.CharField(max_length=120, blank=True, help_text="Optional — only if they want a reply.")
    created_at = models.DateTimeField(default=timezone.now)
    is_reviewed = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_kind_display()} ({self.created_at:%d %b})"
