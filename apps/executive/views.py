import csv
import os
import secrets
from datetime import timedelta
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login as auth_login, logout as auth_logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from apps.complaints.models import Activity, Category, Complaint, Evidence, Message
from apps.complaints.services import (annotate_inbox, is_lead, log, mark_read, role_of, visible_complaints)
from apps.core import ratelimit
from apps.core.models import Announcement, Feedback

from django.contrib.auth.hashers import make_password

from .forms import AnnouncementForm, ExecCreateForm, SignupForm
from .models import AccessRequest, ExecProfile

User = get_user_model()
S = Complaint.Status
U = Complaint.Urgency
THREAD_VERBS = {"status", "assigned", "referred", "urgency", "student_replied", "taken"}


# ---------------------------------------------------------------- guards
def exec_required(view):
    @wraps(view)
    @login_required
    def wrapped(request, *args, **kwargs):
        if role_of(request.user) is None:
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return never_cache(wrapped)


def lead_required(view):
    @wraps(view)
    @exec_required
    def wrapped(request, *args, **kwargs):
        if not is_lead(request.user):
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    @exec_required
    def wrapped(request, *args, **kwargs):
        if role_of(request.user) != "admin":
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapped


def nav_counts(user):
    base = annotate_inbox(visible_complaints(user), user).filter(status__in=Complaint.OPEN_STATUSES)
    return {
        "urgent": base.filter(urgency__in=[U.EMERGENCY, U.URGENT]).count(),
        "emergency": base.filter(urgency=U.EMERGENCY).count(),
        "unread": base.filter(is_unread=True).count(),
        "mine_unread": base.filter(assigned_to=user, is_unread=True).count(),
    }


def desk(request, template, ctx=None, **kw):
    ctx = dict(ctx or {})
    ctx.setdefault("counts", nav_counts(request.user))
    if role_of(request.user) == "admin":
        ctx["counts"]["requests"] = AccessRequest.objects.filter(status="pending").count()
    ctx["role"] = role_of(request.user)
    ctx["is_lead"] = is_lead(request.user)
    ctx["admin_url"] = settings.ADMIN_URL
    return render(request, template, ctx, **kw)


# ---------------------------------------------------------------- auth
@never_cache
def login_view(request):
    if request.user.is_authenticated and role_of(request.user):
        return redirect("executive:overview")
    ip = ratelimit.client_ip(request)
    error = None
    username = ""
    if request.method == "POST":
        username = request.POST.get("username", "").strip().lower()[:60]
        ident = f"{ip}:{username}"
        if ratelimit.count("login", ident) >= 5:
            error = "Too many failed attempts. Wait 15 minutes, then try again."
        else:
            user = authenticate(request, username=username, password=request.POST.get("password", ""))
            if user is not None and role_of(user):
                ratelimit.reset("login", ident)
                auth_login(request, user)
                Activity.objects.create(actor=user, verb="login", ip_address=request.META.get("REMOTE_ADDR"))
                nxt = request.POST.get("next") or request.GET.get("next")
                if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
                    return redirect(nxt)
                return redirect("executive:overview")
            ratelimit.hit("login", ident, 5, 900)
            Activity.objects.create(verb="login_failed", detail=f"username: {username}"[:120], ip_address=request.META.get("REMOTE_ADDR"))
            error = "That username and password don’t match an executive account."
    return render(request, "desk/login.html", {"error": error, "username": username, "next": request.GET.get("next", ""), "first_run": _first_run()})


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        Activity.objects.create(actor=request.user, verb="logout", ip_address=request.META.get("REMOTE_ADDR"))
    auth_logout(request)
    messages.success(request, "You’ve been signed out.")
    return redirect("executive:login")


