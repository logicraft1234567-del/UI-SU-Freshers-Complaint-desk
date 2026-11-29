"""Business logic shared by the public site and the executive portal."""
import io
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db.models import BooleanField, Case, F, OuterRef, Q, Subquery, Value, When, IntegerField
from django.utils import timezone

from .models import Activity, Complaint, ComplaintRead, Evidence, Message

ALLOWED_TYPES = {
    "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
    "webp": "image/webp", "pdf": "application/pdf",
}


def _sniff(head: bytes):
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    if head.startswith(b"%PDF"):
        return "application/pdf"
    return None


def validate_evidence(upload):
    """Extension, size and real file signature must all agree. Returns the verified MIME type."""
    ext = Path(upload.name).suffix.lstrip(".").lower()
    if ext not in ALLOWED_TYPES:
        raise ValidationError(f"“{upload.name}” isn’t a supported file. Use JPG, PNG, WebP or PDF.")
    if upload.size > settings.EVIDENCE_MAX_BYTES:
        mb = settings.EVIDENCE_MAX_BYTES // (1024 * 1024)
        raise ValidationError(f"“{upload.name}” is larger than {mb} MB.")
    if upload.size == 0:
        raise ValidationError(f"“{upload.name}” is empty.")
    upload.seek(0)
    sniffed = _sniff(upload.read(16))
    upload.seek(0)
    if sniffed is None or sniffed != ALLOWED_TYPES[ext]:
        raise ValidationError(f"“{upload.name}” doesn’t look like a genuine {ext.upper()} file.")
    if sniffed.startswith("image/"):
        # Make sure it really decodes now, so a corrupt upload becomes a form error rather than a crash later.
        from PIL import Image
        try:
            img = Image.open(upload)
            img.load()
        except Exception:
            raise ValidationError(f"“{upload.name}” looks damaged and couldn’t be read. Try another photo or take a screenshot of it.")
        finally:
            upload.seek(0)
    return sniffed


def _clean_image(upload, mime):
    """Re-encode so hidden metadata (GPS, device, timestamps) can't identify an anonymous student."""
    from PIL import Image, ImageOps

    try:
        img = Image.open(upload)
        img.load()
        img = ImageOps.exif_transpose(img)
        if max(img.size) > 3000:
            img.thumbnail((3000, 3000))
        buf = io.BytesIO()
        if mime == "image/jpeg":
            img.convert("RGB").save(buf, "JPEG", quality=88, optimize=True)
        elif mime == "image/png":
            img.save(buf, "PNG", optimize=True)
        else:
            img.save(buf, "WEBP", quality=88)
        return buf.getvalue()
    except Exception as exc:  # corrupt or malicious image
        raise ValidationError(f"“{upload.name}” could not be read as an image.") from exc


def save_evidence(complaint, upload):
    mime = validate_evidence(upload)
    data = _clean_image(upload, mime) if mime.startswith("image/") else upload.read()
    name = Path(upload.name).name[:160]
    ev = Evidence(complaint=complaint, original_name=name, content_type=mime, size=len(data), data=data)
    ev.save()
    return ev


def log(complaint, verb, actor=None, detail="", public_text="", request=None):
    ip = None
    if request is not None and actor is not None:
        ip = request.META.get("REMOTE_ADDR")
    return Activity.objects.create(
        complaint=complaint, actor=actor, verb=verb, detail=detail[:400], public_text=public_text[:200], ip_address=ip
    )


# ---------------------------------------------------------------- permissions
def role_of(user):
    if not user.is_authenticated or not user.is_active:
        return None
    profile = getattr(user, "exec_profile", None)
    if profile:
        return profile.role
    return "admin" if user.is_superuser else None


def is_lead(user):
    return role_of(user) in ("admin", "lead")


def visible_complaints(user):
    """Leads and administrators see all. Officers see only complaints assigned to them
    or filed under a category in their portfolio."""
    role = role_of(user)
    if role in ("admin", "lead"):
        return Complaint.objects.all()
    if role == "officer":
        ids = user.exec_profile.portfolio.values_list("id", flat=True)
        return Complaint.objects.filter(Q(assigned_to=user) | Q(category_id__in=list(ids)))
    return Complaint.objects.none()


def can_view(user, complaint):
    return visible_complaints(user).filter(pk=complaint.pk).exists()


def annotate_inbox(qs, user):
    """Adds unread flag, last visible message preview and sort helpers for chat-style lists."""
    seen = ComplaintRead.objects.filter(user=user, complaint=OuterRef("pk")).values("seen_at")[:1]
    last = Message.objects.filter(complaint=OuterRef("pk")).exclude(kind=Message.Kind.NOTE).order_by("-created_at")
    return qs.annotate(
        seen_at=Subquery(seen),
        last_body=Subquery(last.values("body")[:1]),
        last_kind=Subquery(last.values("kind")[:1]),
        is_unread=Case(
            When(seen_at__isnull=True, then=Value(True)),
            When(last_student_activity_at__gt=F("seen_at"), then=Value(True)),
            default=Value(False),
            output_field=BooleanField(),
        ),
        urgency_rank=Case(
            When(urgency=Complaint.Urgency.EMERGENCY, then=Value(0)),
            When(urgency=Complaint.Urgency.URGENT, then=Value(1)),
            default=Value(2),
            output_field=IntegerField(),
        ),
    ).select_related("category", "assigned_to")


def mark_read(user, complaint):
    ComplaintRead.objects.update_or_create(user=user, complaint=complaint, defaults={"seen_at": timezone.now()})


def build_student_timeline(complaint):
    """Merge public activity + student/exec messages. Never includes internal notes or executive names."""
    items = []
    for a in complaint.activities.exclude(public_text=""):
        items.append({"type": "event", "at": a.created_at, "text": a.public_text})
    for m in complaint.messages.exclude(kind=Message.Kind.NOTE):
        items.append({"type": m.kind, "at": m.created_at, "text": m.body})
    items.sort(key=lambda i: i["at"])
    return items
