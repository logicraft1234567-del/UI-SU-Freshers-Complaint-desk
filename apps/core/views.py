import json

from django.contrib import messages
from django.http import Http404, JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from apps.complaints.models import Category

from . import ai, ratelimit
from .models import (Announcement, CampusLocation, DirectoryEntry, FAQ, Feedback, GuideSection, SiteSetting)


def home(request):
    return render(request, "public/home.html", {
        "announcements": Announcement.objects.filter(is_published=True)[:3],
        "guide": GuideSection.objects.filter(is_published=True)[:4],
        "categories": Category.objects.filter(is_active=True),
    })


def guide(request):
    return render(request, "public/guide.html", {"sections": GuideSection.objects.filter(is_published=True)})


def announcements(request):
    return render(request, "public/announcements.html", {"items": Announcement.objects.filter(is_published=True)})


def announcement_detail(request, pk):
    item = get_object_or_404(Announcement, pk=pk, is_published=True)
    return render(request, "public/announcement_detail.html", {"a": item})


def campus_map(request):
    places = CampusLocation.objects.filter(is_published=True)
    return render(request, "public/map.html", {"places": places, "mapped": [p for p in places if p.has_coordinates]})


def directory(request):
    entries = DirectoryEntry.objects.filter(is_published=True)
    groups = sorted({e.group for e in entries if e.group})
    return render(request, "public/directory.html", {"entries": entries, "groups": groups})


def assistant(request):
    return render(request, "public/assistant.html", {"enabled": SiteSetting.load().assistant_enabled})


@require_POST
def assistant_ask(request):
    ip = ratelimit.client_ip(request)
    if not ratelimit.hit("assistant", ip, 20, 60):
        return JsonResponse({"error": "You’re asking quickly. Wait a moment and try again."}, status=429)
    try:
        payload = json.loads(request.body.decode("utf-8"))
        raw = payload.get("messages", [])
    except (ValueError, UnicodeDecodeError, AttributeError):
        return JsonResponse({"error": "Bad request."}, status=400)
    history = []
    for m in raw[-8:]:
        if isinstance(m, dict) and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str):
            history.append({"role": m["role"], "content": m["content"][:1200]})
    if not history or history[-1]["role"] != "user" or not history[-1]["content"].strip():
        return JsonResponse({"error": "Type a question first."}, status=400)
    resp = StreamingHttpResponse(ai.stream_reply(history), content_type="text/plain; charset=utf-8")
    resp["Cache-Control"] = "no-store"
    resp["X-Accel-Buffering"] = "no"
    return resp


@require_http_methods(["GET", "POST"])
def feedback(request):
    ip = ratelimit.client_ip(request)
    errors = {}
    values = {"kind": "portal", "rating": "", "message": "", "contact": ""}
    if request.method == "POST":
        values.update({k: request.POST.get(k, "").strip() for k in values})
        if request.POST.get("website"):  # honeypot
            return redirect("core:feedback")
        if values["kind"] not in dict(Feedback.Kind.choices):
            values["kind"] = "other"
        if len(values["message"]) < 5:
            errors["message"] = "Tell us a little more (at least 5 characters)."
        elif len(values["message"]) > 2000:
            errors["message"] = "Please keep it under 2,000 characters."
        rating = int(values["rating"]) if values["rating"].isdigit() and 1 <= int(values["rating"]) <= 5 else None
        if not errors:
            if ratelimit.count("feedback", ip) >= 5:
                messages.error(request, "You’ve sent a few messages already. Please try again later.")
            else:
                Feedback.objects.create(kind=values["kind"], rating=rating, message=values["message"], contact=values["contact"][:120])
                ratelimit.hit("feedback", ip, 5, 3600)
                messages.success(request, "Thank you. Your feedback has been sent to the Students' Union.")
                return redirect("core:feedback")
    return render(request, "public/feedback.html", {"values": values, "errors": errors, "kinds": Feedback.Kind.choices})


def privacy(request):
    return render(request, "public/privacy.html")


def contact(request):
    return render(request, "public/contact.html", {"faqs": FAQ.objects.filter(is_published=True)})


def not_found(request, exception):
    return render(request, "404.html", status=404)


def forbidden(request, exception=None):
    return render(request, "403.html", status=403)


# ---------------------------------------------------------------- tour video
TOUR_PATH = None


def tour_video(request):
    """Serve the intro video with HTTP Range support (required by iPhone/Safari and for seeking)."""
    import re
    from django.conf import settings
    from django.http import FileResponse, HttpResponse

    path = settings.BASE_DIR / "assets" / "tour.mp4"
    if not path.exists():
        raise Http404
    size = path.stat().st_size
    start, end, status = 0, size - 1, 200
    rng = request.headers.get("Range", "")
    m = re.match(r"bytes=(\d*)-(\d*)$", rng.strip())
    if m and (m.group(1) or m.group(2)):
        if m.group(1):
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else size - 1
        else:  # suffix range: last N bytes
            start = max(0, size - int(m.group(2)))
        end = min(end, size - 1)
        if start > end or start >= size:
            resp = HttpResponse(status=416)
            resp["Content-Range"] = f"bytes */{size}"
            return resp
        status = 206
    length = end - start + 1

    def chunks(fh, remaining, step=64 * 1024):
        with fh:
            fh.seek(start)
            while remaining > 0:
                data = fh.read(min(step, remaining))
                if not data:
                    break
                remaining -= len(data)
                yield data

    resp = StreamingHttpResponse(chunks(open(path, "rb"), length), status=status, content_type="video/mp4")
    resp["Content-Length"] = str(length)
    resp["Accept-Ranges"] = "bytes"
    if status == 206:
        resp["Content-Range"] = f"bytes {start}-{end}/{size}"
    resp["Cache-Control"] = "public, max-age=86400"
    return resp