@exec_required
def password_view(request):
    forced = getattr(getattr(request.user, "exec_profile", None), "must_change_password", False)
    form = PasswordChangeForm(request.user, request.POST or None)
    for f in form.fields.values():
        f.widget.attrs["class"] = "input"
    if request.method == "POST" and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        if hasattr(user, "exec_profile"):
            user.exec_profile.must_change_password = False
            user.exec_profile.save(update_fields=["must_change_password"])
        Activity.objects.create(actor=user, verb="password_changed", ip_address=request.META.get("REMOTE_ADDR"))
        messages.success(request, "Password updated.")
        return redirect("executive:overview")
    return desk(request, "desk/password.html", {"form": form, "forced": forced})


# ---------------------------------------------------------------- overview
@exec_required
def overview(request):
    qs = annotate_inbox(visible_complaints(request.user), request.user)
    open_qs = qs.filter(status__in=Complaint.OPEN_STATUSES)
    now = timezone.now()
    priority = open_qs.filter(urgency__in=[U.EMERGENCY, U.URGENT]).order_by("urgency_rank", "created_at")[:6]
    by_status = {row["status"]: row["n"] for row in qs.values("status").annotate(n=Count("id"))}
    status_rows = [(label, by_status.get(val, 0), val) for val, label in Complaint.Status.choices]
    recent = Activity.objects.filter(complaint__in=visible_complaints(request.user)).exclude(verb="submitted").select_related("actor", "complaint")[:8]
    ctx = {
        "stats": {
            "open": open_qs.count(),
            "new": open_qs.filter(status=S.NEW).count(),
            "mine": open_qs.filter(assigned_to=request.user).count(),
            "unassigned": open_qs.filter(assigned_to__isnull=True).count(),
            "resolved30": qs.filter(status__in=[S.RESOLVED, S.CLOSED], resolved_at__gte=now - timedelta(days=30)).count(),
        },
        "priority": priority, "status_rows": status_rows, "total": qs.count(), "recent": recent,
    }
    return desk(request, "desk/overview.html", ctx)


# ---------------------------------------------------------------- case list
def _filtered(request, scope):
    qs = annotate_inbox(visible_complaints(request.user), request.user)
    g = request.GET
    status = g.get("status", "open" if scope != "all" else "open")
    urgency = g.get("urgency", "")
    cat = g.get("category", "")
    who = g.get("who", "")
    q = g.get("q", "").strip()
    unread = g.get("unread") == "1"

    if scope == "urgent":
        qs = qs.filter(urgency__in=[U.EMERGENCY, U.URGENT])
    elif scope == "mine":
        qs = qs.filter(assigned_to=request.user)
    if status == "open":
        qs = qs.filter(status__in=Complaint.OPEN_STATUSES)
    elif status in dict(Complaint.Status.choices):
        qs = qs.filter(status=status)
    if urgency in dict(U.choices):
        qs = qs.filter(urgency=urgency)
    if cat.isdigit():
        qs = qs.filter(category_id=int(cat))
    if who == "me":
        qs = qs.filter(assigned_to=request.user)
    elif who == "none":
        qs = qs.filter(assigned_to__isnull=True)
    if unread:
        qs = qs.filter(is_unread=True)
    if q:
        qs = qs.filter(Q(subject__icontains=q) | Q(description__icontains=q) | Q(reference__icontains=q) | Q(location__icontains=q))
    qs = qs.order_by("urgency_rank", "created_at") if scope == "urgent" else qs.order_by("-activity_at")
    active = sum(1 for k, v in (("status", status if status != "open" else ""), ("urgency", urgency), ("category", cat), ("who", who)) if v)
    return qs, {"status": status, "urgency": urgency, "category": cat, "who": who, "q": q, "unread": unread}, active


TITLES = {"all": "Cases", "urgent": "Urgent", "mine": "Assigned to me"}


def _case_list_ctx(request, scope, selected=None):
    qs, f, active = _filtered(request, scope)
    page = Paginator(qs, 30).get_page(request.GET.get("page"))
    return {
        "scope": scope, "scope_url": {"all": "executive:cases", "urgent": "executive:urgent", "mine": "executive:mine"}[scope], "title": TITLES[scope], "page": page, "f": f, "active_filters": active,
        "categories": Category.objects.all(), "statuses": Complaint.Status.choices, "urgencies": U.choices,
        "selected": selected,
    }


