import re

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from apps.complaints.models import Category
from apps.core.models import Announcement

from .models import ExecProfile

User = get_user_model()


class AnnouncementForm(forms.ModelForm):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        style_widgets(self)

    class Meta:
        model = Announcement
        fields = ["title", "summary", "body", "is_pinned", "is_published"]
        labels = {"is_pinned": "Pin to the top", "is_published": "Visible to students"}
        widgets = {"body": forms.Textarea(attrs={"rows": 8}), "summary": forms.TextInput(attrs={"placeholder": "One sentence shown in lists (optional)"})}


class ExecCreateForm(forms.Form):
    username = forms.CharField(max_length=60)
    first_name = forms.CharField(max_length=60)
    last_name = forms.CharField(max_length=60)
    email = forms.EmailField(required=False)
    role = forms.ChoiceField(choices=ExecProfile.Role.choices, initial=ExecProfile.Role.OFFICER)
    title = forms.CharField(max_length=80, required=False, label="Office held")
    portfolio = forms.ModelMultipleChoiceField(queryset=Category.objects.all(), required=False, widget=forms.CheckboxSelectMultiple)

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        style_widgets(self)

    def clean_username(self):
        u = self.cleaned_data["username"].strip().lower()
        if User.objects.filter(username__iexact=u).exists():
            raise forms.ValidationError("That username is already taken.")
        return u


class AdminSignupForm(forms.Form):
    """Self-service administrator sign-up. The secret code is checked in the view *before* this
    form is validated, so a wrong code never reveals which usernames or emails already exist."""

    email = forms.EmailField(label="Gmail address", max_length=120)
    username = forms.CharField(max_length=30, min_length=3)
    password1 = forms.CharField(label="Password", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(label="Confirm password", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        style_widgets(self)

    def clean_email(self):
        e = self.cleaned_data["email"].strip().lower()
        if not re.fullmatch(r"[a-z0-9._%+\-]+@gmail\.com", e):
            raise forms.ValidationError("Please use a Gmail address (ending in @gmail.com).")
        if User.objects.filter(email__iexact=e).exists():
            raise forms.ValidationError("An account with that Gmail address already exists.")
        return e

    def clean_username(self):
        u = self.cleaned_data["username"].strip().lower()
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,29}", u):
            raise forms.ValidationError("Use 3 to 30 letters, numbers, dots, dashes or underscores.")
        if User.objects.filter(username__iexact=u).exists():
            raise forms.ValidationError("That username is already taken.")
        return u

    def clean(self):
        d = super().clean()
        p1, p2 = d.get("password1"), d.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "The two passwords don’t match.")
        elif p1:
            try:
                validate_password(p1, user=User(username=d.get("username", ""), email=d.get("email", "")))
            except ValidationError as e:
                self.add_error("password1", e)
        return d


def style_widgets(form):
    for f in form.fields.values():
        w = f.widget
        if isinstance(w, (forms.CheckboxInput, forms.CheckboxSelectMultiple)):
            continue
        cls = "select" if isinstance(w, forms.Select) else "textarea" if isinstance(w, forms.Textarea) else "input"
        w.attrs["class"] = cls
