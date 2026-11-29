"""Optional fresher accounts. Guests can always use the whole public site without one."""
from django import forms
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from apps.core import ratelimit

from .models import Complaint, Message, normalise_reference
from .services import log, role_of

User = get_user_model()


class RegisterForm(forms.Form):
    name = forms.CharField(max_length=60, error_messages={"required": "Tell us what to call you."})
    email = forms.EmailField(error_messages={"required": "Enter your email address.", "invalid": "Enter a valid email address."})
    password1 = forms.CharField(strip=False, widget=forms.PasswordInput, error_messages={"required": "Choose a password."})
    password2 = forms.CharField(strip=False, widget=forms.PasswordInput, error_messages={"required": "Type the password again."})

    def clean_email(self):
        e = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(username__iexact=e).exists():
            raise ValidationError("An account with this email already exists. Try signing in.")
        return e

    def clean(self):
        d = super().clean()
        p1, p2 = d.get("password1"), d.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "The two passwords don’t match.")
        elif p1:
            try:
                validate_password(p1, User(username=d.get("email", ""), first_name=d.get("name", ""), email=d.get("email", "")))
            except ValidationError as e:
                self.add_error("password1", e)
        return d


def _safe_next(request):
    nxt = request.POST.get("next") or request.GET.get("next") or ""
    ok = nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure())
    return nxt if ok and not nxt.startswith("/desk") else ""


@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated and role_of(request.user) is None:
        return redirect("complaints:account")
    ip = ratelimit.client_ip(request)
    form = RegisterForm(request.POST or None)
    if request.method == "POST":
        if ratelimit.count("register", ip) >= 8:
            messages.error(request, "Too many sign-ups from this connection. Try again later.")
        elif form.is_valid():
            d = form.cleaned_data
            user = User.objects.create_user(username=d["email"], email=d["email"], first_name=d["name"].strip(), password=d["password1"])
            ratelimit.hit("register", ip, 8, 3600)
            login(request, user)
            messages.success(request, f"Welcome, {user.first_name}. Your account is ready.")
            return redirect(_safe_next(request) or "complaints:account")
    return render(request, "account/register.html", {"form": form, "next": request.GET.get("next", "")})


@require_http_methods(["GET", "POST"])
def student_login(request):
    if request.user.is_authenticated and role_of(request.user) is None:
        return redirect("complaints:account")
    ip = ratelimit.client_ip(request)
    error, email = None, ""
    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()[:120]
        ident = f"{ip}:{email}"
        if ratelimit.count("slogin", ident) >= 6:
            error = "Too many failed attempts. Wait 15 minutes and try again."
        else:
            user = authenticate(request, username=email, password=request.POST.get("password", ""))
            if user is not None and role_of(user) is None:
                ratelimit.reset("slogin", ident)
                login(request, user)
                return redirect(_safe_next(request) or "complaints:account")
            if user is not None:
                error = "That is an executive account. Use the executive sign in instead."
            else:
                ratelimit.hit("slogin", ident, 6, 900)
                error = "That email and password don’t match an account."
    return render(request, "account/login.html", {"error": error, "email": email, "next": request.GET.get("next", "")})


@require_POST
def student_logout(request):
    if request.user.is_authenticated and role_of(request.user) is None:
        logout(request)
        messages.success(request, "You’ve signed out.")
    return redirect("core:home")


def _student_only(request):
    if not request.user.is_authenticated:
        return redirect(f"/account/login/?next={request.path}")
    if role_of(request.user) is not None:
        messages.error(request, "Executive accounts don’t have a student account page.")
        return redirect("executive:overview")
    return None


def account(request):
    block = _student_only(request)
    if block:
        return block
    items = (Complaint.objects.filter(owner=request.user).select_related("category")
             .annotate(replies=Count("messages", filter=Q(messages__kind=Message.Kind.EXEC))).order_by("-activity_at"))
    return render(request, "account/home.html", {"items": items})


@require_POST
def add_by_code(request):
    block = _student_only(request)
    if block:
        return block
    ref = normalise_reference(request.POST.get("reference", ""))
    c = Complaint.objects.filter(reference=ref).first() if ref and ratelimit.hit("claim", request.user.pk, 10, 3600) else None
    if c is None:
        messages.error(request, "We couldn’t find a complaint with that code.")
    elif c.owner_id and c.owner_id != request.user.pk:
        messages.error(request, "That complaint is already saved to another account.")
    else:
        c.owner = request.user
        c.save(update_fields=["owner"])
        messages.success(request, "Added to your account.")
    return redirect("complaints:account")


@require_POST
def remove_from_account(request, reference):
    block = _student_only(request)
    if block:
        return block
    Complaint.objects.filter(reference=normalise_reference(reference) or "", owner=request.user).update(owner=None)
    messages.success(request, "Removed from your account. The complaint itself is unchanged and still works with its reference code.")
    return redirect("complaints:account")


@require_POST
def delete_account(request):
    block = _student_only(request)
    if block:
        return block
    if not request.user.check_password(request.POST.get("password", "")):
        messages.error(request, "That password isn’t right, so nothing was deleted.")
        return redirect("complaints:account")
    user = request.user
    logout(request)
    user.delete()  # complaints stay; their owner link is cleared
    messages.success(request, "Your account was deleted. Your complaints are still tracked by their reference codes.")
    return redirect("core:home")