@exec_required
def case_list(request, scope="all"):
    ctx = _case_list_ctx(request, scope)
    if request.GET.get("partial"):
        return render(request, "desk/_rows.html", ctx)
    return desk(request, "desk/cases.html", ctx)


# ---------------------------------------------------------------- case detail
def _thread(c):
    items = [{"type": "opening", "at": c.created_at}]
    for m in c.messages.select_related("author"):
        items.append({"type": m.kind, "at": m.created_at, "m": m})
    for a in c.activities.select_related("actor").filter(verb__in=THREAD_VERBS):
        items.append({"type": "event", "at": a.created_at, "a": a})
    items.sort(key=lambda i: i["at"])
    out, last_day = [], None
    for i in items:
        day = timezone.localtime(i["at"]).date()
        if day != last_day:
            out.append({"type": "day", "at": i["at"]})
            last_day = day
        out.append(i)
    return out


def _get_case(request, reference):
    return get_object_or_404(visible_complaints(request.user).select_related("category", "assigned_to"), reference=reference)


@exec_required
def case_detail(request, reference):
    c = _get_case(request, reference)
    mark_read(request.user, c)
    scope = request.GET.get("from", "all")
    scope = scope if scope in TITLES else "all"
    ctx = _case_list_ctx(request, scope, selected=c)
    ctx.update({
        "c": c, "thread": _thread(c), "evidence": c.evidence.all(),
        "history": c.activities.select_related("actor")[:60],
        "execs": User.objects.filter(is_active=True, exec_profile__isnull=False).order_by("first_name", "username"),
        "back_scope": scope,
    })
    resp = desk(request, "desk/case.html", ctx)
    return resp


def _after(request, c, msg=None):
    if msg:
        messages.success(request, msg)
    if not visible_complaints(request.user).filter(pk=c.pk).exists():
        return redirect("executive:cases")
    return redirect(f"{reverse('executive:case', args=[c.reference])}#thread-end")


@exec_required
@require_POST
def case_message(request, reference):
    c = _get_case(request, reference)
    kind = request.POST.get("kind", "exec")
    body = request.POST.get("body", "").strip()
    if kind not in ("exec", "note"):
        raise PermissionDenied
    if len(body) < 1:
        messages.error(request, "Write a message first.")
        return redirect("executive:case", reference=c.reference)
    if len(body) > 4000:
        messages.error(request, "That message is too long (4,000 characters max).")
        return redirect("executive:case", reference=c.reference)
    if kind == "exec" and not c.student_can_reply and c.status == S.CLOSED:
        messages.error(request, "This complaint is closed. Reopen it before replying.")
        return redirect("executive:case", reference=c.reference)
    with transaction.atomic():
        Message.objects.create(complaint=c, kind=kind, author=request.user, body=body)
        c.touch()
        if kind == "exec":
            if not c.first_response_at:
                c.first_response_at = timezone.now()
            if c.status == S.NEW:
                c.status = S.IN_REVIEW
                log(c, "status", request.user, "Status → Under review (first reply)", "Status updated: Under review.", request)
            if request.POST.get("await_reply"):
                c.status = S.AWAITING
                log(c, "status", request.user, "Status → Waiting for student", "Waiting for your reply.", request)
            log(c, "replied", request.user, "Replied to student", request=request)
        else:
            log(c, "note", request.user, "Added internal note", request=request)
        c.save()
    return _after(request, c)


@exec_required
@require_POST
def case_status(request, reference):
    c = _get_case(request, reference)
    new = request.POST.get("status")
    if new not in dict(S.choices) or new == c.status:
        messages.error(request, "Choose a different status.")
        return redirect("executive:case", reference=c.reference)
    old = c.get_status_display()
    public = {
        S.NEW: "Status updated: Received.", S.IN_REVIEW: "Status updated: Under review.", S.REFERRED: "Your complaint has been referred to the right executive.",
        S.AWAITING: "Waiting for your reply.", S.RESOLVED: "Marked as resolved.", S.CLOSED: "This complaint has been closed.",
    }[new]
    with transaction.atomic():
        c.status = new
        c.touch()
        if new in (S.RESOLVED, S.CLOSED):
            c.resolved_at = c.resolved_at or timezone.now()
        else:
            c.resolved_at = None
        c.save()
        log(c, "status", request.user, f"{old} → {c.get_status_display()}", public, request)
    return _after(request, c, f"Status changed to {c.get_status_display()}.")


