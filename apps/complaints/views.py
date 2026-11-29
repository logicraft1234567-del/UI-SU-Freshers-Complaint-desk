from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from apps.core import ratelimit

from .forms import ComplaintForm, FollowUpForm, TrackForm
from .models import Category, Complaint, Message, normalise_reference
from .services import build_student_timeline, log, save_evidence


@require_http_methods(["GET", "POST"])
def submit(request):
    if request.GET.get("guest") == "1":
        request.session["guest"] = True
        return redirect("complaints:submit")
    gate = request.method == "GET" and not request.user.is_authenticated and not request.session.get("guest")
    categories = Category.objects.filter(is_active=True)
    ip = ratelimit.client_ip(request)
    if request.method == "POST":
        if ratelimit.count("submit", ip) >= 6:
            messages.error(request, "You’ve sent several complaints in the last hour. Please wait a while before sending another.")
            form = ComplaintForm(request.POST)
        else:
            form = ComplaintForm(request.POST, request.FILES)
            if form.is_valid():
                d = form.cleaned_data
                identified = d["identity"] == "identified"
                try:
                  with transaction.atomic():
                    complaint = Complaint.objects.create(
                        category=d["category"], subject=d["subject"].strip(), description=d["description"].strip(),
                        location=d["location"].strip(), urgency=d["urgency"], is_anonymous=not identified,
                        owner=request.user if (request.user.is_authenticated and acct_is_student(request.user) and request.POST.get("save_to_account")) else None,
                        contact_name=d["contact_name"].strip() if identified else "",
                        contact_email=d["contact_email"] if identified else "",
                        contact_phone=d["contact_phone"].strip() if identified else "",
                    )
                    for f in d["evidence"]:
                        save_evidence(complaint, f)
                    log(complaint, "submitted", detail="Submitted via public form", public_text="Complaint received by the Freshers Desk.")
                except ValidationError as exc:  # a file failed late checks: nothing was saved
                    form.add_error("evidence", exc)
                    messages.error(request, "One of your files couldn’t be used. Nothing was sent yet. Fix it and try again.")
                    return render(request, "complaints/submit.html", {"gate": False, "form": form, "categories": categories, "urgencies": Complaint.Urgency.choices, "max_files": 4})
                ratelimit.hit("submit", ip, 6, 3600)
                return redirect(f"{complaint_url(complaint)}?submitted=1")
            messages.error(request, "Some details need attention. Check the highlighted fields.")
    else:
        initial = {}
        if request.user.is_authenticated and acct_is_student(request.user):
            initial = {"contact_name": request.user.first_name, "contact_email": request.user.email}
        form = ComplaintForm(initial=initial)
    return render(request, "complaints/submit.html", {
        "gate": gate, "form": form, "categories": categories, "urgencies": Complaint.Urgency.choices,
        "max_files": 4,
    })


def acct_is_student(user):
    from .services import role_of
    return user.is_authenticated and role_of(user) is None


def complaint_url(complaint):
    from django.urls import reverse
    return reverse("complaints:detail", args=[complaint.reference])


@require_http_methods(["GET", "POST"])
def track(request):
    ip = ratelimit.client_ip(request)
    form = TrackForm(request.POST or None)
    if request.method == "POST":
        if ratelimit.count("track_fail", ip) >= 10:
            form.add_error("reference", "Too many unsuccessful tries. Wait ten minutes and try again.")
        elif form.is_valid():
            ref = normalise_reference(form.cleaned_data["reference"])
            if ref and Complaint.objects.filter(reference=ref).exists():
                return redirect("complaints:detail", reference=ref)
            ratelimit.hit("track_fail", ip, 10, 600)
            form.add_error("reference", "We couldn’t find a complaint with that code. Check it matches the one you saved — it starts with UD- and has 12 letters and numbers.")
    return render(request, "complaints/track.html", {"form": form})


@require_http_methods(["GET"])
def detail(request, reference):
    ip = ratelimit.client_ip(request)
    ref = normalise_reference(reference)
    complaint = None
    if ref and ratelimit.count("track_fail", ip) < 10:
        complaint = Complaint.objects.select_related("category").filter(reference=ref).first()
    if complaint is None:
        ratelimit.hit("track_fail", ip, 10, 600)
        messages.error(request, "We couldn’t find that complaint. Enter your reference code again.")
        return redirect("complaints:track")
    steps = [("Received", "We have your complaint."), ("Under review", "An executive is working on it."), ("Resolved", "The matter has been dealt with.")]
    return render(request, "complaints/detail.html", {
        "c": complaint, "timeline": build_student_timeline(complaint), "steps": steps,
        "evidence_count": complaint.evidence.count(), "form": FollowUpForm(),
        "just_submitted": request.GET.get("submitted") == "1",
    })


@require_POST
def follow_up(request, reference):
    ref = normalise_reference(reference)
    complaint = Complaint.objects.filter(reference=ref).first() if ref else None
    if complaint is None:
        raise Http404
    if not complaint.student_can_reply:
        messages.error(request, "This complaint is closed, so new messages can’t be added. You can submit a new complaint and mention this reference code.")
        return redirect("complaints:detail", reference=complaint.reference)
    if ratelimit.count("followup", complaint.reference) >= 12:
        messages.error(request, "You’ve sent a lot of messages in the last hour. Wait a little before sending more.")
        return redirect("complaints:detail", reference=complaint.reference)
    form = FollowUpForm(request.POST)
    if not form.is_valid():
        messages.error(request, form.errors["body"][0])
        return redirect("complaints:detail", reference=complaint.reference)
    with transaction.atomic():
        Message.objects.create(complaint=complaint, kind=Message.Kind.STUDENT, body=form.cleaned_data["body"].strip())
        complaint.touch(student=True)
        if complaint.status == Complaint.Status.AWAITING:
            complaint.status = Complaint.Status.IN_REVIEW
            log(complaint, "student_replied", detail="Student replied; back under review", public_text="You replied. The complaint is back under review.")
        complaint.save()
    ratelimit.hit("followup", complaint.reference, 12, 3600)
    messages.success(request, "Message sent. An executive will see it when they next open this complaint.")
    return redirect(f"{complaint_url(complaint)}#thread")
