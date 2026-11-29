from django import forms
from django.contrib.auth import get_user_model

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


def style_widgets(form):
    for f in form.fields.values():
        w = f.widget
        if isinstance(w, (forms.CheckboxInput, forms.CheckboxSelectMultiple)):
            continue
        cls = "select" if isinstance(w, forms.Select) else "textarea" if isinstance(w, forms.Textarea) else "input"
        w.attrs["class"] = cls


class SignupForm(forms.Form):
    first_name = forms.CharField(max_length=60, error_messages={"required": "Enter your first name."})
    last_name = forms.CharField(max_length=60, error_messages={"required": "Enter your last name."})
    username = forms.CharField(max_length=60, error_messages={"required": "Choose a username."})
    email = forms.EmailField(required=False, error_messages={"invalid": "Enter a valid email address."})
    title = forms.CharField(max_length=80, required=False)
    message = forms.CharField(max_length=300, required=False)
    password1 = forms.CharField(strip=False, widget=forms.PasswordInput, error_messages={"required": "Choose a password."})
    password2 = forms.CharField(strip=False, widget=forms.PasswordInput, error_messages={"required": "Type the password again."})
    admin_code = forms.CharField(required=False)

    def clean_username(self):
        from .models import AccessRequest
        u = self.cleaned_data["username"].strip().lower()
        if not u.replace(".", "").replace("_", "").replace("-", "").isalnum():
            raise forms.ValidationError("Use letters, numbers, dots, dashes or underscores only.")
        if User.objects.filter(username__iexact=u).exists() or AccessRequest.objects.filter(username__iexact=u, status="pending").exists():
            raise forms.ValidationError("That username is taken. Try another.")
        return u

    def clean(self):
        from django.contrib.auth.password_validation import validate_password
        d = super().clean()
        p1, p2 = d.get("password1"), d.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "The two passwords don’t match.")
        elif p1:
            try:
                validate_password(p1, User(username=d.get("username", ""), first_name=d.get("first_name", ""), email=d.get("email", "")))
            except forms.ValidationError as e:
                self.add_error("password1", e)
        return d