@exec_required
@require_POST
def case_urgency(request, reference):
    c = _get_case(request, reference)
    new = request.POST.get("urgency")
    if new not in dict(U.choices) or new == c.urgency:
        messages.error(request, "Choose a different urgency level.")
        return redirect("executive:case", reference=c.reference)
    old = c.get_urgency_display()
    c.urgency = new
    c.touch()
    c.save()
    log(c, "urgency", request.user, f"{old} → {c.get_urgency_display()}", request=request)
    return _after(request, c, f"Urgency set to {c.get_urgency_display()}.")


@exec_required
@require_POST
def case_assign(request, reference):
    c = _get_case(request, reference)
    target_id = request.POST.get("assignee", "")
    note = request.POST.get("note", "").strip()
    me = request.user
    lead = is_lead(me)
    if target_id == "":
        if not lead and c.assigned_to_id != me.id:
            raise PermissionDenied
        target = None
    else:
        target = User.objects.filter(pk=target_id, is_active=True, exec_profile__isnull=False).first()
        if not target:
            messages.error(request, "Choose an executive from the list.")
            return redirect("executive:case", reference=c.reference)
    if target and target.id == c.assigned_to_id:
        messages.error(request, "That executive already has this complaint.")
        return redirect("executive:case", reference=c.reference)
    referral = bool(target) and not lead and target.id != me.id
    if referral and len(note) < 5:
        messages.error(request, "Add a short note explaining why you’re referring this complaint.")
        return redirect("executive:case", reference=c.reference)
    if not lead and target and target.id == me.id and c.assigned_to_id not in (None, me.id):
        raise PermissionDenied
    who = (target.get_full_name() or target.username) if target else "nobody"
    with transaction.atomic():
        c.assigned_to = target
        c.touch()
        if referral:
            c.status = S.REFERRED
            log(c, "referred", me, f"Referred to {who}", "Your complaint has been referred to the right executive.", request)
        elif target and target.id == me.id:
            if c.status == S.NEW:
                c.status = S.IN_REVIEW
            log(c, "taken", me, f"{who} took this complaint", "An executive is now handling your complaint.", request)
        elif target:
            if c.status == S.NEW:
                c.status = S.IN_REVIEW
            log(c, "assigned", me, f"Assigned to {who}", "An executive is now handling your complaint.", request)
        else:
            log(c, "assigned", me, "Unassigned", request=request)
        if note:
            Message.objects.create(complaint=c, kind=Message.Kind.NOTE, author=me, body=f"Handover note: {note}")
        c.save()
    return _after(request, c, f"Complaint {'assigned to ' + who if target else 'unassigned'}.")


@exec_required
def evidence_file(request, pk):
    ev = get_object_or_404(Evidence.objects.select_related("complaint"), pk=pk)
    if not visible_complaints(request.user).filter(pk=ev.complaint_id).exists():
        raise Http404
    if ev.data is not None:
        payload = bytes(ev.data)
    else:
        try:
            payload = ev.file.open("rb").read()
        except (FileNotFoundError, ValueError):
            raise Http404
    download = request.GET.get("download") or not ev.is_image
    resp = HttpResponse(payload, content_type=ev.content_type)
    safe = "".join(ch for ch in ev.original_name if ch.isalnum() or ch in "._- ")[:100] or "evidence"
    resp["Content-Disposition"] = f'{"attachment" if download else "inline"}; filename="{safe}"'
    resp["X-Content-Type-Options"] = "nosniff"
    resp["Content-Security-Policy"] = "sandbox; default-src 'none'; img-src 'self'"
    resp["Cache-Control"] = "private, no-store"
    log(ev.complaint, "evidence_viewed", request.user, f"Opened {safe}", request=request)
    return resp


