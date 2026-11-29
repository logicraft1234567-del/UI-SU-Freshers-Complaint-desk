import secrets
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from .storage import private_storage

# No I, L, O, 0 or 1: nothing to mistype when a reference is read off a phone.
REF_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
REF_LENGTH = 12


def generate_reference():
    """UD-XXXX-XXXX-XXXX from a CSPRNG (~59 bits). Not guessable or sequential."""
    while True:
        raw = "".join(secrets.choice(REF_ALPHABET) for _ in range(REF_LENGTH))
        ref = f"UD-{raw[:4]}-{raw[4:8]}-{raw[8:]}"
        if not Complaint.objects.filter(reference=ref).exists():
            return ref


def normalise_reference(value: str) -> str | None:
    """Accept 'ud abcd efgh jkmn', 'UD-ABCD-…' or the bare 12 characters."""
    cleaned = "".join(ch for ch in (value or "").upper() if ch.isalnum())
    if len(cleaned) == REF_LENGTH + 2 and cleaned.startswith("UD"):
        cleaned = cleaned[2:]
    if len(cleaned) != REF_LENGTH or any(ch not in REF_ALPHABET for ch in cleaned):
        return None
    return f"UD-{cleaned[:4]}-{cleaned[4:8]}-{cleaned[8:]}"


class Category(models.Model):
    ICONS = [
        ("home", "Home"), ("book", "Book"), ("wallet", "Wallet"), ("heart", "Heart"),
        ("shield", "Shield"), ("building", "Building"), ("users", "People"),
        ("message", "Message"), ("lock", "Lock"),
    ]
    name = models.CharField(max_length=80, unique=True)
    description = models.CharField(max_length=160, blank=True, help_text="One line shown under the name on the form.")
    icon = models.CharField(max_length=20, choices=ICONS, default="message")
    order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class Complaint(models.Model):
    class Urgency(models.TextChoices):
        ROUTINE = "routine", "Routine"
        URGENT = "urgent", "Urgent"
        EMERGENCY = "emergency", "Emergency"

    class Status(models.TextChoices):
        NEW = "new", "Received"
        IN_REVIEW = "in_review", "Under review"
        REFERRED = "referred", "Referred"
        AWAITING = "awaiting_student", "Waiting for your reply"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    OPEN_STATUSES = (Status.NEW, Status.IN_REVIEW, Status.REFERRED, Status.AWAITING)

    reference = models.CharField(max_length=20, unique=True, editable=False, default=generate_reference)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="complaints")
    subject = models.CharField(max_length=120)
    description = models.TextField(max_length=4000)
    location = models.CharField(max_length=160, blank=True)
    urgency = models.CharField(max_length=12, choices=Urgency.choices, default=Urgency.ROUTINE, db_index=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW, db_index=True)

    is_anonymous = models.BooleanField(default=True)
    contact_name = models.CharField(max_length=120, blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=30, blank=True)

    # Optional link to the student's own account so they can find the complaint later.
    # Never shown to executives. Deleting the account unlinks it (SET_NULL).
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="owned_complaints", editable=False
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_complaints"
    )

    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    activity_at = models.DateTimeField(default=timezone.now, db_index=True)
    last_student_activity_at = models.DateTimeField(default=timezone.now)
    first_response_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-activity_at"]
        indexes = [models.Index(fields=["status", "urgency"])]

    def __str__(self):
        return f"{self.reference} — {self.subject}"

    @property
    def is_open(self):
        return self.status in self.OPEN_STATUSES

    @property
    def student_can_reply(self):
        return self.status not in (self.Status.RESOLVED, self.Status.CLOSED)

    @property
    def is_priority(self):
        return self.is_open and self.urgency in (self.Urgency.EMERGENCY, self.Urgency.URGENT)

    @property
    def display_name(self):
        if self.is_anonymous:
            return "Anonymous"
        return self.contact_name or "Student"

    @property
    def step_index(self):
        if self.status == self.Status.NEW:
            return 0
        if self.status in (self.Status.RESOLVED, self.Status.CLOSED):
            return 2
        return 1

    def touch(self, student=False):
        now = timezone.now()
        self.activity_at = now
        if student:
            self.last_student_activity_at = now


class Message(models.Model):
    class Kind(models.TextChoices):
        STUDENT = "student", "Student"
        EXEC = "exec", "Reply to student"
        NOTE = "note", "Internal note"

    complaint = models.ForeignKey(Complaint, on_delete=models.CASCADE, related_name="messages")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    body = models.TextField(max_length=4000)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.get_kind_display()} on {self.complaint.reference}"


def evidence_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
    return f"evidence/{timezone.now():%Y/%m}/{uuid.uuid4().hex}.{ext}"


class Evidence(models.Model):
    complaint = models.ForeignKey(Complaint, on_delete=models.CASCADE, related_name="evidence")
    # New uploads are stored in the database (private, survives redeploys on hosts with
    # ephemeral disks such as Render). `file` is kept only for older local records.
    data = models.BinaryField(null=True, blank=True, editable=False)
    file = models.FileField(upload_to=evidence_path, storage=private_storage, blank=True, null=True)
    original_name = models.CharField(max_length=160)
    content_type = models.CharField(max_length=60)
    size = models.PositiveIntegerField()
    uploaded_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name_plural = "evidence"

    def __str__(self):
        return self.original_name

    @property
    def is_image(self):
        return self.content_type.startswith("image/")


class Activity(models.Model):
    """Audit trail. `public_text`, when set, also appears on the student's tracking timeline."""

    complaint = models.ForeignKey(Complaint, null=True, blank=True, on_delete=models.CASCADE, related_name="activities")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    verb = models.CharField(max_length=40)
    detail = models.CharField(max_length=400, blank=True)
    public_text = models.CharField(max_length=200, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)  # recorded for executives only, never students
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name_plural = "activity"

    def __str__(self):
        return f"{self.verb} ({self.created_at:%Y-%m-%d %H:%M})"


class ComplaintRead(models.Model):
    """When each executive last opened each complaint — drives unread badges."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    complaint = models.ForeignKey(Complaint, on_delete=models.CASCADE)
    seen_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = [("user", "complaint")]
