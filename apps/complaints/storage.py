from django.conf import settings
from django.core.files.storage import FileSystemStorage


class PrivateEvidenceStorage(FileSystemStorage):
    """Stores evidence outside any publicly served directory (no base_url)."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("location", str(settings.PRIVATE_MEDIA_ROOT))
        kwargs.setdefault("base_url", None)
        super().__init__(*args, **kwargs)

    def url(self, name):  # evidence must never get a direct URL
        raise ValueError("Private evidence has no public URL.")


private_storage = PrivateEvidenceStorage()