# ---------------------------------------------------------------- announcements
@lead_required
def announcements(request):
    return desk(request, "desk/announcements.html", {"items": Announcement.objects.all()})


@lead_required
def announcement_edit(request, pk=None):
    obj = get_object_or_404(Announcement, pk=pk) if pk else None
    form = AnnouncementForm(request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        a = form.save(commit=False)
        if not obj:
            a.author = request.user
        a.save()
        Activity.objects.create(actor=request.user, verb="announcement", detail=f"{'Updated' if obj else 'Published'}: {a.title}"[:200], ip_address=request.META.get("REMOTE_ADDR"))
        messages.success(request, "Announcement saved." if not a.is_published else "Announcement published.")
        return redirect("executive:announcements")
    return desk(request, "desk/announcement_form.html", {"form": form, "obj": obj})


@lead_required
@require_POST
def announcement_delete(request, pk):
    a = get_object_or_404(Announcement, pk=pk)
    Activity.objects.create(actor=request.user, verb="announcement", detail=f"Deleted: {a.title}"[:200], ip_address=request.META.get("REMOTE_ADDR"))
    a.delete()
    messages.success(request, "Announcement deleted.")
    return redirect("executive:announcements")


# ---------------------------------------------------------------- analytics
@lead_required
def analytics(request):
    qs = Complaint.objects.all()
    now = timezone.now()
    total = qs.count()
    days = [(now - timedelta(days=i)).date() for i in range(29, -1, -1)]
    per_day = {d: 0 for d in days}
    for dt in qs.filter(created_at__gte=now - timedelta(days=30)).values_list("created_at", flat=True):
        d = timezone.localtime(dt).date()
        if d in per_day:
            per_day[d] += 1
    series = list(per_day.items())
    peak = max([n for _, n in series] + [1])
    responded = qs.filter(first_response_at__isnull=False).values_list("created_at", "first_response_at")
    deltas = sorted((fr - cr).total_seconds() / 3600 for cr, fr in responded)
    median = deltas[len(deltas) // 2] if deltas else None
    resolved = qs.filter(status__in=[S.RESOLVED, S.CLOSED]).count()
    cats = qs.values("category__name").annotate(n=Count("id")).order_by("-n")
    cat_max = max([c["n"] for c in cats] + [1])
    ctx = {
        "total": total, "open": qs.filter(status__in=Complaint.OPEN_STATUSES).count(), "resolved": resolved,
        "resolution_rate": round(resolved * 100 / total) if total else None,
        "median_hours": median, "anon": qs.filter(is_anonymous=True).count(),
        "series": series, "peak": peak,
        "by_status": [(label, qs.filter(status=val).count(), val) for val, label in S.choices],
        "by_urgency": [(label, qs.filter(urgency=val).count(), val) for val, label in U.choices],
        "cats": cats, "cat_max": cat_max, "unanswered": qs.filter(first_response_at__isnull=True, status__in=Complaint.OPEN_STATUSES).count(),
    }
    return desk(request, "desk/analytics.html", ctx)


@lead_required
def analytics_export(request):
    resp = HttpResponse(content_type="text/csv")
    resp["Content-Disposition"] = f'attachment; filename="complaints-{timezone.localdate()}.csv"'
    w = csv.writer(resp)
    w.writerow(["reference", "category", "urgency", "status", "anonymous", "created", "first_response", "resolved"])
    for c in Complaint.objects.select_related("category").order_by("created_at").iterator():
        w.writerow([c.reference, c.category.name, c.urgency, c.status, c.is_anonymous, c.created_at.isoformat(),
                    c.first_response_at.isoformat() if c.first_response_at else "", c.resolved_at.isoformat() if c.resolved_at else ""])
    Activity.objects.create(actor=request.user, verb="export", detail="Exported complaint statistics (no personal details)", ip_address=request.META.get("REMOTE_ADDR"))
    return resp


# ---------------------------------------------------------------- feedback
@lead_required
def feedback_list(request):
    return desk(request, "desk/feedback.html", {"items": Feedback.objects.all()[:100]})


@lead_required
@require_POST
def feedback_review(request, pk):
    f = get_object_or_404(Feedback, pk=pk)
    f.is_reviewed = not f.is_reviewed
    f.save(update_fields=["is_reviewed"])
    return redirect("executive:feedback")


# ---------------------------------------------------------------- team & audit
@admin_required
def team(request):
    form = ExecCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        temp = secrets.token_urlsafe(9)
        with transaction.atomic():
            user = User.objects.create_user(username=d["username"], email=d["email"], first_name=d["first_name"], last_name=d["last_name"], password=temp)
            if d["role"] == ExecProfile.Role.ADMIN:
                user.is_staff = True
                user.save(update_fields=["is_staff"])
            p = ExecProfile.objects.create(user=user, role=d["role"], title=d["title"], must_change_password=True)
            p.portfolio.set(d["portfolio"])
        Activity.objects.create(actor=request.user, verb="exec_created", detail=f"Created account {user.username} ({d['role']})", ip_address=request.META.get("REMOTE_ADDR"))
        request.session["temp_credentials"] = {"username": user.username, "password": temp}
        return redirect("executive:team")
    creds = request.session.pop("temp_credentials", None)
    members = ExecProfile.objects.select_related("user").prefetch_related("portfolio").order_by("-user__is_active", "role", "user__first_name")
    reqs = AccessRequest.objects.filter(status="pending")
    return desk(request, "desk/team.html", {"form": form, "members": members, "creds": creds, "requests": reqs, "categories": Category.objects.all(), "roles": ExecProfile.Role.choices})


@admin_required
@require_POST
def team_toggle(request, pk):
    p = get_object_or_404(ExecProfile, pk=pk)
    if p.user_id == request.user.id:
        messages.error(request, "You can’t deactivate your own account.")
        return redirect("executive:team")
    p.user.is_active = not p.user.is_active
    p.user.save(update_fields=["is_active"])
    Activity.objects.create(actor=request.user, verb="exec_toggled", detail=f"{'Activated' if p.user.is_active else 'Deactivated'} {p.user.username}", ip_address=request.META.get("REMOTE_ADDR"))
    messages.success(request, f"{p.user.get_full_name() or p.user.username} is now {'active' if p.user.is_active else 'deactivated'}.")
    return redirect("executive:team")


@admin_required
@require_POST
def team_reset(request, pk):
    p = get_object_or_404(ExecProfile, pk=pk)
    temp = secrets.token_urlsafe(9)
    p.user.set_password(temp)
    p.user.save()
    p.must_change_password = True
    p.save(update_fields=["must_change_password"])
    Activity.objects.create(actor=request.user, verb="password_reset", detail=f"Reset password for {p.user.username}", ip_address=request.META.get("REMOTE_ADDR"))
    request.session["temp_credentials"] = {"username": p.user.username, "password": temp}
    return redirect("executive:team")


@admin_required
def activity_log(request):
    qs = Activity.objects.select_related("actor", "complaint")
    verb = request.GET.get("verb", "")
    if verb:
        qs = qs.filter(verb=verb)
    page = Paginator(qs, 50).get_page(request.GET.get("page"))
    verbs = Activity.objects.order_by().values_list("verb", flat=True).distinct()
    return desk(request, "desk/activity.html", {"page": page, "verbs": sorted(verbs), "verb": verb})


@exec_required
def pulse(request):
    from django.http import JsonResponse
    return JsonResponse(nav_counts(request.user))


# ---------------------------------------------------------------- sign-up (request access)
def _first_run():
    return not ExecProfile.objects.filter(role="admin", user__is_active=True).exists()


@never_cache
def signup(request):
    """Sign-up for executives.
    - With the administrator code (ADMIN_SIGNUP_CODE, default 4556): account is created as an administrator immediately.
    - Fresh install with no administrator yet: first account becomes administrator (needs the code or DJANGO_SETUP_KEY unless DEBUG).
    - Otherwise: request access, which an administrator must approve."""
    if request.user.is_authenticated and role_of(request.user):
        return redirect("executive:overview")
    first = _first_run()
    key_needed = first and not settings.DEBUG
    ip = ratelimit.client_ip(request)
    form = SignupForm(request.POST or None)
    done = False
    if request.method == "POST":
        entered = request.POST.get("admin_code", "").strip()

        def same(a, b):
            return bool(a) and bool(b) and secrets.compare_digest(a.encode(), b.encode())
        code_ok = same(entered, getattr(settings, "ADMIN_SIGNUP_CODE", ""))
        setup_ok = same(entered, os.environ.get("DJANGO_SETUP_KEY", ""))
        if ratelimit.count("exec_signup", ip) >= 5:
            messages.error(request, "Too many attempts from this connection. Try again later.")
        elif entered and not (code_ok or setup_ok):
            ratelimit.hit("exec_signup", ip, 5, 3600)
            form.is_valid()
            form.add_error("admin_code", "That administrator code isn’t right.")
        elif key_needed and not (code_ok or setup_ok):
            form.is_valid()
            form.add_error("admin_code", "Enter the administrator code to set up the first account.")
        elif form.is_valid():
            d = form.cleaned_data
            ratelimit.hit("exec_signup", ip, 5, 3600)
            if first or code_ok or setup_ok:
                with transaction.atomic():
                    user = User.objects.create_user(username=d["username"], email=d["email"], first_name=d["first_name"], last_name=d["last_name"], password=d["password1"])
                    user.is_staff = user.is_superuser = True
                    user.save()
                    ExecProfile.objects.create(user=user, role="admin", title=d["title"] or "Administrator", must_change_password=False)
                Activity.objects.create(actor=user, verb="exec_created", detail=f"Administrator {user.username} signed up with the administrator code", ip_address=request.META.get("REMOTE_ADDR"))
                auth_login(request, user)
                messages.success(request, "Administrator account created. Welcome.")
                return redirect("executive:overview")
            AccessRequest.objects.create(
                username=d["username"], first_name=d["first_name"].strip(), last_name=d["last_name"].strip(), email=d["email"],
                title=d["title"].strip(), message=d["message"].strip(), password_hash=make_password(d["password1"]),
            )
            done = True
    return render(request, "desk/signup.html", {"form": form, "first": first, "key_needed": key_needed, "done": done})


@admin_required
@require_POST
def request_decide(request, pk):
    r = get_object_or_404(AccessRequest, pk=pk, status="pending")
    action = request.POST.get("action")
    if action == "approve":
        role = request.POST.get("role", "officer")
        if role not in dict(ExecProfile.Role.choices):
            role = "officer"
        if User.objects.filter(username__iexact=r.username).exists():
            messages.error(request, "That username now exists. Decline this request and ask them to apply again.")
            return redirect("executive:team")
        with transaction.atomic():
            user = User(username=r.username, email=r.email, first_name=r.first_name, last_name=r.last_name, password=r.password_hash)
            user.is_staff = user.is_superuser = role == "admin"
            user.save()
            p = ExecProfile.objects.create(user=user, role=role, title=r.title, must_change_password=False)
            cats = [c for c in request.POST.getlist("topics") if c.isdigit()]
            p.portfolio.set(Category.objects.filter(pk__in=cats))
            r.status, r.decided_by, r.decided_at = "approved", request.user, timezone.now()
            r.save()
        Activity.objects.create(actor=request.user, verb="exec_created", detail=f"Approved access for {r.username} as {role}", ip_address=request.META.get("REMOTE_ADDR"))
        messages.success(request, f"{r.first_name} can now sign in as {dict(ExecProfile.Role.choices)[role].lower()}.")
    else:
        r.status, r.decided_by, r.decided_at = "rejected", request.user, timezone.now()
        r.save()
        Activity.objects.create(actor=request.user, verb="exec_declined", detail=f"Declined access for {r.username}", ip_address=request.META.get("REMOTE_ADDR"))
        messages.success(request, "Request declined.")
    return redirect("executive:team")
